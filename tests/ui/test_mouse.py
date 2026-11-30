"""Mouse no app inteiro: mão nos clicáveis, botões laterais, roda, hover depois de rolar, clique direito."""
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QCursor, QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QScrollArea, QSlider, QVBoxLayout, QWidget

from tests.ui.test_ui import win  # noqa: F401
from tests.ui.test_ui_auth import awin, song  # noqa: F401
from ytmusic_leve.models import tracks_from
from ytmusic_leve.ui import mouse


@pytest.fixture
def behavior(qapp):
    f = mouse.MouseBehavior()
    qapp.installEventFilter(f)
    yield f
    qapp.removeEventFilter(f)


def wheel(w, dy=-120):
    pos = QPointF(w.width() / 2, w.height() / 2)
    ev = QWheelEvent(pos, QPointF(w.mapToGlobal(pos.toPoint())), QPoint(0, 0), QPoint(0, dy),
                     Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(w, ev)


def test_clickables_get_hand_cursor(qtbot, behavior):
    host = QWidget()
    qtbot.addWidget(host)
    v = QVBoxLayout(host)
    b = QPushButton("ok")
    keep = QPushButton("texto")
    keep.setCursor(Qt.CursorShape.IBeamCursor)       # cursor escolhido de propósito é mantido
    s = QSlider(Qt.Orientation.Horizontal)
    for w in (b, keep, s):
        v.addWidget(w)
    host.show()
    assert b.cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert s.cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert keep.cursor().shape() == Qt.CursorShape.IBeamCursor


def test_wheel_on_slider_scrolls_page_not_value(qtbot, behavior):
    area = QScrollArea()
    qtbot.addWidget(area)
    inner = QWidget()
    inner.setMinimumHeight(2000)
    v = QVBoxLayout(inner)
    s = QSlider(Qt.Orientation.Horizontal)
    s.setRange(0, 100)
    s.setValue(50)
    ok = QSlider(Qt.Orientation.Horizontal)
    ok.setRange(0, 100)
    ok.setValue(50)
    ok.setProperty("wheel_ok", True)
    v.addWidget(s)
    v.addWidget(ok)
    v.addStretch(1)
    area.setWidget(inner)
    area.resize(300, 300)
    area.show()
    wheel(s)
    assert s.value() == 50 and area.verticalScrollBar().value() > 0   # a página rolou
    wheel(ok, 120)
    assert ok.value() != 50                                             # volume: a roda vale


def test_mouse_side_buttons_navigate(win, behavior):
    win.navigate("home")
    win.navigate("explore")
    target = win.page
    ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(5, 5), QPointF(target.mapToGlobal(QPoint(5, 5))),
                     Qt.MouseButton.BackButton, Qt.MouseButton.BackButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(target, ev)
    assert win.page.route[0] == "home"
    ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(5, 5), QPointF(win.page.mapToGlobal(QPoint(5, 5))),
                     Qt.MouseButton.ForwardButton, Qt.MouseButton.ForwardButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(win.page, ev)
    assert win.page.route[0] == "explore"


def test_scroll_triggers_rehover(qtbot, monkeypatch):
    """Rolar com a roda recalcula o "mouse em cima" logo depois e quando a rolagem suave termina."""
    calls = []
    monkeypatch.setattr(mouse, "rehover", lambda: calls.append(1))
    f = mouse.MouseBehavior()                      # os timers ligam a função já trocada
    QApplication.instance().installEventFilter(f)
    try:
        area = QScrollArea()
        qtbot.addWidget(area)
        area.show()
        wheel(area.viewport())
        qtbot.waitUntil(lambda: len(calls) >= 2, timeout=1500)
    finally:
        QApplication.instance().removeEventFilter(f)


def test_rehover_clears_stale_highlight(qtbot):
    """O caso do print: rolou com a roda, a linha que saiu de baixo do cursor continuava destacada."""
    from ytmusic_leve.ui.library_side import _Row
    from ytmusic_leve.ui.widgets import Card
    area = QScrollArea()
    qtbot.addWidget(area)
    inner = QWidget()
    v = QVBoxLayout(inner)
    rows = [_Row(f"L{i}", "sub", None, False) for i in range(3)]
    cards = [Card(f"C{i}", "", [], 100) for i in range(2)]
    for w in rows + cards:
        v.addWidget(w)
    area.setWidget(inner)
    area.setWidgetResizable(True)
    area.resize(300, 700)
    area.show()
    qtbot.waitExposed(area)
    under = Qt.WidgetAttribute.WA_UnderMouse
    stale_row, stale_card = rows[0], cards[0]
    stale_row.setAttribute(under, True)                 # destaque que ficou para trás
    stale_card.setAttribute(under, True)
    stale_card._set_hover(1.0)
    QCursor.setPos(rows[2].mapToGlobal(rows[2].rect().center()))   # cursor agora em outra linha
    mouse.rehover()
    assert not stale_row.underMouse() and rows[2].underMouse()
    assert not stale_card.underMouse() and stale_card._hover == 0.0
    QCursor.setPos(cards[1].mapToGlobal(cards[1].rect().center()))
    mouse.rehover()
    assert not rows[2].underMouse() and cards[1].underMouse() and cards[1]._hover == 1.0


def play(w):
    t = tracks_from([song(1)])[0]
    w.ctl.play_tracks([t], 0)
    return t


def test_right_click_current_track_in_bar_and_now_playing(awin):
    play(awin)
    QApplication.sendEvent(awin.bar, _ctx(awin.bar, QPoint(300, 50)))  # área vazia ao lado do tempo
    assert "Iniciar rádio" in awin._chosen["labels"]
    awin._chosen.clear()
    QApplication.sendEvent(awin.bar, _ctx(awin.bar, awin.bar.b_play.geometry().center()))
    assert "labels" not in awin._chosen                       # em cima de um botão: nada
    awin.toggle_now_playing()
    np = awin.now_playing
    QApplication.sendEvent(np, _ctx(np, QPoint(10, 10)))
    assert "Iniciar rádio" in awin._chosen["labels"]


def _ctx(w, pos):
    from PySide6.QtGui import QContextMenuEvent
    return QContextMenuEvent(QContextMenuEvent.Reason.Mouse, pos, w.mapToGlobal(pos))


def test_wheel_on_volume_button_changes_volume(awin):
    v0 = awin.ctl.volume
    wheel(awin.bar.b_mute, 120)
    assert awin.ctl.volume == min(100, v0 + 5)
    wheel(awin.bar.b_mute, -120)
    assert awin.ctl.volume == v0


def test_right_click_library_row_opens_item_menu(awin):
    row = awin.lib_side.sections["playlists"].rows[0]
    QApplication.sendEvent(row, _ctx(row, QPoint(4, 4)))
    assert "Tocar" in awin._chosen["labels"] and "Abrir" in awin._chosen["labels"]


def test_mini_double_click_expands(win, qtbot):
    win.toggle_mini()
    hits = []
    win.mini.expand_requested.connect(lambda: hits.append(1))
    QTest.mouseDClick(win.mini, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    assert hits


def test_carousel_ignores_wheel_and_moves_with_arrows(qtbot):
    """Fileiras de cards: a roda rola a página, não a fileira; ‹ › andam e somem nas pontas."""
    from ytmusic_leve.ui.widgets import Card, Carousel
    car = Carousel()
    qtbot.addWidget(car)
    for i in range(12):
        car.add(Card(f"C{i}", "", [], 120))
    car.resize(500, car.height())
    car.show()
    qtbot.waitExposed(car)
    bar = car.horizontalScrollBar()
    assert bar.maximum() > 0
    wheel(car.viewport(), -120)
    assert bar.value() == 0                                    # roda: a fileira não anda
    assert not car.b_next.isVisible()                          # setas só com o mouse em cima
    QApplication.sendEvent(car, QEvent(QEvent.Type.Enter))
    assert car.b_next.isVisible() and not car.b_prev.isVisible()   # no começo: só "próximos"
    car.b_next.click()
    assert bar.value() > 0 and car.b_prev.isVisible()
    while bar.value() < bar.maximum():
        car.b_next.click()
    assert not car.b_next.isVisible() and car.b_prev.isVisible()   # no fim: só "anterior"
    car.b_prev.click()
    assert bar.value() < bar.maximum()
    QApplication.sendEvent(car, QEvent(QEvent.Type.Leave))
    assert not car.b_next.isVisible() and not car.b_prev.isVisible()


def test_jump_slider_click_goes_to_point(qtbot):
    from ytmusic_leve.ui.widgets import JumpSlider
    s = JumpSlider(Qt.Orientation.Horizontal)
    qtbot.addWidget(s)
    s.setRange(0, 100)
    s.resize(200, 20)
    s.show()
    QTest.mouseClick(s, Qt.MouseButton.LeftButton, pos=QPoint(150, 10))
    assert 70 <= s.value() <= 80                       # foi para o ponto, não andou uma "página"
