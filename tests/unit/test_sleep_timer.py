"""Timer de desligamento (relógio e etapas do fade controlados pelo teste)."""
from ytmusic_leve.models import Track


def tr(n):
    return [Track(f"v{i}", f"T{i}", duration=200) for i in range(n)]


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def playing(ctl, n=3):
    api, res, be = ctl._fakes
    ctl.play_tracks(tr(n), 0)
    res.ok("v0"); be.sim_start(200_000)
    return api, res, be


def run_fade(ctl):
    for _ in range(ctl.FADE_STEPS + 1):
        ctl._fade_step()


def test_timer_minutes_fades_pauses_and_restores_volume(ctl):
    clock = Clock()
    ctl.clock = clock
    api, res, be = playing(ctl)
    ctl.set_volume(80)
    seen = []
    ctl.sleep_changed.connect(seen.append)
    ctl.set_sleep_minutes(15)
    assert ctl.sleep_remaining() == 900
    clock.t += 899
    ctl._sleep_tick()
    assert ctl._fade_step_n < 0 and seen[-1] == 1
    clock.t += 2
    ctl._sleep_tick()
    assert ctl._fade_step_n == 0  # fade começou
    ctl._fade_step()
    assert be.volume < 80 and ctl.volume == 80  # só o backend; o slider não muda
    run_fade(ctl)
    assert ("pause",) in be.calls and be.volume == 80 and ctl.sleep_remaining() is None
    assert seen[-1] is None


def test_user_action_during_fade_cancels(ctl):
    clock = Clock()
    ctl.clock = clock
    api, res, be = playing(ctl)
    ctl.set_sleep_minutes(5)
    clock.t += 301
    ctl._sleep_tick()
    ctl._fade_step(); ctl._fade_step()
    ctl.next()  # usuário acordado
    assert ctl.sleep_remaining() is None and be.volume == ctl.volume and ctl._fade_step_n < 0


def test_deadline_while_paused_only_disarms(ctl):
    clock = Clock()
    ctl.clock = clock
    api, res, be = playing(ctl)
    ctl.pause(); be.playing.emit(False)
    ctl.set_sleep_minutes(5)
    clock.t += 400
    ctl._sleep_tick()
    assert ctl.sleep_remaining() is None and ctl._fade_step_n < 0


def test_end_of_track_stops_at_end(ctl):
    api, res, be = playing(ctl)
    ctl.set_sleep_end_of_track()
    be.sim_pos(199_500)
    n = len(res.requests)
    be.ended.emit()
    # a próxima fica pronta, pausada, sem resolver/tocar até o usuário apertar Play
    assert ctl.current.track.video_id == "v1" and ctl.state == "paused"
    assert ctl.sleep_remaining() is None and len(res.requests) == n
    ctl.play()
    assert res.requests[-1] == ("v1", False)


def test_end_of_track_with_repeat_one_still_stops(ctl):
    api, res, be = playing(ctl)
    ctl.cycle_repeat(); ctl.cycle_repeat()
    ctl.set_sleep_end_of_track()
    be.sim_pos(199_500)
    calls = len(be.calls)
    be.ended.emit()
    assert ctl.state == "paused" and ("seek", 0) not in be.calls[calls:]


def test_end_of_track_does_not_block_network_recovery(ctl):
    api, res, be = playing(ctl)
    ctl.set_sleep_end_of_track()
    be.sim_pos(60_000)
    be.ended.emit()  # queda de rede no meio
    assert res.requests[-1] == ("v0", True) and ctl.sleep_remaining() == "track"


def test_cancel_and_rearm(ctl):
    playing(ctl)
    ctl.set_sleep_minutes(30)
    ctl.set_sleep_end_of_track()
    assert ctl.sleep_deadline is None and ctl.sleep_remaining() == "track"
    ctl.cancel_sleep()
    assert ctl.sleep_remaining() is None


def test_deadline_during_loading_still_fades(ctl):
    clock = Clock()
    ctl.clock = clock
    api, res, be = playing(ctl)
    ctl.set_sleep_minutes(5)
    ctl.next()  # agora em "loading"
    ctl.set_sleep_minutes(5)
    clock.t += 301
    ctl._sleep_tick()
    assert ctl._fade_step_n == 0


def test_fade_end_while_loading_pauses_on_start(ctl):
    clock = Clock()
    ctl.clock = clock
    api, res, be = playing(ctl)
    ctl.set_sleep_minutes(5)
    clock.t += 301
    ctl._sleep_tick()
    be.sim_pos(199_500); be.ended.emit()  # faixa acaba no meio do fade -> próxima carregando
    assert ctl.state == "loading"
    run_fade(ctl)
    res.ok("v1")
    assert ("play",) not in be.calls[-2:] and ctl.state == "paused"
    assert be.volume == ctl.volume
