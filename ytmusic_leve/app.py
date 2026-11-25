"""Entrada do app: instância única, bandeja, controles de mídia, persistência e encerramento."""
from __future__ import annotations

import getpass
import json
import logging
import os
import shutil
import sys
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import dispatcher, images, smtc
from .api import Api
from .paths import data_dir
from .player import DualBackend, PlayerController
from .stream import Resolver
from .ui.main_window import MainWindow
from .ui.style import QSS
from .ui.widgets import icon

log = logging.getLogger("ytmusic_leve")


def setup_logging():
    h = RotatingFileHandler(data_dir() / "app.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(h)
    for noisy in ("urllib3", "requests"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def _hard_exit():
    """Encerra sem rodar a finalização das DLLs (o FFmpeg/QtMultimedia pode dar access violation no
    ExitProcess com threads de áudio vivas). Estado e logs já foram gravados antes de chegar aqui."""
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.TerminateProcess(k32.GetCurrentProcess(), 0)
    except (AttributeError, OSError):
        pass
    os._exit(0)


def load_fonts():
    """Manrope (OFL) empacotada em assets/fonts; sem ela, cai para Segoe UI."""
    from pathlib import Path
    from PySide6.QtGui import QFontDatabase
    f = Path(__file__).resolve().parents[1] / "assets" / "fonts" / "Manrope.ttf"
    if f.is_file() and QFontDatabase.addApplicationFont(str(f)) < 0:
        log.warning("não foi possível carregar a fonte Manrope")


def server_name() -> str:
    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001
        user = "user"
    # YTML_INSTANCE: os testes (smoke) rodam ao lado do app do usuário sem disputar a instância única
    suffix = os.environ.get("YTML_INSTANCE", "")
    return f"ytmusic-leve-{''.join(c for c in user if c.isalnum())}{suffix}"


def main_thread_gc(parent):
    """O GC automático do Python pode rodar em QUALQUER thread (ex.: o do yt-dlp) e destruir objetos Qt
    fora do thread da interface -> access violation. Desliga o automático e coleta só aqui, no thread da UI."""
    import gc
    gc.disable()
    t = QTimer(parent, interval=5_000)
    t.timeout.connect(lambda: gc.collect(0))
    t.start()
    t2 = QTimer(parent, interval=60_000)
    t2.timeout.connect(gc.collect)
    t2.start()
    return t, t2


class App:
    def __init__(self, argv):
        self.qapp = QApplication(argv)
        self._gc_timers = main_thread_gc(self.qapp)
        self.qapp.setApplicationName("YouTube Music Leve")
        self.qapp.setQuitOnLastWindowClosed(False)
        load_fonts()
        from .ui import mouse
        self._mouse = mouse.install(self.qapp)  # mão nos clicáveis, botões laterais, roda e hover (app inteiro)
        self.qapp.setStyleSheet(QSS)  # única aplicação global (custa ~2,5 s); depois só folhas por widget
        self.qapp.setWindowIcon(icon("app", 32))
        self.server = None

    # ---------------------------------------------------------------- instância única
    def claim_single_instance(self) -> bool:
        name = server_name()
        sock = QLocalSocket()
        sock.connectToServer(name)
        if sock.waitForConnected(500):
            sock.write(b"show")
            sock.flush()
            sock.waitForBytesWritten(500)
            sock.disconnectFromServer()
            return False
        QLocalServer.removeServer(name)  # socket velho de um crash
        self.server = QLocalServer()
        self.server.newConnection.connect(self._on_instance)
        if not self.server.listen(name):
            log.warning("não foi possível registrar instância única: %s", self.server.errorString())
        return True

    def _on_instance(self):
        while self.server.hasPendingConnections():
            c = self.server.nextPendingConnection()
            c.readyRead.connect(lambda c=c: (c.readAll(), self.show_window()))
            c.disconnected.connect(c.deleteLater)

    # ---------------------------------------------------------------- montagem
    def build(self):
        dispatcher.init()
        images.loader()
        self.settings = QSettings(str(data_dir() / "settings.ini"), QSettings.Format.IniFormat)
        from .ui import motion
        motion.set_mode(str(self.settings.value("ui/motion", "on")))
        motion.refresh_windows()
        self._motion_timer = QTimer(interval=60_000)  # releitura leve do "Mostrar animações" do Windows
        self._motion_timer.timeout.connect(motion.refresh_windows)
        self._motion_timer.start()
        from . import stream
        stream.set_quality(str(self.settings.value("audio/quality", "high")))
        self.api = Api()
        self.resolver = Resolver()
        self.backend = DualBackend()  # o 2º player só é criado no primeiro crossfade
        self.ctl = PlayerController(self.api, self.resolver, self.backend)
        self.ctl.set_normalize(self.settings.value("audio/normalize", "true") == "true")
        try:
            self.ctl.set_crossfade(float(self.settings.value("audio/crossfade", 0)))
        except (TypeError, ValueError):
            self.ctl.set_crossfade(0)
        self.ctl.set_autoplay(self.settings.value("player/autoplay", "true") != "false")
        self.smtc = smtc.create()
        self.win = MainWindow(self.api, self.ctl)
        self.win.quit_requested.connect(self.quit)
        self.win.setting_applier = self.apply_setting
        self.win.settings_state = self.settings_state
        self.ctl.started_playing.connect(self._notify)
        self._wire_smtc()
        self._wire_history()
        self._tray()
        self._restore()
        QTimer.singleShot(1500, self.ctl.warm)  # yt-dlp pronto antes do 1º clique (tira ~4 s da 1ª música)
        self.win.account.start()
        self._autosave = QTimer(interval=30_000)
        self._autosave.timeout.connect(self.save)
        self._autosave.start()
        if not shutil.which("node"):
            QTimer.singleShot(1500, lambda: self.win.toast(
                "Node.js não encontrado: o YouTube pode recusar o áudio. Instale o Node.js."))

    def _wire_smtc(self):
        s, c = self.smtc, self.ctl
        self._last_tl = -10_000

        def meta(entry):
            if entry is None:
                s.set_metadata("", "", "", None)
                return
            t = entry.track
            from .models import best_thumb
            s.set_metadata(t.title, t.artist_text, (t.album or {}).get("name", ""),
                           best_thumb(t.thumbnails, 300))
            s.set_nav(True, True)  # "próxima" sempre vale (autoplay no fim da fila)

        def status(st):
            s.set_status(st)
            self._push_timeline(force=True)

        c.track_changed.connect(meta)
        c.state_changed.connect(status)
        c.position_changed.connect(lambda ms: self._push_timeline())
        c.duration_changed.connect(lambda ms: self._push_timeline(force=True))
        # eventos vêm de thread do WinRT: slots de QObject + conexão queued => rodam na thread da UI
        s.button.connect(c.media_button, Qt.ConnectionType.QueuedConnection)
        s.seek_requested.connect(c.seek, Qt.ConnectionType.QueuedConnection)

    def _wire_history(self):
        c = self.ctl

        def started(tok, vid):
            if not self.win.logged_in:
                return
            e = c.current
            dur = (e.track.duration or 0) if e else 0
            delay_ms = int(min(30, dur / 2 if dur else 30) * 1000)

            def report():
                if tok != c.token or not self.win.logged_in:
                    return  # trocou de faixa antes de contar como ouvida
                dispatcher.run_async(self.api.add_history, vid, on_ok=lambda _: log.info("histórico: %s", vid),
                                     on_err=lambda e: self.win.handle_error(e, quiet=True))
            QTimer.singleShot(max(5000, delay_ms), report)
        c.started_playing.connect(started)

    def _notify(self, tok, vid):
        """Aviso de troca de faixa: ligado em started_playing (o restore só emite track_changed)."""
        if self.settings.value("ui/notify", "false") != "true":
            return
        if self.win.isVisible() and self.win.isActiveWindow():
            return
        e = self.ctl.current
        if e and e.track.video_id == vid and self.tray.isVisible():
            self.tray.showMessage(e.track.title, e.track.artist_text, icon("app", 32), 4000)

    def _push_timeline(self, force=False):
        pos = self.ctl.position
        if not force and abs(pos - self._last_tl) < 1000:
            return
        self._last_tl = pos
        dur = self.ctl._current_duration_ms()
        self.smtc.set_timeline(pos, dur)

    def _tray(self):
        self.tray = QSystemTrayIcon(icon("app", 32))
        m = QMenu()
        self._a_toggle = m.addAction("Tocar", self.ctl.toggle)
        m.addAction("Próxima", self.ctl.next)
        m.addAction("Anterior", self.ctl.prev)
        m.addSeparator()
        m.addAction("Mostrar janela", self.show_window)
        m.addAction("Sair", self.quit)
        self.tray.setContextMenu(m)
        self._tray_menu = m
        self.tray.activated.connect(self._tray_click)
        self.tray.setToolTip("YouTube Music Leve")
        self.ctl.state_changed.connect(lambda st: self._a_toggle.setText("Pausar" if st == "playing" else "Tocar"))
        self.ctl.track_changed.connect(lambda e: self.tray.setToolTip(
            (f"{e.track.title} — {e.track.artist_text}" if e else "YouTube Music Leve")[:120]))
        self.tray.show()

    def _tray_click(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            if self.win.isVisible() and not self.win.isMinimized():
                self.win.hide()
            else:
                self.show_window()

    run_key = None  # None = chave Run real; os testes trocam por uma chave de teste

    def settings_state(self) -> dict:
        from . import startup, stream
        from .ui import motion
        return {"motion": motion.mode(), "quality": stream.get_quality(), "normalize": self.ctl.normalize,
                "crossfade": int(self.ctl.crossfade_secs), "notify": self.settings.value("ui/notify", "false") == "true",
                "startup": startup.state(self.run_key)}

    def apply_setting(self, key, value) -> bool:
        """Chamado pela página de Configurações; vale na hora. False = falhou (a página reverte)."""
        from . import startup, stream
        if key == "motion":
            from .ui import motion
            motion.set_mode(str(value))
            self.settings.setValue("ui/motion", motion.mode())
        elif key == "quality":
            if value != stream.get_quality():
                stream.set_quality(value)
                self.resolver.invalidate()  # links em cache são da qualidade anterior
                self.settings.setValue("audio/quality", value)
                self.win.toast("Qualidade alterada: vale a partir da próxima música.")
        elif key == "normalize":
            self.ctl.set_normalize(bool(value))
            self.settings.setValue("audio/normalize", "true" if value else "false")
        elif key == "crossfade":
            self.ctl.set_crossfade(int(value))
            self.settings.setValue("audio/crossfade", int(value))
        elif key == "notify":
            self.settings.setValue("ui/notify", "true" if value else "false")
        elif key == "autoplay":
            self.ctl.set_autoplay(bool(value))
            self.settings.setValue("player/autoplay", "true" if value else "false")
        elif key == "startup":
            try:
                if value:
                    startup.enable(self.run_key)
                else:
                    startup.disable(self.run_key)
            except OSError as e:
                self.win.toast(f"Não foi possível alterar a inicialização com o Windows: {e}")
                return False
        else:
            return False
        self.settings.sync()
        return True

    def show_window(self):
        self.win.show()
        if self.win.isMinimized():
            self.win.showNormal()
        self.win.raise_()
        self.win.activateWindow()

    # ---------------------------------------------------------------- estado
    def _restore(self):
        geo = self.settings.value("window/geometry")
        if geo is not None:
            self.win.restoreGeometry(geo)
        # A seguir / Letra / Relacionados começa sempre fechado: abre só pelo botão da fila (ou Ctrl+L)
        self.win.panel.hide()
        self.win.bar.b_panel.setChecked(False)
        raw = self.settings.value("player/snapshot")
        if raw:
            try:
                self.ctl.restore(json.loads(raw))
            except (ValueError, TypeError) as e:
                log.warning("snapshot ilegível: %s", e)

    def save(self):
        try:
            self.settings.setValue("window/geometry", self.win.saveGeometry())
            self.settings.setValue("player/snapshot", json.dumps(self.ctl.snapshot(), ensure_ascii=False))
            self.settings.sync()
            prefs = getattr(self.win, "_prefs", None)  # histórico de busca, posição do mini
            if prefs is not None:
                prefs.sync()
        except Exception:  # noqa: BLE001
            log.exception("falha ao salvar estado")

    def quit(self):
        """Sai em < 2 s: salva, para tudo e encerra sem esperar threads de rede."""
        log.info("saindo")
        self.save()
        try:
            self.win.account.shutdown()
            self.backend.stop()
            from PySide6.QtCore import QUrl
            for pl in getattr(self.backend, "players", [self.backend]):  # solta o FFmpeg antes de matar
                try:
                    pl.p.setSource(QUrl())
                except AttributeError:
                    pass
            self.resolver.shutdown()
            self.smtc.close()
            self.smtc.release()
            import gc
            gc.collect()  # destrói os objetos WinRT/Qt aqui, no thread da UI
            self.tray.hide()
            if self.server:
                self.server.close()
        except Exception:  # noqa: BLE001
            log.exception("erro na limpeza")
        self.win.really_quit = True
        dispatcher.init().pool.clear()
        try:
            logging.shutdown()
            for stream in (sys.stdout, sys.stderr):  # None no pythonw (sem console)
                if stream is not None:
                    stream.flush()
        finally:
            _hard_exit()

    def run(self) -> int:
        if not self.claim_single_instance():
            return 0
        self.build()
        if "--hidden" not in sys.argv:
            self.win.show()
        return self.qapp.exec()


def main():
    setup_logging()
    try:  # barra de tarefas: agrupa como "YouTube Music Leve" (ícone do app), não como Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YouTubeMusicLeve.App")
    except (AttributeError, OSError):
        pass
    sys.exit(App(sys.argv).run())
