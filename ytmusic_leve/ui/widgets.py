"""Componentes reutilizáveis: lista de faixas, cards, carrossel, layout em fluxo, ícones."""
from __future__ import annotations

import functools

from PySide6.QtCore import (QAbstractListModel, QModelIndex, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal)
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLayout, QListView, QPushButton, QScrollArea, QSlider,
                               QSizePolicy, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget)

from .. import images
from ..models import Track, best_thumb, fmt_time, item_kind
from . import style

# ---------------------------------------------------------------- ícones desenhados (sem arquivos)


_ICONS: dict = {}


def icon(name: str, size: int = 20, color: str = style.TEXT) -> QIcon:
    key = (name, size, color)
    ic = _ICONS.get(key)
    if ic is None:
        if len(_ICONS) > 400:
            _ICONS.clear()
        ic = _ICONS[key] = _make_icon(name, size, color)
    return ic


def _make_icon(name: str, size: int = 20, color: str = style.TEXT) -> QIcon:
    if name == "app":  # o logo (cabeça com fone) em vetor, no tamanho pedido
        from .logo import render
        return QIcon(QPixmap.fromImage(render(size * 2)))
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(2 * size / 24, 2 * size / 24)  # desenha numa grade 24x24
    c = QColor(color)
    from . import icon_art
    if icon_art.draw(name, p, c):  # estilo duotone (contorno + preenchimento suave), igual em todos os ícones
        p.end()
        return QIcon(pm)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)

    def poly(*pts):
        p.drawPolygon(QPolygonF([QPoint(*xy) for xy in pts]))

    if name == "play":
        poly((7, 4), (20, 12), (7, 20))
    elif name == "pause":
        p.drawRect(6, 4, 4, 16); p.drawRect(14, 4, 4, 16)
    elif name == "next":
        poly((5, 5), (15, 12), (5, 19)); p.drawRect(16, 5, 3, 14)
    elif name == "prev":
        poly((19, 5), (9, 12), (19, 19)); p.drawRect(5, 5, 3, 14)
    elif name in ("shuffle", "repeat", "repeat1", "queue", "volume", "mute", "back", "forward",
                  "lyrics", "search", "home", "explore", "library", "panel", "more", "timer", "mini", "settings",
                  "up", "down", "artist", "share", "expand", "shrink", "blur", "balloon", "mic"):
        from PySide6.QtGui import QPen
        pen = QPen(c, 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if name == "shuffle":
            p.drawLine(4, 7, 9, 7); p.drawLine(9, 7, 15, 17); p.drawLine(15, 17, 20, 17)
            p.drawLine(4, 17, 9, 17); p.drawLine(9, 17, 15, 7); p.drawLine(15, 7, 20, 7)
            p.drawLine(17, 4, 20, 7); p.drawLine(17, 10, 20, 7); p.drawLine(17, 14, 20, 17); p.drawLine(17, 20, 20, 17)
        elif name in ("repeat", "repeat1"):
            p.drawRoundedRect(4, 7, 16, 10, 3, 3)
            p.drawLine(14, 4, 17, 7); p.drawLine(14, 10, 17, 7)
            if name == "repeat1":
                f = QFont("Segoe UI", 7, QFont.Weight.Bold)
                p.setFont(f)
                p.drawText(QRect(4, 7, 16, 10), Qt.AlignmentFlag.AlignCenter, "1")
        elif name == "queue":
            p.drawLine(4, 6, 20, 6); p.drawLine(4, 12, 20, 12); p.drawLine(4, 18, 13, 18)
        elif name in ("volume", "mute"):
            p.setBrush(c)
            poly((4, 9), (8, 9), (13, 5), (13, 19), (8, 15), (4, 15))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if name == "volume":
                p.drawArc(QRect(12, 8, 6, 8), -60 * 16, 120 * 16)
                p.drawArc(QRect(12, 5, 9, 14), -60 * 16, 120 * 16)
            else:
                p.drawLine(16, 9, 21, 15); p.drawLine(21, 9, 16, 15)
        elif name == "back":
            p.drawLine(15, 5, 8, 12); p.drawLine(8, 12, 15, 19)
        elif name == "up":
            p.drawLine(5, 15, 12, 8); p.drawLine(12, 8, 19, 15)
        elif name == "down":
            p.drawLine(5, 9, 12, 16); p.drawLine(12, 16, 19, 9)
        elif name == "forward":
            p.drawLine(9, 5, 16, 12); p.drawLine(16, 12, 9, 19)
        elif name == "mic":  # microfone de karaokê: letra
            p.drawRoundedRect(QRectF(9, 3, 6, 11), 3, 3)
            p.drawArc(QRectF(5, 4, 14, 14), 180 * 16, 180 * 16)
            p.drawLine(12, 18, 12, 21)
        elif name == "balloon":  # balão de fala com linhas: letra
            p.drawPolygon(QPolygonF([QPointF(4, 5), QPointF(20, 5), QPointF(20, 16), QPointF(9, 16), QPointF(4, 20)]))
            p.drawLine(8, 9, 16, 9); p.drawLine(8, 12, 13, 12)
        elif name == "blur":  # gota com anéis: imagem desfocada
            p.drawEllipse(QPoint(12, 12), 3, 3)
            p.drawEllipse(QPoint(12, 12), 7, 7)
            p.drawEllipse(QPoint(12, 12), 10, 10)
        elif name in ("expand", "shrink"):  # quatro cantos: para fora = tela cheia, para dentro = sair
            for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                cx, cy = (4 if sx > 0 else 20), (4 if sy > 0 else 20)
                d, k = (0, 1) if name == "expand" else (5, -1)  # shrink: canto mais para dentro, braços para fora
                x, y = cx + sx * d, cy + sy * d
                p.drawLine(x, y, x + sx * 5 * k, y); p.drawLine(x, y, x, y + sy * 5 * k)
        elif name == "lyrics":
            p.drawLine(5, 7, 19, 7); p.drawLine(5, 12, 16, 12); p.drawLine(5, 17, 12, 17)
        elif name == "search":
            p.drawEllipse(5, 5, 10, 10); p.drawLine(14, 14, 20, 20)
        elif name == "home":
            p.drawPolyline(QPolygonF([QPoint(4, 11), QPoint(12, 4), QPoint(20, 11)]))
            p.drawPolyline(QPolygonF([QPoint(6, 10), QPoint(6, 20), QPoint(18, 20), QPoint(18, 10)]))
        elif name == "explore":
            p.drawEllipse(4, 4, 16, 16); p.drawLine(9, 15, 15, 9)
        elif name == "library":
            p.drawRect(4, 5, 4, 15); p.drawRect(10, 5, 4, 15); p.drawLine(16, 6, 20, 19)
        elif name == "settings":  # engrenagem: 8 dentes em volta e o furo no meio
            import math
            pts = []
            for i in range(8):
                a = i * math.pi / 4
                for da, r in ((-0.30, 7.0), (-0.17, 9.6), (0.17, 9.6), (0.30, 7.0)):
                    pts.append(QPointF(12 + r * math.cos(a + da), 12 + r * math.sin(a + da)))
            p.drawPolygon(QPolygonF(pts))
            p.drawEllipse(QPointF(12, 12), 3, 3)
        elif name == "timer":
            p.drawEllipse(4, 5, 16, 16); p.drawLine(12, 13, 12, 8); p.drawLine(12, 13, 15, 15); p.drawLine(9, 2, 15, 2)
        elif name == "mini":
            p.drawRect(3, 5, 18, 14); p.setBrush(c); p.drawRect(12, 12, 7, 5)
        elif name == "panel":
            p.drawRect(4, 5, 16, 14); p.drawLine(14, 5, 14, 19)
        elif name == "share":  # seta curva saindo (compartilhar)
            p.drawLine(14, 5, 20, 11); p.drawLine(20, 11, 14, 17)
            path = QPainterPath(QPointF(20, 11))
            path.lineTo(12, 11)
            path.cubicTo(QPointF(7, 11), QPointF(4, 14), QPointF(4, 19))
            p.drawPath(path)
        elif name == "artist":  # pessoa: cabeça e ombros
            p.drawEllipse(QPoint(12, 8), 4, 4)
            p.drawArc(4, 13, 16, 16, 0, 180 * 16)
        elif name == "more":
            p.setBrush(c)
            for y in (6, 12, 18):
                p.drawEllipse(QPoint(12, y), 1, 1)
    elif name in ("radio", "queueadd", "save", "saved"):
        from PySide6.QtGui import QPen
        pen = QPen(c, 2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if name == "radio":  # antena transmitindo
            p.setBrush(c)
            p.drawEllipse(QPointF(12, 12), 2, 2)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for r in (5, 9):
                p.drawArc(QRectF(12 - r, 12 - r, 2 * r, 2 * r), 135 * 16, 90 * 16)
                p.drawArc(QRectF(12 - r, 12 - r, 2 * r, 2 * r), -45 * 16, 90 * 16)
        elif name == "queueadd":  # lista com +
            p.drawLine(4, 6, 16, 6); p.drawLine(4, 11, 16, 11); p.drawLine(4, 16, 11, 16)
            p.drawLine(17, 14, 17, 20); p.drawLine(14, 17, 20, 17)
        else:  # marcador (salvar na biblioteca); cheio = já salvo
            if name == "saved":
                p.setBrush(c)
            p.drawPolygon(QPolygonF([QPointF(7, 4), QPointF(17, 4), QPointF(17, 20), QPointF(12, 16), QPointF(7, 20)]))
    elif name in ("like", "liked", "dislike", "disliked"):
        if name.startswith("dis"):
            p.translate(0, 24)
            p.scale(1, -1)  # polegar para baixo = espelho vertical
        filled = name in ("liked", "disliked")
        from PySide6.QtGui import QPen
        pen = QPen(c, 1.8)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(c if filled else Qt.BrushStyle.NoBrush)
        p.drawRect(3, 10, 4, 10)  # punho
        poly((9, 10), (12, 3), (14, 4), (14, 9), (20, 9), (21, 11), (19, 19), (9, 20))  # mão
    p.end()
    return QIcon(pm)


@functools.lru_cache(maxsize=32)  # o paint de cada linha pedia um QPixmap novo
def placeholder(size: int, circle: bool = False) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(255, 255, 255, 20))
    p.setPen(Qt.PenStyle.NoPen)
    if circle:
        p.drawEllipse(0, 0, size, size)
    else:
        p.drawRoundedRect(0, 0, size, size, 6, 6)
    p.end()
    return pm


# ---------------------------------------------------------------- lista de faixas


class TrackModel(QAbstractListModel):
    TrackRole = Qt.ItemDataRole.UserRole + 1

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tracks: list[Track] = []
        self.highlight: int = -1
        self.player_state = "idle"  # estado do player para o indicador da linha atual
        self.numbers = False
        self.selected: set[int] = set()   # linhas marcadas na caixinha (seleção em lote)
        self.start = 0            # numeração começa em start+1 (RankList: coluna da direita)
        self.header_fn = None     # row -> str | None: cabeçalho de grupo desenhado acima da linha (fila)
        self.episode_fn = None    # Track -> (estado, texto, fração) para linhas de episódio

    def set_tracks(self, tracks: list[Track]):
        self.beginResetModel()
        self.tracks = list(tracks)
        self.selected = set()
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.tracks)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.tracks):
            return None
        t = self.tracks[index.row()]
        if role == self.TrackRole:
            return t
        if role == Qt.ItemDataRole.DisplayRole:
            return t.title
        if role == Qt.ItemDataRole.ToolTipRole:
            return f"{t.title}\n{t.artist_text}" + (f" • {t.album['name']}" if t.album else "")
        return None


