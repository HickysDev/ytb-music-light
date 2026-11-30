"""6 estilos para TODOS os ícones do app. Cada folha: faixa da barra do player (contexto) + grade com todos os ícones."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows")  # (offscreen não tem fontes)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (QBrush, QColor, QFont, QGuiApplication, QImage, QPainter, QPainterPath,  # noqa: E402
                           QPen, QPolygonF)

app = QGuiApplication([])
OUT = Path(__file__).parent / "icones"
OUT.mkdir(exist_ok=True)
TEXT, GOLD, BG = QColor("#F6EFE3"), QColor("#F0CF9C"), QColor("#16110D")


class St:
    def __init__(self, w=2.2, cap="round", fill=None, corner=1.0):
        self.w, self.cap, self.fill, self.corner = w, cap, fill, corner   # fill: None | "solid" | "duo"


class Pen:
    """Desenha formas no estilo: contorno (+ preenchimento sólido ou translúcido), linhas sempre com traço."""

    def __init__(self, p, st, c):
        self.p, self.st, self.c = p, st, c
        pe = QPen(c, st.w)
        pe.setCapStyle(Qt.PenCapStyle.RoundCap if st.cap == "round" else Qt.PenCapStyle.SquareCap)
        pe.setJoinStyle(Qt.PenJoinStyle.RoundJoin if st.cap == "round" else Qt.PenJoinStyle.MiterJoin)
        self.pen = pe

    def shape(self, path: QPainterPath, solid_ok=True):
        p, st = self.p, self.st
        if st.fill == "solid" and solid_ok:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self.c)
            p.drawPath(path)
            p.setPen(self.pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            return
        if st.fill == "duo":
            dc = QColor(self.c)
            dc.setAlpha(70)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(dc)
            p.drawPath(path)
        p.setPen(self.pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    def fill(self, path: QPainterPath):  # sempre cheio (triângulo do play etc.)
        self.p.setPen(self.pen)
        self.p.setBrush(self.c)
        self.p.drawPath(path)

    def line(self, *pts):
        self.p.setPen(self.pen)
        self.p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath(QPointF(*pts[0]))
        for q in pts[1:]:
            path.lineTo(QPointF(*q))
        self.p.drawPath(path)

    def arc(self, r, a0, span):
        self.p.setPen(self.pen)
        self.p.setBrush(Qt.BrushStyle.NoBrush)
        self.p.drawArc(QRectF(*r), int(a0 * 16), int(span * 16))


def poly(*pts, close=True):
    path = QPainterPath(QPointF(*pts[0]))
    for q in pts[1:]:
        path.lineTo(QPointF(*q))
    if close:
        path.closeSubpath()
    return path


def rrect(x, y, w, h, r, k=1.0):
    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), r * k, r * k)
    return path


def ell(cx, cy, rx, ry=None):
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), rx, ry if ry is not None else rx)
    return path


# ---------------------------------------------------------------- ícones (grade 24x24)
def i_play(d): d.fill(poly((7, 4.5), (19.5, 12), (7, 19.5)))
def i_pause(d): d.fill(rrect(6, 4.5, 4, 15, 1, d.st.corner)); d.fill(rrect(14, 4.5, 4, 15, 1, d.st.corner))
def i_next(d): d.fill(poly((5, 5), (15, 12), (5, 19))); d.line((18.5, 5), (18.5, 19))
def i_prev(d): d.fill(poly((19, 5), (9, 12), (19, 19))); d.line((5.5, 5), (5.5, 19))


def i_shuffle(d):
    d.line((3, 7), (8, 7), (15, 17), (21, 17)); d.line((3, 17), (8, 17), (15, 7), (21, 7))
    d.line((18, 4), (21, 7), (18, 10)); d.line((18, 14), (21, 17), (18, 20))


def i_repeat(d):
    d.line((17, 3.5), (20.5, 7), (17, 10.5)); d.line((20.5, 7), (7, 7))
    path = QPainterPath(QPointF(7, 7)); path.cubicTo(QPointF(4.5, 7), QPointF(3.5, 9), QPointF(3.5, 11)); d.p.setPen(d.pen); d.p.drawPath(path)
    d.line((7, 20.5), (3.5, 17), (7, 13.5)); d.line((3.5, 17), (17, 17))
    path = QPainterPath(QPointF(17, 17)); path.cubicTo(QPointF(19.5, 17), QPointF(20.5, 15), QPointF(20.5, 13)); d.p.drawPath(path)


def speaker(d):
    d.shape(poly((3.5, 9), (7.5, 9), (12.5, 4.5), (12.5, 19.5), (7.5, 15), (3.5, 15)))


def i_volume(d): speaker(d); d.arc((10.5, 8, 7, 8), -55, 110); d.arc((10.5, 4.5, 11, 15), -55, 110)
def i_mute(d): speaker(d); d.line((16, 9), (21, 15)); d.line((21, 9), (16, 15))


def thumb(d):
    d.shape(rrect(3, 10, 4, 10, 1, d.st.corner))
    d.shape(poly((9, 10), (12.5, 3), (14.5, 4), (14.5, 9), (20, 9), (21, 11), (19, 19.5), (9, 20)))


def i_like(d): thumb(d)


def i_dislike(d):
    d.p.save(); d.p.translate(0, 24); d.p.scale(1, -1); thumb(d); d.p.restore()


def i_queue(d): d.line((4, 6), (20, 6)); d.line((4, 12), (20, 12)); d.line((4, 18), (13, 18))


def i_mic(d):
    d.shape(rrect(8.5, 2, 7, 12.5, 3.5))
    d.arc((4.5, 4.5, 15, 14), 200, 140); d.line((12, 18.5), (12, 22)); d.line((8.5, 22), (15.5, 22))


def i_mini(d): d.shape(rrect(3, 5, 18, 14, 2, d.st.corner), solid_ok=False); d.fill(rrect(12, 12, 7, 5, 1, d.st.corner))
def i_panel(d): d.shape(rrect(3.5, 4.5, 17, 15, 2, d.st.corner), solid_ok=False); d.line((14.5, 4.5), (14.5, 19.5))
def i_up(d): d.line((5, 15.5), (12, 8.5), (19, 15.5))
def i_down(d): d.line((5, 8.5), (12, 15.5), (19, 8.5))
def i_back(d): d.line((15, 5), (8, 12), (15, 19))
def i_fwd(d): d.line((9, 5), (16, 12), (9, 19))
def i_search(d): d.shape(ell(10.5, 10.5, 6.5), solid_ok=False); d.line((15.5, 15.5), (20.5, 20.5))
def i_home(d): d.shape(poly((3.5, 11), (12, 3.5), (20.5, 11), (20.5, 20.5), (14.5, 20.5), (14.5, 14), (9.5, 14), (9.5, 20.5), (3.5, 20.5)))


def i_explore(d):
    d.shape(ell(12, 12, 9), solid_ok=False)
    d.fill(poly((15.5, 8.5), (13.5, 13.5), (8.5, 15.5), (10.5, 10.5)))


def i_library(d):
    d.shape(rrect(3.5, 4, 4.5, 16.5, 1, d.st.corner)); d.shape(rrect(10, 4, 4.5, 16.5, 1, d.st.corner))
    d.shape(poly((16, 5.5), (19.5, 4.5), (21, 19.5), (17.5, 20.5)))


def i_settings(d):
    import math
    path = QPainterPath()
    pts = []
    for i in range(8):
        a = i * math.pi / 4
        for da, r in ((-0.30, 6.8), (-0.17, 9.4), (0.17, 9.4), (0.30, 6.8)):
            pts.append(QPointF(12 + r * math.cos(a + da), 12 + r * math.sin(a + da)))
    path.addPolygon(QPolygonF(pts)); path.closeSubpath()
    hole = ell(12, 12, 3)
    d.shape(path.subtracted(hole) if d.st.fill == "solid" else path)
    if d.st.fill != "solid":
        d.p.setPen(d.pen); d.p.setBrush(Qt.BrushStyle.NoBrush); d.p.drawPath(hole)


def i_timer(d): d.shape(ell(12, 13.5, 8), solid_ok=False); d.line((12, 13.5), (12, 9)); d.line((12, 13.5), (15, 15.5)); d.line((9.5, 2.5), (14.5, 2.5))
def i_more(d): [d.fill(ell(12, y, 1.4)) for y in (5.5, 12, 18.5)]


def i_share(d):
    d.line((14, 5), (20, 11), (14, 17))
    path = QPainterPath(QPointF(20, 11)); path.lineTo(12, 11); path.cubicTo(QPointF(7, 11), QPointF(4, 14), QPointF(4, 19.5))
    d.p.setPen(d.pen); d.p.setBrush(Qt.BrushStyle.NoBrush); d.p.drawPath(path)


def i_radio(d):
    d.fill(ell(12, 12, 2.2))
    for r in (5.5, 9.5):
        d.arc((12 - r, 12 - r, 2 * r, 2 * r), 135, 90); d.arc((12 - r, 12 - r, 2 * r, 2 * r), -45, 90)


def i_artist(d): d.shape(ell(12, 8, 4.2)); d.shape(poly((4, 21), (5, 16.5), (9, 14), (15, 14), (19, 16.5), (20, 21)))
def i_save(d): d.shape(poly((6.5, 3.5), (17.5, 3.5), (17.5, 20.5), (12, 16.5), (6.5, 20.5)))
def i_add(d): d.line((4, 6), (15, 6)); d.line((4, 11), (15, 11)); d.line((4, 16), (10, 16)); d.line((17.5, 13.5), (17.5, 20.5)); d.line((14, 17), (21, 17))
def i_expand(d): [d.line((x, y + 5 * sy), (x, y), (x + 5 * sx, y)) for x, y, sx, sy in ((4, 4, 1, 1), (20, 4, -1, 1), (4, 20, 1, -1), (20, 20, -1, -1))]


ICONS = [("Tocar", i_play), ("Pausar", i_pause), ("Anterior", i_prev), ("Próxima", i_next), ("Aleatório", i_shuffle),
         ("Repetir", i_repeat), ("Volume", i_volume), ("Mudo", i_mute), ("Curtir", i_like), ("Não gostei", i_dislike),
         ("Letra", i_mic), ("Fila", i_queue), ("Miniplayer", i_mini), ("Painel", i_panel), ("Tocando agora", i_up),
         ("Recolher", i_down), ("Voltar", i_back), ("Avançar", i_fwd), ("Buscar", i_search), ("Início", i_home),
         ("Explorar", i_explore), ("Biblioteca", i_library), ("Configurações", i_settings), ("Timer", i_timer),
         ("Mais", i_more), ("Compartilhar", i_share), ("Rádio", i_radio), ("Artista", i_artist), ("Salvar", i_save),
         ("Pôr na fila", i_add), ("Tela cheia", i_expand)]

STYLES = [
    ("1 · Atual (traço médio arredondado)", St(2.2)),
    ("2 · Traço fino (leve, estilo Lucide)", St(1.6)),
    ("3 · Sólido (cheio, estilo Material)", St(1.8, fill="solid")),
    ("4 · Duotone (contorno + preenchimento suave)", St(2.0, fill="duo")),
    ("5 · Traço grosso arredondado (estilo Phosphor Bold)", St(2.8)),
    ("6 · Geométrico de cantos retos", St(2.0, cap="square", corner=0.0)),
]


def draw(p, fn, st, x, y, size, c):
    p.save()
    p.translate(x, y)
    p.scale(size / 24, size / 24)
    fn(Pen(p, st, c))
    p.restore()


SCALE = 2
for k, (name, st) in enumerate(STYLES, 1):
    W, H = 900, 560
    img = QImage(W * SCALE, H * SCALE, QImage.Format.Format_ARGB32)
    img.fill(BG)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(SCALE, SCALE)
    f = QFont("Segoe UI", 13)
    f.setBold(True)
    p.setFont(f)
    p.setPen(GOLD)
    p.drawText(QRectF(24, 14, 860, 28), Qt.AlignmentFlag.AlignVCenter, name)
    # faixa da barra do player (contexto real: tamanhos da barra)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 110))
    p.drawRoundedRect(QRectF(20, 54, 860, 64), 12, 12)
    draw(p, i_prev, st, 40, 75, 22, TEXT)
    p.setBrush(TEXT)
    p.drawEllipse(QPointF(92, 86), 21, 21)
    draw(p, i_pause, st, 81, 75, 22, QColor("#2C2315"))
    draw(p, i_next, st, 124, 75, 22, TEXT)
    f2 = QFont("Segoe UI", 9)
    p.setFont(f2)
    p.setPen(QColor(246, 239, 227, 150))
    p.drawText(QRectF(160, 76, 80, 20), Qt.AlignmentFlag.AlignVCenter, "1:21 / 3:34")
    p.setPen(TEXT)
    p.drawText(QRectF(300, 66, 200, 20), Qt.AlignmentFlag.AlignVCenter, "Nome da música")
    p.setPen(QColor(246, 239, 227, 150))
    p.drawText(QRectF(300, 86, 200, 20), Qt.AlignmentFlag.AlignVCenter, "Artista")
    for j, fn in enumerate((i_dislike, i_like, i_more)):
        draw(p, fn, st, 470 + j * 34, 77, 18, TEXT)
    x = 590
    for fn, sz, col in ((i_timer, 18, TEXT), (i_volume, 20, TEXT), (i_mic, 18, GOLD), (i_repeat, 18, TEXT),
                        (i_shuffle, 18, GOLD), (i_mini, 18, TEXT), (i_queue, 20, TEXT), (i_up, 20, TEXT)):
        draw(p, fn, st, x, 86 - sz / 2, sz, col)
        x += 36
    # grade com todos
    cols = 8
    f3 = QFont("Segoe UI", 8)
    for i, (label, fn) in enumerate(ICONS):
        cx = 24 + (i % cols) * 108
        cy = 144 + (i // cols) * 100
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 10))
        p.drawRoundedRect(QRectF(cx, cy, 98, 88), 10, 10)
        draw(p, fn, st, cx + 33, cy + 14, 32, TEXT)
        p.setFont(f3)
        p.setPen(QColor(246, 239, 227, 140))
        p.drawText(QRectF(cx, cy + 58, 98, 22), Qt.AlignmentFlag.AlignCenter, label)
    p.end()
    img.save(str(OUT / f"icones-{k}.png"))
print("ok")
