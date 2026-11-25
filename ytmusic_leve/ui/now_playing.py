"""Tela "Tocando agora" no estilo do YouTube Music: capa grande sobre o fundo desfocado dela.

A fila, a letra e os relacionados ficam no painel lateral, que fica aberto junto com a tela.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from .. import images
from ..models import best_thumb
from .widgets import LinkLabel, icon

COVER_MAX = 420
COVER_MIN = 96
TITLE_LINES = 2
NARROW = 560        # palco mais estreito que isso: botões de texto curto
# no próprio botão: a folha de destaque aplicada na tela inteira não pode achatar as pílulas
PILL = ("QPushButton { background: rgba(255,255,255,0.10); border: none; border-radius: 17px; padding: 7px 15px;"
        " font-weight: 600; } QPushButton:hover { background: rgba(255,255,255,0.18); }")


class NowPlaying(QWidget):
    close_requested = Signal()

    def __init__(self, ctl, panel, ctx=None):
        super().__init__()
        self.ctl, self.panel, self.ctx = ctl, panel, ctx
        self.setObjectName("nowplaying")
        self._entry = None
        self._src = None            # capa original (para o recorte e o desfoque)
        self._bg = None
        self._bg_key = None
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 10, 24, 18)
        root.setSpacing(8)

        self.back = back = QPushButton(icon("back", 16), " Voltar")
        back.setObjectName("ghost")
        back.setToolTip("Voltar (Esc)")
        back.clicked.connect(self.close_requested)
        root.addWidget(back, 0, Qt.AlignmentFlag.AlignLeft)
        root.addStretch(1)

        self.cover = QLabel()
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignHCenter)
        root.addSpacing(10)
        self.title = QLabel("")
        self.title.setObjectName("nptitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setWordWrap(True)
        root.addWidget(self.title)
        self.sub = LinkLabel(sep=" · ")  # cada artista e o álbum abrem a página deles
        self.sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if ctx is not None:
            self.sub.navigate.connect(lambda kind, ident: ctx.navigate(kind, ident))
        root.addWidget(self.sub)

        acts = QHBoxLayout()
        acts.setSpacing(8)
        acts.addStretch(1)
        self.b_like = self._act("", self._like, "Curtir")
        self.b_save = self._act("Salvar", self._save, "Adicionar a uma playlist")
        self.b_radio = self._act("Iniciar rádio", self._radio, "Iniciar rádio desta faixa")
        self.b_artist = self._act("Ir para o artista", self._artist, "Ir para o artista")
        for b in (self.b_like, self.b_save, self.b_radio, self.b_artist):
            acts.addWidget(b)
        acts.addStretch(1)
        root.addSpacing(6)
        root.addLayout(acts)
        root.addStretch(1)

        ctl.track_changed.connect(self.on_track)
        if ctx is not None:
            ctx.like_changed.connect(self.on_like_changed)
            ctx.account.changed.connect(lambda _logged: self._update_account())
        self.on_track(ctl.current)

    def _act(self, text, fn, tip):
        b = QPushButton(text)
        b.setObjectName("npact")
        b.setStyleSheet(PILL)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(fn)
        return b

    # ---------------------------------------------------------------- faixa
    def on_track(self, entry):
        self._entry = entry
        t = entry.track if entry else None
        self._full_title = t.title if t else "Nada tocando"
        self.title.setToolTip(self._full_title)
        self.sub.set_track(t) if t else self.sub.set_plain("")
        self._src = None
        self._bg = None
        self.cover.clear()
        self._layout_cover()
        if t:
            url = best_thumb(t.thumbnails, images.px(COVER_MAX))
            vid = t.video_id
            if url:
                images.loader().load(url, lambda pm: self._entry is not None and self._entry.track.video_id == vid
                                     and self._set_src(pm), owner=self)
        target = self.ctx.artist_target(t) if (self.ctx is not None and t) else None
        self.b_artist.setVisible(bool(target))
        self.b_radio.setEnabled(bool(t))
        self.on_like_changed(t)
        self._update_account()
        self.update()

    def _set_src(self, pm):
        self._src = pm
        self._bg = None
        self._layout_cover()
        self.update()

    _full_title = ""

    def _fit_title(self, w: int):
        """Título em no máximo 2 linhas (corta com reticências): título longo não empurra nada."""
        from PySide6.QtCore import QRect
        self.title.ensurePolished()
        fm = self.title.fontMetrics()
        flags = int(Qt.TextFlag.TextWordWrap)
        limit = TITLE_LINES * fm.lineSpacing() + 2

        def fits(s):
            return fm.boundingRect(QRect(0, 0, w, 10_000), flags, s).height() <= limit
        full = self._full_title
        if fits(full):
            self.title.setText(full)
            return
        lo, hi = 1, len(full)
        while lo < hi:  # maior prefixo que cabe com "…"
            mid = (lo + hi + 1) // 2
            if fits(full[:mid].rstrip() + "…"):
                lo = mid
            else:
                hi = mid - 1
        self.title.setText(full[:lo].rstrip() + "…")

    def _cover_side(self) -> int:
        """Lado da capa = o que sobra da altura depois do botão Voltar, título, subtítulo e ações."""
        w = max(120, self.width() - 48)
        self._fit_title(w)
        used = (10 + 18 + self.back.sizeHint().height() + 8 * 6 + 10 + 6
                + self.title.heightForWidth(w) + self.sub.heightForWidth(w) + self.b_radio.sizeHint().height() + 24)
        return max(COVER_MIN, min(COVER_MAX, self.width() - 60, self.height() - used))

    def _layout_cover(self):
        side = self._cover_side()
        self.cover.setFixedSize(side, side)
        if self._src is not None and not self._src.isNull():
            self.cover.setPixmap(images.fit(self._src, side, 12))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        narrow = self.width() < NARROW
        self.b_radio.setText("Rádio" if narrow else "Iniciar rádio")
        self.b_artist.setText("Artista" if narrow else "Ir para o artista")
        self._layout_cover()

    def paintEvent(self, e):
        """Fundo: a própria capa bem desfocada, escurecida embaixo para o texto ficar legível."""
        if self._src is None or self._src.isNull():
            return
        key = (self._src.cacheKey(), self.width(), self.height())
        if self._bg_key != key:
            self._bg = images.blurred(self._src, self.width(), self.height())
            self._bg_key = key
        p = QPainter(self)
        p.setOpacity(0.55)
        p.drawPixmap(0, 0, self._bg)
        p.setOpacity(1.0)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0.0, QColor(26, 21, 14, 64))
        g.setColorAt(1.0, QColor(26, 21, 14, 205))
        p.fillRect(self.rect(), g)
        p.end()

    # ---------------------------------------------------------------- ações
    def contextMenuEvent(self, e):
        from PySide6.QtWidgets import QAbstractButton
        e.accept()
        if isinstance(self.childAt(e.pos()), QAbstractButton):
            return  # botão direito num botão de ação: nada (como na barra)
        if self._entry is not None and self.ctx is not None:
            self.ctx.track_menu(self._entry.track, e.globalPos())

    def _update_account(self):
        logged = bool(self.ctx is not None and self.ctx.logged_in)
        has = self._entry is not None
        self.b_like.setVisible(logged and has)
        self.b_save.setVisible(logged and has)

    def on_like_changed(self, track):
        cur = self._entry.track if self._entry else None
        if track is not None and cur is not None and track.video_id != cur.video_id:
            return
        like = cur.like if cur else None
        self.b_like.setIcon(icon("liked" if like == "LIKE" else "like", 18))
        self.b_like.setToolTip("Remover curtida" if like == "LIKE" else "Curtir")
        self.b_like.setEnabled(bool(cur) and like is not None)

    def _like(self):
        if self._entry and self.ctx is not None:
            t = self._entry.track
            self.ctx.rate(t, "INDIFFERENT" if t.like == "LIKE" else "LIKE")

    def _save(self):
        if not (self._entry and self.ctx is not None):
            return
        holder = QMenu(self)
        self.ctx.add_playlist_submenu(holder, [self._entry.track])
        sub = holder.actions()[0].menu()
        self.ctx.exec_menu(sub, self.b_save.mapToGlobal(QPoint(0, self.b_save.height())))

    def _radio(self):
        if self._entry and self.ctx is not None:
            self.ctx.play_track(self._entry.track)

    def _artist(self):
        if self._entry and self.ctx is not None:
            target = self.ctx.artist_target(self._entry.track)
            if target:
                self.ctx.navigate(*target)