class TrackDelegate(QStyledItemDelegate):
    ROW = 56
    THUMB = 40
    HEADER = 30
    EP_ROW = 84

    def __init__(self, view, show_thumbs=True):
        super().__init__(view)
        self.view = view
        self.show_thumbs = show_thumbs
        self._fitted: dict[str, QPixmap] = {}

    def _header(self, index):
        fn = getattr(index.model(), "header_fn", None)
        return fn(index.row()) if fn else None

    def sizeHint(self, option, index):
        model = index.model()
        base = self.EP_ROW if getattr(model, "episode_fn", None) else self.ROW
        return QSize(200, base + (self.HEADER if self._header(index) else 0))

    BTN = 30   # área de clique dos ícones de ação (curtir, não gostei, mais)

    def zones(self, rect, index) -> dict:
        """Áreas clicáveis do hover (o paint desenha exatamente estas): play | like | dislike | more."""
        view = self.view
        actions, links = getattr(view, "actions", False), getattr(view, "links", False)
        if not (actions or links):
            return {}
        t = index.data(TrackModel.TrackRole)
        if t is None:
            return {}
        model = index.model()
        r = QRect(rect)
        if self._header(index):
            r.setTop(r.top() + self.HEADER)
        current = getattr(model, "highlight", -1) == index.row()
        if not actions:  # só os links (ex.: fila): largura de texto igual à do paint, com a duração
            if getattr(model, "episode_fn", None):
                return {}
            x0 = self._text_x(r, model)
            from PySide6.QtGui import QFontMetrics
            return {f"link:{tg[0]}:{tg[1]}": rc for _t, tg, rc in
                    self.sub_layout(t, QFontMetrics(view.font()), x0, r.top() + 29,
                                    r.right() - x0 - 56 - 10 - self._plays_w(t, r)) if tg}
        b = self.BTN
        cy = r.top() + r.height() // 2
        right = r.right() - 8
        z = {}
        if getattr(view, "selectable", False) and not getattr(model, "episode_fn", None):
            z["select"] = QRect(right - b + 1, cy - b // 2, b, b)   # caixinha de seleção, no canto direito
            right -= b + 2
        z["more"] = QRect(right - b + 1, cy - b // 2, b, b)
        right -= b + 2
        if getattr(model, "episode_fn", None):
            if not current:
                z["play"] = QRect(r.left() + 8, r.top() + (r.height() - 68) // 2, 120, 68)
            return z
        if getattr(view, "rating", False) and not t.is_episode:
            z["dislike"] = QRect(right - b + 1, cy - b // 2, b, b)
            right -= b + 2
            z["like"] = QRect(right - b + 1, cy - b // 2, b, b)
        icons_left = min(v.left() for v in z.values())
        x0 = self._text_x(r, model)
        from PySide6.QtGui import QFontMetrics
        for _text, target, rect in self.sub_layout(t, QFontMetrics(view.font()), x0, r.top() + 29,
                                                   icons_left - x0 - 8 - self._plays_w(t, r)):
            if target:
                z[f"link:{target[0]}:{target[1]}"] = rect
        # miniatura: ▶ nas outras faixas; na que está tocando, ⏸/▶ para pausar e continuar (funciona também
        # com a seleção ativa, quando clicar na linha marca em vez de tocar)
        name = "toggle" if current else "play"
        x = r.left() + 10
        if getattr(model, "numbers", False):
            if self.show_thumbs:
                z[name] = QRect(x + 36, r.top() + (r.height() - self.THUMB) // 2, self.THUMB, self.THUMB)
            else:
                z[name] = QRect(x, r.top() + (r.height() - 26) // 2, 30, 26)
        elif self.show_thumbs:
            z[name] = QRect(x, r.top() + (r.height() - self.THUMB) // 2, self.THUMB, self.THUMB)
        return z

    PLAYS_W = 160  # coluna "Tocou X vezes" (top músicas do artista, como no YouTube Music)

    def _plays_w(self, t, r) -> int:
        """Largura que a coluna de reproduções tira do texto (0 sem dado ou com a lista estreita)."""
        return self.PLAYS_W + 12 if getattr(t, "plays", None) and r.width() >= 640 else 0

    def _text_x(self, r, model) -> int:
        x = r.left() + 10
        if getattr(model, "numbers", False):
            x += 36
        if self.show_thumbs:
            x += self.THUMB + 12
        return x

    @staticmethod
    def sub_layout(t, fm, x, y, max_w):
        """Subtítulo "Artista, Artista • Álbum" em pedaços: [(texto, destino|None, QRect)].
        destino = ("artist"|"podcast"|"album", id) para os nomes que levam a uma página."""
        segs = []
        arts = [a for a in (t.artists or []) if a.get("name")]
        for i, a in enumerate(arts):
            if i:
                segs.append((", ", None))
            aid = a.get("id")
            segs.append((a["name"], (("podcast" if aid.startswith("MPSP") else "artist"), aid) if aid else None))
        if t.album and t.album.get("name"):
            if segs:
                segs.append((" • ", None))
            segs.append((t.album["name"], ("album", t.album["id"]) if t.album.get("id") else None))
        out, cx, end = [], x, x + max(0, max_w)
        for text, target in segs:
            w = fm.horizontalAdvance(text)
            if cx + w > end:  # não cabe: corta com reticências e para
                el = fm.elidedText(text, Qt.TextElideMode.ElideRight, end - cx)
                if el:
                    out.append((el, target, QRect(cx, y, fm.horizontalAdvance(el), 18)))
                break
            out.append((text, target, QRect(cx, y, w, 18)))
            cx += w
        return out

    def _paint_actions(self, p, z, t, checked=False):
        """Ícones da direita no hover (no lugar da duração)."""
        names = {"like": "liked" if t.like == "LIKE" else "like",
                 "dislike": "disliked" if t.like == "DISLIKE" else "dislike", "more": "more"}
        for key, name in names.items():
            if key in z:
                c = z[key].center()
                p.drawPixmap(c.x() - 9, c.y() - 9, icon(name, 18).pixmap(18, 18))
        if "select" in z:
            self._paint_check(p, z["select"], checked)

    @staticmethod
    def _paint_check(p, rect, checked):
        """Caixinha de seleção (18 px) no centro de `rect`: vazia, ou cheia com ✓ quando marcada."""
        from .theme import theme
        c = rect.center()
        box = QRect(c.x() - 9, c.y() - 9, 18, 18)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if checked:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme().current.accent))
            p.drawRoundedRect(box, 4, 4)
            p.setPen(QPen(QColor("#1A150E"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline([QPoint(box.left() + 4, box.top() + 9), QPoint(box.left() + 8, box.top() + 13),
                            QPoint(box.left() + 14, box.top() + 5)])
        else:
            p.setPen(QPen(QColor(255, 255, 255, 170), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(box.adjusted(1, 1, -1, -1), 4, 4)
        p.restore()

    @staticmethod
    def _paint_play_over(p, rect, round_=7):
        """▶ sobre a miniatura (fundo escurecido)."""
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 140))
        p.drawRoundedRect(rect, round_, round_)
        c = rect.center()
        p.drawPixmap(c.x() - 10, c.y() - 10, icon("play", 20).pixmap(20, 20))

    _skip_indicator = False
    row_cache = None  # (linha, retângulo, QPixmap) da faixa atual sem o indicador

    def paint(self, p: QPainter, option, index):
        """A linha que está tocando é desenhada numa "foto" sem o indicador e guardada: os quadros do
        equalizador (60 fps) só colam a foto e redesenham as barrinhas (TrackList.paintEvent)."""
        model = index.model()
        if (getattr(model, "highlight", -1) == index.row() and not self._skip_indicator
                and getattr(model, "player_state", "idle") in ("loading", "playing", "paused")):
            r = QRect(option.rect)
            dpr = self.view.devicePixelRatioF()
            import math
            pm = QPixmap(math.ceil(r.width() * dpr), math.ceil(r.height() * dpr))  # escala 125%/150%: sem faixa vazia
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            q = QPainter(pm)
            q.setFont(p.font())
            q.translate(-r.topLeft())
            self._skip_indicator = True
            try:
                self.paint(q, option, index)
            finally:
                self._skip_indicator = False
                q.end()
            p.drawPixmap(r.topLeft(), pm)
            self.row_cache = (index.row(), QRect(r), pm)
            ind = getattr(self, "indicator_rect", None)
            if ind is not None and r.contains(ind):
                self.draw_indicator(p, ind, model)
            return
        self._paint_row(p, option, index)

    def _paint_row(self, p: QPainter, option, index):
        t: Track = index.data(TrackModel.TrackRole)
        if t is None:
            return
        from .theme import rgba, theme
        pal = theme().current
        model = index.model()
        p.save()
        r = QRect(option.rect)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        header = self._header(index)
        if header:
            f = QFont(p.font())
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(pal.accent))
            p.drawText(QRect(r.left() + 10, r.top() + 6, r.width() - 20, self.HEADER - 6),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, header)
            f.setBold(False)
            p.setFont(f)
            r.setTop(r.top() + self.HEADER)
        current = getattr(model, "highlight", -1) == index.row()
        hover = option.state & QStyle.StateFlag.State_MouseOver
        chk = index.row() in getattr(model, "selected", ())
        if current or chk or option.state & QStyle.StateFlag.State_Selected or hover:
            p.setPen(Qt.PenStyle.NoPen)
            hl = QColor(pal.accent)
            hl.setAlphaF(0.14)
            p.setBrush(hl if (current or chk) else QColor(255, 255, 255, 18))
            p.drawRoundedRect(r.adjusted(2, 1, -2, -1), 10, 10)
        z = self.zones(option.rect, index) if hover else {}
        if getattr(model, "episode_fn", None):
            self._paint_episode(p, r, t, model, pal, z)
            p.restore()
            return
        x = r.left() + 10
        if getattr(model, "numbers", False):
            p.setPen(QColor(pal.accent if current else pal.text2))
            f = QFont(p.font())
            f.setBold(True)
            p.setFont(f)
            if current:
                self._indicator(p, QRect(x + 8, r.top() + (r.height() - 16) // 2, 16, 16), model, pal)
            elif "play" in z and not self.show_thumbs:
                c = z["play"].center()
                p.drawPixmap(c.x() - 10, c.y() - 10, icon("play", 20).pixmap(20, 20))
            else:
                p.drawText(QRect(x, r.top(), 26, r.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                           str(getattr(model, "start", 0) + index.row() + 1))
            f.setBold(False)
            p.setFont(f)
            x += 36
        if self.show_thumbs:
            ty = r.top() + (r.height() - self.THUMB) // 2
            url = best_thumb(t.thumbnails, images.px(self.THUMB))
            pm = images.loader().cached(url) if url else None
            if pm is None:
                p.drawPixmap(x, ty, placeholder(self.THUMB))
                if url:
                    images.loader().load(url, lambda _pm, v=self.view: v.viewport().update(), owner=self.view,
                                         once_per_owner=True)
            else:
                fp = self._fitted.get(url)
                if fp is None:
                    if len(self._fitted) > 400:
                        self._fitted.clear()
                    fp = self._fitted[url] = images.fit(pm, self.THUMB, 7)
                p.drawPixmap(x, ty, fp)
            if "play" in z and z["play"].left() == x:
                self._paint_play_over(p, z["play"])
            if current and not getattr(model, "numbers", False):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 0, 0, 140))
                p.drawRoundedRect(x, ty, self.THUMB, self.THUMB, 7, 7)
                self._indicator(p, QRect(x + 12, ty + 12, 16, 16), model, pal)
            x += self.THUMB + 12
        dur_w = 56
        selecting = bool(getattr(model, "selected", None)) and getattr(self.view, "selectable", False)
        sel_w = self.BTN + 2 if selecting else 0   # com seleção ativa, toda linha mostra a caixinha (e a duração recua)
        text_w = r.right() - x - dur_w - 10 - sel_w
        icons_left = min((v.left() for k, v in z.items() if k in ("like", "dislike", "more")), default=None)
        if icons_left is not None:  # hover: os ícones ocupam o lugar da duração
            text_w = icons_left - x - 8
        pw = self._plays_w(t, r)
        if pw:  # coluna de reproduções entre o texto e a duração/ícones
            text_w -= pw
            p.setPen(QColor(pal.text2))
            col = QRect(x + text_w + 12, r.top(), self.PLAYS_W, r.height())
            p.drawText(col, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       p.fontMetrics().elidedText(t.plays, Qt.TextElideMode.ElideRight, self.PLAYS_W))
        f = QFont(p.font())
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(pal.accent if current else pal.text))
        fm = p.fontMetrics()
        p.drawText(QRect(x, r.top() + 9, text_w, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   fm.elidedText(t.title, Qt.TextElideMode.ElideRight, text_w))
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(pal.text2))
        mouse = getattr(self.view, "_mouse_pos", None) if hover else None
        for text, target, rect in self.sub_layout(t, p.fontMetrics(), x, r.top() + 29, text_w):
            on = bool(target and getattr(self.view, "links", False) and mouse is not None and rect.contains(mouse))
            if on:  # link sob o mouse: sublinhado e mais claro, como no site
                f.setUnderline(True)
                p.setFont(f)
                p.setPen(QColor(pal.text))
            p.drawText(rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
            if on:
                f.setUnderline(False)
                p.setFont(f)
                p.setPen(QColor(pal.text2))
        if icons_left is not None:
            self._paint_actions(p, z, t, checked=chk)
        else:
            if selecting:
                self._paint_check(p, QRect(r.right() - 8 - self.BTN + 1, r.top() + (r.height() - self.BTN) // 2,
                                           self.BTN, self.BTN), chk)
            p.drawText(QRect(r.right() - sel_w - dur_w - 10, r.top(), dur_w, r.height()),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       fmt_time(t.duration) if t.duration else "")
        p.restore()

    def _indicator(self, p, rect, model, pal):
        """Faixa atual: spinner enquanto carrega, equalizador tocando (parado se pausado)."""
        self.indicator_rect = QRect(rect)  # o quadro de animação repinta só este quadradinho
        if self._skip_indicator:
            return  # desenhando a "foto" da linha: o indicador vai por cima depois
        self.draw_indicator(p, rect, model)

    def draw_indicator(self, p, rect, model):
        from PySide6.QtCore import QRectF
        from . import motion
        from .theme import theme
        state = getattr(model, "player_state", "idle")
        color = QColor(theme().current.accent)
        if state in ("playing", "paused") and getattr(self.view, "_hot", None) == (getattr(model, "highlight", -1), "toggle"):
            c = rect.center()   # mouse na miniatura: o botão de pausar/continuar (em vez do equalizador)
            p.drawPixmap(c.x() - 10, c.y() - 10, icon("pause" if state == "playing" else "play", 20).pixmap(20, 20))
            return
        if state == "loading":
            motion.draw_arc(p, QRectF(rect), color, 2)
        else:
            motion.draw_eq(p, QRectF(rect), color, playing=state == "playing")
        if state in ("loading", "playing") and motion.enabled():
            motion.ticker().want(self.view)

    def _paint_episode(self, p, r, t, model, pal, z=None):
        """Linha de episódio: miniatura 16:9, título, depois "Faltam X" + barra, "Ouvido" ou a duração."""
        tw, th = 120, 68
        x = r.left() + 8
        ty = r.top() + (r.height() - th) // 2
        url = best_thumb(t.thumbnails, images.px(tw))
        pm = images.loader().cached(url) if url else None
        if pm is None:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 20))
            p.drawRoundedRect(x, ty, tw, th, 8, 8)
            if url:
                images.loader().load(url, lambda _pm, v=self.view: v.viewport().update(), owner=self.view,
                                         once_per_owner=True)
        else:
            key = url + "#ep"
            fp = self._fitted.get(key)
            if fp is None:
                fp = self._fitted[key] = images.cover(pm, tw, th, 8)
            p.drawPixmap(x, ty, fp)
        z = z or {}
        if "play" in z:
            self._paint_play_over(p, z["play"], 8)
        x += tw + 14
        w = r.right() - x - 10
        if "more" in z:
            w = z["more"].left() - x - 8  # o texto não passa por baixo do ⋮
            self._paint_actions(p, z, t)
        f = QFont(p.font())
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(pal.text))
        p.drawText(QRect(x, r.top() + 14, w, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(t.title, Qt.TextElideMode.ElideRight, w))
        f.setBold(False)
        p.setFont(f)
        state, text, frac = model.episode_fn(t)
        y = r.top() + 44
        if state == "progress":
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(pal.accent))
            tw2 = p.fontMetrics().horizontalAdvance(text) + 12
            p.drawText(QRect(x, y, tw2, 18), Qt.AlignmentFlag.AlignVCenter, text)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 38))
            p.drawRoundedRect(x + tw2, y + 7, 110, 4, 2, 2)
            p.setBrush(QColor(pal.accent))
            p.drawRoundedRect(x + tw2, y + 7, int(110 * max(0.02, min(1, frac))), 4, 2, 2)
        else:
            if state == "done":
                f.setBold(True)
                p.setFont(f)
            p.setPen(QColor("#9FD39A") if state == "done" else QColor(pal.text2))
            p.drawText(QRect(x, y, w, 18), Qt.AlignmentFlag.AlignVCenter, text)


class TrackList(QListView):
    """Lista de faixas. `play(row)` no duplo clique/Enter; `menu(row, pos_global)` no botão direito."""
    play = Signal(int)
    menu = Signal(int, QPoint)
    hovered = Signal(int)  # mouse parado 300 ms na linha: pré-carrega o áudio antes do clique
    action = Signal(int, str, QPoint)  # linha, "like" | "dislike" | "more", posição global do clique
    selection_changed = Signal(int)    # quantas linhas estão marcadas na caixinha

    def __init__(self, parent=None, fit_content=True, numbers=False, thumbs=True, model_cls=TrackModel,
                 actions=False, rating=False, links=None, selectable=False):
        super().__init__(parent)
        self.actions = actions    # botões no hover: ▶ na miniatura, 👍 👎 ⋮ na direita
        self.selectable = selectable and actions   # caixinha de seleção (várias faixas de uma vez)
        self._dbl = False
        self._sel_press = False
        self.links = actions if links is None else links   # artista/álbum do subtítulo clicáveis
        self.rating = rating      # 👍 👎 só com login
        self._pressed = None      # (linha, zona) do clique em andamento
        self.model_ = model_cls(self)
        self.model_.numbers = numbers
        self.setModel(self.model_)
        self.setItemDelegate(TrackDelegate(self, thumbs))
        self.setMouseTracking(True)
        self.setUniformItemSizes(True)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._ctx)
        self.activated.connect(lambda idx: self.play.emit(idx.row()))
        self.doubleClicked.connect(lambda idx: None)  # activated já cobre
        self._hover_row = -1
        self._hover_timer = QTimer(self, singleShot=True, interval=300)
        self._hover_timer.timeout.connect(lambda: self._hover_row >= 0 and self.hovered.emit(self._hover_row))
        self.entered.connect(self._on_entered)
        self.fit_content = fit_content
        if fit_content:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    @property
    def tracks(self) -> list[Track]:
        return self.model_.tracks

    # ---- seleção em lote
    def toggle_select(self, row: int):
        sel = self.model_.selected
        if not self.selectable or not 0 <= row < self.model_.rowCount():
            return
        sel.symmetric_difference_update({row})
        self.viewport().update()   # com seleção ativa todas as linhas mudam de layout (caixinha)
        self.selection_changed.emit(len(sel))

    def all_selected(self) -> bool:
        n = self.model_.rowCount()
        return n > 0 and len(self.model_.selected) == n

    def select_all(self):
        """Marca todas as linhas da lista (a visão atual, se houver filtro)."""
        if not self.selectable or not self.model_.rowCount():
            return
        self.model_.selected = set(range(self.model_.rowCount()))
        self.viewport().update()
        self.selection_changed.emit(len(self.model_.selected))

    def toggle_all(self):
        """Tudo marcado -> desmarca tudo; senão marca tudo."""
        if self.all_selected():
            self.clear_selection()
        else:
            self.select_all()

    def selected_tracks(self) -> list[Track]:
        return [self.tracks[i] for i in sorted(self.model_.selected) if i < len(self.tracks)]

    def clear_selection(self):
        if self.model_.selected:
            self.model_.selected.clear()
            self.viewport().update()
            self.selection_changed.emit(0)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.model_.selected:
            self.clear_selection()
            e.accept()
            return
        super().keyPressEvent(e)

    def set_tracks(self, tracks):
        had = bool(self.model_.selected)
        self.model_.set_tracks(tracks)
        if had:
            self.selection_changed.emit(0)
        if self.fit_content:  # linha de episódio é mais alta que a de música
            row = TrackDelegate.EP_ROW if getattr(self.model_, "episode_fn", None) else TrackDelegate.ROW
            self.setFixedHeight(max(1, len(tracks)) * row + 4)

    def set_highlight(self, row: int):
        self.model_.highlight = row
        self.viewport().update()

    def set_player_state(self, state: str):
        if self.model_.player_state != state:
            self.model_.player_state = state
            self._update_highlight_row()

    def _update_highlight_row(self):
        row = self.model_.highlight
        if 0 <= row < self.model_.rowCount():
            self.viewport().update(self.visualRect(self.model_.index(row)))

    def _motion_tick(self) -> bool:
        """Só anima se a linha atual está de fato visível (inclui lista dentro de página rolável)."""
        from . import motion
        row = self.model_.highlight
        if self.model_.player_state not in ("loading", "playing") or not (0 <= row < self.model_.rowCount()):
            return False
        if not motion.on_screen(self):
            return False
        rect = self.visualRect(self.model_.index(row))
        if not motion.rect_visible(self.viewport(), rect):
            return False
        ind = getattr(self.itemDelegate(), "indicator_rect", None)
        if ind is not None and rect.contains(ind):
            rect = ind.adjusted(-2, -2, 2, 2)  # 60 fps só no ícone: a linha inteira custava o fundo da janela
        self.viewport().update(rect)
        return True

    def _zone_at(self, pos):
        idx = self.indexAt(pos)
        if not idx.isValid():
            return -1, None
        for name, rect in self.itemDelegate().zones(self.visualRect(idx), idx).items():
            if rect.contains(pos):
                return idx.row(), name
        return idx.row(), None

    def mousePressEvent(self, e):
        self._pressed = None
        self._sel_press = bool(self.model_.selected)   # havia seleção ativa ao apertar (o duplo clique decide por isto)
        if (self.actions or self.links) and e.button() == Qt.MouseButton.LeftButton:
            row, zone = self._zone_at(e.position().toPoint())
            if zone:
                self._pressed = (row, zone)  # a ação só vale se soltar na mesma zona da mesma linha
                e.accept()
                return
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        pressed, self._pressed = self._pressed, None
        if pressed is not None:
            pos = e.position().toPoint()
            if self._zone_at(pos) == pressed:
                row, zone = pressed
                if zone == "play":
                    self.play.emit(row)  # ▶: toca com um clique
                elif zone == "select":
                    self.toggle_select(row)
                else:
                    self.action.emit(row, zone, self.viewport().mapToGlobal(pos))
            e.accept()
            return
        if self._dbl and e.button() == Qt.MouseButton.LeftButton:
            self._dbl = False   # o 2º soltar de um duplo clique não desfaz o 1º
            e.accept()
            return
        if self.selectable and e.button() == Qt.MouseButton.LeftButton and (
                self.model_.selected or e.modifiers() & Qt.KeyboardModifier.ControlModifier):
            # seleção ativa (ou Ctrl): clicar na linha marca/desmarca em vez de só realçar
            idx = self.indexAt(e.position().toPoint())
            if idx.isValid():
                self.toggle_select(idx.row())
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if (self.actions or self.links) and self._zone_at(e.position().toPoint())[1]:
            e.accept()  # duplo clique num botão não toca a faixa
            return
        if self.selectable and (self.model_.selected or self._sel_press):
            self._dbl = True
            e.accept()  # com seleção ativa, duplo clique não toca (só marca)
            return
        super().mouseDoubleClickEvent(e)

    def _update_cursor(self, pos):
        if self._zone_at(pos)[1]:
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.viewport().unsetCursor()

    _mouse_pos = None
    _hot = None

    def _track_mouse(self, pos):
        """Link sob o mouse mudou: repinta a linha (sublinhado acompanha o cursor)."""
        self._mouse_pos = pos
        row, zone = self._zone_at(pos) if pos is not None else (-1, None)
        hot = (row, zone) if zone and (zone.startswith("link:") or zone == "toggle") else None
        if hot != self._hot:
            for r in {h[0] for h in (hot, self._hot) if h}:
                self.viewport().update(self.visualRect(self.model_.index(r)))
            self._hot = hot

    def mouseMoveEvent(self, e):
        if self.actions or self.links:
            self._update_cursor(e.position().toPoint())
            self._track_mouse(e.position().toPoint())
        super().mouseMoveEvent(e)

    def viewportEvent(self, e):
        from PySide6.QtCore import QEvent
        if (self.actions or self.links) and e.type() == QEvent.Type.HoverMove:  # também depois de rolar (mouse.rehover)
            self._update_cursor(e.position().toPoint())
            self._track_mouse(e.position().toPoint())
        elif (self.actions or self.links) and e.type() in (QEvent.Type.HoverLeave, QEvent.Type.Leave):
            self.viewport().unsetCursor()
            self._track_mouse(None)
        return super().viewportEvent(e)

    def paintEvent(self, e):
        """Quadro do equalizador (só o quadradinho do indicador sujo): cola a foto da linha e as barrinhas."""
        d = self.itemDelegate()
        cache, ind = getattr(d, "row_cache", None), getattr(d, "indicator_rect", None)
        if cache is not None and ind is not None and ind.adjusted(-2, -2, 2, 2).contains(e.rect()):
            row, rect, pm = cache
            if (row == self.model_.highlight and rect == self.visualRect(self.model_.index(row)) and rect.contains(ind)
                    and self.model_.player_state in ("loading", "playing", "paused")):
                p = QPainter(self.viewport())
                p.setClipRect(e.rect())
                p.drawPixmap(rect.topLeft(), pm)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                d.draw_indicator(p, ind, self.model_)
                p.end()
                return
        super().paintEvent(e)

    def _on_entered(self, idx):
        if idx.row() != self._hover_row:
            self._hover_row = idx.row()
            self._hover_timer.start()

    def leaveEvent(self, e):
        self._hover_row = -1
        self._hover_timer.stop()
        super().leaveEvent(e)

    def _ctx(self, pos):
        idx = self.indexAt(pos)
        if idx.isValid():
            self.menu.emit(idx.row(), self.viewport().mapToGlobal(pos))


# ---------------------------------------------------------------- cards


class LinkLabel(QLabel):
    """Linha "Artista, Artista • Álbum" em que cada nome abre a página dele (como no site).
    Sublinha o nome sob o mouse e corta com "…" quando não cabe."""
    navigate = Signal(str, str)  # tipo ("artist" | "podcast" | "album"), id

    def __init__(self, sep=" • ", parent=None, part="all"):
        super().__init__(parent)
        self._part = part  # "all" | "artists" (sem o álbum) | "album" (só o álbum)
        self.setObjectName("muted")
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(10)
        self.linkActivated.connect(self._go)
        self.linkHovered.connect(self._hover)
        self._sep = sep
        self._track = None
        self._plain = None
        self._hot = ""
        self.suffix_html = ""  # anexado depois dos links (ex.: " · ao vivo" em vermelho)

    def set_track(self, track):
        self._track, self._plain = track, None
        self._render()

    def set_plain(self, text):
        self._plain = text
        self._render()

    def plain_text(self) -> str:
        if self._plain is not None or self._track is None:
            return self._plain or ""
        return "".join(t for t, _, _ in self._parts(10_000))

    def _parts(self, width):
        import copy
        t = self._track
        if self._part != "all":
            t = copy.copy(t)
            if self._part == "artists":
                t.album = None
            else:
                t.artists = []
        parts = TrackDelegate.sub_layout(t, self.fontMetrics(), 0, 0, width)
        return [((self._sep if text == " • " else text), target, rect) for text, target, rect in parts]

    def _render(self):
        import html
        if self._plain is not None or self._track is None:
            self.setText(html.escape(self._plain or ""))
            return
        from .style import MUTED, TEXT
        out = []
        for text, target, _ in self._parts(max(10, self.width())):
            esc = html.escape(text)
            if target:
                key = f"{target[0]}:{target[1]}"
                on = key == self._hot
                out.append(f'<a href="{key}" style="color:{TEXT if on else MUTED};'
                           f'text-decoration:{"underline" if on else "none"}">{esc}</a>')
            else:
                out.append(esc)
        self.setText("".join(out) + self.suffix_html)
        self.setToolTip(self.plain_text())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._render()

    def _hover(self, link):
        if link != self._hot:
            self._hot = link
            self._render()
        # o setText do _render apaga o cursor que o Qt pôs no link: a mão é controlada aqui
        if link:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.unsetCursor()

    def _go(self, link):
        kind, _, ident = link.partition(":")
        if ident:
            self.navigate.emit(kind, ident)


class JumpSlider(QSlider):
    """Slider em que o clique na régua vai direto para o ponto clicado (e segue arrastando)."""

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.maximum() > self.minimum():
            span = self.width() if self.orientation() == Qt.Orientation.Horizontal else self.height()
            pos = e.position().x() if self.orientation() == Qt.Orientation.Horizontal else span - e.position().y()
            self.setValue(self.minimum() + round((self.maximum() - self.minimum()) * pos / max(1, span)))
        super().mousePressEvent(e)


class ClickLabel(QLabel):
    clicked = Signal()

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class CardPlayButton(QWidget):
    """▶ redondo do card. Se o card é o que está tocando: equalizador animado (⏸ com o mouse em cima),
    arco girando enquanto carrega, ▶ quando pausado."""
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(40, 40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.state = None  # None | "loading" | "playing" | "paused"

    def set_state(self, state):
        if state != self.state:
            self.state = state
            self.setToolTip({"playing": "Pausar", "paused": "Continuar", "loading": "Carregando…"}.get(state, "Tocar"))
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def mousePressEvent(self, e):
        e.accept()  # não deixa o clique chegar ao card (que abriria a página)

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)

    def _motion_tick(self):
        from . import motion
        if self.state not in ("loading", "playing") or not motion.on_screen(self):
            return False
        self.update()
        return True

    def paintEvent(self, e):
        from . import motion
        from .theme import theme
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        hover = self.underMouse()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(14, 11, 8, 242 if hover else 209))
        p.drawEllipse(QRectF(0, 0, 40, 40))
        acc = QColor(theme().current.accent)
        if self.state == "playing" and not hover:
            motion.draw_eq(p, QRectF(12, 12, 16, 16), acc, True)
        elif self.state == "playing":
            icon("pause", 18).paint(p, 11, 11, 18, 18)
        else:
            icon("play", 20).paint(p, 11, 10, 20, 20)
            if self.state == "loading":
                motion.draw_arc(p, QRectF(1.5, 1.5, 37, 37), acc, 2.5)
        p.end()
        if self.state in ("loading", "playing") and motion.enabled() and motion.on_screen(self):
            motion.ticker().want(self)



class LiveBand(QWidget):
    """Faixa escura no pé da capa com equalizador vermelho e "AO VIVO" (card de transmissão ao vivo)."""
    H = 34

    def __init__(self, cover: QWidget):
        super().__init__(cover)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setGeometry(0, cover.height() - self.H, cover.width(), self.H)
        self._n = 0
        self.show()

    def _motion_tick(self):
        from . import motion
        if not motion.on_screen(self):
            return False
        self._n += 1
        if self._n % 3 == 0:  # ~20 fps bastam para o equalizador (e custam 1/3)
            self.update(QRect(8, 0, 20, self.H))
        return True

    def paintEvent(self, e):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QLinearGradient
        from . import motion
        p = QPainter(self)
        g = QLinearGradient(0, 0, 0, self.H)
        g.setColorAt(0.0, QColor(0, 0, 0, 0))
        g.setColorAt(1.0, QColor(0, 0, 0, 215))
        p.fillRect(self.rect(), g)
        motion.draw_eq(p, QRectF(10, self.H - 21, 12, 12), QColor("#FF5562"), True)
        f = QFont(self.font())
        f.setPointSizeF(8)
        f.setWeight(QFont.Weight.ExtraBold)
        p.setFont(f)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRect(28, self.H - 24, self.width() - 32, 18), int(Qt.AlignmentFlag.AlignVCenter), "AO VIVO")
        p.end()
        if motion.enabled() and motion.on_screen(self):
            motion.ticker().want(self)


class TrackCountPill(QWidget):
    """ "♪ 16" no canto da capa de álbum/EP/single. A quantidade vem de get_album, buscada aos poucos (2 por vez),
    com cache por álbum; o card destruído antes da resposta não recebe nada."""
    _cache: dict[str, int] = {}
    _queue: list = []
    _running = 0
    MAX = 2

    def __init__(self, cover: QWidget, browse_id: str, api):
        super().__init__(cover)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.n = 0
        self.hide()
        n = self._cache.get(browse_id)
        if n:
            self.set_count(n)
        else:
            TrackCountPill._queue.append((browse_id, api, self))
            TrackCountPill._pump()

    @classmethod
    def _pump(cls):
        import shiboken6
        from .. import dispatcher
        while cls._running < cls.MAX and cls._queue:
            bid, api, pill = cls._queue.pop(0)
            if bid in cls._cache:
                if shiboken6.isValid(pill):
                    pill.set_count(cls._cache[bid])
                continue
            if not shiboken6.isValid(pill):
                continue
            cls._running += 1

            def done(res, bid=bid, pill=pill):
                cls._running -= 1
                n = int((res or {}).get("trackCount") or len((res or {}).get("tracks") or []) or 0)
                if n:
                    cls._cache[bid] = n
                    for _b, _a, other in [q for q in cls._queue if q[0] == bid]:
                        if shiboken6.isValid(other):
                            other.set_count(n)
                    cls._queue[:] = [q for q in cls._queue if q[0] != bid]
                    if shiboken6.isValid(pill):
                        pill.set_count(n)
                cls._pump()

            def fail(_e):
                cls._running -= 1
                cls._pump()
            dispatcher.run_async(api.album, bid, on_ok=done, on_err=fail)

    def set_count(self, n: int):
        self.n = n
        f = QFont(self.font())
        f.setPointSizeF(8.5)
        f.setWeight(QFont.Weight.ExtraBold)
        self.setFont(f)
        w = self.fontMetrics().horizontalAdvance(f"♪ {n}") + 18
        self.setFixedSize(w, 22)
        self.move(self.parentWidget().width() - w - 8, 8)
        self.show()
        self.raise_()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(14, 11, 8, 210))
        p.drawRoundedRect(self.rect(), 11, 11)
        p.setPen(QColor("#F6EFE3"))
        p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), f"♪ {self.n}")
        p.end()


