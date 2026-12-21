import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("YTML_DATA_DIR", tempfile.mkdtemp(prefix="ytml-test-"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from PySide6.QtCore import QObject, Signal  # noqa: E402

from ytmusic_leve.stream import StreamInfo  # noqa: E402


import gc  # noqa: E402

gc.disable()  # como no app (main_thread_gc): o GC não pode rodar em thread de trabalho e destruir objetos Qt


@pytest.fixture(autouse=True)
def _gc_on_main_thread():
    yield
    # tarefas de thread de um teste não podem entregar resultado durante o PRÓXIMO teste
    from PySide6.QtCore import QCoreApplication
    from ytmusic_leve import dispatcher
    if dispatcher.DISPATCHER is not None:
        dispatcher.DISPATCHER.pool.waitForDone(5000)
        for _ in range(3):
            QCoreApplication.processEvents()
    gc.collect()  # coleta entre testes, no thread principal


@pytest.fixture(autouse=True)
def _motion_off():
    """Testes determinísticos: animações desligadas (os testes de motion ligam explicitamente)."""
    from ytmusic_leve.ui import motion
    old = motion.mode()
    motion.set_mode("off")
    yield
    motion.set_mode(old)


def pytest_configure(config):
    config.addinivalue_line("markers", "live: precisa de rede (YouTube real)")
    config.addinivalue_line("markers", "live_auth: precisa de rede e da conta logada (opt-in)")


class FakeBackend(QObject):
    position = Signal(int)
    duration = Signal(int)
    ended = Signal()
    loaded = Signal()
    failed = Signal(str)
    playing = Signal(bool)

    def __init__(self):
        super().__init__()
        self.calls = []
        self.source = None
        self._pos = 0
        self._dur = 0
        self.volume = None
        self.muted = False

    def set_source(self, url):
        self.calls.append(("source", url))
        self.source = url
        self._pos = 0

    def play(self):
        self.calls.append(("play",))

    def pause(self):
        self.calls.append(("pause",))

    def stop(self):
        self.calls.append(("stop",))

    def seek(self, ms):
        self.calls.append(("seek", ms))
        self._pos = ms

    def pos(self):
        return self._pos

    def dur(self):
        return self._dur

    def set_volume(self, v):
        self.volume = v

    def set_muted(self, m):
        self.muted = m

    def set_rate(self, r):
        pass

    def set_gain(self, g):
        self.calls.append(("gain", round(g, 3)))

    def set_ramp(self, r):
        self.ramp = r

    def crossfade_to(self, url, seconds, gain=1.0):
        self.calls.append(("crossfade", url, seconds, round(gain, 3)))
        self.source = url
        self._pos = 0

    # simulação
    def sim_start(self, dur_ms=200_000):
        self._dur = dur_ms
        self.loaded.emit()
        self.duration.emit(dur_ms)
        self.playing.emit(True)

    def sim_pos(self, ms):
        self._pos = ms
        self.position.emit(ms)


class FakeResolver(QObject):
    resolved = Signal(str, object, str, str)

    def __init__(self):
        super().__init__()
        self.requests = []
        self.preloads = []

    def request(self, vid, force=False, alt=False, rebuild=False):
        self.requests.append((vid, force))
        self.alts = getattr(self, "alts", []) + [alt]

    def preload(self, ids):
        self.preloads.append(list(ids))

    def warm(self, user_vid, preload_vid):
        self.warms = getattr(self, "warms", []) + [(user_vid, preload_vid)]

    def prefetch(self, vid):
        self.prefetches = getattr(self, "prefetches", []) + [vid]

    def invalidate(self, vid=None):
        pass

    def cached(self, vid):
        return self.cache.get(vid) if hasattr(self, "cache") else None

    def ok(self, vid, ttl=3600 * 3):
        self.resolved.emit(vid, StreamInfo(vid, f"http://s/{vid}", time.time() + ttl, 200), "", "user")

    def fail(self, vid, msg="Faixa indisponível."):
        self.resolved.emit(vid, None, msg, "user")


class FakeApi:
    def __init__(self):
        self.watch_calls = []
        self.watch_result = {"tracks": []}

    def loudness(self, video_id):
        return getattr(self, "loud", {}).get(video_id)

    def watch(self, video_id=None, playlist_id=None, radio=False, shuffle=False, limit=25):
        self.watch_calls.append((video_id, playlist_id, radio, shuffle))
        return self.watch_result


@pytest.fixture
def sync_dispatch(qapp):
    from ytmusic_leve import dispatcher
    d = dispatcher.init()
    d.sync = True
    yield d
    d.sync = False


@pytest.fixture(params=["direto", "dual"])
def ctl(request, qapp, sync_dispatch):
    """Toda a suíte do controlador roda com o backend simples E com o DualBackend (crossfade 0):
    prova que o DualBackend é um repasse fiel quando o crossfade está desligado."""
    from ytmusic_leve.player import DualBackend, PlayerController
    api, res, be = FakeApi(), FakeResolver(), FakeBackend()
    if request.param == "dual":
        made = iter([be])
        backend = DualBackend(make=lambda: next(made, None) or FakeBackend())
    else:
        backend = be
    c = PlayerController(api, res, backend)
    c._fakes = (api, res, be)
    return c



@pytest.fixture(autouse=True)
def _short_recovery(monkeypatch):
    """Testes antigos: 2 recuperações sem espera (o comportamento de antes). Testes novos sobrescrevem."""
    from ytmusic_leve import player
    monkeypatch.setattr(player, "RECOVER_DELAYS_MS", (0, 0))
