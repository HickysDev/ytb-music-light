from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QSlider, QToolButton, QVBoxLayout, QWidget

from .. import images
from ..models import best_thumb, fmt_time
from .widgets import ClickLabel, ImageView, LinkLabel, icon, placeholder


def tool(name, tip, size=20, checkable=False):
    b = QToolButton()
    b.setIcon(icon(name, size))
    b.setIconSize(QSize(size, size))
    b.setToolTip(tip)
    b.setCheckable(checkable)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


class SeekSlider(QSlider):
    """Slider que pula para onde se clica (em vez de andar por páginas)."""
    seek = Signal(int)

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sliderReleased.connect(lambda: self.seek.emit(self.value()))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.maximum() > 0:
            v = self.minimum() + (self.maximum() - self.minimum()) * e.position().x() / max(1, self.width())
            self.setValue(int(v))
            self.setSliderDown(True)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.isSliderDown() and self.maximum() > 0:
            x = min(max(0.0, e.position().x()), self.width())
            self.setValue(int(self.maximum() * x / max(1, self.width())))
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.isSliderDown():
            self.setSliderDown(False)  # emite sliderReleased -> seek (uma vez só)
            e.accept()
            return
        super().mouseReleaseEvent(e)


class PlayButton(QToolButton):
    """Play/pausa que pinta o próprio círculo e, carregando, um arco em volta (dentro do botão)."""

    def __init__(self, size=44, tip=""):
        super().__init__()
        self.setFixedSize(size, size)
        self.setToolTip(tip)
        self.setObjectName("playbtn")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.loading = False
        self.playing = False

    def set_state(self, state: str):
        self.loading = state == "loading"
        self.playing = state in ("playing", "loading")
        self.update()

    def _motion_tick(self):
        from . import motion
        if not (self.loading and motion.on_screen(self)):
            return False
        self.update()
        return True

    def paintEvent(self, e):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QPainter
        from . import motion
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.width()
        inner = s - 8
        off = (s - inner) / 2
        hover = self.underMouse() and self.isEnabled()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF" if hover else "#F6EFE3") if self.isEnabled() else QColor(246, 239, 227, 90))
        p.drawEllipse(QRectF(off, off, inner, inner))
        ic = icon("pause" if self.playing and not self.loading else "play", int(inner * 0.5), "#2C2315")
        isz = int(inner * 0.5)
        ic.paint(p, int((s - isz) / 2), int((s - isz) / 2), isz, isz)
        if self.loading:
            from .theme import theme
            motion.draw_arc(p, QRectF(1.5, 1.5, s - 3, s - 3), QColor(theme().current.accent), 2.5)
        p.end()
        if self.loading and motion.enabled() and motion.on_screen(self):
            motion.ticker().want(self)


