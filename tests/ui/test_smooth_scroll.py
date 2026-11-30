"""Rolagem suave com camada de conteúdo e troca de cor de destaque aos poucos."""
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget

from tests.ui.test_ui import win  # noqa: F401
from ytmusic_leve.ui import motion, smooth_scroll
from ytmusic_leve.ui.theme import (ACCENT_NAMES, AccentRestyler, Palette, accent_key, accent_qss, stale_targets,
                                   theme)


@pytest.fixture(autouse=True)
def fresh_theme(monkeypatch):
    """Tema é global: cada teste começa (e os seguintes continuam) com o padrão."""
    from ytmusic_leve.ui import theme as T
    monkeypatch.setattr(T, "THEME", None)
    yield


@pytest.fixture
def motion_on():
    old = motion.mode()
    motion.set_mode("on")
    yield
    motion.set_mode(old)


def wheel(w, dy=-120, pixel=QPoint(0, 0)):
    pos = QPointF(w.width() / 2, w.height() / 2)
    ev = QWheelEvent(pos, QPointF(w.mapToGlobal(pos.toPoint())), pixel, QPoint(0, dy),
                     Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(w, ev)


def tall_page(win):
    page = win.page
    for i in range(60):
        page.lay.addWidget(QLabel(f"linha {i}"))
    win.resize(1100, 700)
    win.show()
    QApplication.processEvents()
    assert page.verticalScrollBar().maximum() > 400
    return page


def test_wheel_animates_with_opaque_layer_then_reveals(win, qtbot, motion_on):
    page = tall_page(win)
    bar = page.verticalScrollBar()
    step = bar.singleStep() * QApplication.wheelScrollLines()
    wheel(page.viewport())
    sm = page.smooth
    assert sm.active and bar.value() < step                       # não pula: anima
    layer = sm.layer
    assert layer.isVisible()
    assert layer.testAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)   # o QSS não pode desligar
    wheel(page.viewport())                                          # segundo clique emenda no alvo
    qtbot.waitUntil(lambda: bar.value() == 2 * step, timeout=2000)
    qtbot.waitUntil(lambda: not layer.isVisible(), timeout=1000)  # parou: conteúdo real de volta
    assert not smooth_scroll.any_active()


def test_layer_tiles_render_content(win, qtbot, motion_on):
    page = tall_page(win)
    wheel(page.viewport())
    layer = page.smooth.layer
    pm = layer._tile(page.widget(), 0)
    assert pm is not None and not pm.isNull() and pm.height() == smooth_scroll.TILE
    img = pm.toImage()
    assert any(img.pixelColor(x, y).alpha() > 0 for x in range(0, img.width(), 3) for y in range(0, img.height(), 3))


def test_touchpad_and_disabled_motion_are_not_intercepted(win, motion_on):
    page = tall_page(win)
    bar = page.verticalScrollBar()
    wheel(page.viewport(), dy=-24)                                 # touchpad: delta pequeno, vai direto
    assert not page.smooth.active and bar.value() > 0
    bar.setValue(0)
    motion.set_mode("off")
    wheel(page.viewport())
    assert not page.smooth.active and bar.value() > 0              # sem animações: comportamento de sempre


def test_click_during_animation_stops_and_reveals(win, motion_on):
    page = tall_page(win)
    wheel(page.viewport())
    sm = page.smooth
    assert sm.layer.isVisible()
    ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(5, 5), QPointF(5, 5), Qt.MouseButton.LeftButton,
                     Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(page.viewport(), ev)
    assert not sm.active and not sm.layer.isVisible()


def test_external_scroll_cancels(win, qtbot, motion_on):
    page = tall_page(win)
    wheel(page.viewport())
    page.verticalScrollBar().setValue(300)                         # arrastou a barra no meio
    qtbot.waitUntil(lambda: not page.smooth.active, timeout=1000)
    assert page.verticalScrollBar().value() == 300


# ------------------------------------------------------------------ cor de destaque
def test_accent_names_mirror_accent_qss():
    import re
    css = accent_qss(Palette())
    names = set(re.findall(r"#([a-z]+)", re.sub(r"\{[^}]*\}", "", css)))
    assert names <= ACCENT_NAMES


P2 = Palette("#3A1F2B", "#24141B", "#0E0A0C", "#E58FB0", "#C9A9B4")


def test_theme_change_restyles_only_targets_and_keeps_page_sheet(win):
    page = win.page
    page_css = page.styleSheet()
    muted = QLabel("x")
    muted.setObjectName("muted")
    plain = QLabel("y")
    foreign = QLabel("z")
    foreign.setObjectName("muted")
    foreign.setStyleSheet("font-weight:700")                      # folha de outro dono: intocada
    for w in (muted, plain, foreign):
        page.lay.addWidget(w)
    theme().set_palette(P2)
    theme()._page_timer.stop()
    theme()._fire_page()                                          # o timer de 250 ms da página
    win._restyler.flush()
    key = accent_key(P2)
    assert page.styleSheet() == page_css                          # sem repolir a página inteira
    assert muted.property("_accent") == key and P2.text2 in muted.styleSheet()
    assert not plain.styleSheet() and foreign.styleSheet() == "font-weight:700"
    assert win.bar.t_pos.property("_accent") == key               # barra também
    assert not stale_targets(page, key)


def test_new_page_after_change_needs_nothing(win):
    theme().set_palette(P2)
    win._restyler.flush()
    win.navigate("explore")
    assert win.page.property("_accent") == accent_key(P2)
    assert not stale_targets(win.page, accent_key(P2))


def test_restyler_skips_destroyed_and_uses_current_palette(qtbot):
    r = AccentRestyler()
    host = QWidget()
    qtbot.addWidget(host)
    a = QPushButton("a", host)
    a.setObjectName("primary")
    b = QPushButton("b", host)
    b.setObjectName("primary")
    r.enqueue([a, b, a])
    assert r.pending == 2                                         # dedup
    import shiboken6
    shiboken6.delete(b)
    r.flush()
    assert a.property("_accent") == accent_key(theme().current)


def test_theme_waits_while_user_is_scrolling(win, monkeypatch):
    from ytmusic_leve.ui import mouse
    calls = []
    monkeypatch.setattr(theme(), "set_palette", lambda p: calls.append(p))
    monkeypatch.setattr(mouse, "idle_for", lambda include_move=False: 0.1)          # acabou de rolar
    win._theme_vid = "v1"
    win._set_palette_when_idle(P2, "v1")
    assert not calls
    monkeypatch.setattr(mouse, "idle_for", lambda include_move=False: 5.0)
    win._set_palette_when_idle(P2, "v1")
    assert calls == [P2]
