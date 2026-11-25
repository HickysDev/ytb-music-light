"""Barra lateral da biblioteca (Playlists / Podcasts / Artistas), Tocando agora e reprodução automática."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.ui.test_ui import win  # noqa: F401
from tests.ui.test_ui_auth import awin, song  # noqa: F401
from ytmusic_leve.models import Track, tracks_from


def rows(sec):
    return [r.title._full for r in sec.rows]


# ---------------------------------------------------------------- barra lateral
def test_sidebar_logged_out_keeps_footer_at_bottom(win):
    side = win.lib_side
    assert side.isVisible() and side.msg.isVisible() and not side.scroll.isVisible()
    b_set = win.nav_buttons["settings"]
    assert b_set.mapTo(win, b_set.rect().topLeft()).y() >= side.mapTo(win, side.rect().bottomLeft()).y()


def test_sidebar_sections_filled_when_logged(awin):
    side = awin.lib_side
    awin.api.library_playlists = lambda limit=None: [
        {"title": "Músicas que gostei", "playlistId": "LM", "description": "Playlist automática", "thumbnails": []},
        {"title": "Novos episódios", "playlistId": "RDPN", "thumbnails": []},
        {"title": "Episódios para mais tarde", "playlistId": "SE", "thumbnails": []},
        {"title": "Minha lista", "playlistId": "PLmine", "owned": True, "description": "Teste • 3 itens", "thumbnails": []}]
    awin.api.library_podcasts = lambda limit=200: [
        {"title": "Novos episódios", "browseId": "VLRDPN", "podcastId": "RDPN", "channel": {"name": "Playlist automática"}},
        {"title": "Pod", "browseId": "MPSPx", "channel": {"name": "Canal"}, "thumbnails": []}]
    awin._refresh_all()
    s = side.sections
    assert side.scroll.isVisible() and not side.msg.isVisible()
    assert rows(s["playlists"]) == ["Músicas que gostei", "Minha lista"]           # sem RDPN/SE
    assert rows(s["podcasts"]) == ["Novos episódios", "Pod"] and s["podcasts"].total == 2
    assert rows(s["artists"]) == ["Artista"]
    assert "2" in s["playlists"].head.text()


def test_sidebar_collapse_click_add_and_logout(awin, monkeypatch):
    s = awin.lib_side.sections
    pl = s["playlists"]
    pl.toggle()
    assert not pl.body.isVisible() and pl.head.text().startswith("▸")
    pl.toggle()
    assert pl.body.isVisible()
    QTest.mouseClick(s["artists"].rows[0], Qt.MouseButton.LeftButton)
    assert awin.page.route[0] == "artist"
    QTest.mouseClick(s["podcasts"].rows[0], Qt.MouseButton.LeftButton)
    assert awin.page.route[0] == "podcast"
    QTest.mouseClick(pl.rows[1], Qt.MouseButton.LeftButton)
    assert awin.page.route[0] == "playlist"
    called = []
    monkeypatch.setattr(awin, "create_playlist_dialog", lambda *a: called.append(1))
    pl.add.click()
    assert called == [1]
    awin._on_account_changed(False)
    assert awin.lib_side.msg.isVisible() and all(sec.total == 0 for sec in s.values())


def test_sidebar_long_section_shows_see_all(awin):
    from ytmusic_leve.ui.library_side import MAX_ITEMS
    awin.lib_side.set_artists([{"browseId": f"UC{i}", "artist": f"A{i}"} for i in range(MAX_ITEMS + 5)])
    sec = awin.lib_side.sections["artists"]
    assert len(sec.rows) == MAX_ITEMS and sec.total == MAX_ITEMS + 5


def test_subscribe_reloads_artist_section(awin):
    calls = []
    awin.api.library_subscriptions = lambda limit=200: (calls.append(1), [])[1]
    b = awin.toggle_button("Inscrever-se", "Inscrito ✓", False, lambda on: awin.api.subscribe("UCa", on),
                           on_done=lambda _on: awin.library_changed("artists"))
    b.click()
    assert calls == [1] and awin.lib_side.sections["artists"].total == 0


# ---------------------------------------------------------------- tocando agora
def play_song(w, **kw):
    t = tracks_from([song(1, **kw)])[0]
    w.ctl.play_tracks([t], 0)
    return t


def test_now_playing_shows_track_and_actions(awin):
    t = play_song(awin)
    awin.toggle_now_playing()
    np = awin.now_playing
    assert np.title.text() == t.title and np.sub.plain_text() == "Artista · Álbum"
    assert np.b_like.isVisible() and np.b_save.isVisible() and np.b_artist.isVisible()
    awin._chosen["pick"] = None
    np.b_save.click()
    assert "+ Nova playlist…" in awin._chosen["labels"]
    np.b_artist.click()                                   # navega e sai da tela
    assert awin.page.route[0] == "artist" and not awin.now_playing_visible()


def test_like_syncs_between_bar_and_now_playing(awin):
    from ytmusic_leve.ui.widgets import icon
    t = play_song(awin)
    awin.toggle_now_playing()
    np = awin.now_playing
    awin.bar.b_like.click()                               # curtir pela barra
    assert t.like == "LIKE" and np.b_like.toolTip() == "Remover curtida"
    awin.api.fail_with = RuntimeError("rede")
    np.b_like.click()                                     # falha: volta e as duas telas refletem
    assert t.like == "LIKE" and np.b_like.toolTip() == "Remover curtida"
    assert awin.bar.b_like.icon().cacheKey() == icon("liked", 18).cacheKey()


def test_now_playing_hides_account_actions_when_logged_out(awin):
    play_song(awin)
    awin.toggle_now_playing()
    awin.api.logged_in = False
    awin.account.changed.emit(False)
    np = awin.now_playing
    assert np.b_like.isHidden() and np.b_save.isHidden() and not np.b_radio.isHidden()


def test_now_playing_episode_artist_goes_to_podcast(awin):
    play_song(awin, artists=[{"name": "Pod", "id": "MPSPabc"}])
    assert awin.artist_target(awin.ctl.current.track) == ("podcast", "MPSPabc")
    play_song(awin, artists=[{"name": "Sem id"}])
    awin.toggle_now_playing()
    assert not awin.now_playing.b_artist.isVisible()


def test_now_playing_narrow_window(awin):
    play_song(awin)
    awin.toggle_now_playing()
    np = awin.now_playing
    np.resize(500, 520)
    assert np.b_radio.text() == "Rádio" and np.b_artist.text() == "Artista"
    assert 96 <= np.cover.width() <= 420
    np.resize(900, 800)
    assert np.b_radio.text() == "Iniciar rádio"


# ---------------------------------------------------------------- reprodução automática
def tr(n):
    return [Track(f"v{i}", f"T{i}", duration=200) for i in range(n)]


@pytest.mark.parametrize("ctl", ["direto"], indirect=True)
def test_autoplay_off_goes_idle_at_end(ctl):
    api, res, be = ctl._fakes
    ctl.set_autoplay(False)
    ctl.play_tracks(tr(1), 0)
    res.ok("v0"); be.sim_start(200_000); be.sim_pos(199_500)
    be.ended.emit()
    assert ctl.state == "idle" and api.watch_calls == []


@pytest.mark.parametrize("ctl", ["direto"], indirect=True)
def test_autoplay_off_next_on_last_keeps_playing(ctl):
    api, res, be = ctl._fakes
    msgs = []
    ctl.message.connect(msgs.append)
    ctl.set_autoplay(False)
    ctl.play_tracks(tr(1), 0)
    res.ok("v0"); be.sim_start(200_000)
    ctl.next()
    assert ctl.state == "playing" and msgs[-1] == "Fim da fila" and api.watch_calls == []


def test_autoplay_toggle_in_panel_and_setting(win, qapp, tmp_path):
    from PySide6.QtCore import QSettings
    from tests.conftest import FakeApi, FakeBackend, FakeResolver
    from ytmusic_leve.app import App
    from ytmusic_leve.player import PlayerController
    app = App.__new__(App)
    app.settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    app.ctl = PlayerController(FakeApi(), FakeResolver(), FakeBackend())
    assert app.apply_setting("autoplay", False) and app.ctl.autoplay is False
    assert app.settings.value("player/autoplay") == "false"
    sw = win.panel.autoplay_sw
    assert sw.isChecked()
    win.setting_applier = lambda k, v: (win.ctl.set_autoplay(v), True)[1]
    sw.click()
    assert not sw.isChecked() and win.ctl.autoplay is False
    win.setting_applier = lambda k, v: False                 # falhou: o interruptor volta
    sw.click()
    assert not sw.isChecked()


# ---------------------------------------------------------------- responsividade e clique na barra
LONG = ("Política nos games, reclamação contra game 2D e inventando um jogo I XdC SAC 22 — edição especial "
        "com convidados e muitas outras coisas no título")


@pytest.mark.parametrize("size", [(900, 560), (1100, 700), (1360, 860), (1920, 1040), (1280, 600), (2560, 1400)])
def test_now_playing_never_overlaps(awin, qtbot, size):
    """Título nunca por cima da capa; tudo cabe na tela em qualquer tamanho de janela."""
    play_song(awin, title=LONG)
    awin.resize(*size)
    awin.toggle_now_playing()
    qtbot.wait(30)
    np = awin.now_playing
    g = lambda w: w.geometry()  # noqa: E731
    assert g(np.cover).bottom() < g(np.title).top(), size
    assert g(np.title).bottom() <= g(np.sub).top(), size
    assert g(np.sub).bottom() < g(np.b_radio).top(), size
    assert g(np.b_radio).bottom() <= np.height(), size
    lines = np.title.heightForWidth(np.title.width()) // np.title.fontMetrics().lineSpacing()
    assert lines <= 2 and np.title.toolTip() == LONG
    assert np.title.text() == LONG or np.title.text().endswith("…")  # cabe inteiro ou corta em 2 linhas


def test_bar_click_outside_controls_opens_now_playing(awin):
    play_song(awin)
    bar = awin.bar
    from PySide6.QtCore import QPoint
    QTest.mouseClick(bar.cover, Qt.MouseButton.LeftButton)          # capa: abre…
    assert awin.now_playing_visible()
    QTest.mouseClick(bar.cover, Qt.MouseButton.LeftButton)          # …e fecha
    assert not awin.now_playing_visible()
    QTest.mouseClick(bar.b_play, Qt.MouseButton.LeftButton)          # botão: só a ação dele
    assert not awin.now_playing_visible()
    QTest.mouseClick(bar.slider, Qt.MouseButton.LeftButton)          # barra de tempo
    assert not awin.now_playing_visible()
    QTest.mouseClick(bar.title, Qt.MouseButton.LeftButton)           # título: vai para o álbum
    assert not awin.now_playing_visible() and awin.page.route[0] == "album"
    QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(4, 4))  # canto vazio da barra
    assert awin.now_playing_visible()
