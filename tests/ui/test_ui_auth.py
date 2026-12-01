"""Fase 2 (conta) na interface, com API falsa logada e dados sintéticos (sem dados pessoais)."""
import logging
import os

import pytest

os.environ["YTML_NO_IMAGES"] = "1"

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtWidgets import QPushButton  # noqa: E402

from tests.conftest import FakeBackend, FakeResolver  # noqa: E402
from tests.ui.test_ui import FixtureApi, cards, fx, lists  # noqa: E402
from ytmusic_leve.api import SessionExpired  # noqa: E402
from ytmusic_leve.player import PlayerController  # noqa: E402


def song(i, **kw):
    d = {"videoId": f"s{i}", "title": f"Música {i}", "artists": [{"name": "Artista", "id": "UCa"}],
         "album": {"name": "Álbum", "id": "MPREa"}, "duration": "3:00", "duration_seconds": 180,
         "likeStatus": "INDIFFERENT", "thumbnails": [{"url": "https://i.ytimg.com/x.jpg", "width": 60}]}
    d.update(kw)
    return d


class AuthApi(FixtureApi):
    logged_in = True

    def __init__(self):
        super().__init__()
        self.likes = {}
        self.fail_with = None

    def _act(self, name, *a):
        self._c(name, *a)
        if self.fail_with:
            raise self.fail_with
        return "STATUS_SUCCEEDED"

    def account_info(self): return {"accountName": "Teste", "channelHandle": "@teste"}
    def library_playlists(self, limit=None):
        return [{"title": "Músicas que gostei", "playlistId": "LM", "owned": False, "thumbnails": []},
                {"title": "Minha lista", "playlistId": "PLmine", "owned": True, "thumbnails": []}]
    def library_songs(self, limit=200): return [song(i) for i in range(5)]
    def liked_songs(self, limit=500): return {"tracks": [song(i, likeStatus="LIKE") for i in range(3)]}
    def library_albums(self, limit=200): return [{"browseId": "MPREa", "title": "Álbum", "type": "Álbum", "artists": [], "thumbnails": []}]
    def library_artists(self, limit=200): return [{"browseId": "UCa", "artist": "Artista", "subscribers": "1 mil", "thumbnails": []}]
    def library_subscriptions(self, limit=200): return self.library_artists()
    def library_podcasts(self, limit=200): return [{"title": "Pod", "browseId": "MPSPx", "thumbnails": []}]
    def history(self): return [song(1, played="Hoje", feedbackToken="tok1"), song(2, played="Ontem", feedbackToken="tok2")]
    def upload_songs(self, limit=200): return []
    def saved_episodes(self, limit=200):
        return {"tracks": [song(9, videoType="MUSIC_VIDEO_TYPE_PODCAST_EPISODE", setVideoId="se9")]}
    def save_episode(self, vid, on, set_video_id=None): return self._act("save_episode", vid, on)
    def like_status(self, vid): return self.likes.get(vid, "INDIFFERENT")
    def in_library(self, kind, ident): return ident == "MPREsaved"
    def rate_song(self, vid, rating): return self._act("rate_song", vid, rating)
    def rate_playlist(self, pid, rating): return self._act("rate_playlist", pid, rating)
    def subscribe(self, cid, on): return self._act("subscribe", cid, on)
    def add_to_playlist(self, pid, ids): return self._act("add_to_playlist", pid, ids)
    def remove_from_playlist(self, pid, items): return self._act("remove_from_playlist", pid, items)
    def remove_history(self, toks): return self._act("remove_history", toks)
    def create_playlist(self, t, d="", p="PRIVATE", ids=None): self._act("create_playlist", t, d, p, ids); return "PLnew"
    def edit_playlist(self, pid, t=None, d=None, p=None): return self._act("edit_playlist", pid, t, d, p)
    def set_playlist_cover(self, pid, jpeg): return self._act("set_playlist_cover", pid, len(jpeg))
    def remove_playlist_cover(self, pid): return self._act("remove_playlist_cover", pid)
    def delete_playlist(self, pid): return self._act("delete_playlist", pid)

    def playlist(self, pid, limit=200):
        pl = fx("playlist")
        if pid in ("PLmine", "VLPLmine"):
            pl = dict(pl, id="PLmine", owned=True, privacy="PRIVATE", title="Minha lista",
                      tracks=[song(i, setVideoId=f"set{i}") for i in range(4)], trackCount=4)
        return pl


