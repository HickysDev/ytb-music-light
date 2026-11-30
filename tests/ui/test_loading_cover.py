"""Tela de abertura e capa de carregamento: nada de página vazia "piscando" seções enquanto carrega."""
import threading

import pytest
from PySide6.QtCore import Qt

from tests.ui.test_ui import win  # noqa: F401
from ytmusic_leve import dispatcher
from ytmusic_leve.ui import motion


@pytest.fixture
def on():
    old = motion.mode()
    motion.set_mode("on")
    yield
    motion.set_mode(old)


@pytest.fixture
def async_dispatch():
    d = dispatcher.init()
    d.sync = False
    yield d
    d.sync = True


def gone(w) -> bool:
    import shiboken6
    return not shiboken6.isValid(w) or not w.isVisible()


def lists(page):
    from ytmusic_leve.ui.widgets import TrackList
    return page.findChildren(TrackList)


def test_cover_hides_page_until_fully_built(win, qtbot, on, async_dispatch):
    gate = threading.Event()
    orig = win.api.album
    win.api.album = lambda bid: (gate.wait(3), orig(bid))[1]
    win.navigate("album", "MPREx")
    page = win.page
    cover = page._cover
    assert cover is not None and cover.isVisible()                 # coberta desde o início (sem piscar)
    assert cover.testAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)   # o QSS não pode desligar
    gate.set()
    qtbot.waitUntil(lambda: bool(lists(page)), timeout=3000)
    qtbot.waitUntil(lambda: page._cover is None and gone(cover), timeout=3000)
    assert not getattr(page, "_building", False)                  # só revela com tudo montado


def test_cover_removed_on_error(win, qtbot, on, async_dispatch):
    win.api.album = lambda bid: (_ for _ in ()).throw(RuntimeError("HTTP 500"))
    win.navigate("album", "MPREx")
    qtbot.waitUntil(lambda: "HTTP 500" in win.page.status.text(), timeout=3000)
    assert win.page._cover is None


def test_splash_waits_for_account_then_home(win, qtbot):
    win.start_splash(logged_in=True)
    sp = win._splash
    assert sp.isVisible() and "conta" in sp.status
    win.after_page_built(win.page)                                # Início antigo (antes da conta): não conta
    assert win._splash is sp
    win._on_account_changed(False)                                # conta conferida: recarrega o Início
    qtbot.waitUntil(lambda: win._splash is None, timeout=2000)
    qtbot.waitUntil(lambda: gone(sp), timeout=2000)


def test_splash_logged_out_and_failure(win, qtbot):
    win.start_splash(logged_in=False)
    sp = win._splash
    win.page_failed(win.page)                                     # sem internet: não fica preso
    qtbot.waitUntil(lambda: gone(sp), timeout=2000)


def test_splash_has_time_limit(win, qtbot, monkeypatch):
    from ytmusic_leve.ui import splash
    monkeypatch.setattr(splash, "MAX_MS", 50)
    win.start_splash(logged_in=True)                              # conta nunca responde
    sp = win._splash
    qtbot.waitUntil(lambda: gone(sp), timeout=2000)
