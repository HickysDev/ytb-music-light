"""Botões no hover: ▶/⋮ nos cards, ▶ na barra lateral, ▶ 👍 👎 ⋮ nas faixas; painel começa fechado."""
import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from tests.ui.test_ui import lists, win  # noqa: F401
from tests.ui.test_ui_auth import awin, song  # noqa: F401
from ytmusic_leve.models import Track, tracks_from


def enter(w):
    QApplication.sendEvent(w, QEvent(QEvent.Type.Enter))


# ---------------------------------------------------------------- cards
def test_card_overlay_buttons(win, monkeypatch):
    from ytmusic_leve.ui.widgets import Card
    win.navigate("home")
    page = win.page
    played, opened, menus = [], [], []
    monkeypatch.setattr(win, "play_item", lambda it: played.append(it))
    monkeypatch.setattr(win, "open_item", lambda it: opened.append(it))
    monkeypatch.setattr(win, "item_menu", lambda it, pos: menus.append(it))
    item = {"title": "Lista", "playlistId": "PLx", "thumbnails": []}
    c = page.card_for(item)
    c.setParent(page.body)
    c.show()
    assert c.b_play is None                                     # criados só no 1º hover (página monta rápido)
    enter(c)
    assert not c.b_play.isHidden() and not c.b_more.isHidden()
    QTest.mouseClick(c.b_play, Qt.MouseButton.LeftButton)
    assert played == [item] and opened == []                    # ▶ toca, não abre a página
    c.b_more.click()
    assert menus == [item]
    QApplication.sendEvent(c, QEvent(QEvent.Type.Leave))
    assert c.b_play.isHidden()
    art = page.card_for({"artist": "Banda", "browseId": "UCx", "subscribers": "1", "thumbnails": []})
    art.setParent(page.body)
    enter(art)
    assert not art.b_play.isHidden() and not art.b_more.isHidden()   # artista agora também tem o menu ⋮


def test_play_item_for_each_kind(win, monkeypatch):
    calls = []
    monkeypatch.setattr(win, "play_track", lambda t: calls.append(("track", t.video_id)))
    monkeypatch.setattr(win, "play_list", lambda tr, i, shuffle=None, origin="", **_kw: calls.append(("list", [t.video_id for t in tr], origin, [t.is_episode for t in tr])))
    monkeypatch.setattr(win, "play_watch", lambda pid, radio=False, origin="", **_kw: calls.append(("watch", pid, origin)))
    win.play_item({"videoId": "v1", "title": "Faixa"})
    assert calls[-1] == ("track", "v1")
    win.api.playlist = lambda pid, limit=200: {"tracks": [song(1), song(2)]}
    win.play_item({"title": "Lista", "playlistId": "PLx"})
    assert calls[-1][:3] == ("list", ["s1", "s2"], "Playlist · Lista")
    win.play_item({"artist": "Banda", "browseId": "UCx", "shuffleId": "RDsh", "subscribers": "1"})
    assert calls[-1] == ("watch", "RDsh", "Rádio · Banda")
    win.api.artist = lambda bid: {"radioId": "RDrad"}
    win.play_item({"artist": "Outra", "browseId": "UCy", "subscribers": "1"})
    assert calls[-1] == ("watch", "RDrad", "Rádio · Outra")
    win.api.podcast = lambda bid: {"title": "Pod", "episodes": [song(7), song(8)]}
    win.play_item({"title": "Pod", "browseId": "MPSPabc"})
    kind, ids, origin, eps = calls[-1]
    assert kind == "list" and ids == ["s7", "s8"] and origin == "Podcast · Pod" and all(eps)


# ---------------------------------------------------------------- barra lateral
def test_library_row_play_button(awin, monkeypatch):
    played = []
    monkeypatch.setattr(awin, "play_item", lambda it: played.append(it))
    awin.lib_side.set_playlists([{"title": "Minha", "playlistId": "PLmine", "thumbnails": []}])
    row = awin.lib_side.sections["playlists"].rows[0]
    assert row.b_play.isHidden()
    enter(row)
    assert not row.b_play.isHidden()
    row.b_play.click()
    assert played and played[0]["playlistId"] == "PLmine"


