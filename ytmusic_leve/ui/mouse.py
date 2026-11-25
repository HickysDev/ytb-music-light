"""Comportamentos de mouse do app inteiro, num lugar só (filtro de eventos na aplicação).

- mão sobre tudo que é clicável (botões, abas, sliders, combos), sem precisar lembrar em cada tela;
- botões laterais do mouse (voltar/avançar) navegam como Alt+←/→;
- roda sobre um slider rola a página (não muda volume/crossfade/posição sem querer), exceto os marcados
  com a propriedade "wheel_ok" (volume);
- depois de rolar, o destaque de "mouse em cima" vai para o item que está de fato sob o cursor
  (o Qt só atualiza isso quando o mouse se move).
"""
from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPointF, Qt, QTimer
from PySide6.QtGui import QCursor, QEnterEvent, QHoverEvent
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractScrollArea, QAbstractSlider, QApplication,
                               QComboBox,
                               QProxyStyle, QScrollBar, QStyle,
                               QStyleFactory, QTabBar, QWidget)

CLICKABLE = (QAbstractButton, QTabBar, QComboBox, QAbstractSlider)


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
            self._t1.start()
            self._t2.start()
            if (isinstance(obj, QAbstractSlider) and not isinstance(obj, QScrollBar)
                    and not obj.property("wheel_ok") and not obj.hasFocus()):
                area = obj.parentWidget()  # não mexe no valor: a roda rola a página em volta
                while area is not None and not isinstance(area, QAbstractScrollArea):
                    area = area.parentWidget()
                if area is not None:
                    QCoreApplication.sendEvent(area.verticalScrollBar(), ev)
                return True
        elif t == QEvent.Type.MouseButtonPress and isinstance(obj, QWidget):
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
    base = QStyleFactory.create(app.style().name())  # instância nova: o estilo atual é do app
    if base is not None:
        app.setStyle(_Style(base))
    f = MouseBehavior(app)
    app.installEventFilter(f)
    return f
