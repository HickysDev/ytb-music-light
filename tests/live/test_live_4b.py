"""Fase 4b ao vivo: loudness real e crossfade real (volume 0)."""
import time

import pytest

from ytmusic_leve.api import Api
from ytmusic_leve.models import tracks_from
from ytmusic_leve.player import gain_for_loudness

pytestmark = pytest.mark.live
VID = "M4uG1MmZVl0"


def test_loudness_real():
    api = Api()
    v = api.loudness(VID)
    assert isinstance(v, float) and -40 < v < 0
    assert gain_for_loudness(v) == 1.0  # -15.8 LUFS: mais baixa que -14, não mexe
    time.sleep(0.7)
    loud = [api.loudness(t["videoId"]) for t in api.search("skrillex bangarang", "songs")[:3]]
    assert any(x is not None for x in loud)


def test_real_crossfade(qtbot, qapp):
    from PySide6.QtMultimedia import QMediaPlayer
    from ytmusic_leve import dispatcher
    from ytmusic_leve.player import DualBackend, PlayerController
    from ytmusic_leve.stream import Resolver
    dispatcher.init().sync = False
    api = Api()
    res = Resolver()
    be = DualBackend()
    ctl = PlayerController(api, res, be)
    ctl.set_volume(0)
    ctl.set_normalize(True)
    ctl.set_crossfade(3)
    tracks = tracks_from(api.watch(VID, limit=5)["tracks"])[:3]
    ctl.play_tracks(tracks, 0)
    qtbot.waitUntil(lambda: ctl.state == "playing" and ctl.position > 500, timeout=60_000)
    nxt = tracks[1].video_id
    qtbot.waitUntil(lambda: res.cached(nxt) is not None, timeout=60_000)  # preload
    first = be.active
    ctl.seek(be.dur() - 6000)
    qtbot.waitUntil(lambda: ctl.current.track.video_id == nxt, timeout=10_000)
    assert be.active is not first and len(be.players) == 2
    overlap = []

    def both_playing():
        PS = QMediaPlayer.PlaybackState.PlayingState
        if first.p.playbackState() == PS and be.active.p.playbackState() == PS:
            overlap.append(True)
        return bool(overlap)

    qtbot.waitUntil(both_playing, timeout=5000)
    qtbot.waitUntil(lambda: not be.fading, timeout=8000)
    assert first.p.playbackState() != QMediaPlayer.PlaybackState.PlayingState
    qtbot.waitUntil(lambda: ctl.state == "playing" and ctl.position > 1000, timeout=10_000)
    assert ctl.current.track.video_id == nxt
    be.stop()
    res.shutdown()
