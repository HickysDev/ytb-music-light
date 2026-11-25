"""Páginas da área central. Cada página é criada a cada navegação (o histórico guarda só a rota)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout,
                               QWidget)

from .. import images
from ..models import (Track, artists_of, best_thumb, item_kind, make_track, subtitle_of, tracks_from)
from .widgets import Card, Carousel, ClickLabel, FilterBar, FlowLayout, TrackList, placeholder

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
        self.status = QLabel("Carregando…")
        self.status.setObjectName("muted")
        self.lay.addWidget(self.status)
        self.track_lists: list[TrackList] = []

    # ---- ciclo de vida ----
    def load(self):
        raise NotImplementedError

    def fetch(self, fn, *args, on_ok):
        def err(e):
            self._end_skeleton()
            self.ctx.handle_error(e, quiet=True)
            self.show_error(e)
        self._arm_skeleton()
        self.ctx.run(self, fn, *args, on_ok=self._wrap(on_ok), on_err=err)

    def _wrap(self, fn):
        def inner(res):
            shown = self._end_skeleton()
            self.status.hide()
            fn(res)
            self.ctx.after_page_built(self)
            if shown:  # demorou: o conteúdo entra com fade (resposta rápida aparece direto, sem piscar)
                from . import motion
                motion.fade_in(self, 220)  # a página (QScrollArea) = só a área visível; barato
        return inner

    # ---- esqueleto de carregamento ----
    def _arm_skeleton(self):
        from PySide6.QtCore import QTimer
        self.status.hide()
        if getattr(self, "_skel", None) is not None or getattr(self, "_skel_timer", None) is not None:
            return
        t = QTimer(self, singleShot=True, interval=150)
        t.timeout.connect(self._show_skeleton)
        t.start()
        self._skel_timer = t

    def _show_skeleton(self):
        from .motion import SkeletonView
        self._skel_timer = None
        self._skel = SkeletonView(self.skeleton_kind)
        self.lay.addWidget(self._skel)

    def _end_skeleton(self) -> bool:
        t = getattr(self, "_skel_timer", None)
        if t is not None:
            t.stop()
            self._skel_timer = None
        sk = getattr(self, "_skel", None)
        self._skel = None
        if sk is None:
            return False
        sk.hide()
        sk.deleteLater()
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
        c = Card(title, subtitle_of(item), item.get("thumbnails") or item.get("thumbnail") or [], size, circle,
                 playable=kind in ("track", "album", "playlist", "artist", "podcast"),
                 has_menu=kind in ("track", "album", "playlist"))  # os tipos que item_menu cobre
        c.clicked.connect(lambda it=item: self.ctx.open_item(it))
        c.menu.connect(lambda pos, it=item: self.ctx.item_menu(it, pos))
        c.play_clicked.connect(lambda it=item: self.ctx.play_item(it))
        return c

    def carousel(self, items, size=160) -> Carousel | None:
        car = Carousel()
        n = 0
        for it in items or []:
            c = self.card_for(it, size)
            if c:
                car.add(c)
                n += 1
        return car if n else None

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
        tl = TrackList(numbers=numbers, thumbs=thumbs, actions=True, rating=self.ctx.logged_in)
        tl.set_tracks(tracks)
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
        brow = QHBoxLayout()
        for i, spec in enumerate(buttons):
            if isinstance(spec, QPushButton):
                brow.addWidget(spec)
                continue
            label, fn = spec
            b = QPushButton(label)
            b.setObjectName("primary" if i == 0 else "ghost")
            b.clicked.connect(lambda _checked=False, fn=fn: fn())
            brow.addWidget(b)
        brow.addStretch(1)
        col.addSpacing(6)
        col.addLayout(brow)
        row.addLayout(col, 1)
        if holder is not None:
            row.setContentsMargins(24, 24, 24, 22)
            holder.setLayout(row)
            self.lay.addWidget(holder)
        else:
            self.lay.addLayout(row)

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
                lb.clicked.connect(lambda aid=a["id"]: self.ctx.navigate("artist", aid))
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
            tl = TrackList(numbers=True, actions=True, rating=page.ctx.logged_in)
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


class HomePage(BasePage):
    def load(self):
        self.title = self.h1(greeting(getattr(self.ctx, "user_name", None)))
        self.fetch(self.ctx.api.home, 8, on_ok=self.build)

    def set_name(self, name):
        self.title.setText(greeting(name))

    def build(self, sections):
        for sec in sections or []:
            contents = sec.get("contents") or []
            title = sec.get("title") or ""
            if is_track_section(contents):
                self.section(title, self.track_list(tracks_from(contents[:12]), mode="radio"))
            else:
                car = self.carousel(contents)
                if car:
                    self.section(title, car)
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
        nr = self.carousel(ex.get("new_releases"))
        if nr:
            self.section("Novos álbuns e singles", nr)
        trending = (ex.get("trending") or {})
        tr = tracks_from(trending.get("items"))
        if tr:
            pid = trending.get("playlist")
            self.section("Em alta", RankList(self, tr[:10]),
                         more=(lambda: self.ctx.navigate("playlist", pid)) if pid else None)
        ep = tracks_from(ex.get("top_episodes"))
        if ep:
            self.section("Principais episódios de podcast", self.track_list(ep[:10], mode="list"))
        nv = self.carousel(ex.get("new_videos"))
        if nv:
            self.section("Novos videoclipes", nv)
        self.fetch(self.ctx.api.charts, self.ctx.api.location, on_ok=self.build_charts)

    def build_charts(self, ch):
        ch = ch or {}
        country = ((ch.get("countries") or {}).get("selected") or {}).get("text") or ""
        arts = self.carousel(ch.get("artists"), 140)
        if arts:
            self.section(f"Paradas {country}: principais artistas", arts)
        for key, label in (("videos", "Paradas: vídeos"), ("daily", "Paradas: diárias"), ("weekly", "Paradas: semanais"),
                           ("genres", "Paradas por gênero")):
            car = self.carousel(ch.get(key))
            if car:
                self.section(label, car)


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


    def _top_row(self, t, songs):
        from PySide6.QtWidgets import QFrame
        row = QHBoxLayout()
        row.setSpacing(24)
        left = QVBoxLayout()
        h = QLabel("Melhor resultado")
        h.setObjectName("h2")
        left.addWidget(h)
        card = QFrame()
        card.setObjectName("topcard")
        card.setFixedWidth(300)
        cv = QVBoxLayout(card)
        cv.setContentsMargins(20, 20, 20, 20)
        cv.setSpacing(6)
        kind, _id = item_kind(t)
        is_artist = kind == "artist"
        img = QLabel()
        img.setFixedSize(120, 120)
        img.setPixmap(placeholder(120, is_artist))
        url = best_thumb(t.get("thumbnails") or [], images.px(120))
        if url:
            images.loader().load(url, lambda pm: img.setPixmap(images.fit(pm, 120, 14, is_artist)), owner=img)
        cv.addWidget(img)
        name = t.get("title") or (artists_of(t)[0]["name"] if artists_of(t) else "")
        n = QLabel(name)
        n.setStyleSheet("font-size:20pt; font-weight:800;")
        n.setWordWrap(True)
        cv.addWidget(n)
        sub = QLabel(("Artista" + (f" · {t['subscribers']} ouvintes mensais" if t.get("subscribers") else ""))
                     if is_artist else subtitle_of(t))
        sub.setObjectName("muted")
        sub.setWordWrap(True)
        cv.addWidget(sub)
        acts = QHBoxLayout()
        if is_artist:
            b1 = QPushButton("Abrir artista")
            b1.setObjectName("primary")
            b1.clicked.connect(lambda: self.ctx.navigate("artist", _id))
            b2 = QPushButton("Rádio")
            b2.setObjectName("ghost")
            b2.clicked.connect(lambda: self.ctx.artist_radio(_id, name))
            acts.addWidget(b1)
            acts.addWidget(b2)
        else:
            b1 = QPushButton("Tocar")
            b1.setObjectName("primary")
            b1.clicked.connect(lambda: self.ctx.open_item(t))
            acts.addWidget(b1)
        acts.addStretch(1)
        cv.addSpacing(6)
        cv.addLayout(acts)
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
            self.section("Músicas", self.track_list(tr, mode="list"),
                         more=(lambda: self.ctx.navigate("playlist", sb)) if sb else None)
        for key, label in (("albums", "Álbuns"), ("singles", "Singles e EPs"), ("videos", "Vídeos"),
                           ("playlists", "Playlists"), ("related", "Os fãs também curtem")):
            block = a.get(key) or {}
            items = block.get("results") if isinstance(block, dict) else block
            car = self.carousel(items, 140 if key == "related" else 160)
            if not car:
                continue
            more = None
            if key in ("albums", "singles") and block.get("params") and block.get("browseId"):
                more = (lambda b=block, lbl=label: self.ctx.navigate(
                    "artist_albums", b["browseId"], params=b["params"], title=f"{a.get('name', '')}: {lbl}"))
            elif key == "videos" and block.get("browseId"):
                more = (lambda b=block: self.ctx.navigate("playlist", b["browseId"]))
            self.section(label, car, more=more)
        about = self.description(a.get("description") or "", lines=5)
        if about:
            self.section("Sobre", about)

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
        brow = QHBoxLayout()
        for i, spec in enumerate(buttons):
            if isinstance(spec, QPushButton):
                brow.addWidget(spec)
                continue
            label, fn = spec
            b = QPushButton(label)
            b.setObjectName("primary" if i == 0 else "ghost")
            b.clicked.connect(lambda _checked=False, fn=fn: fn())
            brow.addWidget(b)
        brow.addStretch(1)
        v.addSpacing(8)
        v.addLayout(brow)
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
        buttons = [("Tocar", lambda: self.ctx.play_list(vis(), 0, origin=o)),
                   ("Aleatório", lambda: self.ctx.play_list(vis(), 0, shuffle=True, origin=o))]
        if pid:
            buttons.append(("Rádio", lambda: self.ctx.play_watch(pid, radio=True, origin=f"Rádio · {al.get('title') or ''}")))
        buttons.append(("Adicionar à fila", lambda: self.ctx.add_to_queue(vis())))
        if self.ctx.logged_in and pid:
            save = self.ctx.toggle_button(
                "Salvar na biblioteca", "Na biblioteca ✓", False,
                lambda on: self.ctx.api.rate_playlist(pid, "LIKE" if on else "INDIFFERENT"))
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
        buttons = [("Tocar", lambda: self.ctx.play_list(vis(), 0, origin=o)),
                   ("Aleatório", lambda: self.ctx.play_list(vis(), 0, shuffle=True, origin=o)),
                   ("Rádio", lambda: self.ctx.play_watch(raw_id, radio=True, origin=f"Rádio · {pl.get('title') or ''}")),
                   ("Adicionar à fila", lambda: self.ctx.add_to_queue(vis()))]
        self.raw_id = raw_id
        self.owned = bool(pl.get("owned")) and self.ctx.logged_in
        if self.owned:
            buttons.append(("Editar", lambda: self.ctx.edit_playlist_dialog(
                raw_id, pl.get("title") or "", pl.get("description") or "", pl.get("privacy") or "PRIVATE")))
            buttons.append(("Excluir", lambda: self.ctx.delete_playlist(raw_id, pl.get("title") or "")))
        elif self.ctx.logged_in and raw_id not in ("LM", "SE"):
            save = self.ctx.toggle_button(
                "Salvar na biblioteca", "Na biblioteca ✓", False,
                lambda on: self.ctx.api.rate_playlist(raw_id, "LIKE" if on else "INDIFFERENT"),
                on_done=lambda _on: self.ctx.library_changed("playlists"))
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
        self.header(pod.get("title") or "", [self.artist_links(artists_of(pod))],
                    pod.get("thumbnails") or [], [("Tocar o mais recente", lambda: self.ctx.play_list(eps, 0, origin=self.origin))],
                    size=130, kicker="Podcast")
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
            self.section("Todos os episódios" if cont is not None else "Episódios", tl)
        about = self.description(pod.get("description") or "", lines=4)
        if about:
            self.section("Sobre", about)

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
            for label, fn in (("Tocar", lambda: self.ctx.play_list(bar.visible(), 0)),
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
