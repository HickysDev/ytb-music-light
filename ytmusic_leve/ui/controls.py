"""Controles do redesenho: interruptor e controle segmentado."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractButton, QButtonGroup, QHBoxLayout, QPushButton, QWidget

from .theme import theme


class ToggleSwitch(QAbstractButton):
    _anim = None  # setChecked roda já no __init__

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(QSize(44, 24))
        self._pos = 1.0 if checked else 0.0
        self.toggled.connect(self._animate)

    def _stop(self):
        if self._anim is not None:
            try:
                self._anim.stop()
            except RuntimeError:
                pass
            self._anim = None

    def _animate(self, on):
        from . import motion
        self._stop()
        self._anim = motion.animate(self, self._set_pos, self._pos, 1.0 if on else 0.0, 120)

    def _set_pos(self, v):
        self._pos = float(v)
        self.update()

    def setChecked(self, on):  # programático (reversão): posiciona direto, sem deslizar
        blocked = self.blockSignals(True)
        try:
            super().setChecked(on)
        finally:
            self.blockSignals(blocked)
        self._stop()  # um deslize em curso não pode terminar no lado antigo
        self._pos = 1.0 if on else 0.0
        self.update()

    def sizeHint(self):
        return QSize(44, 24)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = theme().current
        k = self._pos
        on = k >= 0.5
        p.setPen(Qt.PenStyle.NoPen)
        off_c, on_c = QColor(255, 255, 255, 46), QColor(pal.accent)
        track = QColor(int(off_c.red() + (on_c.red() - off_c.red()) * k), int(off_c.green() + (on_c.green() - off_c.green()) * k),
                       int(off_c.blue() + (on_c.blue() - off_c.blue()) * k), int(off_c.alpha() + (255 - off_c.alpha()) * k))
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0, 0, 44, 24), 12, 12)
        p.setBrush(QColor(pal.bg) if on else QColor(pal.text2))
        p.drawEllipse(QRectF(3 + 20 * k, 3, 18, 18))
        p.end()


class SegmentedControl(QWidget):
    changed = Signal(str)  # chave escolhida

    def __init__(self, options: list[tuple[str, str]], current: str, parent=None):
        super().__init__(parent)
        self.setObjectName("segmented")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        h = QHBoxLayout(self)
        h.setContentsMargins(3, 3, 3, 3)
        h.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, label in options:
            b = QPushButton(label)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setChecked(key == current)
            b.clicked.connect(lambda _=False, k=key: (self._move_pill(), self.changed.emit(k)))
            self.group.addButton(b)
            h.addWidget(b)
            self.buttons[key] = b
        self._pill = None  # (x, w) do fundo do item escolhido
        self._anim = None

    def _stop(self):
        if self._anim is not None:
            try:
                self._anim.stop()
            except RuntimeError:
                pass
            self._anim = None

    def _target_rect(self):
        b = next((b for b in self.buttons.values() if b.isChecked()), None)
        return (b.x(), b.width()) if b is not None else None

    def _move_pill(self):
        from . import motion
        self._stop()
        t = self._target_rect()
        if t is None:
            return
        if self._pill is None:
            self._pill = t
            self.update()
            return
        sx, sw = self._pill
        tx, tw = t
        self._anim = motion.animate(self, lambda k: self._set_pill(sx + (tx - sx) * k, sw + (tw - sw) * k), 0.0, 1.0, 150)

    def _set_pill(self, x, w):
        self._pill = (x, w)
        self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._stop()
        self._pill = self._target_rect()

    def paintEvent(self, e):
        from PySide6.QtGui import QPainter
        super().paintEvent(e)
        if self._pill is None:
            self._pill = self._target_rect()
        if self._pill is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme().current.accent))
        x, w = self._pill
        p.drawRoundedRect(QRectF(x, 3, w, self.height() - 6), 9, 9)
        p.end()

    def set_current(self, key: str):
        if key in self.buttons:
            self.buttons[key].setChecked(True)
            self._stop()
            self._pill = self._target_rect()
            self.update()

    def current(self) -> str:
        return next((k for k, b in self.buttons.items() if b.isChecked()), "")
