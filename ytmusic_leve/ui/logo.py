"""Logo do app (cabeça = círculo escuro com play, arco de fone por cima e duas conchas), desenhado em vetor.

design/gen_logo.py exporta assets/app.ico e os PNGs; widgets.icon("app") usa o mesmo desenho em qualquer tamanho.
Nos tamanhos pequenos o arco e as conchas engrossam um pouco, para não sumirem.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

GOLD, DARK = QColor("#F2CE92"), QColor("#1B150F")


def draw(p: QPainter, s: float, small: float = 0.0):
    """Desenha o logo numa área s x s. small: 0 (grande) .. 1 (16 px) — engrossa o fone."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QPointF(s / 2, s * 0.54)
    r = s * 0.31                                    # cabeça
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(DARK)
    p.drawEllipse(c, r, r)
    # triângulo de play, de pontas arredondadas, levemente à direita (centro óptico)
    t = r * 0.62
    tri = QPainterPath()
    tri.moveTo(c.x() - t * 0.48, c.y() - t)
    tri.lineTo(c.x() + t * 0.95, c.y())
    tri.lineTo(c.x() - t * 0.48, c.y() + t)
    tri.closeSubpath()
    pen = QPen(GOLD, r * 0.16)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(GOLD)
    p.drawPath(tri)
    # arco do fone: por cima da cabeça, um pouco maior que ela
    band_w = s * (0.034 + 0.03 * small)
    ra = r * 1.16
    pen = QPen(GOLD, band_w)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(c.x() - ra, c.y() - ra, 2 * ra, 2 * ra), 8 * 16, 164 * 16)
    # conchas: retângulos bem arredondados, um pouco para fora do círculo, nas laterais
    cw, ch = s * (0.095 + 0.015 * small), s * 0.27
    cy = c.y() + r * 0.02
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(GOLD)
    for sign in (-1, 1):
        x = c.x() + sign * ra - cw / 2
        p.drawRoundedRect(QRectF(x, cy - ch / 2, cw, ch), cw / 2, cw / 2)


def render(px: int) -> QImage:
    img = QImage(px, px, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    draw(p, px, small=max(0.0, min(1.0, (64 - px) / 48)))
    p.end()
    return img
