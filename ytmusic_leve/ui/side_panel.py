"""Painel direito: A seguir (fila) / Letra / Relacionados.

Letra e relacionados dependem da FAIXA tocando: cada resultado leva o play_token e é descartado se
a faixa mudou antes de chegar.
"""
from __future__ import annotations

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QTabWidget, QVBoxLayout, QWidget

from .. import dispatcher
from ..lyrics import parse_lyrics
from ..models import tracks_from
from .pages import BasePage, is_track_section
from .widgets import TrackList, TrackModel


class QueueModel(TrackModel):
    def flags(self, index):
        f = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsDropEnabled
        return f | Qt.ItemFlag.ItemIsDragEnabled if index.isValid() else f


class QueueView(TrackList):
    moved = Signal(int, int)

    def __init__(self):
        super().__init__(fit_content=False, model_cls=QueueModel, links=True)  # artista/álbum clicáveis
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(TrackList.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)

    def dropEvent(self, e):
        src = self.currentIndex().row()
        idx = self.indexAt(e.position().toPoint())
        dst = idx.row() if idx.isValid() else self.model_.rowCount() - 1
        e.setDropAction(Qt.DropAction.IgnoreAction)
        e.accept()
        if src >= 0 and dst >= 0 and dst != src:
            self.moved.emit(src, dst)


class RelatedView(BasePage):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.lay.setContentsMargins(12, 12, 12, 12)
        self.status.setText("")

    def load(self):
        pass

    def build(self, sections):
        for s in sections or []:
            contents = s.get("contents")
            title = s.get("title") or ""
            if isinstance(contents, str):  # bloco "Sobre o artista"
                lb = QLabel(contents)
                lb.setWordWrap(True)
                lb.setObjectName("muted")
                self.section(title, lb)
            elif is_track_section(contents) or (contents and all(c.get("videoId") for c in contents)):
                self.section(title, self.track_list(tracks_from(contents), mode="radio"))
            else:
                car = self.carousel(contents, 120)
                if car:
                    self.section(title, car)


