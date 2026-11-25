import time

from ytmusic_leve.models import Track
from ytmusic_leve.stream import StreamInfo


def tr(n, dur=200):
    return [Track(f"v{i}", f"T{i}", duration=dur) for i in range(n)]


def test_play_resolves_and_plays(ctl):
    api, res, be = ctl._fakes
    states = []
    ctl.state_changed.connect(states.append)
    ctl.play_tracks(tr(3), 1)
    assert res.requests[-1] == ("v1", False)
    assert ctl.state == "loading"
    res.ok("v1")
    assert ("source", "http://s/v1") in be.calls and be.calls[-1] == ("play",)
    be.sim_start()
    assert ctl.state == "playing"
    assert states == ["loading", "playing"]


def test_stale_resolution_is_ignored(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(3), 0)
    ctl.next()  # agora espera v1
    res.ok("v0")  # chega atrasado
    assert be.source is None
    res.ok("v1")
    assert be.source == "http://s/v1"


def test_natural_end_advances(ctl, qtbot):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(2), 0)
    res.ok("v0"); be.sim_start(200_000); be.sim_pos(199_000)
    be.ended.emit()
    assert ctl.current.track.video_id == "v1"
    assert res.requests[-1] == ("v1", False)


def test_premature_end_recovers_then_gives_up(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(2), 0)
    res.ok("v0"); be.sim_start(200_000); be.sim_pos(60_000)
    be.ended.emit()  # queda de rede vira EndOfMedia
    assert res.requests[-1] == ("v0", True) and ctl.current.track.video_id == "v0"
    res.ok("v0")
    be.loaded.emit()
    assert ("seek", 60_000) in be.calls  # volta para onde parou
    be.playing.emit(True); be.sim_pos(61_000); be.ended.emit()
    assert res.requests[-1] == ("v0", True)
    res.ok("v0"); be.loaded.emit(); be.playing.emit(True); be.sim_pos(62_000); be.ended.emit()
    assert ctl.current.track.video_id == "v1"  # depois de 2 recuperações, segue


def test_error_triggers_recovery(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(2), 0)
    res.ok("v0"); be.sim_start(); be.sim_pos(5000)
    be.failed.emit("403")
    assert res.requests[-1] == ("v0", True)


def test_resolve_failure_skips_and_stops_after_three(ctl, qtbot):
    api, res, be = ctl._fakes
    msgs = []
    ctl.message.connect(msgs.append)
    ctl.play_tracks(tr(5), 0)
    res.fail("v0")
    qtbot.waitUntil(lambda: res.requests[-1][0] == "v1", timeout=3000)
    res.fail("v1")
    qtbot.waitUntil(lambda: res.requests[-1][0] == "v2", timeout=3000)
    res.fail("v2")
    qtbot.wait(1500)
    assert res.requests[-1][0] == "v2" and ctl.state == "paused"
    assert len(msgs) == 3


def test_repeat_one_restarts_same(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(2), 0)
    ctl.cycle_repeat(); ctl.cycle_repeat()
    assert ctl.queue.repeat == "one"
    res.ok("v0"); be.sim_start(200_000); be.sim_pos(199_500)
    be.ended.emit()
    assert ctl.current.track.video_id == "v0" and be.calls[-2:] == [("seek", 0), ("play",)]


def test_autoplay_at_end_extends_queue(ctl):
    api, res, be = ctl._fakes
    api.watch_result = {"tracks": [{"videoId": "v0", "title": "dup"}, {"videoId": "n1", "title": "N1"}]}
    ctl.play_tracks(tr(1), 0)
    res.ok("v0"); be.sim_start(200_000); be.sim_pos(199_500)
    be.ended.emit()
    assert api.watch_calls[-1] == ("v0", None, True, False)
    assert [e.track.video_id for e in ctl.queue.entries] == ["v0", "n1"]
    assert ctl.current.track.video_id == "n1"


def test_autoplay_empty_goes_idle(ctl):
    api, res, be = ctl._fakes
    api.watch_result = {"tracks": []}
    ctl.play_tracks(tr(1), 0)
    res.ok("v0"); be.sim_start(); be.sim_pos(199_500); be.ended.emit()
    assert ctl.state == "idle"


def test_prev_restarts_after_3s(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(3), 1)
    res.ok("v1"); be.sim_start(); be.sim_pos(10_000)
    ctl.prev()
    assert be.calls[-1] == ("seek", 0) and ctl.current.track.video_id == "v1"
    be.sim_pos(1000)
    ctl.prev()
    assert ctl.current.track.video_id == "v0"