@pytest.fixture
def awin(qtbot, sync_dispatch, caplog):
    from ytmusic_leve.ui.main_window import MainWindow
    caplog.set_level(logging.WARNING)
    api = AuthApi()
    ctl = PlayerController(api, FakeResolver(), FakeBackend())
    w = MainWindow(api, ctl)
    qtbot.addWidget(w)
    w.show()
    w._on_account_changed(True)
    chosen = {}

    def fake_exec(menu, pos):
        def walk(m, prefix=""):
            out = {}
            for a in m.actions():
                if a.menu():
                    out.update(walk(a.menu(), prefix + a.text() + "/"))
                elif a.text():
                    out[prefix + a.text()] = a
            return out
        acts = walk(menu)
        chosen["labels"] = list(acts)
        if chosen.get("pick"):
            acts[chosen["pick"]].trigger()
    w.exec_menu = fake_exec
    w._chosen = chosen
    yield w
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert not errors, [r.getMessage() for r in errors]


def btn(page, text):
    """Botão pelo texto ou, nos botões de ícone do cabeçalho, pelo nome no tooltip."""
    return [b for b in page.findChildren(QPushButton) if text in (b.text(), b.toolTip())][0]


@pytest.mark.parametrize("tab", ["playlists", "songs", "liked", "albums", "artists", "subscriptions",
                                 "podcasts", "episodes", "history"])
def test_library_tabs(awin, tab):
    awin.navigate("library", tab=tab)
    assert cards(awin.page) or lists(awin.page), tab


def test_library_requires_login(qtbot, sync_dispatch):
    from ytmusic_leve.ui.main_window import MainWindow
    w = MainWindow(FixtureApi(), PlayerController(FixtureApi(), FakeResolver(), FakeBackend()))
    qtbot.addWidget(w)
    w._nav_root("library")
    assert w.page.route[0] == "home"


def test_like_button_and_dislike_skips(awin):
    awin.navigate("library", tab="songs")
    lists(awin.page)[0].play.emit(0)
    bar, api = awin.bar, awin.api
    assert bar.b_like.isVisible() and bar.b_like.isEnabled()
    bar.b_like.click()
    assert ("rate_song", ("s0", "LIKE")) in api.calls and awin.ctl.current.track.like == "LIKE"
    bar.b_like.click()
    assert api.calls[-1] == ("rate_song", ("s0", "INDIFFERENT"))
    bar.b_dislike.click()
    assert api.calls[-1] == ("rate_song", ("s0", "DISLIKE")) and awin.ctl.current.track.video_id == "s1"


def test_like_failure_reverts(awin):
    awin.navigate("library", tab="songs")
    lists(awin.page)[0].play.emit(0)
    awin.api.fail_with = RuntimeError("HTTP 500")
    awin.bar.b_like.click()
    assert awin.ctl.current.track.like == "INDIFFERENT"


def test_session_expired_marks_account(awin):
    awin.navigate("library", tab="songs")
    lists(awin.page)[0].play.emit(0)
    awin.api.fail_with = SessionExpired("HTTP 401")
    awin.bar.b_like.click()
    assert awin.account.expired and "expirada" in awin.account.name.text()
    assert not awin.logged_in


def test_track_menu_add_to_playlist(awin):
    awin.navigate("library", tab="songs")
    t = lists(awin.page)[0].tracks[2]
    awin._chosen["pick"] = "Salvar na playlist/Minha lista"
    awin.track_menu(t, QPoint())
    assert ("add_to_playlist", ("PLmine", ["s2"])) in awin.api.calls
    assert "Salvar na playlist/Músicas que gostei" not in awin._chosen["labels"]  # só playlists próprias
    awin._chosen["pick"] = "Curtir"
    awin.track_menu(t, QPoint())
    assert ("rate_song", ("s2", "LIKE")) in awin.api.calls


