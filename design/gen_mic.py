"""6 opções de ícone para o botão da letra, desenhadas pelo mesmo traço dos ícones do app e ao lado deles."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows")  # (offscreen não tem fontes)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPainterPath, QPen, QPolygonF  # noqa: E402

app = QGuiApplication([])
from ytmusic_leve.ui.widgets import icon  # noqa: E402

OUT = Path(__file__).parent / "mic"
OUT.mkdir(exist_ok=True)
TEXT, GOLD, BG = QColor("#F6EFE3"), QColor("#F0CF9C"), QColor("#0E1012")


def pen(p, c, w=2.2):
    pe = QPen(c, w)
    pe.setCapStyle(Qt.PenCapStyle.RoundCap)
    pe.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pe)
    p.setBrush(Qt.BrushStyle.NoBrush)


def m1(p, c):  # cápsula cheia, arco e base (o mais "sólido")
    pen(p, c)
    p.setBrush(c)
    p.drawRoundedRect(QRectF(8.5, 2, 7, 12), 3.5, 3.5)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(4.5, 4, 15, 14.5), 200 * 16, 140 * 16)
    p.drawLine(12, 18.5, 12, 22)
    p.drawLine(8.5, 22, 15.5, 22)


def m2(p, c):  # contorno grande (ocupa a grade toda, como o repetir)
    pen(p, c)
    p.drawRoundedRect(QRectF(8, 1.5, 8, 13), 4, 4)
    p.drawArc(QRectF(4, 3.5, 16, 15.5), 200 * 16, 140 * 16)
    p.drawLine(12, 19, 12, 22.5)
    p.drawLine(8, 22.5, 16, 22.5)


def m3(p, c):  # karaokê: cabeça redonda e cabo inclinado
    pen(p, c)
    p.drawEllipse(QPointF(15.5, 8.5), 5.2, 5.2)
    p.drawLine(QPointF(12.0, 12.2), QPointF(4, 20.5))
    p.drawLine(QPointF(13.4, 5.5), QPointF(18.5, 10.6))
    p.drawLine(QPointF(11.2, 15.2), QPointF(8.8, 12.8))


def m4(p, c):  # microfone com ondas de som ao lado
    pen(p, c)
    p.setBrush(c)
    p.drawRoundedRect(QRectF(9, 3, 6, 11), 3, 3)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(6, 5, 12, 12.5), 200 * 16, 140 * 16)
    p.drawLine(12, 17.5, 12, 21)
    p.drawArc(QRectF(1.5, 4.5, 6, 10), 110 * 16, 140 * 16)
    p.drawArc(QRectF(16.5, 4.5, 6, 10), -70 * 16, 140 * 16)


def m5(p, c):  # vintage: cabeça oval com grade
    pen(p, c)
    p.drawRoundedRect(QRectF(6.5, 1.5, 11, 14), 5.5, 5.5)
    pen(p, c, 1.6)
    for y in (5.5, 8.5, 11.5):
        p.drawLine(QPointF(9, y), QPointF(15, y))
    pen(p, c)
    p.drawLine(12, 15.5, 12, 20)
    p.drawLine(7.5, 21.5, 16.5, 21.5)


def m6(p, c):  # não é microfone: nota musical sobre linhas de texto (letra)
    pen(p, c)
    p.drawLine(3, 6, 11, 6)
    p.drawLine(3, 11, 11, 11)
    p.drawLine(3, 16, 8, 16)
    p.setBrush(c)
    p.drawEllipse(QPointF(15.5, 18), 3, 2.6)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(18.4, 18), QPointF(18.4, 4))
    path = QPainterPath(QPointF(18.4, 4))
    path.cubicTo(QPointF(20, 6), QPointF(22, 6.5), QPointF(22, 9.5))
    p.drawPath(path)


OPTS = [("1 · Microfone cheio", m1), ("2 · Microfone grande (contorno)", m2), ("3 · Microfone de karaokê", m3),
        ("4 · Microfone com ondas", m4), ("5 · Microfone vintage", m5), ("6 · Nota + linhas (letra)", m6)]
S = 18          # tamanho dos ícones da barra
SCALE = 3       # imagem ampliada para dar para ver


def draw_icon(p, fn, x, y, c, size=S):
    p.save()
    p.translate(x, y)
    p.scale(size / 24, size / 24)
    fn(p, c)
    p.restore()


W, ROW = 520, 64
img = QImage(W * SCALE, (ROW * len(OPTS) + 40) * SCALE, QImage.Format.Format_ARGB32)
img.fill(BG)
p = QPainter(img)
p.setRenderHint(QPainter.RenderHint.Antialiasing)
p.scale(SCALE, SCALE)
f = QFont("Segoe UI", 8)
f.setBold(True)
p.setFont(f)
p.setPen(QColor(246, 239, 227, 110))
p.drawText(QRectF(250, 8, 120, 16), Qt.AlignmentFlag.AlignLeft, "desligado")
p.drawText(QRectF(330, 8, 120, 16), Qt.AlignmentFlag.AlignLeft, "ligado")
p.drawText(QRectF(400, 8, 120, 16), Qt.AlignmentFlag.AlignLeft, "vizinhos")
for k, (name, fn) in enumerate(OPTS):
    y = 34 + k * ROW
    p.setPen(TEXT)
    p.drawText(QRectF(14, y, 230, 20), Qt.AlignmentFlag.AlignVCenter, name)
    draw_icon(p, fn, 262, y + 1, TEXT)                     # desligado (mesma cor dos outros ícones)
    draw_icon(p, fn, 336, y + 1, GOLD)                     # ligado: dourado + traço
    p.setPen(QPen(GOLD, 2))
    p.drawLine(QPointF(333, y + 24), QPointF(357, y + 24))
    for j, (nm, sz) in enumerate((("repeat", 18), ("shuffle", 18), ("mini", 18), ("queue", 20))):
        icon(nm, sz, "#F6EFE3").paint(p, 400 + j * 30, y + 1 - (sz - 18) // 2, sz, sz)
p.end()
img.save(str(OUT / "icones-letra.png"))
print("ok")
