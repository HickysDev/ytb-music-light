"""Testes de interface offscreen com a API servida de fixtures reais (sem rede, sem áudio, sem WinRT)."""
import json
import logging
import os
from pathlib import Path

import pytest

os.environ["YTML_NO_IMAGES"] = "1"

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtWidgets import QLabel, QPushButton  # noqa: E402

from tests.conftest import FakeBackend, FakeResolver  # noqa: E402
from ytmusic_leve.lyrics import parse_lyrics  # noqa: E402
from ytmusic_leve.player import PlayerController  # noqa: E402
from ytmusic_leve.ui.widgets import Card, TrackList  # noqa: E402

FX = Path(__file__).resolve().parents[1] / "fixtures"


def fx(name):
    return json.loads((FX / f"{name}.json").read_text(encoding="utf-8"))


class FixtureApi:
    location = "BR"

    def __init__(self):
        self.calls = []

    def _c(self, name, *a):
        self.calls.append((name, a))

    def home(self, limit=6): self._c("home"); return fx("home")
    def explore(self): self._c("explore"); return fx("explore")
    def charts(self, country="BR"): self._c("charts"); return fx("charts")
    def mood_categories(self): return fx("mood_categories")
    def mood_playlists(self, params): return fx("mood_playlists")
    def suggestions(self, q): return fx("suggestions")
    def lyrics(self, bid, *a, **kw): return fx("lyrics")
    def artist(self, bid): self._c("artist", bid); return fx("artist")
    def artist_albums(self, bid, params): return fx("artist_albums")
    def album(self, bid): self._c("album", bid); return fx("album")
    def playlist(self, pid, limit=200): self._c("playlist", pid, limit); return fx("playlist")
    def podcast(self, bid): return fx("podcast")

    def related(self, bid): return fx("related")

    def search(self, q, filter=None, limit=20):
        self._c("search", q, filter)
        return fx(f"search_{filter}" if filter else "search_all")

    def watch(self, video_id=None, playlist_id=None, radio=False, shuffle=False, limit=25):
        self._c("watch", video_id, playlist_id, radio, shuffle)
        return fx("watch")


@pytest.fixture
def win(qtbot, sync_dispatch, caplog):
    from ytmusic_leve.ui.main_window import MainWindow
    caplog.set_level(logging.WARNING)
    api = FixtureApi()
    ctl = PlayerController(api, FakeResolver(), FakeBackend())
    w = MainWindow(api, ctl)
    qtbot.addWidget(w)
    w.resize(1280, 800)
    w.show()
    yield w
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert not errors, [r.getMessage() for r in errors]


def cards(page):
    return page.findChildren(Card)


def lists(page):
    return [t for t in page.findChildren(TrackList) if t.tracks]


def labels(page):
    return [lb.text() for lb in page.findChildren(QLabel)]


def test_home(win):
    assert win.page.route[0] == "home"
    assert len(cards(win.page)) + len(lists(win.page)) >= 3
    assert not win.page.status.isVisible() or win.page.status.text() != "Carregando…"


def test_explore_and_charts(win):
    win.navigate("explore")
    assert len(cards(win.page)) > 10
    assert any("Paradas" in t for t in labels(win.page))
    btns = [b for b in win.page.findChildren(QPushButton) if b.text() == "Todos os humores e gêneros"]
    btns[0].click()
    assert win.page.route[0] == "moods"
    mood_btn = [b for b in win.page.findChildren(QPushButton) if b.text()][0]
    mood_btn.click()
    assert win.page.route[0] == "mood" and cards(win.page)


@pytest.mark.parametrize("flt", [None, "songs", "videos", "albums", "artists", "playlists", "podcasts", "episodes"])
def test_search_filters(win, flt):
    win.navigate("search", "coldplay", filter=flt)
    assert cards(win.page) or lists(win.page), f"filtro {flt} sem resultados"


def test_search_box_and_chip_replace_history(win):
    win.search.setText("coldplay")
    win.search.returnPressed.emit()
    assert win.page.route[0] == "search"
    n = len(win.history)
    chip = [b for b in win.page.findChildren(QPushButton) if b.text() == "Álbuns"][0]
    chip.click()
    assert dict(win.page.route[2]).get("filter") == "albums" and len(win.history) == n


