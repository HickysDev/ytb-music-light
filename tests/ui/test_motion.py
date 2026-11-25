"""Animações e loaders (com animações LIGADAS aqui; o resto da suíte roda com elas desligadas)."""
import os

import pytest

os.environ["YTML_NO_IMAGES"] = "1"

from PySide6.QtGui import QColor, QPixmap  # noqa: E402

from tests.ui.test_ui import lists, win  # noqa: E402,F401
from ytmusic_leve.models import Track  # noqa: E402
from ytmusic_leve.ui import motion  # noqa: E402


@pytest.fixture
def on():
    motion.set_mode("on")
    motion._windows["value"] = True
    yield
    motion.set_mode("off")


def tr(n):
    return [Track(f"v{i}", f"T{i}", duration=200) for i in range(n)]


def test_mode_precedence():
    motion.set_mode("auto")
    motion._windows["value"] = False
    assert not motion.enabled()
    motion.set_mode("on")
    assert motion.enabled()
    motion._windows["value"] = True
    motion.set_mode("off")
    assert not motion.enabled()


def test_off_goes_straight_to_end(qapp):
    vals = []
    done = []
    assert motion.animate(qapp, vals.append, 0.0, 1.0, 200, lambda: done.append(1)) is None
    assert vals == [1.0] and done == [1]


def test_play_spinner_only_while_loading_and_stops_when_hidden(win, qtbot, on):
    ctl, b = win.ctl, win.bar.b_play
    ctl.play_tracks(tr(3), 0)
    assert b.loading
    b.repaint()
    assert motion.ticker().active
    win.showMinimized()
    qtbot.wait(120)
    assert not b._motion_tick()            # minimizada: o spinner não pede mais quadros
    win.showNormal()
    b.repaint()                            # restaurar repinta e retoma sozinho
    assert motion.ticker().active and b._motion_tick()
    ctl.resolver.ok("v0"); ctl.backend.sim_start()
    assert not b.loading and b.playing and not b._motion_tick()


def test_static_loader_when_motion_off(win):
    ctl, b = win.ctl, win.bar.b_play
    ctl.play_tracks(tr(2), 0)
    assert b.loading                       # feedback continua (arco parado)
    b.repaint()
    assert not motion.ticker().active


def test_pause_during_loading_hides_spinner(win):
    ctl = win.ctl
    ctl.play_tracks(tr(2), 0)
    ctl.pause()
    assert not win.bar.b_play.loading and not win.bar.b_play.playing


def test_row_indicator_and_ticker(win, qtbot, on):
    win.navigate("album", "MPREx")
    qtbot.wait(20)  # o Qt mostra os widgets novos de uma página visível no próximo ciclo de eventos
    tl = lists(win.page)[0]
    tl.play.emit(0)
    assert tl.model_.player_state == "loading" and tl.model_.highlight == 0
    tl.viewport().repaint()
    assert tl._motion_tick()
    ctl = win.ctl
    ctl.resolver.ok(ctl.current.track.video_id); ctl.backend.sim_start()
    assert tl.model_.player_state == "playing" and tl._motion_tick()
    ctl.pause(); ctl.backend.playing.emit(False)
    assert tl.model_.player_state == "paused" and not tl._motion_tick()   # parado quando pausado


def test_row_indicator_stops_when_row_scrolled_out(win, qtbot, on):
    win.navigate("playlist", "VLx")
    qtbot.wait(20)
    tl = lists(win.page)[0]
    last = len(tl.tracks) - 1
    tl.play.emit(last)
    win.page.verticalScrollBar().setValue(0)   # linha atual fora da área visível da página
    if win.page.verticalScrollBar().maximum() > 0:
        assert not tl._motion_tick()


def test_skeleton_shows_only_when_slow_and_is_removed(win, qtbot, on):
    from ytmusic_leve import dispatcher
    from ytmusic_leve.ui.motion import SkeletonView
    d = dispatcher.init()
    d.sync = False
    try:
        import threading
        gate = threading.Event()
        orig = win.api.album
        win.api.album = lambda bid: (gate.wait(3), orig(bid))[1]
        win.navigate("album", "MPREx")
        qtbot.waitUntil(lambda: bool(win.page.findChildren(SkeletonView)), timeout=2000)
        gate.set()
        qtbot.waitUntil(lambda: bool(lists(win.page)), timeout=3000)
        qtbot.wait(50)
        assert not [s for s in win.page.findChildren(SkeletonView) if s.isVisible()]
        win.api.album = orig
        win.navigate("album", "MPREx")          # rápido: nunca aparece
        qtbot.waitUntil(lambda: bool(lists(win.page)), timeout=3000)
        assert not win.page.findChildren(SkeletonView)
    finally:
        d.sync = True


def test_no_skeleton_on_pages_without_fetch(win, qtbot, on):
    from ytmusic_leve.ui.motion import SkeletonView
    win.navigate("library")                      # sem login: mensagem, sem esqueleto
    qtbot.wait(250)
    assert not win.page.findChildren(SkeletonView) and win.page.status.isVisible()
    win.navigate("settings")
    qtbot.wait(250)
    assert not win.page.findChildren(SkeletonView)


