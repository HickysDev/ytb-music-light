"""Fachada sobre o ytmusicapi.

Uma instância YTMusic (com a PRÓPRIA requests.Session, com timeout) por thread: requests.Session
não é segura entre threads e um lock global travaria tudo atrás de uma chamada lenta.
"""
from __future__ import annotations

import logging
import re
import threading

import requests
from ytmusicapi import YTMusic

log = logging.getLogger(__name__)

TIMEOUT = (5, 20)
# Bug do ytmusicapi (1.12): com language="pt", os filtros abaixo voltam vazios; em "en" funcionam.
_EN_FALLBACK_FILTERS = {"albums", "playlists", "community_playlists", "featured_playlists"}


class SessionExpired(Exception):
    """A conta deixou de estar autenticada (cookies expirados/revogados)."""


class LoginRequired(Exception):
    """Recurso que exige login."""


_COUNT_WORDS = re.compile(r"(^tocou\b|^played\b|\bvezes$|\bplays?$|visualiza|reprodu|\bviews?$)", re.IGNORECASE)


def _is_count_artists(arts) -> bool:
    """O ytmusicapi às vezes põe "Tocou 32 mil vezes" no lugar do artista (item sem artista no formato novo)."""
    return bool(arts) and all(isinstance(a, dict) and not a.get("id") and _COUNT_WORDS.search((a.get("name") or "").strip())
                              for a in arts)


def fix_top_result_children(results):
    """Busca sem filtro: o "Melhor resultado" de artista traz as músicas dele logo abaixo, SEM o nome do artista
    (só "Música • 3:18" e "Tocou 32 mil vezes"). Põe o artista do cartão nelas; sem ele, tira a contagem."""
    if not isinstance(results, list):
        return results
    top = None
    for r in results:
        if not isinstance(r, dict):
            continue
        cat = r.get("category")
        if cat:
            top = None
            if r.get("resultType") == "artist" and cat in ("Top result", "Melhor resultado"):
                top = [a for a in r.get("artists") or [] if isinstance(a, dict) and a.get("id")] or None
        arts = r.get("artists")
        if r.get("resultType") in ("song", "video") and arts:
            keep = [a for a in arts if not _is_count_artists([a])]  # "Tocou 33 mil vezes" não é artista
            if len(keep) != len(arts):
                r["artists"] = keep or ([dict(a) for a in top] if top else [])
    return results


def has_live_badge(data) -> bool:
    badges = data.get("subtitleBadges") if isinstance(data, dict) else None
    return any(isinstance(b, dict) and "liveBadgeRenderer" in b for b in badges or [])


def _mark_live_items():
    """O ytmusicapi descarta o selo "Ao vivo" (liveBadgeRenderer) dos cards: guarda como isLive=True."""
    try:
        from ytmusicapi.parsers import browsing as B
    except Exception:  # noqa: BLE001 - versão diferente: só fica sem o selo
        return
    orig = B.parse_song
    if getattr(orig, "_marks_live", False):
        return

    def parse_song(data):
        res = orig(data)
        if isinstance(res, dict) and has_live_badge(data):
            res["isLive"] = True
        if isinstance(res, dict) and isinstance(data, dict) and "16_9" in str(data.get("aspectRatio") or ""):
            res["wide"] = True  # o YouTube Music mostra este card em 16:9 (é um vídeo)
        return res
    parse_song._marks_live = True
    B.parse_song = parse_song  # parse_mixed_content (Início) chama pelo nome do módulo


_mark_live_items()


def _keep_play_counts():
    """Top músicas do artista: o ytmusicapi descarta a coluna "Tocou 32 mil vezes" (só lê "views" em inglês, em
    álbuns): guarda o texto como "plays"."""
    try:
        from ytmusicapi.parsers import playlists as PL
    except Exception:  # noqa: BLE001
        return
    orig = PL.parse_playlist_item
    if getattr(orig, "_keeps_plays", False):
        return

    def parse_playlist_item(data, *a, **k):
        res = orig(data, *a, **k)
        try:
            cols = data.get("flexColumns") or []
            runs = cols[2]["musicResponsiveListItemFlexColumnRenderer"]["text"]["runs"] if len(cols) > 2 else []
            text = "".join(r.get("text") or "" for r in runs).strip()
            if isinstance(res, dict) and text and _COUNT_WORDS.search(text):
                res["plays"] = text.replace("\xa0", " ")
        except (KeyError, IndexError, TypeError, AttributeError):
            pass
        return res
    parse_playlist_item._keeps_plays = True
    PL.parse_playlist_item = parse_playlist_item  # parse_playlist_items chama pelo nome do módulo