class PlayerBar(QWidget):
    toggle_panel = Signal()

    def _is_control(self, pos) -> bool:
        """Botões, barra de tempo/volume e links (título/artista) têm ação própria."""
        from PySide6.QtWidgets import QAbstractButton, QAbstractSlider
        w = self.childAt(pos)
        while w is not None and w is not self:
            if isinstance(w, (QAbstractButton, QAbstractSlider, ClickLabel, LinkLabel)):
                return True
            w = w.parentWidget()
        return False

    def mouseReleaseEvent(self, e):
        if (e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint())
                and not self._is_control(e.position().toPoint())):
            self.ctx.toggle_now_playing()
        super().mouseReleaseEvent(e)

    def contextMenuEvent(self, e):
        """Botão direito na barra (fora dos controles): menu da faixa atual."""
        from PySide6.QtWidgets import QAbstractButton, QAbstractSlider
        w = self.childAt(e.pos())
        while w is not None and w is not self:
            if isinstance(w, (QAbstractButton, QAbstractSlider)):
                e.accept()  # controles não têm menu; o evento não sobe
                return
            w = w.parentWidget()
        e.accept()
        if self._entry is not None:
            self.ctx.track_menu(self._entry.track, e.globalPos())

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if obj is self.b_mute and e.type() == QEvent.Type.Wheel:  # roda no botão de volume ajusta o volume
            dy = e.angleDelta().y()
            if dy:  # roda horizontal/touchpad de lado não mexe no volume
                self.ctl.set_volume(max(0, min(100, self.ctl.volume + (5 if dy > 0 else -5))))
            return True
        return super().eventFilter(obj, e)

    def __init__(self, ctx, ctl):
        super().__init__()
        self.ctx, self.ctl = ctx, ctl
        self.setObjectName("playerbar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(88)
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 8, 14, 8)

        # esquerda: capa + título/artista
        left = QHBoxLayout()
        self.cover = ImageView(56, radius=8)
        left.addWidget(self.cover)
        txt = QVBoxLayout()
        txt.setSpacing(2)
        self.title = ClickLabel("")
        self.title.setStyleSheet("font-weight:600")
        self.title.clicked.connect(self._go_album)
        self.artist = LinkLabel()  # cada artista e o álbum abrem a página deles
        self.artist.navigate.connect(lambda kind, ident: ctx.navigate(kind, ident))
        txt.addStretch(1)
        txt.addWidget(self.title)
        txt.addWidget(self.artist)
        txt.addStretch(1)
        left.addLayout(txt, 1)
        self.b_like = tool("like", "Curtir", 18)
        self.b_dislike = tool("dislike", "Não gostei (pula a faixa)", 18)
        self.b_like.clicked.connect(self._like)
        self.b_dislike.clicked.connect(self._dislike)
        left.addWidget(self.b_dislike)
        left.addWidget(self.b_like)
        lw = QWidget()
        lw.setLayout(left)
        lw.setFixedWidth(340)
        h.addWidget(lw)

        # centro: controles + barra de tempo
        mid = QVBoxLayout()
        mid.setSpacing(2)
        btns = QHBoxLayout()
        btns.addStretch(1)
        self.b_shuffle = tool("shuffle", "Aleatório", 18, True)
        self.b_prev = tool("prev", "Anterior (Ctrl+←)")
        self.b_play = PlayButton(44, "Tocar/Pausar (Espaço)")
        self.b_next = tool("next", "Próxima (Ctrl+→)")
        self.b_repeat = tool("repeat", "Repetir", 18, True)
        for b in (self.b_shuffle, self.b_prev, self.b_play, self.b_next, self.b_repeat):
            btns.addWidget(b)
        btns.addStretch(1)
        mid.addLayout(btns)
        trow = QHBoxLayout()
        self.t_pos = QLabel("0:00")
        self.t_pos.setObjectName("muted")
        self.t_dur = QLabel("0:00")
        self.t_dur.setObjectName("muted")
        self.slider = SeekSlider()
        trow.addWidget(self.t_pos)
        trow.addWidget(self.slider, 1)
        trow.addWidget(self.t_dur)
        mid.addLayout(trow)
        h.addLayout(mid, 1)

        # direita: volume + painel
        right = QHBoxLayout()
        self.b_mute = tool("volume", "Mudo (roda do mouse: volume)")
        self.b_mute.installEventFilter(self)
        self.vol = QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setFixedWidth(100)
        self.vol.setToolTip("Volume (Ctrl+↑/↓ ou roda do mouse)")
        self.vol.setProperty("wheel_ok", True)  # a roda muda o volume (nos outros sliders ela rola a página)
        self.b_speed = QToolButton()
        self.b_speed.setToolTip("Velocidade do podcast")
        self.b_speed.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        from PySide6.QtWidgets import QMenu
        sm = QMenu(self.b_speed)
        for r in (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0):
            sm.addAction(f"{r:g}x", lambda r=r: ctl.set_episode_rate(r))
        self.b_speed.setMenu(sm)
        self.b_speed.hide()
        self.b_sleep = QToolButton()
        self.b_sleep.setIcon(icon("timer", 18))
        self.b_sleep.setToolTip("Timer de desligamento")
        self.b_sleep.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.b_sleep.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        tm = QMenu(self.b_sleep)
        for m in (5, 15, 30, 45, 60):
            tm.addAction(f"{m} minutos", lambda m=m: ctl.set_sleep_minutes(m))
        tm.addAction("Fim da faixa", ctl.set_sleep_end_of_track)
        tm.addSeparator()
        self.a_sleep_cancel = tm.addAction("Desligar timer", ctl.cancel_sleep)
        self.b_sleep.setMenu(tm)
        self.b_mini = tool("mini", "Miniplayer (Ctrl+Shift+M)", 18)
        self.b_mini.clicked.connect(lambda: ctx.toggle_mini())
        self.b_panel = tool("queue", "Fila, letra e relacionados", 20, True)
        self.b_panel.setChecked(True)
        right.addWidget(self.b_sleep)
        right.addWidget(self.b_speed)
        right.addWidget(self.b_mute)
        right.addWidget(self.vol)
        right.addSpacing(8)
        right.addWidget(self.b_mini)
        right.addWidget(self.b_panel)
        rw = QWidget()
        rw.setLayout(right)
        rw.setFixedWidth(380)
        h.addWidget(rw)

        self.b_play.clicked.connect(ctl.toggle)
        self.b_prev.clicked.connect(ctl.prev)
        self.b_next.clicked.connect(ctl.next)
        self.b_shuffle.clicked.connect(ctl.toggle_shuffle)
        self.b_repeat.clicked.connect(ctl.cycle_repeat)
        self.b_mute.clicked.connect(ctl.toggle_mute)
        self.vol.valueChanged.connect(lambda v: v != ctl.volume and ctl.set_volume(v))
        self.slider.seek.connect(ctl.seek)
        self.b_panel.clicked.connect(self.toggle_panel)

        ctl.track_changed.connect(self.on_track)
        ctl.state_changed.connect(self.on_state)
        ctl.position_changed.connect(self.on_pos)
        ctl.duration_changed.connect(self.on_dur)
        ctl.modes_changed.connect(self.on_modes)
        ctl.volume_changed.connect(self.on_volume)
        ctl.rate_changed.connect(lambda r: self.b_speed.setText(f"{r:g}x"))
        ctl.sleep_changed.connect(self.on_sleep)
        self.on_sleep(None)
        self.cover.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cover.setToolTip("Tocando agora")
        self.setToolTip("Clique para abrir Tocando agora")
        self.b_speed.setText(f"{ctl.episode_rate:g}x")
        self._entry = None
        self._logged = False
        self.set_logged(False)
        self.on_modes()
        from .theme import theme
        theme().changed.connect(self._on_theme)
        self.on_volume(ctl.volume, ctl.muted)
        self.on_track(None)

    def on_track(self, entry):
        self._entry = entry
        t = entry.track if entry else None
        self.title.setText(t.title if t else "Nada tocando")
        self.title.setToolTip(t.title if t else "")
        self.artist.set_track(t) if t else self.artist.set_plain("")
        self.cover.clear()
        if t:
            self.cover.load(best_thumb(t.thumbnails, images.px(56)))
        for b in (self.b_play, self.b_next, self.b_prev):
            b.setEnabled(bool(t))
        self.b_speed.setVisible(bool(t and t.is_episode))
        self.b_speed.setText(f"{self.ctl.episode_rate:g}x")
        self.on_like_changed(t)
        if t and self._logged and t.like is None and not t.is_episode:
            vid = t.video_id

            def got(status, t=t):
                t.like = status if status in ("LIKE", "DISLIKE", "INDIFFERENT") else "INDIFFERENT"
                sig = getattr(self.ctx, "like_changed", None)  # avisa também o Tocando agora
                if sig is not None:
                    sig.emit(t)
                else:
                    self.on_like_changed(t)
            from .. import dispatcher
            dispatcher.run_async(self.ctx.api.like_status, vid, on_ok=got,
                                 on_err=lambda e: self.ctx.handle_error(e, quiet=True),
                                 guard=lambda: self._entry is not None and self._entry.track.video_id == vid)

    def on_sleep(self, remaining):
        from ..models import fmt_time
        if remaining is None:
            self.b_sleep.setText("")
            self.b_sleep.setToolTip("Timer de desligamento")
        elif remaining == "track":
            self.b_sleep.setText("fim")
            self.b_sleep.setToolTip("Para no fim desta faixa")
        else:
            self.b_sleep.setText(fmt_time(remaining))
            self.b_sleep.setToolTip(f"Pausa em {fmt_time(remaining)}")
        self.a_sleep_cancel.setEnabled(remaining is not None)

    def set_logged(self, logged: bool):
        self._logged = logged
        self.b_like.setVisible(logged)
        self.b_dislike.setVisible(logged)
        if logged and self._entry:
            self.on_track(self._entry)

    def on_like_changed(self, track):
        cur = self._entry.track if self._entry else None
        if track is not None and cur is not None and track.video_id != cur.video_id:
            return
        like = cur.like if cur else None
        self.b_like.setIcon(icon("liked" if like == "LIKE" else "like", 18))
        self.b_dislike.setIcon(icon("disliked" if like == "DISLIKE" else "dislike", 18))
        self.b_like.setEnabled(bool(cur) and like is not None)
        self.b_dislike.setEnabled(bool(cur) and like is not None)

    def _like(self):
        if self._entry:
            t = self._entry.track
            liking = t.like != "LIKE"
            self.ctx.rate(t, "INDIFFERENT" if t.like == "LIKE" else "LIKE")
            if liking:
                from PySide6.QtCore import QSize
                from . import motion
                motion.animate(self.b_like, lambda v: self.b_like.setIconSize(QSize(int(v), int(v))), 24, 18, 150,
                               lambda: self.b_like.setIconSize(QSize(18, 18)))

    def _dislike(self):
        if self._entry:
            t = self._entry.track
            if t.like == "DISLIKE":
                self.ctx.rate(t, "INDIFFERENT")
            else:
                self.ctx.rate(t, "DISLIKE")
                self.ctl.next()  # como no YouTube Music: "não gostei" pula a faixa

    def _on_theme(self, _p):
        self.on_modes()

    def on_state(self, s):
        self.b_play.set_state(s)
        self.b_play.setToolTip("Carregando…" if s == "loading" else "Tocar/Pausar (Espaço)")
        if s == "loading" and self._entry:
            self.artist.set_plain("Carregando…")
        elif self._entry:
            self.artist.set_track(self._entry.track)

    _pos_ms = 0

    def on_pos(self, ms):
        self._pos_ms = ms
        if not self.slider.isSliderDown():
            self.slider.setValue(ms)
        self.t_pos.setText(fmt_time(ms / 1000))

    def on_dur(self, ms):
        self.slider.setRange(0, max(0, ms))
        if not self.slider.isSliderDown():  # a posição pode ter chegado antes (fila restaurada): reaplica
            self.slider.setValue(self._pos_ms)
        self.t_dur.setText(fmt_time(ms / 1000) if ms else "--:--")

    def on_modes(self):
        q = self.ctl.queue
        self.b_shuffle.setChecked(q.shuffle)
        self.b_repeat.setChecked(q.repeat != "off")
        from .theme import theme
        acc = theme().current.accent
        self.b_repeat.setIcon(icon("repeat1" if q.repeat == "one" else "repeat", 18,
                                   acc if q.repeat != "off" else "#F6EFE3"))
        self.b_shuffle.setIcon(icon("shuffle", 18, acc if q.shuffle else "#F6EFE3"))
        self.b_repeat.setToolTip({"off": "Repetir: desligado", "all": "Repetir: todas", "one": "Repetir: uma"}[q.repeat])

    def on_volume(self, v, muted):
        if self.vol.value() != v:
            self.vol.blockSignals(True)
            self.vol.setValue(v)
            self.vol.blockSignals(False)
        self.b_mute.setIcon(icon("mute" if muted or v == 0 else "volume", 20))

    def _go_artist(self):
        if self._entry:
            arts = [a for a in self._entry.track.artists if a.get("id")]
            if arts:
                self.ctx.navigate("podcast" if arts[0]["id"].startswith("MPSP") else "artist", arts[0]["id"])

    def _go_album(self):
        if self._entry and self._entry.track.album and self._entry.track.album.get("id"):
            self.ctx.navigate("album", self._entry.track.album["id"])
