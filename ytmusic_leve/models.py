"""Normalização das respostas do ytmusicapi (o formato varia entre endpoints)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field


def parse_duration(text) -> int | None:
    """'4:39' -> 279, '1:02:03' -> 3723, '1 h 35 min' -> 5700, '12 min' -> 720."""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return int(text)
    s = str(text).strip()
    if re.fullmatch(r"\d+(:\d{1,2}){1,2}", s):
        total = 0
        for part in s.split(":"):
            total = total * 60 + int(part)
        return total
    h = re.search(r"(\d+)\s*h", s)
    m = re.search(r"(\d+)\s*min", s)
    sec = re.search(r"(\d+)\s*s(?:eg|ec)?\b", s)
    if not (h or m or sec):
        return None
    return (int(h.group(1)) * 3600 if h else 0) + (int(m.group(1)) * 60 if m else 0) + (
        int(sec.group(1)) if sec else 0)


def fmt_time(seconds) -> str:
    if seconds is None or seconds < 0:
        return "--:--"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def thumbs_of(item) -> list:
    if not isinstance(item, dict):
        return []
    t = item.get("thumbnails")
    if t is None:
        t = item.get("thumbnail")
    if isinstance(t, dict):
        t = t.get("thumbnails")
    return [x for x in (t or []) if isinstance(x, dict) and x.get("url")]


def best_thumb(thumbnails, size: int) -> str | None:
    """Escolhe a menor miniatura >= size e, nas URLs do googleusercontent, pede o tamanho exato."""
    if not thumbnails:
        return None
    ts = sorted(thumbnails, key=lambda x: x.get("width") or 0)
    pick = next((x for x in ts if (x.get("width") or 0) >= size), ts[-1])
    url = pick["url"]
    if "googleusercontent.com" in url or "ggpht.com" in url:
        url = re.sub(r"=w\d+-h\d+[^/]*$", f"=w{size}-h{size}-l90-rj", url)
    if url.startswith("//"):
        url = "https:" + url
    return url


def banner_url(thumbnails, w: int = 1000, h: int = 300) -> str | None:
    """Maior imagem, pedida no formato largo (googleusercontent aceita =wW-hH-p recorte)."""
    if not thumbnails:
        return None
    big = max(thumbnails, key=lambda x: x.get("width") or 0)
    url = big["url"]
    if "googleusercontent.com" in url or "ggpht.com" in url:
        url = re.sub(r"=w\d+-h\d+[^/]*$", f"=w{w}-h{h}-p-l90-rj", url)
    return url


# Na busca em "pt" o ytmusicapi às vezes devolve a contagem de reproduções como "artista" sem id
_NOT_ARTIST = re.compile(r"\b(tocou|vezes|visualiza|views?|plays?|reprodu)", re.IGNORECASE)


def _is_artist_name(name: str, aid) -> bool:
    return bool(aid) or not _NOT_ARTIST.search(name)


def artists_of(item) -> list[dict]:
    if not isinstance(item, dict):
        return []
    arts = item.get("artists")
    out = []
    if isinstance(arts, list):
        for a in arts:
            if isinstance(a, dict) and a.get("name") and _is_artist_name(a["name"], a.get("id")):
                out.append({"name": a["name"], "id": a.get("id")})
            elif isinstance(a, str) and _is_artist_name(a, None):
                out.append({"name": a, "id": None})
    if not out:
        author = item.get("author") or item.get("podcast")
        if isinstance(author, dict) and author.get("name"):
            out.append({"name": author["name"], "id": author.get("id")})
        elif isinstance(author, str):
            out.append({"name": author, "id": None})
    return out


def artists_text(item_or_list) -> str:
    arts = item_or_list if isinstance(item_or_list, list) else artists_of(item_or_list)
    return ", ".join(a["name"] for a in arts if a.get("name"))


@dataclass
class Track:
    video_id: str
    title: str
    artists: list = field(default_factory=list)
    album: dict | None = None
    duration: int | None = None
    thumbnails: list = field(default_factory=list)
    is_episode: bool = False
    # só com login (não são persistidos):
    set_video_id: str | None = None   # posição na playlist (para remover)
    feedback_token: str | None = None  # remover do histórico
    like: str | None = None            # LIKE | DISLIKE | INDIFFERENT
    is_live: bool = False              # transmissão ao vivo (estação): sem duração, sem cache, sem retomar posição
    video_type: str | None = None      # MUSIC_VIDEO_TYPE_ATV (música) | _OMV (clipe) | _UGC | ...
    counterpart: dict | bool | None = None  # o clipe desta música (None = não sabido; False = não tem)
    twin: "Track | None" = field(default=None, compare=False, repr=False)  # clipe trocado: a música de origem
    plays: str | None = field(default=None, compare=False)  # "Tocou 32 mil vezes" (top músicas do artista)

    @property
    def artist_text(self) -> str:
        return artists_text(self.artists)

    @property
    def url(self) -> str:
        return f"https://music.youtube.com/watch?v={self.video_id}"

    def to_dict(self) -> dict:
        return {"v": self.video_id, "t": self.title, "a": self.artists, "al": self.album,
                "d": self.duration, "th": self.thumbnails[-2:], "e": self.is_episode, "lv": self.is_live,
                "vt": self.video_type}

    @classmethod
    def from_dict(cls, d: dict) -> "Track | None":
        if not isinstance(d, dict) or not d.get("v"):
            return None
        return cls(d["v"], d.get("t") or "", d.get("a") or [], d.get("al"), d.get("d"),
                   d.get("th") or [], bool(d.get("e")), is_live=bool(d.get("lv")), video_type=d.get("vt"))


def make_track(item, album: dict | None = None, album_thumbs=None) -> Track | None:
    """Cria Track de qualquer item com videoId (busca, álbum, playlist, watch, home...)."""
    if not isinstance(item, dict) or not item.get("videoId"):
        return None
    alb = item.get("album")
    if isinstance(alb, dict) and alb.get("name"):
        alb = {"name": alb["name"], "id": alb.get("id")}
    elif isinstance(alb, str):
        alb = {"name": alb, "id": (album or {}).get("id")}
    else:
        alb = album
    dur = item.get("duration_seconds")
    if dur is None:
        dur = parse_duration(item.get("duration") or item.get("length"))
    th = thumbs_of(item) or list(album_thumbs or [])
    is_ep = item.get("videoType") == "MUSIC_VIDEO_TYPE_PODCAST_EPISODE" or item.get("resultType") == "episode"
    like = item.get("likeStatus") if item.get("likeStatus") in ("LIKE", "DISLIKE", "INDIFFERENT") else None
    cp = item.get("counterpart")
    cp = cp if isinstance(cp, dict) and cp.get("videoId") else None
    return Track(item["videoId"], item.get("title") or "", artists_of(item), alb, dur, th, is_ep,
                 item.get("setVideoId"), item.get("feedbackToken"), like, bool(item.get("isLive")),
                 item.get("videoType"), cp, plays=item.get("plays"))


OWN_VIDEO_TYPES = {"MUSIC_VIDEO_TYPE_OMV", "MUSIC_VIDEO_TYPE_UGC", "MUSIC_VIDEO_TYPE_OFFICIAL_SOURCE_MUSIC"}


def has_own_video(t) -> bool:
    """A própria faixa é um vídeo (clipe/vídeo de usuário): o modo Vídeo só liga a imagem, sem trocar o áudio."""
    return bool(t) and not t.is_episode and (t.is_live or t.video_type in OWN_VIDEO_TYPES or t.twin is not None)


def is_song(t) -> bool:
    """Música "de estúdio" (ATV ou tipo desconhecido que não é vídeo): pode ter um clipe correspondente."""
    return bool(t) and not t.is_live and not t.is_episode and t.twin is None and t.video_type not in OWN_VIDEO_TYPES


def video_twin(t) -> "Track | None":
    """Track do clipe da música `t` (a partir de counterpart), com `twin` apontando para a música."""
    cp = t.counterpart if t else None
    if not isinstance(cp, dict) or not cp.get("videoId"):
        return None
    dur = cp.get("duration_seconds")
    if dur is None:
        dur = parse_duration(cp.get("length") or cp.get("duration"))
    v = Track(cp["videoId"], cp.get("title") or t.title, artists_of(cp) or list(t.artists), t.album, dur,
              thumbs_of(cp) or list(t.thumbnails), video_type="MUSIC_VIDEO_TYPE_OMV", like=t.like)
    v.twin = t
    return v


def tracks_from(items, album=None, album_thumbs=None) -> list[Track]:
    out = []
    for it in items or []:
        if isinstance(it, dict) and it.get("isAvailable") is False:
            continue
        t = make_track(it, album, album_thumbs)
        if t:
            out.append(t)
    return out


def release_kind(item) -> str | None:
    """Álbum, EP ou single (só para itens que abrem a página de álbum): "album" | "ep" | "single" | None."""
    if item_kind(item)[0] != "album":
        return None
    t = str(item.get("type") or "").strip().lower()
    if t == "ep":
        return "ep"
    if t == "single":
        return "single"
    return "album"


def item_kind(item) -> tuple[str, str | None]:
    """Classifica um item para navegação: (tipo, id). Tipos: track, album, artist, playlist, podcast,
    episode, none."""
    if not isinstance(item, dict):
        return "none", None
    rt = item.get("resultType")
    bid = item.get("browseId")
    if rt in ("song", "video"):
        return ("track", item.get("videoId")) if item.get("videoId") else ("none", None)
    if rt == "episode":
        return ("track", item.get("videoId")) if item.get("videoId") else ("none", None)
    if rt == "album":
        if bid and not bid.startswith("MPRE") and (bid.startswith(("VL", "RD", "PL", "OL")) or item.get("playlistId")):
            return "playlist", bid  # "Rádio" / mix que a busca marca como álbum: abre como playlist
        return "album", bid
    if rt == "artist":
        # o "Melhor resultado" da busca pode vir sem browseId: o id do canal fica só em artists[0]
        aid = bid or next((a.get("id") for a in item.get("artists") or [] if isinstance(a, dict) and a.get("id")), None)
        return ("artist", aid) if aid else ("none", None)
    if rt == "playlist":
        return "playlist", bid or item.get("playlistId")
    if rt == "podcast":
        return "podcast", bid
    if item.get("videoId"):
        return "track", item["videoId"]
    if bid:
        if bid.startswith("MPRE"):
            return "album", bid
        if bid.startswith("MPSP"):
            return "podcast", bid
        if bid.startswith("UC"):
            return "artist", bid
        if bid.startswith("VL"):
            return "playlist", bid
    if item.get("playlistId"):
        return "playlist", item["playlistId"]
    if bid and ("subscribers" in item):
        return "artist", bid
    return "none", None


KIND_COLORS = {"Música": "#F0CF9C", "Vídeo": "#F0CF9C", "Playlist": "#8FB8FF", "Mix": "#8FB8FF",
               "Podcast": "#B48CFF", "Episódio": "#B48CFF", "Artista": "#7FD8C8", "Álbum": "#F29BB8",
               "EP": "#F29BB8", "Single": "#F29BB8", "Rádio": "#FF6B76"}


def kind_label(item) -> str | None:
    """Nome do tipo para o começo do subtítulo do card (Música, Playlist, Podcast, Artista, Álbum…)."""
    kind, _id = item_kind(item)
    if kind == "none":
        return None
    if item.get("isLive"):
        return "Rádio"
    if kind == "track":
        if item.get("resultType") == "episode" or item.get("videoType") == "MUSIC_VIDEO_TYPE_PODCAST_EPISODE":
            return "Episódio"
        if item.get("videoType") in ("MUSIC_VIDEO_TYPE_OMV", "MUSIC_VIDEO_TYPE_UGC") or item.get("views"):
            return "Vídeo"
        return "Música"
    if kind == "album":
        return {"ep": "EP", "single": "Single"}.get(release_kind(item), "Álbum")
    return {"playlist": "Playlist", "podcast": "Podcast", "artist": "Artista", "episode": "Episódio"}.get(kind)


def subtitle_of(item) -> str:
    if not isinstance(item, dict):
        return ""
    parts = []
    for key in ("type", "year"):
        v = item.get(key)
        if v and isinstance(v, str):
            parts.append(v)
    a = artists_text(item)
    if a:
        parts.append(a)
    if not parts:
        for key in ("subscribers", "description", "views", "count", "author"):
            v = item.get(key)
            if isinstance(v, str) and v:
                parts.append(v if key != "subscribers" else f"{v} inscritos")
                break
    return " • ".join(parts)