class SidePanel(QWidget):
    lyrics_changed = Signal(object)    # Lyrics | None (tela "Tocando agora" reaproveita)
    lyrics_status = Signal(str)        # "loading" | "none" (sem letra)
    active_line_changed = Signal(int)

    def __init__(self, ctx, ctl):
        super().__init__()
        self.ctx, self.ctl = ctx, ctl
        self.setObjectName("sidepanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumWidth(320)
        self.setMaximumWidth(460)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 10, 4, 0)
        self.tabs = QTabWidget()
        v.addWidget(self.tabs)

        # ---- fila
        qw = QWidget()
        ql = QVBoxLayout(qw)
        ql.setContentsMargins(6, 6, 6, 6)
        top = QHBoxLayout()
        self.q_info = QLabel("")
        self.q_info.setObjectName("muted")
        clear = QPushButton("Limpar")
        clear.setObjectName("link")
        clear.clicked.connect(ctl.clear_queue)
        save = QPushButton("Salvar como playlist")
        save.setObjectName("link")
        save.clicked.connect(lambda: ctx.save_queue_as_playlist())
        top.addWidget(self.q_info, 1)
        top.addWidget(save)
        top.addWidget(clear)
        self.origin_lbl = QLabel("")
        self.origin_lbl.setObjectName("muted")
        self.origin_lbl.setTextFormat(Qt.TextFormat.RichText)
        self.origin_lbl.setOpenExternalLinks(False)
        pal = self.origin_lbl.palette()
        pal.setColor(QPalette.ColorRole.Link, QColor("#F0CF9C"))
        self.origin_lbl.setPalette(pal)
        self.origin_lbl.linkActivated.connect(self._go_origin)
        ql.addWidget(self.origin_lbl)
        auto = QHBoxLayout()
        auto.setContentsMargins(0, 2, 0, 2)
        al = QLabel("Reprodução automática")
        al.setToolTip("No fim da fila, continua com músicas parecidas")
        from .controls import ToggleSwitch
        self.autoplay_sw = ToggleSwitch(bool(getattr(ctl, "autoplay", True)))
        self.autoplay_sw.toggled.connect(self._autoplay_toggled)
        auto.addWidget(al, 1)
        auto.addWidget(self.autoplay_sw)
        ql.addLayout(auto)
        ql.addLayout(top)
        self.queue_view = QueueView()
        self.queue_view.setUniformItemSizes(False)  # linhas com cabeçalho de grupo são mais altas
        self.queue_view.model_.header_fn = self._header_for
        self.queue_view.play.connect(ctl.jump)
        self.queue_view.moved.connect(ctl.move)
        self.queue_view.menu.connect(self._queue_menu)
        self.queue_view.action.connect(lambda _r, name, _p: name.startswith("link:")
                                       and ctx.navigate(*name.split(":", 2)[1:]))
        ql.addWidget(self.queue_view)
        self.tabs.addTab(qw, "A seguir")

        # ---- letra
        lw = QWidget()
        ll = QVBoxLayout(lw)
        ll.setContentsMargins(6, 6, 6, 6)
        from .lyrics_view import KaraokeView
        self.sync = getattr(ctx, "lyrics_sync", None)
        self.lyr_view = KaraokeView(self.sync)  # karaokê: a linha atual acende enquanto é cantada; clique pula
        self.lyr_src = QLabel("")
        self.lyr_src.setObjectName("muted")
        foot = QHBoxLayout()  # fonte + ajuste fino (letra adiantada/atrasada)
        foot.setContentsMargins(6, 4, 6, 6)
        foot.addWidget(self.lyr_src, 1)
        self.lyr_off = QLabel("")
        self.lyr_off.setObjectName("muted")
        foot.addWidget(self.lyr_off)
        self.lyr_minus = QPushButton("−0,5 s")
        self.lyr_plus = QPushButton("+0,5 s")
        for b, d, tip in ((self.lyr_minus, -500, "A letra está adiantada: atrasa meio segundo"),
                          (self.lyr_plus, 500, "A letra está atrasada: adianta meio segundo")):
            b.setObjectName("chip")
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c=False, d=d: self.sync is not None and self.sync.shift(d))
            foot.addWidget(b)
        if self.sync is not None:
            self.sync.offset_changed.connect(self._show_offset)
        ll.addWidget(self.lyr_view, 1)
        ll.addLayout(foot)
        self._show_offset(0)
        self.tabs.addTab(lw, "Letra")

        # ---- relacionados
        self.rel_holder = QWidget()
        self.rel_lay = QVBoxLayout(self.rel_holder)
        self.rel_lay.setContentsMargins(0, 0, 0, 0)
        self.rel_view = None
        self.tabs.addTab(self.rel_holder, "Relacionados")

        self._lyrics = None
        self._lyr_active = -1
        self._loaded_for = {"lyrics": None, "related": None}  # (token, vid) já carregado
        self.tabs.currentChanged.connect(lambda _: self.refresh_tab())
        ctl.queue_changed.connect(self.on_queue)
        ctl.track_changed.connect(self.on_track)
        ctl.position_changed.connect(self.on_pos)
        self.on_queue()

    def _autoplay_toggled(self, on):
        if not self.ctx.apply_setting("autoplay", on):
            self.autoplay_sw.setChecked(not on)  # falhou: volta (setChecked não reemite toggled)

    # ---------------------------------------------------------------- fila
    def _origin_route(self):
        """Página de onde a fila veio. Filas antigas (restauradas sem a origem guardada) tentam achar a playlist
        pelo nome entre as playlists da conta."""
        route = getattr(self.ctl, "origin_route", None)
        if route:
            return route
        origin = getattr(self.ctl, "origin", "") or ""
        if origin.startswith("Playlist · "):
            title = origin[len("Playlist · "):].strip()
            for t, pid in getattr(self.ctx, "my_playlists", None) or []:
                if t.strip() == title and pid:
                    return ("playlist", pid)
        return None

    def _go_origin(self, _link=""):
        route = self._origin_route()
        if route:
            self.ctx.navigate(*route)

    def on_queue(self):
        q = self.ctl.queue
        self.queue_view.set_tracks([e.track for e in q.entries])
        self.queue_view.set_highlight(q.index)
        n = len(q.entries)
        mins = sum((e.track.duration or 0) for e in q.entries) // 60
        self.q_info.setText((f"{n} faixa{'s' if n != 1 else ''} · {mins} min") if n else "Fila vazia")
        origin = getattr(self.ctl, "origin", "")
        route = self._origin_route()
        name = f"<b>{html.escape(origin)}</b>"
        if route:  # dá para voltar à página de onde a fila veio
            name = f'<a href="origin" style="text-decoration:none">{name}</a>'
        self.origin_lbl.setText(f"Tocando de {name}" if origin and n else "")
        self.origin_lbl.setToolTip("Ir para a página" if route and origin and n else "")
        self.origin_lbl.setVisible(bool(origin and n))
        if q.index >= 0:
            self.queue_view.scrollTo(self.queue_view.model_.index(q.index),
                                     TrackList.ScrollHint.PositionAtCenter)

    def _header_for(self, row: int):
        """Cabeçalho a cada troca de grupo depois da atual: do usuário x da fila de origem."""
        q = self.ctl.queue
        if row <= q.index or row >= len(q.entries):
            return None
        e = q.entries[row]
        if row == q.index + 1 or q.entries[row - 1].user != e.user:
            return "Adicionadas por você" if e.user else "A seguir"
        return None

    def _queue_menu(self, row, pos):
        e = self.ctl.queue.entries[row] if row < len(self.ctl.queue.entries) else None
        if not e:
            return
        extra = [("Tocar agora", lambda: self.ctl.jump(row)),
                 ("Remover da fila", lambda: self.ctl.remove(row))]
        if row != self.ctl.queue.index:
            extra.append(("Tocar em seguida", lambda: self.ctl.move(
                row, self.ctl.queue.index + (1 if row > self.ctl.queue.index else 0))))
        self.ctx.track_menu(e.track, pos, extra=extra, queue_ops=False)

    # ---------------------------------------------------------------- letra / relacionados
    def on_track(self, entry):
        self.queue_view.set_highlight(self.ctl.queue.index)
        self._lyrics = None
        self._lyr_active = -1
        self.lyrics_changed.emit(None)
        self.lyr_view.set_message("")
        self.lyr_src.setText("")
        self._sync_tools(False)
        self._loaded_for = {"lyrics": None, "related": None}
        if self.rel_view:
            self.rel_view.deleteLater()
            self.rel_view = None
        self.refresh_tab()

    def ensure_lyrics(self):
        """Carrega a letra da faixa atual mesmo com a aba fechada (uma busca só por faixa)."""
        self._load("lyrics")

    def current_lyrics(self):
        return self._lyrics

    def refresh_tab(self):
        if not self.isVisible():
            return
        idx = self.tabs.currentIndex()
        if idx == 1:
            self._load("lyrics")
        elif idx == 2:
            self._load("related")

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh_tab()

    def _load(self, what):
        e = self.ctl.current
        if not e:
            if what == "lyrics":
                self._lyric_message("Nada tocando.")
            return
        key = (self.ctl.token, e.track.video_id)
        if self._loaded_for[what] == key:
            return
        self._loaded_for[what] = key
        vid = e.track.video_id
        guard = (lambda: self.ctl.current is not None and self.ctl.current.track.video_id == vid
                 and self._loaded_for[what] == key)
        if what == "lyrics":
            self._lyric_message("Carregando letra…")
            self.lyrics_status.emit("loading")
        else:
            self._set_related_msg("Carregando…")

        t = e.track

        def got_meta(meta):
            bid = (meta or {}).get(what)
            if what == "lyrics":
                # sem letra no YouTube Music ainda dá para achar no LRCLIB (artista + título + duração)
                artist = next((a.get("name") for a in t.artists or [] if a.get("name")), "")
                if not bid and not (artist and t.title and not t.is_episode):
                    self._lyric_message("Letra indisponível para esta faixa.")
                    return
                dispatcher.run_async(self.ctx.api.lyrics, bid, t.title, artist, (t.album or {}).get("name"),
                                     t.duration, on_ok=self._show_lyrics, on_err=lambda err: self._fail(what),
                                     guard=guard)
                return
            if not bid:
                self._set_related_msg("Nada relacionado.")
                return
            dispatcher.run_async(self.ctx.api.related, bid, on_ok=self._show_related,
                                 on_err=lambda err: self._fail(what), guard=guard)

        self.ctx.track_meta(vid, got_meta, guard)

    def _fail(self, what):
        if what == "lyrics":
            self._lyric_message("Letra indisponível para esta faixa.")
        else:
            self._set_related_msg("Não foi possível carregar.")

    def _lyric_message(self, msg):
        if msg.startswith("Letra indisponível") or msg == "Nada tocando.":
            self.lyrics_status.emit("none")
        self.lyr_view.set_message(msg)
        self._sync_tools(False)

    def _show_lyrics(self, res):
        ly = parse_lyrics(res)
        if not ly:
            self._lyric_message("Letra indisponível para esta faixa.")
            return
        self._lyrics = ly
        self._lyr_active = -1
        self.lyrics_changed.emit(ly)  # (o relógio da letra recebe antes da lista: ela já nasce sincronizada)
        self.lyr_view.set_lyrics(ly)
        if ly.synced:
            self.on_pos(self.ctl.position)
        src = (ly.source or "").replace("Fonte: ", "")
        kind = ("Sincronizada por palavra · " if ly.word_synced else "Sincronizada por linha · ") if ly.synced else ""
        self.lyr_src.setText(kind + src)
        self._sync_tools(ly.synced)

    def _sync_tools(self, on: bool):
        for w in (self.lyr_minus, self.lyr_plus, self.lyr_off):
            w.setVisible(on)

    def _show_offset(self, ms: int):
        self.lyr_off.setText(f"{ms / 1000:+.1f} s".replace(".", ",") if ms else "")

    def on_pos(self, ms):
        ly = self._lyrics
        if not ly or not ly.synced:
            return
        i = ly.line_at(ms + (self.sync.offset if self.sync is not None else 0))
        if i != self._lyr_active:
            self._lyr_active = i
            self.active_line_changed.emit(i)

    def _set_related_msg(self, msg):
        if self.rel_view:
            self.rel_view.deleteLater()
        self.rel_view = RelatedView(self.ctx)
        self.rel_view.status.setText(msg)
        self.rel_lay.addWidget(self.rel_view)

    def _show_related(self, sections):
        self._set_related_msg("")
        self.rel_view.status.hide()
        self.rel_view.build(sections)
