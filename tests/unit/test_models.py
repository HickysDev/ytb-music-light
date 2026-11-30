from ytmusic_leve.lyrics import parse_lyrics
from ytmusic_leve.models import (Track, best_thumb, fmt_time, item_kind, make_track, parse_duration,
                                 tracks_from)
from ytmusic_leve.stream import StreamInfo, friendly_error, url_expire


def test_parse_duration():
    assert parse_duration("4:39") == 279
    assert parse_duration("1:02:03") == 3723
    assert parse_duration("1 h 35 min") == 5700
    assert parse_duration("12 min") == 720
    assert parse_duration("44 minutos") == 2640
    assert parse_duration(None) is None
    assert parse_duration("ao vivo") is None
    assert parse_duration(90) == 90


def test_fmt_time():
    assert fmt_time(5) == "0:05"
    assert fmt_time(3723) == "1:02:03"
    assert fmt_time(None) == "--:--"


def test_best_thumb_resizes_googleusercontent():
    th = [{"url": "https://lh3.googleusercontent.com/abc=w60-h60-l90-rj", "width": 60, "height": 60},
          {"url": "https://lh3.googleusercontent.com/abc=w120-h120-l90-rj", "width": 120, "height": 120}]
    assert best_thumb(th, 96) == "https://lh3.googleusercontent.com/abc=w96-h96-l90-rj"
    yt = [{"url": "https://i.ytimg.com/a.jpg", "width": 120}, {"url": "https://i.ytimg.com/b.jpg", "width": 480}]
    assert best_thumb(yt, 200) == "https://i.ytimg.com/b.jpg"
    assert best_thumb(yt, 1000) == "https://i.ytimg.com/b.jpg"
    assert best_thumb([], 10) is None


def test_make_track_variants():
    s = make_track({"videoId": "a", "title": "T", "artists": [{"name": "X", "id": "UC1"}],
                    "album": {"name": "Al", "id": "MPRE1"}, "duration_seconds": 100})
    assert s.duration == 100 and s.album == {"name": "Al", "id": "MPRE1"} and s.artist_text == "X"
    w = make_track({"videoId": "b", "title": "T", "length": "5:03", "thumbnail": [{"url": "u", "width": 1}]})
    assert w.duration == 303 and w.thumbnails[0]["url"] == "u"
    a = make_track({"videoId": "c", "title": "T", "album": "Moon", "thumbnails": None},
                   album={"name": "Moon", "id": "MPRE2"}, album_thumbs=[{"url": "cover"}])
    assert a.album["id"] == "MPRE2" and a.thumbnails == [{"url": "cover"}]
    ep = make_track({"videoId": "d", "title": "E", "videoType": "MUSIC_VIDEO_TYPE_PODCAST_EPISODE",
                     "duration": "1 h 35 min", "podcast": {"name": "Pod", "id": "MPSP1"}})
    assert ep.is_episode and ep.duration == 5700 and ep.artist_text == "Pod"
    assert make_track({"title": "sem id"}) is None


def test_tracks_from_skips_unavailable():
    out = tracks_from([{"videoId": "a", "title": "A"}, {"videoId": "b", "isAvailable": False}, None, {}])
    assert [t.video_id for t in out] == ["a"]


def test_track_roundtrip():
    t = Track("a", "T", [{"name": "X", "id": None}], {"name": "Al", "id": "1"}, 10,
              [{"url": "1"}, {"url": "2"}, {"url": "3"}], True)
    r = Track.from_dict(t.to_dict())
    assert r.video_id == "a" and r.duration == 10 and r.is_episode and len(r.thumbnails) == 2
    assert Track.from_dict({}) is None and Track.from_dict("x") is None


def test_item_kind():
    assert item_kind({"resultType": "song", "videoId": "v"}) == ("track", "v")
    assert item_kind({"resultType": "album", "browseId": "MPRE1"}) == ("album", "MPRE1")
    assert item_kind({"browseId": "MPREx", "title": "a"}) == ("album", "MPREx")
    assert item_kind({"browseId": "UCx"}) == ("artist", "UCx")
    assert item_kind({"browseId": "MPSPx"}) == ("podcast", "MPSPx")
    assert item_kind({"playlistId": "RDCLAK"}) == ("playlist", "RDCLAK")
    assert item_kind({"browseId": "VLPL1"}) == ("playlist", "VLPL1")
    assert item_kind({"title": "?"}) == ("none", None)


