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
def test_sidebar_library_fills_column_and_account_is_top_right(win):
    side = win.lib_side
    assert side.isVisible() and side.msg.isVisible() and not side.scroll.isVisible()
    col = side.parentWidget()
    assert side.mapTo(col, side.rect().bottomLeft()).y() >= col.height() - 30     # biblioteca até o fim
    for w in (win.nav_buttons["settings"], win.account):                          # conta e engrenagem no topo,
        p = w.mapTo(win, w.rect().topLeft())                                      # no canto direito
        assert p.y() < 80 and p.x() > win.width() // 2


def test_sidebar_sections_filled_when_logged(awin):
    awin._recent = {}                                   # "ouvidos recentes" de outros testes mudariam a ordem
    awin._prefs.remove("library/recent")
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
    assert np.b_radio.text() == "Rádio"                  # pílulas com ícone: texto curto em qualquer largura
    assert np.b_radio.height() == np.b_save.height() == 38  # altura fixa: o raio arredonda de verdade


def test_now_playing_fullscreen_cinema(awin):
    """F11/botão: janela em tela cheia só com o que toca (sem barra, lateral e topo); Esc sai e devolve tudo."""
    t = play_song(awin)
    awin.toggle_now_playing()
    np = awin.now_playing
    awin.set_np_fullscreen(True)
    assert awin._np_full and np.fullscreen and awin.isFullScreen()
    assert awin.bar.isHidden() and awin.split.widget(0).isHidden() and awin.search.isHidden()
    assert np._norm.isHidden() and not np.fs.isHidden() and np.stage.parent() is np.fs.left
    assert np.fs.title.text() == t.title and not np.fs.t_pos.isHidden()
    np.fs.b_play.click()                                   # controles funcionam na tela cheia
    assert not np.fs.b_blur.isChecked() and awin._prefs.value("np/fs_blur", "false") in ("false", False)
    np.fs.b_blur.click()                                   # desfoque da capa ao fundo: liga e lembra
    assert np.blur_pref() and awin._prefs.value("np/fs_blur") in ("true", True)
    play_song(awin)                                        # próxima faixa mantém a escolha
    assert np.fs.b_blur.isChecked()
    np.fs.b_blur.click()
    awin._escape()                                         # 1º Esc: sai só da tela cheia
    assert not awin._np_full and not awin.isFullScreen() and awin.now_playing_visible()
    assert awin.bar.isVisible() and awin.split.widget(0).isVisible() and awin.search.isVisible()
    assert np.stage.parent() is np._norm and not np.stage.isHidden()
    awin.set_np_fullscreen(True)
    awin.navigate("settings")                              # sair da tela por outro caminho também restaura
    assert not awin._np_full and awin.bar.isVisible()


def test_background_reload_keeps_now_playing_and_fullscreen(awin):
    """Recarga em segundo plano (conta verificada de novo, biblioteca mudou) não tira o usuário da tela cheia."""
    play_song(awin)
    awin.toggle_now_playing()
    awin.set_np_fullscreen(True)
    awin.reload()
    awin.account.changed.emit(True)
    assert awin.now_playing_visible() and awin._np_full and awin.isFullScreen()
    awin.set_np_fullscreen(False)
    awin.navigate("settings")                              # navegar de propósito continua saindo da tela
    assert not awin.now_playing_visible()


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
    QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(300, 50))  # área vazia ao lado do tempo
    assert awin.now_playing_visible()


def test_sidebar_shows_four_most_recent_and_see_all(awin):
    """Só os 4 ouvidos mais recentemente; o resto em "Ver todos (N)", que abre a Biblioteca."""
    from PySide6.QtWidgets import QPushButton
    pls = [{"title": f"P{i}", "playlistId": f"PL{i}", "thumbnails": []} for i in range(7)]
    awin.lib_side.set_playlists(pls)
    sec = awin.lib_side.sections["playlists"]
    assert rows(sec) == ["P0", "P1", "P2", "P3"] and sec.total == 7     # nada tocado: ordem da biblioteca
    awin.navigate("playlist", "VLPL5")                                    # tocar a partir da página conta
    awin.play_list([Track("x", "X", duration=10)], 0)
    awin.play_item({"title": "P6", "playlistId": "PL6"})                  # ▶ da barra lateral/card também
    assert rows(sec)[:2] == ["P6", "P5"]                                  # mais recente primeiro
    more = sec.more_row                                                   # capas empilhadas + "+3 Ver todas ›"
    assert more is not None and len(more._imgs) == 3
    from PySide6.QtWidgets import QLabel
    assert "+3" in [lb.text() for lb in more.findChildren(QLabel)]
    QTest.mouseClick(more, Qt.MouseButton.LeftButton)
    assert awin.page.route[0] == "library"


def test_recent_survives_restart(awin):
    awin.mark_recent("PLabc")
    from ytmusic_leve.ui.main_window import MainWindow
    del awin._recent                                                       # relê do arquivo de configurações
    assert "PLabc" in awin.recent_times()


