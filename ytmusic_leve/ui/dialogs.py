"""Janelas de diálogo do app, no mesmo estilo (cartão escuro de cantos arredondados, sem a barra do sistema):
PlaylistDialog (nova/editar playlist) e confirm() (confirmação, com botão de alerta para excluir)."""
from __future__ import annotations

from PySide6.QtCore import QBuffer, QIODevice, QPoint, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QDialog, QFileDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from .widgets import ImageView, icon

PRIVACY = [("PRIVATE", "Particular", "Só você vê", "lock"), ("UNLISTED", "Não listada", "Quem tiver o link", "link"),
           ("PUBLIC", "Pública", "Qualquer pessoa", "globe")]
NAME_MAX = 150
DESC_MAX = 5000
COVER_MIN = 360    # limite do YouTube: imagem quadrada com pelo menos 360 x 360 px
COVER_MAX = 1080   # reduz imagens grandes (o arquivo enviado fica leve)


def prepare_cover(path: str) -> bytes:
    """Lê a imagem escolhida, recorta o quadrado central e devolve um JPEG pronto para enviar ao YouTube.
    ValueError (com texto para o usuário) se não abrir ou for pequena demais."""
    img = QImage(path)
    if img.isNull():
        raise ValueError("Não foi possível abrir essa imagem.")
    side = min(img.width(), img.height())
    if side < COVER_MIN:
        raise ValueError(f"A imagem precisa ter pelo menos {COVER_MIN} × {COVER_MIN} pixels.")
    img = img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)
    if side > COVER_MAX:
        img = img.scaled(COVER_MAX, COVER_MAX, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    img = img.convertToFormat(QImage.Format.Format_RGB32)  # JPEG não tem transparência
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "JPG", 92)
    return bytes(buf.data())


QSS = """
QFrame#dlgcard { background: #2C2315; border: 1px solid rgba(240,207,156,0.22); border-radius: 18px; }
QLabel#dlgtitle { font-size: 14pt; font-weight: 800; background: transparent; }
QLabel#dlglabel { color: rgba(246,239,227,0.62); font-weight: 700; font-size: 9pt; background: transparent; }
QLabel#dlgcount { color: rgba(246,239,227,0.4); font-size: 9pt; background: transparent; }
QLabel#dlgtext { color: rgba(246,239,227,0.82); background: transparent; }
QLineEdit#dlgfield, QPlainTextEdit#dlgfield { background: rgba(255,255,255,0.07); border: 1px solid transparent;
    border-radius: 12px; padding: 10px 14px; selection-background-color: rgba(240,207,156,0.4); }
QLineEdit#dlgfield:focus, QPlainTextEdit#dlgfield:focus { border: 1px solid rgba(240,207,156,0.75);
    background: rgba(255,255,255,0.09); }
QPushButton#dlgclose { background: transparent; border: none; border-radius: 16px; padding: 0; }
QPushButton#dlgclose:hover { background: rgba(255,255,255,0.12); }
QPushButton#dlgopt { background: rgba(255,255,255,0.06); border: 1px solid transparent; border-radius: 12px;
    padding: 8px 10px; text-align: left; font-weight: 700; }
QPushButton#dlgopt:hover { background: rgba(255,255,255,0.11); }
QPushButton#dlgopt:checked { background: rgba(240,207,156,0.16); border: 1px solid rgba(240,207,156,0.7); }
QPushButton#dlgsmall { background: rgba(255,255,255,0.09); border: none; border-radius: 15px; padding: 0 16px;
    font-weight: 700; }
QPushButton#dlgsmall:hover { background: rgba(255,255,255,0.16); }
QPushButton#dlglink { background: transparent; border: none; color: rgba(246,239,227,0.6); text-align: left;
    padding: 0 4px; }
QPushButton#dlglink:hover { color: #F0CF9C; }
QLabel#dlgerror { color: #FF8F98; background: transparent; font-size: 9pt; }
QPushButton#dlgghost { background: transparent; border: none; border-radius: 19px; padding: 0 18px; font-weight: 700;
    color: rgba(246,239,227,0.85); }
QPushButton#dlgghost:hover { background: rgba(255,255,255,0.1); }
QPushButton#dlgok { background: #F0CF9C; color: #2C2315; border: none; border-radius: 19px; padding: 0 24px;
    font-weight: 800; }
QPushButton#dlgok:hover { background: #F6DDB4; }
QPushButton#dlgok:disabled { background: rgba(240,207,156,0.25); color: rgba(44,35,21,0.55); }
QPushButton#dlgdanger { background: #E8636F; color: #FFFFFF; border: none; border-radius: 19px; padding: 0 24px;
    font-weight: 800; }
QPushButton#dlgdanger:hover { background: #F07882; }
"""