_keep_play_counts()


def _keep_episode_progress():
    """Episódios do "Continuar ouvindo": o ytmusicapi descarta musicPlaybackProgressRenderer (onde você parou).
    Guarda como progress (0–100) e progressText ("6 min restantes" / "Concluído")."""
    try:
        from ytmusicapi.parsers import browsing as B
    except Exception:  # noqa: BLE001
        return
    orig = B.parse_episode
    if getattr(orig, "_keeps_progress", False):
        return

    def parse_episode(data):
        res = orig(data)
        try:
            pr = (data.get("playbackProgress") or {}).get("musicPlaybackProgressRenderer") or {}
            if isinstance(res, dict) and pr:
                res["progress"] = int(pr.get("playbackProgressPercentage") or 0)
                for key in ("playbackProgressText", "playedText"):
                    runs = (pr.get(key) or {}).get("runs") or []
                    txt = "".join(r.get("text") or "" for r in runs).strip(" •")
                    if txt:
                        res["progressText"] = txt
                        break
        except (AttributeError, TypeError, ValueError):
            pass
        return res
    parse_episode._keeps_progress = True
    B.parse_episode = parse_episode


_keep_episode_progress()


def _auth_error(e: Exception) -> bool:
    msg = str(e)
    return any(x in msg for x in ("HTTP 401", "HTTP 403", "Please provide authentication",
                                  "must be logged in", "LOGIN_REQUIRED"))


class _TimeoutSession(requests.Session):
    def request(self, *args, **kwargs):
        kwargs.setdefault("timeout", TIMEOUT)
        return super().request(*args, **kwargs)


def episodes_from_browse(raw, playlist_id: str) -> dict | None:
    """Lista de episódios (musicMultiRowListItemRenderer) no formato de get_playlist: {title, tracks[...]}."""
    def find(o, key, out):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == key:
                    out.append(v)
                else:
                    find(v, key, out)
        elif isinstance(o, list):
            for v in o:
                find(v, key, out)
        return out

    rows = find(raw, "musicMultiRowListItemRenderer", [])
    if not rows:
        return None
    tracks = []
    for it in rows:
        vid = (it.get("onTap") or {}).get("watchEndpoint", {}).get("videoId")
        if not vid:
            continue
        runs = lambda k: [r for r in (it.get(k) or {}).get("runs") or []]  # noqa: E731
        title = "".join(r.get("text", "") for r in runs("title"))
        podcast = runs("secondTitle")
        pid = next((r["navigationEndpoint"]["browseEndpoint"]["browseId"] for r in podcast
                    if r.get("navigationEndpoint", {}).get("browseEndpoint", {}).get("browseId", "").startswith("MPSP")),
                   None)
        thumbs = ((it.get("thumbnail") or {}).get("musicThumbnailRenderer") or {}).get("thumbnail", {}).get(
            "thumbnails") or []
        label = (((it.get("overlay") or {}).get("musicItemThumbnailOverlayRenderer") or {}).get("content") or {}).get(
            "musicPlayButtonRenderer", {}).get("accessibilityPlayData", {}).get("accessibilityData", {}).get("label", "")
        tracks.append({
            "videoId": vid, "title": title, "thumbnails": thumbs, "isAvailable": True, "isExplicit": False,
            "videoType": "MUSIC_VIDEO_TYPE_PODCAST_EPISODE", "resultType": "episode",
            "artists": [{"name": "".join(r.get("text", "") for r in podcast) or "Podcast", "id": pid}],
            "album": None, "duration": _duration_from_label(label), "duration_seconds": _seconds_from_label(label),
            "setVideoId": (it.get("onTap") or {}).get("watchEndpoint", {}).get("playlistSetVideoId"),
            "date": "".join(r.get("text", "") for r in runs("subtitle")),
            "description": "".join(r.get("text", "") for r in runs("description"))[:300],
        })
    if not tracks:
        return None
    return {"id": playlist_id, "title": "Novos episódios", "description": None, "author": None, "thumbnails": [],
            "tracks": tracks, "trackCount": len(tracks), "episodes": True, "owned": False, "privacy": "PRIVATE"}


def _seconds_from_label(label: str) -> int | None:
    """"... - 2 horas, 16 minutos e 26 segundos" -> 8186."""
    import re as _re
    tail = label.rsplit(" - ", 1)[-1]
    total, found = 0, False
    for n, unit in _re.findall(r"(\d+)\s*(hora|minuto|segundo)", tail):
        total += int(n) * {"hora": 3600, "minuto": 60, "segundo": 1}[unit]
        found = True
    return total if found else None


