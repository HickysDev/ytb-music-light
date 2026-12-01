"""Janela de entrada na conta, no estilo dos outros diálogos do app. Duas telas:
- boas-vindas: o que a conta libera, "Entrar com o Google", "Continuar sem conta" e a alternativa avançada; com a sessão
  expirada vira "Continuar como <nome>" (conta lembrada);
- andamento: os passos do login (abrir o navegador → entrar no Google → concluir) com cronômetro, "Cancelar" e
  "Tentar de novo" se o navegador demorar."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .. import images
from .dialogs import _Card
from .widgets import icon

BENEFITS = [("library", "Biblioteca e playlists", "Suas playlists, álbuns e artistas salvos"),
            ("liked", "Curtidas e histórico", "Curta músicas; o que você ouve vai para o seu histórico"),
            ("radio", "Início só seu", "Recomendações como no seu YouTube Music")]
STEPS = ["Abrindo seu navegador", "Entre na sua conta Google", "Concluindo o login"]
SLOW_AFTER_S = 25   # sem o passo 2 andar por esse tempo: oferece "Tentar de novo"
GOLD = QColor("#F0CF9C")

EXTRA = """
QLabel#lgheadline { font-size: 16pt; font-weight: 800; background: transparent; }
QLabel#lgsub { color: rgba(246,239,227,0.68); background: transparent; }
QLabel#lgbenefit { font-weight: 700; background: transparent; }
QLabel#lgstep { background: transparent; }
QLabel#lgstep[state="pending"] { color: rgba(246,239,227,0.40); }
QLabel#lgstep[state="current"] { font-weight: 800; }
QLabel#lgstep[state="done"] { color: rgba(246,239,227,0.70); }
QLabel#lgnote { color: rgba(246,239,227,0.45); font-size: 9pt; background: transparent; }
QPushButton#lgbig { background: #F0CF9C; color: #2C2315; border: none; border-radius: 23px; padding: 0 26px;
    font-weight: 800; font-size: 11pt; }
QPushButton#lgbig:hover { background: #F6DDB4; }
QPushButton#lgbig:disabled { background: rgba(240,207,156,0.3); }
QPushButton#lgghost { background: rgba(255,255,255,0.08); color: #F6EFE3; border: none; border-radius: 23px;
    padding: 0 26px; font-weight: 700; }
