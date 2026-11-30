"""Miniplayer: janela compacta, sem moldura, opcionalmente sempre no topo (como o do Spotify/Deezer)."""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .. import images
from ..models import best_thumb
from .player_bar import SeekSlider, tool
from .widgets import icon

SIZE = 260


class MiniPlayer(QWidget):
    expand_requested = Signal()

    def __init__(self, ctl, on_top: bool = True, save_pos=None):
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
        if on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.ctl = ctl
        self._save_pos = save_pos
        self.setObjectName("mini")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("YouTube Music Light — mini")
        self.setFixedSize(SIZE, SIZE)
        self._drag: QPoint | None = None
        self._entry = None
        self._src = None      # capa atual (fundo pintado)
        self._bg = None

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 12)
        root.setSpacing(4)
        top = QHBoxLayout()
        top.addStretch(1)
        self.b_pin = tool("panel", "Sempre no topo", 14, True)
        self.b_pin.setChecked(on_top)
        self.b_pin.toggled.connect(self._pin)
        self.b_expand = tool("forward", "Voltar à janela principal (Ctrl+Shift+M)", 14)
        self.b_expand.clicked.connect(self.expand_requested)
        tools = QWidget()
        tools.setObjectName("minitools")
        th = QHBoxLayout(tools)
        th.setContentsMargins(2, 2, 2, 2)
        th.setSpacing(0)
        th.addWidget(self.b_pin)
        th.addWidget(self.b_expand)
        top.addWidget(tools)
        root.addLayout(top)
        root.addStretch(1)
        self.title = QLabel("Nada tocando")
        self.title.setStyleSheet("font-weight:800; font-size:11pt;")
        self.artist = QLabel("")
        self.artist.setStyleSheet("color:#E6DCCB")
        root.addWidget(self.title)
        root.addWidget(self.artist)
        self.slider = SeekSlider()
        root.addWidget(self.slider)
        btns = QHBoxLayout()
        btns.addStretch(1)
        self.b_prev = tool("prev", "Anterior", 18)
        from .player_bar import PlayButton
        self.b_play = PlayButton(42, "Tocar/Pausar")
        self.b_next = tool("next", "Próxima", 18)
        for b_ in (self.b_prev, self.b_play, self.b_next):
            btns.addWidget(b_)
        btns.addStretch(1)
        root.addLayout(btns)

        self.b_prev.clicked.connect(ctl.prev)
        self.b_play.clicked.connect(ctl.toggle)
        self.b_next.clicked.connect(ctl.next)
        self.slider.seek.connect(ctl.seek)
        ctl.track_changed.connect(self.on_track)
        ctl.state_changed.connect(self._on_state)
        ctl.position_changed.connect(lambda ms: None if self.slider.isSliderDown() else self.slider.setValue(ms))
        ctl.duration_changed.connect(lambda ms: self.slider.setRange(0, max(0, ms)))
        if hasattr(ctl, "live_changed"):  # ao vivo: não há posição para escolher
            ctl.live_changed.connect(lambda live: self.slider.setEnabled(not live))
            self.slider.setEnabled(not ctl.live)
        # aberto no meio de uma música: começa já com o estado atual, não espera o próximo evento
        self._on_state(ctl.state)
        self.slider.setRange(0, max(0, ctl._current_duration_ms()))
        self.slider.setValue(ctl.position)

        for keys, fn in (("Space", ctl.toggle), ("Ctrl+Right", ctl.next), ("Ctrl+Left", ctl.prev),
                         ("Ctrl+Shift+M", self.expand_requested.emit), ("Esc", self.expand_requested.emit)):
            QShortcut(QKeySequence(keys), self).activated.connect(fn)
        self.on_track(ctl.current)

    def _on_state(self, s):
        self.b_play.set_state(s)

    def on_track(self, entry):
        self._entry = entry
        t = entry.track if entry else None
        fm = self.title.fontMetrics()
        self.title.setText(fm.elidedText(t.title if t else "Nada tocando", Qt.TextElideMode.ElideRight, 210))
        self.title.setToolTip(t.title if t else "")
        self.artist.setText(t.artist_text if t else "")
        self._src = None
        self._bg = None
        self.update()
        if t:
            url = best_thumb(t.thumbnails, images.px(SIZE))
            vid = t.video_id
            if url:
                images.loader().load(url, lambda pm: (self._entry and self._entry.track.video_id == vid)
                                     and self._set_cover(pm), owner=self)

    def _on_theme(self, _p):
        self.update()

    def _set_cover(self, pm):
        self._src = pm
        self._bg = None
        self.update()

    def paintEvent(self, e):
        """A capa ocupa a janela; degradê escuro na metade de baixo para os controles."""
        from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath
        from .theme import theme
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 18, 18)
        p.setClipPath(path)
        pal = theme().displayed
        if self._src is not None and not self._src.isNull():
            if self._bg is None:
                self._bg = images.cover(self._src, self.width(), self.height())
            p.drawPixmap(0, 0, self._bg)
        else:
            p.fillRect(self.rect(), QColor(pal.bg))
        base = QColor(pal.bg_base)
        clear = QColor(base)
        clear.setAlphaF(0.0)
        dark = QColor(base)
        dark.setAlphaF(0.95)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0.0, clear)
        g.setColorAt(0.38, clear)
        g.setColorAt(0.82, dark)
        g.setColorAt(1.0, dark)
        p.fillRect(self.rect(), g)
        p.end()

    def closeEvent(self, e):
        e.ignore()  # Alt+F4 não pode deixar o app sem nenhuma janela
        self.expand_requested.emit()

    def hideEvent(self, e):
        if self._save_pos:
            self._save_pos(self.pos())
        super().hideEvent(e)

    def _pin(self, on: bool):
        pos = self.pos()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)
        self.move(pos)
        self.show()

    # arrastar a janela sem moldura
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:  # duplo clique volta para a janela principal
            self._drag = None
            self.expand_requested.emit()
