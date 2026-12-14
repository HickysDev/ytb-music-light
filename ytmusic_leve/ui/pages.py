"""Páginas da área central. Cada página é criada a cada navegação (o histórico guarda só a rota)."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout,
                               QWidget)

from .. import images
from ..models import (Track, artists_of, artists_text, best_thumb, item_kind, kind_label, make_track, parse_duration, release_kind, subtitle_of, tracks_from)
from .widgets import Card, Carousel, ClickLabel, FilterBar, FlowLayout, ImageView, TrackList, icon, placeholder

SEARCH_FILTERS = [
    (None, "Tudo"), ("songs", "Músicas"), ("videos", "Vídeos"), ("albums", "Álbuns"),
    ("artists", "Artistas"), ("playlists", "Playlists"), ("podcasts", "Podcasts"), ("episodes", "Episódios"),
]
RESULT_SECTIONS = {
    "song": "Músicas", "video": "Vídeos", "album": "Álbuns", "artist": "Artistas", "playlist": "Playlists",
    "podcast": "Podcasts", "episode": "Episódios",
}


def episode_tracks(pod, browse_id=None):
    """Episódios de um podcast prontos para tocar (marcados como episódio, com o podcast como "artista")."""
    pod = pod or {}
    eps = tracks_from(pod.get("episodes"))
    for t in eps:
        t.is_episode = True
        if not t.artists:
            pid = browse_id if browse_id and browse_id.startswith("MPSP") else None
            t.artists = [{"name": pod.get("title") or "", "id": pid}]
    return eps


class _Cover(QWidget):
    """Cobre a página enquanto ela carrega e é montada (com o esqueleto por cima depois de 150 ms). O conteúdo é
    montado inteiro por baixo e aparece de uma vez, num fade — em vez de as seções irem surgindo uma a uma."""

    def __init__(self, page):
        vp = page.viewport()
        super().__init__(vp)
        self.page = page
        self.skel = None
        self._opaque()
        self.setGeometry(vp.rect())
        vp.installEventFilter(self)  # acompanha o tamanho
        self.raise_()
        self.show()

    def _opaque(self):
        # o QSS "QScrollArea > QWidget > QWidget { background: transparent }" casa com a capa e zera isto no polish
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)

    def event(self, e):
        from PySide6.QtCore import QEvent
        r = super().event(e)
        if e.type() in (QEvent.Type.Polish, QEvent.Type.StyleChange, QEvent.Type.Show):
            self._opaque()
        return r

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if ev.type() == QEvent.Type.Resize:
            self.setGeometry(obj.rect())
        return False

    def resizeEvent(self, e):
        self._place_skeleton()

    def show_skeleton(self, kind):
        from .motion import SkeletonView
        self.skel = SkeletonView(kind)
        self.skel.setParent(self)
        self._place_skeleton()
        self.skel.show()
        return self.skel

    def _place_skeleton(self):
        if self.skel is not None:
            m = self.page.lay.contentsMargins()
            self.skel.setGeometry(m.left(), m.top(), max(0, self.width() - m.left() - m.right()),
                                  self.skel.minimumHeight())

    def paintEvent(self, e):
        from PySide6.QtGui import QColor, QPainter
        p = QPainter(self)
        w = self.parentWidget()
        while w is not None and not hasattr(w, "paint_under"):
            w = w.parentWidget()
        if w is not None:
            w.paint_under(p, self, e.rect())
        else:
            p.fillRect(e.rect(), QColor("#1A150E"))
        p.end()

    def finish(self, fade: bool):
        try:
            self.parentWidget().removeEventFilter(self)
        except (RuntimeError, AttributeError):
            pass
        if fade:
            from . import motion
            motion.fade_out_snapshot(self, 240)
        self.hide()
        self.deleteLater()


def _is_wide(item) -> bool:
    th = item.get("thumbnails") or item.get("thumbnail") or []
    t = th[-1] if th and isinstance(th[-1], dict) else {}
    return (t.get("height") or 0) > 0 and (t.get("width") or 0) / t["height"] >= 1.5


class ClampLabel(QLabel):
    """Texto em no máximo N linhas, cortado com "…" pela largura real (refeito ao redimensionar)."""

    def __init__(self, text: str, lines: int = 2):
        super().__init__()
        self.full, self.lines = text, lines
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def _fit(self):
        from PySide6.QtCore import QRect
        self.ensurePolished()
        fm = self.fontMetrics()
        w = max(50, self.width())
        limit = self.lines * fm.lineSpacing() + 2
        flags = int(Qt.TextFlag.TextWordWrap)

        def fits(s):
            return fm.boundingRect(QRect(0, 0, w, 10_000), flags, s).height() <= limit
        if fits(self.full):
            text = self.full
        else:
            lo, hi = 1, len(self.full)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if fits(self.full[:mid].rstrip() + "…"):
                    lo = mid
                else:
                    hi = mid - 1
            text = self.full[:lo].rstrip() + "…"
        if text != self.text():
            self.setText(text)
        self.setFixedHeight(min(limit, fm.boundingRect(QRect(0, 0, w, 10_000), flags, text).height() + 2))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def showEvent(self, e):
        super().showEvent(e)
        self._fit()


class _PodcastLink(ClickLabel):
    """Link que consome o clique: não deixa o quadradinho (que toca o episódio) receber."""

    def __init__(self, text=""):
        super().__init__(text)
        self._plain = text
        self.setTextFormat(Qt.TextFormat.RichText)
        self._show(False)

    def _show(self, hot: bool):
        import html
        from .style import MUTED, TEXT
        self.setText(f'<span style="color:{TEXT if hot else MUTED};'
                     f'text-decoration:{"underline" if hot else "none"}">{html.escape(self._plain)}</span>')

    def enterEvent(self, e):
        self._show(True)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._show(False)
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        e.accept()
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()


class EpisodeTile(QFrame):
    """Quadradinho de episódio: capa pequena + título + podcast • data • duração."""
    clicked = Signal()
    menu = Signal(QPoint)
    podcast_clicked = Signal()
    SIZE = 72

    def __init__(self, title: str, sub: str, thumbs, podcast: str = ""):
        super().__init__()
        self.setObjectName("card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 6, 10, 6)
        lay.setSpacing(10)
        self.img = ImageView(self.SIZE, self.SIZE, radius=10)
        self.img.load(best_thumb(thumbs, images.px(self.SIZE)))
        lay.addWidget(self.img)
        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("cardtitle")
        t.setWordWrap(True)
        t.setToolTip(title)
        t.setMaximumHeight(t.fontMetrics().lineSpacing() * 2 + 2)
        s = QLabel(sub)
        s.setObjectName("cardsub")
        s.setToolTip(sub)
        row = QHBoxLayout()
        row.setSpacing(0)
        if podcast:  # nome do podcast clicável: abre o perfil dele
            pl = _PodcastLink(podcast)
            pl.setObjectName("cardsub")
            pl.setToolTip(f"Ir para o podcast {podcast}")
            pl.clicked.connect(self.podcast_clicked)
            row.addWidget(pl)
        row.addWidget(s)
        row.addStretch(1)
        col.addStretch(1)
        col.addWidget(t)
        col.addLayout(row)
        col.addStretch(1)
        lay.addLayout(col, 1)
        self.setFixedHeight(self.SIZE + 12)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)

    def contextMenuEvent(self, e):
        self.menu.emit(e.globalPos())


class EpisodeGrid(QWidget):
    """Tiles de episódio em colunas: 2 lado a lado; 1 só em janela estreita."""
    GAP = 8

    def __init__(self, tiles: list[QWidget]):
        super().__init__()
        from PySide6.QtWidgets import QGridLayout
        self.tiles = tiles
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(self.GAP)
        self.cols = 0
        self._place(2)

    @staticmethod
    def _cols_for(w: int) -> int:
        return 2 if w >= 700 else 1

    def _place(self, cols: int):
        if cols == self.cols:
            return
        self.cols = cols
        for t in self.tiles:
            self.grid.removeWidget(t)
        for i, t in enumerate(self.tiles):
            self.grid.addWidget(t, i // cols, i % cols)
        for c in range(2):
            self.grid.setColumnStretch(c, 1 if c < cols else 0)
        rows = -(-len(self.tiles) // cols)
        self.setFixedHeight(rows * EpisodeTile.SIZE + rows * 12 + max(0, rows - 1) * self.GAP)

    def resizeEvent(self, e):
        self._place(self._cols_for(self.width()))
        super().resizeEvent(e)


class TwoColumns(QWidget):
    """Duas listas lado a lado; abaixo de MIN_W de largura, uma embaixo da outra (janela estreita)."""
    MIN_W = 880

    def __init__(self, left: QWidget, right: QWidget):
        super().__init__()
        from PySide6.QtWidgets import QBoxLayout
        self.box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(24)
        self.box.addWidget(left, 1, Qt.AlignmentFlag.AlignTop)
        self.box.addWidget(right, 1, Qt.AlignmentFlag.AlignTop)
        self.cols = (left, right)
        self._fit()

    def resizeEvent(self, e):
        from PySide6.QtWidgets import QBoxLayout
        d = QBoxLayout.Direction.LeftToRight if self.width() >= self.MIN_W else QBoxLayout.Direction.TopToBottom
        if self.box.direction() != d:
            self.box.setSpacing(24 if d == QBoxLayout.Direction.LeftToRight else 0)
            self.box.setDirection(d)
            self._fit()
        super().resizeEvent(e)

    def _fit(self):
        """Altura fixa = a das listas (lado a lado: a maior; uma embaixo da outra: a soma) — o layout da página
        não pode espremer (cortava a última linha)."""
        from PySide6.QtWidgets import QBoxLayout
        hs = [w.height() if w.maximumHeight() == w.minimumHeight() else w.sizeHint().height() for w in self.cols]
        if self.box.direction() == QBoxLayout.Direction.LeftToRight:
            self.setFixedHeight(max(hs))
        else:
            self.setFixedHeight(sum(hs) + self.box.spacing())


class BasePage(QScrollArea):
    route: tuple = ()
    skeleton_kind = "shelves"  # formato do esqueleto: "shelves" (prateleiras) ou "list" (cabeçalho + linhas)
    origin = "Fila"  # "Tocando de …" quando a fila vem desta página

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.setWidgetResizable(True)
        self.body = QWidget()
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(32, 24, 32, 32)
        self.lay.setSpacing(14)
        self.lay.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setWidget(self.body)
        from .smooth_scroll import attach
        self.smooth = attach(self)  # roda do mouse suave
        self.status = QLabel("Carregando…")
        self.status.setObjectName("muted")
        self.lay.addWidget(self.status)
        self.track_lists: list[TrackList] = []

    # ---- ciclo de vida ----
    def load(self):
        raise NotImplementedError

    def progressive(self, steps, done=None, first=1):
        """Monta a página aos poucos: os primeiros passos na hora e o resto um por volta do loop de eventos,
        para a tela não congelar enquanto dezenas de cards são criados. Em testes (dispatcher síncrono) monta
        tudo de uma vez. Para sozinha se a página for destruída (navegou para outra)."""
        from PySide6.QtCore import QTimer
        from .. import dispatcher
        steps = list(steps)
        if dispatcher.init().sync:
            for step in steps:
                step()
            if done:
                done()
            return

        def run(i):
            try:
                self.objectName()  # página destruída: RuntimeError
            except RuntimeError:
                return
            if i >= len(steps):
                self._building = False
                self._reveal()
                self.ctx.after_page_built(self)  # destaque da faixa tocando, card tocando etc. nas seções novas
                if done:
                    done()
                return
            steps[i]()
            i += 1
            if getattr(self, "_cover", None) is not None or getattr(self.ctx, "_splash", None) is not None:
                import time  # coberta (capa ou tela de abertura): lotes maiores, menos relayouts — ninguém vê ainda
                t0 = time.perf_counter()
                while i < len(steps) and time.perf_counter() - t0 < 0.12:
                    steps[i]()
                    i += 1
            QTimer.singleShot(0, lambda: run(i))
        self._building = True  # a tela de abertura espera a página ficar completa
        for step in steps[:first]:
            step()
        QTimer.singleShot(0, lambda: run(first))

    def _cache_key(self, fn, args, cache):
        """(chave, nome do dado) para guardar/achar o resultado, ou (None, None) se este pedido não é cacheável."""
        if cache is not None:
            return cache
        owner = getattr(fn, "__self__", None)
        if owner is not None and owner is getattr(self.ctx, "api", object()):
            return (fn.__name__, args), fn.__name__
        return None, None

    def fetch(self, fn, *args, on_ok, cache=None):
        pc = getattr(self.ctx, "page_cache", None)
        key, name = self._cache_key(fn, args, cache) if pc is not None else (None, None)
        if key is not None:
            hit = pc.get(key, name)
            if hit is not None:  # já visitada há pouco: monta na hora, sem esqueleto nem internet
                self._from_cache = True
                ns = getattr(self.ctx, "nav_stats", None)
                if ns is not None:
                    ns.mark_cached(self)
                self._wrap(on_ok)(hit)
                return
            inner = on_ok

            def on_ok(res, inner=inner, key=key, name=name):  # noqa: F811
                pc.put(key, name, res)
                inner(res)

        def err(e):
            self._end_skeleton()
            self.ctx.handle_error(e, quiet=True)
            self.show_error(e)
            failed = getattr(self.ctx, "page_failed", None)
            if failed:
                failed(self)
        self._arm_skeleton()
        self.ctx.run(self, fn, *args, on_ok=self._wrap(on_ok), on_err=err)

    def _wrap(self, fn):
        def inner(res):
            self._stop_skeleton_timer()
            self.status.hide()
            fn(res)
            if not getattr(self, "_building", False):  # montou tudo de uma vez; senão, revela no fim do progressive
                self._reveal()
            self.ctx.after_page_built(self)
        return inner

    def _reveal(self):
        """Conteúdo pronto: a capa some num fade (sem fade se a tela de abertura ainda cobre a janela)."""
        cover = getattr(self, "_cover", None)
        self._cover = self._skel = None
        if cover is not None:
            try:
                cover.finish(fade=getattr(self.ctx, "_splash", None) is None)
            except RuntimeError:
                pass

    # ---- esqueleto de carregamento ----
    def _arm_skeleton(self):
        from PySide6.QtCore import QTimer
        self.status.hide()
        if getattr(self, "_cover", None) is not None:
            return
        self._cover = _Cover(self)  # cobre já (sem esqueleto): resposta rápida não chega a mostrar blocos
        t = QTimer(self, singleShot=True, interval=150)
        t.timeout.connect(self._show_skeleton)
        t.start()
        self._skel_timer = t

    def _show_skeleton(self):
        self._skel_timer = None
        cover = getattr(self, "_cover", None)
        if cover is not None:
            self._skel = cover.show_skeleton(self.skeleton_kind)

    def _stop_skeleton_timer(self):
        t = getattr(self, "_skel_timer", None)
        if t is not None:
            t.stop()
            self._skel_timer = None

    def _end_skeleton(self) -> bool:
        """Erro: tira a capa na hora (a mensagem de erro aparece)."""
        self._stop_skeleton_timer()
        cover = getattr(self, "_cover", None)
        self._cover = self._skel = None
        if cover is None:
            return False
        cover.finish(fade=False)
        return True

    def show_error(self, e):
        self.status.setText(f"Não foi possível carregar: {str(e)[:200]}")
        self.status.setObjectName("error")
        self.status.setStyleSheet("color:#ff8080")
        self.status.show()
        retry = QPushButton("Tentar de novo")
        retry.setFixedWidth(150)
        retry.clicked.connect(lambda: self.ctx.reload())
        self.lay.addWidget(retry)

    # ---- construção ----
    def h1(self, text):
        lb = QLabel(text)
        lb.setObjectName("h1")
        lb.setWordWrap(True)
        self.lay.addWidget(lb)
        return lb

    def section(self, title: str, widget: QWidget, more=None):
        row = QHBoxLayout()
        lb = QLabel(title)
        lb.setObjectName("h2")
        row.addWidget(lb)
        row.addStretch(1)
        if more:
            b = QPushButton("Ver tudo")
            b.clicked.connect(lambda _checked=False: more())  # clicked(bool) não pode virar argumento
            row.addWidget(b)
        self.lay.addSpacing(8)
        self.lay.addLayout(row)
        self.lay.addWidget(widget)

    def card_for(self, item: dict, size=160) -> Card | None:
        kind, _id = item_kind(item)
        if kind == "none":
            return None
        circle = kind == "artist"
        title = item.get("title") or item.get("artist") or item.get("name") or ""
        if kind == "artist" and not item.get("title"):
            arts = artists_of(item)
            title = item.get("artist") or (arts[0]["name"] if arts else title)
        live = bool(item.get("isLive"))
        sub = subtitle_of(item)
        episode = item.get("videoType") == "MUSIC_VIDEO_TYPE_PODCAST_EPISODE" or item.get("resultType") == "episode"
        progress = None
        if episode:  # "Continuar ouvindo": onde parei (do YouTube; sem ele, o progresso salvo aqui)
            ptxt = item.get("progressText") if item.get("progress") else None  # sem progresso o texto é só a duração
            sub = " • ".join(x for x in (ptxt or item.get("date"), item.get("duration")) if x)
            if item.get("newEpisode"):  # lançamento: qual podcast e quando saiu
                pod = ", ".join(a["name"] for a in artists_of(item) if a.get("name"))
                sub = " • ".join(x for x in (pod, item.get("date"), item.get("duration")) if x)
            progress = item.get("progress")
            dur = parse_duration(item.get("duration"))
            local = getattr(self.ctx.ctl, "ep_progress", {}).get(item.get("videoId") or "")
            if progress is None and local and dur:
                progress = int(local / 10 / dur)
            elif progress and dur and not local and progress < 97 and hasattr(self.ctx.ctl, "ep_progress"):
                self.ctx.ctl.ep_progress[item["videoId"]] = int(dur * 1000 * progress / 100)  # retoma de lá
        if live:  # estação ao vivo: "Rádio · Artista" + faixa "AO VIVO" na capa
            sub = " · ".join(x for x in ("Rádio", ", ".join(a["name"] for a in artists_of(item) if a.get("name"))) if x)
        c = Card(title, sub, item.get("thumbnails") or item.get("thumbnail") or [], size, circle,
                 playable=kind in ("track", "album", "playlist", "artist", "podcast"),
                 has_menu=kind in ("track", "album", "playlist", "artist", "podcast"), live=live,  # os tipos que item_menu cobre
                 release=release_kind(item), wide=bool(item.get("wide")) if live else ((episode or kind == "track") and (bool(item.get("wide")) or _is_wide(item))),
                 progress=progress if episode else None,
                 kind=None if live else kind_label(item),
                 count_of=(_id, self.ctx.api) if kind == "album" and _id and hasattr(self.ctx, "api") else None)
        if live and item.get("wide"):
            c.clicked.connect(lambda it=item: self._watch_video(it))  # transmissão em vídeo: abre o vídeo
        else:
            c.clicked.connect(lambda it=item: self.ctx.open_item(it))
            if kind in ("artist", "album", "playlist", "podcast") and _id and hasattr(self.ctx, "prefetch_page"):
                c.dwell.connect(lambda k=kind, i=_id: self.ctx.prefetch_page(k, i))
        c.menu.connect(lambda pos, it=item: self.ctx.item_menu(it, pos))
        c.key = self.ctx.recent_key(_id) if _id else ""
        c.play_clicked.connect(lambda it=item, c=c: self.ctx.ctl.toggle() if c.is_now else self.ctx.play_item(it))
        return c

    def carousel(self, items, size=160) -> QWidget | None:
        from .widgets import VideoMosaic, is_video_row
        if is_video_row(items):  # só vídeos: destaque grande + mosaico (não cards quadrados)
            mo = VideoMosaic(items)
            mo.open_item.connect(self.ctx.open_item)
            mo.watch_item.connect(self._watch_video)
            mo.menu_item.connect(lambda it, pos: self.ctx.item_menu(it, pos))
            return mo
        car = Carousel()
        n = 0
        for it in items or []:
            c = self.card_for(it, size)
            if c:
                car.add(c)
                n += 1
        return car if n else None

    def episode_grid(self, items) -> QWidget | None:
        tiles = []
        for it in items or []:
            if not it.get("videoId"):
                continue
            pod = ", ".join(a["name"] for a in artists_of(it) if a.get("name"))
            pid = next((a["id"] for a in artists_of(it) if str(a.get("id") or "").startswith("MPSP")), None)
            rest = " • ".join(x for x in (it.get("date"), it.get("duration")) if x)
            if pid and pod:
                t = EpisodeTile(it.get("title") or "", (" • " + rest) if rest else "", it.get("thumbnails") or [], pod)
                t.podcast_clicked.connect(lambda pid=pid: self.ctx.navigate("podcast", pid))
            else:
                t = EpisodeTile(it.get("title") or "", " • ".join(x for x in (pod, rest) if x), it.get("thumbnails") or [])
            t.clicked.connect(lambda it=it: self.ctx.open_item(it))
            t.menu.connect(lambda pos, it=it: self.ctx.item_menu(it, pos))
            tiles.append(t)
        return EpisodeGrid(tiles) if tiles else None

    def _watch_video(self, item):
        """"Assistir": toca o vídeo e abre o Tocando agora já no modo Vídeo."""
        self.ctx.play_item(item)
        ctl = self.ctx.ctl
        if hasattr(ctl, "set_video_mode"):
            ctl.set_video_mode(True)
        if not self.ctx.now_playing_visible():
            self.ctx.toggle_now_playing()

    def grid(self, items, size=160) -> QWidget | None:
        w = QWidget()
        fl = FlowLayout(w, 6)
        n = 0
        for it in items or []:
            c = self.card_for(it, size)
            if c:
                fl.addWidget(c)
                n += 1
        return w if n else None

    def track_list(self, tracks: list[Track], mode: str = "list", numbers=False, thumbs=True) -> TrackList:
        """mode 'list': tocar a lista a partir da faixa; 'radio': tocar a faixa + rádio."""
        tl = TrackList(numbers=numbers, thumbs=thumbs, actions=True, rating=self.ctx.logged_in, selectable=True)
        tl.set_tracks(tracks)
        tl.selection_changed.connect(lambda _n, tl=tl: self.ctx.selection_changed(tl))
        tl.action.connect(lambda i, name, pos: self.track_action(tl, i, name, pos))
        if mode == "radio":
            tl.play.connect(lambda i: self.ctx.play_track(tl.tracks[i]))
        else:
            tl.play.connect(lambda i: self.ctx.play_list(tl.tracks, i, origin=self.origin))
        tl.menu.connect(lambda i, pos: self.ctx.track_menu(tl.tracks[i], pos, extra=self.menu_extra(tl, i)))
        tl.hovered.connect(lambda i: 0 <= i < len(tl.tracks) and self.ctx.prefetch(tl.tracks[i]))
        self.track_lists.append(tl)
        return tl

    def track_action(self, tl, row, name, pos):
        """Botões do hover na linha da faixa: curtir, não gostei, mais opções."""
        if not 0 <= row < len(tl.tracks):
            return
        t = tl.tracks[row]
        if name.startswith("link:"):  # nome do artista/álbum no subtítulo
            _, kind, ident = name.split(":", 2)
            self.ctx.navigate(kind, ident)
        elif name == "toggle":  # miniatura da faixa que está tocando
            self.ctx.ctl.toggle()
        elif name == "more":
            self.ctx.track_menu(t, pos, extra=self.menu_extra(tl, row))
        elif name == "like":
            self.ctx.rate(t, "INDIFFERENT" if t.like == "LIKE" else "LIKE")
        elif name == "dislike":
            self.ctx.rate(t, "INDIFFERENT" if t.like == "DISLIKE" else "DISLIKE")

    def menu_extra(self, tl, row) -> list | None:
        """Itens extras do menu de faixa desta página (ex.: remover da playlist)."""
        return None

    def filtered(self, tracks, mode="list", numbers=False, thumbs=True):
        """Lista com filtro/ordenação local. Retorna (barra, lista); adicione as duas ao layout."""
        tl = self.track_list(tracks, mode=mode, numbers=numbers, thumbs=thumbs)
        bar = FilterBar(tl, tracks, numbers)
        bar.changed.connect(lambda: self.ctx.after_page_built(self))
        return bar, tl

    def header(self, title, subtitle_parts, thumbs, buttons, circle=False, extra: QWidget | None = None,
               backdrop=False, size=200, kicker=""):
        row = QHBoxLayout()
        row.setSpacing(26)
        from .widgets import ImageView
        img = ImageView(size, circle=circle)
        holder = HeaderBackdrop() if backdrop else None
        url = best_thumb(thumbs, images.px(size))
        if url:
            img.load(url)
            if holder is not None:
                images.loader().load(url, holder.set_pixmap, owner=holder)
        row.addWidget(img, 0, Qt.AlignmentFlag.AlignBottom if backdrop else Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(6)
        col.addStretch(1)
        if kicker:
            k = QLabel(kicker)
            k.setObjectName("accent")
            k.setStyleSheet("font-weight:700")
            col.addWidget(k)
        t = QLabel(title)
        t.setObjectName("hero" if backdrop and len(title) < 28 else "h1")
        t.setWordWrap(True)
        col.addWidget(t)
        for part in subtitle_parts:
            if isinstance(part, QWidget):
                col.addWidget(part)
            elif part:
                lb = QLabel(part)
                lb.setObjectName("muted")
                lb.setWordWrap(True)
                col.addWidget(lb)
        if extra:
            col.addWidget(extra)
        col.addSpacing(6)
        col.addLayout(self.action_row(buttons))
        row.addLayout(col, 1)
        if holder is not None:
            row.setContentsMargins(24, 24, 24, 22)
            holder.setLayout(row)
            self.lay.addWidget(holder)
        else:
            box = QWidget()  # altura fixa: com pouco conteúdo na página a sobra ia para dentro do cabeçalho
            box.setLayout(row)
            row.setContentsMargins(0, 0, 0, 0)
            box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            self.lay.addWidget(box)

    # ações do cabeçalho em ícones: ▶ e 🔀 grandes; rádio, fila e salvar pequenos; o resto no ⋯
    BIG = {"Tocar": "play", "Tocar o mais recente": "play", "Aleatório": "shuffle"}
    MINI = {"Rádio": "radio", "Adicionar à fila": "queueadd"}

    def action_row(self, buttons) -> QHBoxLayout:
        from .widgets import icon
        from .style import MUTED
        row = QHBoxLayout()
        row.setSpacing(10)
        bigs, minis, texts, overflow = [], [], [], []

        def icon_button(label, name, kind, fn, color):
            b = QPushButton()
            b.setObjectName(kind)
            b.setIcon(icon(name, 24 if kind != "hdmini" else 18, color))
            b.setIconSize(QSize(24, 24) if kind != "hdmini" else QSize(18, 18))
            b.setToolTip(label)
            b.setAccessibleName(label)
            b.clicked.connect(lambda _checked=False, fn=fn: fn())
            return b
        for spec in buttons:
            if isinstance(spec, QPushButton):
                (minis if spec.property("icon_toggle") else texts).append(spec)
                continue
            label, fn = spec
            if label in self.BIG:
                play = self.BIG[label] == "play"
                b = icon_button(label, self.BIG[label], "hdplay" if play else "hdalt", fn,
                                "#1A150E" if play else "#F6EFE3")
                if play:
                    # se esta página é a que está tocando: o botão vira Pausar/Continuar (ver MainWindow._update_now_cards)
                    b.clicked.disconnect()
                    b.clicked.connect(lambda _c=False, fn=fn, b=b: self.ctx.ctl.toggle() if b.property("now") in (
                        "playing", "paused") else (None if b.property("now") == "loading" else fn()))
                    self.hd_play = b
                bigs.append(b)
            elif label in self.MINI:
                minis.append(icon_button(label, self.MINI[label], "hdmini", fn, MUTED))
            else:
                overflow.append((label, fn))
        if overflow:  # Editar, Excluir…: menu "Mais opções"
            def open_menu(_checked=False, items=tuple(overflow)):
                from PySide6.QtWidgets import QMenu
                m = QMenu(self)
                for label, fn in items:
                    m.addAction(label, fn)
                self.ctx.exec_menu(m, more.mapToGlobal(QPoint(0, more.height())))
            more = icon_button("Mais opções", "more", "hdmini", lambda: None, MUTED)
            more.clicked.disconnect()
            more.clicked.connect(open_menu)
            minis.append(more)
        for b in bigs:
            row.addWidget(b)
        if bigs and minis:
            row.addSpacing(8)
        for b in minis + texts:
            row.addWidget(b)
        row.addStretch(1)
        return row

    def artist_links(self, arts: list[dict], prefix: str = "") -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        if prefix:
            p = QLabel(prefix)
            p.setObjectName("muted")
            h.addWidget(p)
        for i, a in enumerate(arts):
            lb = ClickLabel(a["name"] + ("," if i < len(arts) - 1 else "")) if a.get("id") else QLabel(a["name"])
            lb.setStyleSheet("font-weight:600")
            if a.get("id"):
                lb.clicked.connect(lambda aid=a["id"]: self.ctx.navigate(
                    "podcast" if str(aid).startswith("MPSP") else "artist", aid))
            h.addWidget(lb)
        h.addStretch(1)
        return w

    def description(self, text: str, lines: int = 3) -> QWidget | None:
        if not text:
            return None
        lb = QLabel(text)
        lb.setWordWrap(True)
        lb.setObjectName("muted")
        lb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lb.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        collapsed = lb.fontMetrics().lineSpacing() * lines + 2
        lb.setMaximumHeight(collapsed)
        lb.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        lb.setCursor(Qt.CursorShape.PointingHandCursor)
        lb.setToolTip("Clique para expandir/recolher")
        lb.mousePressEvent = lambda e: lb.setMaximumHeight(16777215 if lb.maximumHeight() == collapsed else collapsed)
        return lb


# ======================================================================= peças do redesenho


class HeaderBackdrop(QWidget):
    """Fundo de cabeçalho com a capa desfocada (reduzir a 12 px e ampliar; sem QGraphicsBlurEffect)."""

    def __init__(self):
        super().__init__()
        self._src = None
        self._cache = None
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def set_pixmap(self, pm):
        from . import motion
        self._src = pm
        self._cache = None
        self._alpha = 0.0 if motion.enabled() and motion.on_screen(self) else 1.0
        if self._alpha < 1.0:
            motion.animate(self, self._set_alpha, 0.0, 1.0, 220)
        self.update()

    def _set_alpha(self, v):
        self._alpha = float(v)
        self.update()

    def showEvent(self, e):
        from .theme import theme
        super().showEvent(e)
        if not getattr(self, "_theme_hooked", False):
            theme().displayed_changed.connect(self._on_theme)
            self._theme_hooked = True

    def _on_theme(self, _p):
        self.update()

    def paintEvent(self, e):
        from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath
        from .theme import theme
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 18, 18)
        p.setClipPath(path)
        if self._src is not None and not self._src.isNull():
            if self._cache is None or self._cache.size() != self.size():
                self._cache = images.blurred(self._src, self.width(), self.height())
            p.setOpacity(0.55 * getattr(self, "_alpha", 1.0))
            p.drawPixmap(0, 0, self._cache)
            p.setOpacity(1.0)
        bg = QColor(theme().displayed.bg)
        g = QLinearGradient(0, 0, 0, self.height())
        top = QColor(bg)
        top.setAlphaF(0.25)
        g.setColorAt(0.0, top)
        g.setColorAt(1.0, bg)
        p.fillRect(self.rect(), g)
        p.end()


class Banner(QWidget):
    """Faixa larga do artista: foto recortada ao centro com degradê para o fundo embaixo."""

    def __init__(self, height=300):
        super().__init__()
        self.setFixedHeight(height)
        self._src = None
        self._cache = None

    def set_pixmap(self, pm):
        from . import motion
        self._src = pm
        self._cache = None
        self._alpha = 0.0 if motion.enabled() and motion.on_screen(self) else 1.0
        if self._alpha < 1.0:
            motion.animate(self, self._set_alpha, 0.0, 1.0, 220)
        self.update()

    def _set_alpha(self, v):
        self._alpha = float(v)
        self.update()

    def showEvent(self, e):
        from .theme import theme
        super().showEvent(e)
        if not getattr(self, "_theme_hooked", False):
            theme().displayed_changed.connect(self._on_theme)
            self._theme_hooked = True

    def _on_theme(self, _p):
        self.update()

    def paintEvent(self, e):
        from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath
        from .theme import theme
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 18, 18)
        p.setClipPath(path)
        if self._src is not None and not self._src.isNull():
            if self._cache is None or self._cache.deviceIndependentSize().toSize() != self.size():
                self._cache = images.cover(self._src, self.width(), self.height())
            p.setOpacity(getattr(self, "_alpha", 1.0))
            p.drawPixmap(0, 0, self._cache)
            p.setOpacity(1.0)
        else:
            p.fillRect(self.rect(), QColor(255, 255, 255, 14))
        bg = QColor(theme().displayed.bg)
        clear = QColor(bg)
        clear.setAlphaF(0.12)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0.0, clear)
        g.setColorAt(0.35, clear)
        g.setColorAt(1.0, bg)
        p.fillRect(self.rect(), g)
        p.end()


class RankList(QWidget):
    """Lista numerada em duas colunas; tocar usa a lista inteira na ordem."""

    def __init__(self, page, tracks, origin="Em alta"):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(22)
        half = (len(tracks) + 1) // 2
        self.tracks = list(tracks)
        self.columns = []
        for start, part in ((0, tracks[:half]), (half, tracks[half:])):
            tl = TrackList(numbers=True, actions=True, rating=page.ctx.logged_in, selectable=True)
            tl.selection_changed.connect(lambda _n, tl=tl: page.ctx.selection_changed(tl))
            tl.model_.start = start
            tl.set_tracks(part)
            tl.action.connect(lambda i, name, pos, t=tl: page.track_action(t, i, name, pos))
            tl.play.connect(lambda i, st=start: page.ctx.play_list(self.tracks, st + i, origin=origin))
            tl.menu.connect(lambda i, pos, t=tl: page.ctx.track_menu(t.tracks[i], pos))
            tl.hovered.connect(lambda i, t=tl: 0 <= i < len(t.tracks) and page.ctx.prefetch(t.tracks[i]))
            page.track_lists.append(tl)
            self.columns.append(tl)
            h.addWidget(tl, 1)


# ======================================================================= páginas


def is_track_section(contents) -> bool:
    items = [c for c in contents or [] if isinstance(c, dict)]
    return bool(items) and all(c.get("videoId") for c in items) and any(c.get("album") for c in items)


def greeting(name=None, hour=None) -> str:
    import datetime as _dt
    h = _dt.datetime.now().hour if hour is None else hour
    base = "Bom dia" if 5 <= h < 12 else ("Boa tarde" if 12 <= h < 18 else "Boa noite")
    return f"{base}, {name}" if name else base


HOME_SECTIONS = 40  # tudo o que o YouTube Music mostra no Início (hoje ~14 seções; o limite só evita excesso)


class HomePage(BasePage):
    def load(self):
        self.title = self.h1(greeting(getattr(self.ctx, "user_name", None)))
        ctl, api = self.ctx.ctl, self.ctx.api
        meta0 = getattr(ctl, "ep_meta", {})

        def bad(v):  # sem dados, ou com autor de canal (UC…) em vez do podcast (MPSP…): link do artista quebrava
            arts = (meta0.get(v) or {}).get("a") or []
            return v not in meta0 or not any(str(a.get("id") or "").startswith("MPSP") for a in arts)
        missing = [v for v in reversed(list(getattr(ctl, "ep_progress", {}))) if bad(v)][:30]
        cur = ctl.current.track if getattr(ctl, "current", None) else None
        if cur is not None and cur.is_episode and not any(str(a.get("id") or "").startswith("MPSP") for a in cur.artists or [])                 and cur.video_id not in missing:
            missing.insert(0, cur.video_id)  # o que está tocando agora também

        def load():  # na thread: Início + dados dos episódios começados antes de existir ep_meta
            meta = {}
            for vid in missing:
                try:  # get_episode: título, duração, capa e o autor com o id do PODCAST
                    m = api.episode_meta(vid)
                    if m:
                        meta[vid] = m
                except Exception:  # noqa: BLE001 - sem rede/erro: tenta na próxima abertura
                    pass
            fresh = []
            if self.ctx.logged_in and hasattr(api, "new_episodes"):
                try:  # lançamentos dos podcasts salvos; se falhar, o Início abre sem essa seção
                    fresh = api.new_episodes()
                except Exception:  # noqa: BLE001
                    fresh = []
            return api.home(HOME_SECTIONS), meta, fresh

        def done(res):
            home, meta, fresh = res
            if hasattr(ctl, "update_episode_meta"):
                fixed = ctl.update_episode_meta(meta)
                cur = ctl.current.track if getattr(ctl, "current", None) else None
                if cur is not None and cur.video_id in fixed:  # o link do podcast na barra passa a abrir certo
                    for w in (getattr(getattr(self.ctx, "bar", None), "artist", None),
                              getattr(getattr(self.ctx, "now_playing", None), "sub", None)):
                        if w is not None:
                            w.set_track(cur)
            self.build(home, fresh)
        self.fetch(load, on_ok=done, cache=(("home", bool(self.ctx.logged_in), HOME_SECTIONS), "home"))

    def set_name(self, name):
        self.title.setText(greeting(name))

    def _started(self, it) -> bool:
        """Episódio que eu de fato comecei (progresso do YouTube ou salvo aqui) e não terminei."""
        if (it.get("videoId") or "") in getattr(self.ctx.ctl, "ep_ignored", ()):
            return False
        p = it.get("progress") or 0
        local = getattr(self.ctx.ctl, "ep_progress", {}).get(it.get("videoId") or "")
        return (0 < p < 98) or bool(local)

    def _merge_local_episodes(self, sections):
        """Junta os episódios começados AQUI no "Continuar ouvindo" (o YouTube só sabe dos que ouvi lá);
        sem a seção do YouTube, cria uma logo depois da primeira."""
        fn = getattr(self.ctx.ctl, "started_episodes", None)
        local = fn() if fn else []
        if not local:
            return sections
        sections = list(sections or [])

        def is_eps(sec):
            c = [x for x in sec.get("contents") or [] if isinstance(x, dict)]
            return bool(c) and all(x.get("videoType") == "MUSIC_VIDEO_TYPE_PODCAST_EPISODE" for x in c)
        idx = next((i for i, s in enumerate(sections) if is_eps(s)), None)
        if idx is None:
            sections.insert(min(1, len(sections)), {"title": "Continuar ouvindo", "contents": local})
            return sections
        sec = dict(sections[idx])
        mine = {x["videoId"] for x in local}
        sec["contents"] = local + [x for x in sec.get("contents") or [] if isinstance(x, dict) and x.get("videoId") not in mine]
        sections[idx] = sec
        return sections

    NEW_EPISODES = 16

    def _unheard(self, fresh):
        """Lançamentos que ainda não ouvi: sem progresso (aqui ou no YouTube) e não marcados como ouvidos."""
        ctl = self.ctx.ctl
        seen = set(getattr(ctl, "ep_progress", {})) | set(getattr(ctl, "ep_done", ()))
        out = [dict(e) for e in fresh or [] if isinstance(e, dict) and e.get("videoId") and e["videoId"] not in seen
               and not e.get("progress")]
        return out[:self.NEW_EPISODES]

    def build(self, sections, fresh=None):
        sections = self._merge_local_episodes(sections)
        new = self._unheard(fresh)
        if new:  # logo depois do "Continuar ouvindo" (ou da primeira seção, sem ele)
            at = next((i + 1 for i, s in enumerate(sections) if (s.get("title") or "") == "Continuar ouvindo"),
                      min(1, len(sections)))
            sections = list(sections)
            sections.insert(at, {"title": "Novos episódios", "contents": new, "new_episodes": True})

        def step(sec):
            contents = sec.get("contents") or []
            eps = [c for c in contents if isinstance(c, dict)
                   and c.get("videoType") == "MUSIC_VIDEO_TYPE_PODCAST_EPISODE"]
            if sec.get("new_episodes"):
                grid = self.episode_grid(contents)
                if grid:
                    self.section(sec["title"], grid, more=lambda: self.ctx.navigate("playlist", "VLRDPN"))
                return
            if contents and len(eps) == len(contents):  # "Continuar ouvindo": só o que comecei e não terminei
                contents = [dict(c, continuing=True) for c in eps if self._started(c)]
                if not contents:
                    return
            title = sec.get("title") or ""
            if is_track_section(contents):
                tr = tracks_from(contents[:12])
                if len(tr) >= 6:  # duas colunas: a seção não fica tão alta
                    half = (len(tr) + 1) // 2
                    self.section(title, TwoColumns(self.track_list(tr[:half], mode="radio"),
                                                   self.track_list(tr[half:], mode="radio")))
                else:
                    self.section(title, self.track_list(tr, mode="radio"))
            else:
                car = self.carousel(contents)
                if car:
                    self.section(title, car)
        self.progressive([lambda s=sec: step(s) for sec in sections or []])
        if not sections:
            self.status.setText("Nada por aqui.")
            self.status.show()


class ExplorePage(BasePage):
    def load(self):
        self.h1("Explorar")
        self.fetch(self.ctx.api.explore, on_ok=self.build)

    def build(self, ex):
        ex = ex or {}
        moods = ex.get("moods_and_genres") or []
        if moods:
            w = QWidget()
            fl = FlowLayout(w, 8)
            for m in moods[:14]:
                b = QPushButton(m.get("title", ""))
                b.setObjectName("chip")
                b.clicked.connect(lambda _=False, m=m: self.ctx.navigate("mood", m.get("params"), title=m.get("title")))
                fl.addWidget(b)
            more = QPushButton("Todos os humores e gêneros")
            more.setObjectName("ghost")
            more.clicked.connect(lambda: self.ctx.navigate("moods"))
            fl.addWidget(more)
            self.lay.addWidget(w)
        def new_releases():
            nr = self.carousel(ex.get("new_releases"))
            if nr:
                self.section("Novos álbuns e singles", nr)

        def trending():
            t = (ex.get("trending") or {})
            tr = tracks_from(t.get("items"))
            if tr:
                pid = t.get("playlist")
                self.section("Em alta", RankList(self, tr[:10]),
                             more=(lambda: self.ctx.navigate("playlist", pid)) if pid else None)

        def episodes():
            ep = tracks_from(ex.get("top_episodes"))
            if ep:
                self.section("Principais episódios de podcast", self.track_list(ep[:10], mode="list"))

        def videos():
            nv = self.carousel(ex.get("new_videos"))
            if nv:
                self.section("Novos videoclipes", nv)
        # as paradas só são pedidas depois: as seções delas entram sempre depois destas
        self.progressive([new_releases, trending, episodes, videos],
                         done=lambda: self.fetch(self.ctx.api.charts, self.ctx.api.location, on_ok=self.build_charts))

    def build_charts(self, ch):
        ch = ch or {}
        country = ((ch.get("countries") or {}).get("selected") or {}).get("text") or ""
        def artists():
            arts = self.carousel(ch.get("artists"), 140)
            if arts:
                self.section(f"Paradas {country}: principais artistas", arts)

        def chart(key, label):
            car = self.carousel(ch.get(key))
            if car:
                self.section(label, car)
        self.progressive([artists] + [lambda k=k, lb=lb: chart(k, lb) for k, lb in (
            ("videos", "Paradas: vídeos"), ("daily", "Paradas: diárias"), ("weekly", "Paradas: semanais"),
            ("genres", "Paradas por gênero"))])


class MoodsPage(BasePage):
    def load(self):
        self.h1("Humores e gêneros")
        self.fetch(self.ctx.api.mood_categories, on_ok=self.build)

    def build(self, cats):
        for cat, items in (cats or {}).items():
            w = QWidget()
            fl = FlowLayout(w, 8)
            for m in items:
                b = QPushButton(m.get("title", ""))
                b.clicked.connect(lambda _=False, m=m: self.ctx.navigate("mood", m.get("params"), title=m.get("title")))
                fl.addWidget(b)
            self.section(cat, w)


class MoodPage(BasePage):
    def __init__(self, ctx, params, title=""):
        super().__init__(ctx)
        self.params, self.title = params, title or "Playlists"

    def load(self):
        self.h1(self.title)
        self.fetch(self.ctx.api.mood_playlists, self.params, on_ok=self.build)

    def build(self, items):
        g = self.grid(items)
        if g:
            self.lay.addWidget(g)
        else:
            self.status.setText("Nenhuma playlist.")
            self.status.show()


class SearchPage(BasePage):
    def __init__(self, ctx, query, filter=None):
        super().__init__(ctx)
        self.query, self.filter = query, filter

    def load(self):
        self.h1(f"Resultados para “{self.query}”")
        chips = QWidget()
        fl = FlowLayout(chips, 6)
        for f, label in SEARCH_FILTERS:
            b = QPushButton(label)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setChecked(f == self.filter)
            b.clicked.connect(lambda _=False, f=f: self.ctx.navigate("search", self.query, filter=f, replace=True))
            fl.addWidget(b)
        self.lay.addWidget(chips)
        self.fetch(self.ctx.api.search, self.query, self.filter, 40 if self.filter else 20, on_ok=self.build)

    def build(self, results):
        results = results or []
        if not results:
            self.status.setText("Nenhum resultado.")
            self.status.show()
            return
        if self.filter:
            if self.filter in ("songs", "videos", "episodes"):
                self.lay.addWidget(self.track_list(tracks_from(results), mode="radio"))
            else:
                g = self.grid(results, 150)
                if g:
                    self.lay.addWidget(g)
            return
        # "Tudo": resultado principal + grupos por tipo, na ordem em que aparecem
        top = [r for r in results if r.get("category") in ("Top result", "Melhor resultado")]
        songs = [r for r in results if r.get("resultType") == "song" and r not in top]
        first_songs = songs[:4]
        if top:
            self.lay.addLayout(self._top_row(top[0], first_songs))
        groups: dict[str, list] = {}
        for r in results:
            if r in top or (top and r in first_songs):  # as 4 do lado do destaque não se repetem abaixo
                continue
            groups.setdefault(r.get("resultType") or "", []).append(r)
        filt = {"song": "songs", "video": "videos", "album": "albums", "artist": "artists", "playlist": "playlists",
                "podcast": "podcasts", "episode": "episodes"}
        for rt, items in groups.items():
            label = RESULT_SECTIONS.get(rt)
            if not label:
                continue
            more = (lambda f=filt[rt]: self.ctx.navigate("search", self.query, filter=f, replace=True))
            if rt in ("song", "video", "episode"):
                self.section(label, self.track_list(tracks_from(items), mode="radio"), more=more)
            else:
                car = self.carousel(items, 150)
                if car:
                    self.section(label, car, more=more)


    @staticmethod
    def _top_meta(t, kind) -> list[str]:
        """Linhas de detalhe do "Melhor resultado" (já sem o tipo, que vai em destaque acima do nome)."""
        def txt(key):
            v = t.get(key)
            return v if isinstance(v, str) and v else None
        if kind == "artist":
            return [f"{t['subscribers']} ouvintes mensais"] if t.get("subscribers") else []
        who = artists_text(t) or txt("author")
        if kind == "album":
            extra = [x for x in (who, txt("year")) if x]
            return [" • ".join(extra)] if extra else []
        if kind == "playlist":
            n = txt("itemCount")
            return [" • ".join(x for x in (who, f"{n} itens" if n else None) if x)] if (who or n) else []
        if kind == "track":
            alb = (t.get("album") or {}).get("name") if isinstance(t.get("album"), dict) else None
            first = " • ".join(x for x in (who, alb) if x)
            return [x for x in (first, txt("duration")) if x]
        return [subtitle_of(t)] if subtitle_of(t) else []

    def _top_row(self, t, songs):
        row = QHBoxLayout()
        row.setSpacing(24)
        left = QVBoxLayout()
        h = QLabel("Melhor resultado")
        h.setObjectName("h2")
        left.addWidget(h)
        kind, _id = item_kind(t)
        is_artist = kind == "artist"
        name = t.get("title") or (artists_of(t)[0]["name"] if artists_of(t) else "")
        card = TopCard()
        card.setObjectName("topcard")
        card.setFixedWidth(430)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setToolTip("Abrir")
        card.clicked.connect(lambda: self.ctx.open_item(t))
        if kind in ("artist", "album", "playlist", "podcast") and _id and hasattr(self.ctx, "prefetch_page"):
            card.dwell.connect(lambda: self.ctx.prefetch_page(kind, _id))
        cv = QHBoxLayout(card)
        cv.setContentsMargins(18, 18, 18, 18)
        cv.setSpacing(18)
        img = QLabel()
        img.setFixedSize(132, 132)
        img.setPixmap(placeholder(132, is_artist))
        url = best_thumb(t.get("thumbnails") or [], images.px(132))
        if url:
            images.loader().load(url, lambda pm: img.setPixmap(images.fit(pm, 132, 14, is_artist)), owner=img)
        cv.addWidget(img, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(3)
        tag = QLabel((kind_label(t) or "").upper())
        tag.setStyleSheet("color:#F0CF9C; font-size:8pt; font-weight:800; letter-spacing:1px; background:transparent;")
        col.addWidget(tag)
        n = QLabel(name)
        n.setStyleSheet("font-size:17pt; font-weight:800; background:transparent;")
        n.setWordWrap(True)
        col.addWidget(n)
        for line in self._top_meta(t, kind):
            m = QLabel(line)
            m.setObjectName("muted")
            m.setWordWrap(True)
            col.addWidget(m)
        col.addStretch(1)
        acts = QHBoxLayout()
        acts.setSpacing(8)
        ctx = self.ctx
        title = t.get("title") or name
        if is_artist:
            play = ("Rádio", lambda: ctx.artist_radio(_id, name))
            shuffle = ("Aleatório", lambda: ctx._with_artist(_id, lambda a: a.get("shuffleId") and ctx.play_watch(
                a["shuffleId"], origin=f"Aleatório · {name}")))
        elif kind in ("album", "playlist"):
            play = ("Tocar", lambda: ctx._with_tracks(kind, _id, lambda tr: ctx.play_list(
                tr, 0, False, origin=f"{kind_label(t)} · {title}", route=(kind, _id))))
            shuffle = ("Aleatório", lambda: ctx._with_tracks(kind, _id, lambda tr: ctx.play_list(
                tr, 0, True, origin=f"{kind_label(t)} · {title}", route=(kind, _id))))
        else:
            play = ("Tocar", lambda: ctx.open_item(t))
            shuffle = None
        for (label, fn), obj in [(x, o) for x, o in ((play, "primary"), (shuffle, "ghost")) if x]:
            b = QPushButton(label)
            b.setObjectName(obj)
            b.clicked.connect(lambda _=False, fn=fn: fn())
            acts.addWidget(b)
        if kind in ("track", "album", "playlist", "artist", "podcast"):
            more = QPushButton()
            more.setObjectName("ghost")
            more.setIcon(icon("more", 18))
            more.setToolTip("Mais opções")
            more.setFixedWidth(40)
            more.clicked.connect(lambda: ctx.item_menu(t, more.mapToGlobal(more.rect().bottomLeft())))
            acts.addWidget(more)
        acts.addStretch(1)
        col.addSpacing(4)
        col.addLayout(acts)
        cv.addLayout(col, 1)
        self.top_card = card
        left.addWidget(card)
        left.addStretch(1)
        row.addLayout(left)
        if songs:
            right = QVBoxLayout()
            h2 = QLabel("Músicas")
            h2.setObjectName("h2")
            right.addWidget(h2)
            right.addWidget(self.track_list(tracks_from(songs), mode="radio"))
            right.addStretch(1)
            row.addLayout(right, 1)
        return row


class TopCard(QFrame):
    """Cartão do "Melhor resultado": clicável como um todo, realça com o mouse e avisa quando o mouse para nele."""
    clicked = Signal()
    dwell = Signal()

    def __init__(self):
        super().__init__()
        self._hover = False
        self._t = QTimer(self, singleShot=True, interval=300)
        self._t.timeout.connect(self.dwell)

    def enterEvent(self, e):
        self._hover = True
        self._t.start()
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self._t.stop()
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._hover:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(240, 207, 156, 22))
            p.drawRoundedRect(self.rect(), 16, 16)
            p.end()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class ArtistPage(BasePage):
    skeleton_kind = "list"
    def __init__(self, ctx, browse_id):
        super().__init__(ctx)
        self.browse_id = browse_id

    def load(self):
        self.fetch(self.ctx.api.artist, self.browse_id, on_ok=self.build)

    def build(self, a):
        a = a or {}
        buttons = []
        if a.get("shuffleId"):
            buttons.append(("Aleatório", lambda: self.ctx.play_watch(a["shuffleId"], origin=f"Aleatório · {a.get('name', '')}")))
        if a.get("radioId"):
            buttons.append(("Rádio", lambda: self.ctx.play_watch(a["radioId"], origin=f"Rádio · {a.get('name', '')}")))
        if self.ctx.logged_in and a.get("channelId"):
            buttons.append(self.ctx.toggle_button(
                "Inscrever-se", "Inscrito ✓", bool(a.get("subscribed")),
                lambda on, cid=a["channelId"]: self.ctx.api.subscribe(cid, on),
                on_done=lambda _on: self.ctx.library_changed("artists")))
        self.origin = f"Artista · {a.get('name') or ''}"
        subs = " · ".join(x for x in (a.get("monthlyListeners"), f"{a['subscribers']} inscritos" if a.get("subscribers") else None) if x)
        self._banner(a, subs, buttons)
        songs = a.get("songs") or {}
        tr = tracks_from(songs.get("results"))
        if tr:
            sb = songs.get("browseId")
            self.section("Top músicas", self.track_list(tr, mode="list"),
                         more=(lambda: self.ctx.navigate("playlist", sb)) if sb else None)
        def shelf(key, label):
            block = a.get(key) or {}
            items = block.get("results") if isinstance(block, dict) else block
            car = self.carousel(items, 140 if key == "related" else 160)
            if not car:
                return
            more = None
            if key in ("albums", "singles") and block.get("params") and block.get("browseId"):
                more = (lambda b=block, lbl=label: self.ctx.navigate(
                    "artist_albums", b["browseId"], params=b["params"], title=f"{a.get('name', '')}: {lbl}"))
            elif key == "videos" and block.get("browseId"):
                more = (lambda b=block: self.ctx.navigate("playlist", b["browseId"]))
            self.section(label, car, more=more)

        def about():
            ab = self.description(a.get("description") or "", lines=5)
            if ab:
                self.section("Sobre", ab)
        def extra(sec):  # "Incluído em" / "Playlists de <artista>" (títulos do próprio YouTube Music)
            car = self.carousel(sec.get("contents"), 160)
            if car:
                self.section(sec.get("title") or "Playlists", car)
        extras = [lambda s=s: extra(s) for s in a.get("extra") or []]
        keys = [("albums", "Álbuns"), ("singles", "Singles e EPs"), ("videos", "Vídeos")]
        tail = ([] if extras else [("playlists", "Playlists")]) + [("related", "Os fãs também curtem")]
        self.progressive([lambda k=k, lb=lb: shelf(k, lb) for k, lb in keys] + extras
                         + [lambda k=k, lb=lb: shelf(k, lb) for k, lb in tail] + [about], first=0)

    def _banner(self, a, subs, buttons):
        from ..models import banner_url
        bn = Banner(300)
        v = QVBoxLayout(bn)
        v.setContentsMargins(28, 24, 28, 22)
        v.addStretch(1)
        n = QLabel(a.get("name") or "")
        n.setObjectName("hero")
        n.setStyleSheet("font-size:44pt; font-weight:800;")
        v.addWidget(n)
        if subs:
            sl = QLabel(subs)
            sl.setStyleSheet("color:#E6DCCB")
            v.addWidget(sl)
        v.addSpacing(8)
        v.addLayout(self.action_row(buttons))
        url = banner_url(a.get("thumbnails") or [], 1000, 300)
        if url:
            images.loader().load(url, bn.set_pixmap, owner=bn, max_dim=1000)
        self.banner = bn
        self.lay.addWidget(bn)


class ArtistAlbumsPage(BasePage):
    skeleton_kind = "list"
    def __init__(self, ctx, browse_id, params, title=""):
        super().__init__(ctx)
        self.browse_id, self.params, self.title = browse_id, params, title

    def load(self):
        self.h1(self.title or "Álbuns")
        self.fetch(self.ctx.api.artist_albums, self.browse_id, self.params, on_ok=self.build)

    def build(self, items):
        g = self.grid(items)
        if g:
            self.lay.addWidget(g)


class AlbumPage(BasePage):
    skeleton_kind = "list"
    def __init__(self, ctx, browse_id):
        super().__init__(ctx)
        self.browse_id = browse_id

    def load(self):
        self.fetch(self.ctx.api.album, self.browse_id, on_ok=self.build)

    def build(self, al):
        al = al or {}
        album_ref = {"name": al.get("title") or "", "id": self.browse_id}
        tr = tracks_from(al.get("tracks"), album=album_ref, album_thumbs=al.get("thumbnails"))
        info = " • ".join(x for x in (al.get("type"), al.get("year")) if x)
        count = " • ".join(x for x in (f"{al.get('trackCount')} músicas" if al.get("trackCount") else None,
                                       al.get("duration")) if x)
        pid = al.get("audioPlaylistId")
        self.origin = f"Álbum · {al.get('title') or ''}"
        o = self.origin
        bar, tl = self.filtered(tr, numbers=True, thumbs=False) if tr else (None, None)
        vis = (lambda: bar.visible()) if bar else (lambda: tr)
        buttons = [("Tocar", lambda: self.ctx.play_list(vis(), 0, False, origin=o)),
                   ("Aleatório", lambda: self.ctx.play_list(vis(), 0, shuffle=True, origin=o))]
        if pid:
            buttons.append(("Rádio", lambda: self.ctx.play_watch(pid, radio=True, origin=f"Rádio · {al.get('title') or ''}")))
        buttons.append(("Adicionar à fila", lambda: self.ctx.add_to_queue(vis())))
        if self.ctx.logged_in and pid:
            save = self.ctx.toggle_button(
                "Salvar na biblioteca", "Na biblioteca ✓", False,
                lambda on: self.ctx.api.rate_playlist(pid, "LIKE" if on else "INDIFFERENT"), icons=("save", "saved"))
            self.ctx.sync_toggle(save, self.ctx.api.in_library, "album", self.browse_id)
            buttons.append(save)
        self.header(al.get("title") or "", [self.artist_links(artists_of(al)), count],
                    al.get("thumbnails") or [], buttons, backdrop=True, size=220, kicker=info.replace(" • ", " · "))
        if bar:
            self.lay.addWidget(bar)
            self.lay.addWidget(tl)
        car = self.carousel(al.get("related_recommendations") or al.get("other_versions"))
        if car:
            self.section("Você também pode gostar", car)
        about = self.description(al.get("description") or "", lines=4)
        if about:
            self.section("Sobre o álbum", about)


class PlaylistPage(BasePage):
    skeleton_kind = "list"
    def __init__(self, ctx, playlist_id, full=False):
        super().__init__(ctx)
        self.playlist_id, self.full = playlist_id, full

    def load(self):
        self.fetch(self.ctx.api.playlist, self.playlist_id, None if self.full else 200, on_ok=self.build)

    def build(self, pl):
        pl = pl or {}
        tr = tracks_from(pl.get("tracks"))
        author = pl.get("author")
        author_w = self.artist_links([author] if isinstance(author, dict) and author.get("name") else [])
        total = pl.get("trackCount")
        count = " • ".join(x for x in (f"{total} faixas" if total else None, pl.get("duration"),
                                       pl.get("privacy") and {"PUBLIC": "Pública", "PRIVATE": "Particular",
                                                              "UNLISTED": "Não listada"}.get(pl["privacy"])) if x)
        raw_id = (pl.get("id") or self.playlist_id)
        raw_id = raw_id[2:] if raw_id.startswith("VL") else raw_id
        self.origin = f"Playlist · {pl.get('title') or ''}"
        o = self.origin
        bar, tl = self.filtered(tr) if tr else (None, None)
        vis = (lambda: bar.visible()) if bar else (lambda: tr)
        buttons = [("Tocar", lambda: self.ctx.play_list(vis(), 0, False, origin=o)),
                   ("Aleatório", lambda: self.ctx.play_list(vis(), 0, shuffle=True, origin=o)),
                   ("Rádio", lambda: self.ctx.play_watch(raw_id, radio=True, origin=f"Rádio · {pl.get('title') or ''}")),
                   ("Adicionar à fila", lambda: self.ctx.add_to_queue(vis()))]
        self.raw_id = raw_id
        self.owned = bool(pl.get("owned")) and self.ctx.logged_in
        if self.owned:
            buttons.append(("Editar", lambda: self.ctx.edit_playlist_dialog(
                raw_id, pl.get("title") or "", pl.get("description") or "", pl.get("privacy") or "PRIVATE",
                best_thumb(pl.get("thumbnails") or [], images.px(160)))))
            buttons.append(("Excluir", lambda: self.ctx.delete_playlist(raw_id, pl.get("title") or "")))
        elif self.ctx.logged_in and raw_id not in ("LM", "SE"):
            save = self.ctx.toggle_button(
                "Salvar na biblioteca", "Na biblioteca ✓", False,
                lambda on: self.ctx.api.rate_playlist(raw_id, "LIKE" if on else "INDIFFERENT"),
                on_done=lambda _on: self.ctx.library_changed("playlists"), icons=("save", "saved"))
            self.ctx.sync_toggle(save, self.ctx.api.in_library, "playlist", raw_id)
            buttons.append(save)
        kind = "Sua playlist" if self.owned else "Playlist"
        self.header(pl.get("title") or "", [author_w, count, self.description(pl.get("description") or "", lines=2)],
                    pl.get("thumbnails") or [], buttons, backdrop=True, size=200, kicker=kind)
        if bar:
            self.lay.addWidget(bar)
            self.lay.addWidget(tl)
        else:
            self.status.setText("Playlist vazia.")
            self.status.show()
        if not self.full and isinstance(total, int) and total > len(pl.get("tracks") or []):
            b = QPushButton(f"Carregar todas as {total} faixas")
            b.clicked.connect(lambda: self.ctx.navigate("playlist", self.playlist_id, full=True, replace=True))
            self.lay.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
        car = self.carousel(pl.get("related"))
        if car:
            self.section("Relacionadas", car)

    def menu_extra(self, tl, row):
        t = tl.tracks[row]
        if not (getattr(self, "owned", False) or getattr(self, "raw_id", "") == "SE") or not t.set_video_id:
            return None
        return [("Remover desta playlist", lambda: self.ctx.remove_from_playlist(self.raw_id, tl, row))]


class PodcastPage(BasePage):
    skeleton_kind = "list"
    def __init__(self, ctx, browse_id):
        super().__init__(ctx)
        self.browse_id = browse_id

    def load(self):
        self.fetch(self.ctx.api.podcast, self.browse_id, on_ok=self.build)

    def build(self, pod):
        pod = pod or {}
        eps = episode_tracks(pod, self.browse_id)
        self.origin = f"Podcast · {pod.get('title') or ''}"
        self.header(pod.get("title") or "", [self.artist_links(artists_of(pod)), self._short_description(pod)],
                    pod.get("thumbnails") or [], [("Tocar o mais recente", lambda: self.ctx.play_list(eps, 0, origin=self.origin))]
                    + self._library_buttons(pod), size=130, kicker="Podcast")
        ctl = self.ctx.ctl
        # o ouvido mais recentemente (ordem de inserção do ep_progress), não o primeiro da lista
        recent = [v for v in reversed(list(ctl.ep_progress))]
        by_id = {t.video_id: t for t in eps}
        cont = next((by_id[v] for v in recent if v in by_id and ctl.resume_position(by_id[v]) > 0), None)
        if cont is not None:
            self.lay.addWidget(self._continue_card(cont, eps))
        if eps:
            tl = self.track_list(eps, mode="list")
            tl.model_.episode_fn = self._ep_state
            tl.set_tracks(eps)  # recalcula a altura com a linha de episódio
            self._eps, self._ep_list = eps, tl
            self._ep_filter, self._ep_old_first = None, False
            self.section("Todos os episódios" if cont is not None else "Episódios", tl)
            self.lay.insertWidget(self.lay.indexOf(tl), self._filter_chips())
            from PySide6.QtWidgets import QLineEdit
            self.ep_search = QLineEdit()  # "Procurar no podcast" (menu ⋮)
            self.ep_search.setPlaceholderText("Procurar neste podcast…")
            self.ep_search.setClearButtonEnabled(True)
            self.ep_search.textChanged.connect(self._filter_eps)
            self.ep_search.hide()
            self.lay.insertWidget(self.lay.indexOf(tl), self.ep_search)
        about = self.description(pod.get("description") or "", lines=4)
        if about:
            self.section("Sobre", about)

    def _short_description(self, pod):
        """Descrição logo abaixo do nome (até 2 linhas, com "…"); a completa continua em "Sobre"."""
        text = " ".join((pod.get("description") or "").split())
        if not text:
            return None
        lb = ClampLabel(text, lines=2)
        lb.setObjectName("muted")
        lb.setMaximumWidth(720)
        lb.setToolTip(text[:600])
        return lb

    def _library_buttons(self, pod) -> list:
        """Salvar/Salvo, compartilhar e ⋮ (como no YouTube Music). Só com conta."""
        from PySide6.QtCore import QSize
        from .widgets import icon
        pid = self.browse_id[4:] if self.browse_id.startswith("MPSP") else self.browse_id
        url = f"https://music.youtube.com/playlist?list={pid}"
        out = []
        if self.ctx.logged_in and pid:
            save = self.ctx.toggle_button(
                "Salvar", "Salvo", bool(pod.get("saved")),
                lambda on: self.ctx.api.rate_playlist(pid, "LIKE" if on else "INDIFFERENT"),
                on_done=lambda on: (self.ctx.library_changed("podcasts"),
                                    self.ctx.toast("Salvo na biblioteca" if on else "Removido da biblioteca")))
            save.setIconSize(QSize(18, 18))

            def mark(on, b=save):
                b.setIcon(icon("saved", 18, "#2C2315") if on else icon("save", 18))  # ligado: pílula clara, ícone escuro
            save.toggled.connect(mark)
            mark(save.isChecked())
            self.b_save = save
            out.append(save)
        share = QPushButton()
        share.setObjectName("hdmini")
        share.setIcon(icon("share", 18))
        share.setIconSize(QSize(18, 18))
        share.setToolTip("Compartilhar (copiar link)")
        share.clicked.connect(lambda: self.ctx.copy_link(url))
        out.append(share)
        more = QPushButton()
        more.setObjectName("hdmini")
        more.setIcon(icon("more", 18))
        more.setIconSize(QSize(18, 18))
        more.setToolTip("Mais opções")
        more.clicked.connect(lambda: self._more_menu(more, url))
        out.append(more)
        return out

    def _more_menu(self, btn, url):
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        if getattr(self, "ep_search", None) is not None:
            m.addAction("Procurar no podcast", self._show_search)
        save = getattr(self, "b_save", None)
        if save is not None:
            m.addAction("Remover da biblioteca" if save.isChecked() else "Salvar na biblioteca", save.click)
        m.addAction("Compartilhar (copiar link)", lambda: self.ctx.copy_link(url))
        self.ctx.exec_menu(m, btn.mapToGlobal(QPoint(0, btn.height())))
        m.deleteLater()

    def _show_search(self):
        self.ep_search.show()
        self.ep_search.setFocus()
        self.ensureWidgetVisible(self.ep_search, 0, 80)

    FILTERS = (("progress", "Em andamento"), ("plain", "Não ouvido"), ("done", "Concluído"))

    def _filter_chips(self) -> QWidget:
        """Mais recentes ▾ (ordem) + Em andamento / Não ouvido / Concluído (um por vez; clicar de novo tira)."""
        from PySide6.QtWidgets import QMenu
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 4)
        row.setSpacing(8)
        order = QPushButton("Mais recentes")  # a seta vem do menu do botão
        order.setObjectName("chip")
        m = QMenu(order)
        for old, label in ((False, "Mais recentes"), (True, "Mais antigos")):
            m.addAction(label, lambda old=old, label=label: (setattr(self, "_ep_old_first", old),
                                                           order.setText(label), self._apply_eps()))
        order.setMenu(m)
        row.addWidget(order)
        self._chips = {}
        for key, label in self.FILTERS:
            b = QPushButton(label)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.clicked.connect(lambda on, key=key: self._set_filter(key if on else None))
            row.addWidget(b)
            self._chips[key] = b
        row.addStretch(1)
        return w

    def _set_filter(self, key):
        self._ep_filter = key
        for k, b in self._chips.items():
            b.setChecked(k == key)
        self._apply_eps()

    def _filter_eps(self, _text=None):
        self._apply_eps()

    def _apply_eps(self):
        q = self.ep_search.text().strip().lower() if getattr(self, "ep_search", None) is not None else ""
        eps = [t for t in self._eps if (not q or q in (t.title or "").lower())
               and (self._ep_filter is None or self._ep_state(t)[0] == self._ep_filter)]
        if self._ep_old_first:
            eps = list(reversed(eps))
        self._ep_list.set_tracks(eps)

    def _ep_state(self, t):
        from ..models import fmt_time
        ctl = self.ctx.ctl
        pos = ctl.ep_progress.get(t.video_id, 0)
        dur = (t.duration or 0) * 1000
        if t.video_id in ctl.ep_done:
            return "done", "Ouvido", 1.0
        if pos and dur:
            left = max(0, dur - pos) // 60000
            return "progress", f"Faltam {left} min", pos / dur
        return "plain", fmt_time(t.duration) if t.duration else "", 0.0

    def _continue_card(self, t, eps):
        from PySide6.QtWidgets import QFrame, QProgressBar
        from ..models import fmt_time
        ctl = self.ctx.ctl
        pos = ctl.resume_position(t)
        dur = (t.duration or 0) * 1000
        card = QFrame()
        card.setObjectName("topcard")
        h = QHBoxLayout(card)
        h.setContentsMargins(18, 18, 18, 18)
        h.setSpacing(22)
        img = QLabel()
        img.setFixedSize(240, 135)
        url = best_thumb(t.thumbnails, images.px(240))
        if url:
            images.loader().load(url, lambda pm: img.setPixmap(images.cover(pm, 240, 135, 12)), owner=img)
        h.addWidget(img)
        col = QVBoxLayout()
        k = QLabel("Continuar ouvindo")
        k.setObjectName("accent")
        k.setStyleSheet("font-weight:700")
        title = QLabel(t.title)
        title.setStyleSheet("font-size:15pt; font-weight:800;")
        title.setWordWrap(True)
        left = QLabel(f"Faltam {max(0, dur - pos) // 60000} min de {fmt_time(t.duration)}" if dur else "")
        left.setObjectName("accent")
        bar = QProgressBar()
        bar.setRange(0, 1000)
        bar.setValue(int(1000 * pos / dur) if dur else 0)
        bar.setTextVisible(False)
        bar.setFixedHeight(5)
        b = QPushButton(f"Continuar de {fmt_time(pos / 1000)}")
        b.setObjectName("primary")
        i = eps.index(t)
        b.clicked.connect(lambda: self.ctx.play_list(eps, i, origin=self.origin))
        for wdg in (k, title, left, bar):
            col.addWidget(wdg)
        col.addSpacing(6)
        col.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
        col.addStretch(1)
        h.addLayout(col, 1)
        self.continue_card = card
        return card


LIBRARY_TABS = [
    ("playlists", "Playlists"), ("songs", "Músicas"), ("liked", "Curtidas"), ("albums", "Álbuns"),
    ("artists", "Artistas"), ("subscriptions", "Inscrições"), ("podcasts", "Podcasts"),
    ("episodes", "Episódios salvos"), ("history", "Histórico"), ("uploads", "Uploads"),
]


class LibraryPage(BasePage):
    skeleton_kind = "list"
    def __init__(self, ctx, tab="playlists"):
        super().__init__(ctx)
        self.tab = tab or "playlists"

    def load(self):
        self.h1("Biblioteca")
        chips = QWidget()
        fl = FlowLayout(chips, 6)
        for key, label in LIBRARY_TABS:
            b = QPushButton(label)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setChecked(key == self.tab)
            b.clicked.connect(lambda _=False, k=key: self.ctx.navigate("library", tab=k, replace=True))
            fl.addWidget(b)
        self.lay.addWidget(chips)
        if not self.ctx.logged_in:
            self.status.setText("Entre na sua conta para ver a biblioteca.")
            return
        name = {"playlists": "library_playlists", "songs": "library_songs", "liked": "liked_songs",
                "albums": "library_albums", "artists": "library_artists",
                "subscriptions": "library_subscriptions", "podcasts": "library_podcasts",
                "history": "history", "uploads": "upload_songs", "episodes": "saved_episodes"}[self.tab]
        self.fetch(getattr(self.ctx.api, name), on_ok=self.build)

    def build(self, res):
        if self.tab == "playlists":
            row = QHBoxLayout()
            nb = QPushButton("+ Nova playlist")
            nb.setObjectName("primary")
            nb.clicked.connect(lambda: self.ctx.create_playlist_dialog())
            row.addWidget(nb)
            row.addStretch(1)
            self.lay.addLayout(row)
        if self.tab in ("liked", "episodes"):
            res = (res or {}).get("tracks")
        items = res or []
        if not items:
            self.status.setText("Nada aqui ainda.")
            self.status.show()
            return
        if self.tab in ("songs", "liked", "uploads", "episodes"):
            tr = tracks_from(items)
            if self.tab == "episodes":
                for t in tr:
                    t.is_episode = True
            bar, tl = self.filtered(tr)
            buttons = QHBoxLayout()
            for label, fn in (("Tocar", lambda: self.ctx.play_list(bar.visible(), 0, False)),
                              ("Aleatório", lambda: self.ctx.play_list(bar.visible(), 0, shuffle=True))):
                b = QPushButton(label)
                b.clicked.connect(lambda _=False, fn=fn: fn())
                buttons.addWidget(b)
            buttons.addStretch(1)
            self.lay.addLayout(buttons)
            self.lay.addWidget(bar)
            self.lay.addWidget(tl)
        elif self.tab == "history":
            groups: dict[str, list] = {}
            for it in items:
                groups.setdefault(it.get("played") or "", []).append(it)
            for title, its in groups.items():
                tl = self.track_list(tracks_from(its), mode="radio")
                if title:
                    self.section(title, tl)
                else:
                    self.lay.addWidget(tl)
        else:
            for it in items:  # artistas da biblioteca vêm com "artist" em vez de "title"
                if not it.get("title") and it.get("artist"):
                    it["title"] = it["artist"]
            g = self.grid(items, 160 if self.tab == "playlists" else 150)
            if g:
                self.lay.addWidget(g)

    def menu_extra(self, tl, row):
        t = tl.tracks[row]
        if self.tab == "history" and t.feedback_token:
            return [("Remover do histórico", lambda: self.ctx.remove_history(tl, row))]
        if self.tab == "episodes" and t.set_video_id:
            return [("Remover de “mais tarde”", lambda: self.ctx.remove_from_playlist("SE", tl, row))]
        return None


PAGES = {
    "library": LibraryPage,
    "home": HomePage, "explore": ExplorePage, "moods": MoodsPage, "mood": MoodPage, "search": SearchPage,
    "artist": ArtistPage, "artist_albums": ArtistAlbumsPage, "album": AlbumPage, "playlist": PlaylistPage,
    "podcast": PodcastPage,
}


def single_track(item) -> Track | None:
    return make_track(item)