QPushButton#lgghost:hover { background: rgba(255,255,255,0.15); }
QPushButton#lglink { background: transparent; border: none; color: rgba(246,239,227,0.55); font-size: 9pt; }
QPushButton#lglink:hover { color: #F0CF9C; }
"""


class _StepDot(QWidget):
    """Bolinha do passo: pendente (anel apagado), atual (anel dourado pulsando) ou feito (cheia, com ✓)."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(26, 26)
        self.state = "pending"
        self.phase = False

    def set_state(self, state: str):
        self.state = state
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(3, 3, 20, 20)
        if self.state == "done":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(GOLD)
            p.drawEllipse(r)
            p.setPen(QPen(QColor("#2C2315"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline([self.rect().center() + o for o in (self._pt(-5, 0), self._pt(-1.5, 4), self._pt(5, -3.5))])
        elif self.state == "current":
            c = QColor(GOLD)
            c.setAlpha(255 if self.phase else 150)
            p.setPen(QPen(c, 2.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(r)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawEllipse(QRectF(9, 9, 8, 8))
        else:
            p.setPen(QPen(QColor(246, 239, 227, 70), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(r)
        p.end()

    @staticmethod
    def _pt(x, y):
        from PySide6.QtCore import QPoint
        return QPoint(round(x), round(y))


class LoginDialog(_Card):
    """Sinais: google (entrar), paste (colar cabeçalhos), cancel (desistir do login em andamento), retry."""
    WIDTH = 460
    google = Signal()
    paste = Signal()
    cancel = Signal()
    retry = Signal()

    def __init__(self, parent, name: str | None = None, photo: str | None = None, expired: bool = False):
        super().__init__(parent, "Sessão expirada" if expired else "Entrar")
        self.setStyleSheet(self.styleSheet() + EXTRA)
        self.name, self.expired = name, expired
        self.step = 0
        self.elapsed = 0
        self.pages = [self._build_welcome(photo), self._build_progress()]  # uma visível por vez (altura = a da tela)
        self._page = 0
        for pg in self.pages:
            self.body.addWidget(pg)
        self.pages[1].hide()
        self._pulse = QTimer(self, interval=500)
        self._pulse.timeout.connect(self._on_pulse)
        self._clock = QTimer(self, interval=1000)
        self._clock.timeout.connect(self._on_clock)

    # ---------------------------------------------------------------- telas
    def _label(self, text, obj, wrap=True, align=None):
        lb = QLabel(text)
        lb.setObjectName(obj)
        lb.setWordWrap(wrap)
        if align is not None:
            lb.setAlignment(align)
        return lb

    def _build_welcome(self, photo):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 4, 0, 0)
        v.setSpacing(10)
        center = Qt.AlignmentFlag.AlignHCenter
        self.pic = QLabel()
        self.pic.setFixedSize(72, 72)
        self.pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pic.setStyleSheet("background: transparent;")
        self.pic.setPixmap(icon("app", 64).pixmap(64, 64))
        v.addWidget(self.pic, 0, center)
        if self.expired:
            head, sub = "Sua sessão expirou", "Entre de novo para voltar à sua biblioteca e às suas curtidas."
        else:
            head, sub = "Sua música, na sua conta", "Entre com o Google para usar tudo do YouTube Music."
        v.addWidget(self._label(head, "lgheadline", align=Qt.AlignmentFlag.AlignCenter))
        v.addWidget(self._label(sub, "lgsub", align=Qt.AlignmentFlag.AlignCenter))
        if self.expired:
            self._load_photo(photo)
        else:
            v.addSpacing(4)
            for ic, title, text in BENEFITS:
                row = QHBoxLayout()
                row.setSpacing(14)
                i = QLabel()
                i.setFixedSize(34, 34)
                i.setAlignment(Qt.AlignmentFlag.AlignCenter)
                i.setStyleSheet("background: rgba(240,207,156,0.13); border-radius: 17px;")
                i.setPixmap(icon(ic, 18, "#F0CF9C").pixmap(18, 18))
                col = QVBoxLayout()
                col.setSpacing(0)
                col.addWidget(self._label(title, "lgbenefit", wrap=False))
                col.addWidget(self._label(text, "lgnote"))
                row.addWidget(i)
                row.addLayout(col, 1)
                v.addLayout(row)
        v.addSpacing(8)
        who = f"Continuar como {self.name}" if (self.expired and self.name) else (
            "Entrar de novo" if self.expired else "Entrar com o Google")
        self.b_google = QPushButton(who)
        self.b_google.setObjectName("lgbig")
        self.b_google.setFixedHeight(46)
        self.b_google.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_google.setDefault(True)
        self.b_google.clicked.connect(self.google)
        v.addWidget(self.b_google)
        self.b_skip = QPushButton("Entrar com outra conta" if self.expired else "Continuar sem conta")
        self.b_skip.setObjectName("lgghost")
        self.b_skip.setFixedHeight(46)
        self.b_skip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_skip.clicked.connect(self.google if self.expired else self.reject)
        v.addWidget(self.b_skip)
        self.err = self._label("", "lgnote", align=Qt.AlignmentFlag.AlignCenter)
        self.err.setStyleSheet("color: #FF8F98; background: transparent;")
        self.err.hide()
        v.addWidget(self.err)
        self.b_paste = QPushButton("Entrar colando cabeçalhos (avançado)")
        self.b_paste.setObjectName("lglink")
        self.b_paste.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_paste.clicked.connect(self.paste)
        v.addWidget(self.b_paste, 0, center)
        v.addWidget(self._label("Abre o seu navegador. Só os cookies do YouTube ficam salvos, cifrados neste computador.",
                                "lgnote", align=Qt.AlignmentFlag.AlignCenter))
        return w

    def _build_progress(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 8, 0, 0)
        v.setSpacing(14)
        v.addWidget(self._label("Entrando na sua conta", "lgheadline"))
        self.dots, self.step_labels = [], []
        for text in STEPS:
            row = QHBoxLayout()
            row.setSpacing(12)
            d = _StepDot()
            lb = self._label(text, "lgstep", wrap=False)
            row.addWidget(d)
            row.addWidget(lb, 1)
            v.addLayout(row)
            self.dots.append(d)
            self.step_labels.append(lb)
        v.addSpacing(6)
        self.hint = self._label("", "lgnote")
        v.addWidget(self.hint)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        self.b_retry = QPushButton("Tentar de novo")
        self.b_retry.setObjectName("dlgsmall")
        self.b_retry.setFixedHeight(34)
        self.b_retry.clicked.connect(self.retry)
        self.b_retry.hide()
        self.b_cancel = QPushButton("Cancelar")
        self.b_cancel.setObjectName("dlgghost")
        self.b_cancel.setFixedHeight(38)
        self.b_cancel.clicked.connect(self.reject)
        row.addWidget(self.b_retry)
        row.addWidget(self.b_cancel)
        v.addLayout(row)
        return w

    def _load_photo(self, url):
        if not url:
            return

        def got(pm):
            if not pm.isNull():
                self.pic.setPixmap(images.fit(pm, 72, circle=True))
        images.loader().load(url, got, owner=self.pic)

    def _go(self, index: int):
        """Troca de tela e ajusta a altura da janela à tela atual."""
        self._page = index
        for i, pg in enumerate(self.pages):
            pg.setVisible(i == index)
        self.adjustSize()

    # ---------------------------------------------------------------- estado
    def show_welcome(self, error: str = ""):
        self._pulse.stop()
        self._clock.stop()
        self.err.setText(error)
        self.err.setVisible(bool(error))
        self._go(0)

    def show_progress(self, step: int = 0):
        from ..login import TIMEOUT_S
        self.total = TIMEOUT_S
        self.elapsed = 0
        self._go(1)
        self.b_retry.hide()
        self.set_step(step)
        self._pulse.start()
        self._clock.start()
        self._tick_hint()

    def set_step(self, step: int):
        """0 abrindo o navegador · 1 esperando você entrar · 2 concluindo · 3 tudo pronto."""
        self.step = step
        for i, (d, lb) in enumerate(zip(self.dots, self.step_labels)):
            state = "done" if i < step else ("current" if i == step else "pending")
            d.set_state(state)
            lb.setProperty("state", state)
            lb.style().unpolish(lb)
            lb.style().polish(lb)
        if step >= 3:
            self._pulse.stop()
            self._clock.stop()
            self.hint.setText("Pronto!")
            self.b_retry.hide()
            self.b_cancel.setEnabled(False)

    def _on_pulse(self):
        for d in self.dots:
            d.phase = not d.phase
            if d.state == "current":
                d.update()

    def _on_clock(self):
        self.elapsed += 1
        self._tick_hint()

    def _tick_hint(self):
        left = max(0, getattr(self, "total", 300) - self.elapsed)
        if self.step == 1 and self.elapsed >= SLOW_AFTER_S:
            self.b_retry.show()
            self.hint.setText(f"Não apareceu a janela do navegador? Tente de novo. Expira em {left // 60}:{left % 60:02d}.")
        elif self.step == 1:
            self.hint.setText(f"Entre na janela que abriu. Expira em {left // 60}:{left % 60:02d}.")
        elif self.step == 0:
            self.hint.setText("Isso leva alguns segundos…")
        else:
            self.hint.setText("Quase lá…")

    def in_progress(self) -> bool:
        return self._page == 1 and self.step < 3
