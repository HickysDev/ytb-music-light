"""Menus de contexto (botão direito e ⋮) no estilo do YouTube Music: cabeçalho com a capa, ícone em cada ação,
grupos separados por linhas, cantos arredondados e sombra. `StyledMenu` é um QMenu comum (a API é a mesma), então os
testes e o resto do app não mudam."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QVBoxLayout, QWidget, QWidgetAction

from .widgets import ImageView, icon

TEXT = "#F6EFE3"
DANGER = "#FF8F98"

MENU_QSS = """
QMenu#ctxmenu { background: #2C2315; border: 1px solid rgba(240,207,156,0.22); border-radius: 14px; padding: 8px; }
QMenu#ctxmenu::item { padding: 8px 22px 8px 12px; margin: 1px 0; border-radius: 9px; min-width: 190px; }
QMenu#ctxmenu::item:selected { background: rgba(240,207,156,0.16); }
QMenu#ctxmenu::item:disabled { color: rgba(246,239,227,0.35); }
QMenu#ctxmenu::icon { padding-left: 8px; }
QMenu#ctxmenu::separator { height: 1px; background: rgba(255,255,255,0.09); margin: 6px 10px; }
QMenu#ctxmenu::right-arrow { margin-right: 8px; }
"""


class StyledMenu(QMenu):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ctxmenu")
        # cantos arredondados de verdade (sem o retângulo escuro atrás) e sombra do sistema desligada
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(MENU_QSS)
        self.setToolTipsVisible(True)

    # ---- itens
    def act(self, icon_name: str | None, text: str, fn=None, danger: bool = False, enabled: bool = True,
            tip: str | None = None) -> QAction:
        """Ação com ícone. danger: tom de alerta (excluir/remover)."""
        a = QAction(text, self)
        if icon_name:
            a.setIcon(icon(icon_name, 18, DANGER if danger else TEXT))
        if fn is not None:
            a.triggered.connect(lambda _c=False: fn())
        a.setEnabled(enabled)
        if tip:
            a.setToolTip(tip)
        self.addAction(a)
        if danger:
            a.setProperty("danger", True)
        return a

    def sub(self, icon_name: str | None, text: str) -> "StyledMenu":
        m = StyledMenu(self)
        m.setTitle(text)
        if icon_name:
            m.setIcon(icon(icon_name, 18, TEXT))
        self.addMenu(m)
        return m

    def header(self, title: str, subtitle: str = "", url: str | None = None, circle: bool = False):
        """Capa pequena + título + subtítulo no topo (não é clicável)."""
        w = QWidget()
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        lay = QHBoxLayout(w)
        lay.setContentsMargins(10, 6, 14, 6)
        lay.setSpacing(12)
        img = ImageView(44, circle=circle, radius=8)
        if url:
            img.load(url)
        lay.addWidget(img)
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel(title)
        t.setStyleSheet(f"color: {TEXT}; font-weight: 700; background: transparent;")
        t.setText(t.fontMetrics().elidedText(title, Qt.TextElideMode.ElideRight, 240))
        t.setToolTip(title)
        col.addWidget(t)
        if subtitle:
            s = QLabel()
            s.setStyleSheet("color: rgba(246,239,227,0.6); font-size: 9pt; background: transparent;")
            s.setText(s.fontMetrics().elidedText(subtitle, Qt.TextElideMode.ElideRight, 240))
            col.addWidget(s)
        lay.addLayout(col)
        wa = QWidgetAction(self)
        wa.setDefaultWidget(w)
        wa.setEnabled(False)  # só mostra: não seleciona nem fecha o menu
        self.addAction(wa)
        self.addSeparator()
        return wa

    def row(self, title: str, subtitle: str = "", url: str | None = None, fn=None, text: str | None = None,
            plus: bool = False) -> QWidgetAction:
        """Linha com miniatura (36 px) + nome — para listas de playlists. `text` é o rótulo da ação (testes/teclado)."""
        w = _Row(title, subtitle, url, plus)
        wa = QWidgetAction(self)
        wa.setDefaultWidget(w)
        wa.setText(text or title)
        if fn is not None:
            wa.triggered.connect(lambda _c=False: fn())
        w.clicked.connect(lambda: (self._close_all(), wa.trigger()))
        self.addAction(wa)
        return wa

    def _close_all(self):
        m = self
        while isinstance(m.parent(), QMenu):
            m = m.parent()
        m.close()

    def popup_at(self, pos: QPoint):
        self.exec(pos)


class _Row(QWidget):
    """Linha clicável (miniatura + texto) dentro de um menu; realça com o mouse."""
    from PySide6.QtCore import Signal as _Signal
    clicked = _Signal()

    def __init__(self, title, subtitle, url, plus=False):
        super().__init__()
        self.setObjectName("menurow")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(52)
        self.setMinimumWidth(250)
        self._hover = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 14, 6)
        lay.setSpacing(12)
        if plus:
            tile = QLabel()
            tile.setFixedSize(40, 40)
            tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tile.setPixmap(icon("queueadd", 22, "#F0CF9C").pixmap(22, 22))
            tile.setStyleSheet("background: rgba(240,207,156,0.14); border-radius: 8px;")
            lay.addWidget(tile)
        else:
            img = ImageView(40, radius=8)
            if url:
                img.load(url)
            lay.addWidget(img)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        t = QLabel()
        t.setStyleSheet(f"color: {TEXT}; font-weight: 600; background: transparent;")
        t.setText(t.fontMetrics().elidedText(title, Qt.TextElideMode.ElideRight, 230))
        t.setToolTip(title)
        col.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setStyleSheet("color: rgba(246,239,227,0.55); font-size: 9pt; background: transparent;")
            col.addWidget(s)
        lay.addLayout(col, 1)

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        from PySide6.QtGui import QPainter
        if self._hover:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(240, 207, 156, 40))
            p.drawRoundedRect(self.rect().adjusted(0, 1, 0, -1), 10, 10)
            p.end()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()


def danger_actions(menu: QMenu):
    """(para testes) ações marcadas como alerta."""
    return [a for a in menu.actions() if a.property("danger")]


def colorize(c: str) -> QColor:
    return QColor(c)
