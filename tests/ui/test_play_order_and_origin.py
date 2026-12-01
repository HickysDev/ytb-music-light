"""Botão Tocar toca na ordem da lista mesmo com o aleatório ligado; "Tocando de …" leva de volta à página."""
from PySide6.QtWidgets import QPushButton

from tests.ui.test_ui import lists, win  # noqa: F401  (fixture)
from tests.ui.test_ui_auth import awin  # noqa: F401  (fixture)


def play_btn(page, tip):
    return [b for b in page.findChildren(QPushButton) if b.toolTip() == tip][0]


def test_play_button_ignores_shuffle_mode_and_turns_it_off(win):  # noqa: F811
    win.navigate("album", "MPREx")
    tracks = lists(win.page)[0].tracks
    win.ctl.queue.set_shuffle(True)          # o aleatório ficou ligado de antes
    win.ctl.modes_changed.emit()
    play_btn(win.page, "Tocar").click()
    assert not win.ctl.queue.shuffle and not win.bar.b_shuffle.isChecked()
    assert [e.track.video_id for e in win.ctl.queue.entries] == [t.video_id for t in tracks]
    assert win.ctl.current.track.video_id == tracks[0].video_id


def test_shuffle_button_still_shuffles(win):  # noqa: F811
    win.navigate("album", "MPREx")
    play_btn(win.page, "Aleatório").click()
    assert win.ctl.queue.shuffle


def test_playlist_play_button_in_order_too(win):  # noqa: F811
    win.navigate("playlist", "VLPLabc")
    tracks = lists(win.page)[0].tracks
    win.ctl.queue.set_shuffle(True)
    play_btn(win.page, "Tocar").click()
    assert [e.track.video_id for e in win.ctl.queue.entries] == [t.video_id for t in tracks]


def test_origin_label_links_back_to_the_page(win):  # noqa: F811
    win.navigate("playlist", "VLPLabc")
    play_btn(win.page, "Tocar").click()
    assert win.ctl.origin_route == ("playlist", "VLPLabc")
    assert "<a " in win.panel.origin_lbl.text() and win.panel.origin_lbl.toolTip()
    win.navigate("explore")
    assert win.page.route[0] == "explore"
    win.panel.origin_lbl.linkActivated.emit("origin")     # clicar em "Tocando de <playlist>"
    assert win.page.route[0] == "playlist" and win.page.route[1] == ("VLPLabc",)


def test_radio_origin_is_plain_text(win):  # noqa: F811
    win.navigate("album", "MPREx")
    win.ctl.play_radio(lists(win.page)[0].tracks[0])
    assert win.ctl.origin_route is None
    win.panel.on_queue()
    assert "<a " not in win.panel.origin_lbl.text() and not win.panel.origin_lbl.toolTip()


def test_old_queue_without_route_finds_playlist_by_name(win):  # noqa: F811
    win.navigate("explore")
    win.ctl.origin, win.ctl.origin_route = "Playlist · Minha lista", None   # fila restaurada de uma versão antiga
    win.my_playlists = [("Outra", "PLoutra"), ("Minha lista", "PLmine")]
    assert win.panel._origin_route() == ("playlist", "PLmine")
    win.my_playlists = []
    assert win.panel._origin_route() is None


def test_page_play_button_shows_listening_state(win):  # noqa: F811
    win.navigate("playlist", "VLPLabc")
    hp = win.page.hd_play
    assert hp.toolTip() == "Tocar" and not hp.property("now")
    hp.click()
    assert win.ctl.state == "loading" and hp.property("now") == "loading"
    win.ctl.resolver.ok(win.ctl.current.track.video_id)
    win.ctl.backend.sim_start()
    assert hp.property("now") == "playing" and hp.toolTip() == "Pausar"
    hp.click()                                          # com a playlist tocando, o botão pausa (não recomeça)
    win.ctl.backend.playing.emit(False)
    assert win.ctl.state == "paused"
    assert hp.property("now") == "paused" and hp.toolTip() == "Continuar"
    win.navigate("explore")
    win.navigate("playlist", "VLPLabc")                 # voltando à página: continua marcada
    assert win.page.hd_play.property("now") == "paused"
    win.navigate("playlist", "VLPLoutra")               # outra playlist: não é a que toca
    assert not win.page.hd_play.property("now") and win.page.hd_play.toolTip() == "Tocar"


def test_sidebar_row_marks_playing_playlist(awin):
    awin.navigate("playlist", "PLmine")
    rows = awin.lib_side.sections["playlists"].rows
    mine = next(r for r in rows if r.key == "PLmine")
    assert mine._now is None and mine.b_play.isHidden()
    awin.page.hd_play.click()
    awin.ctl.resolver.ok(awin.ctl.current.track.video_id)
    awin.ctl.backend.sim_start()
    mine = next(r for r in awin.lib_side.sections["playlists"].rows if r.key == "PLmine")   # a lista é refeita ao tocar
    assert mine._now == "playing" and not mine.b_play.isHidden() and mine.b_play.toolTip() == "Pausar"
    assert mine.title.property("now") is True
    others = [r for r in awin.lib_side.sections["playlists"].rows if r.key != "PLmine"]
    assert all(r._now is None for r in others)


def test_settings_updates_row_check_then_update_and_restart(win, qtbot, monkeypatch):  # noqa: F811
    from ytmusic_leve import updater
    monkeypatch.setattr(updater, "available", lambda root=None: True)
    monkeypatch.setattr(updater, "status", lambda fetch=True, root=None: updater.Status(behind=2, branch="main"))
    monkeypatch.setattr(updater, "update", lambda stash=False, root=None, install=None: updater.Result(
        True, "Atualizado: 2 novidade(s).", ["a", "b"], updated=True))
    restarted = []
    monkeypatch.setattr(win, "restart_app", lambda: restarted.append(1))
    win.navigate("settings")
    page = win.page
    page.show_section("Sobre")
    assert page.upd_btn.text() == "Verificar"
    page.upd_btn.click()
    assert "2 novidade" in page.upd_info.text() and page.upd_btn.text() == "Atualizar e reiniciar"
    page.upd_btn.click()
    assert "Reiniciando" in page.upd_info.text()
    qtbot.waitUntil(lambda: bool(restarted), timeout=4000)


def test_settings_updates_row_blocks_when_unsaved_changes(win, monkeypatch):  # noqa: F811
    from ytmusic_leve import updater
    monkeypatch.setattr(updater, "available", lambda root=None: True)
    monkeypatch.setattr(updater, "status", lambda fetch=True, root=None: updater.Status(behind=1, dirty=["app.py"]))
    win.navigate("settings")
    win.page.upd_btn.click()
    assert "app.py" in win.page.upd_info.text() and win.page.upd_btn.text() == "Verificar de novo"


def test_settings_has_no_updates_row_without_git(win, monkeypatch):  # noqa: F811
    from ytmusic_leve import updater
    monkeypatch.setattr(updater, "available", lambda root=None: False)
    win.navigate("settings")
    assert not hasattr(win.page, "upd_btn")