def test_pause_resume_and_expired_url(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(2), 0)
    res.ok("v0"); be.sim_start(); be.sim_pos(30_000)
    ctl.toggle()
    assert be.calls[-1] == ("pause",)
    be.playing.emit(False)
    assert ctl.state == "paused"
    ctl.toggle()
    assert be.calls[-1] == ("play",)
    be.playing.emit(True)
    ctl.pause(); be.playing.emit(False)
    ctl._stream = StreamInfo("v0", "http://s/v0", time.time() + 60)  # quase expirada
    ctl.toggle()
    assert res.requests[-1] == ("v0", False)  # re-resolve (cache do resolver também expira)
    res.ok("v0"); be.loaded.emit()
    assert ("seek", 30_000) in be.calls


def test_preload_after_playing(ctl, qtbot):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(4), 0)
    res.ok("v0"); be.sim_start()
    qtbot.waitUntil(lambda: bool(res.preloads), timeout=5000)
    assert res.preloads[-1] == ["v1", "v2"]


def test_no_preload_if_skipped_quickly(ctl, qtbot):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(4), 0)
    res.ok("v0"); be.sim_start()
    ctl.next()
    qtbot.wait(3500)
    assert res.preloads == []


def test_radio_extends_and_ignores_after_queue_replaced(ctl, qapp):
    from ytmusic_leve import dispatcher
    api, res, be = ctl._fakes
    api.watch_result = {"tracks": [{"videoId": "s", "title": "S"}, {"videoId": "r1", "title": "R1"}]}
    ctl.play_radio(Track("s", "S"))
    assert [e.track.video_id for e in ctl.queue.entries] == ["s", "r1"]
    # resposta atrasada de um rádio antigo não deve mexer na fila nova
    dispatcher.init().sync = False
    try:
        ctl.play_radio(Track("a", "A"))
        ctl.play_tracks(tr(2))
        from PySide6.QtCore import QCoreApplication
        t0 = time.time()
        while time.time() - t0 < 2:
            QCoreApplication.processEvents()
        assert [e.track.video_id for e in ctl.queue.entries] == ["v0", "v1"]
    finally:
        dispatcher.init().sync = True


def test_snapshot_restore_does_not_autoplay(ctl, qapp):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(3), 1)
    res.ok("v1"); be.sim_start(); be.sim_pos(42_000)
    ctl.set_volume(33)
    snap = ctl.snapshot()
    assert "http" not in str(snap["queue"])
    from tests.conftest import FakeApi, FakeBackend, FakeResolver
    from ytmusic_leve.player import PlayerController
    c2 = PlayerController(FakeApi(), FakeResolver(), FakeBackend())
    c2.restore(snap)
    r2 = c2.resolver
    assert c2.current.track.video_id == "v1" and c2.state == "paused" and r2.requests == []
    assert c2.volume == 33
    c2.toggle()
    assert r2.requests == [("v1", False)]
    r2.ok("v1"); c2.backend.loaded.emit()
    assert ("seek", 42_000) in c2.backend.calls


def test_restore_garbage_is_safe(ctl):
    ctl.restore({"queue": "lixo", "index": "x", "volume": "y"})
    assert ctl.current is None


def test_remove_current_starts_next(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(3), 0)
    res.ok("v0"); be.sim_start()
    ctl.remove(0)
    assert ctl.current.track.video_id == "v1" and res.requests[-1] == ("v1", False)
    ctl.clear_queue()
    assert ctl.state == "idle" and ctl.current is None


class RateBackend:
    pass


def ep(i, dur=3600):
    return Track(f"e{i}", f"Ep{i}", duration=dur, is_episode=True)


def test_episode_rate_applies_only_to_episodes(ctl):
    api, res, be = ctl._fakes
    rates = []
    be.set_rate = rates.append
    ctl.set_episode_rate(1.5)
    ctl.play_tracks([ep(0), Track("m", "M", duration=200)], 0)
    res.ok("e0")
    assert rates[-1] == 1.5
    ctl.next()
    res.ok("m")
    assert rates[-1] == 1.0
    ctl.set_episode_rate(9)  # limitado a 2x
    assert ctl.episode_rate == 2.0


