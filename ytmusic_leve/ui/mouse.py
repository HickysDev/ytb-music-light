"""Comportamentos de mouse do app inteiro, num lugar só (filtro de eventos na aplicação).

- mão sobre tudo que é clicável (botões, abas, sliders, combos), sem precisar lembrar em cada tela;
- botões laterais do mouse (voltar/avançar) navegam como Alt+←/→;
- roda sobre um slider rola a página (não muda volume/crossfade/posição sem querer), exceto os marcados
  com a propriedade "wheel_ok" (volume);
- depois de rolar, o destaque de "mouse em cima" vai para o item que está de fato sob o cursor
  (o Qt só atualiza isso quando o mouse se move).
"""
from __future__ import annotations

import time
import weakref

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPointF, Qt, QTimer
from PySide6.QtGui import QCursor, QEnterEvent, QHoverEvent
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractScrollArea, QAbstractSlider, QApplication,
                               QComboBox,
                               QProxyStyle, QScrollBar, QStyle,
                               QStyleFactory, QTabBar, QWidget)

CLICKABLE = (QAbstractButton, QTabBar, QComboBox, QAbstractSlider)

# última entrada do usuário (roda, clique, tecla; mover o mouse não conta): a troca de tema espera ele parar
_last_input = 0.0
_last_move = 0.0
_last_pos = None
_listeners: list = []  # weakref.WeakMethod


def idle_for(include_move: bool = False) -> float:
    """Segundos desde a última roda/clique/tecla. include_move: conta também o cursor ter mudado de lugar desde a
    consulta anterior (o Qt só entrega MouseMove a widgets com tracking; quem pergunta isto consulta a cada ~200 ms)."""
    global _last_move, _last_pos
    now = time.monotonic()
    if not include_move:
        return now - _last_input
    pos = QCursor.pos()
    if pos != _last_pos:
        _last_pos, _last_move = pos, now
    return now - max(_last_input, _last_move)


def on_input(method):
    """method() a cada entrada (no máx. uma vez a cada 30 ms; o mesmo evento passa por vários widgets)."""
    _listeners.append(weakref.WeakMethod(method))


def _note_input():
    global _last_input
    now = time.monotonic()
    quiet = now - _last_input >= 0.03
    _last_input = now
    if not quiet:
        return
    for ref in list(_listeners):
        fn = ref()
        try:
            if fn is None:
                raise RuntimeError
            fn()
        except RuntimeError:  # dono destruído
            if ref in _listeners:
                _listeners.remove(ref)


def rehover():
    """Acerta o "mouse em cima" depois de rolar: no Windows o entrar/sair vem do sistema só quando o mouse
    se move, então quem saiu de baixo do cursor continuaria destacado. Aqui o estado é corrigido à mão:
    sai de quem não está mais sob o cursor (Leave + :hover desligado) e entra em quem está agora."""
    pos = QCursor.pos()
    target = QApplication.widgetAt(pos)
    chain = []  # do widget sob o cursor até a janela
    w = target
    while w is not None:
        chain.append(w)
        w = w.parentWidget()
    inside = set(chain)
    under = Qt.WidgetAttribute.WA_UnderMouse
    for top in QApplication.topLevelWidgets():
        if not top.isVisible():
            continue
        for w in [top] + top.findChildren(QWidget):
            if w.testAttribute(under) and w not in inside:
                w.setAttribute(under, False)
                QCoreApplication.sendEvent(w, QEvent(QEvent.Type.Leave))
                if w.testAttribute(Qt.WidgetAttribute.WA_Hover) or isinstance(w.parentWidget(), QAbstractItemView):
                    lp = QPointF(w.mapFromGlobal(pos))
                    QCoreApplication.sendEvent(w, QHoverEvent(QEvent.Type.HoverLeave, lp, QPointF(pos), lp))
                w.update()
    for w in reversed(chain):  # de fora para dentro, como o Qt faz
        lp = QPointF(w.mapFromGlobal(pos))
        if not w.testAttribute(under):
            w.setAttribute(under, True)
            QCoreApplication.sendEvent(w, QEnterEvent(lp, lp, QPointF(pos)))
            w.update()
        parent = w.parentWidget()
        if isinstance(parent, QAbstractItemView) and w is parent.viewport():  # linha destacada da lista
            QCoreApplication.sendEvent(w, QHoverEvent(QEvent.Type.HoverMove, lp, QPointF(pos), lp))


class MouseBehavior(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        # logo depois da rolagem e de novo quando a rolagem suave (≈250 ms) termina
        self._t1 = QTimer(self, singleShot=True, interval=30)
        self._t2 = QTimer(self, singleShot=True, interval=320)
        for t in (self._t1, self._t2):
            t.timeout.connect(rehover)

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Type.Polish:
            if (isinstance(obj, CLICKABLE) and not isinstance(obj, QScrollBar)
                    and not obj.testAttribute(Qt.WidgetAttribute.WA_SetCursor)):
                obj.setCursor(Qt.CursorShape.PointingHandCursor)
        elif t == QEvent.Type.Wheel:
            _note_input()
            self._t1.start()
            self._t2.start()
            if (isinstance(obj, QAbstractSlider) and not isinstance(obj, QScrollBar)
                    and not obj.property("wheel_ok") and not obj.hasFocus()):
                area = obj.parentWidget()  # não mexe no valor: a roda rola a página em volta
                while area is not None and not isinstance(area, QAbstractScrollArea):
                    area = area.parentWidget()
                if area is not None:  # pelo viewport: passa pela rolagem suave, se a área tiver
                    QCoreApplication.sendEvent(area.viewport(), ev)
                return True
        elif t == QEvent.Type.KeyPress:
            _note_input()
        elif t == QEvent.Type.MouseButtonPress and isinstance(obj, QWidget):
            _note_input()
            b = ev.button()
            if b in (Qt.MouseButton.BackButton, Qt.MouseButton.ForwardButton):
                win = obj.window()
                fn = getattr(win, "back" if b == Qt.MouseButton.BackButton else "forward", None)
                if callable(fn) and hasattr(win, "navigate"):
                    fn()
                    return True
        return False


class _Style(QProxyStyle):
    """Clique na régua de um slider (ex.: volume) vai direto para o ponto, em vez de andar por páginas."""

    def styleHint(self, hint, option=None, widget=None, data=None):
        if hint == QStyle.StyleHint.SH_Slider_AbsoluteSetButtons:
            return int(Qt.MouseButton.LeftButton.value)
        return super().styleHint(hint, option, widget, data)


def install(app: QApplication) -> MouseBehavior:
    """Chamar antes de criar janelas (o cursor de mão é aplicado no polish de cada widget)."""
    # Sem QProxyStyle: o Qt consultava o styleHint em Python ~4000x/s (cada widget desenhado), ~5% de CPU
    # contínuo. O clique que pula para o ponto ficou no próprio slider (widgets.JumpSlider).
    f = MouseBehavior(app)
    app.installEventFilter(f)
    return f
