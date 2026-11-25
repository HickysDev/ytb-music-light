"""Fachada sobre o ytmusicapi.

Uma instância YTMusic (com a PRÓPRIA requests.Session, com timeout) por thread: requests.Session
não é segura entre threads e um lock global travaria tudo atrás de uma chamada lenta.
"""
from __future__ import annotations

import threading

import requests
from ytmusicapi import YTMusic

TIMEOUT = (5, 20)
# Bug do ytmusicapi (1.12): com language="pt", os filtros abaixo voltam vazios; em "en" funcionam.
_EN_FALLBACK_FILTERS = {"albums", "playlists", "community_playlists", "featured_playlists"}


class SessionExpired(Exception):
    """A conta deixou de estar autenticada (cookies expirados/revogados)."""


class LoginRequired(Exception):
    """Recurso que exige login."""


def _auth_error(e: Exception) -> bool:
    msg = str(e)
    return any(x in msg for x in ("HTTP 401", "HTTP 403", "Please provide authentication",
                                  "must be logged in", "LOGIN_REQUIRED"))


class _TimeoutSession(requests.Session):
    def request(self, *args, **kwargs):
        kwargs.setdefault("timeout", TIMEOUT)
        return super().request(*args, **kwargs)


class Api:
    def __init__(self, language: str = "pt", location: str = "BR"):
        self.language = language
        self.location = location
        self._auth = None
        self._gen = 0  # muda no login/logout -> instâncias thread-local são recriadas
        self._local = threading.local()
        self._sts = None
        self._sts_lock = threading.Lock()

    # ---- instâncias ----
    def _yt(self, language: str | None = None) -> YTMusic:
        lang = language or self.language
        cache = getattr(self._local, "yts", None)
        if cache is None or cache[0] != self._gen:
            cache = (self._gen, {})
            self._local.yts = cache
        yt = cache[1].get(lang)
        if yt is None:
            yt = YTMusic(auth=self._auth, requests_session=_TimeoutSession(),
                         language=lang, location=self.location)
            cache[1][lang] = yt
        return yt

    @property
    def logged_in(self) -> bool:
        return self._auth is not None

    def set_auth(self, auth):
        self._auth = dict(auth) if auth else None
        self._gen += 1

    def account_info(self):
        return self._authed(lambda yt: yt.get_account_info())

    def _authed(self, fn):
        if not self.logged_in:
            raise LoginRequired("Entre na sua conta para usar este recurso.")
        try:
            return fn(self._yt())
        except Exception as e:
            if _auth_error(e):
                raise SessionExpired(str(e)[:120]) from e
            raise

    # ---- biblioteca (login) ----
    def library_playlists(self, limit=None):
        return self._authed(lambda yt: yt.get_library_playlists(limit=limit))

    def library_songs(self, limit=200):
        return self._authed(lambda yt: yt.get_library_songs(limit=limit))

    def library_albums(self, limit=200):
        return self._authed(lambda yt: yt.get_library_albums(limit=limit))

    def in_library(self, kind: str, ident: str) -> bool:
        """Álbum/playlist salvo? (get_album.likeStatus não reflete isso; a lista da biblioteca sim)"""
        if kind == "album":
            return any(a.get("browseId") == ident for a in self.library_albums(limit=None) or [])
        bare = ident[2:] if ident.startswith("VL") else ident
        return any(p.get("playlistId") == bare for p in self.library_playlists(limit=None) or [])

    def library_artists(self, limit=200):
        return self._authed(lambda yt: yt.get_library_artists(limit=limit))

    def library_subscriptions(self, limit=200):
        return self._authed(lambda yt: yt.get_library_subscriptions(limit=limit))

    def library_podcasts(self, limit=200):
        return self._authed(lambda yt: yt.get_library_podcasts(limit=limit))

    def liked_songs(self, limit=500):
        return self._authed(lambda yt: yt.get_liked_songs(limit=limit))

    def history(self):
        return self._authed(lambda yt: yt.get_history())

    def saved_episodes(self, limit=200):
        return self._authed(lambda yt: yt.get_saved_episodes(limit=limit))

    def save_episode(self, video_id: str, on: bool, set_video_id: str | None = None):
        """Episódios para mais tarde = playlist especial "SE"."""
        if on:
            return self._authed(lambda yt: yt.add_playlist_items("SE", [video_id]))
        return self._authed(lambda yt: yt.remove_playlist_items("SE", [{"videoId": video_id,
                                                                         "setVideoId": set_video_id}]))

    def upload_songs(self, limit=200):
        return self._authed(lambda yt: yt.get_library_upload_songs(limit=limit))

    # ---- ações (login) ----
    def like_status(self, video_id: str) -> str | None:
        def f(yt):
            tr = (yt.get_watch_playlist(videoId=video_id, limit=1) or {}).get("tracks") or []
            return tr[0].get("likeStatus") if tr else None
        return self._authed(f)

    def rate_song(self, video_id: str, rating: str):
        return self._authed(lambda yt: yt.rate_song(video_id, rating))

    def rate_playlist(self, playlist_id: str, rating: str):
        return self._authed(lambda yt: yt.rate_playlist(playlist_id, rating))

    def subscribe(self, channel_id: str, on: bool):
        return self._authed(lambda yt: yt.subscribe_artists([channel_id]) if on
                            else yt.unsubscribe_artists([channel_id]))

    def create_playlist(self, title: str, description: str = "", privacy: str = "PRIVATE", video_ids=None):
        def f(yt):
            res = yt.create_playlist(title, description, privacy_status=privacy, video_ids=video_ids or None)
            if not isinstance(res, str):
                raise RuntimeError("o YouTube recusou a criação da playlist")
            return res
        return self._authed(f)

    def edit_playlist(self, playlist_id: str, title=None, description=None, privacy=None):
        return self._authed(lambda yt: yt.edit_playlist(playlist_id, title=title, description=description,
                                                        privacyStatus=privacy))

    def delete_playlist(self, playlist_id: str):
        return self._authed(lambda yt: yt.delete_playlist(playlist_id))

    def add_to_playlist(self, playlist_id: str, video_ids: list[str]):
        return self._authed(lambda yt: yt.add_playlist_items(playlist_id, video_ids, duplicates=True))

    def remove_from_playlist(self, playlist_id: str, items: list[dict]):
        return self._authed(lambda yt: yt.remove_playlist_items(playlist_id, items))

    def remove_history(self, feedback_tokens: list[str]):
        return self._authed(lambda yt: yt.remove_history_items(feedback_tokens))

    def add_history(self, video_id: str):
        def f(yt):
            song = yt.get_song(video_id)
            return yt.add_history_item(song)
        return self._authed(f)

    # ---- catálogo ----
    def home(self, limit: int = 6):
        return self._yt().get_home(limit=limit)

    def explore(self):
        return self._yt().get_explore()

    def mood_categories(self):
        return self._yt().get_mood_categories()

    def mood_playlists(self, params: str):
        return self._yt().get_mood_playlists(params)

    def charts(self, country: str = "BR"):
        return self._yt().get_charts(country)

    def search(self, query: str, filter: str | None = None, limit: int = 20):
        res = self._yt().search(query, filter=filter, limit=limit)
        if not res and filter in _EN_FALLBACK_FILTERS:
            res = self._yt("en").search(query, filter=filter, limit=limit)
        return res

    def suggestions(self, query: str) -> list[str]:
        return [s for s in self._yt().get_search_suggestions(query) if isinstance(s, str)]

    def artist(self, browse_id: str):
        return self._yt().get_artist(browse_id)

    def artist_albums(self, browse_id: str, params: str):
        return self._yt().get_artist_albums(browse_id, params)

    def album(self, browse_id: str):
        return self._yt().get_album(browse_id)

    def playlist(self, playlist_id: str, limit: int | None = 200):
        try:
            return self._yt().get_playlist(playlist_id, limit=limit)
        except ValueError:
            # bug do ytmusicapi em "pt": cabeçalho "Nenhum item" (playlist vazia) quebra o parse
            return self._yt("en").get_playlist(playlist_id, limit=limit)

    def watch(self, video_id: str | None = None, playlist_id: str | None = None,
              radio: bool = False, shuffle: bool = False, limit: int = 25):
        return self._yt().get_watch_playlist(videoId=video_id, playlistId=playlist_id,
                                              radio=radio, shuffle=shuffle, limit=limit)

    def lyrics(self, browse_id: str):
        yt = self._yt()
        try:
            return yt.get_lyrics(browse_id, timestamps=True)
        except Exception:  # noqa: BLE001 - algumas letras só existem sem timestamps
            return yt.get_lyrics(browse_id, timestamps=False)

    def related(self, browse_id: str):
        return self._yt().get_song_related(browse_id)

    def loudness(self, video_id: str) -> float | None:
        """Loudness absoluto da faixa (LKFS). O get_song do ytmusicapi descarta `playerConfig`,
        por isso a chamada direta ao endpoint `player` (que exige o signatureTimestamp)."""
        yt = self._yt()
        with self._sts_lock:
            if self._sts is None:
                self._sts = yt.get_signatureTimestamp()
        raw = yt._send_request("player", {
            "playbackContext": {"contentPlaybackContext": {"signatureTimestamp": self._sts}},
            "video_id": video_id})
        if not raw.get("playerConfig"):
            with self._sts_lock:
                self._sts = None  # signatureTimestamp vencido: renova na próxima chamada
            raise RuntimeError("resposta do player sem playerConfig")
        ac = raw["playerConfig"].get("audioConfig") or {}
        v = ac.get("trackAbsoluteLoudnessLkfs", ac.get("perceptualLoudnessDb"))
        return float(v) if isinstance(v, (int, float)) else None

    def podcast(self, browse_id: str):
        return self._yt().get_podcast(browse_id)

    def episode(self, video_id: str):
        return self._yt().get_episode(video_id)