def test_episode_resume_and_finish(ctl):
    api, res, be = ctl._fakes
    msgs = []
    ctl.message.connect(msgs.append)
    ctl.play_tracks([ep(0), ep(1)], 0)
    res.ok("e0"); be.sim_start(3_600_000); be.sim_pos(600_000)
    ctl.next()
    assert ctl.ep_progress["e0"] == 600_000
    ctl.prev(); ctl.prev()  # volta ao e0
    assert ctl.current.track.video_id == "e0"
    res.ok("e0"); be.loaded.emit()
    assert ("seek", 600_000) in be.calls and any("Retomando" in m for m in msgs)
    be.playing.emit(True); be.sim_pos(3_599_000); be.ended.emit()
    assert "e0" not in ctl.ep_progress  # ouvido até o fim


def test_episode_near_start_or_end_not_resumed(ctl):
    ctl.ep_progress = {"e0": 10_000, "e1": 3_590_000}
    assert ctl._episode_resume(ep(0)) == 0 and ctl._episode_resume(ep(1)) == 0


def test_snapshot_keeps_rate_and_progress(ctl, qapp):
    ctl.set_episode_rate(1.25)
    ctl.ep_progress = {"e0": 120_000}
    snap = ctl.snapshot()
    from tests.conftest import FakeApi, FakeBackend, FakeResolver
    from ytmusic_leve.player import PlayerController
    c2 = PlayerController(FakeApi(), FakeResolver(), FakeBackend())
    c2.restore(snap)
    assert c2.episode_rate == 1.25 and c2.ep_progress == {"e0": 120_000}


def test_resume_not_overwritten_by_stale_position(ctl):
    api, res, be = ctl._fakes
    ctl.ep_progress = {"e0": 600_000}
    ctl.play_tracks([ep(0)], 0)
    res.ok("e0"); be.loaded.emit()
    be.position.emit(120)  # chega antes do seek valer
    assert ctl.ep_progress["e0"] == 600_000 and ctl.position == 600_000
    be.position.emit(600_500)
    assert ctl.ep_progress["e0"] == 600_500


def test_episode_skipped_near_end_counts_as_heard(ctl):
    api, res, be = ctl._fakes
    ctl.play_tracks([Track("e0", "Ep", duration=None, is_episode=True)], 0)
    res.ok("e0"); be.sim_start(3_600_000); be.sim_pos(3_570_000)
    assert "e0" not in ctl.ep_progress


def test_stream_info_quality_mismatch_is_not_valid():
    import time as _t
    from ytmusic_leve import stream
    info = stream.StreamInfo("v", "u", _t.time() + 3600, quality="high")
    stream.set_quality("low")
    try:
        assert not info.valid()
    finally:
        stream.set_quality("high")
    assert info.valid()


def test_origin_and_user_flags_survive_snapshot(ctl, qapp):
    from tests.conftest import FakeApi, FakeBackend, FakeResolver
    from ytmusic_leve.player import PlayerController
    api, res, be = ctl._fakes
    for shuffle in (False, True):
        ctl.play_tracks(tr(5), 0, origin="Álbum · Moon Music")
        ctl.add([Track("u", "U")])
        if shuffle:
            ctl.toggle_shuffle()
        snap = ctl.snapshot()
        c2 = PlayerController(FakeApi(), FakeResolver(), FakeBackend())
        c2.restore(snap)
        assert c2.origin == "Álbum · Moon Music"
        assert [e.track.video_id for e in c2.queue.entries if e.user] == ["u"]
        assert c2.queue.shuffle == shuffle
        if shuffle:
            ctl.toggle_shuffle()


def test_play_watch_passes_origin(ctl):
    api, res, be = ctl._fakes
    api.watch_result = {"tracks": [{"videoId": "a", "title": "A"}]}
    ctl.play_watch("PL1", radio=True, origin="Rádio · Minha lista")
    assert ctl.origin == "Rádio · Minha lista"


def test_ep_done_and_resume_position(ctl):
    api, res, be = ctl._fakes
    e0 = ep(0)
    ctl.ep_progress = {"e0": 20_000}
    assert ctl.resume_position(e0) == 0          # < 30 s: não oferece "Continuar"
    ctl.ep_progress = {"e0": 600_000}
    assert ctl.resume_position(e0) == 600_000
    ctl.play_tracks([e0, ep(1)], 0)
    res.ok("e0"); be.sim_start(3_600_000); be.sim_pos(3_599_000); be.ended.emit()
    assert "e0" in ctl.ep_done and "e0" not in ctl.ep_progress
    ctl._save_ep_progress("e0", 100_000)        # voltou a ouvir
    assert "e0" not in ctl.ep_done
    for i in range(1100):
        ctl._mark_done(f"x{i}")
    assert len(ctl.ep_done) == 1000 and "x0" not in ctl.ep_done and "x1099" in ctl.ep_done
