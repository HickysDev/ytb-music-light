"""Tela "Tocando agora" no estilo do YouTube Music: capa grande sobre o fundo desfocado dela.

A fila, a letra e os relacionados ficam no painel lateral, que fica aberto junto com a tela.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QStackedLayout, QVBoxLayout,
                               QWidget)

from .. import images
from ..models import best_thumb, has_own_video, is_song
from ..models import fmt_time
from .player_bar import PlayButton, SeekSlider, tool
from .widgets import ImageView, JumpSlider, LinkLabel, icon

COVER_MAX = 420
FS_COVER = 640
COVER_MIN = 96
TITLE_LINES = 2
NARROW = 560        # palco mais estreito que isso: botões de texto curto
# no próprio botão: a folha de destaque aplicada na tela inteira não pode achatar as pílulas
PILL_H = 38  # altura fixa: o raio (metade dela) só arredonda se couber — maior que isso o Qt desenha reto
PILL = ("QPushButton { background: rgba(255,255,255,0.10); border: none; border-radius: 19px; padding: 0 16px;"
        " font-weight: 700; } QPushButton:hover { background: rgba(255,255,255,0.18); }"
        " QPushButton:disabled { color: rgba(246,239,227,0.4); }")
# 👍 | 👎 juntos numa pílula: botões transparentes dentro dela
PAIR = ("QWidget#nplike { background: rgba(255,255,255,0.10); border-radius: 19px; }"
        " QPushButton { background: transparent; border: none; border-radius: 15px; padding: 0; }"
        " QPushButton:hover { background: rgba(255,255,255,0.14); }")
# seletor Música | Vídeo (folha no próprio botão: a cor de destaque não entra nele)
SEG = ("QPushButton { background: transparent; border: none; border-radius: 15px; padding: 6px 16px; font-weight: 700;"
       " color: #F6EFE3; } QPushButton:hover { background: rgba(255,255,255,0.08); }"
       " QPushButton:checked { background: rgba(255,255,255,0.22); }"
       " QPushButton:disabled { color: rgba(246,239,227,0.35); }")
VIDEO_MAX_W = 960


def clamp_text(label: QLabel, full: str, w: int, lines: int):
    """Texto em no máximo `lines` linhas na largura w (corta com "…")."""
    from PySide6.QtCore import QRect
    label.ensurePolished()
    fm = label.fontMetrics()
    flags = int(Qt.TextFlag.TextWordWrap)
    limit = lines * fm.lineSpacing() + 2

    def fits(s):
        return fm.boundingRect(QRect(0, 0, w, 10_000), flags, s).height() <= limit
    if fits(full):
        label.setText(full)
        return
    lo, hi = 1, len(full)
    while lo < hi:  # maior prefixo que cabe com "…"
        mid = (lo + hi + 1) // 2
        if fits(full[:mid].rstrip() + "…"):
            lo = mid
        else:
            hi = mid - 1
    label.setText(full[:lo].rstrip() + "…")


class EqBars(QWidget):
    """Barras de áudio do fundo da tela cheia (barras que somem para cima, na cor de destaque), bem sutis.
    Seguem o espectro real do que toca (ver spectrum.py); pausado ou sem dados, baixam até virar um fio."""
    BARS = 72
    STALE = 0.6      # s sem análise nova = trata como silêncio

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.target = [0.0] * self.BARS
        self.shown = [0.0] * self.BARS
        self._stamp = 0.0
        self._img = None   # quadro pequeno reaproveitado a cada desenho
        self.hide()

    def set_levels(self, levels):
        import time
        self.target = list(levels)[: self.BARS] + [0.0] * max(0, self.BARS - len(levels))
        self._stamp = time.monotonic()
        if self.isVisible():
            from . import motion
            motion.ticker().want(self)

    def _motion_tick(self):
        import time
        from . import motion
        if not motion.on_screen(self):
            return False
        stale = time.monotonic() - self._stamp > self.STALE
        busy = False
        for i in range(self.BARS):
            goal = 0.0 if stale else self.target[i]
            cur = self.shown[i]
            cur += (goal - cur) * (0.55 if goal > cur else 0.18)  # sobe rápido (batida), desce devagar
            self.shown[i] = cur
            busy = busy or cur > 0.01
        self.update()
        return busy or not stale

    def showEvent(self, e):
        super().showEvent(e)
        from . import motion
        motion.ticker().want(self)

    def paintEvent(self, e):
        """Desenha as colunas num quadro minúsculo (1/16) e amplia de uma vez, com suavização: vira uma névoa
        desfocada de ponta a ponta. Uma só ampliação (antes eram várias, em pixmaps grandes, a cada quadro)."""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QImage, QLinearGradient
        from .theme import theme
        w, h = self.width(), self.height()
        sw, sh = max(16, w // 16), max(6, h // 16)
        img = self._img
        if img is None or img.width() != sw or img.height() != sh:
            img = self._img = QImage(sw, sh, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        q = QPainter(img)  # sem antialias e em pixels inteiros: colunas vizinhas não se sobrepõem
        c = QColor(theme().current.accent)
        top, bot = QColor(c), QColor(c)
        top.setAlpha(0)
        bot.setAlpha(62)
        g = QLinearGradient(0, 0, 0, sh)  # some para cima
        g.setColorAt(0.0, top)
        g.setColorAt(1.0, bot)
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(g)
        n = self.BARS
        slot = sw / n  # 100% da largura, sem margens
        for i in range(n):
            bh = max(1, int(sh * 0.85 * self.shown[i]))
            x0, x1 = round(i * slot), round((i + 1) * slot)
            q.drawRect(x0, sh - bh, max(1, x1 - x0), bh)
        q.end()
        # encolhe mais um pouco (mistura as colunas vizinhas = desfoque) e amplia numa só passada, com suavização
        blur = img.scaled(max(8, sw // 3), max(4, sh // 3), Qt.AspectRatioMode.IgnoreAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, w, h), blur)
        p.end()


class _ShimmerCover(ImageView):
    """Capa pequena que mostra o brilho de "carregando" até a imagem chegar."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        from . import motion
        self._shim = motion.Shimmer(self, radius=kw.get("radius", 6))

    def load(self, url, transform=None, max_dim=None):
        if url and self._pm is None:
            self._shim.start()
        super().load(url, transform, max_dim)

    def clear(self):
        self._shim.stop()
        super().clear()

    def set_pixmap(self, pm, animate=True):
        self._shim.stop()
        super().set_pixmap(pm, animate)