def test_lyrics_synced_and_static():
    class L:
        def __init__(self, t, s):
            self.text, self.start_time = t, s
    ly = parse_lyrics({"lyrics": [L("b", 2000), L("a", 500)], "source": "X", "hasTimestamps": True})
    assert ly.synced and ly.lines[0] == (500, "a")
    assert ly.line_at(0) == -1 and ly.line_at(600) == 0 and ly.line_at(5000) == 1
    st = parse_lyrics({"lyrics": "linha1\nlinha2", "source": "Y"})
    assert not st.synced and "linha2" in st.text
    assert parse_lyrics(None) is None and parse_lyrics({"lyrics": None}) is None


def test_stream_expiry():
    assert url_expire("https://x/videoplayback?expire=1700000000&a=1") == 1700000000.0
    info = StreamInfo("v", "u", expire=1000 + 601)
    assert info.valid(now=1000) and not StreamInfo("v", "u", expire=1000 + 599).valid(now=1000)


def test_friendly_error():
    assert "idade" in friendly_error("ERROR: Sign in to confirm your age")
    assert "anti-bot" in friendly_error("Sign in to confirm you're not a bot")
    assert "indisponível" in friendly_error("Video unavailable")


def test_play_count_is_not_an_artist():
    t = make_track({"videoId": "a", "title": "Amsterdam",
                    "artists": [{"name": "Coldplay", "id": "UC1"}, {"name": "Tocou 18 mi vezes", "id": None}]})
    assert t.artist_text == "Coldplay"
    t2 = make_track({"videoId": "b", "title": "X", "artists": [{"name": "1,2 mi visualizações", "id": None}]})
    assert t2.artists == []
    assert make_track({"videoId": "c", "title": "X", "artists": [{"name": "Vezes Dois", "id": "UC9"}]}).artist_text == "Vezes Dois"


def test_quality_setting():
    from ytmusic_leve import stream
    stream.set_quality("low")
    assert stream.get_quality() == "low" and stream.QUALITY_FORMATS["low"].startswith("249")
    stream.set_quality("invalida")
    assert stream.get_quality() == "high"


def test_top_result_artist_without_browse_id_uses_artist_id():
    """Busca: o "Melhor resultado" de artista pode vir sem browseId (só em artists[0].id) — não pode abrir sem id."""
    from ytmusic_leve.models import item_kind
    top = {"category": "Top result", "resultType": "artist", "browseId": None, "artist": None,
           "artists": [{"name": "The Mönic", "id": "UCzZ5VR9sFDQO0EA4NsRsb5A"}]}
    assert item_kind(top) == ("artist", "UCzZ5VR9sFDQO0EA4NsRsb5A")
    assert item_kind({"resultType": "artist", "browseId": None, "artists": [{"name": "X", "id": None}]}) == ("none", None)


def test_search_play_counts_are_not_artists():
    """Busca sem filtro: músicas sob o cartão do artista vêm sem artista e com "Tocou X vezes" no lugar."""
    from ytmusic_leve.api import fix_top_result_children
    res = [{"category": "Top result", "resultType": "artist", "artists": [{"name": "The Mönic", "id": "UCm"}]},
           {"category": None, "resultType": "song", "title": "Calafrio", "artists": [{"name": "Tocou 32\xa0mil vezes", "id": None}]},
           {"category": "Músicas", "resultType": "song", "title": "Nocaute",
            "artists": [{"name": "The Mönic", "id": "UCm"}, {"name": "Tocou 33\xa0mil vezes", "id": None}]},
           {"category": "Músicas", "resultType": "song", "title": "Duo",
            "artists": [{"name": "A", "id": "UCa"}, {"name": "B", "id": None}]}]
    out = fix_top_result_children(res)
    assert [a["name"] for a in out[1]["artists"]] == ["The Mönic"]       # filho do cartão: artista do cartão
    assert [a["name"] for a in out[2]["artists"]] == ["The Mönic"]       # contagem extra removida
    assert [a["name"] for a in out[3]["artists"]] == ["A", "B"]          # parceiro sem id continua


def test_artist_top_songs_keep_play_count():
    """Top músicas do artista: "Tocou 32 mil vezes" (coluna que o ytmusicapi descartava) vira Track.plays."""
    from ytmusicapi.parsers import playlists as PL

    import ytmusic_leve.api  # noqa: F401 - instala a leitura
    from ytmusic_leve.models import make_track
    assert getattr(PL.parse_playlist_item, "_keeps_plays", False)
    t = make_track({"videoId": "a", "title": "Calafrio", "plays": "Tocou 32 mil vezes"})
    assert t.plays == "Tocou 32 mil vezes" and "plays" not in t.to_dict()
