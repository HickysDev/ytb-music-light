"""Início: seção "Novos episódios" (lançamentos dos podcasts salvos que ainda não ouvi)."""
from PySide6.QtWidgets import QLabel

from tests.ui.test_ui_auth import awin  # noqa: F401  (fixture)
from tests.ui.test_ui import win  # noqa: F401  (fixture)


def ep(i, **kw):
    d = {"videoId": f"ne{i}", "title": f"Episódio {i}", "videoType": "MUSIC_VIDEO_TYPE_PODCAST_EPISODE",
         "resultType": "episode", "artists": [{"name": "Podcast X", "id": "MPSPx"}], "date": f"há {i} dias",
         "duration": "1:10:00", "thumbnails": [{"url": "https://i.ytimg.com/x.jpg", "width": 480, "height": 270}]}
    d.update(kw)
    return d


def titles(page):
    return [lb.text() for lb in page.findChildren(QLabel) if lb.objectName() == "h2"]


def test_new_episodes_section_hides_heard_and_started(awin, qtbot):
    awin.api.new_episodes = lambda: [ep(1), ep(2), ep(3), ep(4, progress=40)]
    awin.ctl.ep_progress["ne2"] = 30000          # comecei aqui
    awin.ctl.ep_done["ne3"] = 1                  # já terminei
    awin.page_cache.clear()                      # o fixture já abriu o Início (em cache)
    awin.navigate("home")
    page = awin.page
    assert [e["videoId"] for e in page._unheard(awin.api.new_episodes())] == ["ne1"]
    qtbot.waitUntil(lambda: "Novos episódios" in titles(page), timeout=4000)
    assert titles(page).index("Novos episódios") <= 1            # logo no começo do Início


def test_new_episodes_limited_and_after_first_section(awin):
    awin.api.new_episodes = lambda: [ep(i) for i in range(30)]
    awin.page_cache.clear()                      # o fixture já abriu o Início (em cache)
    awin.navigate("home")
    assert len(awin.page._unheard(awin.api.new_episodes())) == awin.page.NEW_EPISODES


def test_no_new_episodes_section_without_login_or_news(win, qtbot):  # noqa: F811
    win.navigate("home")
    qtbot.wait(300)
    assert "Novos episódios" not in titles(win.page)


def test_new_episodes_failure_does_not_break_home(awin, qtbot):
    def boom():
        raise RuntimeError("sem rede")
    awin.api.new_episodes = boom
    awin.page_cache.clear()                      # o fixture já abriu o Início (em cache)
    awin.navigate("home")
    qtbot.waitUntil(lambda: len(titles(awin.page)) > 2, timeout=4000)
    assert "Novos episódios" not in titles(awin.page)


def test_new_episodes_grid_uses_two_columns(awin, qtbot):
    from ytmusic_leve.ui.pages import EpisodeGrid, EpisodeTile
    tiles = [EpisodeTile(f"Ep {i}", "Podcast • há 1 dia • 10:00", []) for i in range(7)]
    g = EpisodeGrid(tiles)
    qtbot.addWidget(g)
    assert [EpisodeGrid._cols_for(w) for w in (1600, 900, 500)] == [2, 2, 1]
    g._place(2)
    assert g.grid.getItemPosition(g.grid.indexOf(tiles[5]))[:2] == (2, 1)
    h2 = g.height()
    g._place(1)
    assert g.height() > h2 and g.grid.getItemPosition(g.grid.indexOf(tiles[4]))[:2] == (4, 0)


def test_new_episodes_section_is_a_grid_with_click(awin, qtbot):
    from ytmusic_leve.ui.pages import EpisodeGrid
    awin.api.new_episodes = lambda: [ep(i) for i in range(5)]
    awin.page_cache.clear()
    awin.navigate("home")
    page = awin.page
    qtbot.waitUntil(lambda: page.findChild(EpisodeGrid) is not None, timeout=4000)
    g = page.findChild(EpisodeGrid)
    assert len(g.tiles) == 5
    opened = []
    page.ctx.open_item = opened.append
    g.tiles[0].clicked.emit()
    assert opened and opened[0]["videoId"] == "ne0"


def test_new_episode_podcast_name_opens_podcast(awin, qtbot):
    from ytmusic_leve.ui.pages import EpisodeGrid
    awin.api.new_episodes = lambda: [ep(1)]
    awin.page_cache.clear()
    awin.navigate("home")
    page = awin.page
    qtbot.waitUntil(lambda: page.findChild(EpisodeGrid) is not None, timeout=4000)
    nav = []
    page.ctx.navigate = lambda *a, **k: nav.append(a)
    page.findChild(EpisodeGrid).tiles[0].podcast_clicked.emit()
    assert nav == [("podcast", "MPSPx")]


def test_clicking_podcast_name_does_not_play_episode(awin, qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from ytmusic_leve.ui.pages import EpisodeGrid, _PodcastLink
    awin.api.new_episodes = lambda: [ep(1)]
    awin.page_cache.clear()
    awin.navigate("home")
    page = awin.page
    qtbot.waitUntil(lambda: page.findChild(EpisodeGrid) is not None, timeout=4000)
    tile = page.findChild(EpisodeGrid).tiles[0]
    nav, opened = [], []
    page.ctx.navigate = lambda *a, **k: nav.append(a)
    page.ctx.open_item = opened.append
    link = tile.findChild(_PodcastLink)
    QTest.mouseClick(link, Qt.MouseButton.LeftButton)
    assert nav == [("podcast", "MPSPx")] and opened == []


def test_ignore_episode_removes_it_from_continue_listening(awin):
    ctl = awin.ctl
    ctl.ep_progress["ne1"] = 600000
    ctl.ep_meta["ne1"] = {"t": "Ep 1", "d": 3600, "a": [], "th": []}
    assert any(e["videoId"] == "ne1" for e in ctl.started_episodes())
    ctl.ignore_episode("ne1")
    assert not any(e["videoId"] == "ne1" for e in ctl.started_episodes())
    assert "ne1" in ctl.ep_ignored and "ne1" in ctl.ep_done
    awin.page_cache.clear()
    awin.navigate("home")
    assert awin.page._started({"videoId": "ne1", "progress": 40}) is False     # nem o progresso do YouTube
    assert awin.page._started({"videoId": "outro", "progress": 40}) is True


def test_listening_again_brings_it_back_and_ignored_survives_snapshot(awin):
    ctl = awin.ctl
    ctl.ignore_episode("ne9")
    assert "ne9" in ctl.snapshot()["ep_ignored"]
    ctl.ep_ignored.clear()
    ctl.restore(ctl.snapshot() | {"ep_ignored": ["ne9"]})
    assert "ne9" in ctl.ep_ignored
    ctl._save_ep_progress("ne9", 120_000)                  # voltei a ouvir
    assert "ne9" not in ctl.ep_ignored and "ne9" not in ctl.ep_done


def test_continue_listening_menu_has_ignore_action(awin, monkeypatch):
    seen = []
    monkeypatch.setattr(awin, "track_menu", lambda t, pos, extra=None, queue_ops=True: seen.append(extra))
    awin.item_menu(dict(ep(1), continuing=True), None)
    awin.item_menu(ep(1), None)
    assert [l for l, _ in seen[0]] == ["Ignorar em Continuar ouvindo"] and seen[1] is None
    awin.ctl.ep_progress["ne1"] = 600000
    seen[0][0][1]()
    assert "ne1" in awin.ctl.ep_ignored and "ne1" not in awin.ctl.ep_progress
