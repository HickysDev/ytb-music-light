"""Regressões dos achados da revisão de código."""
import threading
import time

from ytmusic_leve.models import Track
from ytmusic_leve.stream import Resolver, StreamInfo


def tr(n):
    return [Track(f"v{i}", f"T{i}", duration=200) for i in range(n)]


def test_repeat_one_broken_track_skips_instead_of_looping(ctl, qtbot):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(3), 0)
    ctl.cycle_repeat(); ctl.cycle_repeat()  # one
    res.ok("v0"); be.sim_start(); be.sim_pos(5000)
    for _ in range(3):  # falhas até esgotar as recuperações
        be.failed.emit("erro")
        if res.requests[-1] == ("v0", True):
            res.ok("v0"); be.loaded.emit(); be.playing.emit(True)
    qtbot.waitUntil(lambda: ctl.current.track.video_id == "v1", timeout=3000)


def test_three_playback_failures_in_a_row_stop(ctl, qtbot):
    api, res, be = ctl._fakes
    msgs = []
    ctl.message.connect(msgs.append)
    ctl.play_tracks(tr(6), 0)
    for i in range(3):
        vid = f"v{i}"
        qtbot.waitUntil(lambda vid=vid: ctl._waiting_vid == vid, timeout=3000)
        res.ok(vid); be.sim_start()
        for _ in range(3):
            be.failed.emit("x")
            if ctl._waiting_vid:
                res.ok(vid); be.loaded.emit(); be.playing.emit(True)
    qtbot.wait(1200)
    assert ctl.state == "paused" and ctl.current.track.video_id == "v2"


def test_pause_during_loading_is_respected(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(2), 0)
    ctl.toggle()  # pausa enquanto resolve
    assert ctl.state == "paused"
    res.ok("v0")
    assert be.source == "http://s/v0" and ("play",) not in be.calls
    ctl.toggle()
    assert be.calls[-1] == ("play",)


def test_unpause_while_still_loading(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(2), 0)
    ctl.pause()
    ctl.play()
    assert ctl.state == "loading"
    res.ok("v0")
    assert be.calls[-1] == ("play",)


def test_seek_during_loading_is_applied(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(2), 0)
    ctl.seek(90_000)
    res.ok("v0"); be.loaded.emit()
    assert ("seek", 90_000) in be.calls


def test_manual_next_at_end_with_failed_autoplay_keeps_playing_state(ctl):
    api, res, be = ctl._fakes
    api.watch_result = {"tracks": []}
    ctl.play_tracks(tr(1), 0)
    res.ok("v0"); be.sim_start()
    ctl.next()
    assert ctl.state == "playing"
    ctl.pause()
    assert be.calls[-1] == ("pause",)


def test_remove_current_last_track_stops(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(2), 1)
    res.ok("v1"); be.sim_start()
    n = len(res.requests)
    ctl.remove(1)
    assert ctl.state == "idle" and len(res.requests) == n


def test_media_button_dispatch(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(3), 0)
    res.ok("v0"); be.sim_start()
    ctl.media_button("pause")
    assert be.calls[-1] == ("pause",)
    ctl.media_button("next")
    assert ctl.current.track.video_id == "v1"
    ctl.media_button("desconhecido")


def test_forced_request_discards_result_in_progress(qtbot):
    gate = threading.Event()
    n = {"calls": 0}

    def factory(cache_name):
        def extract(vid):
            n["calls"] += 1
            k = n["calls"]
            if k == 1:
                gate.wait(5)
            return StreamInfo(vid, f"http://s/{vid}/{k}", time.time() + 3600)
        return extract

    r = Resolver(factory)
    got = []
    r.resolved.connect(lambda vid, info, err, o: got.append(info.url if info else None))
    r.request("a")
    time.sleep(0.15)
    r.request("a", force=True)  # URL antiga em extração deve ser descartada
    gate.set()
    qtbot.waitUntil(lambda: bool(got), timeout=5000)
    qtbot.wait(300)
    assert got == ["http://s/a/2"]
    r.shutdown()
