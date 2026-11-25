from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QPlainTextEdit

PRIVACY = [("PRIVATE", "Particular"), ("UNLISTED", "Não listada"), ("PUBLIC", "Pública")]


class PlaylistDialog(QDialog):
    def __init__(self, parent, title, name="", desc="", privacy="PRIVATE"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(460, 280)
        f = QFormLayout(self)
        self.name = QLineEdit(name)
        self.name.setMaxLength(150)
        self.desc = QPlainTextEdit(desc)
        self.privacy = QComboBox()
        for key, label in PRIVACY:
            self.privacy.addItem(label, key)
        idx = [k for k, _ in PRIVACY].index(privacy) if privacy in dict(PRIVACY) else 0
        self.privacy.setCurrentIndex(idx)
        f.addRow("Título", self.name)
        f.addRow("Descrição", self.desc)
        f.addRow("Privacidade", self.privacy)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.ok = bb.button(QDialogButtonBox.StandardButton.Ok)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
        self.name.textChanged.connect(lambda t: self.ok.setEnabled(bool(t.strip())))
        self.ok.setEnabled(bool(name.strip()))

    def values(self):
        return self.name.text().strip(), self.desc.toPlainText().strip(), self.privacy.currentData()