def test_artist_album_playlist_podcast(win):
    win.navigate("artist", "UCx")
    assert any("Coldplay" in t for t in labels(win.page)) and lists(win.page) and cards(win.page)
    win.navigate("album", "MPREx")
    tl = lists(win.page)[0]
    assert all(t.album and t.album["id"] == "MPREx" for t in tl.tracks)
    assert all(t.thumbnails for t in tl.tracks)  # herdam a capa do álbum
    win.navigate("playlist", "VLx")
    assert lists(win.page)
    win.navigate("podcast", "MPSPx")
    assert lists(win.page) and all(t.is_episode for t in lists(win.page)[0].tracks)


def test_artist_see_all_albums(win):
    win.navigate("artist", "UCx")
    b = [b for b in win.page.findChildren(QPushButton) if b.text() == "Ver tudo"]
    assert b
    for btn in b:
        btn.click()
        if win.page.route[0] == "artist_albums":
            break
        win.back()
    assert win.page.route[0] == "artist_albums" and cards(win.page)


def test_back_forward(win):
    win.navigate("explore")
    win.navigate("album", "MPREx")
    win.back()
    assert win.page.route[0] == "explore"
    win.back()
    assert win.page.route[0] == "home" and not win.b_back.isEnabled()
    win.forward()
    assert win.page.route[0] == "explore"
    win.navigate("search", "x")
    assert not win.b_fwd.isEnabled()


def test_click_song_plays_radio_and_fills_queue(win):
    win.navigate("search", "coldplay", filter="songs")
    tl = lists(win.page)[0]
    first = tl.tracks[0]
    tl.play.emit(0)
    ctl = win.ctl
    assert ctl.current.track.video_id == first.video_id
    assert ctl.resolver.requests[-1] == (first.video_id, False)
    assert len(ctl.queue) > 10  # "a seguir" do watch
    assert win.panel.queue_view.model_.rowCount() == len(ctl.queue)
    assert win.bar.title.text() == first.title


def test_album_play_and_shuffle_buttons(win):
    win.navigate("album", "MPREx")
    album_tracks = lists(win.page)[0].tracks
    [b for b in win.page.findChildren(QPushButton) if b.toolTip() == "Tocar"][0].click()
    assert [e.track.video_id for e in win.ctl.queue.entries] == [t.video_id for t in album_tracks]
    [b for b in win.page.findChildren(QPushButton) if b.toolTip() == "Aleatório"][0].click()
    assert win.ctl.queue.shuffle and len(win.ctl.queue) == len(album_tracks)


def test_playlist_radio_uses_watch(win):
    win.navigate("playlist", "VLPLabc")
    [b for b in win.page.findChildren(QPushButton) if b.toolTip() == "Rádio"][0].click()
    call = [c for c in win.api.calls if c[0] == "watch"][-1]
    assert call[1][1] and not call[1][1].startswith("VL") and call[1][2] is True
    assert len(win.ctl.queue) > 0


def test_track_menu_queue_ops(win):
    chosen = {}

    def fake_exec(menu, pos):
        acts = {a.text(): a for a in menu.actions()}
        chosen["labels"] = list(acts)
        acts[chosen["pick"]].trigger()

    win.exec_menu = fake_exec
    win.navigate("album", "MPREx")
    tl = lists(win.page)[0]
    tl.play.emit(0)
    n = len(win.ctl.queue)
    chosen["pick"] = "Adicionar à fila"
    win.track_menu(tl.tracks[3], QPoint(0, 0))
    q = win.ctl.queue  # entra no bloco "Adicionadas por você", logo após a atual (antes do contexto)
    assert len(q) == n + 1 and q.entries[q.index + 1].track.video_id == tl.tracks[3].video_id
    assert q.entries[q.index + 1].user
    chosen["pick"] = "Tocar em seguida"
    win.track_menu(tl.tracks[5], QPoint(0, 0))
    assert win.ctl.queue.entries[win.ctl.queue.index + 1].track.video_id == tl.tracks[5].video_id
    assert "Ir para o álbum" in chosen["labels"] and "Copiar link" in chosen["labels"]
    chosen["pick"] = "Ir para o álbum"
    win.track_menu(tl.tracks[0], QPoint(0, 0))
    assert win.page.route[0] == "album"
    # menu de card de álbum: adicionar à fila busca as faixas
    chosen["pick"] = "Adicionar à fila"
    before = len(win.ctl.queue)
    win.item_menu({"browseId": "MPREy", "title": "X"}, QPoint(0, 0))
    assert len(win.ctl.queue) > before


