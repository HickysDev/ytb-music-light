"""Testes contra o YouTube real (sem login). Rodar com: pytest -m live tests/live
Áudio sai com volume 0."""
import time

import pytest

from ytmusic_leve.api import Api
from ytmusic_leve.lyrics import parse_lyrics
from ytmusic_leve.models import tracks_from

pytestmark = pytest.mark.live
VID = "M4uG1MmZVl0"  # Legião Urbana - Tempo Perdido


@pytest.fixture(scope="module")
def api():
    return Api()


def pause():
    time.sleep(0.7)  # ritmo limitado para não disparar o anti-bot


def test_catalog_endpoints(api):
    assert api.home(3); pause()
    ex = api.explore(); assert ex.get("new_releases"); pause()
    assert api.charts("BR").get("artists"); pause()
    cats = api.mood_categories(); assert cats; pause()
    assert api.mood_playlists(next(iter(cats.values()))[0]["params"]); pause()
    assert "coldplay" in [s.lower() for s in api.suggestions("coldp")]


@pytest.mark.parametrize("flt", [None, "songs", "videos", "albums", "artists", "playlists", "podcasts", "episodes"])
def test_search_every_filter_returns_results(api, flt):
    pause()
    assert api.search("coldplay", flt), f"filtro {flt} vazio"


def test_pages(api):
    a = api.artist(api.search("coldplay", "artists")[0]["browseId"]); pause()
    assert a["name"] and a["songs"]["results"]
    al = api.album(a["albums"]["results"][0]["browseId"]); pause()
    assert tracks_from(al["tracks"])
    assert api.artist_albums(a["albums"]["browseId"], a["albums"]["params"]); pause()
    pl = api.search("rock classics", "playlists")[0]; pause()
    assert tracks_from(api.playlist(pl["browseId"], 50)["tracks"]); pause()
    pod = api.search("nerdcast", "podcasts")[0]; pause()
    assert api.podcast(pod["browseId"])["episodes"]


def test_watch_lyrics_related(api):
    w = api.watch(VID, limit=25)
    assert len(tracks_from(w["tracks"])) > 5
    pause()
    assert tracks_from(api.watch(VID, radio=True)["tracks"]); pause()
    ly = parse_lyrics(api.lyrics(w["lyrics"]))
    assert ly and ly.text; pause()
    assert api.related(w["related"])


def test_resolver_real(qtbot):
    from ytmusic_leve.stream import Resolver
    r = Resolver()
    got = []
    r.resolved.connect(lambda vid, info, err, o: got.append((vid, info, err)))
    r.request(VID)
    qtbot.waitUntil(lambda: bool(got), timeout=60_000)
    vid, info, err = got[0]
    assert info and not err and "googlevideo" in info.url and info.valid()
    r.shutdown()


def test_real_playback_seek_and_fast_preloaded_transition(qtbot, qapp):
    """Toca de verdade (volume 0): posição avança, seek funciona e a troca para uma faixa
    pré-carregada chega a PlayingState em < 1 s."""
    from ytmusic_leve import dispatcher
    from ytmusic_leve.player import PlayerController, QtBackend
    from ytmusic_leve.stream import Resolver
    dispatcher.init().sync = False
    api = Api()
    res = Resolver()
    be = QtBackend()
    ctl = PlayerController(api, res, be)
    ctl.set_volume(0)
    tracks = tracks_from(api.watch(VID, limit=5)["tracks"])[:3]
    ctl.play_tracks(tracks, 0)
    qtbot.waitUntil(lambda: ctl.state == "playing", timeout=60_000)
    qtbot.waitUntil(lambda: ctl.position > 1500, timeout=15_000)
    ctl.seek(60_000)
    qtbot.waitUntil(lambda: ctl.position >= 60_000, timeout=15_000)
    # espera o preload da próxima (inicia 3 s após tocar)
    nxt = tracks[1].video_id
    qtbot.waitUntil(lambda: res.cached(nxt) is not None, timeout=60_000)
    t0 = time.time()
    ctl.next()
    qtbot.waitUntil(lambda: ctl.state == "playing" and ctl.current.track.video_id == nxt, timeout=10_000)
    elapsed = time.time() - t0
    print(f"\ntroca pré-carregada: {elapsed:.2f}s")
    assert elapsed < 1.0
    be.stop()
    res.shutdown()


