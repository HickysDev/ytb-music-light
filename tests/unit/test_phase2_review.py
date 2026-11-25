"""Regressões da revisão da Fase 2."""
import os
import subprocess
import time

import pytest


def test_job_object_kills_child_when_parent_dies():
    """O navegador do login morre junto se o subprocesso de login morrer."""
    code = ("import subprocess,sys,time; sys.path.insert(0,r'%s');"
            "from ytmusic_leve.login import kill_with_parent;"
            "p=subprocess.Popen(['ping','-n','30','127.0.0.1'],stdout=subprocess.DEVNULL);"
            "job=kill_with_parent(p.pid); print(p.pid, job is not None, flush=True); time.sleep(30)"
            % os.path.abspath("."))
    parent = subprocess.Popen([os.sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    line = parent.stdout.readline().split()
    child_pid, attached = int(line[0]), line[1] == "True"
    assert attached
    parent.kill()
    parent.wait(5)
    time.sleep(1)
    out = subprocess.run(["tasklist", "/FI", f"PID eq {child_pid}"], capture_output=True, text=True).stdout
    assert str(child_pid) not in out


def test_dispatcher_reports_session_expired_even_when_discarded(qapp, sync_dispatch):
    from ytmusic_leve import dispatcher
    from ytmusic_leve.api import SessionExpired
    seen = []
    sync_dispatch.on_session_expired = seen.append
    try:
        def boom():
            raise SessionExpired("HTTP 401")
        dispatcher.run_async(boom, on_err=lambda e: pytest.fail("não deveria entregar"), guard=lambda: False)
        assert seen and isinstance(seen[0], SessionExpired)
        dispatcher.run_async(lambda: (_ for _ in ()).throw(RuntimeError("x")), guard=lambda: False)
        assert len(seen) == 1
    finally:
        sync_dispatch.on_session_expired = None


class _Win:
    def __init__(self):
        self.toasts = []

    def toast(self, m):
        self.toasts.append(m)

    def exec_menu(self, m, pos):
        pass


class _Api:
    def __init__(self, err=None):
        self.logged_in = True
        self.err = err

    def set_auth(self, a):
        self.logged_in = a is not None

    def account_info(self):
        if self.err:
            raise self.err
        return {"accountName": "X"}


def test_offline_is_not_session_expired(qapp, sync_dispatch):
    from ytmusic_leve.ui.account import AccountBox
    box = AccountBox(_Win(), _Api(ConnectionError("sem rede")))
    box._verify(first=True)
    assert not box.expired and box.offline and "sem conexão" in box.name.text()


def test_expired_session(qapp, sync_dispatch):
    from ytmusic_leve.api import SessionExpired
    from ytmusic_leve.ui.account import AccountBox
    box = AccountBox(_Win(), _Api(SessionExpired("HTTP 401")))
    states = []
    box.changed.connect(states.append)
    box._verify(first=True)
    assert box.expired and states == [False]


def test_logout_discards_late_verification(qapp, sync_dispatch):
    from ytmusic_leve import dispatcher
    from ytmusic_leve.ui.account import AccountBox
    api = _Api()
    box = AccountBox(_Win(), api)
    sync_dispatch.sync = False
    try:
        box._verify(first=True)
        box.logout()
        t0 = time.time()
        while time.time() - t0 < 1.5:
            qapp.processEvents()
        assert box.name.text() == "Sem login" and box.btn.text() == "Entrar"
    finally:
        sync_dispatch.sync = True
        dispatcher.init()


def test_login_line_only_youtube_cookies():
    from ytmusic_leve import login
    assert login.YT_DOMAINS == ("youtube.com",)
