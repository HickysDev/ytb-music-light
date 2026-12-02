"""Seleção em lote: caixinha no canto direito da linha + barra com salvar na playlist, adicionar à fila, em seguida."""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from tests.ui.test_ui import lists, win  # noqa: F401  (fixture)
from tests.ui.test_ui_auth import awin  # noqa: F401  (fixture)


def zone_center(tl, row, name):
    idx = tl.model_.index(row)
    return tl.itemDelegate().zones(tl.visualRect(idx), idx)[name].center()


def click(tl, pos, mods=Qt.KeyboardModifier.NoModifier):
    QTest.mouseClick(tl.viewport(), Qt.MouseButton.LeftButton, mods, pos)


def open_songs(awin):
    awin.navigate("library", tab="songs")
    return lists(awin.page)[0]


def test_select_zone_sits_right_of_more_button(awin):
    tl = open_songs(awin)
    idx = tl.model_.index(0)
    z = tl.itemDelegate().zones(tl.visualRect(idx), idx)
    assert "select" in z and z["select"].left() > z["more"].right() - 1


def test_checkbox_click_shows_bar_and_row_click_toggles(awin):
    tl = open_songs(awin)
    bar = awin.sel_bar
    assert not bar.isVisible()
    click(tl, zone_center(tl, 0, "select"))
    assert tl.model_.selected == {0} and bar.isVisible() and bar.count.text() == "1 selecionada"
    click(tl, QPoint(120, tl.visualRect(tl.model_.index(2)).center().y()))   # seleção ativa: clicar na linha marca
    assert tl.model_.selected == {0, 2} and bar.count.text() == "2 selecionadas"
    click(tl, zone_center(tl, 0, "select"))
    assert tl.model_.selected == {2}
    click(tl, zone_center(tl, 2, "select"))
    assert not tl.model_.selected and not bar.isVisible()


def test_ctrl_click_starts_selection_and_double_click_does_not_play(awin):
    tl = open_songs(awin)
    played = []
    tl.play.connect(played.append)
    y = tl.visualRect(tl.model_.index(1)).center().y()
    click(tl, QPoint(120, y), Qt.KeyboardModifier.ControlModifier)
    assert tl.model_.selected == {1}
    pos = QPoint(120, y)
    QTest.mousePress(tl.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos)    # 1º clique
    QTest.mouseRelease(tl.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos)
    QTest.mouseDClick(tl.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos)   # 2º: duplo + soltar
    assert played == [] and tl.model_.selected == set()     # duplo clique = um só toque: desmarcou, sem tocar


def test_queue_and_play_next_actions_clear_selection(awin):
    tl = open_songs(awin)
    awin.play_track(tl.tracks[4])
    before = len(awin.ctl.queue)
    for r in (0, 1):
        tl.toggle_select(r)
    awin.sel_bar.b_queue.click()
    assert len(awin.ctl.queue) == before + 2 and not tl.model_.selected and not awin.sel_bar.isVisible()
    for r in (2, 3):
        tl.toggle_select(r)
    ids = [tl.tracks[2].video_id, tl.tracks[3].video_id]
    awin.sel_bar.b_next.click()
    q = [e.track.video_id for e in awin.ctl.queue.entries]
    assert q[awin.ctl.queue.index + 1:awin.ctl.queue.index + 3] == ids


def test_save_selection_to_playlist_in_one_go(awin):
    tl = open_songs(awin)
    for r in (0, 3):
        tl.toggle_select(r)
    awin._chosen["pick"] = "Minha lista"
    awin.sel_bar.b_save.click()
    assert ("add_to_playlist", ("PLmine", [tl.tracks[0].video_id, tl.tracks[3].video_id])) in awin.api.calls
    assert not tl.model_.selected and not awin.sel_bar.isVisible()


def test_navigating_clears_selection(awin):
    tl = open_songs(awin)
    tl.toggle_select(0)
    assert awin.sel_bar.isVisible()
    awin.navigate("explore")
    assert not awin.sel_bar.isVisible() and awin._sel_list is None


def test_esc_clears_and_new_tracks_reset(awin):
    tl = open_songs(awin)
    tl.toggle_select(1)
    awin._escape()                              # o atalho Esc da janela desmarca
    assert not tl.model_.selected and not awin.sel_bar.isVisible()
    tl.toggle_select(1)
    tl.set_tracks(tl.tracks[:3])
    assert not tl.model_.selected and not awin.sel_bar.isVisible()


def test_logged_out_hides_save_button(win):  # noqa: F811
    win.navigate("playlist", "VLPLabc")
    tl = lists(win.page)[0]
    tl.toggle_select(0)
    assert win.sel_bar.isVisible() and not win.sel_bar.b_save.isVisibleTo(win.sel_bar)
    assert win.sel_bar.b_queue.isVisibleTo(win.sel_bar)


def test_only_one_list_keeps_selection(awin):
    awin.navigate("library", tab="songs")
    tl = lists(awin.page)[0]
    tl.toggle_select(0)
    from ytmusic_leve.ui.widgets import TrackList
    other = TrackList(actions=True, selectable=True)
    other.set_tracks(tl.tracks[:2])
    other.selection_changed.connect(lambda _n: awin.selection_changed(other))
    other.toggle_select(1)
    assert not tl.model_.selected and awin._sel_list is other


