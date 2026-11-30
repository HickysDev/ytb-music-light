"""Rolagem suave da roda do mouse, com "camada de conteúdo".

Pintar o conteúdo visível de uma página custa ~16–18 ms (dezenas de widgets): animar a rolagem repintando tudo a
cada quadro não chega a 60 fps. Durante a animação uma camada opaca cobre o viewport e desenha o degradê do fundo +
ladrilhos (fotos) do conteúdo, renderizados uma vez cada; o conteúdo real continua rolando por baixo (cliques e hover
nos lugares certos), mas coberto, não é repintado. Ao parar, a camada some e o conteúdo real aparece (1 repintura).

Só a roda "de clique" (múltiplos de 120) é animada; touchpad, barra de rolagem e teclado seguem como sempre.
"""
from __future__ import annotations

import math
import time
import weakref

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QPainter, QPixmap, QRegion
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget

from . import motion

TAU = 0.075        # constante de tempo da desaceleração (s)
TILE = 256         # altura do ladrilho (px lógicos)
TAIL_MS = 120      # camada fica mais um pouco depois de parar (outro clique da roda emenda sem repintar)
_MODIFIER_KEYS = {Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta, Qt.Key.Key_AltGr}

_ACTIVE: "weakref.WeakSet[SmoothScroller]" = weakref.WeakSet()


def any_active() -> bool:
    """Alguma rolagem suave em andamento (o tema espera para não pesar no meio)."""
    if not motion.enabled():  # animações desligadas no meio: o ticker larga todo mundo
        return False
    return any(s.active and _alive(s.area) and s.area.isVisible() for s in list(_ACTIVE))


def _alive(o) -> bool:
    try:
        import shiboken6
        return o is not None and shiboken6.isValid(o)
    except Exception:  # noqa: BLE001
        return False


def _background_root(w: QWidget):
    """Ancestral que pinta o fundo (main_window.RootBackground); sem ele, a camada não é usada."""
    w = w.parentWidget()
    while w is not None:
        if hasattr(w, "paint_under"):
            return w
        w = w.parentWidget()
    return None