def _duration_from_label(label: str) -> str | None:
    sec = _seconds_from_label(label)
    if sec is None:
        return None
    h, r = divmod(sec, 3600)
    m, s_ = divmod(r, 60)
    return f"{h}:{m:02d}:{s_:02d}" if h else f"{m}:{s_:02d}"


def channel_as_artist(raw, browse_id: str) -> dict | None:
    """Página de CANAL do YouTube (cabeçalho musicVisualHeaderRenderer) no formato que a página de artista usa."""
    if not isinstance(raw, dict):
        return None
    from ytmusicapi.navigation import SECTION_LIST, SINGLE_COLUMN_TAB, nav
    from ytmusicapi.parsers.browsing import parse_mixed_content
    head = (raw.get("header") or {}).get("musicVisualHeaderRenderer")
    if not isinstance(head, dict):
        return None
    name = "".join(r.get("text", "") for r in (head.get("title") or {}).get("runs") or [])
    thumbs = []
    for key in ("foregroundThumbnail", "thumbnail"):
        thumbs = nav(head, [key, "musicThumbnailRenderer", "thumbnail", "thumbnails"], True) or []
        if thumbs:
            break
    btn = nav(head, ["subscriptionButton", "subscribeButtonRenderer"], True) or {}
    subs = "".join(r.get("text", "") for r in (btn.get("subscriberCountText") or {}).get("runs") or [])
    res: dict = {"name": name, "description": "", "thumbnails": thumbs, "channelId": browse_id,
                 "subscribers": subs.replace("inscritos", "").replace("subscribers", "").strip() or None,
                 "subscribed": bool(btn.get("subscribed")), "monthlyListeners": None, "views": None,
                 "channel_only": True}
    secs = nav(raw, SINGLE_COLUMN_TAB + SECTION_LIST, True) or []
    extra = []
    for sh in parse_mixed_content([x for x in secs if "musicCarouselShelfRenderer" in x]):
        items = [c for c in sh.get("contents") or [] if isinstance(c, dict)]
        if not items:
            continue
        if all(c.get("videoId") for c in items) and "videos" not in res:
            res["videos"] = {"browseId": None, "results": items}
        else:
            extra.append({"title": sh.get("title") or "Playlists", "contents": items})
    if extra:
        res["extra"] = extra
    return res


def artist_extra_sections(res: dict, raw) -> None:
    """Completa `res` com as prateleiras de playlists (res["extra"]: [{title, contents}]) e, se faltou, a de artistas
    parecidos (res["related"]), lidas da resposta crua do browse do artista."""
    if not isinstance(res, dict) or not raw:
        return
    from ytmusicapi.navigation import SECTION_LIST, SINGLE_COLUMN_TAB, nav
    from ytmusicapi.parsers.browsing import parse_mixed_content
    secs = nav(raw, SINGLE_COLUMN_TAB + SECTION_LIST, True) or []
    shelves = parse_mixed_content([s for s in secs if "musicCarouselShelfRenderer" in s])
    extra = []
    for sh in shelves:
        items = [c for c in sh.get("contents") or [] if isinstance(c, dict)]
        if not items:
            continue
        if all(c.get("playlistId") and not c.get("videoId") for c in items):
            extra.append({"title": sh.get("title") or "Playlists", "contents": items})
        elif not res.get("related") and all(c.get("browseId", "").startswith("UC") and c.get("subscribers") is not None
                                            for c in items):
            res["related"] = {"results": items}
    if extra:
        res["extra"] = extra