def test_autosave_does_not_leave_fullscreen(awin, tmp_path):
    """O salvamento periódico do app não pode desfazer a tela cheia (isso a tirava de vez em quando)."""
    from types import SimpleNamespace

    from PySide6.QtCore import QSettings

    from ytmusic_leve.app import App
    play_song(awin)
    awin.toggle_now_playing()
    awin.set_np_fullscreen(True)
    st = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    fake = SimpleNamespace(settings=st, win=awin, ctl=awin.ctl)
    App.save(fake)
    assert awin._np_full and awin.isFullScreen()
    assert st.value("window/geometry") is None              # em tela cheia não grava a janela
    awin.set_np_fullscreen(False)
    App.save(fake)
    assert st.value("window/geometry") is not None


def test_fullscreen_who_row_shows_artist_faces_and_album(awin):
    """Tela cheia: fotos dos artistas (pilha) + capa do álbum ao lado dos nomes; sem álbum some a parte do álbum."""
    from ytmusic_leve.ui.now_playing import WhoRow
    play_song(awin)
    awin.toggle_now_playing()
    who = awin.now_playing.fs.sub
    assert isinstance(who, WhoRow) and who.artists.plain_text() == "Artista" and who.album.plain_text() == "Álbum"
    assert who.cover.isVisibleTo(who) and who.album.isVisibleTo(who)
    WhoRow._ART.update({"a1": "http://x/a.jpg", "a2": "http://x/b.jpg"})
    t = Track("v9", "Solo", artists=[{"name": "A", "id": "a1"}, {"name": "B", "id": "a2"}], duration=100)
    who.set_track(t)
    assert who.faces.width() == who.faces.SIZE + who.faces.STEP and not who.album.isVisibleTo(who)
    assert who.artists.plain_text() == "A, B"


def test_every_artist_link_redirects_to_the_right_page(awin):
    """Artista de música (UC…), de vídeo/canal e de podcast (MPSP…): botão do Tocando agora, link da barra, da tela
    cheia e o menu da faixa abrem a página certa (artista ou podcast)."""
    from ytmusic_leve.ui.player_bar import PlayerBar  # noqa: F401
    for aid, kind in (("UCmusic123", "artist"), ("UCchannel456", "artist"), ("MPSPpod789", "podcast")):
        play_song(awin, artists=[{"name": "Fulano", "id": aid}])
        awin.toggle_now_playing() if not awin.now_playing_visible() else None
        np = awin.now_playing
        got = []
        awin.navigate = lambda k, *a, got=got, **kw: got.append((k, a[0] if a else None))
        np.b_artist.click()                                           # botão "Artista"
        awin.bar._go_artist()                                         # clique no nome na barra
        np.sub.navigate.emit(kind, aid)                               # links da linha de baixo do título
        np.fs.sub.navigate.emit(kind, aid)                            # linha da tela cheia
        assert got[:2] == [(kind, aid)] * 2 and got[2:] == [(kind, aid)] * 2, (aid, got)
        del awin.navigate
    t = play_song(awin, artists=[{"name": "Sem id"}])
    assert awin.artist_target(t) is None and not awin.now_playing.b_artist.isVisible()


def test_context_menus_follow_youtube_music_by_kind(awin):
    """Botão direito e ⋮: cada tipo tem o seu conjunto de ações (com cabeçalho e ícones), no estilo do YouTube Music."""
    from PySide6.QtCore import QPoint
    from ytmusic_leve.ui.menus import StyledMenu
    awin.api.in_library = lambda kind, ident: False
    awin.api.library_podcasts = lambda limit=200: []
    labels = {}

    def open_(name, item):
        awin._chosen.pop("pick", None)
        awin.item_menu(item, QPoint(0, 0))
        labels[name] = list(awin._chosen["labels"])
    open_("album", {"resultType": "album", "browseId": "MPREb_x", "title": "Disco", "audioPlaylistId": "OLAK5uy_a",
                    "artists": [{"name": "Banda", "id": "UCbanda"}], "thumbnails": []})
    assert labels["album"] == ["Tocar", "Aleatório", "Iniciar rádio", "Tocar em seguida", "Adicionar à fila",
                               "Salvar na biblioteca", "Ir para Banda", "Abrir", "Copiar link"]
    open_("playlist", {"resultType": "playlist", "browseId": "VLPL1", "title": "Lista", "thumbnails": []})
    assert "Salvar na biblioteca" in labels["playlist"] and "Iniciar rádio" in labels["playlist"]
    open_("artist", {"resultType": "artist", "browseId": "UCbanda", "artist": "Banda", "thumbnails": []})
    assert labels["artist"][:3] == ["Tocar", "Aleatório", "Iniciar rádio"] and "Inscrever-se" in labels["artist"]
    open_("podcast", {"resultType": "podcast", "browseId": "MPSPpod", "title": "Pod", "thumbnails": []})
    assert labels["podcast"] == ["Abrir", "Salvar na biblioteca", "Copiar link"]
    # a música: ações na ordem do YouTube Music e menu estilizado (cabeçalho com a capa)
    t = play_song(awin)
    seen = {}
    old = awin.exec_menu

    def peek(menu, pos):
        seen["menu"] = menu
        old(menu, pos)
    awin.exec_menu = peek
    awin.track_menu(t, QPoint(0, 0))
    assert isinstance(seen["menu"], StyledMenu) and seen["menu"].objectName() == "ctxmenu"
    lb = awin._chosen["labels"]
    assert lb.index("Tocar em seguida") < lb.index("Iniciar rádio") < lb.index("Curtir") < lb.index("Copiar link")
    assert "Salvar na playlist/+ Nova playlist…" in lb
