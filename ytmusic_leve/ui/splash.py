"""Tela de abertura (como a do Discord): cobre a janela enquanto a conta é conferida e o Início é montado, e some
num fade quando tudo está pronto — em vez da página vazia que vai "piscando" as seções.
Visual: logo com brilho pulsante, o nome aparecendo letra por letra, status com reticências animadas e ondas
douradas deslizando no rodapé. Só as regiões que se mexem são repintadas (o resto da janela não)."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QRadialGradient)
from PySide6.QtWidgets import QWidget

from . import motion
from .theme import theme
from .widgets import icon

MAX_MS = 12_000   # nunca fica presa: some sozinha depois disso
GRACE_MS = 250    # pronto → espera um instante para as primeiras capas chegarem
TITLE = "YouTube Music Light"
GOLD = (240, 207, 156)
# (amplitude, velocidade, opacidade, altura da linha-base) — a base é fração da altura da janela
WAVES = ((26, 1.1, 34, 0.795), (20, -0.8, 26, 0.835), (14, 1.6, 20, 0.875))
STATIC_T = 99.0   # animações desligadas: um quadro parado, com o título inteiro


class Splash(QWidget):
    def __init__(self, root: QWidget):
        super().__init__(root)
        self.root = root
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.status = "Abrindo…"
        self._done = False
        self.t0 = time.perf_counter()
        self.setGeometry(root.rect())
        root.installEventFilter(self)  # acompanha o tamanho da janela
        self.raise_()
        self.show()
        motion.ticker().want(self)
        theme().displayed_changed.connect(self._bg_changed)  # a cor do fundo muda durante a abertura (tema da conta)
        QTimer.singleShot(MAX_MS, self, self.finish)

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if obj is self.root and ev.type() == QEvent.Type.Resize:
            self.setGeometry(self.root.rect())
        return False

    def _bg_changed(self, *_):
        """O fundo mudou de cor: repinta a janela toda. Sem isso, só as regiões animadas (centro e ondas) pegariam
        a cor nova e o resto ficaria com a antiga — um retângulo de cor diferente."""
        if not self._done:
            self.update()

    def set_status(self, text: str):
        self.status = text
        self.update(self._center_rect())

    # ---------------------------------------------------------------- geometria
    def _scale(self) -> float:
        return max(1.0, min(2.2, self.height() / 400))

    def _cy(self) -> float:
        return self.height() * 0.38

    def _center_rect(self) -> QRect:
        cx, cy = self.width() / 2, self._cy()
        return QRect(int(cx - 320), int(cy - 125), 640, 270)

    def _waves_rect(self) -> QRect:
        s = self._scale()
        top = int(self.height() * WAVES[0][3] - WAVES[0][0] * s * 1.6 - 6)
        return QRect(0, max(0, top), self.width(), self.height() - max(0, top))

    # ---------------------------------------------------------------- animação
    def _motion_tick(self) -> bool:
        if self._done:
            return False
        self.update(self._center_rect())
        self.update(self._waves_rect())
        return True

    def _t(self) -> float:
        return time.perf_counter() - self.t0 if motion.enabled() else STATIC_T

    def paintEvent(self, e):
        motion.ticker().want(self)  # (retoma sozinho ao restaurar a janela)
        p = QPainter(self)
        paint_under = getattr(self.root, "paint_under", None)
        for r in e.region():
            if paint_under:
                paint_under(p, self, r)
            else:
                p.fillRect(r, QColor("#1A150E"))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        t = self._t()
        self._draw_waves(p, t)
        self._draw_center(p, t)
        p.end()

    def _draw_waves(self, p: QPainter, t: float):
        w, h, s = self.width(), self.height(), self._scale()
        for k, (amp, spd, alpha, base) in enumerate(WAVES):
            amp, base = amp * s, base * h
            path = QPainterPath()
            path.moveTo(0, h)
            x = 0
            while x <= w + 8:
                y = base + amp * math.sin(x / (70 * s) + t * spd + k) + amp * 0.45 * math.sin(x / (31 * s) - t * spd * 1.4)
                path.lineTo(x, y)
                x += 8
            path.lineTo(w, h)
            path.closeSubpath()
            g = QLinearGradient(0, base - amp, 0, h)
            g.setColorAt(0, QColor(*GOLD, alpha * 2))
            g.setColorAt(1, QColor(*GOLD, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawPath(path)

    def _draw_center(self, p: QPainter, t: float):
        cx, cy = self.width() / 2, self._cy()
        glow = QRadialGradient(QPointF(cx, cy), 70 + 8 * math.sin(t * 2))
        glow.setColorAt(0, QColor(*GOLD, 50))
        glow.setColorAt(1, QColor(*GOLD, 0))
        p.fillRect(QRectF(cx - 130, cy - 130, 260, 260), QBrush(glow))
        size = 76 * min(1.0, 0.8 + t * 0.4)
        pm = icon("app", 76).pixmap(76, 76)
        p.drawPixmap(QRectF(cx - size / 2, cy - size / 2, size, size), pm, QRectF(pm.rect()))
        # título letra por letra (posição fixa: o texto inteiro fica centrado e só a parte já revelada aparece)
        f = QFont(self.font())
        f.setPointSizeF(22)
        f.setWeight(QFont.Weight.ExtraBold)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)
        p.setFont(f)
        fm = QFontMetrics(f)
        shown = min(len(TITLE), int(t * 12))
        p.setPen(QColor("#F6EFE3"))
        p.drawText(QPointF(cx - fm.horizontalAdvance(TITLE) / 2, cy + 58 + fm.ascent() / 2 + 10), TITLE[:shown])
        # status com reticências que andam
        f.setPointSizeF(10.5)
        f.setWeight(QFont.Weight.Normal)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0)
        p.setFont(f)
        p.setPen(QColor("#C8BFB0"))
        text = self.status.rstrip("….") + "." * (int(t * 2.5) % 4)
        fm = QFontMetrics(f)
        base = self.status.rstrip("….")
        p.drawText(QPointF(cx - fm.horizontalAdvance(base + "...") / 2, cy + 120), text)

    def finish(self):
        """Some com fade (foto numa janela sobreposta: o Windows compõe a 60 fps, sem repintar a janela)."""
        if self._done:
            return
        self._done = True
        try:
            self.root.removeEventFilter(self)
        except RuntimeError:
            return
        motion.fade_out_snapshot(self, 380)  # a página já montada aparece por baixo, sem repintar a cada quadro
        self.hide()
        self.deleteLater()