class _Card(QDialog):
    """Base: janela sem a barra do sistema, cartão arredondado com sombra, arrastável pelo cabeçalho, Esc fecha."""
    WIDTH = 520

    def __init__(self, parent, title: str):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setWindowTitle(title)
        self.setStyleSheet(QSS)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 22, 22, 26)  # folga para a sombra
        self.card = QFrame()
        self.card.setObjectName("dlgcard")
        sh = QGraphicsDropShadowEffect(self.card)
        sh.setBlurRadius(40)
        sh.setOffset(0, 10)
        sh.setColor(QColor(0, 0, 0, 150))
        self.card.setGraphicsEffect(sh)
        outer.addWidget(self.card)
        self.body = QVBoxLayout(self.card)
        self.body.setContentsMargins(26, 20, 26, 22)
        self.body.setSpacing(14)
        head = QHBoxLayout()
        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("dlgtitle")
        head.addWidget(self.title_lbl, 1)
        close = QPushButton()
        close.setObjectName("dlgclose")
        close.setFixedSize(32, 32)
        close.setIcon(icon("close", 16))
        close.setIconSize(QSize(16, 16))
        close.setToolTip("Fechar (Esc)")
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self.reject)
        head.addWidget(close)
        self.body.addLayout(head)
        self.setFixedWidth(self.WIDTH + 44)
        self._drag = None

    def buttons(self, ok_text: str, danger: bool = False) -> tuple[QPushButton, QPushButton]:
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        cancel = QPushButton("Cancelar")
        cancel.setObjectName("dlgghost")
        ok = QPushButton(ok_text)
        ok.setObjectName("dlgdanger" if danger else "dlgok")
        for b in (cancel, ok):
            b.setFixedHeight(38)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            row.addWidget(b)
        cancel.clicked.connect(self.reject)
        ok.clicked.connect(self.accept)
        ok.setDefault(True)
        self.body.addSpacing(4)
        self.body.addLayout(row)
        return ok, cancel

    # ---- arrastar pelo cabeçalho
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and e.position().y() < 90:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        p = self.parentWidget()
        if p is not None:  # centralizado na janela do app
            w = p.window()
            c = w.mapToGlobal(QPoint(w.width() // 2, w.height() // 2))
            self.move(c.x() - self.width() // 2, c.y() - self.height() // 2)


def _labeled(layout: QVBoxLayout, text: str, widget: QWidget, counter: QLabel | None = None):
    row = QHBoxLayout()
    lb = QLabel(text.upper())
    lb.setObjectName("dlglabel")
    row.addWidget(lb)
    row.addStretch(1)
    if counter is not None:
        row.addWidget(counter)
    box = QVBoxLayout()
    box.setSpacing(6)
    box.addLayout(row)
    box.addWidget(widget)
    layout.addLayout(box)


class PlaylistDialog(_Card):
    """Nova playlist / Editar playlist. values() -> (título, descrição, privacidade)."""

    def __init__(self, parent, title, name="", desc="", privacy="PRIVATE", cover=False, cover_url=None):
        """cover=True (só ao editar): mostra a seção "Foto"; cover_url é a capa atual."""
        super().__init__(parent, title)
        creating = title.lower().startswith("nova")
        self.cover_bytes: bytes | None = None  # nova foto escolhida (JPEG), ainda não enviada
        self.cover_reset = False               # voltar à capa automática
        if cover:
            self._cover_section(cover_url)
        self.name = QLineEdit(name)
        self.name.setObjectName("dlgfield")
        self.name.setMaxLength(NAME_MAX)
        self.name.setPlaceholderText("Dê um nome para a playlist")
        self.name.setFixedHeight(44)
        self.n_count = QLabel()
        self.n_count.setObjectName("dlgcount")
        _labeled(self.body, "Título", self.name, self.n_count)
        self.desc = QPlainTextEdit(desc)
        self.desc.setObjectName("dlgfield")
        self.desc.setPlaceholderText("Adicione uma descrição (opcional)")
        self.desc.setFixedHeight(96)
        self.d_count = QLabel()
        self.d_count.setObjectName("dlgcount")
        _labeled(self.body, "Descrição", self.desc, self.d_count)
        # privacidade: três opções lado a lado (no lugar da caixa de seleção)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self._opts = {}
        for key, label, hint, ic in PRIVACY:
            b = QPushButton(f"  {label}\n  {hint}")
            b.setObjectName("dlgopt")
            b.setCheckable(True)
            b.setIcon(icon(ic, 20))
            b.setIconSize(QSize(20, 20))
            b.setFixedHeight(54)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(hint)
            self.group.addButton(b)
            self._opts[key] = b
            row.addWidget(b, 1)
        holder = QWidget()
        holder.setLayout(row)
        _labeled(self.body, "Privacidade", holder)
        self._opts[privacy if privacy in self._opts else "PRIVATE"].setChecked(True)
        self.ok, _ = self.buttons("Criar" if creating else "Salvar")
        self.name.textChanged.connect(self._refresh)
        self.desc.textChanged.connect(self._refresh)
        self.name.returnPressed.connect(lambda: self.ok.isEnabled() and self.accept())
        self._refresh()
        self.name.setFocus()
        self.name.selectAll()

    def _cover_section(self, url):
        row = QHBoxLayout()
        row.setSpacing(14)
        self.cover_view = ImageView(76, radius=12)
        if url:
            self.cover_view.load(url)
        row.addWidget(self.cover_view)
        col = QVBoxLayout()
        col.setSpacing(4)
        col.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.b_cover = QPushButton("Trocar foto…")
        self.b_cover.setObjectName("dlgsmall")
        self.b_cover.setFixedHeight(30)
        self.b_cover.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_cover.clicked.connect(self.choose_cover)
        self.b_reset = QPushButton("Voltar à capa automática")
        self.b_reset.setObjectName("dlglink")
        self.b_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_reset.clicked.connect(self.reset_cover)
        hint = QLabel(f"Quadrada, mínimo {COVER_MIN} × {COVER_MIN} px. Vale também no YouTube Music.")
        hint.setObjectName("dlgcount")
        self.cover_err = QLabel()
        self.cover_err.setObjectName("dlgerror")
        self.cover_err.setWordWrap(True)
        self.cover_err.hide()
        top = QHBoxLayout()
        top.addWidget(self.b_cover)
        top.addWidget(self.b_reset)
        top.addStretch(1)
        col.addLayout(top)
        col.addWidget(hint)
        col.addWidget(self.cover_err)
        row.addLayout(col, 1)
        holder = QWidget()
        holder.setLayout(row)
        _labeled(self.body, "Foto", holder)

    def _show_cover_error(self, msg: str):
        self.cover_err.setText(msg)
        self.cover_err.setVisible(bool(msg))

    def set_cover(self, jpeg: bytes):
        """Usa `jpeg` como a nova foto (mostra a prévia; o envio é feito por quem abriu o diálogo)."""
        pm = QPixmap()
        pm.loadFromData(jpeg)
        self.cover_bytes, self.cover_reset = jpeg, False
        self.cover_view.set_pixmap(pm, animate=False)
        self._show_cover_error("")

    def choose_cover(self):
        path, _ = QFileDialog.getOpenFileName(self, "Escolher foto da playlist", "",
                                              "Imagens (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        try:
            self.set_cover(prepare_cover(path))
        except ValueError as e:
            self._show_cover_error(str(e))

    def reset_cover(self):
        self.cover_bytes, self.cover_reset = None, True
        self.cover_view.clear()
        self._show_cover_error("A capa volta a ser a da primeira faixa ao salvar.")

    def _refresh(self):
        text = self.desc.toPlainText()
        if len(text) > DESC_MAX:  # limite da descrição
            self.desc.blockSignals(True)
            self.desc.setPlainText(text[:DESC_MAX])
            self.desc.blockSignals(False)
            text = text[:DESC_MAX]
        self.n_count.setText(f"{len(self.name.text())}/{NAME_MAX}")
        self.d_count.setText(f"{len(text)}/{DESC_MAX}")
        self.ok.setEnabled(bool(self.name.text().strip()))

    @property
    def privacy_key(self) -> str:
        return next((k for k, b in self._opts.items() if b.isChecked()), "PRIVATE")

    def values(self):
        return self.name.text().strip(), self.desc.toPlainText().strip(), self.privacy_key


class ConfirmDialog(_Card):
    WIDTH = 440

    def __init__(self, parent, title, text, ok_text="Confirmar", danger=False):
        super().__init__(parent, title)
        lb = QLabel(text)
        lb.setObjectName("dlgtext")
        lb.setWordWrap(True)
        self.body.addWidget(lb)
        self.ok, self.cancel = self.buttons(ok_text, danger)
        self.cancel.setDefault(not danger)  # excluir: Enter não confirma sozinho


def confirm(parent, title: str, text: str, ok_text: str = "Confirmar", danger: bool = False) -> bool:
    """Confirmação no estilo do app. True = o usuário confirmou."""
    return ConfirmDialog(parent, title, text, ok_text, danger).exec() == QDialog.DialogCode.Accepted
