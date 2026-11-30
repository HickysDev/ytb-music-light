"""Tela de abertura (como a do Discord): cobre a janela enquanto a conta é conferida e o Início é montado, e some
num fade quando tudo está pronto — em vez da página vazia que vai "piscando" as seções."""
from __future__ import annotations

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

from . import motion
from .widgets import icon

MAX_MS = 12_000   # nunca fica presa: some sozinha depois disso
GRACE_MS = 250    # pronto → espera um instante para as primeiras capas chegarem


class Splash(QWidget):
    def __init__(self, root: QWidget):
        super().__init__(root)
        self.root = root
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.status = "Abrindo…"
        self.spinner = motion.Spinner(22, self)
        self._done = False
        self.setGeometry(root.rect())
        root.installEventFilter(self)  # acompanha o tamanho da janela
        self.raise_()
        self.show()
        self.spinner.start()
        QTimer.singleShot(MAX_MS, self, self.finish)

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if obj is self.root and ev.type() == QEvent.Type.Resize:
            self.setGeometry(self.root.rect())
        return False

    def set_status(self, text: str):
        self.status = text
        self.update()

    def resizeEvent(self, e):
        self.spinner.move((self.width() - self.spinner.width()) // 2, self.height() // 2 + 58)

    def paintEvent(self, e):
        p = QPainter(self)
        paint_under = getattr(self.root, "paint_under", None)
        if paint_under:
            paint_under(p, self, e.rect())
        else:
            p.fillRect(e.rect(), QColor("#1A150E"))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() // 2, self.height() // 2
        pm = icon("app", 72).pixmap(72, 72)
        p.drawPixmap(cx - 36, cy - 86, pm)
        f = QFont(self.font())
        f.setPointSizeF(16)
        f.setWeight(QFont.Weight.ExtraBold)
        p.setFont(f)
        p.setPen(QColor("#F6EFE3"))
        p.drawText(QRect(0, cy - 4, self.width(), 34), Qt.AlignmentFlag.AlignCenter, "YouTube Music Light")
        f.setPointSizeF(9.5)
        f.setWeight(QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(QColor("#C8BFB0"))
        p.drawText(QRect(0, cy + 30, self.width(), 22), Qt.AlignmentFlag.AlignCenter, self.status)
        p.end()

    def finish(self):
        """Some com fade (foto numa janela sobreposta: o Windows compõe a 60 fps, sem repintar a janela)."""
        if self._done:
            return
        self._done = True
        try:
            self.root.removeEventFilter(self)
            self.spinner.stop()
        except RuntimeError:
            return
        motion.fade_out_snapshot(self, 380)  # a página já montada aparece por baixo, sem repintar a cada quadro
        self.hide()
        self.deleteLater()