def test_own_playlist_edit_delete_remove(awin, monkeypatch):
    from ytmusic_leve.ui import dialogs
    from PySide6.QtWidgets import QMessageBox
    awin.navigate("playlist", "PLmine")
    page = awin.page
    awin._chosen.pop("pick", None)
    btn(page, "Mais opções").click()                      # Editar e Excluir ficam no menu ⋯
    assert "Editar" in awin._chosen["labels"] and "Excluir" in awin._chosen["labels"]
    tl = lists(page)[0]
    awin._chosen["pick"] = "Remover desta playlist"
    tl.menu.emit(1, QPoint())
    assert ("remove_from_playlist", ("PLmine", [{"videoId": "s1", "setVideoId": "set1"}])) in awin.api.calls
    assert [t.video_id for t in tl.tracks] == ["s0", "s2", "s3"]
    monkeypatch.setattr(dialogs.PlaylistDialog, "exec", lambda self: dialogs.QDialog.DialogCode.Accepted)
    monkeypatch.setattr(dialogs.PlaylistDialog, "values", lambda self: ("Novo nome", "desc", "UNLISTED"))
    awin._chosen["pick"] = "Editar"
    btn(page, "Mais opções").click()
    assert ("edit_playlist", ("PLmine", "Novo nome", "desc", "UNLISTED")) in awin.api.calls
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: True)
    awin._chosen["pick"] = "Excluir"
    btn(awin.page, "Mais opções").click()
    assert ("delete_playlist", ("PLmine",)) in awin.api.calls and awin.page.route[0] == "library"


def test_edit_playlist_cover_upload_and_reset(awin, monkeypatch, tmp_path):
    from PySide6.QtGui import QColor, QImage
    from ytmusic_leve.ui import dialogs
    src = tmp_path / "foto.png"
    img = QImage(800, 500, QImage.Format.Format_RGB32)
    img.fill(QColor("#336699"))
    img.save(str(src))
    monkeypatch.setattr(dialogs.PlaylistDialog, "exec", lambda self: (self.set_cover(dialogs.prepare_cover(str(src))),
                                                                       dialogs.QDialog.DialogCode.Accepted)[1])
    awin.edit_playlist_dialog("PLmine", "Minha lista", "", "PRIVATE")
    call = next(c for c in awin.api.calls if c[0] == "set_playlist_cover")
    assert call[1][0] == "PLmine" and call[1][1] > 1000
    monkeypatch.setattr(dialogs.PlaylistDialog, "exec", lambda self: (self.reset_cover(),
                                                                       dialogs.QDialog.DialogCode.Accepted)[1])
    awin.edit_playlist_dialog("PLmine", "Minha lista", "", "PRIVATE")
    assert ("remove_playlist_cover", ("PLmine",)) in awin.api.calls
    n = len(awin.api.calls)
    monkeypatch.setattr(dialogs.PlaylistDialog, "exec", lambda self: dialogs.QDialog.DialogCode.Accepted)
    awin.edit_playlist_dialog("PLmine", "Minha lista", "", "PRIVATE")  # sem mexer na foto: nenhuma chamada de capa
    assert not [c for c in awin.api.calls[n:] if "cover" in c[0]]


def test_foreign_playlist_save_and_album_save(awin):
    awin.navigate("playlist", "VLPLabc")
    b = btn(awin.page, "Salvar na biblioteca")
    b.click()
    assert awin.api.calls[-1][0] == "rate_playlist" and awin.api.calls[-1][1][1] == "LIKE"
    assert b.isChecked() and b.toolTip() == "Na biblioteca"   # marcador cheio
    awin.navigate("album", "MPREx")
    btn(awin.page, "Salvar na biblioteca").click()
    assert awin.api.calls[-1][0] == "rate_playlist"