def test_queue_panel_move_remove_jump(win):
    win.navigate("album", "MPREx")
    tl = lists(win.page)[0]
    tl.play.emit(0)
    qv = win.panel.queue_view
    ids = [e.track.video_id for e in win.ctl.queue.entries]
    qv.moved.emit(3, 1)
    assert [e.track.video_id for e in win.ctl.queue.entries][1] == ids[3]
    win.ctl.remove(1)
    assert qv.model_.rowCount() == len(ids) - 1
    qv.play.emit(4)
    assert win.ctl.queue.index == 4 and qv.model_.highlight == 4


def test_lyrics_tab_synced(win):
    win.navigate("search", "coldplay", filter="songs")
    lists(win.page)[0].play.emit(0)
    win.panel.tabs.setCurrentIndex(1)
    ly = parse_lyrics(fx("lyrics"))
    assert win.panel.lyr_view.count() == len(ly.lines if ly.synced else ly.text.split("\n"))
    if ly.synced:
        t = ly.lines[3][0] + 10
        win.ctl.resolver.ok(win.ctl.current.track.video_id)
        win.ctl.backend.sim_start()
        win.ctl.backend.sim_pos(t)
        assert win.panel._lyr_active == 3


def test_lyrics_discarded_when_track_changes(win, qtbot):
    from ytmusic_leve import dispatcher
    win.navigate("search", "coldplay", filter="songs")
    tl = lists(win.page)[0]
    dispatcher.init().sync = False
    try:
        win.panel.tabs.setCurrentIndex(1)
        tl.play.emit(0)
        tl.play.emit(1)  # troca antes da resposta chegar
        qtbot.waitUntil(lambda: win.panel.lyr_view.count() > 1, timeout=10000)  # assíncrono: folga com a máquina ocupada
        assert win.panel._loaded_for["lyrics"][1] == tl.tracks[1].video_id
    finally:
        dispatcher.init().sync = True


def test_related_tab(win):
    win.navigate("search", "coldplay", filter="songs")
    lists(win.page)[0].play.emit(0)
    win.panel.tabs.setCurrentIndex(2)
    rv = win.panel.rel_view
    assert rv is not None and (rv.findChildren(Card) or [t for t in rv.findChildren(TrackList) if t.tracks])


def test_player_bar_controls(win):
    bar = win.bar
    win.navigate("album", "MPREx")
    lists(win.page)[0].play.emit(2)
    ctl = win.ctl
    ctl.resolver.ok(ctl.current.track.video_id)
    ctl.backend.sim_start(240_000)
    assert ctl.state == "playing"
    bar.b_play.click()
    assert ctl.backend.calls[-1] == ("pause",)
    bar.b_next.click()
    assert ctl.queue.index == 3
    bar.b_shuffle.click()
    assert ctl.queue.shuffle and bar.b_shuffle.isChecked()
    bar.b_repeat.click()
    assert ctl.queue.repeat == "all"
    bar.vol.setValue(40)
    assert ctl.volume == 40
    bar.b_mute.click()
    assert ctl.muted


def test_highlight_follows_current(win):
    win.navigate("album", "MPREx")
    tl = lists(win.page)[0]
    tl.play.emit(2)
    assert tl.model_.highlight == 2


def test_stale_page_response_ignored(win, qtbot):
    from ytmusic_leve import dispatcher
    dispatcher.init().sync = False
    try:
        win.navigate("artist", "UCx")
        win.navigate("album", "MPREx")
        qtbot.waitUntil(lambda: bool(lists(win.page)), timeout=5000)
        qtbot.wait(300)
        assert win.page.route[0] == "album"
        assert not any("ouvintes mensais" in t for t in labels(win.page))
    finally:
        dispatcher.init().sync = True


def test_api_error_shows_retry(win):
    def boom(*a):
        raise RuntimeError("HTTP 500")
    win.api.album = boom
    win.navigate("album", "MPREx")
    assert "HTTP 500" in win.page.status.text()
    assert [b for b in win.page.findChildren(QPushButton) if b.text() == "Tentar de novo"]


def test_close_hides_instead_of_quit(win):
    win.close()
    assert not win.isVisible()