# ---------------------------------------------------------------- faixas
def track_list(w, tracks, **kw):
    from ytmusic_leve.ui.widgets import TrackList
    tl = TrackList(**kw)
    tl.set_tracks(tracks)
    tl.resize(700, tl.height())
    tl.show()
    return tl


def zone(tl, row, name):
    idx = tl.model_.index(row)
    return tl.itemDelegate().zones(tl.visualRect(idx), idx).get(name)


def test_track_row_zones_and_clicks(qtbot):
    tl = track_list(None, [Track(f"v{i}", f"T{i}", duration=200) for i in range(3)], actions=True, rating=True)
    qtbot.addWidget(tl)
    played, acts = [], []
    tl.play.connect(played.append)
    tl.action.connect(lambda r, n, p: acts.append((r, n)))
    vp = tl.viewport()
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, pos=zone(tl, 1, "play").center())
    assert played == [1]                                          # ▶ na miniatura: 1 clique toca
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, pos=zone(tl, 1, "like").center())
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, pos=zone(tl, 2, "more").center())
    assert acts == [(1, "like"), (2, "more")] and played == [1]
    QTest.mouseDClick(vp, Qt.MouseButton.LeftButton, pos=zone(tl, 0, "dislike").center())
    assert played == [1]                                          # duplo clique num botão não toca
    text_pt = QPoint(zone(tl, 0, "play").right() + 60, zone(tl, 0, "play").center().y())
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, pos=text_pt)
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, pos=zone(tl, 0, "more").center())
    assert acts[-1] == (2, "more")                                # apertou no texto e soltou no ⋮: nada
    tl.set_highlight(1)
    assert zone(tl, 1, "play") is None and zone(tl, 1, "more") is not None   # linha tocando: sem ▶


def test_track_row_without_login_and_queue_without_actions(qtbot):
    from ytmusic_leve.ui.side_panel import QueueView
    tl = track_list(None, [Track("v0", "T0", duration=200)], actions=True, rating=False)
    qtbot.addWidget(tl)
    assert zone(tl, 0, "like") is None and zone(tl, 0, "more") is not None
    q = QueueView()
    qtbot.addWidget(q)
    q.set_tracks([Track("v0", "T0", duration=200)])
    idx = q.model_.index(0)
    assert q.itemDelegate().zones(q.visualRect(idx), idx) == {}


def test_numbered_and_episode_rows(qtbot):
    tl = track_list(None, [Track("v0", "T0", duration=200)], actions=True, numbers=True, thumbs=False)
    qtbot.addWidget(tl)
    assert zone(tl, 0, "play").width() <= 30                      # sem miniatura: ▶ no lugar do número
    t = Track("e0", "Ep", duration=3000)
    t.is_episode = True
    ep = track_list(None, [], actions=True, rating=True)
    qtbot.addWidget(ep)
    ep.model_.episode_fn = lambda tr: ("new", "Novo", 0)
    ep.set_tracks([t])
    z = ep.itemDelegate().zones(ep.visualRect(ep.model_.index(0)), ep.model_.index(0))
    assert set(z) == {"play", "more"} and z["play"].width() == 120


def test_page_track_actions_rate_and_menu(awin):
    awin.navigate("search", "coldplay", filter="songs")
    tl = lists(awin.page)[0]
    assert tl.actions and tl.rating
    t = tl.tracks[0]
    t.like = "INDIFFERENT"
    tl.action.emit(0, "like", QPoint(0, 0))
    assert t.like == "LIKE"
    tl.action.emit(0, "like", QPoint(0, 0))
    assert t.like == "INDIFFERENT"
    awin._chosen.pop("labels", None)
    tl.action.emit(0, "more", QPoint(0, 0))
    assert "Iniciar rádio" in awin._chosen["labels"]


