"""Barra flutuante da seleção de faixas (caixinhas nas linhas): "N selecionadas" + salvar numa playlist, adicionar à
fila, tocar em seguida e limpar. Fica sobre a janela, acima da barra do player, e some quando não há seleção."""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QPushButton

QSS = """
QFrame#selbar { background: #2C2315; border: 1px solid rgba(240,207,156,0.30); border-radius: 22px; }
QLabel#selcount { font-weight: 800; background: transparent; padding: 0 6px; }
QPushButton#selprimary { background: #F0CF9C; color: #2C2315; border: none; border-radius: 16px; padding: 0 16px;
    font-weight: 800; }
QPushButton#selprimary:hover { background: #F6DDB4; }
QPushButton#selghost { background: rgba(255,255,255,0.09); color: #F6EFE3; border: none; border-radius: 16px;
    padding: 0 14px; font-weight: 700; }
QPushButton#selghost:hover { background: rgba(255,255,255,0.17); }
QPushButton#seldanger { background: rgba(255,143,152,0.16); color: #FF8F98; border: none; border-radius: 16px;
    padding: 0 14px; font-weight: 700; }
QPushButton#seldanger:hover { background: rgba(255,143,152,0.28); }
QPushButton#selclear { background: transparent; color: rgba(246,239,227,0.7); border: none; border-radius: 16px;
    padding: 0 10px; }
QPushButton#selclear:hover { background: rgba(255,255,255,0.12); color: #F6EFE3; }
"""


class SelectionBar(QFrame):
    save = Signal(object)   # QPoint global (de onde abrir a lista de playlists)
    queue = Signal()
    next_ = Signal()
    clear = Signal()
    all_ = Signal()      # selecionar tudo / desmarcar tudo
    remove = Signal()    # remover da playlist (só em playlist própria)

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("selbar")
        self.setStyleSheet(QSS)
        sh = QGraphicsDropShadowEffect(self)
        sh.setBlurRadius(28)
        sh.setOffset(0, 6)
        sh.setColor(QColor(0, 0, 0, 160))
        self.setGraphicsEffect(sh)
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 8, 10, 8)
        h.setSpacing(8)
        self.count = QLabel("0 selecionadas")
        self.count.setObjectName("selcount")
        h.addWidget(self.count)
        self.b_all = self._button("Selecionar tudo", "selghost")
        self.b_all.clicked.connect(self.all_)
        h.addWidget(self.b_all)
        self.b_save = self._button("Salvar na playlist", "selprimary")
        self.b_save.clicked.connect(lambda: self.save.emit(self.b_save.mapToGlobal(QPoint(0, 0))))
        self.b_queue = self._button("Adicionar à fila", "selghost")
        self.b_queue.clicked.connect(self.queue)
        self.b_next = self._button("Tocar em seguida", "selghost")
        self.b_next.clicked.connect(self.next_)
        self.b_remove = self._button("Remover", "seldanger")
        self.b_remove.setToolTip("Remover da playlist")
        self.b_remove.clicked.connect(self.remove)
        self.b_clear = self._button("✕", "selclear")
        self.b_clear.setToolTip("Limpar a seleção (Esc)")
        self.b_clear.clicked.connect(self.clear)
        for b in (self.b_save, self.b_queue, self.b_next, self.b_remove, self.b_clear):
            h.addWidget(b)
        self.hide()

    def _button(self, text, obj):
        b = QPushButton(text)
        b.setObjectName(obj)
        b.setFixedHeight(32)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        return b

    def set_count(self, n: int, logged_in: bool, all_selected: bool = False, can_remove: bool = False):
        self.count.setText(f"{n} selecionada" + ("" if n == 1 else "s"))
        self.b_all.setText("Desmarcar tudo" if all_selected else "Selecionar tudo")
        self.b_save.setVisible(logged_in)  # salvar em playlist exige a conta
        self.b_remove.setVisible(can_remove)  # só em playlist própria
        self.adjustSize()
