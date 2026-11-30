"""Reprodução resistente a falhas: cópia local do áudio, espera pelo download, tentativas com atraso e cliente alternado."""
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PySide6.QtCore import QObject, Signal

from tests.conftest import FakeApi, FakeBackend, FakeResolver
from ytmusic_leve import player as P
from ytmusic_leve.models import Track
from ytmusic_leve.stream import StreamInfo


# ================================================================ AudioCache contra um servidor HTTP local
class Server:
    def __init__(self, data: bytes):
        self.data = data
        self.mode = "ok"           # ok | 403 | norange
        self.fail_next = 0         # próximos N blocos respondem 500
        self.hits = 0
        srv = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                srv.hits += 1
                if srv.mode == "403":
                    self.send_response(403); self.end_headers(); return
                if srv.fail_next > 0:
                    srv.fail_next -= 1
                    self.send_response(500); self.end_headers(); return
                rng = self.headers.get("Range", "")
                if srv.mode == "norange" or not rng:
                    self.send_response(200); self.send_header("Content-Length", str(len(srv.data)))
                    self.end_headers(); self.wfile.write(srv.data); return
                a, b = rng.split("=")[1].split("-")
                a, b = int(a), min(int(b), len(srv.data) - 1)
                chunk = srv.data[a:b + 1]
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {a}-{b}/{len(srv.data)}")
                self.send_header("Content-Length", str(len(chunk)))
                self.end_headers()
                self.wfile.write(chunk)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def url(self):
        return f"http://127.0.0.1:{self.httpd.server_address[1]}/videoplayback?itag=251&clen={len(self.data)}&mime=audio%2Fwebm"

    def close(self):
        self.httpd.shutdown()


@pytest.fixture
def server():
    s = Server(bytes(range(256)) * 9000)  # ~2,3 MB = 3 blocos de 1 MiB
    yield s
    s.close()


@pytest.fixture
def cache(tmp_path, monkeypatch):
    from ytmusic_leve import audio_cache as A
    monkeypatch.setattr(A, "RETRY_DELAYS", (0.01, 0.01, 0.01, 0.01))
    c = A.AudioCache(tmp_path / "ac")
    yield c
    c.shutdown()


def info(url, vid="v0", q="high"):
    return StreamInfo(vid, url, time.time() + 3600, 200, {}, q)


def wait_signal(qtbot, sig, timeout=10000):
    got = []
    sig.connect(lambda *a: got.append(a))
    qtbot.waitUntil(lambda: bool(got), timeout=timeout)
    return got[0]


def test_cache_downloads_whole_file_in_chunks(qtbot, cache, server):
    cache.fetch("v0", info(server.url()), "current")
    assert cache.path("v0", "high") is None                      # .part não conta como pronto
    vid, path = wait_signal(qtbot, cache.ready)
    assert vid == "v0" and open(path, "rb").read() == server.data and server.hits == 3
    assert cache.path("v0", "high") == path


def test_cache_retries_failed_chunk(qtbot, cache, server):
    server.fail_next = 2
    cache.fetch("v0", info(server.url()))
    _vid, path = wait_signal(qtbot, cache.ready)
    assert open(path, "rb").read() == server.data


def test_cache_403_and_no_range_fail_without_file(qtbot, cache, server):
    server.mode = "403"
    cache.fetch("v0", info(server.url()))
    assert wait_signal(qtbot, cache.failed) == ("v0", "403")
    server.mode = "norange"                                      # 200 ignorando o Range: nunca mistura bytes
    cache.fetch("v1", info(server.url(), "v1"))
    assert wait_signal(qtbot, cache.failed)[0] == "v1"
    assert cache.path("v0", "high") is None and cache.path("v1", "high") is None


def test_cache_one_job_per_track(qtbot, cache, server):
    cache.fetch("v0", info(server.url()), "preload")
    cache.fetch("v0", info(server.url()), "current")             # mesmo formato: só sobe a prioridade
    wait_signal(qtbot, cache.ready)
    qtbot.wait(100)
    assert server.hits == 3


