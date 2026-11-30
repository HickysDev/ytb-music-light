"""Fase 4a: filtro/ordenação, histórico de buscas, atalhos, timer, miniplayer, tocando agora,
notificação e iniciar com o Windows."""
import os
import winreg

import pytest

os.environ["YTML_NO_IMAGES"] = "1"

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from tests.ui.test_ui import fx, lists, win  # noqa: E402,F401
from tests.ui.test_ui_auth import awin  # noqa: E402,F401


def bar_of(page):
    from ytmusic_leve.ui.widgets import FilterBar
    return page.findChildren(FilterBar)[0]


# ---------------------------------------------------------------- filtro e ordenação
def test_filter_and_sort_album(win):
    win.navigate("album", "MPREx")
    bar = bar_of(win.page)
    total = len(bar.master)
    needle = bar.master[1].title[:9]  # "feelslike" (exclusivo de uma faixa)
    bar.edit.setText(needle)
    assert 1 <= len(bar.tl.tracks) < total and all(needle.lower() in t.title.lower() for t in bar.tl.tracks)
    assert not bar.tl.model_.numbers  # numeração some com filtro
    bar.edit.clear()
    assert len(bar.tl.tracks) == total and bar.tl.model_.numbers
    bar.sort.setCurrentIndex([bar.sort.itemData(i) for i in range(bar.sort.count())].index("title"))
    titles = [t.title.lower() for t in bar.tl.tracks]
    assert titles == sorted(titles) and not bar.tl.model_.numbers


def test_play_uses_visible_list(win):
    win.navigate("album", "MPREx")
    bar = bar_of(win.page)
    bar.sort.setCurrentIndex(4)  # duração
    [b for b in win.page.findChildren(QPushButton) if b.toolTip() == "Tocar"][0].click()
    assert [e.track.video_id for e in win.ctl.queue.entries] == [t.video_id for t in bar.visible()]


def test_highlight_follows_after_sort(win):
    win.navigate("album", "MPREx")
    bar = bar_of(win.page)
    bar.tl.play.emit(0)
    playing = win.ctl.current.track.video_id
    bar.sort.setCurrentIndex(1)
    row = [t.video_id for t in bar.tl.tracks].index(playing)
    assert bar.tl.model_.highlight == row


def test_filter_remove_then_clear_keeps_removed_out(awin):
    awin.navigate("playlist", "PLmine")
    bar = bar_of(awin.page)
    bar.edit.setText("Música 2")
    assert [t.video_id for t in bar.tl.tracks] == ["s2"]
    awin._chosen["pick"] = "Remover desta playlist"
    bar.tl.menu.emit(0, QPoint())
    assert ("remove_from_playlist", ("PLmine", [{"videoId": "s2", "setVideoId": "set2"}])) in awin.api.calls
    bar.edit.clear()
    assert [t.video_id for t in bar.tl.tracks] == ["s0", "s1", "s3"]


# ---------------------------------------------------------------- histórico de buscas
def test_search_history(win):
    win.clear_search_history()
    for q in ["a", "b", "A", "c"]:
        win.search.setText(q)
        win._do_search()
    assert win.search_history() == ["c", "A", "b"]  # sem duplicata (ignora maiúsculas)
    for i in range(25):
        win._remember_search(f"q{i}")
    assert len(win.search_history()) == 20
    win.search.clear()
    win.show_search_history()
    pop = win.search_popup
    assert pop.isVisible() and pop.mode == "recent" and len(pop.items) == 5   # só as 5 mais recentes
    pop.clear_btn.click()                                # "Limpar" no cabeçalho
    QApplication.processEvents()
    assert win.search_history() == [] and not pop.isVisible()


# ---------------------------------------------------------------- atalhos
def test_shortcuts_respect_text_focus(win, qtbot):
    win.navigate("album", "MPREx")
    lists(win.page)[0].play.emit(0)
    ctl = win.ctl
    ctl.resolver.ok(ctl.current.track.video_id); ctl.backend.sim_start(240_000); ctl.backend.sim_pos(30_000)
    win.activateWindow()
    win.search.setText("abc")
    win.search.setFocus()
    win.search.setCursorPosition(3)
    win._text_or(lambda w: __import__("ytmusic_leve.ui.main_window", fromlist=["x"])._move_cursor(w, -1),
                 lambda: ctl.seek(ctl.position - 10_000))
    assert win.search.selectedText() == "c" and ctl.position == 30_000  # selecionou, não buscou
    win._text_or(lambda w: w.insert("?"), win.show_shortcuts)
    assert "?" in win.search.text()
    win.search.clearFocus()
    win.setFocus()
    win._text_or(lambda w: None, lambda: ctl.seek(ctl.position + 10_000))
    assert ctl.position == 40_000


# ---------------------------------------------------------------- timer na barra
def test_sleep_button_text(win):
    ctl, bar = win.ctl, win.bar
    win.navigate("album", "MPREx")
    lists(win.page)[0].play.emit(0)
    ctl.set_sleep_minutes(15)
    assert bar.b_sleep.text() == "15:00"
    ctl.set_sleep_end_of_track()
    assert bar.b_sleep.text() == "fim"
    ctl.cancel_sleep()
    assert bar.b_sleep.text() == "" and not bar.a_sleep_cancel.isEnabled()


# ---------------------------------------------------------------- miniplayer
def test_mini_player_toggle(win):
    win.navigate("album", "MPREx")
    lists(win.page)[0].play.emit(1)
    win.toggle_mini()
    mini = win.mini
    assert mini.isVisible() and not win.isVisible()
    assert mini.title.toolTip() == win.ctl.current.track.title
    mini.b_next.click()
    assert win.ctl.queue.index == 2
    mini.expand_requested.emit()
    assert win.isVisible() and not mini.isVisible()


