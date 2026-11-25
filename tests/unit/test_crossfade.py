"""Fase 4b: normalização de volume e crossfade."""
import time

import pytest

from tests.conftest import FakeApi, FakeBackend, FakeResolver
from ytmusic_leve.models import Track
from ytmusic_leve.player import DualBackend, PlayerController, gain_for_loudness
from ytmusic_leve.stream import StreamInfo


def tr(n, dur=200):
    return [Track(f"v{i}", f"T{i}", duration=dur) for i in range(n)]


def test_gain_formula():
    assert gain_for_loudness(None) == 1.0
    assert gain_for_loudness(-15.79) == 1.0          # mais baixa que a referência: não amplifica
    assert abs(gain_for_loudness(-8) - 0.501) < 0.01  # 6 dB acima de -14: metade da amplitude
    assert gain_for_loudness(+40) == 0.05             # limite inferior


# ---------------------------------------------------------------- DualBackend isolado
@pytest.fixture
def dual(qapp):
    made = []

    def make():
        b = FakeBackend()
        made.append(b)
        return b
    d = DualBackend(make=make)
    d._made = made
    return d


def test_dual_creates_second_player_lazily(dual):
    assert len(dual._made) == 1
    dual.set_source("a"); dual.play()
    assert len(dual._made) == 1
    dual.crossfade_to("b", 3)
    assert len(dual._made) == 2


def test_dual_only_active_emits(dual):
    got = []
    dual.ended.connect(lambda: got.append("ended"))
    dual.position.connect(got.append)
    a = dual._made[0]
    dual.set_source("a"); dual.play()
    dual.crossfade_to("b", 3)
    b = dual._made[1]
    assert dual.active is b
    a.ended.emit(); a.position.emit(111)   # o antigo terminando não chega ao controlador
    assert got == []
    b.position.emit(222)
    assert got == [222]


def test_dual_ramp_completes_and_stops_old(dual):
    dual.set_source("a"); dual.play()
    a = dual._made[0]
    dual.crossfade_to("b", 1)  # 1 s = 20 ticks de 50 ms
    b = dual._made[1]
    assert b.ramp == 0.0 and ("play",) in b.calls
    for _ in range(10):
        dual.ramp_tick()
    assert 0.4 < b.ramp < 0.6 and 0.4 < a.ramp < 0.6
    for _ in range(20):
        dual.ramp_tick()
    assert not dual.fading and a.calls[-1] == ("stop",) and a.ramp == 1.0 and b.ramp == 1.0


@pytest.mark.parametrize("action", ["set_source", "seek", "pause", "stop"])
def test_dual_user_actions_finish_ramp(dual, action):
    dual.set_source("a"); dual.play()
    a = dual._made[0]
    dual.crossfade_to("b", 3)
    {"set_source": lambda: dual.set_source("c"), "seek": lambda: dual.seek(1000),
     "pause": dual.pause, "stop": dual.stop}[action]()
    assert not dual.fading and ("stop",) in a.calls


def test_dual_volume_and_mute_reach_both(dual):
    dual.set_source("a"); dual.play()
    dual.crossfade_to("b", 3)
    dual.set_volume(33); dual.set_muted(True)
    assert all(p.volume == 33 and p.muted for p in dual._made)
    dual.crossfade_to("c", 3)  # reaproveita o player antigo, já com o volume atual
    assert len(dual._made) == 2 and all(p.volume == 33 for p in dual._made)


# ---------------------------------------------------------------- controlador com crossfade
@pytest.fixture
def xc(qapp, sync_dispatch):
    made = []

    def make():
        b = FakeBackend()
        made.append(b)
        return b
    api, res = FakeApi(), FakeResolver()
    res.cache = {}
    d = DualBackend(make=make)
    c = PlayerController(api, res, d)
    c.set_crossfade(3)
    c._x = (api, res, d, made)
    return c


def start(c, n=3, dur=200_000):
    api, res, d, made = c._x
    c.play_tracks(tr(n), 0)
    res.ok("v0"); made[0].sim_start(dur)
    return api, res, d, made


def cache_next(c, vid="v1"):
    c._x[1].cache[vid] = StreamInfo(vid, f"http://s/{vid}", time.time() + 3600, 200)


def test_crossfade_triggers_only_with_next_cached(xc):
    api, res, d, made = start(xc)
    made[0].sim_pos(198_000)          # dentro da janela, mas a próxima não está resolvida
    assert xc.current.track.video_id == "v0"
    cache_next(xc)
    tok = xc.token
    seen = []
    xc.started_playing.connect(lambda t, v: seen.append((t, v)))
    made[0].sim_pos(198_100)
    assert xc.current.track.video_id == "v1" and xc.token == tok + 1
    assert d.active is made[1] and ("source", "http://s/v1") in made[1].calls
    made[0].ended.emit()              # o antigo termina durante a rampa: ignorado
    assert xc.current.track.video_id == "v1" and res.requests[-1][0] == "v0"
    made[1].sim_start(200_000)
    assert seen == [(tok + 1, "v1")] and xc.state == "playing"
    made[1].sim_pos(150_000); made[1].sim_pos(199_000)
    assert xc.current.track.video_id == "v1"  # v2 não está em cache: sem crossfade


