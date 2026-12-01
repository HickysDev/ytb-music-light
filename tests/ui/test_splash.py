"""Splash: o fundo é repintado por inteiro quando o tema muda (senão sobra um retângulo da cor antiga)."""
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QWidget

from ytmusic_leve.ui import motion
from ytmusic_leve.ui.splash import Splash
from ytmusic_leve.ui.theme import theme


def test_theme_change_repaints_the_whole_splash(qtbot, monkeypatch):
    root = QWidget()
    root.resize(800, 500)
    qtbot.addWidget(root)
    root.show()
    sp = Splash(root)
    calls = []
    monkeypatch.setattr(sp, "update", lambda *a: calls.append(a))
    theme().displayed_changed.emit(theme().displayed)
    assert calls == [()]                       # update() sem região: tudo
    sp._motion_tick()
    assert all(isinstance(c[0], QRect) for c in calls[1:])    # a animação continua só nas regiões que se mexem
    sp.finish()
    calls.clear()
    theme().displayed_changed.emit(theme().displayed)
    assert calls == []                         # depois de terminar, nada mais
