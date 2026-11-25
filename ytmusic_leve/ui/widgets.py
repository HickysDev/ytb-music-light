"""Componentes reutilizáveis: lista de faixas, cards, carrossel, layout em fluxo, ícones."""
from __future__ import annotations

from PySide6.QtCore import (QAbstractListModel, QModelIndex, QPoint, QPointF, QRect, QSize, Qt, QTimer, Signal)
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPixmap, QPolygonF
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLayout, QListView, QScrollArea,
                               QSizePolicy, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget)

from .. import images
from ..models import Track, best_thumb, fmt_time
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
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(2 * size / 24, 2 * size / 24)  # desenha numa grade 24x24
    c = QColor(color)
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
                  "lyrics", "search", "home", "explore", "library", "panel", "more", "timer", "mini", "settings"):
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
        elif name == "forward":
            p.drawLine(9, 5, 16, 12); p.drawLine(16, 12, 9, 19)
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
        elif name == "settings":
            p.drawEllipse(9, 9, 6, 6)
            for x1, y1, x2, y2 in ((12, 3, 12, 6), (12, 18, 12, 21), (3, 12, 6, 12), (18, 12, 21, 12),
                                   (5.6, 5.6, 7.7, 7.7), (16.3, 16.3, 18.4, 18.4), (5.6, 18.4, 7.7, 16.3), (16.3, 7.7, 18.4, 5.6)):
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        elif name == "timer":
            p.drawEllipse(4, 5, 16, 16); p.drawLine(12, 13, 12, 8); p.drawLine(12, 13, 15, 15); p.drawLine(9, 2, 15, 2)
        elif name == "mini":
            p.drawRect(3, 5, 18, 14); p.setBrush(c); p.drawRect(12, 12, 7, 5)
        elif name == "panel":
            p.drawRect(4, 5, 16, 14); p.drawLine(14, 5, 14, 19)
        elif name == "more":
            p.setBrush(c)
            for y in (6, 12, 18):
                p.drawEllipse(QPoint(12, y), 1, 1)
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
    elif name == "app":
        p.setBrush(QColor(style.ACCENT))
        p.drawEllipse(1, 1, 22, 22)
        p.setBrush(QColor("#ffffff"))
        poly((10, 7), (17, 12), (10, 17))
    p.end()
    return QIcon(pm)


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
        self.start = 0            # numeração começa em start+1 (RankList: coluna da direita)
        self.header_fn = None     # row -> str | None: cabeçalho de grupo desenhado acima da linha (fila)
        self.episode_fn = None    # Track -> (estado, texto, fração) para linhas de episódio

    def set_tracks(self, tracks: list[Track]):
        self.beginResetModel()
        self.tracks = list(tracks)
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
                    self.sub_layout(t, QFontMetrics(view.font()), x0, r.top() + 29, r.right() - x0 - 56 - 10) if tg}
        b = self.BTN
        cy = r.top() + r.height() // 2
        right = r.right() - 8
        z = {"more": QRect(right - b + 1, cy - b // 2, b, b)}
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
        for _text, target, rect in self.sub_layout(t, QFontMetrics(view.font()), x0, r.top() + 29, icons_left - x0 - 8):
            if target:
                z[f"link:{target[0]}:{target[1]}"] = rect
        if not current:  # na faixa que está tocando fica o equalizador; clicar ali segue o normal da lista
            x = r.left() + 10
            if getattr(model, "numbers", False):
                if self.show_thumbs:
                    z["play"] = QRect(x + 36, r.top() + (r.height() - self.THUMB) // 2, self.THUMB, self.THUMB)
                else:
                    z["play"] = QRect(x, r.top() + (r.height() - 26) // 2, 30, 26)
            elif self.show_thumbs:
                z["play"] = QRect(x, r.top() + (r.height() - self.THUMB) // 2, self.THUMB, self.THUMB)
        return z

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

    def _paint_actions(self, p, z, t):
        """Ícones da direita no hover (no lugar da duração)."""
        names = {"like": "liked" if t.like == "LIKE" else "like",
                 "dislike": "disliked" if t.like == "DISLIKE" else "dislike", "more": "more"}
        for key, name in names.items():
            if key in z:
                c = z[key].center()
                p.drawPixmap(c.x() - 9, c.y() - 9, icon(name, 18).pixmap(18, 18))

    @staticmethod
    def _paint_play_over(p, rect, round_=7):
        """▶ sobre a miniatura (fundo escurecido)."""
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 140))
        p.drawRoundedRect(rect, round_, round_)
        c = rect.center()
        p.drawPixmap(c.x() - 10, c.y() - 10, icon("play", 20).pixmap(20, 20))

    def paint(self, p: QPainter, option, index):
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
        if current or option.state & QStyle.StateFlag.State_Selected or hover:
            p.setPen(Qt.PenStyle.NoPen)
            hl = QColor(pal.accent)
            hl.setAlphaF(0.14)
            p.setBrush(hl if current else QColor(255, 255, 255, 18))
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
                    images.loader().load(url, lambda _pm, v=self.view: v.viewport().update(), owner=self.view)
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
        text_w = r.right() - x - dur_w - 10
        icons_left = min((v.left() for k, v in z.items() if k in ("like", "dislike", "more")), default=None)
        if icons_left is not None:  # hover: os ícones ocupam o lugar da duração
            text_w = icons_left - x - 8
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
            self._paint_actions(p, z, t)
        else:
            p.drawText(QRect(r.right() - dur_w - 10, r.top(), dur_w, r.height()),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       fmt_time(t.duration) if t.duration else "")
        p.restore()

    def _indicator(self, p, rect, model, pal):
        """Faixa atual: spinner enquanto carrega, equalizador tocando (parado se pausado)."""
        self.indicator_rect = QRect(rect)  # o quadro de animação repinta só este quadradinho
        from PySide6.QtCore import QRectF
        from . import motion
        state = getattr(model, "player_state", "idle")
        color = QColor(pal.accent)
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
                images.loader().load(url, lambda _pm, v=self.view: v.viewport().update(), owner=self.view)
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

    def __init__(self, parent=None, fit_content=True, numbers=False, thumbs=True, model_cls=TrackModel,
                 actions=False, rating=False, links=None):
        super().__init__(parent)
        self.actions = actions    # botões no hover: ▶ na miniatura, 👍 👎 ⋮ na direita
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

    def set_tracks(self, tracks):
        self.model_.set_tracks(tracks)
        if self.fit_content:
            self.setFixedHeight(max(1, len(tracks)) * TrackDelegate.ROW + 4)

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
                else:
                    self.action.emit(row, zone, self.viewport().mapToGlobal(pos))
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if (self.actions or self.links) and self._zone_at(e.position().toPoint())[1]:
            e.accept()  # duplo clique num botão não toca a faixa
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
        hot = (row, zone) if zone and zone.startswith("link:") else None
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

    def __init__(self, sep=" • ", parent=None):
        super().__init__(parent)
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
        parts = TrackDelegate.sub_layout(self._track, self.fontMetrics(), 0, 0, width)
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
        self.setText("".join(out))
        self.setToolTip(self.plain_text())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._render()

    def _hover(self, link):
        if link != self._hot:
            self._hot = link
            self._render()

    def _go(self, link):
        kind, _, ident = link.partition(":")
        if ident:
            self.navigate.emit(kind, ident)


class ClickLabel(QLabel):
    clicked = Signal()

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class Card(QFrame):
    clicked = Signal()
    menu = Signal(QPoint)
    play_clicked = Signal()

    def __init__(self, title: str, subtitle: str, thumbs, size: int = 160, circle: bool = False, parent=None,
                 playable: bool = False, has_menu: bool = False):
        super().__init__(parent)
        self.setObjectName("card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedWidth(size + 16)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(4)
        self.img = ImageView(size, circle=circle)
        lay.addWidget(self.img)
        t = QLabel(title)
        t.setObjectName("cardtitle")
        t.setWordWrap(True)
        t.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        t.setMaximumHeight(t.fontMetrics().lineSpacing() * 2 + 2)
        t.setToolTip(title)
        lay.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setObjectName("cardsub")
            s.setWordWrap(True)
            s.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            s.setMaximumHeight(s.fontMetrics().lineSpacing() * 2 + 2)
            s.setToolTip(subtitle)
            lay.addWidget(s)
        lay.addStretch(1)
        self.img.load(best_thumb(thumbs, images.px(size)))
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
        self.b_play = self._overlay("play", 20, 40, "cardplay", "Tocar", self.play_clicked.emit)
        if self._circle:  # capa redonda: ▶ dentro do círculo (centro a ~55% do raio, na diagonal)
            c = int(size / 2 * (1 + 0.55))
            self.b_play.move(c - 20, c - 20)
        else:
            self.b_play.move(size - 48, size - 48)
        self.b_more = self._overlay("more", 18, 30, "cardmore", "Mais opções",
                                    lambda: self.menu.emit(self.b_more.mapToGlobal(QPoint(0, self.b_more.height()))))
        self.b_more.move(size - 36, 6)

    def _show_overlay(self, on):
        if on:
            self._ensure_overlay()
        elif self.b_play is None:
            return
        self.b_play.setVisible(on and self._playable)
        self.b_more.setVisible(on and self._has_menu)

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
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._fade_hover(0.0)
        self._show_overlay(False)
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