def test_no_crossfade_on_short_track(xc):
    api, res, d, made = start(xc, dur=10_000)  # 10 s <= 2*3 + 5
    cache_next(xc)
    made[0].sim_pos(9_000)
    assert xc.current.track.video_id == "v0"


@pytest.mark.parametrize("blocker", ["repeat_one", "episode_next", "sleep_track", "sleep_min"])
def test_crossfade_blocked(xc, blocker):
    api, res, d, made = start(xc)
    cache_next(xc)
    if blocker == "repeat_one":
        xc.cycle_repeat(); xc.cycle_repeat()
    elif blocker == "episode_next":
        xc.queue.entries[1].track.is_episode = True
    elif blocker == "sleep_track":
        xc.set_sleep_end_of_track()
    else:
        xc.set_sleep_minutes(60)
    made[0].sim_pos(198_500)
    assert xc.current.track.video_id == "v0" and len(made) == 1


def test_crossfade_respects_resume_seek_guard(xc):
    api, res, d, made = start(xc)
    cache_next(xc)
    xc._seek_target = (198_000, time.monotonic())  # retomada ainda não confirmada
    xc._maybe_crossfade(198_500)
    assert xc.current.track.video_id == "v0"
    xc._seek_target = None
    xc._maybe_crossfade(198_500)
    assert xc.current.track.video_id == "v1"


def test_user_seek_into_window_crossfades_once(xc):
    api, res, d, made = start(xc)
    cache_next(xc)
    xc.seek(198_000)
    made[0].sim_pos(198_100)
    assert xc.current.track.video_id == "v1" and len(made) == 2


def test_next_during_ramp_aborts(xc):
    api, res, d, made = start(xc)
    cache_next(xc)
    made[0].sim_pos(198_500)
    assert d.fading
    xc.next()
    assert not d.fading and xc.current.track.video_id == "v2" and res.requests[-1] == ("v2", False)


def test_failure_of_new_track_during_ramp_recovers_it(xc):
    api, res, d, made = start(xc)
    cache_next(xc)
    made[0].sim_pos(198_500)
    made[1].failed.emit("403")
    assert not d.fading and res.requests[-1] == ("v1", True)


def test_volume_during_ramp(xc):
    api, res, d, made = start(xc)
    cache_next(xc)
    made[0].sim_pos(198_500)
    xc.set_volume(20)
    assert made[0].volume == 20 and made[1].volume == 20 and d.fading


def test_end_of_queue_keeps_autoplay(xc):
    api, res, d, made = start(xc, n=1)
    api.watch_result = {"tracks": [{"videoId": "n1", "title": "N1"}]}
    made[0].sim_pos(199_500); made[0].ended.emit()
    assert xc.current.track.video_id == "n1"


def test_normalization_applies_gain_per_player(xc):
    api, res, d, made = xc._x
    api.loud = {"v0": -8.0, "v1": -20.0}
    xc.set_normalize(True)
    xc.play_tracks(tr(3), 0)
    res.ok("v0")
    assert ("gain", 0.501) in made[0].calls
    made[0].sim_start(200_000)
    cache_next(xc)
    made[0].sim_pos(198_500)
    assert ("gain", 1.0) in made[1].calls  # o novo player recebe o ganho da faixa nova
    xc.set_normalize(False)
    assert d.active.calls[-1] == ("gain", 1.0)



class SyncPlayingBackend(FakeBackend):
    """Como o QMediaPlayer: emite playing(True) de forma síncrona dentro de play()."""
    def play(self):
        super().play()
        if self.source:
            self.playing.emit(True)


def test_sync_playing_signal_after_crossfade_reaches_controller(qapp, sync_dispatch):
    made = []

    def make():
        b = SyncPlayingBackend()
        made.append(b)
        return b
    api, res = FakeApi(), FakeResolver()
    res.cache = {}
    d = DualBackend(make=make)
    c = PlayerController(api, res, d)
    c.set_crossfade(3)
    seen = []
    c.started_playing.connect(lambda t, v: seen.append(v))
    c.play_tracks(tr(3), 0)
    res.ok("v0"); made[0].sim_start(200_000)
    res.cache["v1"] = StreamInfo("v1", "http://s/v1", time.time() + 3600, 200)
    made[0].sim_pos(198_500)
    assert c.current.track.video_id == "v1" and c.state == "playing" and seen[-1] == "v1"
    c.pause()
    assert ("pause",) in made[1].calls


def test_gain_failure_backoff(xc):
    api, res, d, made = xc._x
    calls = []

    def boom(vid):
        calls.append(vid)
        raise RuntimeError("rede")
    api.loudness = boom
    xc.set_normalize(True)
    xc._fetch_gain("x"); xc._fetch_gain("x")
    assert calls == ["x"]