class AvatarStack(QWidget):
    """Fotos redondas dos artistas, sobrepostas numa pilha (com um anel escuro para separar)."""
    SIZE = 30
    STEP = 20      # deslocamento entre fotos (sobreposição de ~1/3)
    MAX = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(self.SIZE)
        self._pms: list = []
        self._gen = 0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

    def set_urls(self, urls: list[str]):
        urls = [u for u in urls if u][: self.MAX]
        self._gen += 1
        gen = self._gen
        self._pms = [None] * len(urls)
        self.setFixedWidth(self.SIZE + max(0, len(urls) - 1) * self.STEP if urls else 0)
        self.setVisible(bool(urls))
        for i, u in enumerate(urls):
            images.loader().load(u, lambda pm, i=i, gen=gen: self._got(gen, i, pm), owner=self,
                                 max_dim=images.px(self.SIZE * 2))
        self.update()

    def set_placeholders(self, n: int):
        """Círculos "carregando" enquanto a URL das fotos ainda não chegou."""
        n = min(n, self.MAX)
        self._gen += 1
        self._pms = [None] * n
        self.setFixedWidth(self.SIZE + max(0, n - 1) * self.STEP if n else 0)
        self.setVisible(n > 0)
        self.update()

    def _motion_tick(self):
        from . import motion
        if not (motion.on_screen(self) and any(pm is None for pm in self._pms)):
            return False
        self.update()
        return True

    def _got(self, gen, i, pm):
        if gen == self._gen and i < len(self._pms):
            self._pms[i] = images.fit(pm, self.SIZE, 0, True)
            self.update()

    def paintEvent(self, e):
        import math

        from PySide6.QtGui import QPen

        from . import motion
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n = len(self._pms)
        for i in range(n):  # a 1ª fica por cima: desenha de trás para frente
            k = n - 1 - i
            x = k * self.STEP
            p.setPen(QPen(QColor(36, 26, 20), 2))
            pm = self._pms[k]
            pulse = 0
            if pm is None and motion.enabled():  # carregando: o círculo "respira"
                pulse = int(14 * (0.5 + 0.5 * math.sin(motion.phase() * 5 + k)))
            p.setBrush(QColor(255, 255, 255, 30 + pulse))
            p.drawEllipse(x + 1, 1, self.SIZE - 2, self.SIZE - 2)
            if pm is not None:
                p.drawPixmap(x, 0, self.SIZE, self.SIZE, pm)
        p.end()
        if any(pm is None for pm in self._pms) and motion.enabled() and motion.on_screen(self):
            motion.ticker().want(self)