# ---------------------------------------------------------------- tocando agora
def test_now_playing_lyrics_live_in_panel(win):
    """A letra fica na aba Letra do painel, que fica aberto junto com a tela."""
    win.navigate("search", "coldplay", filter="songs")
    lists(win.page)[0].play.emit(0)
    win.toggle_now_playing()
    np = win.now_playing
    assert win.now_playing_visible() and not win.panel.isVisible()   # painel começa fechado
    assert np.title.toolTip() == win.ctl.current.track.title
    win._show_lyrics_tab()                       # Ctrl+L abre a Letra sem fechar a tela
    assert win.now_playing_visible() and win.panel.isVisible() and win.panel.tabs.currentIndex() == 1
    from ytmusic_leve.lyrics import parse_lyrics
    ly = parse_lyrics(fx("lyrics"))
    assert win.panel.lyr_view.count() == (len(ly.lines) if ly.synced else len(ly.text.split("\n")))
    win.navigate("explore")  # navegar sai da tela
    assert not win.now_playing_visible()


# ---------------------------------------------------------------- iniciar com o Windows (chave de teste)
TEST_KEY = r"Software\ytmusic-leve-test\Run"


@pytest.fixture
def test_key():
    yield TEST_KEY
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, TEST_KEY)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\ytmusic-leve-test")
    except OSError:
        pass


def test_startup_registry(test_key):
    from ytmusic_leve import startup
    assert startup.state(test_key) == "off"
    startup.enable(test_key)
    assert startup.state(test_key) == "on"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, test_key, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, startup.VALUE, 0, winreg.REG_SZ, '"C:\\outro\\pythonw.exe" "x.pyw"')
    assert startup.state(test_key) == "stale"
    startup.disable(test_key)
    assert startup.state(test_key) == "off"
    assert startup.LAUNCHER.is_file()


# ---------------------------------------------------------------- notificação
def test_notification_only_on_started_playing(qtbot, monkeypatch, tmp_path):
    """restore() (abertura com --hidden) não pode notificar; started_playing com janela oculta sim."""
    monkeypatch.setenv("YTML_DATA_DIR", str(tmp_path))
    from tests.conftest import FakeBackend, FakeResolver
    from tests.ui.test_ui import FixtureApi
    from ytmusic_leve.app import App
    from ytmusic_leve.player import PlayerController
    from ytmusic_leve.models import Track
    app = App.__new__(App)
    from PySide6.QtCore import QSettings
    app.settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    app.settings.setValue("ui/notify", "true")
    app.ctl = PlayerController(FixtureApi(), FakeResolver(), FakeBackend())

    class W:
        def isVisible(self): return False
        def isActiveWindow(self): return False

    class Tray:
        msgs = []
        def isVisible(self): return True
        def showMessage(self, *a): self.msgs.append(a)

    app.win, app.tray = W(), Tray()
    app.ctl.started_playing.connect(app._notify)
    app.ctl.restore({"queue": [Track("v", "Título", duration=100).to_dict()], "index": 0})
    assert Tray.msgs == []
    app.ctl.play()
    app.ctl.resolver.ok("v"); app.ctl.backend.sim_start()
    assert Tray.msgs and Tray.msgs[0][0] == "Título"



def test_mini_opened_mid_song_shows_current_state(win):
    win.navigate("album", "MPREx")
    lists(win.page)[0].play.emit(0)
    ctl = win.ctl
    ctl.resolver.ok(ctl.current.track.video_id); ctl.backend.sim_start(240_000); ctl.backend.sim_pos(60_000)
    win.toggle_mini()
    assert win.mini.slider.maximum() == 240_000 and win.mini.slider.value() == 60_000
    assert win.mini.b_play.playing and not win.mini.b_play.loading  # aberto no meio: já mostra "tocando"
    win.toggle_mini()


def test_mini_alt_f4_returns_to_main(win):
    win.toggle_mini()
    win.mini.close()  # Alt+F4
    assert win.isVisible() and not win.mini.isVisible()
    assert win._prefs.value("mini/pos") is not None


def test_mini_restores_minimized_main(win):
    win.showMinimized()
    win.toggle_mini()
    win.toggle_mini()
    assert win.isVisible() and not win.isMinimized()


def test_typing_hides_history(win):
    win.clear_search_history()
    win._remember_search("coldplay")
    win.search.clear()
    win.show_search_history()
    assert win.search_popup.isVisible() and win.search_popup.mode == "recent"
    win._on_search_edited("a")
    assert not win.search_popup.isVisible()


def test_quit_works_without_console(monkeypatch):
    """pythonw: sys.stdout/sys.stderr são None; o Sair tem de chegar ao os._exit."""
    import sys as _sys
    from ytmusic_leve import app as appmod
    exited = []
    monkeypatch.setattr(appmod, "_hard_exit", lambda: exited.append(0))
    monkeypatch.setattr(_sys, "stdout", None)
    monkeypatch.setattr(_sys, "stderr", None)

    class Dummy:
        def __getattr__(self, name):
            return lambda *a, **k: None
    a = appmod.App.__new__(appmod.App)
    a.save = lambda: None
    a.win = Dummy(); a.backend = Dummy(); a.resolver = Dummy(); a.smtc = Dummy(); a.tray = Dummy()
    a.server = None
    a.quit()
    assert exited == [0]


def test_now_playing_without_track(win):
    win.toggle_now_playing()
    np = win.now_playing
    assert np.title.text() == "Nada tocando" and not np.b_like.isVisible() and not np.b_artist.isVisible()