# ---------------------------------------------------------------- painel
def test_app_restore_starts_with_panel_hidden(win, tmp_path):
    from PySide6.QtCore import QSettings
    from ytmusic_leve.app import App
    app = App.__new__(App)
    app.settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    app.settings.setValue("window/panel", "true")        # valor antigo salvo não reabre o painel
    app.win, app.ctl = win, win.ctl
    app._restore()
    assert win.panel.isHidden() and not win.bar.b_panel.isChecked()
    win.toggle_panel()                                    # abre só com o clique
    assert win.panel.isVisible()


def test_artist_and_album_names_are_links(awin, qtbot):
    """Como no site: cada artista e o álbum no subtítulo levam à página deles."""
    awin.navigate("search", "coldplay", filter="songs")
    t = Track("vx", "Alicia", artists=[{"name": "Lorien Testard", "id": "UCl"}, {"name": "Sem página", "id": None}],
              album={"name": "Clair Obscur", "id": "MPREco"}, duration=170)
    tl = lists(awin.page)[0]
    tl.set_tracks([t] + tl.tracks[1:])
    idx = tl.model_.index(0)
    z = tl.itemDelegate().zones(tl.visualRect(idx), idx)
    links = sorted(k for k in z if k.startswith("link:"))
    assert links == ["link:album:MPREco", "link:artist:UCl"]          # quem não tem id não vira link
    vp = tl.viewport()
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, pos=z["link:artist:UCl"].center())
    assert awin.page.route[:2] == ("artist", ("UCl",))
    awin.back()
    tl = lists(awin.page)[0]
    tl.set_tracks([t] + tl.tracks[1:])
    z = tl.itemDelegate().zones(tl.visualRect(tl.model_.index(0)), tl.model_.index(0))
    QTest.mouseClick(tl.viewport(), Qt.MouseButton.LeftButton, pos=z["link:album:MPREco"].center())
    assert awin.page.route[:2] == ("album", ("MPREco",))


def test_hovered_row_still_draws_title(qtbot):
    """Regressão: com o mouse em cima, título e subtítulo continuam aparecendo (não só os botões)."""
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QStyle, QStyleOptionViewItem
    t = Track("v0", "Titulo bem visivel", artists=[{"name": "Artista", "id": "UCa"}], duration=200)
    tl = track_list(None, [t], actions=True, rating=True)
    qtbot.addWidget(tl)
    d, idx = tl.itemDelegate(), tl.model_.index(0)

    def ink(hover):
        img = QImage(700, 56, QImage.Format.Format_ARGB32)
        img.fill(0)
        opt = QStyleOptionViewItem()
        opt.rect = tl.visualRect(idx).translated(0, -tl.visualRect(idx).top())
        opt.font = tl.font()
        if hover:
            opt.state |= QStyle.StateFlag.State_MouseOver
        p = QPainter(img)
        d.paint(p, opt, idx)
        p.end()
        # pixels claros na faixa do título (à direita da miniatura, antes dos botões)
        return sum(1 for x in range(70, 400) for y in range(10, 30) if img.pixelColor(x, y).lightness() > 150)
    assert ink(False) > 50 and ink(True) > 50