def test_skeleton_removed_on_error(win, qtbot, on):
    from ytmusic_leve import dispatcher
    from ytmusic_leve.ui.motion import SkeletonView
    d = dispatcher.init()
    d.sync = False
    try:
        import time as _t
        win.api.album = lambda bid: (_t.sleep(0.4), (_ for _ in ()).throw(RuntimeError("HTTP 500")))[1]
        win.navigate("album", "MPREx")
        qtbot.waitUntil(lambda: "HTTP 500" in win.page.status.text(), timeout=3000)
        assert not [s for s in win.page.findChildren(SkeletonView) if s.isVisible()]
    finally:
        d.sync = True


def test_image_view_fades_from_network_not_from_cache(qtbot, on):
    from PySide6.QtWidgets import QWidget
    from ytmusic_leve.ui.widgets import ImageView
    host = QWidget()
    qtbot.addWidget(host)
    v = ImageView(40, parent=host)
    host.show()
    pm = QPixmap(40, 40)
    pm.fill(QColor("red"))
    v.set_pixmap(pm, animate=True)
    assert v._alpha < 1.0
    qtbot.waitUntil(lambda: v._alpha >= 1.0, timeout=1000)
    v.set_pixmap(pm, animate=False)
    assert v._alpha == 1.0


def test_theme_crossfade_overlay_and_final_palette(win, qtbot, on):
    """Troca de cor: foto da janela por cima (janela sobreposta) que some; a cor nova já vale por baixo."""
    from ytmusic_leve.ui.theme import DEFAULT, Palette, theme
    th = theme()
    th.current = th.displayed = DEFAULT
    try:
        b = Palette(accent="#99CCFF", bg="#102030")
        assert th.set_palette(b)
        assert th.current == b and th.displayed == b          # aplicada na hora, por baixo da foto
        ov = win._xfade
        assert ov is not None and ov.isVisible() and ov.isWindow()
        assert ov.testAttribute(ov.__class__.__mro__[0].__mro__[0] and __import__("PySide6.QtCore").QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        qtbot.waitUntil(lambda: win._xfade is None, timeout=1500)  # some sozinha no fim do fade
        # capa parecida com o DESTINO atual não dispara outra troca
        assert not th.set_palette(Palette(accent="#99CCFE", bg="#102030"))
    finally:
        th.current = th.displayed = DEFAULT


def test_page_navigation_fades_in(win, on):
    from PySide6.QtWidgets import QGraphicsOpacityEffect
    win.navigate("explore")
    assert isinstance(win.page.graphicsEffect(), QGraphicsOpacityEffect)


def test_card_hover_animates(win, qtbot, on):
    from ytmusic_leve.ui.widgets import Card
    win.navigate("home")
    qtbot.wait(20)
    c = win.page.findChildren(Card)[0]
    c._fade_hover(1.0)
    qtbot.waitUntil(lambda: c._hover >= 1.0, timeout=1000)
    c._fade_hover(0.0)
    qtbot.waitUntil(lambda: c._hover <= 0.0, timeout=1000)


def test_toast_repeated_and_fades_out(win, qtbot, on):
    win.toast("um")
    win._toast_out()                               # começou a sumir…
    win.toast("dois")                              # …um novo aviso cancela o fade-out
    qtbot.wait(250)
    assert win.toast_lbl.isVisible() and win.toast_lbl.text() == "dois"
    win._toast_out()
    qtbot.waitUntil(lambda: not win.toast_lbl.isVisible(), timeout=1000)


def test_toggle_switch_ends_in_place(qtbot, on):
    from ytmusic_leve.ui.controls import ToggleSwitch
    sw = ToggleSwitch(False)
    qtbot.addWidget(sw)
    sw.show()
    sw.click()
    qtbot.waitUntil(lambda: sw._pos >= 1.0, timeout=1000)
    sw.setChecked(False)
    assert sw._pos == 0.0
    sw.click()                                     # reversão no meio do deslize: não volta para o lado antigo
    sw.setChecked(False)
    qtbot.wait(200)
    assert sw._pos == 0.0 and not sw.isChecked()


def test_search_spinner_cleared(win, qtbot):
    win.search.setText("cold")
    win._suggest()
    assert not win._search_spin.isVisible()       # síncrono nos testes: já voltou e escondeu
    win._search_spin.start()
    win._on_search_edited("")                    # apagar o campo esconde
    assert not win._search_spin.isVisible()


def test_busy_button(win):
    from PySide6.QtWidgets import QPushButton
    from ytmusic_leve.ui.main_window import busy
    b = QPushButton("Salvar", win)
    b.show()
    busy(b, True)
    assert not b.isEnabled() and b._spinner.isVisible()
    busy(b, False)
    assert b.isEnabled() and not b._spinner.isVisible()


def test_motion_setting_applies_immediately(win):
    win.setting_applier = lambda k, v: (motion.set_mode(v), True)[1] if k == "motion" else True
    win.navigate("settings")
    win.page.controls["motion"].buttons["on"].click()
    assert motion.mode() == "on"
    win.page.controls["motion"].buttons["off"].click()
    assert motion.mode() == "off"


def test_mini_spinner_runs_while_main_hidden(win, on):
    win.navigate("album", "MPREx")
    lists(win.page)[0].play.emit(0)
    win.toggle_mini()                             # principal oculta, mini visível
    assert win.mini.b_play.loading
    win.mini.b_play.repaint()
    assert win.mini.b_play._motion_tick() and not win.bar.b_play._motion_tick()
    win.toggle_mini()