def test_cache_lru_keeps_pinned_and_skips_open(tmp_path):
    from ytmusic_leve.audio_cache import AudioCache
    root = tmp_path / "ac"
    root.mkdir()
    for i, vid in enumerate(("a", "b", "c")):
        p = root / f"{vid}.high.webm"
        p.write_bytes(b"x" * 1000)
        import os
        os.utime(p, (1000 + i, 1000 + i))
    (root / "z.high.webm.part").write_bytes(b"y" * 10)           # sobra de sessão anterior: apagada
    c = AudioCache(root, limit=10_000)
    assert not (root / "z.high.webm.part").exists()
    c.limit = 2000                                               # precisa apagar 1 dos 3
    c.pin(["a"])
    c.cleanup()
    assert (root / "a.high.webm").exists() and (root / "c.high.webm").exists() and not (root / "b.high.webm").exists()


# ================================================================ player com cache falso
class FakeCache(QObject):
    ready = Signal(str, str)
    failed = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.files, self.fetches, self.active, self.discards, self.pins = {}, [], set(), [], []

    def path(self, vid, quality):
        return self.files.get(vid)

    def touch(self, path):
        pass

    def fetch(self, vid, info, priority="preload"):
        self.fetches.append((vid, priority))
        self.active.add(vid)

    def downloading(self, vid):
        return vid in self.active

    def pin(self, vids):
        self.pins.append(list(vids))

    def discard(self, vid):
        self.discards.append(vid)
        self.files.pop(vid, None)

    def finish(self, vid, path="C:/tmp/x.webm"):
        self.active.discard(vid)
        self.files[vid] = path
        self.ready.emit(vid, path)


@pytest.fixture
def pc(qapp, sync_dispatch):
    api, res, be, cache = FakeApi(), FakeResolver(), FakeBackend(), FakeCache()
    c = P.PlayerController(api, res, be, cache=cache)
    c._fakes = (api, res, be, cache)
    return c


def tr(n):
    return [Track(f"v{i}", f"T{i}", duration=200) for i in range(n)]


def test_track_on_disk_plays_without_network(pc):
    api, res, be, cache = pc._fakes
    cache.files["v0"] = "C:/cache/v0.high.webm"
    pc.play_tracks(tr(2), 0)
    assert res.requests == [] and be.source.startswith("file:///") and pc._stream.local


def test_streaming_track_is_downloaded_and_failure_continues_from_disk(pc):
    api, res, be, cache = pc._fakes
    pc.play_tracks(tr(2), 0)
    res.ok("v0"); be.sim_start(200_000); be.sim_pos(80_000)
    assert ("v0", "current") in cache.fetches                     # baixa enquanto toca
    cache.finish("v0", "C:/cache/v0.high.webm")
    n = len(res.requests)
    be.failed.emit("Demuxing failed")                             # cai no meio
    assert be.source.startswith("file:///") and len(res.requests) == n   # sem re-resolver
    be.loaded.emit()
    assert ("seek", 80_000) in be.calls and pc.current.track.video_id == "v0"


def test_failure_waits_for_download_then_plays_local(pc, qtbot, monkeypatch):
    monkeypatch.setattr(P, "DOWNLOAD_WAIT_MS", 150)
    api, res, be, cache = pc._fakes
    pc.play_tracks(tr(2), 0)
    res.ok("v0"); be.sim_start(200_000); be.sim_pos(30_000)
    n = len(res.requests)
    be.ended.emit()                                               # fim prematuro com o download a meio
    assert pc.state == "loading" and len(res.requests) == n
    pc.prefetch("v0")                                             # hover na própria faixa não atrapalha
    res.resolved.emit("v0", StreamInfo("v0", "http://url", time.time() + 3600, 200), "", "preload")
    assert pc.state == "loading" and be.source == "http://s/v0"
    cache.finish("v0", "C:/cache/v0.high.webm")
    assert be.source.startswith("file:///")
    be.loaded.emit(); be.playing.emit(True)
    qtbot.wait(300)                                               # o timeout de 150 ms já passou: sem efeito
    assert pc.state == "playing" and len(res.requests) == n and be.source.startswith("file:///")