class ProgressBarOverlay(QWidget):
    """Barra de "onde parei" no pé da capa (episódios do Continuar ouvindo)."""
    H = 4

    def __init__(self, cover: QWidget, percent: int):
        super().__init__(cover)
        self.percent = max(0, min(100, int(percent)))
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setGeometry(0, cover.height() - self.H, cover.width(), self.H)
        self.show()

    def paintEvent(self, e):
        from .theme import theme
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(255, 255, 255, 60))
        p.fillRect(0, 0, int(self.width() * self.percent / 100), self.H, QColor(theme().current.accent))
        p.end()


class ReleaseFrame(QWidget):
    """Moldura por cima da capa que diz o tipo do lançamento, como um objeto físico (tudo dentro do quadrado):
    álbum = caixa de CD (lombada + reflexo), EP = digipak de papelão, single = caixinha de cassete (fita embaixo).
    Desenhada uma vez por (tipo, tamanho, densidade) e reaproveitada em todos os cards."""
    _cache: dict = {}

    def __init__(self, cover: QWidget, kind: str):
        super().__init__(cover)
        self.kind = kind
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setGeometry(cover.rect())
        self.show()

    @classmethod
    def pixmap(cls, kind: str, s: int, dpr: float) -> QPixmap:
        key = (kind, s, round(dpr, 2))
        pm = cls._cache.get(key)
        if pm is None:
            pm = cls._cache[key] = cls._render(kind, s, dpr)
        return pm

    @staticmethod
    def _render(kind, s, dpr):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QLinearGradient, QPen
        pm = QPixmap(int(s * dpr + 0.999), int(s * dpr + 0.999))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        k = s / 176
        full = QRectF(0, 0, s, s)

        def frame(color, l, t, r, b, radius=3):
            path = QPainterPath()
            path.setFillRule(Qt.FillRule.OddEvenFill)
            path.addRoundedRect(full, radius, radius)
            path.addRect(QRectF(l, t, s - l - r, s - t - b))
            p.fillPath(path, QColor(color))

        def glare(rect):
            g = QLinearGradient(rect.topLeft(), rect.bottomRight())
            g.setColorAt(0.0, QColor(255, 255, 255, 70))
            g.setColorAt(0.32, QColor(255, 255, 255, 0))
            g.setColorAt(0.68, QColor(255, 255, 255, 0))
            g.setColorAt(1.0, QColor(255, 255, 255, 26))
            p.fillRect(rect, g)

        def edge(alpha):
            p.setPen(QPen(QColor(255, 255, 255, alpha), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(full.adjusted(0.5, 0.5, -0.5, -0.5), 3, 3)

        if kind == "album":  # caixa de CD
            sp, m = 13 * k, 5 * k
            frame("#0b0b0b", sp + 4 * k, m, m, m)
            y, n = 0.0, 0
            while y < s:  # lombada com frisos
                p.fillRect(QRectF(0, y, sp, 3 * k), QColor("#2c2c2c" if n % 2 == 0 else "#1a1a1a"))
                y += 3 * k
                n += 1
            p.fillRect(QRectF(sp, 0, 1, s), QColor(255, 255, 255, 64))
            glare(QRectF(sp, 0, s - sp, s))
            edge(72)
        elif kind == "ep":  # digipak de papelão
            m = 9 * k
            frame("#c9b48a", m, m, m, m, 2)
            p.setPen(QPen(QColor(0, 0, 0, 60), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(m, m, s - 2 * m, s - 2 * m))
        else:  # caixinha de cassete
            m = 6 * k
            panel = 52 * k
            frame("#15151a", m, m, m, panel)
            win = QRectF(m, s - panel + 6 * k, s - 2 * m, panel - 12 * k)
            g = QLinearGradient(win.topLeft(), win.bottomLeft())
            g.setColorAt(0, QColor("#3a3a42"))
            g.setColorAt(1, QColor("#2a2a30"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawRoundedRect(win, 3, 3)
            cy, rr = win.center().y(), 9 * k
            lx, rx = win.left() + 30 * k, win.right() - 30 * k
            p.setBrush(QColor("#121214"))
            p.drawRoundedRect(QRectF(lx + rr + 8 * k, cy - 5 * k, rx - lx - 2 * (rr + 8 * k), 10 * k), 2, 2)
            p.setPen(QPen(QColor("#e5e5e5"), 5 * k))
            p.setBrush(QColor("#111111"))
            for x in (lx, rx):
                p.drawEllipse(QPointF(x, cy), rr, rr)
            glare(full)
            edge(56)
        p.end()
        return pm

    def paintEvent(self, e):
        p = QPainter(self)
        p.drawPixmap(0, 0, self.pixmap(self.kind, self.width(), self.devicePixelRatioF()))
        p.end()


class Card(QFrame):
    clicked = Signal()
    menu = Signal(QPoint)
    play_clicked = Signal()
    dwell = Signal()   # mouse parado em cima por um instante: dá tempo de pré-carregar o que o clique abriria

    def __init__(self, title: str, subtitle: str, thumbs, size: int = 160, circle: bool = False, parent=None,
                 playable: bool = False, has_menu: bool = False, live: bool = False, release: str | None = None,
                 wide: bool = False, kind: str | None = None, count_of: tuple | None = None,
                 progress: int | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        iw = int(size * 16 / 9) if wide and not circle else size  # vídeo: 16:9 com a mesma altura dos quadrados
        self.setFixedWidth(iw + 16)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(4)
        self.img = ImageView(iw, size, circle=circle)
        lay.addWidget(self.img)
        t = QLabel(title)
        t.setObjectName("cardtitle")
        t.setWordWrap(True)
        t.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        t.setMaximumHeight(t.fontMetrics().lineSpacing() * 2 + 2)
        t.setToolTip(title)
        lay.addWidget(t)
        if subtitle or kind:
            import html as _h
            from ..models import KIND_COLORS
            rest = subtitle or ""
            if kind:  # tipo colorido no começo (sem repetir o que o YouTube já põe: "Single • 2026", "Mix")
                for word in (kind, "Mix", "Playlist", "Rádio"):
                    if rest.lower().startswith(word.lower()):
                        rest = rest[len(word):].lstrip(" •·")
                        break
            s = QLabel(subtitle)
            if kind:
                s.setTextFormat(Qt.TextFormat.RichText)
                s.setText(f'<b style="color:{KIND_COLORS.get(kind, "#F0CF9C")}">{_h.escape(kind)}</b>'
                          + (f" • {_h.escape(rest)}" if rest else ""))
                subtitle = f"{kind} • {rest}" if rest else kind
            s.setObjectName("cardsub")
            s.setWordWrap(True)
            s.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            s.setMaximumHeight(s.fontMetrics().lineSpacing() * 2 + 2)
            s.setToolTip(subtitle)
            lay.addWidget(s)
        lay.addStretch(1)
        if iw != size:
            self.img.load(best_thumb(thumbs, images.px(iw)), lambda pm: images.cover(pm, iw, size, self.img.radius))
        else:
            self.img.load(best_thumb(thumbs, images.px(size)))
        self.live_band = LiveBand(self.img) if live and not circle else None
        # tipo do lançamento (álbum / EP / single) como objeto físico; os botões do hover nascem por cima
        self.release = ReleaseFrame(self.img, release) if release and not circle and not live else None
        self.progress = ProgressBarOverlay(self.img, progress) if progress else None
        # quantidade de músicas (álbum/EP/single): count_of = (browseId, api)
        self.count_pill = TrackCountPill(self.img, *count_of) if count_of and self.release is not None else None
        self._size, self._circle = size, circle
        self._playable, self._has_menu = playable, has_menu
        self.b_play = self.b_more = None  # botões sobre a capa: criados no 1º hover (página monta mais rápido)

    def _overlay(self, name, isz, sz, obj, tip, fn):
        from PySide6.QtWidgets import QToolButton
        b = QToolButton(self.img)
        b.setObjectName(obj)  # estilo na folha global (style.py): folha por botão custava ~4 ms por card
        b.setIcon(icon(name, isz))
        b.setFixedSize(sz, sz)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(fn)
        return b

    def _ensure_overlay(self):
        """▶ e ⋮ sobre a capa, como no YouTube Music."""
        if self.b_play is not None:
            return
        size = self._size
        self.b_play = CardPlayButton(self.img)
        self.b_play.clicked.connect(self.play_clicked.emit)
        self.b_play.set_state(self._now)
        self.b_play.hide()
        if self._circle:  # capa redonda: ▶ dentro do círculo (centro a ~55% do raio, na diagonal)
            c = int(size / 2 * (1 + 0.55))
            self.b_play.move(c - 20, c - 20)
        else:
            lift = int(52 * size / 176) if self.release is not None and self.release.kind == "single" else 0
            self.b_play.move(self.img.width() - 48, self.img.height() - 48 - lift)  # cassete: ▶ acima da fita
        self.b_more = self._overlay("more", 18, 30, "cardmore", "Mais opções",
                                    lambda: self.menu.emit(self.b_more.mapToGlobal(QPoint(0, self.b_more.height()))))
        self.b_more.move(self.img.width() - 36, 6)

    _now = None          # este card é o que está tocando: "loading" | "playing" | "paused"
    _overlay_on = False
    key = ""             # id do item (sem "VL"), para saber se é o que está tocando

    @property
    def is_now(self) -> bool:
        return self._now is not None

    def set_now(self, state):
        """Marca o card como o que está tocando (o ▶ fica visível e animado) ou desmarca (None)."""
        if state == self._now:
            return
        self._now = state
        if state is not None:
            self._ensure_overlay()
        if self.b_play is not None:
            self.b_play.set_state(state)
            self._show_overlay(self._overlay_on)

    def _show_overlay(self, on):
        self._overlay_on = on
        if on or self._now is not None:
            self._ensure_overlay()
        elif self.b_play is None:
            return
        self.b_play.setVisible((on or self._now is not None) and self._playable)
        self.b_more.setVisible(on and self._has_menu)
        pill = getattr(self, "count_pill", None)
        if pill is not None and pill.n:
            pill.setVisible(not (on and self._has_menu))  # o ⋮ do hover ocupa o mesmo canto

    _hover = 0.0
    _hover_anim = None

    def _set_hover(self, v):
        self._hover = float(v)
        self.update()

    def _fade_hover(self, target):
        from . import motion
        if self._hover_anim is not None:
            try:
                self._hover_anim.stop()
            except RuntimeError:
                pass
        self._hover_anim = motion.animate(self, self._set_hover, self._hover, target, 160)

    def enterEvent(self, e):
        self._fade_hover(1.0)
        self._show_overlay(True)
        t = getattr(self, "_dwell_t", None)
        if t is None:
            t = self._dwell_t = QTimer(self, singleShot=True, interval=300)
            t.timeout.connect(self.dwell)
        t.start()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._fade_hover(0.0)
        self._show_overlay(False)
        t = getattr(self, "_dwell_t", None)
        if t is not None:
            t.stop()  # só conta se o mouse ficou parado em cima
        super().leaveEvent(e)

    def paintEvent(self, e):
        if self._hover > 0.001:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, int(16 * self._hover)))
            p.drawRoundedRect(self.rect(), 12, 12)
            p.end()
        super().paintEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        elif e.button() == Qt.MouseButton.RightButton:
            self.menu.emit(e.globalPosition().toPoint())
        super().mouseReleaseEvent(e)


class Carousel(QScrollArea):
    """Fileira horizontal de widgets. A roda do mouse rola a PÁGINA (não a fileira); a fileira anda pelas
    setas ‹ › (aparecem com o mouse em cima) ou arrastando a barra de rolagem."""

    ARROW = 38

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        inner = QWidget()
        self.row = QHBoxLayout(inner)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(4)
        self.row.addStretch(1)
        self.setWidget(inner)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._hovering = False
        self._anim = None
        self.b_prev = self._arrow("back", "Anterior", -1)
        self.b_next = self._arrow("forward", "Próximos", +1)
        bar = self.horizontalScrollBar()
        bar.valueChanged.connect(self._update_arrows)
        bar.rangeChanged.connect(lambda *_: self._update_arrows())
        self._update_arrows()

    def _arrow(self, name, tip, direction):
        from PySide6.QtWidgets import QToolButton
        b = QToolButton(self)
        b.setIcon(icon(name, 18))
        b.setToolTip(tip)
        b.setFixedSize(self.ARROW, self.ARROW)
        b.setObjectName("cararrow")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda: self.page(direction))
        b.hide()
        return b

    def add(self, w: QWidget):
        self.row.insertWidget(self.row.count() - 1, w)
        self.setFixedHeight(max(self.height() if self.row.count() > 2 else 0, w.sizeHint().height() + 16))

    def page(self, direction: int):
        """Anda ~uma tela de cards para o lado (suave quando as animações estão ligadas)."""
        from . import motion
        bar = self.horizontalScrollBar()
        base = getattr(self, "_target", bar.value()) if self._anim is not None else bar.value()
        self._target = max(bar.minimum(), min(bar.maximum(), base + direction * int(self.viewport().width() * 0.85)))
        if self._anim is not None:
            try:
                self._anim.stop()
            except RuntimeError:
                pass
        self._anim = motion.smooth_scroll(bar, self._target, 280, owner=self)
        if self._anim is not None:
            self._anim.finished.connect(lambda: setattr(self, "_anim", None))

    def _update_arrows(self):
        bar = self.horizontalScrollBar()
        show = self._hovering and bar.maximum() > 0
        self.b_prev.setVisible(show and bar.value() > bar.minimum())
        self.b_next.setVisible(show and bar.value() < bar.maximum())
        self._place_arrows()

    def _place_arrows(self):
        y = max(0, (self.viewport().height() - self.ARROW) // 2 - 12)  # na altura das capas
        self.b_prev.move(6, y)
        self.b_next.move(self.width() - self.ARROW - 6, y)
        self.b_prev.raise_()
        self.b_next.raise_()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_arrows()

    def enterEvent(self, e):
        self._hovering = True
        self._update_arrows()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hovering = False
        self._update_arrows()
        super().leaveEvent(e)

    def wheelEvent(self, e):
        if abs(e.angleDelta().x()) > abs(e.angleDelta().y()):
            super().wheelEvent(e)  # gesto de lado (touchpad/roda inclinada) continua andando a fileira
            return
        e.ignore()  # roda normal: a página rola


# ------------------------------------------------------------------ vídeos: destaque + mosaico
def _wide_thumb(item) -> bool:
    th = item.get("thumbnails") or item.get("thumbnail") or []
    t = th[-1] if th and isinstance(th[-1], dict) else {}
    w, h = t.get("width") or 0, t.get("height") or 0
    return h > 0 and w / h >= 1.5


def is_video_row(items) -> bool:
    """Fileira só de vídeos (miniatura retangular, não ao vivo): vira destaque + mosaico em vez de cards quadrados."""
    items = [i for i in items or [] if isinstance(i, dict)]
    return len(items) >= 5 and all(i.get("videoId") and not i.get("isLive") and _wide_thumb(i)
                                   and i.get("videoType") != "MUSIC_VIDEO_TYPE_PODCAST_EPISODE"
                                   and i.get("resultType") != "episode"
                                   and item_kind(i)[0] == "track" for i in items)


class VideoTile(QWidget):
    """Um vídeo do mosaico, desenhado por inteiro aqui (imagem, degradê e textos): um widget só por vídeo."""
    clicked = Signal()
    menu = Signal(QPoint)
    watch = Signal()

    def __init__(self, item: dict, featured: bool = False, parent=None):
        super().__init__(parent)
        self.item, self.featured = item, featured
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.title = item.get("title") or ""
        arts = ", ".join(a.get("name") or "" for a in item.get("artists") or [] if isinstance(a, dict))
        views = f"{item['views']} visualizações" if item.get("views") else ""
        self.sub = " · ".join(x for x in (arts, views) if x)
        self.setToolTip(self.title)
        self._src = None
        self._pm = None
        self._url = None
        self.btn = None
        if featured:
            self.btn = QPushButton(icon("play", 16, "#1A150E"), " Assistir", self)
            self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn.setStyleSheet("QPushButton { background: #F6EFE3; color: #1A150E; border: none; border-radius: 15px;"
                                   " padding: 8px 16px; font-weight: 800; } QPushButton:hover { background: #FFFFFF; }")
            self.btn.clicked.connect(self.watch.emit)

    def resizeEvent(self, e):
        self._pm = None
        url = best_thumb(self.item.get("thumbnails") or self.item.get("thumbnail") or [], images.px(self.width()))
        if url and url != self._url:
            self._url = url
            images.loader().load(url, self._got, owner=self, max_dim=1280, once_per_owner=True)
        if self.btn is not None:
            self.btn.adjustSize()
            self.btn.move(22, self.height() - 20 - self.btn.height())

    def _got(self, pm):
        self._src, self._pm = pm, None
        self.update()

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)

    def _elide(self, p, text, w):
        return p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(w))

    def paintEvent(self, e):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QLinearGradient
        from .theme import theme
        w, h = self.width(), self.height()
        r = 14 if self.featured else 12
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), r, r)
        p.setClipPath(path)
        if self._src is not None and not self._src.isNull():
            if self._pm is None or self._pm.deviceIndependentSize().toSize() != self.size():
                self._pm = images.cover(self._src, w, h)
            p.drawPixmap(0, 0, self._pm)
        else:
            p.fillRect(self.rect(), QColor(255, 255, 255, 18))
        g = QLinearGradient(0, h * (0.35 if self.featured else 0.45), 0, h)
        g.setColorAt(0.0, QColor(0, 0, 0, 0))
        g.setColorAt(1.0, QColor(0, 0, 0, 225))
        p.fillRect(self.rect(), g)
        hot = self.underMouse()
        if hot:
            p.fillRect(self.rect(), QColor(255, 255, 255, 14))
        f = QFont(self.font())
        if self.featured:
            bottom = h - 20 - (self.btn.height() + 12 if self.btn is not None else 0)
            f.setPointSizeF(19)
            f.setWeight(QFont.Weight.ExtraBold)
            p.setFont(f)
            tf = p.fontMetrics()
            f2 = QFont(self.font())
            f2.setPointSizeF(9.5)
            p.setFont(f2)
            sf = p.fontMetrics()
            y_sub = bottom - sf.descent()
            y_title = y_sub - sf.height() - 2
            y_kick = y_title - tf.height() + 2
            p.setPen(QColor(theme().current.accent))
            fk = QFont(self.font())
            fk.setPointSizeF(8)
            fk.setWeight(QFont.Weight.ExtraBold)
            fk.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.6)
            p.setFont(fk)
            p.drawText(22, int(y_kick), "▶  VÍDEO EM DESTAQUE")
            p.setFont(f)
            p.setPen(QColor("#F6EFE3"))
            p.drawText(22, int(y_title), self._elide(p, self.title, w - 44))
            p.setFont(f2)
            p.setPen(QColor("#D9D2C5"))
            p.drawText(22, int(y_sub), self._elide(p, self.sub, w - 44))
        else:
            f.setPointSizeF(10)
            f.setWeight(QFont.Weight.Bold)
            f2 = QFont(self.font())
            f2.setPointSizeF(8.5)
            p.setFont(f2)
            sf = p.fontMetrics()
            y_sub = h - 10 - sf.descent()
            p.setPen(QColor("#D9D2C5"))
            views = f"{self.item['views']} visualizações" if self.item.get("views") else self.sub
            p.drawText(12, int(y_sub), self._elide(p, views, w - 24))
            p.setFont(f)
            p.setPen(QColor("#F6EFE3"))
            p.drawText(12, int(y_sub - sf.height() - 1), self._elide(p, self.title, w - 24))
            if hot:  # ▶ no centro ao passar o mouse
                d = 42
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(14, 11, 8, 210))
                p.drawEllipse(QRectF((w - d) / 2, (h - d) / 2 - 10, d, d))
                ic = icon("play", 18)
                ic.paint(p, int((w - 18) / 2) + 1, int((h - 18) / 2) - 10, 18, 18)
        p.end()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        elif e.button() == Qt.MouseButton.RightButton:
            self.menu.emit(e.globalPosition().toPoint())
        super().mouseReleaseEvent(e)


