"""Desenho dos ícones no estilo duotone: contorno de 2 px arredondado + preenchimento translúcido das formas.

Todos numa grade 24x24, com o mesmo peso visual (o tamanho final vem de quem pede o ícone). `draw(name, painter,
color)` devolve False para nomes que não são daqui (widgets.icon cai no desenho antigo).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainterPath, QPen, QPolygonF

STROKE = 2.0
DUO_ALPHA = 70          # preenchimento translúcido das formas (o "duo" do duotone)


class _Pen:
    def __init__(self, p, c: QColor, solid: bool = False):
        self.p, self.c, self.solid = p, c, solid
        pe = QPen(c, STROKE)
        pe.setCapStyle(Qt.PenCapStyle.RoundCap)
        pe.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        self.pen = pe

    def shape(self, path: QPainterPath, duo: bool = True):
        """Forma: preenchimento translúcido (ou cheio, nos estados "ligado") + contorno."""
        p = self.p
        if self.solid or duo:
            fc = QColor(self.c)
            if not self.solid:
                fc.setAlpha(DUO_ALPHA)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fc)
            p.drawPath(path)
        p.setPen(self.pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    def fill(self, path: QPainterPath):
        self.p.setPen(self.pen)
        self.p.setBrush(self.c)
        self.p.drawPath(path)

    def path(self, path: QPainterPath):
        self.p.setPen(self.pen)
        self.p.setBrush(Qt.BrushStyle.NoBrush)
        self.p.drawPath(path)

    def line(self, *pts):
        path = QPainterPath(QPointF(*pts[0]))
        for q in pts[1:]:
            path.lineTo(QPointF(*q))
        self.path(path)

    def arc(self, r, a0, span):
        self.p.setPen(self.pen)
        self.p.setBrush(Qt.BrushStyle.NoBrush)
        self.p.drawArc(QRectF(*r), int(a0 * 16), int(span * 16))


def _poly(*pts):
    path = QPainterPath(QPointF(*pts[0]))
    for q in pts[1:]:
        path.lineTo(QPointF(*q))
    path.closeSubpath()
    return path


def _rr(x, y, w, h, r):
    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), r, r)
    return path


def _ell(cx, cy, rx, ry=None):
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), rx, ry if ry is not None else rx)
    return path


# ---------------------------------------------------------------- ícones
def _play(d): d.fill(_poly((7, 4.5), (19.5, 12), (7, 19.5)))
def _pause(d): d.fill(_rr(6, 4.5, 4, 15, 1)); d.fill(_rr(14, 4.5, 4, 15, 1))
def _next(d): d.fill(_poly((5, 5), (15, 12), (5, 19))); d.line((18.5, 5), (18.5, 19))
def _prev(d): d.fill(_poly((19, 5), (9, 12), (19, 19))); d.line((5.5, 5), (5.5, 19))


def _shuffle(d):
    d.line((3, 7), (8, 7), (15, 17), (21, 17))
    d.line((3, 17), (8, 17), (15, 7), (21, 7))
    d.line((18, 4), (21, 7), (18, 10))
    d.line((18, 14), (21, 17), (18, 20))


def _repeat(d, one=False):
    d.line((17, 3.5), (20.5, 7), (17, 10.5))
    d.line((20.5, 7), (7, 7))
    path = QPainterPath(QPointF(7, 7))
    path.cubicTo(QPointF(4.5, 7), QPointF(3.5, 9), QPointF(3.5, 11))
    d.path(path)
    d.line((7, 20.5), (3.5, 17), (7, 13.5))
    d.line((3.5, 17), (17, 17))
    path = QPainterPath(QPointF(17, 17))
    path.cubicTo(QPointF(19.5, 17), QPointF(20.5, 15), QPointF(20.5, 13))
    d.path(path)
    if one:
        f = QFont("Segoe UI", 7, QFont.Weight.Bold)
        d.p.setFont(f)
        d.p.setPen(d.c)
        d.p.drawText(QRectF(7, 7.5, 10, 9.5), Qt.AlignmentFlag.AlignCenter, "1")


def _speaker(d): d.shape(_poly((3.5, 9), (7.5, 9), (12.5, 4.5), (12.5, 19.5), (7.5, 15), (3.5, 15)))
def _volume(d): _speaker(d); d.arc((10.5, 8, 7, 8), -55, 110); d.arc((10.5, 4.5, 11, 15), -55, 110)
def _mute(d): _speaker(d); d.line((16, 9), (21, 15)); d.line((21, 9), (16, 15))


def _thumb(d):
    d.shape(_rr(3, 10, 4, 10, 1))
    d.shape(_poly((9, 10), (12.5, 3), (14.5, 4), (14.5, 9), (20, 9), (21, 11), (19, 19.5), (9, 20)))


def _like(d): _thumb(d)


def _dislike(d):
    d.p.save()
    d.p.translate(0, 24)
    d.p.scale(1, -1)
    _thumb(d)
    d.p.restore()


def _queue(d): d.line((4, 6), (20, 6)); d.line((4, 12), (20, 12)); d.line((4, 18), (13, 18))


def _mic(d):  # (largo e alto como os vizinhos: ocupa a grade quase toda)
    d.shape(_rr(7.5, 1.5, 9, 13.5, 4.5))
    d.arc((3.5, 4, 17, 15.5), 200, 140)
    d.line((12, 19.5), (12, 22.5))
    d.line((7.5, 22.5), (16.5, 22.5))


def _mini(d): d.shape(_rr(3, 5, 18, 14, 2)); d.fill(_rr(12, 12, 7, 5, 1))
def _panel(d): d.shape(_rr(3.5, 4.5, 17, 15, 2)); d.line((14.5, 4.5), (14.5, 19.5))
def _up(d): d.line((5, 15.5), (12, 8.5), (19, 15.5))
def _down(d): d.line((5, 8.5), (12, 15.5), (19, 8.5))
def _back(d): d.line((15, 5), (8, 12), (15, 19))
def _forward(d): d.line((9, 5), (16, 12), (9, 19))
def _search(d): d.shape(_ell(10.5, 10.5, 6.5)); d.line((15.5, 15.5), (20.5, 20.5))


def _home(d):
    d.shape(_poly((3.5, 11), (12, 3.5), (20.5, 11), (20.5, 20.5), (14.5, 20.5), (14.5, 14), (9.5, 14), (9.5, 20.5),
                  (3.5, 20.5)))


def _explore(d): d.shape(_ell(12, 12, 9)); d.fill(_poly((15.5, 8.5), (13.5, 13.5), (8.5, 15.5), (10.5, 10.5)))


def _library(d):
    d.shape(_rr(3.5, 4, 4.5, 16.5, 1))
    d.shape(_rr(10, 4, 4.5, 16.5, 1))
    d.shape(_poly((16, 5.5), (19.5, 4.5), (21, 19.5), (17.5, 20.5)))


def _settings(d):
    pts = []
    for i in range(8):
        a = i * math.pi / 4
        for da, r in ((-0.30, 6.8), (-0.17, 9.4), (0.17, 9.4), (0.30, 6.8)):
            pts.append(QPointF(12 + r * math.cos(a + da), 12 + r * math.sin(a + da)))
    path = QPainterPath()
    path.addPolygon(QPolygonF(pts))
    path.closeSubpath()
    hole = _ell(12, 12, 3)
    d.shape(path.subtracted(hole))
    d.path(hole)


def _timer(d):
    d.shape(_ell(12, 13.5, 8))
    d.line((12, 13.5), (12, 9))
    d.line((12, 13.5), (15, 15.5))
    d.line((9.5, 2.5), (14.5, 2.5))


def _trash(d):
    d.line((4, 7), (20, 7))
    d.line((9.5, 7), (9.5, 4), (14.5, 4), (14.5, 7))
    d.shape(_poly((6.5, 7), (17.5, 7), (16.6, 20), (7.4, 20)))
    d.line((10, 11), (10, 16))
    d.line((14, 11), (14, 16))


def _close(d): d.line((6, 6), (18, 18)); d.line((18, 6), (6, 18))


def _lock(d):
    d.shape(_rr(5, 10.5, 14, 10, 2.5))
    path = QPainterPath(QPointF(8.5, 10.5))
    path.lineTo(8.5, 8)
    path.cubicTo(QPointF(8.5, 2.5), QPointF(15.5, 2.5), QPointF(15.5, 8))
    path.lineTo(15.5, 10.5)
    d.path(path)


def _link(d):
    d.arc((3, 9, 11, 6), 90, 180)
    d.line((8, 9), (11, 9))
    d.line((8, 15), (11, 15))
    d.arc((10, 9, 11, 6), -90, 180)
    d.line((9, 12), (15, 12))


def _globe(d):
    d.shape(_ell(12, 12, 9))
    d.arc((7.5, 3, 9, 18), 0, 360)
    d.line((3, 12), (21, 12))


def _more(d):
    for y in (5.5, 12, 18.5):
        d.fill(_ell(12, y, 1.4))


def _share(d):
    d.line((14, 5), (20, 11), (14, 17))
    path = QPainterPath(QPointF(20, 11))
    path.lineTo(12, 11)
    path.cubicTo(QPointF(7, 11), QPointF(4, 14), QPointF(4, 19.5))
    d.path(path)


def _radio(d):
    d.fill(_ell(12, 12, 2.2))
    for r in (5.5, 9.5):
        d.arc((12 - r, 12 - r, 2 * r, 2 * r), 135, 90)
        d.arc((12 - r, 12 - r, 2 * r, 2 * r), -45, 90)


def _artist(d): d.shape(_ell(12, 8, 4.2)); d.shape(_poly((4, 21), (5, 16.5), (9, 14), (15, 14), (19, 16.5), (20, 21)))
def _save(d): d.shape(_poly((6.5, 3.5), (17.5, 3.5), (17.5, 20.5), (12, 16.5), (6.5, 20.5)))


def _queueadd(d):
    d.line((4, 6), (15, 6))
    d.line((4, 11), (15, 11))
    d.line((4, 16), (10, 16))
    d.line((17.5, 13.5), (17.5, 20.5))
    d.line((14, 17), (21, 17))


def _corners(d, inward):
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        cx, cy = (4 if sx > 0 else 20), (4 if sy > 0 else 20)
        if inward:  # (sair da tela cheia) canto 5 px para dentro, braços para fora
            x, y = cx + sx * 5, cy + sy * 5
            d.line((x - sx * 5, y), (x, y), (x, y - sy * 5))
        else:
            d.line((cx, cy + sy * 5), (cx, cy), (cx + sx * 5, cy))


ART = {
    "play": _play, "pause": _pause, "next": _next, "prev": _prev, "shuffle": _shuffle, "repeat": _repeat,
    "repeat1": lambda d: _repeat(d, True), "volume": _volume, "mute": _mute, "like": _like, "dislike": _dislike,
    "liked": _like, "disliked": _dislike, "queue": _queue, "mic": _mic, "mini": _mini, "panel": _panel, "up": _up,
    "down": _down, "back": _back, "forward": _forward, "search": _search, "home": _home, "explore": _explore,
    "library": _library, "settings": _settings, "timer": _timer, "more": _more, "share": _share, "radio": _radio,
    "artist": _artist, "save": _save, "saved": _save, "queueadd": _queueadd,
    "trash": _trash, "close": _close, "lock": _lock, "link": _link, "globe": _globe, "expand": lambda d: _corners(d, False), "shrink": lambda d: _corners(d, True),
}
SOLID = {"liked", "disliked", "saved"}   # estados "ligado": a forma fica cheia


def draw(name: str, p, color: QColor) -> bool:
    """Desenha o ícone `name` (grade 24x24 já escalada no painter). False se o nome não é deste estilo."""
    fn = ART.get(name)
    if fn is None:
        return False
    fn(_Pen(p, QColor(color), solid=name in SOLID))
    return True