def test_bar_now_playing_and_queue_names_are_links(awin, qtbot):
    """Barra de baixo, Tocando agora e fila: cada artista e o álbum abrem a página deles."""
    t = Track("vj", "Joseph", artists=[{"name": "Falling In Reverse", "id": "UCf"}, {"name": "Corey Taylor", "id": "UCc"}],
              album={"name": "Popular Monster", "id": "MPREp"}, duration=200)
    awin.ctl.play_tracks([t, Track("v2", "Outra", artists=[{"name": "Banda", "id": "UCb"}], duration=100)], 0)
    bar = awin.bar.artist
    assert bar.plain_text() == "Falling In Reverse, Corey Taylor • Popular Monster"   # "artista • álbum"
    bar.linkActivated.emit("artist:UCc")
    assert awin.page.route[:2] == ("artist", ("UCc",))
    bar.linkActivated.emit("album:MPREp")
    assert awin.page.route[:2] == ("album", ("MPREp",))
    awin.toggle_now_playing()
    np = awin.now_playing
    assert np.sub.plain_text() == "Falling In Reverse, Corey Taylor · Popular Monster"
    np.sub.linkActivated.emit("artist:UCf")
    assert awin.page.route[:2] == ("artist", ("UCf",)) and not awin.now_playing_visible()
    awin.toggle_panel()
    q = awin.panel.queue_view
    qtbot.waitExposed(q)
    idx = q.model_.index(1)
    z = q.itemDelegate().zones(q.visualRect(idx), idx)
    assert set(z) == {"link:artist:UCb"}                      # fila: só os links, sem ▶/👍/⋮
    QTest.mouseClick(q.viewport(), Qt.MouseButton.LeftButton, pos=z["link:artist:UCb"].center())
    assert awin.page.route[:2] == ("artist", ("UCb",))


def test_link_label_shows_hand_cursor_on_link(qtbot):
    """Barra de baixo / Tocando agora: mão sobre o nome (o redesenho do sublinhado não pode apagá-la)."""
    from ytmusic_leve.ui.widgets import LinkLabel
    lab = LinkLabel()
    qtbot.addWidget(lab)
    lab.resize(400, 24)
    lab.set_track(Track("v", "T", artists=[{"name": "Don Toliver", "id": "UCd"}], album={"name": "GTA VI", "id": "MPREg"}))
    lab.show()
    lab.linkHovered.emit("album:MPREg")
    assert lab.cursor().shape() == Qt.CursorShape.PointingHandCursor and "underline" in lab.text()
    lab.linkHovered.emit("")
    assert lab.cursor().shape() != Qt.CursorShape.PointingHandCursor and "underline" not in lab.text()



def test_bar_hides_album_line_without_album(awin):
    awin.ctl.play_tracks([Track("ep", "Episódio", artists=[{"name": "Pod", "id": None}], duration=100)], 0)
    assert awin.bar.artist.plain_text() == "Pod"                          # sem álbum: só o artista


def test_card_shows_now_playing_and_toggles(win, monkeypatch):
    """▶ do card toca sem abrir a página: o próprio card passa a mostrar que está tocando."""
    win.navigate("home")
    page = win.page
    win.api.playlist = lambda pid, limit=200: {"tracks": [song(1), song(2)]}
    item = {"title": "Lista", "playlistId": "PLx", "thumbnails": []}
    other = {"title": "Outra", "playlistId": "PLy", "thumbnails": []}
    c, o = page.card_for(item), page.card_for(other)
    for x in (c, o):
        x.setParent(page.body)
        x.show()
    QTest.mouseClick(c._ensure_overlay() or c.b_play, Qt.MouseButton.LeftButton)
    assert win.ctl.state == "loading" and c.is_now and not o.is_now
    assert not c.b_play.isHidden() and c.b_play.state == "loading"      # visível sem o mouse em cima
    win.ctl.resolver.ok(win.ctl.current.track.video_id)
    win.ctl.backend.sim_start()
    assert c.b_play.state == "playing"                                    # equalizador animado
    QTest.mouseClick(c.b_play, Qt.MouseButton.LeftButton)                 # tocando: clicar pausa…
    win.ctl.backend.playing.emit(False)
    assert win.ctl.state == "paused" and c.b_play.state == "paused"
    n = len(win.api.calls)
    QTest.mouseClick(c.b_play, Qt.MouseButton.LeftButton)                 # …e continua, sem recomeçar a lista
    assert not any(k == "playlist" for k, _ in win.api.calls[n:])
    win.play_track(Track("zz", "Outra coisa", duration=10))               # tocou outra coisa: desmarca
    assert not c.is_now