def test_recovery_from_bad_url(qtbot, qapp):
    """Se a URL do stream falhar (ex.: expirada/403), o player re-resolve e continua na mesma faixa."""
    from ytmusic_leve import dispatcher
    from ytmusic_leve.player import PlayerController, QtBackend
    from ytmusic_leve.stream import Resolver, StreamInfo
    dispatcher.init().sync = False
    api = Api()
    res = Resolver()
    be = QtBackend()
    ctl = PlayerController(api, res, be)
    ctl.set_volume(0)
    # envenena o cache com uma URL inválida
    with res._lock:
        res._cache[VID] = StreamInfo(VID, "https://rr1---sn-invalid.googlevideo.com/videoplayback?expire=9999999999",
                                     9999999999)
    tracks = tracks_from(api.watch(VID, limit=3)["tracks"])[:2]
    ctl.play_tracks(tracks, 0)
    qtbot.waitUntil(lambda: ctl.state == "playing" and ctl.position > 500, timeout=90_000)
    assert ctl.current.track.video_id == VID and ctl._recoveries >= 1
    be.stop()
    res.shutdown()


def test_quality_low_uses_249(qtbot):
    from ytmusic_leve import stream
    from ytmusic_leve.stream import Resolver
    stream.set_quality("low")
    try:
        r = Resolver()
        got = []
        r.resolved.connect(lambda vid, info, err, o: got.append(info))
        r.request(VID)
        qtbot.waitUntil(lambda: bool(got), timeout=60_000)
        assert got[0] and "itag=249" in got[0].url
        r.shutdown()
    finally:
        stream.set_quality("high")


def test_real_playback_rate_1_5x(qtbot, qapp):
    from ytmusic_leve import dispatcher
    from ytmusic_leve.models import Track
    from ytmusic_leve.player import PlayerController, QtBackend
    from ytmusic_leve.stream import Resolver
    dispatcher.init().sync = False
    api = Api()
    res = Resolver()
    be = QtBackend()
    ctl = PlayerController(api, res, be)
    ctl.set_volume(0)
    ctl.set_episode_rate(1.5)
    ctl.play_tracks([Track(VID, "teste", duration=302, is_episode=True)], 0)
    qtbot.waitUntil(lambda: ctl.state == "playing" and ctl.position > 500, timeout=60_000)
    p0, t0 = ctl.position, time.time()
    qtbot.wait(6000)
    speed = (ctl.position - p0) / ((time.time() - t0) * 1000)
    print(f"\nvelocidade medida: {speed:.2f}x")
    assert 1.3 < speed < 1.7
    be.stop()
    res.shutdown()


def test_sleep_end_of_track_real(qtbot, qapp):
    from ytmusic_leve import dispatcher
    from ytmusic_leve.player import PlayerController, QtBackend
    from ytmusic_leve.stream import Resolver
    dispatcher.init().sync = False
    api = Api()
    res = Resolver()
    be = QtBackend()
    ctl = PlayerController(api, res, be)
    ctl.set_volume(0)
    tracks = tracks_from(api.watch(VID, limit=3)["tracks"])[:2]
    ctl.play_tracks(tracks, 0)
    qtbot.waitUntil(lambda: ctl.state == "playing" and ctl.position > 500, timeout=60_000)
    ctl.set_sleep_end_of_track()
    dur = be.dur()
    ctl.seek(dur - 2500)
    qtbot.waitUntil(lambda: ctl.state == "paused", timeout=20_000)
    qtbot.wait(1500)
    # parou no fim e deixou a próxima pronta, pausada (Play continua a fila)
    assert ctl.current.track.video_id == tracks[1].video_id and ctl.sleep_remaining() is None
    assert ctl.state == "paused" and be.p.playbackState() != be.p.PlaybackState.PlayingState
    be.stop()
    res.shutdown()