class Api:
    def __init__(self, language: str = "pt", location: str = "BR"):
        self.language = language
        self.location = location
        self._auth = None
        self._gen = 0  # muda no login/logout -> instâncias thread-local são recriadas
        self._local = threading.local()
        self._sts = None
        self._sts_lock = threading.Lock()
        # contadores do que o usuário muda: o cache das páginas (ui/page_cache.py) descarta o que ficou velho
        self.mut_gen = 0    # salvar, inscrever, criar/editar/apagar playlist, trocar de conta...
        self.like_gen = 0   # curtir/descurtir
        self.hist_gen = 0   # histórico
        for name, counter in (("save_episode", "mut_gen"), ("rate_playlist", "mut_gen"), ("subscribe", "mut_gen"),
                              ("create_playlist", "mut_gen"), ("edit_playlist", "mut_gen"),
                              ("set_playlist_cover", "mut_gen"), ("remove_playlist_cover", "mut_gen"),
                              ("delete_playlist", "mut_gen"), ("add_to_playlist", "mut_gen"),
                              ("remove_from_playlist", "mut_gen"), ("remove_history", "hist_gen"),
                              ("add_history", "hist_gen"), ("rate_song", "like_gen")):
            setattr(self, name, self._counting(getattr(self, name), counter))

    def _counting(self, fn, counter):
        def wrapper(*a, **kw):
            try:
                return fn(*a, **kw)
            finally:
                setattr(self, counter, getattr(self, counter) + 1)  # (mesmo se falhou: só descarta cache à toa)
        wrapper.__name__ = fn.__name__
        return wrapper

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
        self.mut_gen += 1  # outra conta: nada do cache vale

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

    COVER_UPLOAD = "https://music.youtube.com/playlist_image_upload/playlist_custom_thumbnail"

    def set_playlist_cover(self, playlist_id: str, jpeg: bytes):
        """Troca a capa da playlist por uma imagem própria (JPEG quadrado, 360 px ou mais, até 15 MB).
        Mesmo caminho do site: envio resumível (Scotty) -> id do arquivo -> ACTION_SET_CUSTOM_THUMBNAIL."""
        def f(yt):
            h = {k: v for k, v in yt.headers.items() if k.lower() != "content-type"}
            start = yt._session.post(self.COVER_UPLOAD, cookies=yt.cookies, data="", headers={
                **h, "x-goog-upload-protocol": "resumable", "x-goog-upload-command": "start",
                "x-goog-upload-header-content-length": str(len(jpeg)), "x-goog-upload-header-content-type": "image/jpeg",
                "content-type": "application/x-www-form-urlencoded;charset=UTF-8"})
            url = start.headers.get("x-goog-upload-url")
            if start.status_code >= 400 or not url:
                raise RuntimeError("o YouTube recusou o envio da imagem")
            up = yt._session.post(url, cookies=yt.cookies, data=jpeg, headers={
                **h, "x-goog-upload-command": "upload, finalize", "x-goog-upload-offset": "0",
                "content-type": "image/jpeg"})
            blob = up.json().get("encryptedBlobId") if up.status_code < 400 else None
            if not blob:
                raise RuntimeError("o YouTube recusou a imagem")
            key = {"type": "PLAYLIST_IMAGE_TYPE_CUSTOM_THUMBNAIL", "name": "studio_square_thumbnail"}
            return yt._send_request("browse/edit_playlist", {"playlistId": playlist_id, "actions": [{
                "action": "ACTION_SET_CUSTOM_THUMBNAIL",
                "addedCustomThumbnail": {"imageKey": key, "playlistScottyEncryptedBlobId": blob}}]})
        return self._authed(f)

    def remove_playlist_cover(self, playlist_id: str):
        """Volta à capa automática (a da 1ª faixa)."""
        return self._authed(lambda yt: yt._send_request("browse/edit_playlist", {
            "playlistId": playlist_id, "actions": [{"action": "ACTION_REMOVE_CUSTOM_THUMBNAIL", "deletedCustomThumbnail": {
                "type": "PLAYLIST_IMAGE_TYPE_CUSTOM_THUMBNAIL", "name": "studio_square_thumbnail"}}]}))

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
        return fix_top_result_children(res)

    def suggestions(self, query: str) -> list[str]:
        return [s for s in self._yt().get_search_suggestions(query) if isinstance(s, str)]

    def artist(self, browse_id: str):
        """get_artist + as seções que o ytmusicapi descarta em português: "Incluído em", "Playlists de <artista>" e
        "Os fãs também curtem" (o parser só reconhece os títulos em inglês). Reaproveita a MESMA resposta (espia o
        pedido de browse), sem uma segunda ida ao servidor."""
        yt = self._yt()
        raw: dict = {}
        orig = yt._send_request

        def spy(endpoint, body, *a, **kw):
            r = orig(endpoint, body, *a, **kw)
            if endpoint == "browse" and "r" not in raw:
                raw["r"] = r
            return r
        yt._send_request = spy
        try:
            res = yt.get_artist(browse_id)
        except KeyError as e:
            # canal comum do YouTube (quem sobe vídeos, como "Nermian"): a página não tem o cabeçalho de artista
            # (musicImmersiveHeaderRenderer) e o ytmusicapi desiste. Monta o mesmo formato a partir do cabeçalho
            # visual do canal, com as prateleiras (Vídeos, Playlists…).
            res = channel_as_artist(raw.get("r"), browse_id)
            if res is None:
                raise e
        finally:
            del yt._send_request  # volta ao método da classe
        try:
            if not res.get("channel_only"):
                artist_extra_sections(res, raw.get("r"))
        except Exception as e:  # noqa: BLE001 - formato mudou: a página sai sem as seções extras
            log.info("seções extras do artista: %s", str(e)[:120])
        return res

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
        except KeyError:
            # "Novos episódios" (RDPN): as linhas são de outro tipo (musicMultiRowListItemRenderer) e o parser do
            # ytmusicapi não as conhece. Lê direto da resposta.
            res = self._episodes_playlist(playlist_id)
            if res is None:
                raise
            return res

    def _episodes_playlist(self, playlist_id: str):
        raw = self._yt()._send_request("browse", {"browseId": playlist_id if playlist_id.startswith("VL")
                                                  else "VL" + playlist_id})
        return episodes_from_browse(raw, playlist_id)

    def new_episodes(self) -> list[dict]:
        """"Novos episódios" (RDPN): os lançamentos dos podcasts salvos, do mais recente ao mais antigo."""
        res = self._authed(lambda yt: self._episodes_playlist("RDPN"))
        return list((res or {}).get("tracks") or [])

    def watch(self, video_id: str | None = None, playlist_id: str | None = None,
              radio: bool = False, shuffle: bool = False, limit: int = 25):
        return self._yt().get_watch_playlist(videoId=video_id, playlistId=playlist_id,
                                              radio=radio, shuffle=shuffle, limit=limit)

    def _anon(self) -> YTMusic:
        """Cliente SEM login (por thread): com a conta logada o YouTube Music devolve a letra sem os tempos."""
        cache = getattr(self._local, "anon", None)
        if cache is None or cache[0] != self.language:
            cache = (self.language, YTMusic(requests_session=_TimeoutSession(), language=self.language,
                                            location=self.location))
            self._local.anon = cache
        return cache[1]

    def lyrics(self, browse_id: str | None, title: str | None = None, artist: str | None = None,
               album: str | None = None, duration: int | None = None):
        """Letra, de preferência com tempo de cada PALAVRA (lrcmux), senão por linha (YouTube Music sem login ->
        logado -> lrcmux -> LRCLIB); senão o texto parado."""
        from . import lyrics as L
        plain = None
        mux = L.lrcmux(artist, title, duration) if (title and artist) else None
        synced = None  # a do YouTube Music, por linha, da faixa que está tocando
        if browse_id:
            clients = [self._anon, self._yt] if self.logged_in else [self._yt]
            for make in clients:
                try:
                    res = make().get_lyrics(browse_id, timestamps=True)
                except Exception:  # noqa: BLE001 - algumas letras só existem sem timestamps
                    res = None
                if res and res.get("lyrics") and res.get("hasTimestamps"):
                    synced = res
                    break
                if res and res.get("lyrics") and plain is None:
                    plain = res
        if mux and mux.get("words"):  # karaokê de verdade: acompanha a voz palavra a palavra
            if synced is None:
                return mux
            aligned = L.align_to(mux, synced)  # confere com a faixa (corrige atraso; outra versão -> descarta)
            return aligned if aligned is not None else synced
        if synced is not None:
            return synced
        if browse_id:
            if plain is None:
                try:
                    plain = self._yt().get_lyrics(browse_id, timestamps=False)
                except Exception:  # noqa: BLE001
                    plain = None
        if mux:
            return mux  # (só por linha, mas sincronizada)
        if title and artist:
            lr = L.lrclib(artist, title, album, duration)
            if lr and lr.get("hasTimestamps"):
                return lr
            if plain is None or not plain.get("lyrics"):
                plain = lr
        return plain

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

    def episode_meta(self, video_id: str) -> dict | None:
        """Dados de um episódio no formato de Track.to_dict(), com o id do PODCAST (MPSP…) no autor — o canal (UC…)
        não abre página de artista."""
        from .models import parse_duration
        yt = self._yt()
        ep = yt.get_episode(video_id) or {}
        if not ep.get("title"):
            return None
        au = ep.get("author") or {}
        pid, name = au.get("id") or "", au.get("name") or ""
        if pid.startswith("MPSP") and (not name or "Podcasts de áudio" in name):  # nome genérico do YouTube
            try:
                name = (yt.get_podcast(pid, limit=1) or {}).get("title") or name
            except Exception:  # noqa: BLE001 - fica com o nome genérico
                pass
        return {"v": video_id, "t": ep["title"], "a": [{"name": name, "id": pid or None}],
                "d": parse_duration(ep.get("duration")), "th": (ep.get("thumbnails") or [])[-2:], "e": True}

    def podcast(self, browse_id: str):
        return self._yt().get_podcast(browse_id)

    def episode(self, video_id: str):
        return self._yt().get_episode(video_id)
