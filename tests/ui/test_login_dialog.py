"""Janela de entrada: boas-vindas, conta lembrada (sessão expirada), andamento por etapas e cancelamento."""
import pytest
from PySide6.QtCore import QByteArray, QSettings
from PySide6.QtWidgets import QWidget

from ytmusic_leve.ui.account import AccountBox
from ytmusic_leve.ui.login_dialog import STEPS, LoginDialog


class FakeWin(QWidget):
    def __init__(self, prefs):
        super().__init__()
        self._prefs = prefs
        self.toasts = []

    def toast(self, m):
        self.toasts.append(m)

    def exec_menu(self, m, pos):
        pass


class FakeApi:
    logged_in = False


class FakeProc:
    def __init__(self, out=b""):
        self.out, self.killed = out, False

    def readAllStandardOutput(self):
        out, self.out = self.out, b""
        return QByteArray(out)

    def kill(self):
        self.killed = True


@pytest.fixture
def box(qtbot, tmp_path):
    win = FakeWin(QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(win)
    b = AccountBox(win, FakeApi())
    qtbot.addWidget(b)
    return b


def test_welcome_vs_expired_texts(qtbot):
    d = LoginDialog(None)
    qtbot.addWidget(d)
    assert d.b_google.text() == "Entrar com o Google" and d.b_skip.text() == "Continuar sem conta"
    e = LoginDialog(None, "Ana", None, expired=True)
    qtbot.addWidget(e)
    assert e.b_google.text() == "Continuar como Ana" and e.b_skip.text() == "Entrar com outra conta"
    anon = LoginDialog(None, None, None, expired=True)
    qtbot.addWidget(anon)
    assert anon.b_google.text() == "Entrar de novo"


def test_skip_closes_and_buttons_emit(qtbot):
    d = LoginDialog(None)
    qtbot.addWidget(d)
    with qtbot.waitSignal(d.google):
        d.b_google.click()
    with qtbot.waitSignal(d.paste):
        d.b_paste.click()
    d.show()
    d.b_skip.click()
    assert not d.isVisible()


def test_steps_progress_and_slow_hint(qtbot):
    d = LoginDialog(None)
    qtbot.addWidget(d)
    d.show_progress(0)
    assert d.in_progress() and [x.state for x in d.dots] == ["current", "pending", "pending"]
    d.set_step(1)
    assert [x.state for x in d.dots] == ["done", "current", "pending"]
    assert not d.b_retry.isVisibleTo(d)
    d.elapsed = 30
    d._tick_hint()
    assert d.b_retry.isVisibleTo(d) and "Tente de novo" in d.hint.text()
    d.set_step(3)
    assert [x.state for x in d.dots] == ["done"] * len(STEPS) and not d.in_progress()
    d.show_welcome("falhou")
    assert d.err.isVisibleTo(d) and not d.in_progress()


def test_account_remembers_and_shows_expired_dialog(qtbot, box):
    box._remember("Ana", "https://x/y.jpg")
    box.expired = True
    dlg = box.show_login()
    assert dlg is box.show_login()               # uma só janela
    assert dlg.b_google.text() == "Continuar como Ana"
    dlg.close()
    assert box.dlg is None
    box._remember("", "")                        # sair da conta esquece
    assert box._remembered() == (None, None)


def test_status_lines_move_the_steps(qtbot, box):
    dlg = box.show_login()
    box.proc, box._out, box._step, box._finishing = FakeProc(b"YTML-STATUS:browser\n"), b"", 0, False
    dlg.show_progress(0)
    box._read()
    assert box._step == 1 and dlg.step == 1 and not box._finishing
    box.proc.out = b"YTML-STATUS:signed\n"
    box._read()
    assert box._step == 2 and dlg.step == 2 and box._finishing
    box.proc = None                              # (fim do teste: sem processo de verdade)
    dlg.close()


def test_closing_the_window_cancels_the_login(qtbot, box):
    dlg = box.show_login()
    box.proc, box._step, box._finishing = FakeProc(), 1, False
    dlg.show_progress(1)
    dlg.close()
    assert box.proc.killed and box._cancelled


def test_closing_after_cookies_arrived_does_not_cancel(qtbot, box):
    dlg = box.show_login()
    box.proc, box._step, box._finishing = FakeProc(), 2, True
    dlg.show_progress(2)
    dlg.close()
    assert not box.proc.killed
