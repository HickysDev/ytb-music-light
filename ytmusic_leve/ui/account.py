"""Área da conta na barra lateral: entrar (janela do Google ou colar cabeçalhos), sair, sessão expirada."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QProcess, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QDialogButtonBox, QLabel, QMenu, QPlainTextEdit, QPushButton,
                               QVBoxLayout, QWidget)

from .. import auth, dispatcher

log = logging.getLogger(__name__)

PASTE_HELP = (
    "1. Abra music.youtube.com no Edge ou Chrome, já logado.\n"
    "2. Aperte F12 → aba Rede (Network) → filtre por \"browse\".\n"
    "3. Clique em Início no site para gerar uma requisição \"browse\".\n"
    "4. Clique nela → Cabeçalhos (Headers) → Cabeçalhos de solicitação → marque \"Bruto\" (Raw).\n"
    "5. Copie todo o bloco e cole abaixo."
)


class PasteDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Entrar colando os cabeçalhos")
        self.resize(640, 480)
        v = QVBoxLayout(self)
        help_ = QLabel(PASTE_HELP)
        help_.setWordWrap(True)
        v.addWidget(help_)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("cookie: ...\nx-goog-authuser: 0\n...")
        v.addWidget(self.text, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)


class AccountBox(QWidget):
    """Emite `changed(bool)` quando o estado de login muda (para recarregar páginas)."""
    changed = Signal(bool)

    def __init__(self, win, api):
        super().__init__()
        self.win, self.api = win, api
        self.proc: QProcess | None = None
        self._out = b""
        # compacta, no canto superior direito: só o botão (inicial redonda logado; "Entrar" sem login).
        # nome e @ ficam no tooltip e no topo do menu.
        v = QHBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.avatar = QLabel("?")        # mantidos (texto de estado), não exibidos
        self.name = QLabel("Sem login")
        self.handle = QLabel("")
        self.btn = QPushButton("Entrar")
        self.btn.setObjectName("primary")
        self.btn.clicked.connect(self._button)
        v.addWidget(self.btn)
        self.expired = False
        self.offline = False
        self._gen = 0  # muda a cada login/logout: respostas de uma geração anterior são descartadas

    # ---------------------------------------------------------------- estado
    def start(self):
        """Na abertura: limpa sobras de login antigo e usa as credenciais salvas, se houver."""
        try:
            from ..login import cleanup_profiles
            cleanup_profiles()
        except Exception:  # noqa: BLE001
            log.warning("não foi possível limpar perfis temporários de login")
        saved = auth.load()
        if saved:
            self.api.set_auth(saved["headers"])
            self._verify(first=True)
        else:
            self._show_logged_out()

    def _verify(self, first=False):
        self.name.setText("Verificando conta…")
        gen = self._gen

        def ok(info):
            info = info or {}
            nm = info.get("accountName") or info.get("channelHandle") or "Conta conectada"
            self.expired = False
            self.offline = False
            self.name.setText(nm)
            self.name.setToolTip(info.get("channelHandle") or "")
            self.handle.setText(info.get("channelHandle") or "")
            self.avatar.setText(nm[:1].upper())
            self._round(nm[:1].upper(), f"{nm}  {info.get('channelHandle') or ''}".strip())
            self._photo(info.get("accountPhotoUrl"), gen)
            self._tell_name(nm)
            self.changed.emit(True)
            if not first:
                self.win.toast(f"Conectado como {nm}")

        def err(e):
            from ..api import SessionExpired
            log.warning("verificação da conta falhou: %s", type(e).__name__)
            if isinstance(e, SessionExpired):
                self.mark_expired()
                return
            # sem internet/timeout: continua logado; tenta de novo mais tarde
            self.offline = True
            self.name.setText("Conta (sem conexão)")
            self._round(self.avatar.text() if self.avatar.text() != "?" else "•", "Conta (sem conexão)")
            self.changed.emit(True)
            from PySide6.QtCore import QTimer
            QTimer.singleShot(60_000, lambda: gen == self._gen and self.offline and self._verify(first=True))

        dispatcher.run_async(self.api.account_info, on_ok=ok, on_err=err,
                             guard=lambda: gen == self._gen and self.api.logged_in)

    def mark_expired(self):
        if self.expired or not self.api.logged_in:
            return
        self.expired = True
        self.changed.emit(False)  # esconde recursos de conta até entrar de novo
        self.name.setText("Sessão expirada")
        self.btn.setText("Entrar de novo")
        self.btn.setToolTip("Sessão expirada")
        self._primary(True)
        self.win.toast("Sua sessão do YouTube expirou. Entre de novo.")

    def _round(self, letter, tip):
        """Logado: o botão vira o círculo com a inicial (como no YouTube Music)."""
        self.btn.setText(letter or "•")
        self.btn.setToolTip(tip)
        self.btn.setObjectName("avatarbtn")
        self.btn.style().unpolish(self.btn)
        self.btn.style().polish(self.btn)

    def _photo(self, url, gen):
        """Troca a inicial pela foto da conta do YouTube quando ela chegar (a inicial fica se falhar)."""
        if not url:
            return
        import re
        from PySide6.QtCore import QSize
        from .. import images
        url = re.sub(r"=s\d+", f"=s{images.px(34) * 2}", url)  # a URL vem pequena (s88); pede nítida

        def got(pm):
            if gen != self._gen or self.expired or self.btn.objectName() != "avatarbtn" or pm.isNull():
                return
            self.btn.setIcon(QIcon(images.fit(pm, 34, circle=True)))
            self.btn.setIconSize(QSize(34, 34))
            self.btn.setText("")

        images.loader().load(url, got, owner=self.btn)

    def _primary(self, on: bool):
        self.btn.setIcon(QIcon())
        self.btn.setObjectName("primary" if on else "")
        self.btn.style().unpolish(self.btn)  # o Qt não reaplica o QSS sozinho quando o objectName muda
        self.btn.style().polish(self.btn)

    def _show_logged_out(self):
        self.name.setText("Sem login")
        self.name.setToolTip("")
        self.handle.setText("")
        self.avatar.setText("?")
        self.btn.setText("Entrar")
        self.btn.setToolTip("Entrar com a conta Google")
        self._primary(True)
        self._tell_name(None)

    def _tell_name(self, name):
        fn = getattr(self.win, "on_account_name", None)
        if fn:
            fn(name)

    # ---------------------------------------------------------------- ações
    def _button(self):
        below = self.btn.mapToGlobal(self.btn.rect().bottomRight())  # menu abre para baixo, alinhado à direita
        if self.api.logged_in and not self.expired:
            m = QMenu(self)
            for text in (self.name.text(), self.handle.text()):
                if text:
                    m.addAction(text).setEnabled(False)
            m.addSeparator()
            m.addAction("Sair da conta", self.logout)
            self.win.exec_menu(m, below - QPoint(m.sizeHint().width(), 0))
            m.deleteLater()
            return
        m = QMenu(self)
        m.addAction("Entrar com a conta Google (abre seu navegador)…", self.login_window)
        m.addAction("Entrar colando cabeçalhos (alternativa)…", self.login_paste)
        self.win.exec_menu(m, below - QPoint(m.sizeHint().width(), 0))
        m.deleteLater()

    def login_window(self):
        if self.proc is not None:
            return
        self._out = b""
        self.proc = QProcess(self)
        self.proc.setWorkingDirectory(str(Path(__file__).resolve().parents[2]))
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(self._finished)
        self.proc.errorOccurred.connect(self._proc_error)
        self.proc.start(sys.executable, ["--login"] if getattr(sys, "frozen", False)
                        else ["-m", "ytmusic_leve.login"])
        from .main_window import busy
        busy(self.btn, True)
        self.name.setText("Faça login no navegador que abriu…")

    def _proc_error(self, err):
        from PySide6.QtCore import QProcess as QP
        if err == QP.ProcessError.FailedToStart and self.proc is not None:
            from .main_window import busy
            busy(self.btn, False)
            self.proc.deleteLater()
            self.proc = None
            self.win.toast("Não foi possível abrir a janela de login.")
            self._restore_label()

    def _read(self):
        self._out += bytes(self.proc.readAllStandardOutput())

    def _finished(self, *_):
        from .main_window import busy
        busy(self.btn, False)
        self._read()
        proc, self.proc = self.proc, None
        err = bytes(proc.readAllStandardError()).decode("utf-8", "replace") if proc else ""
        if proc:
            proc.deleteLater()
        data = None
        for line in self._out.decode("utf-8", "replace").splitlines():
            data = auth.parse_login_line(line) or data
        self._out = b""
        if not data:
            self.win.toast("Login cancelado." if "Traceback" not in err else "O login falhou (veja app.log).")
            if "Traceback" in err:
                log.warning("login.py falhou: %s", err[-600:])
            self._restore_label()
            return
        try:
            headers = auth.headers_from_cookies(data["cookies"], data.get("user_agent") or auth.CHROME_UA)
        except ValueError as e:
            self.win.toast(str(e))
            self._restore_label()
            return
        self._apply({"headers": headers, "cookies": []})  # só os cabeçalhos são usados

    def login_paste(self):
        dlg = PasteDialog(self.win)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            headers = auth.headers_from_raw(dlg.text.toPlainText())
        except Exception as e:  # noqa: BLE001 - mensagem do ytmusicapi sem expor o conteúdo
            self.win.toast(f"Cabeçalhos inválidos ({type(e).__name__}). Confira se copiou o bloco inteiro.")
            return
        self._apply({"headers": headers, "cookies": []})

    def _apply(self, data):
        self._gen += 1
        self.expired = False
        auth.save(data)
        self.api.set_auth(data["headers"])
        self._verify()

    def _restore_label(self):
        if self.api.logged_in and not self.expired:
            self._verify(first=True)
        else:
            self._show_logged_out()

    def logout(self):
        self._gen += 1
        auth.clear()
        self.api.set_auth(None)
        self.expired = False
        self._show_logged_out()
        self.changed.emit(False)
        self.win.toast("Você saiu da conta.")

    def shutdown(self):
        if self.proc is not None:
            self.proc.kill()
            self.proc.waitForFinished(500)