def test_download_failure_during_wait_recovers_now(pc):
    api, res, be, cache = pc._fakes
    pc.play_tracks(tr(2), 0)
    res.ok("v0"); be.sim_start(); be.sim_pos(30_000)
    be.failed.emit("Demuxing failed")
    cache.active.discard("v0")
    cache.failed.emit("v0", "403")
    assert res.requests[-1] == ("v0", True)


def test_broken_local_file_is_discarded_not_looped(pc):
    api, res, be, cache = pc._fakes
    cache.files["v0"] = "C:/cache/v0.high.webm"
    pc.play_tracks(tr(2), 0)
    be.sim_start(); be.sim_pos(10_000)
    be.failed.emit("Demuxing failed")
    assert cache.discards == ["v0"] and res.requests[-1] == ("v0", True)


def test_recover_waits_and_alternates_client(pc, qtbot, monkeypatch):
    monkeypatch.setattr(P, "RECOVER_DELAYS_MS", (0, 120, 120))
    api, res, be, cache = pc._fakes
    msgs = []
    pc.message.connect(msgs.append)
    pc.play_tracks(tr(2), 0)
    res.ok("v0"); be.sim_start(); be.sim_pos(5000)
    cache.active.clear()
    be.failed.emit("403")
    assert res.requests[-1] == ("v0", True) and res.alts[-1] is False   # 1ª: na hora, cliente rápido
    res.ok("v0"); be.loaded.emit(); be.playing.emit(True)
    cache.active.clear()                                                # sem download em andamento
    n = len(res.requests)
    be.failed.emit("403")
    assert len(res.requests) == n and msgs                              # 2ª: espera e avisa
    qtbot.waitUntil(lambda: len(res.requests) == n + 1, timeout=1000)
    assert res.alts[-1] is True                                         # …com o outro cliente


def test_stale_recover_timer_does_nothing_after_track_change(pc, qtbot, monkeypatch):
    monkeypatch.setattr(P, "RECOVER_DELAYS_MS", (0, 120))
    api, res, be, cache = pc._fakes
    pc.play_tracks(tr(3), 0)
    res.ok("v0"); be.sim_start(); be.sim_pos(5000)
    be.failed.emit("x")
    res.ok("v0"); be.loaded.emit(); be.playing.emit(True)
    be.failed.emit("x")                                                 # 2ª tentativa agendada…
    pc.next()                                                           # …mas o usuário trocou de faixa
    qtbot.wait(250)
    assert all(v != "v0" for v, _ in res.requests[-1:]) and pc.current.track.video_id == "v1"


def test_next_tracks_are_downloaded_but_not_episodes(pc):
    api, res, be, cache = pc._fakes
    ep = Track("e1", "Ep", duration=3000)
    ep.is_episode = True
    pc.play_tracks([tr(1)[0], Track("v1", "T1", duration=200), ep], 0)
    res.cache = {"v1": StreamInfo("v1", "http://s/v1", time.time() + 3600, 200)}
    pc.preload_upcoming()
    assert ("v1", "preload") in cache.fetches and not any(v == "e1" for v, _ in cache.fetches)


def test_resolved_preload_of_wanted_track_is_downloaded(pc):
    api, res, be, cache = pc._fakes
    pc.play_tracks(tr(3), 0)
    res.ok("v0"); be.sim_start()
    pc.preload_upcoming()
    res.resolved.emit("v2", StreamInfo("v2", "http://s/v2", time.time() + 3600, 200), "", "preload")
    assert ("v2", "preload") in cache.fetches


