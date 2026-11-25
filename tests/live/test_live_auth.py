"""Testes com a conta real (opt-in): pytest -m live_auth tests/live/test_live_auth.py

Regras de segurança: só lê a biblioteca; cria UMA playlist particular temporária e a exclui pelo ID
devolvido na criação; avalia uma faixa/álbum que estava sem avaliação e restaura o estado original.
Não se inscreve em artistas, não mexe no histórico nem em playlists existentes.
"""
import time

import pytest

from ytmusic_leve import auth
from ytmusic_leve.api import Api

pytestmark = pytest.mark.live_auth
TEMP_TITLE = "ytmusic-leve-teste"


@pytest.fixture(scope="module")
def api():
    import os
    real = os.path.join(os.environ["APPDATA"], "ytmusic-leve")
    old = os.environ.get("YTML_DATA_DIR")
    os.environ["YTML_DATA_DIR"] = real  # o conftest isola os dados; aqui precisamos do login real
    try:
        saved = auth.load()
    finally:
        os.environ["YTML_DATA_DIR"] = old or ""
    if not saved:
        pytest.skip("sem login salvo")
    a = Api()
    a.set_auth(saved["headers"])
    return a


def pause():
    time.sleep(1.0)


def eventually(fn, timeout=8.0):
    """O YouTube às vezes demora alguns segundos para refletir uma alteração."""
    t0 = time.time()
    while True:
        v = fn()
        if v or time.time() - t0 > timeout:
            return v
        time.sleep(1.5)


def test_account_and_library_reads(api):
    assert api.account_info().get("accountName"); pause()
    for fn in (api.library_playlists, api.library_songs, api.library_albums, api.library_artists,
               api.library_subscriptions, api.library_podcasts, api.history, api.upload_songs):
        assert isinstance(fn(), list), fn.__name__
        pause()
    assert isinstance(api.liked_songs(limit=20).get("tracks"), list)


def test_temp_playlist_lifecycle(api):
    pid = api.create_playlist(TEMP_TITLE, "teste automático do ytmusic-leve", "PRIVATE")
    try:
        assert pid; pause()
        vid = api.search("coldplay yellow", "songs")[0]["videoId"]; pause()
        api.add_to_playlist(pid, [vid]); pause()
        pl = api.playlist(pid, 10)
        assert pl.get("owned") and [t["videoId"] for t in pl["tracks"]] == [vid]
        set_id = pl["tracks"][0]["setVideoId"]
        pause()
        api.edit_playlist(pid, title=TEMP_TITLE + "-editada"); pause()
        assert eventually(lambda: api.playlist(pid, 10)["title"] == TEMP_TITLE + "-editada"); pause()
        api.remove_from_playlist(pid, [{"videoId": vid, "setVideoId": set_id}]); pause()
        assert eventually(lambda: not api.playlist(pid, 10).get("tracks"))
    finally:
        pause()
        api.delete_playlist(pid)  # só o ID criado aqui
    pause()
    assert pid not in [p.get("playlistId") for p in api.library_playlists()]


def test_rate_song_and_restore(api):
    cand = None
    for r in api.search("instrumental lofi beat", "songs")[:10]:
        pause()
        if api.like_status(r["videoId"]) == "INDIFFERENT":
            cand = r["videoId"]
            break
    if not cand:
        pytest.skip("nenhuma faixa sem avaliação encontrada")
    try:
        api.rate_song(cand, "LIKE"); pause()
        assert api.like_status(cand) == "LIKE"
    finally:
        api.rate_song(cand, "INDIFFERENT")
    pause()
    assert api.like_status(cand) == "INDIFFERENT"


def test_save_album_and_restore(api):
    res = api.search("instrumental piano album", "albums")
    cand = None
    for r in res[:8]:
        pause()
        al = api.album(r["browseId"])
        if al.get("audioPlaylistId") and not api.in_library("album", r["browseId"]):
            cand = (r["browseId"], al["audioPlaylistId"])
            break
    if not cand:
        pytest.skip("nenhum álbum fora da biblioteca encontrado")
    bid, pid = cand
    try:
        api.rate_playlist(pid, "LIKE"); pause()
        assert eventually(lambda: api.in_library("album", bid))
    finally:
        api.rate_playlist(pid, "INDIFFERENT")
    pause(); pause()
    assert eventually(lambda: not api.in_library("album", bid))


def test_save_episode_for_later_and_restore(api):
    before = {t["videoId"] for t in api.saved_episodes().get("tracks") or []}
    pause()
    pod = api.search("nerdcast", "podcasts")[0]; pause()
    cand = next((e["videoId"] for e in api.podcast(pod["browseId"])["episodes"] if e["videoId"] not in before), None)
    if not cand:
        pytest.skip("todos os episódios já estão salvos")
    pause()
    api.save_episode(cand, True)
    try:
        item = eventually(lambda: next((t for t in api.saved_episodes().get("tracks") or []
                                        if t["videoId"] == cand), None))
        assert item and item.get("setVideoId")
    finally:
        pause()
        cur = next((t for t in api.saved_episodes().get("tracks") or [] if t["videoId"] == cand), None)
        if cur:
            api.save_episode(cand, False, cur["setVideoId"])
    assert eventually(lambda: cand not in {t["videoId"] for t in api.saved_episodes().get("tracks") or []})
    assert {t["videoId"] for t in api.saved_episodes().get("tracks") or []} == before
