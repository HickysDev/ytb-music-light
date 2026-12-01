"""Barra lateral: seções recolhíveis Playlists / Podcasts / Artistas da biblioteca do usuário."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from .. import images
from ..models import best_thumb
from .widgets import ImageView

MAX_ITEMS = 4                  # os 4 ouvidos mais recentemente; o resto em "Ver todos" (Biblioteca)
AUTO_EPISODES = ("RDPN", "SE")  # listas automáticas de episódios: ficam em Podcasts, não em Playlists
THUMB = 34


class _Elided(QLabel):
    """Rótulo de uma linha que corta com reticências no espaço disponível."""

    def __init__(self, text, name=None):
        super().__init__()
        self._full = text or ""
        if name:
            self.setObjectName(name)
        self.setMinimumWidth(10)
        self.setToolTip(self._full)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.setText(self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight, max(10, self.width())))


class _Row(QFrame):
    clicked = Signal()
    menu = Signal(object)  # QPoint global (botão direito)
    play_clicked = Signal()

    def __init__(self, title, sub, url, circle):
        super().__init__()
        self.setObjectName("librow")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(8, 4, 8, 4)
        h.setSpacing(10)
        self.img = ImageView(THUMB, circle=circle, radius=6)
        h.addWidget(self.img)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.title = _Elided(title, "librowtitle")
        self.sub = _Elided(sub, "muted")
        col.addWidget(self.title)
        col.addWidget(self.sub)
        h.addLayout(col, 1)
        from PySide6.QtWidgets import QToolButton
        from .widgets import icon
        self.b_play = QToolButton()
        self.b_play.setIcon(icon("play", 16))
        self.b_play.setFixedSize(30, 30)
        self.b_play.setToolTip("Tocar")
        self.b_play.setObjectName("rowplay")
        self.b_play.clicked.connect(self.play_clicked)
        self.b_play.hide()  # só com o mouse em cima da linha
        h.addWidget(self.b_play)
        self.url = url
        self._loaded = False
        self.key = ""      # id do item (sem "VL"): para marcar a que está tocando
        self._now = None   # None | "loading" | "playing" | "paused"

    def set_now(self, state):
        """Playlist/podcast/artista que está tocando: título dourado e botão ⏸/▶ sempre visível."""
        if state == self._now:
            return
        self._now = state
        from .widgets import icon
        self.title.setProperty("now", state is not None)
        self.title.style().unpolish(self.title)
        self.title.style().polish(self.title)
        self.b_play.setIcon(icon("pause" if state == "playing" else "play", 16))
        self.b_play.setToolTip({"playing": "Pausar", "paused": "Continuar", "loading": "Carregando…"}.get(state, "Tocar"))
        self.b_play.setVisible(state is not None)

    def ensure_image(self):
        """A miniatura só é baixada quando a seção está aberta."""
        if not self._loaded and self.url:
            self._loaded = True
            self.img.load(self.url)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)

    def contextMenuEvent(self, e):
        self.menu.emit(e.globalPos())

    def enterEvent(self, e):
        self.b_play.show()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.b_play.setVisible(self._now is not None)
        super().leaveEvent(e)


class _MoreRow(QFrame):
    """Fim da seção: capas das próximas empilhadas + "+N  Ver todas ›" (abre a Biblioteca)."""
    clicked = Signal()
    STACK = 28

    def __init__(self, urls, circle, rest):
        super().__init__()
        self.setObjectName("libmore")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Ver todos na Biblioteca")
        h = QHBoxLayout(self)
        h.setContentsMargins(8, 5, 10, 5)
        h.setSpacing(10)
        stack = QWidget()
        n = max(1, len(urls))
        stack.setFixedSize(self.STACK + (n - 1) * 17, self.STACK)
        self._imgs = []
        for i, url in enumerate(urls):  # a 1ª por cima: as outras ficam atrás, deslocadas
            iv = ImageView(self.STACK, circle=circle, radius=6, parent=stack)
            iv.move(i * 17, 0)
            iv.url_ = url
            self._imgs.append(iv)
        for iv in reversed(self._imgs):
            iv.raise_()
        h.addWidget(stack)
        plus = QLabel(f"+{rest}")
        plus.setObjectName("libmoreplus")
        h.addWidget(plus)
        txt = QLabel("Ver todas")
        txt.setObjectName("muted")
        h.addWidget(txt, 1)
        arrow = QLabel()
        from .widgets import icon
        arrow.setPixmap(icon("forward", 14, "#F0CF9C").pixmap(14, 14))
        h.addWidget(arrow)
        self._loaded = False

    def ensure_images(self):
        if not self._loaded:
            self._loaded = True
            for iv in self._imgs:
                if iv.url_:
                    iv.load(iv.url_)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class _Section(QWidget):
    def __init__(self, title, on_open, on_more, on_add=None, on_menu=None):
        super().__init__()
        self._title, self._on_open, self._on_more, self._on_menu = title, on_open, on_more, on_menu
        self._ctx_play = lambda it: None  # ligado pelo LibrarySide (ctx.play_item)
        self.expanded = True
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(0, 8, 0, 2)
        self.head = QPushButton()
        self.head.setObjectName("libhead")
        self.head.setCursor(Qt.CursorShape.PointingHandCursor)
        self.head.clicked.connect(self.toggle)
        head.addWidget(self.head, 1)
        if on_add:
            self.add = QPushButton("+")
            self.add.setObjectName("libadd")
            self.add.setToolTip(f"Nova {title[:-1].lower()}")
            self.add.setCursor(Qt.CursorShape.PointingHandCursor)
            self.add.clicked.connect(on_add)
            head.addWidget(self.add)
        v.addLayout(head)
        self.body = QWidget()
        self.bl = QVBoxLayout(self.body)
        self.bl.setContentsMargins(0, 0, 0, 0)
        self.bl.setSpacing(0)
        v.addWidget(self.body)
        self.rows: list[_Row] = []
        self.total = 0
        self._now = ("", None)   # (chave, estado) do que está tocando
        self._head_text()
        self.hide()

    def set_now(self, key, state):
        self._now = (key or "", state)
        for r in self.rows:
            r.set_now(state if key and r.key == key else None)

    def _head_text(self):
        self.head.setText(f"{'▾' if self.expanded else '▸'}  {self._title}   {self.total}")

    def set_items(self, entries):
        """entries: [(título, subtítulo, url_miniatura, redonda, item_original)]"""
        for r in self.rows:
            r.deleteLater()
        self.rows = []
        while self.bl.count():
            w = self.bl.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self.total = len(entries)
        for title, sub, url, circle, item in entries[:MAX_ITEMS]:
            r = _Row(title, sub, url, circle)
            ident = str(item.get("playlistId") or item.get("browseId") or "")
            r.key = ident[2:] if ident.startswith("VL") else ident
            if self._now[0] and r.key == self._now[0]:
                r.set_now(self._now[1])
            r.clicked.connect(lambda it=item: self._on_open(it))
            r.play_clicked.connect(lambda it=item: self._ctx_play(it))
            if self._on_menu:
                r.menu.connect(lambda pos, it=item: self._on_menu(it, pos))
            self.bl.addWidget(r)
            self.rows.append(r)
        self.more_row = None
        if self.total > MAX_ITEMS:
            rest = entries[MAX_ITEMS:]
            self.more_row = _MoreRow([e[2] for e in rest[:3]], any(e[3] for e in rest[:3]), len(rest))
            self.more_row.clicked.connect(self._on_more)
            self.bl.addWidget(self.more_row)
        self._head_text()
        self.setVisible(self.total > 0)
        if self.expanded:
            self._load_images()

    def toggle(self):
        self.expanded = not self.expanded
        self.body.setVisible(self.expanded)
        self._head_text()
        if self.expanded:
            self._load_images()

    def _load_images(self):
        for r in self.rows:
            r.ensure_image()
        if getattr(self, "more_row", None) is not None:
            self.more_row.ensure_images()


def _thumb(item):
    return best_thumb(item.get("thumbnails") or [], images.px(THUMB))


class LibrarySide(QWidget):
    """Playlists, podcasts e artistas inscritos, abaixo do menu principal."""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.setObjectName("libside")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 6, 0, 6)
        v.setSpacing(0)
        self.msg = QLabel("Entre na sua conta para ver sua biblioteca.")
        self.msg.setObjectName("muted")
        self.msg.setWordWrap(True)
        self.msg.setContentsMargins(12, 8, 8, 0)
        v.addWidget(self.msg, 0, Qt.AlignmentFlag.AlignTop)  # deslogado: no topo, não no meio da coluna
        self.scroll = QScrollArea()
        self.scroll.setObjectName("libscroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("libinner")
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 0, 4, 0)
        il.setSpacing(2)
        more = lambda tab: (lambda: ctx.navigate("library", tab=tab))  # noqa: E731
        self.sections = {
            "playlists": _Section("Playlists", ctx.open_item, more("playlists"), on_add=lambda: ctx.create_playlist_dialog(),
                                  on_menu=ctx.item_menu),
            "podcasts": _Section("Podcasts", ctx.open_item, more("podcasts"), on_menu=ctx.item_menu),
            "artists": _Section("Artistas", ctx.open_item, more("subscriptions")),
        }
        for s in self.sections.values():
            s._ctx_play = lambda it: ctx.play_item(it)
            il.addWidget(s)
        il.addStretch(1)
        self.scroll.setWidget(inner)
        from .smooth_scroll import attach
        self.smooth = attach(self.scroll)
        v.addWidget(self.scroll, 1)
        self.set_logged(False)

    def set_logged(self, logged: bool):
        self.msg.setVisible(not logged)
        self.scroll.setVisible(logged)
        if not logged:
            self._raw = {}
            for s in self.sections.values():
                s.set_items([])

    def _key(self, item):
        return self.ctx.recent_key(item.get("playlistId") or item.get("browseId") or "")

    def set_now(self, key, state):
        """Marca nas seções o item que está tocando (None = nenhum)."""
        for s in self.sections.values():
            s.set_now(key, state)

    def _by_recent(self, entries):
        """Ouvidos mais recentemente primeiro (registro do app); os nunca tocados mantêm a ordem da biblioteca."""
        times = self.ctx.recent_times() if hasattr(self.ctx, "recent_times") else {}
        order = {id(e): i for i, e in enumerate(entries)}
        return sorted(entries, key=lambda e: (-times.get(self._key(e[4]), 0), order[id(e)]))

    def resort(self):
        """Algo foi tocado: reordena as seções com os itens que já têm."""
        for name, raw in getattr(self, "_raw", {}).items():
            getattr(self, f"set_{name}")(raw)

    def _remember(self, name, items):
        if not hasattr(self, "_raw"):
            self._raw = {}
        self._raw[name] = list(items or [])

    def set_playlists(self, items):
        self._remember("playlists", items)
        self.sections["playlists"].set_items(self._by_recent([
            (p.get("title") or "", p.get("description") or "", _thumb(p), False, p)
            for p in items or [] if p.get("playlistId") not in AUTO_EPISODES]))

    def set_podcasts(self, items):
        self._remember("podcasts", items)
        self.sections["podcasts"].set_items(self._by_recent([
            (p.get("title") or "", ((p.get("channel") or {}).get("name") or "Podcast"), _thumb(p), False, p)
            for p in items or []]))

    def set_artists(self, items):
        self._remember("artists", items)
        self.sections["artists"].set_items(self._by_recent([
            (a.get("artist") or a.get("title") or "", "Artista", _thumb(a), True, a)
            for a in items or [] if a.get("browseId")]))