def test_resolver_passes_alt_only_to_extractors_that_accept_it(qtbot):
    from ytmusic_leve.stream import Resolver
    seen = []

    def new_factory(name):
        def extract(vid, alt=False):
            seen.append(("novo", vid, alt))
            return StreamInfo(vid, "u", time.time() + 3600)
        return extract

    def old_factory(name):
        def extract(vid):
            seen.append(("antigo", vid))
            return StreamInfo(vid, "u", time.time() + 3600)
        return extract
    for fac in (new_factory, old_factory):
        r = Resolver(fac)
        got = []
        r.resolved.connect(lambda *a: got.append(a))
        r.request("x", force=True, alt=True)
        qtbot.waitUntil(lambda: bool(got), timeout=3000)
        r.shutdown()
    assert ("novo", "x", True) in seen and ("antigo", "x") in seen


def test_resume_seek_is_repeated_if_first_one_is_lost(pc):
    """Arquivo local: o 1º "loaded" chega ainda abrindo e o seek se perde; o seguinte refaz o seek."""
    api, res, be, cache = pc._fakes
    pc.play_tracks(tr(2), 0)
    res.ok("v0"); be.sim_start(200_000); be.sim_pos(167_000)
    cache.finish("v0", "C:/cache/v0.high.webm")
    be.failed.emit("Demuxing failed")
    be.loaded.emit()                              # 1º aviso: seek…
    be._pos = 0                                   # …que o player perdeu
    be.loaded.emit()                              # 2º aviso: pula de novo
    assert [c for c in be.calls if c[0] == "seek"][-2:] == [("seek", 167_000), ("seek", 167_000)]
    be._pos = 167_000
    n = len(be.calls)
    be.loaded.emit()                              # já está no lugar: não pula outra vez
    assert not any(c[0] == "seek" for c in be.calls[n:])


def test_user_seek_right_after_local_switch_wins(pc):
    api, res, be, cache = pc._fakes
    pc.play_tracks(tr(2), 0)
    res.ok("v0"); be.sim_start(200_000); be.sim_pos(100_000)
    cache.finish("v0", "C:/cache/v0.high.webm")
    be.failed.emit("Demuxing failed")             # troca para o disco; retomada em 100 s pendente
    pc.seek(30_000)                               # usuário arrasta a barra antes do "loaded"
    be.loaded.emit()
    assert [c for c in be.calls if c[0] == "seek"][-1] == ("seek", 30_000)


def test_new_format_never_continues_old_part(qtbot, cache, server):
    from ytmusic_leve import audio_cache as A
    root = cache.root
    (root / "v0.high.250.webm.part").write_bytes(b"Z" * 500_000)   # sobra de outro formato
    cache.fetch("v0", info(server.url()))                            # itag 251
    _vid, path = wait_signal(qtbot, cache.ready)
    assert open(path, "rb").read() == server.data


def test_playing_episode_gets_local_safety_copy_and_survives_a_cut(pc):
    """O episódio que está tocando também é copiado (tamanho razoável) e, se o stream cair, continua do arquivo."""
    api, res, be, cache = pc._fakes
    ep = Track("e1", "Episódio", duration=4200, is_episode=True)
    pc.play_tracks([ep], 0)
    big = StreamInfo("e1", "http://s/e1?clen=70000000", time.time() + 3600, 4200)
    res.resolved.emit("e1", big, "", "user")
    be.sim_start(4_200_000); be.sim_pos(1_000_000)
    assert ("e1", "current") in cache.fetches                       # baixa enquanto toca
    cache.finish("e1", "C:/cache/e1.high.webm")
    n = len(res.requests)
    be.failed.emit("Demuxing failed")                               # o YouTube cortou
    assert be.source.startswith("file:///") and len(res.requests) == n   # sem re-resolver, sem aviso


def test_huge_episode_is_not_copied(pc):
    api, res, be, cache = pc._fakes
    pc.play_tracks([Track("e2", "Maratona", duration=30000, is_episode=True)], 0)
    res.resolved.emit("e2", StreamInfo("e2", "http://s/e2?clen=900000000", time.time() + 3600, 30000), "", "user")
    assert not any(f[0] == "e2" for f in cache.fetches)
