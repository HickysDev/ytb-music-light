"""Modo Vídeo: troca música ↔ clipe na fila, posição proporcional, próximas faixas, snapshot e o player de imagem."""
from PySide6.QtCore import QObject, Signal

from tests.unit.test_playback_robust import pc  # noqa: F401
from ytmusic_leve import video as V
from ytmusic_leve.models import Track, make_track

CP = {"videoId": "clip0", "title": "STAY (Official Video)", "length": "2:38",
      "thumbnail": [{"url": "u", "width": 400, "height": 225}]}


def song(i=0, cp=True):
    return make_track({"videoId": f"song{i}", "title": f"Song {i}", "videoType": "MUSIC_VIDEO_TYPE_ATV",
                       "length": "2:21", **({"counterpart": {**CP, "videoId": f"clip{i}"}} if cp else {})})


def test_video_mode_swaps_to_clip_at_proportional_position(pc):
    api, res, be, cache = pc._fakes
    changes = []
    pc.queue_changed.connect(lambda: changes.append(1))
    pc.play_tracks([song(0), song(1)], 0)
    res.ok("song0"); be.sim_start(141_000); be.sim_pos(70_500)       # metade da música
    pc.set_video_mode(True)
    cur = pc.current.track
    assert cur.video_id == "clip0" and cur.twin.video_id == "song0" and changes
    assert abs(pc._resume_pos - 79_000) <= 500                       # metade do clipe (2:38)
    assert pc.state == "loading" and res.requests[-1][0] == "clip0"
    assert pc.queue.upcoming(1)[0].track.video_id == "clip1"          # a próxima já vira clipe (pré-carga certa)
    pc.set_video_mode(False)                                         # volta: a música, de novo proporcional
    assert pc.current.track.video_id == "song0"
    assert pc.queue.upcoming(1)[0].track.video_id == "song1"


def test_paused_track_stays_paused_when_swapping(pc):
    api, res, be, cache = pc._fakes
    pc.play_tracks([song(0)], 0)
    res.ok("song0"); be.sim_start(141_000); be.sim_pos(10_000)
    pc.pause()
    be.playing.emit(False)                                           # o player real avisa a pausa
    assert pc.state == "paused"
    pc.set_video_mode(True)
    assert pc.state == "paused"
    res.ok("clip0")
    assert pc.state == "paused" and "play" not in [c if isinstance(c, str) else c[0] for c in be.calls[-3:]]


def test_song_without_known_clip_asks_and_says_when_there_is_none(pc):
    api, res, be, cache = pc._fakes
    msgs = []
    pc.message.connect(msgs.append)
    pc.play_tracks([song(0, cp=False)], 0)
    res.ok("song0"); be.sim_start(141_000)
    api.watch_result = {"tracks": [{"videoId": "song0", "videoType": "MUSIC_VIDEO_TYPE_ATV"}]}   # sem counterpart
    pc.set_video_mode(True)
    assert api.watch_calls and not pc.video_mode and any("não tem vídeo" in m for m in msgs)
    assert pc.current.track.counterpart is False and pc.current.track.video_id == "song0"


def test_lookup_answer_after_mode_off_is_ignored(pc, monkeypatch):
    api, res, be, cache = pc._fakes
    pending = []
    from ytmusic_leve import dispatcher
    monkeypatch.setattr(dispatcher, "run_async", lambda fn, *a, on_ok=None, on_err=None, **k: pending.append((fn, a, on_ok)))
    pc.play_tracks([song(0, cp=False)], 0)
    res.ok("song0"); be.sim_start(141_000)
    pc.set_video_mode(True)
    pc.set_video_mode(False)                                         # desistiu antes da resposta
    api.watch_result = {"tracks": [{"videoId": "song0", "counterpart": CP}]}
    fn, a, ok = [p for p in pending if p[0] == api.watch][0]
    ok(fn(*a))
    assert pc.current.track.video_id == "song0"                     # não trocou


def test_snapshot_saves_songs_and_song_position(pc):
    api, res, be, cache = pc._fakes
    pc.play_tracks([song(0), song(1)], 0)
    res.ok("song0"); be.sim_start(141_000); be.sim_pos(70_500)
    pc.set_video_mode(True)
    res.ok("clip0"); be.sim_start(158_000); be.sim_pos(79_000)
    snap = pc.snapshot()
    assert [t["v"] for t in snap["queue"]] == ["song0", "song1"]
    assert abs(snap["pos"] - 70_500) <= 500


def test_live_and_episode_never_swap(pc):
    api, res, be, cache = pc._fakes
    live = Track("st", "Station", is_live=True, video_type="MUSIC_VIDEO_TYPE_ATV", counterpart=CP)
    pc.play_tracks([live], 0)
    pc.set_video_mode(True)
    assert pc.current.track.video_id == "st"


# ------------------------------------------------------------------ player de imagem
class FakeVideoPlayer(QObject):
    def __init__(self):
        super().__init__()
        self.calls, self._pos, self._rate, self.source = [], 0, 1.0, None

    def setVideoOutput(self, o):
        pass

    def setSource(self, url):
        self.source = url.toString()
        self.calls.append(("source", self.source))

    def setPosition(self, ms):
        self._pos = ms
        self.calls.append(("seek", ms))

    def position(self):
        return self._pos

    def play(self):
        self.calls.append("play")

    def pause(self):
        self.calls.append("pause")

    def stop(self):
        self.calls.append("stop")

    def setPlaybackRate(self, r):
        self._rate = r

    def playbackRate(self):
        return self._rate


class FakeVideoResolver(QObject):
    resolved = Signal(str, object)

    def __init__(self):
        super().__init__()
        self.reqs = []

    def request(self, vid, force=False):
        self.reqs.append(vid)


def follower(pc):
    fr, fp = FakeVideoResolver(), FakeVideoPlayer()
    return V.VideoFollower(pc, fr, object(), player=fp), fr, fp


def test_follower_follows_audio_and_releases_decoder(pc):
    api, res, be, cache = pc._fakes
    pc.play_tracks([Track("clip0", "Clip", video_type="MUSIC_VIDEO_TYPE_OMV")], 0)
    res.ok("clip0"); be.sim_start(158_000); be.sim_pos(5_000)
    f, fr, fp = follower(pc)
    f.start("clip0")
    fr.resolved.emit("old", "http://x/old")                         # resposta velha: ignorada
    assert fp.source != "http://x/old"
    fr.resolved.emit("clip0", "http://x/v")
    assert fp.source == "http://x/v" and "play" in fp.calls
    fp._pos = 9_000; be.sim_pos(10_000)                              # 1 s atrás: pula
    assert ("seek", 10_150) in fp.calls
    fp._pos = 10_250; be.sim_pos(10_100)                             # pouca deriva: ajuste fino
    assert fp.playbackRate() == 0.95
    pc.seek(60_000)                                                  # seek do usuário: na hora, sem esperar
    assert fp.calls[-1] == ("seek", 60_150) or ("seek", 60_150) in fp.calls
    pc.pause()
    be.playing.emit(False)
    assert fp.calls[-1] == "pause"
    f.stop()
    assert not f.active and ("source", "") in fp.calls               # decodificador e conexão soltos