class _Layer(QWidget):
    def __init__(self, scroller: "SmoothScroller", root):
        super().__init__(scroller.area.viewport())
        self.scroller, self.root = scroller, root
        self.tiles: dict[int, QPixmap] = {}
        self._tile_size = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._opaque()
        self.hide()

    def _opaque(self):
        # o QSS "QScrollArea > QWidget > QWidget { background: transparent }" casa com a camada e zera isto no
        # polish; sem ele o Qt repinta o conteúdo coberto e o ganho some
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)

    def event(self, e):
        r = super().event(e)
        if e.type() in (QEvent.Type.Polish, QEvent.Type.StyleChange, QEvent.Type.Show):
            self._opaque()
        return r

    def _tile(self, body: QWidget, i: int) -> QPixmap | None:
        if body.size() != self._tile_size:  # largura mudou ou a página cresceu (carregou mais): refaz
            self.tiles.clear()
            self._tile_size = body.size()
        pm = self.tiles.get(i)
        if pm is None:
            y = i * TILE
            h = min(TILE, body.height() - y)
            if h <= 0:
                return None
            dpr = self.devicePixelRatioF()
            pm = QPixmap(max(1, math.ceil(body.width() * dpr)), max(1, math.ceil(h * dpr)))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            body.render(pm, QPoint(0, 0), QRegion(0, y, body.width(), h), QWidget.RenderFlag.DrawChildren)
            self.tiles[i] = pm
        return pm

    def paintEvent(self, e):
        p = QPainter(self)
        rect = e.rect()
        try:
            self.root.paint_under(p, self, rect)
        except RuntimeError:
            pass
        body = self.scroller.area.widget()
        if body is not None:
            off = body.pos()  # posição do conteúdo no viewport (y negativo quando rolado)
            top, bottom = rect.top() - off.y(), rect.bottom() - off.y()
            for i in range(max(0, top // TILE), max(0, bottom) // TILE + 1):
                pm = self._tile(body, i)
                if pm is not None:
                    p.drawPixmap(off.x(), off.y() + i * TILE, pm)
        p.end()


class _Interrupt(QObject):
    """Filtro de app enquanto a camada está visível: clique ou tecla = para e mostra o conteúdo real na hora."""

    def __init__(self, scroller):
        super().__init__(scroller)
        self.scroller = scroller

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Type.MouseButtonPress or (t == QEvent.Type.KeyPress and ev.key() not in _MODIFIER_KEYS):
            self.scroller.stop()
        return False


class SmoothScroller(QObject):
    def __init__(self, area: QScrollArea):
        super().__init__(area)
        self.area = area
        self.bar = area.verticalScrollBar()
        self.target: float | None = None
        self.pos = 0.0
        self._set = 0
        self._t = 0.0
        self.layer: _Layer | None = None
        self._interrupt: _Interrupt | None = None
        self._tail = QTimer(self, singleShot=True, interval=TAIL_MS)
        self._tail.timeout.connect(self.stop)
        area.viewport().installEventFilter(self)
        _ACTIVE.add(self)

    @property
    def active(self) -> bool:
        return self.target is not None or (self.layer is not None and _alive(self.layer) and self.layer.isVisible())

    # ---- roda
    def _accepts(self, ev) -> bool:
        if not motion.enabled() or self.area.widget() is None:
            return False
        if getattr(self.area, "_cover", None) is not None:  # página ainda carregando atrás da capa
            return False
        if ev.modifiers() != Qt.KeyboardModifier.NoModifier or not ev.pixelDelta().isNull():
            return False
        if ev.phase() != Qt.ScrollPhase.NoScrollPhase:
            return False
        d = ev.angleDelta()
        return d.y() != 0 and abs(d.y()) > abs(d.x()) and d.y() % 120 == 0  # touchpad: deltas pequenos, passa

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Wheel and obj is self.area.viewport() and self._accepts(ev):
            self.wheel(ev.angleDelta().y())
            ev.accept()
            return True
        return False

    def _clamp(self, v: float) -> float:
        return float(max(self.bar.minimum(), min(self.bar.maximum(), v)))

    def wheel(self, dy: int):
        step = self.bar.singleStep() * QApplication.wheelScrollLines()
        if self.target is None:
            self.pos = float(self.bar.value())
            base = self.pos
        else:
            base = self.target
        target = self._clamp(base - dy / 120 * step)
        if self.target is None and round(target) == self.bar.value():
            return  # já está na ponta
        self.target = target
        self._set = self.bar.value()
        self._t = time.monotonic()
        self._tail.stop()
        self._show_layer()
        motion.ticker().want(self)

    def _motion_tick(self) -> bool:
        if self.target is None:
            return False
        if not _alive(self.area):
            self.target = None
            return False
        if self.bar.value() != self._set:  # mexeram por fora (barra, teclado, código): larga
            self.stop()
            return False
        now = time.monotonic()
        dt, self._t = now - self._t, now
        self.target = self._clamp(self.target)  # o conteúdo pode ter mudado de altura
        self.pos += (self.target - self.pos) * (1.0 - math.exp(-max(dt, 0.001) / TAU))
        if abs(self.target - self.pos) < 0.5:
            self.pos = self.target
        v = int(round(self.pos))
        if v != self.bar.value():
            self.bar.setValue(v)
        self._set = self.bar.value()
        layer = self.layer
        if layer is not None and layer.isVisible():
            vp = self.area.viewport()
            if layer.size() != vp.size():
                layer.setGeometry(vp.rect())
            layer.update()
        if self.pos == self.target:
            self.target = None
            self._tail.start()
            return False
        return True

    # ---- camada
    def _show_layer(self):
        if self.layer is None or not _alive(self.layer):
            root = _background_root(self.area)
            if root is None:  # ainda sem janela: só anima (tenta de novo no próximo clique da roda)
                return
            self.layer = _Layer(self, root)
        if self.layer.isVisible():
            return
        self.layer.tiles.clear()
        self.layer.setGeometry(self.area.viewport().rect())
        self.layer.raise_()
        self.layer.show()
        if self._interrupt is None:
            self._interrupt = _Interrupt(self)
            QApplication.instance().installEventFilter(self._interrupt)

    def stop(self):
        """Para onde está e mostra o conteúdo real."""
        self.target = None
        self._tail.stop()
        if self._interrupt is not None:
            QApplication.instance().removeEventFilter(self._interrupt)
            self._interrupt.deleteLater()
            self._interrupt = None
        layer = self.layer
        if layer is not None and _alive(layer) and layer.isVisible():
            layer.hide()
            layer.tiles.clear()
            from .mouse import rehover
            QTimer.singleShot(0, rehover)  # o hover congelado durante a rolagem vai para quem está sob o cursor


def attach(area: QScrollArea) -> SmoothScroller:
    return SmoothScroller(area)