class VideoMosaic(QWidget):
    """Fileira de vídeos: o primeiro maior ("em destaque") e os seguintes num mosaico de 2 linhas ao lado.
    Altura limitada (não vira o foco da página em monitor grande): a largura que sobra vira mais colunas no
    mosaico. Mais vídeos que cabem: páginas, com setas ‹ › (aparecem com o mouse em cima)."""
    GAP = 14
    MAX_H = 300
    open_item = Signal(object)
    watch_item = Signal(object)
    menu_item = Signal(object, QPoint)

    def __init__(self, items, parent=None):
        super().__init__(parent)
        self.items = [i for i in items if isinstance(i, dict)]
        self.cols = 2           # colunas do mosaico (2 linhas cada); muda com a largura
        self.first = 0          # índice do 1º vídeo da página atual
        self.tiles: list[VideoTile] = []
        sp = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        from PySide6.QtWidgets import QToolButton
        self.b_prev, self.b_next = QToolButton(self), QToolButton(self)
        for b, name, step, tip in ((self.b_prev, "back", -1, "Vídeos anteriores"), (self.b_next, "forward", 1, "Mais vídeos")):
            b.setObjectName("cararrow")
            b.setIcon(icon(name, 18))
            b.setFixedSize(38, 38)
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c=False, s=step: self.go(self.page + s))
            b.hide()
        self._hover = False
        self._build()

    # ---- páginas
    @property
    def per_page(self) -> int:
        return 1 + 2 * self.cols

    @property
    def pages(self) -> list:
        n = self.per_page
        return [self.items[i:i + n] for i in range(0, len(self.items), n)]

    @property
    def page(self) -> int:
        return self.first // self.per_page

    def go(self, page: int):
        page = max(0, min(len(self.pages) - 1, page))
        if page != self.page:
            self.first = page * self.per_page
            self._build()

    # ---- tamanho
    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        natural = (w - self.GAP) * 1.25 / 2.25 * 9 / 16  # janela estreita: destaque e mosaico dividem a largura
        return int(min(natural, self.MAX_H))

    def sizeHint(self):
        return QSize(900, self.heightForWidth(900))

    def _geometry(self, w):
        """(altura, largura do destaque, colunas, largura e altura de cada vídeo pequeno)."""
        g = self.GAP
        h = self.heightForWidth(w)
        feat_w = int(h * 16 / 9)
        th = (h - g) // 2
        ideal = th * 16 / 9
        rest = w - feat_w - g
        cols = max(2, int((rest + g) // (ideal + g)))
        tw = (rest - (cols - 1) * g) // cols
        return h, feat_w, cols, tw, th

    def _build(self):
        for t in self.tiles:
            t.hide()
            t.deleteLater()
        self.tiles = []
        start = (self.first // self.per_page) * self.per_page
        for i, it in enumerate(self.items[start:start + self.per_page]):
            t = VideoTile(it, featured=i == 0, parent=self)
            t.clicked.connect(lambda it=it: self.open_item.emit(it))
            t.watch.connect(lambda it=it: self.watch_item.emit(it))
            t.menu.connect(lambda pos, it=it: self.menu_item.emit(it, pos))
            self.tiles.append(t)
            t.show()
        self._place()
        self._arrows()

    def _place(self):
        w = self.width()
        h, feat_w, cols, tw, th = self._geometry(w)
        g = self.GAP
        for i, t in enumerate(self.tiles):
            if i == 0:
                t.setGeometry(0, 0, feat_w, h)
            else:
                k = i - 1
                t.setGeometry(feat_w + g + (k // 2) * (tw + g), (k % 2) * (th + g), tw, th)
        y = (h - 38) // 2
        self.b_prev.move(6, y)
        self.b_next.move(w - 44, y)
        self.b_prev.raise_()
        self.b_next.raise_()

    def _arrows(self):
        many = len(self.pages) > 1 and self._hover
        self.b_prev.setVisible(many and self.page > 0)
        self.b_next.setVisible(many and self.page < len(self.pages) - 1)

    def resizeEvent(self, e):
        h = self.heightForWidth(self.width())
        if self.height() != h:
            self.setFixedHeight(h)  # o layout da página não respeita heightForWidth: sem isso cortava embaixo
        cols = self._geometry(self.width())[2]
        if cols != self.cols:  # coube mais (ou menos) coluna: refaz a página mantendo o 1º vídeo visível
            self.cols = cols
            self.first = (self.first // self.per_page) * self.per_page
            self._build()
        else:
            self._place()

    def enterEvent(self, e):
        self._hover = True
        self._arrows()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self._arrows()
        super().leaveEvent(e)


class FlowLayout(QLayout):
    def __init__(self, parent=None, spacing=8):
        super().__init__(parent)
        self._items = []
        self._sp = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _do(self, rect, test):
        x, y, line_h = rect.x(), rect.y(), 0
        for it in self._items:
            hint = it.sizeHint()
            nx = x + hint.width() + self._sp
            if nx - self._sp > rect.right() and line_h > 0:
                x = rect.x()
                y += line_h + self._sp
                nx = x + hint.width() + self._sp
                line_h = 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x = nx
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y()


def rounded_pixmap(pm: QPixmap, radius: int) -> QPixmap:
    out = QPixmap(pm.size())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, pm.width(), pm.height(), radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, pm)
    p.end()
    return out


# ---------------------------------------------------------------- filtro/ordenação local de listas

SORTS = [("default", "Ordem padrão"), ("title", "Título"), ("artist", "Artista"), ("album", "Álbum"),
         ("duration", "Duração")]


def _norm(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", s or "").lower() if not unicodedata.combining(c))


class FilterBar(QWidget):
    """Dona da lista-mestre; a TrackList mostra a visão filtrada/ordenada (por identidade de Track).
    Só local: não altera nada no servidor."""
    changed = Signal()

    def __init__(self, tracklist: "TrackList", tracks: list[Track], numbers: bool = False, parent=None):
        from PySide6.QtWidgets import QComboBox, QLineEdit
        super().__init__(parent)
        self.tl = tracklist
        self.master: list[Track] = list(tracks)
        self.numbers = numbers
        tracklist.filter_bar = self
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Filtrar nesta lista (Tocar usa a lista filtrada)")
        self.edit.setClearButtonEnabled(True)
        self.edit.setMaximumWidth(380)
        self.sort = QComboBox()
        for key, label in SORTS:
            self.sort.addItem(label, key)
        self.edit.textChanged.connect(lambda _: self.apply())
        self.sort.currentIndexChanged.connect(lambda _: self.apply())
        h.addWidget(self.edit)
        h.addWidget(self.sort)
        self.b_all = None
        if getattr(tracklist, "selectable", False):
            self.b_all = QPushButton("Selecionar tudo")
            self.b_all.setObjectName("ghost")
            self.b_all.setToolTip("Marcar todas as faixas desta lista (Ctrl+A)")
            self.b_all.clicked.connect(tracklist.toggle_all)
            tracklist.selection_changed.connect(lambda _n: self.b_all.setText(
                "Desmarcar tudo" if tracklist.all_selected() else "Selecionar tudo"))
            h.addWidget(self.b_all)
        h.addStretch(1)
        self.apply()

    def visible(self) -> list[Track]:
        return list(self.tl.tracks)

    def apply(self):
        q = _norm(self.edit.text().strip())
        view = self.master
        if q:
            view = [t for t in view if q in _norm(f"{t.title} {t.artist_text} {(t.album or {}).get('name', '')}")]
        key = self.sort.currentData()
        if key == "title":
            view = sorted(view, key=lambda t: _norm(t.title))
        elif key == "artist":
            view = sorted(view, key=lambda t: _norm(t.artist_text))
        elif key == "album":
            view = sorted(view, key=lambda t: _norm((t.album or {}).get("name", "")))
        elif key == "duration":
            view = sorted(view, key=lambda t: t.duration or 0)
        # numeração do álbum só faz sentido na ordem original e sem filtro
        self.tl.model_.numbers = self.numbers and key == "default" and not q
        self.tl.set_tracks(view)
        self.changed.emit()

    def remove(self, track: Track):
        self.master = [t for t in self.master if t is not track]
        self.apply()


# ---------------------------------------------------------------- imagem com fade
class ImageView(QWidget):
    """Imagem que aparece com fade ao chegar da rede (do cache em memória, aparece direto)."""

    def __init__(self, w: int, h: int | None = None, circle: bool = False, radius: int = 14, parent=None):
        super().__init__(parent)
        self.setFixedSize(w, h or w)
        self.circle, self.radius = circle, radius
        self._pm = None
        self._url = None
        self._alpha = 1.0
        self._sync = False
        self._anim = None

    def clear(self):
        self._pm = None
        self._url = None
        self.update()

    def load(self, url, transform=None, max_dim=None):
        """transform(pm) -> pm já recortado; padrão: images.fit no tamanho do widget."""
        if not url:
            return
        tf = transform or (lambda pm: images.fit(pm, self.width(), self.radius, self.circle))
        self._url = url  # só o último pedido vale (capa de faixa antiga chegando atrasada é ignorada)
        self._sync = True
        try:
            images.loader().load(url, lambda pm, u=url: u == self._url and self.set_pixmap(tf(pm), animate=not self._sync),
                                 owner=self, max_dim=max_dim)
        finally:
            self._sync = False

    def set_pixmap(self, pm, animate=True):
        from . import motion
        self._pm = pm
        if self._anim is not None:
            try:
                self._anim.stop()
            except RuntimeError:
                pass
            self._anim = None
        if animate and motion.enabled() and motion.on_screen(self):
            self._alpha = 0.0
            self._anim = motion.animate(self, self._set_alpha, 0.0, 1.0, 200)
        else:
            self._alpha = 1.0
        self.update()

    def pixmap(self):
        return self._pm

    def _set_alpha(self, v):
        self._alpha = float(v)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._pm is None or self._alpha < 1.0:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 20))
            if self.circle:
                p.drawEllipse(self.rect())
            else:
                p.drawRoundedRect(self.rect(), self.radius, self.radius)
        if self._pm is not None and not self._pm.isNull():
            p.setOpacity(self._alpha)
            p.drawPixmap(0, 0, self._pm)
        p.end()
