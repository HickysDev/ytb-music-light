"""Carregamento rápido: aquecimento na abertura, pré-carga pelo mouse e cliente rápido com reserva."""
import sys
import threading
import time
import types

from tests.unit.test_resolver import collect, make_factory
from ytmusic_leve import stream
from ytmusic_leve.models import Track
from ytmusic_leve.stream import WARMUP_PRELOAD, WARMUP_USER, Resolver


def by_worker(log, worker):
    return [v for name, v in log if name.endswith(worker)]


def test_warm_idle_extracts_on_both_workers(qtbot):
    log = []
    r = Resolver(make_factory(log=log))
    got = collect(r)
    r.warm("cur", "nxt")
    qtbot.waitUntil(lambda: {g[0] for g in got} == {"cur", "nxt"}, timeout=3000)
    assert by_worker(log, "user") == ["cur"] and by_worker(log, "preload") == ["nxt"]
    r.request("cur")
    assert got[-1] == ("cur", True, "", "cache")   # a faixa restaurada já toca do cache
    r.shutdown()


def test_warm_without_restored_track_extracts_nothing(qtbot):
    """Nada restaurado: o aquecimento só prepara os extratores (importa o yt-dlp). Sem extração de teste (custava
    ~15 s de CPU a cada abertura) e sem tirar a vez de pedidos reais."""
    gate = threading.Event()
    log = []
    r = Resolver(make_factory(log=log, gate=gate))
    got = collect(r)
    r.request("a")              # rodando (worker preso no gate)
    time.sleep(0.1)
    r.request("b")              # na fila: substitui a como pedido atual
    r.warm(WARMUP_USER, WARMUP_PRELOAD)
    gate.set()
    qtbot.waitUntil(lambda: any(g[0] == "b" for g in got), timeout=3000)
    qtbot.wait(200)
    assert WARMUP_USER not in by_worker(log, "user") and WARMUP_PRELOAD not in by_worker(log, "preload")
    r.request("c")              # e o extrator preparado atende o pedido real normalmente
    qtbot.waitUntil(lambda: any(g[0] == "c" and g[1] for g in got), timeout=3000)
    r.shutdown()


def test_warm_with_request_running_keeps_its_result(qtbot):
    gate = threading.Event()
    log = []
    r = Resolver(make_factory(log=log, gate=gate))
    got = collect(r)
    r.request("a")
    time.sleep(0.1)
    r.warm("cur", "nxt")
    gate.set()
    qtbot.waitUntil(lambda: any(g[0] == "a" and g[1] for g in got), timeout=3000)
    qtbot.wait(150)
    assert by_worker(log, "user") == ["a"]
    r.shutdown()


def test_request_after_warm_started_still_resolves(qtbot):
    gate = threading.Event()
    r = Resolver(make_factory(gate=gate))
    got = collect(r)
    r.warm("w", "p")
    time.sleep(0.1)
    r.request("x")
    gate.set()
    qtbot.waitUntil(lambda: any(g[0] == "x" and g[1] for g in got), timeout=3000)
    r.shutdown()


def test_prefetch_goes_first_and_keeps_only_latest_hover(qtbot):
    gate = threading.Event()
    log = []
    r = Resolver(make_factory(log=log, gate=gate))
    got = collect(r)
    r.preload(["p1", "p2"])     # p1 rodando, p2 na fila
    time.sleep(0.1)
    r.prefetch("h1")
    r.prefetch("h2")            # o mouse foi para outra faixa: h1 sai
    gate.set()
    qtbot.waitUntil(lambda: any(g[0] == "p2" for g in got), timeout=3000)
    assert by_worker(log, "preload") == ["p1", "h2", "p2"]
    r.prefetch("h2")            # já em cache: nada
    r.prefetch("p1")
    qtbot.wait(150)
    assert by_worker(log, "preload") == ["p1", "h2", "p2"]
    r.shutdown()


def test_controller_warm_uses_restored_queue_and_skips_after_play(ctl):
    c = ctl
    tr = [Track(f"v{i}", f"T{i}", duration=200) for i in range(3)]
    c.restore({"queue": [t.to_dict() for t in tr], "index": 1})
    c.warm()
    assert c.resolver.warms[-1] == ("v1", "v2")
    c.queue.clear()
    c.warm()
    assert c.resolver.warms[-1] == (WARMUP_USER, WARMUP_PRELOAD)
    c.play_tracks(tr, 0)
    n = len(c.resolver.warms)
    c.warm()
    assert len(c.resolver.warms) == n   # já houve pedido de tocar: não aquece


def test_controller_warm_single_track_does_not_reuse_current_id(ctl):
    c = ctl
    t = Track("solo", "S", duration=200)
    c.restore({"queue": [t.to_dict()], "index": 0, "repeat": "all"})
    c.warm()
    assert c.resolver.warms[-1] == ("solo", WARMUP_PRELOAD)


def test_tracklist_hover_emits_after_dwell_and_not_after_leave(qtbot):
    from PySide6.QtCore import QEvent
    from ytmusic_leve.ui.widgets import TrackList
    tl = TrackList()
    qtbot.addWidget(tl)
    tl.set_tracks([Track(f"v{i}", f"T{i}", duration=200) for i in range(3)])
    seen = []
    tl.hovered.connect(seen.append)
    tl.entered.emit(tl.model_.index(1))
    qtbot.wait(120)
    tl.entered.emit(tl.model_.index(2))   # mudou de linha: reinicia
    qtbot.wait(380)
    assert seen == [2]
    tl.entered.emit(tl.model_.index(0))
    tl.leaveEvent(QEvent(QEvent.Type.Leave))
    qtbot.wait(380)
    assert seen == [2]


def test_extractor_uses_fast_client_then_fallback_once(monkeypatch, tmp_path):
    made = []

    class FakeYDL:
        def __init__(self, params):
            self.params = dict(params)
            self.fast = "extractor_args" in params
            self.format_selector = None
            self.calls = 0
            made.append(self)

        def build_format_selector(self, f):
            return f

        def extract_info(self, url, download=False):
            self.calls += 1
            if "gone" in url:
                raise RuntimeError("ERROR: [youtube] gone: Video unavailable")
            if self.fast and "bad" in url:
                raise RuntimeError("cliente recusou")
            return {"url": f"https://x/videoplayback?expire={int(time.time()) + 7200}", "duration": 10}

    monkeypatch.setitem(sys.modules, "yt_dlp", types.SimpleNamespace(YoutubeDL=FakeYDL))
    monkeypatch.setattr(stream, "sub_dir", lambda name: tmp_path)
    ex = stream.ytdlp_extractor("t")
    assert ex("good").url.startswith("https://x/")
    assert len(made) == 1 and made[0].params["extractor_args"]["youtube"]["player_client"] == ["visionos"]
    ex("bad1")
    ex("bad2")
    assert len(made) == 2 and "extractor_args" not in made[1].params and made[1].calls == 2
    import pytest
    with pytest.raises(RuntimeError):
        ex("gone")                          # indisponível: não tenta o cliente lento
    assert made[1].calls == 2
    stream.set_quality("low")
    try:
        ex("bad3")
        assert made[0].format_selector == stream.QUALITY_FORMATS["low"]
        assert made[1].format_selector == stream.QUALITY_FORMATS["low"]
    finally:
        stream.set_quality("high")