def test_toggle_failure_reverts(awin):
    awin.navigate("artist", "UCx")
    b = btn(awin.page, "Inscrever-se")
    awin.api.fail_with = RuntimeError("HTTP 500")
    b.click()
    assert b.text() == "Inscrever-se" and not b.isChecked()
    awin.api.fail_with = None
    b.click()
    assert b.text() == "Inscrito ✓" and awin.api.calls[-1][0] == "subscribe"


def test_history_remove(awin):
    awin.navigate("library", tab="history")
    tl = lists(awin.page)[0]
    awin._chosen["pick"] = "Remover do histórico"
    tl.menu.emit(0, QPoint())
    assert ("remove_history", (["tok1"],)) in awin.api.calls and tl.tracks == []


def test_create_playlist_and_save_queue(awin, monkeypatch):
    from ytmusic_leve.ui import dialogs
    monkeypatch.setattr(dialogs.PlaylistDialog, "exec", lambda self: dialogs.QDialog.DialogCode.Accepted)
    monkeypatch.setattr(dialogs.PlaylistDialog, "values", lambda self: ("Fila", "", "PRIVATE"))
    awin.navigate("library", tab="songs")
    lists(awin.page)[0].play.emit(0)
    awin.save_queue_as_playlist()
    call = [c for c in awin.api.calls if c[0] == "create_playlist"][-1]
    assert call[1][0] == "Fila" and call[1][3][:5] == ["s0", "s1", "s2", "s3", "s4"]
    awin.navigate("library", tab="playlists")
    btn(awin.page, "+ Nova playlist").click()
    assert [c for c in awin.api.calls if c[0] == "create_playlist"][-1][1][3] is None


def test_saved_episodes_tab_remove_and_save_from_menu(awin):
    awin.navigate("library", tab="episodes")
    tl = lists(awin.page)[0]
    assert tl.tracks[0].is_episode
    awin._chosen["pick"] = "Remover de “mais tarde”"
    tl.menu.emit(0, QPoint())
    assert ("remove_from_playlist", ("SE", [{"videoId": "s9", "setVideoId": "se9"}])) in awin.api.calls
    awin.navigate("podcast", "MPSPx")
    ep = lists(awin.page)[0].tracks[0]
    awin._chosen["pick"] = "Salvar episódio para mais tarde"
    awin.track_menu(ep, QPoint())
    assert ("save_episode", (ep.video_id, True)) in awin.api.calls


def test_speed_button_only_for_episodes(awin):
    awin.navigate("podcast", "MPSPx")
    lists(awin.page)[0].play.emit(0)
    bar, ctl = awin.bar, awin.ctl
    assert not bar.b_speed.isHidden()
    ctl.resolver.ok(ctl.current.track.video_id)
    ctl.set_episode_rate(1.5)
    assert bar.b_speed.text() == "1.5x"
    awin.navigate("album", "MPREx")
    lists(awin.page)[0].play.emit(0)
    assert bar.b_speed.isHidden()


def test_podcast_save_menu_description_and_filters(awin):
    """Podcast: Salvar/Salvo na biblioteca, ⋮ (procurar, remover, compartilhar), descrição e filtros de episódio."""
    awin.navigate("podcast", "MPSPPLabc")
    page = awin.page
    page.b_save.click()
    assert ("rate_playlist", ("PLabc", "INDIFFERENT" if not page.b_save.isChecked() else "LIKE")) in awin.api.calls
    eps = page._eps
    awin.ctl.ep_progress[eps[0].video_id] = 60_000                          # um começado
    page._set_filter("progress")
    assert [t.video_id for t in page._ep_list.tracks] == [eps[0].video_id]
    page._set_filter("plain")
    assert eps[0].video_id not in [t.video_id for t in page._ep_list.tracks]
    page._set_filter(None)
    page._ep_old_first = True
    page._apply_eps()
    assert page._ep_list.tracks[0].video_id == eps[-1].video_id               # mais antigos primeiro
    page._show_search()
    page.ep_search.setText(eps[1].title[:6])
    assert eps[1] in page._ep_list.tracks
