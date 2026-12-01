"""Login pela conta Google (subprocesso separado).

O Google bloqueia login em navegadores embutidos (QtWebEngine). Por isso abrimos o Edge (ou Chrome)
REAL com um perfil temporário isolado e a porta de depuração local; o usuário entra normalmente e,
quando a aba chega ao music.youtube.com, lemos os cookies pelo protocolo DevTools (Storage.getCookies),
fechamos o navegador e apagamos o perfil temporário.

Saída: UMA linha `YTML-AUTH:<json>` no stdout. Fechar o navegador antes = login cancelado.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QTimer, QUrl
from PySide6.QtWebSockets import QWebSocket

from .auth import LOGIN_PREFIX

START = ("https://accounts.google.com/ServiceLogin?service=youtube&hl=pt-BR"
         "&continue=https%3A%2F%2Fmusic.youtube.com%2F")
SESSION = ("__Secure-3PAPISID", "SAPISID")
TIMEOUT_S = 5 * 60


def kill_with_parent(pid: int):
    """Coloca o processo (e os filhos dele) num Job Object com KILL_ON_JOB_CLOSE: se este
    subprocesso morrer por qualquer motivo, o Windows fecha o navegador junto."""
    import ctypes
    import ctypes.wintypes as wt

    class IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                    ("LimitFlags", wt.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD)]

    class EXT(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("Io", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    k32 = ctypes.windll.kernel32
    k32.CreateJobObjectW.restype = wt.HANDLE
    k32.OpenProcess.restype = wt.HANDLE
    job = k32.CreateJobObjectW(None, None)
    info = EXT()
    info.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    k32.SetInformationJobObject(wt.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
    h = k32.OpenProcess(0x0001 | 0x0100, False, pid)  # PROCESS_TERMINATE | PROCESS_SET_QUOTA
    ok = bool(h) and k32.AssignProcessToJobObject(wt.HANDLE(job), wt.HANDLE(h))
    if h:
        k32.CloseHandle(wt.HANDLE(h))
    return job if ok else None  # manter o handle aberto enquanto este processo viver


YT_DOMAINS = ("youtube.com",)


CHROMIUM_EXES = {"brave.exe", "chrome.exe", "msedge.exe", "vivaldi.exe", "chromium.exe", "opera.exe"}


def default_browser() -> str | None:
    """Executável do navegador padrão do Windows, se for da família Chromium (suporta DevTools)."""
    try:
        import shlex
        import winreg
        key = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            prog_id = winreg.QueryValueEx(k, "ProgId")[0]
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"{prog_id}\shell\open\command") as k:
            cmd = winreg.QueryValueEx(k, "")[0]
        exe = shlex.split(cmd, posix=False)[0].strip('"')
        if Path(exe).name.lower() in CHROMIUM_EXES and Path(exe).is_file():
            return exe
    except (OSError, IndexError, ValueError):
        pass
    return None


def find_browser() -> str | None:
    """Navegador padrão (se Chromium); senão Edge/Chrome."""
    default = default_browser()
    if default:
        return default
    env = os.environ
    cands = [
        Path(env.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
        Path(env.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
        Path(env.get("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
        Path(env.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
        Path(env.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    return next((str(p) for p in cands if p.is_file()), None)


def cleanup_profiles(wait_s: float = 0.0) -> bool:
    """Apaga perfis temporários de login (atual e sobras de execuções anteriores)."""
    import glob
    deadline = time.time() + wait_s
    while True:
        left = [d for d in glob.glob(os.path.join(tempfile.gettempdir(), "ytml-login-*"))
                if not shutil.rmtree(d, ignore_errors=True) and os.path.exists(d)]
        if not left or time.time() >= deadline:
            return not left
        time.sleep(0.5)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def http_json(port: int, path: str):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=2) as r:
        return json.loads(r.read().decode("utf-8"))


class Login:
    def __init__(self, app: QCoreApplication):
        self.app = app
        self.browser = find_browser()
        self.profile = tempfile.mkdtemp(prefix="ytml-login-")
        self.port = free_port()
        self.ws: QWebSocket | None = None
        self.proc = None
        self.t0 = time.time()
        self.done = False
        self.seen_music_at = None

    def start(self):
        if not self.browser:
            sys.stderr.write("Edge/Chrome não encontrado\n")
            self.finish(None)
            return
        self.proc = subprocess.Popen([
            self.browser, f"--user-data-dir={self.profile}", f"--remote-debugging-port={self.port}",
            "--no-first-run", "--no-default-browser-check",
            "--disable-sync", "--new-window", START,
        ])
        self.job = kill_with_parent(self.proc.pid)
        self.say("browser")  # o app mostra o andamento ao usuário
        if self.job is None:
            sys.stderr.write("aviso: não foi possível vincular o navegador a este processo\n")
        self.timer = QTimer(interval=1000)
        self.timer.timeout.connect(self.poll)
        self.timer.start()

    @staticmethod
    def say(step: str):
        """Linha de andamento para o app (stdout): `YTML-STATUS:<etapa>`."""
        sys.stdout.write(f"YTML-STATUS:{step}" + chr(10))
        sys.stdout.flush()

    def poll(self):
        if self.done:
            return
        if self.proc.poll() is not None or time.time() - self.t0 > TIMEOUT_S:
            self.finish(None)  # usuário fechou o navegador / desistiu
            return
        try:
            pages = http_json(self.port, "/json/list")
        except OSError:
            return  # navegador ainda subindo
        on_music = any(p.get("type") == "page" and QUrl(p.get("url", "")).host() == "music.youtube.com"
                       for p in pages)
        if not on_music:
            self.seen_music_at = None
            return
        if self.seen_music_at is None:
            self.seen_music_at = time.time()  # deixa os cookies do music.youtube.com chegarem
            return
        if time.time() - self.seen_music_at < 2 or self.ws is not None:
            return
        try:
            ver = http_json(self.port, "/json/version")
            ws_url = ver["webSocketDebuggerUrl"]
        except (OSError, KeyError, ValueError):
            return
        if "Chrome" not in ver.get("Browser", "") and "Chrome" not in ver.get("User-Agent", ""):
            return  # a porta não é do navegador que abrimos
        self.ws = QWebSocket()
        self.ws.textMessageReceived.connect(self.on_message)
        self.ws.connected.connect(lambda: self.ws.sendTextMessage(json.dumps({"id": 1, "method": "Storage.getCookies"})))
        self.ws.errorOccurred.connect(lambda *_: self._drop_ws())
        self.ws.open(QUrl(ws_url))

    def _drop_ws(self):
        if self.ws is not None:
            self.ws.deleteLater()
            self.ws = None

    def on_message(self, text: str):
        try:
            msg = json.loads(text)
        except ValueError:
            return
        if msg.get("id") != 1:
            return
        raw = (msg.get("result") or {}).get("cookies") or []
        # só os cookies do YouTube saem deste processo (os do Google ficam no perfil temporário)
        cookies = [{"name": c.get("name"), "value": c.get("value"), "domain": c.get("domain"),
                    "path": c.get("path"), "secure": c.get("secure"),
                    "expires": c.get("expires") if (c.get("expires") or -1) > 0 else None}
                   for c in raw if c.get("name")
                   and any((c.get("domain") or "").lstrip(".").endswith(d) for d in YT_DOMAINS)]
        has_session = any(c["name"] in SESSION and (c["domain"] or "").lstrip(".").endswith("youtube.com")
                          for c in cookies)
        if not has_session:
            self._drop_ws()  # ainda não logou de fato: tenta de novo no próximo ciclo
            self.seen_music_at = None
            return
        ua = ""
        try:
            ua = http_json(self.port, "/json/version").get("User-Agent", "")
        except OSError:
            pass
        self.say("signed")
        payload = {"cookies": cookies, "user_agent": ua}
        sys.stdout.write(LOGIN_PREFIX + json.dumps(payload, separators=(",", ":")) + "\n")
        sys.stdout.flush()
        try:
            self.ws.sendTextMessage(json.dumps({"id": 2, "method": "Browser.close"}))
        except RuntimeError:
            pass
        QTimer.singleShot(1500, lambda: self.finish(True))

    def finish(self, ok):
        if self.done and ok is None:
            return
        self.done = True
        if self.proc is not None:
            try:
                self.proc.wait(5)  # Browser.close já foi pedido no sucesso
            except subprocess.TimeoutExpired:
                self.proc.terminate()
                try:
                    self.proc.wait(5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
        if not cleanup_profiles(wait_s=10):  # o perfil tem a sessão: não pode sobrar
            sys.stderr.write("aviso: perfil temporário ainda em uso; será apagado na próxima abertura\n")
        self.app.quit()


def main():
    app = QCoreApplication(sys.argv)
    login = Login(app)
    QTimer.singleShot(0, login.start)
    app.exec()


if __name__ == "__main__":
    main()
