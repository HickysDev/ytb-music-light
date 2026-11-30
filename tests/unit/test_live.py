"""Transmissões ao vivo (estações): selo do card, sem cópia local, ■ parar e reconectar no ao vivo."""
import time

from tests.unit.test_playback_robust import pc  # noqa: F401
from ytmusic_leve.models import Track, make_track
from ytmusic_leve.stream import StreamInfo

LIVE_URL = "https://manifest.googlevideo.com/api/manifest/hls_playlist/expire/1/id/x/index.m3u8"


def live_info(vid):
    return StreamInfo(vid, LIVE_URL, time.time() + 3600, None)  # yt-dlp não dá duração para lives


def test_live_badge_is_kept_from_home_items():
    from ytmusicapi.parsers import browsing as B

    from ytmusic_leve import api
    assert getattr(B.parse_song, "_marks_live", False)              # o parser do Início passa a guardar o selo
    assert api.has_live_badge({"subtitleBadges": [{"liveBadgeRenderer": {"label": {"runs": [{"text": "Ao vivo"}]}}}]})
    assert not api.has_live_badge({"subtitleBadges": [{"musicInlineBadgeRenderer": {}}]})
    t = make_track({"videoId": "abc", "title": "Station", "isLive": True})
    assert t.is_live and Track.from_dict(t.to_dict()).is_live


def test_live_stream_is_detected_and_never_cached(pc):
    api, res, be, cache = pc._fakes
    seen = []
    pc.live_changed.connect(seen.append)
    pc.play_tracks([Track("st", "Station")], 0)
    res.resolved.emit("st", live_info("st"), "", "user")
    assert pc.live and pc.current.track.is_live and seen[-1] is True
    assert not any(f[0] == "st" for f in cache.fetches)            # HLS sem fim: não baixa


def test_stop_and_play_reconnects_at_live_edge(pc):
    api, res, be, cache = pc._fakes
    pc.play_tracks([Track("st", "Station", is_live=True)], 0)
    res.resolved.emit("st", live_info("st"), "", "user")
    be.sim_start(0); be.sim_pos(90_000)
    pc.pause()                                                     # ■ parar
    assert pc.state == "paused" and "stop" in [c if isinstance(c, str) else c[0] for c in be.calls]
    n = len(res.requests)
    pc.play()                                                      # ▶ de novo: reconecta, não retoma atrasado
    assert len(res.requests) == n + 1 and pc._resume_pos == 0


def test_live_end_reconnects_instead_of_skipping(pc):
    api, res, be, cache = pc._fakes
    pc.play_tracks([Track("st", "Station", is_live=True), Track("v1", "Next", duration=200)], 0)
    res.resolved.emit("st", live_info("st"), "", "user")
    be.sim_start(0); be.sim_pos(30_000)
    n = len(res.requests)
    be.ended.emit()                                                # a transmissão caiu
    assert pc.current.track.video_id == "st" and len(res.requests) == n + 1 and pc._resume_pos == 0


def test_started_episodes_come_from_local_progress(pc):
    """Episódios começados aqui entram no "Continuar ouvindo" (mais recente primeiro), com % e minutos restantes."""
    pc.ep_progress = {"a": 600_000, "b": 1_200_000, "c": 5_000}
    pc.ep_meta = {v: {"v": v, "t": v.upper(), "d": 3600, "th": [], "e": True} for v in ("a", "b", "c")}
    pc.ep_meta.pop("c")                                   # sem dados ainda: fica de fora (a página busca)
    eps = pc.started_episodes()
    assert [e["videoId"] for e in eps] == ["b", "a"]
    assert eps[0]["progress"] == 33 and eps[0]["progressText"] == "40 min restantes"
    snap = pc.snapshot()
    assert set(snap["ep_meta"]) == {"a", "b"}


def test_episode_meta_fix_points_author_to_the_podcast(pc):
    """Autor de canal (UC…) não abre artista: update_episode_meta põe o id do PODCAST (MPSP…) nas faixas da fila."""
    ep = Track("e1", "Episódio", artists=[{"name": "PeeWeeCast", "id": "UC38DC1kRTWwuGiTgFsFeSAQ"}], is_episode=True)
    pc.play_tracks([ep, Track("m1", "Música", artists=[{"name": "X", "id": "UCx"}])], 0)
    fixed = pc.update_episode_meta({"e1": {"v": "e1", "t": "Episódio", "a": [{"name": "PeeWeeCast", "id": "MPSPOLRB"}]},
                                    "m1": {"v": "m1", "t": "Música", "a": [{"name": "Z", "id": "MPSPzzz"}]}})
    assert fixed == ["e1"]                                              # música não é mexida
    assert pc.queue.entries[0].track.artists[0]["id"] == "MPSPOLRB"
    assert pc.queue.entries[1].track.artists[0]["id"] == "UCx"
    assert pc.ep_meta["e1"]["a"][0]["id"] == "MPSPOLRB"