def test_can_pause_and_resume_while_selecting(awin):
    tl = open_songs(awin)
    tl.play.emit(2)                                                      # toca a partir da própria lista
    awin.ctl.resolver.ok(awin.ctl.current.track.video_id)
    awin.ctl.backend.sim_start()
    assert awin.ctl.state == "playing" and tl.model_.highlight == 2
    tl.toggle_select(0)                                                  # seleção ativa
    idx = tl.model_.index(2)
    z = tl.itemDelegate().zones(tl.visualRect(idx), idx)
    assert "toggle" in z and "play" not in z
    click(tl, z["toggle"].center())
    awin.ctl.backend.playing.emit(False)
    assert awin.ctl.state == "paused" and tl.model_.selected == {0}      # pausou, sem mexer na seleção
    click(tl, z["toggle"].center())
    awin.ctl.backend.playing.emit(True)
    assert awin.ctl.state == "playing" and tl.model_.selected == {0}


def test_hovering_current_thumbnail_marks_it_hot(awin):
    tl = open_songs(awin)
    tl.play.emit(1)
    awin.ctl.resolver.ok(awin.ctl.current.track.video_id)
    awin.ctl.backend.sim_start()
    idx = tl.model_.index(1)
    pos = tl.itemDelegate().zones(tl.visualRect(idx), idx)["toggle"].center()
    QTest.mouseMove(tl.viewport(), pos)
    tl._track_mouse(pos)
    assert tl._hot == (1, "toggle")
    tl._track_mouse(None)
    assert tl._hot is None


# ---------------------------------------------------------------- selecionar tudo
def test_select_all_toggle_and_bar_label(awin):
    tl = open_songs(awin)
    n = len(tl.tracks)
    tl.toggle_select(0)
    assert awin.sel_bar.b_all.text() == "Selecionar tudo" and not tl.all_selected()
    awin.sel_bar.b_all.click()
    assert tl.all_selected() and len(tl.model_.selected) == n
    assert awin.sel_bar.b_all.text() == "Desmarcar tudo" and awin.sel_bar.count.text() == f"{n} selecionadas"
    awin.sel_bar.b_all.click()                       # de novo: desmarca tudo
    assert not tl.model_.selected and not awin.sel_bar.isVisible()


def test_ctrl_a_selects_the_page_list_but_not_inside_text_fields(awin, monkeypatch):
    from PySide6.QtWidgets import QApplication
    tl = open_songs(awin)
    monkeypatch.setattr(QApplication, "focusWidget", staticmethod(lambda: tl))      # foco na lista
    awin._select_all_shortcut()
    assert tl.all_selected() and awin.sel_bar.isVisible()
    tl.clear_selection()
    awin.search.setText("abc")
    monkeypatch.setattr(QApplication, "focusWidget", staticmethod(lambda: awin.search))   # foco no campo de busca
    awin._select_all_shortcut()                      # aí seleciona o texto, não as faixas
    assert not tl.model_.selected and awin.search.selectedText() == "abc"


def test_filter_bar_has_select_all_button(awin):
    tl = open_songs(awin)
    b = tl.filter_bar.b_all
    assert b.text() == "Selecionar tudo"
    b.click()
    assert tl.all_selected() and b.text() == "Desmarcar tudo"
    b.click()
    assert not tl.model_.selected and b.text() == "Selecionar tudo"


# ---------------------------------------------------------------- remover da playlist (própria)
def test_remove_selected_from_own_playlist(awin, monkeypatch):
    from ytmusic_leve.ui import dialogs
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: True)
    awin.navigate("playlist", "PLmine")
    tl = lists(awin.page)[0]
    before = [t.video_id for t in tl.tracks]
    for r in (0, 2):
        tl.toggle_select(r)
    assert awin.sel_bar.b_remove.isVisibleTo(awin.sel_bar)
    awin.sel_bar.b_remove.click()
    call = next(c for c in awin.api.calls if c[0] == "remove_from_playlist")
    assert call[1][0] == "PLmine" and [i["videoId"] for i in call[1][1]] == [before[0], before[2]]
    assert all(i["setVideoId"] for i in call[1][1])
    assert [t.video_id for t in tl.tracks] == [before[1]] + before[3:]
    assert not tl.model_.selected and not awin.sel_bar.isVisible()


def test_remove_asks_confirmation_and_can_be_declined(awin, monkeypatch):
    from ytmusic_leve.ui import dialogs
    asked = []
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: asked.append(a) or False)
    awin.navigate("playlist", "PLmine")
    tl = lists(awin.page)[0]
    n = len(tl.tracks)
    tl.toggle_select(1)
    awin.sel_bar.b_remove.click()
    assert asked and "1 faixa" in asked[0][2]
    assert not any(c[0] == "remove_from_playlist" for c in awin.api.calls)
    assert len(tl.tracks) == n and tl.model_.selected == {1}      # recusou: nada mudou


def test_remove_button_only_on_own_playlists(awin):
    awin.navigate("playlist", "VLPLabc")                  # playlist de outra pessoa
    tl = lists(awin.page)[0]
    tl.toggle_select(0)
    assert awin.sel_bar.isVisible() and not awin.sel_bar.b_remove.isVisibleTo(awin.sel_bar)
    awin.navigate("library", tab="songs")                 # biblioteca: também não
    lists(awin.page)[0].toggle_select(0)
    assert not awin.sel_bar.b_remove.isVisibleTo(awin.sel_bar)