class WhoRow(QWidget):
    """Linha abaixo do título: [fotos dos artistas] nomes · [capa do álbum] álbum (cada nome abre a página)."""
    navigate = Signal(str, str)
    _ART: dict[str, str | None] = {}   # artistId -> URL da foto (vazio = sem foto); vale para a sessão

    def __init__(self, ctx=None, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._track = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.faces = AvatarStack()
        self.artists = LinkLabel(sep=" · ", part="artists")
        self.dot = QLabel("·")
        self.dot.setStyleSheet("color: rgba(246,239,227,0.45);")
        self.cover = _ShimmerCover(30, radius=6)
        self.album = LinkLabel(part="album")
        for w in (self.faces, self.artists, self.dot, self.cover, self.album):
            lay.addWidget(w)
        lay.addStretch(1)
        for lb in (self.artists, self.album):
            lb.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
            lb.navigate.connect(self.navigate)
        self.setFixedHeight(32)

    def set_track(self, t):
        self._track = t
        if t is None:
            self.artists.set_plain("")
            self.album.set_plain("")
            self.faces.set_urls([])
            self.cover.clear()
            for w in (self.dot, self.cover, self.album):
                w.hide()
            return
        self.artists.set_track(t)
        has_album = bool(t.album and t.album.get("name"))
        self.album.set_track(t) if has_album else self.album.set_plain("")
        for w in (self.dot, self.cover, self.album):
            w.setVisible(has_album)
        self.cover.clear()
        if has_album:
            url = best_thumb(t.thumbnails, images.px(60))
            self.cover.load(url)
        self._faces(t)
        self.fit(self.width())

    def _faces(self, t):
        ids = [a.get("id") for a in (t.artists or []) if a.get("id") and not str(a["id"]).startswith("MPSP")][:3]
        vid = t.video_id
        self.faces.set_placeholders(len([i for i in ids if i not in self._ART]))  # "carregando" até a URL chegar
        for aid in ids:
            if aid in self._ART:
                continue
            api = getattr(self.ctx, "api", None)
            if api is None or not hasattr(api, "artist"):
                return
            from .. import dispatcher

            def got(res, aid=aid):
                th = (res or {}).get("thumbnails") or []
                self._ART[aid] = th[-1]["url"] if th else None
                self._apply_faces(vid)
            dispatcher.run_async(api.artist, aid, on_ok=got, on_err=lambda e, aid=aid: self._ART.setdefault(aid, None),
                                 guard=lambda: self._track is not None and self._track.video_id == vid)
        self._apply_faces(vid)

    def _apply_faces(self, vid):
        t = self._track
        if t is None or t.video_id != vid:
            return
        ids = [a.get("id") for a in (t.artists or []) if a.get("id")][:3]
        urls = [self._ART.get(i) for i in ids if self._ART.get(i)]
        self.faces.set_urls(urls)
        self.fit(self.width())

    def fit(self, avail: int):
        """Larguras dos textos: o que cabe; se faltar, o álbum e os artistas encolhem (com …) em partes iguais."""
        if self._track is None:
            return
        used = 10 * 4 + (self.faces.width() if self.faces.isVisible() else 0)
        if self.cover.isVisible():
            used += self.cover.width() + self.dot.sizeHint().width() + 20
        free = max(120, avail - used)
        wa = self.artists.fontMetrics().horizontalAdvance(self.artists.plain_text()) + 6
        wb = self.album.fontMetrics().horizontalAdvance(self.album.plain_text()) + 6 if self.album.isVisible() else 0
        if wa + wb > free:
            half = free // 2
            if wa <= half:
                wb = free - wa
            elif wb <= half:
                wa = free - wb
            else:
                wa = wb = half
        self.artists.setFixedWidth(max(10, wa))
        if self.album.isVisible():
            self.album.setFixedWidth(max(10, wb))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fit(self.width())


class FullscreenView(QWidget):
    """Tela cheia (estilo cinema): só o que está tocando — capa/clipe à esquerda; à direita título, artista,
    progresso fino e controles. Sem barra, menu nem painel; o cursor some se o mouse ficar parado."""
    exit_requested = Signal()
    IDLE_TICKS = 6  # x 500 ms parado = esconde o cursor

    def __init__(self, np):
        super().__init__(np)
        self.np, self.ctl = np, np.ctl
        self.setObjectName("npfs")
        self._title = ""
        self._live = False
        self._pos_ms = 0
        self._idle, self._last_pos = 0, None
        self._cursor_hidden = False
        box = QHBoxLayout(self)
        box.setContentsMargins(100, 60, 100, 60)
        box.setSpacing(90)
        self.box = box
        box.addStretch(1)
        self.left = QWidget()  # o palco (capa ou clipe) é trazido para cá ao entrar
        self.left_lay = QHBoxLayout(self.left)
        self.left_lay.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.left, 0, Qt.AlignmentFlag.AlignVCenter)
        self.info = QWidget()
        il = QVBoxLayout(self.info)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(0)
        self.kicker = QLabel("TOCANDO AGORA")
        self.title = QLabel("")
        self.title.setWordWrap(True)
        self.title.setStyleSheet("font-size: 40px; font-weight: 800; color: #F6EFE3;")
        self.sub = WhoRow(np.ctx)  # fotos pequenas dos artistas e da capa do álbum + nomes (clicáveis)
        if np.ctx is not None:
            self.sub.navigate.connect(lambda kind, ident: np.ctx.navigate(kind, ident))
        il.addWidget(self.kicker)
        il.addSpacing(12)
        il.addWidget(self.title)
        il.addSpacing(8)
        il.addWidget(self.sub)
        il.addSpacing(40)
        self.slider = SeekSlider(thin=True)
        self.slider.setFixedHeight(14)
        self.slider.seek.connect(self.ctl.seek)
        il.addWidget(self.slider)
        times = QHBoxLayout()
        times.setContentsMargins(0, 4, 0, 0)
        self.t_pos, self.t_dur = QLabel("0:00"), QLabel("--:--")
        for t in (self.t_pos, self.t_dur):
            t.setStyleSheet("color: #D9D2C5; font-weight: 600;")
        times.addWidget(self.t_pos)
        times.addStretch(1)
        times.addWidget(self.t_dur)
        il.addLayout(times)
        il.addSpacing(18)
        ctls = QHBoxLayout()
        ctls.setSpacing(10)
        self.b_prev = tool("prev", "Anterior (Ctrl+←)", 26)
        self.b_play = PlayButton(64, "Tocar/Pausar (Espaço)")
        self.b_next = tool("next", "Próxima (Ctrl+→)", 26)
        for b in (self.b_prev, self.b_play, self.b_next):
            ctls.addWidget(b)
        ctls.addStretch(1)
        self.b_like = tool("like", "Curtir", 22)
        self.b_mute = tool("volume", "Mudo (Ctrl+M)", 22)
        self.vol = JumpSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setFixedWidth(90)
        self.vol.setProperty("wheel_ok", True)
        from .lyrics_view import lyrics_toggle
        self.b_lyr = lyrics_toggle("na tela cheia", 24)  # microfone: aceso = faixa de letra sob os controles
        self.b_lyr.setChecked(self._pref("np/fs_lyrics", False))
        self.b_lyr.toggled.connect(self._lyrics_toggled)
        for w in (self.b_lyr, self.b_like, self.b_mute, self.vol):
            ctls.addWidget(w)
        il.addLayout(ctls)
        self.lyric = None  # faixa de letra sob os controles: linha atual acendendo + a próxima
        sync = getattr(np.ctx, "lyrics_sync", None)
        self.b_lyr.setVisible(sync is not None)
        if sync is not None:
            from .lyrics_view import LyricLine
            il.addSpacing(26)
            self.lyric = LyricLine(sync, size=26, next_size=18, follow=False, wrap=True)  # frase inteira, sem "…"
            self.lyric.hide()
            il.addWidget(self.lyric)
            sync.changed.connect(lambda _ly: self._refresh_lyric())
        box.addWidget(self.info, 0, Qt.AlignmentFlag.AlignVCenter)
        box.addStretch(1)

        # botão no canto da capa: liga/desliga o desfoque da capa (vale para as próximas faixas)
        self.b_blur = QPushButton(icon("blur", 20), "", self.left)
        self.b_blur.setCheckable(True)
        self.b_blur.setFixedSize(40, 40)
        self.b_blur.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_blur.setStyleSheet("QPushButton { background: #2A241C; border: none; border-radius: 20px; }"
                                  " QPushButton:hover { background: #3A3228; }"
                                  " QPushButton:checked { background: #F0CF9C; }")
        self.b_blur.setChecked(bool(np.blur_pref()))
        self._blur_icon()
        self.b_blur.clicked.connect(self._blur_clicked)
        self.left.installEventFilter(self)
        self.b_exit = QPushButton(icon("shrink", 22), "", self)
        self.b_exit.setFixedSize(46, 46)
        self.b_exit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_exit.setToolTip("Sair da tela cheia (Esc)")
        self.b_exit.setStyleSheet("QPushButton { background: rgba(255,255,255,0.10); border: none; border-radius: 23px; }"
                                  " QPushButton:hover { background: rgba(255,255,255,0.20); }")
        self.b_exit.clicked.connect(self.exit_requested)
        self.esc = QLabel("Esc para sair", self)
        self.esc.setStyleSheet("color: rgba(246,239,227,0.55); font-size: 13px;")
        self.esc.adjustSize()

        self.b_play.clicked.connect(self.ctl.toggle)
        self.b_prev.clicked.connect(self.ctl.prev)
        self.b_next.clicked.connect(self.ctl.next)
        self.b_mute.clicked.connect(self.ctl.toggle_mute)
        self.b_like.clicked.connect(self.np._like)
        self.vol.valueChanged.connect(lambda v: v != self.ctl.volume and self.ctl.set_volume(v))
        self.ctl.state_changed.connect(self.b_play.set_state)
        self.ctl.position_changed.connect(self.on_pos)
        self.ctl.duration_changed.connect(self.on_dur)
        self.ctl.volume_changed.connect(self.on_volume)
        if hasattr(self.ctl, "live_changed"):
            self.ctl.live_changed.connect(self.on_live)
        self._tick = QTimer(self)
        self._tick.setInterval(500)
        self._tick.timeout.connect(self._watch_mouse)
        self.on_volume(self.ctl.volume, self.ctl.muted)
        self.on_live(False)
        # a tela pode nascer com a música já tocando (e com a letra já carregada): pega o estado atual
        self.b_play.set_state(getattr(self.ctl, "state", "idle"))
        cur = getattr(self.ctl, "current", None)
        if cur is not None:  # duração que o player já avisou (a da faixa pode faltar numa fila restaurada)
            self.on_dur(int(getattr(self.ctl, "duration_ms", 0) or (cur.track.duration or 0) * 1000))
        self.on_pos(int(getattr(self.ctl, "position", 0) or 0))
        self._refresh_lyric()

    def _blur_icon(self):
        self.b_blur.setIcon(icon("blur", 20, "#2C2315" if self.b_blur.isChecked() else "#F6EFE3"))
        self.b_blur.setToolTip("Capa desfocada: " + ("ligado" if self.b_blur.isChecked() else "desligado"))

    def _blur_clicked(self):
        self._blur_icon()
        self.np.set_blur_pref(self.b_blur.isChecked())

    def eventFilter(self, obj, ev):
        if obj is self.left and ev.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.b_blur.move(self.left.width() - self.b_blur.width() - 14, 14)  # canto superior direito da capa
            self.b_blur.raise_()
        return False

    # ---- dados
    def on_track(self, entry, animate=False):
        t = entry.track if entry else None
        self._title = t.title if t else "Nada tocando"
        self.title.setToolTip(self._title)
        self.sub.set_track(t)
        for b in (self.b_play, self.b_prev, self.b_next):
            b.setEnabled(bool(t))
        self.on_live(bool(t and t.is_live))
        self.sync_like()
        self.refit()
        if animate:
            self.play_in()

    def play_in(self):
        """Texto novo entra: "tocando agora", título e artista aparecem em sequência (só opacidade: sem relayout)."""
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        from . import motion
        if not motion.enabled():
            return
        items = (self.kicker, self.title, self.sub)
        effs = []
        for w in items:
            eff = QGraphicsOpacityEffect(w)
            eff.setOpacity(0.0)
            w.setGraphicsEffect(eff)
            effs.append(eff)

        def start(w, eff):
            def fin():
                try:
                    if w.graphicsEffect() is eff:
                        w.setGraphicsEffect(None)
                except RuntimeError:
                    pass
            try:
                motion.animate(w, eff.setOpacity, 0.0, 1.0, 420, fin)
            except RuntimeError:
                pass
        for i, (w, eff) in enumerate(zip(items, effs)):
            QTimer.singleShot(80 * i, lambda w=w, eff=eff: start(w, eff))

    # ---- letra
    def _pref(self, key, default):
        prefs = getattr(self.np.ctx, "_prefs", None)
        if prefs is None:
            return default
        v = prefs.value(key, default)
        return v if isinstance(v, bool) else str(v).lower() == "true"

    def lyrics_on(self) -> bool:
        return self.lyric is not None and self.b_lyr.isChecked()

    def _lyrics_toggled(self, on):
        prefs = getattr(self.np.ctx, "_prefs", None)
        if prefs is not None:
            prefs.setValue("np/fs_lyrics", on)
        self._refresh_lyric()
        if on and hasattr(self.np.ctx, "want_lyrics"):
            self.np.ctx.want_lyrics()

    def _refresh_lyric(self):
        if self.lyric is not None:
            self.lyric.setVisible(self.lyrics_on() and self.lyric.sync.synced)

    def sync_like(self):
        cur = self.np._entry.track if self.np._entry else None
        like = cur.like if cur else None
        logged = bool(self.np.ctx is not None and self.np.ctx.logged_in)
        self.b_like.setVisible(logged and cur is not None and not cur.is_episode)
        self.b_like.setIcon(icon("liked" if like == "LIKE" else "like", 22))
        self.b_like.setEnabled(like is not None)

    def on_live(self, live: bool):
        self._live = live
        self.slider.set_live(live)
        self.b_play.live = live
        self.b_play.update()
        for w in (self.t_pos, self.t_dur, self.b_prev):
            w.setVisible(not live)
        self.kicker.setText("● AO VIVO" if live else "TOCANDO AGORA")
        self.kicker.setStyleSheet(f"font-size: 13px; font-weight: 800; letter-spacing: 2px;"
                                  f" color: {'#FF6B76' if live else '#F0CF9C'};")

    def on_pos(self, ms):
        self._pos_ms = ms
        if not self.slider.isSliderDown():
            self.slider.setValue(ms)
        self.t_pos.setText(fmt_time(ms / 1000))

    def on_dur(self, ms):
        self.slider.setRange(0, max(0, ms))
        if not self.slider.isSliderDown():
            self.slider.setValue(self._pos_ms)
        self.t_dur.setText(fmt_time(ms / 1000) if ms else "--:--")

    def on_volume(self, v, muted):
        if self.vol.value() != v:
            self.vol.blockSignals(True)
            self.vol.setValue(v)
            self.vol.blockSignals(False)
        self.b_mute.setIcon(icon("mute" if muted or v == 0 else "volume", 22))

    # ---- medidas
    def refit(self):
        clamp_text(self.title, self._title, max(120, self.info.width()), 3)

    def set_sizes(self, info_w: int, pad: int, gap: int, vpad: int):
        self.info.setFixedWidth(info_w)
        self.box.setContentsMargins(pad, vpad, pad, vpad)
        self.box.setSpacing(gap)
        self.refit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.b_exit.move(self.width() - 28 - self.b_exit.width(), 22)
        self.esc.move(self.b_exit.x() - 14 - self.esc.width(), 22 + (self.b_exit.height() - self.esc.height()) // 2)

    # ---- cursor some com o mouse parado (só enquanto a tela cheia está visível)
    def showEvent(self, e):
        super().showEvent(e)
        self._idle, self._last_pos = 0, None
        self._tick.start()
        self._refresh_lyric()  # a letra pode ter chegado com a tela cheia fechada

    def hideEvent(self, e):
        super().hideEvent(e)
        self._tick.stop()
        self._show_cursor()

    def _show_cursor(self):
        if self._cursor_hidden:
            self._cursor_hidden = False
            self.unsetCursor()

    def _watch_mouse(self):
        from PySide6.QtGui import QCursor
        pos = QCursor.pos()
        if pos != self._last_pos:
            self._last_pos, self._idle = pos, 0
            self._show_cursor()
            return
        self._idle += 1
        if self._idle >= self.IDLE_TICKS and not self._cursor_hidden:
            self._cursor_hidden = True
            self.setCursor(Qt.CursorShape.BlankCursor)


class NowPlaying(QWidget):
    close_requested = Signal()
    fullscreen_requested = Signal(bool)

    def __init__(self, ctl, panel, ctx=None):
        super().__init__()
        self.ctl, self.panel, self.ctx = ctl, panel, ctx
        self.setObjectName("nowplaying")
        self._entry = None
        self._src = None            # capa original (para o recorte e o desfoque)
        self._bg = None
        self._bg_key = None
        self._bg_old = None         # fundo da faixa anterior (some em fade na tela cheia)
        self._mix = 1.0             # 0..1: quanto do fundo novo já entrou
        self._mix_t = 0.0
        self._cover_anim = False    # a próxima capa que chegar entra com fade (troca de faixa na tela cheia)
        self._last_vid = None
        self._fs = False            # tela cheia (cinema) ligada
        outer = QVBoxLayout(self)   # o conteúdo normal e a tela cheia se alternam aqui
        outer.setContentsMargins(0, 0, 0, 0)
        self._norm = QWidget()
        outer.addWidget(self._norm)
        root = QVBoxLayout(self._norm)
        self._root = root
        root.setContentsMargins(24, 10, 24, 18)
        root.setSpacing(8)

        self.back = back = QPushButton(icon("back", 16), " Voltar")
        back.setObjectName("ghost")
        back.setFixedHeight(PILL_H)  # raio 19 só arredonda com altura >= 38
        back.setToolTip("Voltar (Esc)")
        back.clicked.connect(self.close_requested)
        top = QHBoxLayout()  # Voltar à esquerda, Música | Vídeo no centro (como no YouTube Music)
        top.addWidget(back)
        top.addStretch(1)
        seg = QWidget()
        seg.setObjectName("npseg")
        seg.setStyleSheet("QWidget#npseg { background: rgba(0,0,0,0.35); border-radius: 17px; }")
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(3, 3, 3, 3)
        sl.setSpacing(0)
        self.b_music = QPushButton("Música")
        self.b_video = QPushButton("Vídeo")
        for b, on in ((self.b_music, False), (self.b_video, True)):
            b.setCheckable(True)
            b.setStyleSheet(SEG)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c=False, on=on: self._set_mode(on))
            sl.addWidget(b)
        top.addWidget(seg)
        top.addStretch(1)
        self.b_full = QPushButton(icon("expand", 16), " Tela cheia")
        self.b_full.setObjectName("ghost")
        self.b_full.setFixedHeight(PILL_H)
        self.b_full.setToolTip("Tela cheia (F11)")
        self.b_full.clicked.connect(lambda: self.fullscreen_requested.emit(True))
        side_w = max(back.sizeHint().width(), self.b_full.sizeHint().width())
        back.setFixedWidth(side_w)  # os dois lados iguais: o seletor fica no centro da tela, não do que sobra
        self.b_full.setFixedWidth(side_w)
        top.addWidget(self.b_full)
        root.addLayout(top)
        root.addStretch(1)

        # palco: a capa (Música) ou o clipe (Vídeo), no mesmo lugar
        self.stage = QWidget()
        self._stack = QStackedLayout(self.stage)
        self.cover = QLabel()
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        from . import motion as _motion
        self._cover_shim = _motion.Shimmer(self.cover, radius=14)  # "carregando" até a capa chegar
        self._stack.addWidget(self.cover)
        self.video = None      # QVideoWidget: criado no 1º uso do modo Vídeo
        self.follower = None
        self._video_on = False  # o clipe está na tela (1º quadro já chegou)
        root.addWidget(self.stage, 0, Qt.AlignmentFlag.AlignHCenter)
        self._stage_index = root.indexOf(self.stage)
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
        self.rate_box = QWidget()  # 👍 | 👎
        self.rate_box.setObjectName("nplike")
        self.rate_box.setStyleSheet(PAIR)
        self.rate_box.setFixedHeight(PILL_H)
        rl = QHBoxLayout(self.rate_box)
        rl.setContentsMargins(6, 4, 6, 4)
        rl.setSpacing(4)
        self.b_like = self._icon_btn("like", self._like, "Curtir")
        self.b_dislike = self._icon_btn("dislike", self._dislike, "Não gostei (pula a faixa)")
        rl.addWidget(self.b_like)
        rl.addWidget(self.b_dislike)
        self.b_save = self._act("Salvar", self._save, "Adicionar a uma playlist", "queueadd")
        self.b_radio = self._act("Rádio", self._radio, "Iniciar rádio desta faixa", "radio")
        self.b_artist = self._act("Artista", self._artist, "Ir para o artista", "artist")
        for b in (self.rate_box, self.b_save, self.b_radio, self.b_artist):
            acts.addWidget(b)
        acts.addStretch(1)
        root.addSpacing(6)
        root.addLayout(acts)
        root.addStretch(1)

        self.fs = FullscreenView(self)
        self.eq = EqBars(self.fs)  # barras de áudio no fundo da tela cheia (espectro real do que toca)
        from ..spectrum import Spectrum
        self.spec = Spectrum(ctl.backend, self)
        self.spec.levels.connect(self.eq.set_levels)
        ctl.track_changed.connect(lambda _e: self.spec.refresh())
        self.fs.exit_requested.connect(lambda: self.fullscreen_requested.emit(False))
        self.fs.hide()
        outer.addWidget(self.fs)

        ctl.track_changed.connect(self.on_track)
        if hasattr(ctl, "video_mode_changed"):
            ctl.video_mode_changed.connect(lambda _on: self._refresh_video())
            ctl.live_changed.connect(lambda _live: self._refresh_video())
        if ctx is not None:
            ctx.like_changed.connect(self.on_like_changed)
            ctx.account.changed.connect(lambda _logged: self._update_account())
        self.on_track(ctl.current)

    def _icon_btn(self, name, fn, tip):
        b = QPushButton(icon(name, 18), "")
        b.setFixedSize(30, 30)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(fn)
        return b

    def _act(self, text, fn, tip, icon_name=None):
        b = QPushButton(icon(icon_name, 18), text) if icon_name else QPushButton(text)
        b.setObjectName("npact")
        b.setStyleSheet(PILL)
        b.setFixedHeight(PILL_H)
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
        changed = bool(t) and t.video_id != self._last_vid
        self._last_vid = t.video_id if t else None
        animate = changed and self._fs and self.isVisible()  # troca de faixa com a tela cheia aberta: entra animado
        if animate:
            self._bg_old = self._bg if self._bg is not None else self._bg_old
            self._cover_anim = True
        self._src = None
        self._bg = None
        if not animate:
            self.cover.clear()  # (animando: a capa anterior fica até a nova chegar e então faz a transição)
        self._layout_cover()
        self._load_cover()
        target = self.ctx.artist_target(t) if (self.ctx is not None and t) else None
        self.b_artist.setVisible(bool(target))
        self.b_radio.setEnabled(bool(t))
        self.on_like_changed(t)
        self._update_account()
        self._refresh_video()
        self.fs.on_track(entry, animate=animate)
        self.update()

    _blur_on = False

    def blur_pref(self) -> bool:
        prefs = getattr(self.ctx, "_prefs", None)
        if prefs is not None:
            self._blur_on = str(prefs.value("np/fs_blur", "false")).lower() == "true"
        return self._blur_on

    def set_blur_pref(self, on: bool):
        self._blur_on = on
        prefs = getattr(self.ctx, "_prefs", None)
        if prefs is not None:
            prefs.setValue("np/fs_blur", on)
        self._layout_cover()

    def _load_cover(self):
        t = self._entry.track if self._entry else None
        if not t:
            self._cover_shim.stop()
            return
        url = best_thumb(t.thumbnails, images.px(FS_COVER if self._fs else COVER_MAX))
        vid = t.video_id
        if not url:
            self._cover_shim.stop()
        if url:
            if self._src is None:
                self._cover_shim.start()  # brilho de "carregando" sobre a capa (a anterior fica por baixo na troca)
            images.loader().load(url, lambda pm: self._entry is not None and self._entry.track.video_id == vid
                                 and self._set_src(pm), owner=self)

    # ---------------------------------------------------------------- tela cheia
    @property
    def fullscreen(self) -> bool:
        return self._fs

    def set_fullscreen(self, on: bool):
        """Troca o conteúdo normal pelo cinema; o palco (capa/clipe) muda de lugar sem recriar o vídeo."""
        if on == self._fs:
            return
        self._fs = on
        self.spec.enable(on)  # análise do áudio só com a tela cheia aberta
        if on:
            self._root.removeWidget(self.stage)
            self.fs.left_lay.addWidget(self.stage)
            self._norm.hide()
            self.fs.show()
        else:
            self.fs.hide()
            self.fs.left_lay.removeWidget(self.stage)
            self._root.insertWidget(self._stage_index, self.stage, 0, Qt.AlignmentFlag.AlignHCenter)
            self.stage.show()
            self._norm.show()
        self._layout_cover()
        self._load_cover()  # tamanho de capa adequado ao modo (nítida no cinema)
        self.update()

    def _fs_sides(self):
        """Medidas do cinema pela janela: coluna de texto, margens e o espaço que sobra para a capa/clipe."""
        w, h = max(600, self.width()), max(400, self.height())
        info = max(360, min(620, int(w * 0.30)))
        pad = int(w * 0.055)
        gap = int(w * 0.04)
        vpad = int(h * 0.08)
        return info, pad, gap, vpad, w - 2 * pad - gap - info, h - 2 * vpad

    # ---------------------------------------------------------------- Música | Vídeo
    def _set_mode(self, on: bool):
        if hasattr(self.ctl, "set_video_mode"):
            self.ctl.set_video_mode(on)
        self._refresh_video()

    def _video_mode(self) -> bool:
        return bool(getattr(self.ctl, "video_mode", False))

    def _wants_video(self) -> bool:
        """Modo Vídeo e a faixa atual é um vídeo (o clipe trocado ou um vídeo de verdade)."""
        t = self._entry.track if self._entry else None
        return self._video_mode() and has_own_video(t)

    def _decoding_allowed(self) -> bool:
        """Só decodifica vídeo com esta tela visível e a janela não minimizada."""
        win = self.window()
        return self.isVisible() and win is not None and not win.isMinimized()

    def _refresh_video(self):
        t = self._entry.track if self._entry else None
        can = bool(t) and not t.is_episode and not (is_song(t) and t.counterpart is False)
        self.b_video.setEnabled(can)
        self.b_video.setToolTip("" if can else "Sem vídeo")
        self.b_music.setChecked(not self._video_mode())
        self.b_video.setChecked(self._video_mode())
        want = self._wants_video() and self._decoding_allowed()
        if want:
            self._ensure_video()
            if self.follower.vid != t.video_id or not self.follower.active:
                self._show_video(False)  # miniatura até o 1º quadro (sem tela preta)
                self._spinner(True)
                self.follower.start(t.video_id)
        elif self.follower is not None and self.follower.active:
            self.follower.stop()
            self._show_video(False)
            self._spinner(False)
        if not want:
            self._show_video(False)
            self._spinner(False)
        self._layout_cover()

    def _ensure_video(self):
        if self.follower is not None:
            return
        from PySide6.QtMultimediaWidgets import QVideoWidget
        from .. import video
        self.video = QVideoWidget()
        self.video.setStyleSheet("background: transparent;")
        self._stack.addWidget(self.video)
        self.follower = video.VideoFollower(self.ctl, video.resolver(), self.video, parent=self)
        self.follower.first_frame.connect(lambda: (self._show_video(True), self._spinner(False)))
        self.follower.failed.connect(self._video_failed)
        win = self.window()
        if win is not None:
            win.installEventFilter(self)  # minimizar/restaurar liga e desliga o decodificador

    def _video_failed(self):
        self._spinner(False)
        self._show_video(False)
        if self.ctx is not None:
            self.ctx.toast("Não foi possível carregar o vídeo; continuando só com o áudio.")

    def _show_video(self, on: bool):
        self._video_on = on and self.video is not None
        self._stack.setCurrentWidget(self.video if self._video_on else self.cover)

    def _spinner(self, on: bool):
        from . import motion
        sp = getattr(self, "_spin", None)
        if on:
            if sp is None:
                sp = self._spin = motion.Spinner(26, self.stage)
            sp.move((self.stage.width() - sp.width()) // 2, (self.stage.height() - sp.height()) // 2)
            sp.raise_()
            sp.show()
            sp.start()
        elif sp is not None:
            sp.stop()
            sp.hide()

    @property
    def video_showing(self) -> bool:
        return self._video_on and self.isVisible()

    def showEvent(self, e):
        super().showEvent(e)
        self._refresh_video()

    def hideEvent(self, e):
        super().hideEvent(e)
        if self.follower is not None and self.follower.active:
            self.follower.stop()
            self._show_video(False)
            self._spinner(False)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.WindowStateChange:
            self._refresh_video()
        return False

    def _set_src(self, pm):
        from . import motion
        self._src = pm
        self._bg = None
        self._cover_shim.stop()
        anim = self._fs and self._cover_anim
        if anim:  # a foto da capa antiga sobe por cima da nova e some: transição suave entre as duas
            self._cover_anim = False
            motion.ghost_fade(self.cover, self.cover.pixmap(), 520)  # a capa antiga some por cima da nova
        self._layout_cover()
        if anim:
            if self._bg_old is not None and motion.enabled():
                self._mix = 0.0
                motion.animate(self, self._set_mix, 0.0, 1.0, 700, lambda: setattr(self, "_bg_old", None))
        self.update()

    def _set_mix(self, v):
        now = time.monotonic()
        if v < 1.0 and now - self._mix_t < 0.030:  # no máx. ~30 quadros/s: cada quadro repinta a tela inteira
            return
        self._mix_t = now
        self._mix = v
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
        if self._fs:
            info, pad, gap, vpad, area_w, area_h = self._fs_sides()
            self.fs.set_sizes(info, pad, gap, vpad)
            if self._wants_video():  # clipe 16:9 no máximo da área
                w = max(160, min(area_w, int(area_h * 16 / 9), 1000))
                h = int(w * 9 / 16)
            else:
                w = h = max(COVER_MIN, min(area_w, int(area_h * 0.78), 620))  # capa não domina a tela
            self.stage.setFixedSize(w, h)
            self.cover.setFixedSize(w, h)
            if self._src is not None and not self._src.isNull():
                if self._wants_video():
                    self.cover.setPixmap(images.cover(self._src, w, h, 14))
                else:
                    src = self._src
                    if self._blur_on:  # capa desfocada (escolha do botão no canto da capa)
                        s = min(src.width(), src.height())
                        sq = src.copy((src.width() - s) // 2, (src.height() - s) // 2, s, s)
                        n = max(12, w // 16)
                        src = sq.scaled(n, n, Qt.AspectRatioMode.IgnoreAspectRatio,
                                        Qt.TransformationMode.SmoothTransformation)
                        while src.width() < w:  # sobe em passos de 2x: sem blocos aparentes
                            n = min(w, n * 2)
                            src = src.scaled(n, n, Qt.AspectRatioMode.IgnoreAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation)
                    self.cover.setPixmap(images.fit(src, w, 14))
            sp = getattr(self, "_spin", None)
            if sp is not None and sp.isVisible():
                sp.move((w - sp.width()) // 2, (h - sp.height()) // 2)
            rh = int(self.height() * 0.28)  # faixa de baixo da tela, atrás de tudo
            self.eq.setGeometry(0, self.height() - rh, self.width(), rh)
            self.eq.show()
            self.eq.lower()
            self.fs.b_blur.move(w - self.fs.b_blur.width() - 14, 14)
            self.fs.b_blur.raise_()  # sempre por cima da capa/clipe
            return
        self.eq.hide()
        side = self._cover_side()
        if self._wants_video():  # (não depende de estar decodificando: minimizar/voltar não pula de formato)
            # modo Vídeo: palco 16:9 (a miniatura do clipe fica no lugar até o 1º quadro)
            w = max(160, min(VIDEO_MAX_W, self.width() - 60, int(side * 16 / 9) + 160))
            h = int(w * 9 / 16)
            if h > side + 40:
                h = side + 40
                w = int(h * 16 / 9)
            self.stage.setFixedSize(w, h)
            self.cover.setFixedSize(w, h)
            if self._src is not None and not self._src.isNull():
                self.cover.setPixmap(images.cover(self._src, w, h, 12))
        else:
            self.stage.setFixedSize(side, side)
            self.cover.setFixedSize(side, side)
            if self._src is not None and not self._src.isNull():
                self.cover.setPixmap(images.fit(self._src, side, 12))
        sp = getattr(self, "_spin", None)
        if sp is not None and sp.isVisible():
            sp.move((self.stage.width() - sp.width()) // 2, (self.stage.height() - sp.height()) // 2)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._layout_cover()

    def paintEvent(self, e):
        """Fundo: a própria capa bem desfocada, escurecida embaixo para o texto ficar legível."""
        old = self._bg_old
        if self._src is None or self._src.isNull():
            if old is None:
                return
            cur, mix = None, 0.0  # capa nova ainda não chegou: segura o fundo anterior (sem piscar)
        else:
            key = (self._src.cacheKey(), self.width(), self.height())
            if self._bg is None or self._bg_key != key:
                self._bg = images.blurred_small(self._src, self.width(), self.height())  # pequeno: ~1 ms (era ~35)
                self._bg_key = key
            cur, mix = self._bg, self._mix
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)  # o fundo é pequeno: ampliado com suavização
        rect = self.rect()
        if old is not None and mix < 1.0:
            p.setOpacity(0.55)
            p.drawPixmap(rect, old)
        if cur is not None:
            p.setOpacity(0.55 * (mix if old is not None else 1.0))
            p.drawPixmap(rect, cur)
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
        for w in (self.rate_box, self.b_like, self.b_dislike, self.b_save):  # avaliar e salvar: só com conta
            w.setVisible(logged and has)
        self.fs.sync_like()

    def on_like_changed(self, track):
        cur = self._entry.track if self._entry else None
        if track is not None and cur is not None and track.video_id != cur.video_id:
            return
        like = cur.like if cur else None
        self.b_like.setIcon(icon("liked" if like == "LIKE" else "like", 18))
        self.b_like.setToolTip("Remover curtida" if like == "LIKE" else "Curtir")
        self.b_like.setEnabled(bool(cur) and like is not None)
        self.b_dislike.setIcon(icon("disliked" if like == "DISLIKE" else "dislike", 18))
        self.b_dislike.setEnabled(bool(cur) and like is not None)
        self.fs.sync_like()

    def _like(self):
        if self._entry and self.ctx is not None:
            t = self._entry.track
            self.ctx.rate(t, "INDIFFERENT" if t.like == "LIKE" else "LIKE")

    def _dislike(self):
        if self._entry and self.ctx is not None:
            t = self._entry.track
            if t.like == "DISLIKE":
                self.ctx.rate(t, "INDIFFERENT")
            else:
                self.ctx.rate(t, "DISLIKE")
                self.ctl.next()  # como na barra e no YouTube Music: "não gostei" pula a faixa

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
