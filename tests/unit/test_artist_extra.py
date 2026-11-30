"""Artista: "Incluído em", "Playlists de <artista>" e "Os fãs também curtem" (o ytmusicapi descarta em português)."""
from tests.ui.test_ui import win  # noqa: F401,E402
from ytmusic_leve.api import artist_extra_sections


def two_row(title, sub, browse=None, pid=None):
    nav = {"browseEndpoint": {"browseId": browse or ("VL" + pid),
                              "browseEndpointContextSupportedConfigs": {"browseEndpointContextMusicConfig": {
                                  "pageType": "MUSIC_PAGE_TYPE_PLAYLIST" if pid else "MUSIC_PAGE_TYPE_ARTIST"}}}}
    return {"musicTwoRowItemRenderer": {
        "title": {"runs": [{"text": title, "navigationEndpoint": nav}]},
        "subtitle": {"runs": [{"text": sub}]},
        "navigationEndpoint": nav,
        "thumbnailRenderer": {"musicThumbnailRenderer": {"thumbnail": {"thumbnails": [{"url": "u", "width": 1, "height": 1}]}}}}}


def shelf(title, items):
    return {"musicCarouselShelfRenderer": {
        "header": {"musicCarouselShelfBasicHeaderRenderer": {"title": {"runs": [{"text": title}]}}},
        "contents": items}}


def raw(*shelves):
    return {"contents": {"singleColumnBrowseResultsRenderer": {"tabs": [{"tabRenderer": {"content": {
        "sectionListRenderer": {"contents": list(shelves)}}}}]}}}


def test_playlist_shelves_and_related_are_kept():
    r = raw(shelf("Incluído em", [two_row("Metal Hits", "Playlist • YouTube Music", pid="PL1")]),
            shelf("Playlists de BABYMETAL", [two_row("Live", "Playlist • BABYMETAL", pid="PL2")]),
            shelf("Os fãs também podem gostar de...", [two_row("Band-Maid", "1 mi de inscritos", browse="UCbm")]))
    res = {"songs": {}}
    artist_extra_sections(res, r)
    assert [e["title"] for e in res["extra"]] == ["Incluído em", "Playlists de BABYMETAL"]
    assert res["extra"][0]["contents"][0]["playlistId"] == "PL1"
    assert res["related"]["results"][0]["browseId"] == "UCbm"


def test_existing_related_kept_and_bad_input_ignored():
    res = {"related": {"results": ["x"]}}
    artist_extra_sections(res, raw(shelf("Fãs", [two_row("B", "1 inscrito", browse="UCb")])))
    assert res["related"] == {"results": ["x"]} and "extra" not in res
    artist_extra_sections(res, None)
    artist_extra_sections(None, raw())


def test_artist_page_shows_extra_sections(win, monkeypatch):
    from PySide6.QtWidgets import QLabel

    from tests.ui.test_ui import fx
    data = fx("artist")
    data["extra"] = [{"title": "Incluído em", "contents": [
        {"title": "Metal Hits", "playlistId": "PL1", "description": "Playlist • YouTube Music",
         "thumbnails": [{"url": "u", "width": 1, "height": 1}]}]},
        {"title": "Playlists de Coldplay", "contents": [
            {"title": "Ao vivo", "playlistId": "PL2", "description": "Playlist • Coldplay",
             "thumbnails": [{"url": "u", "width": 1, "height": 1}]}]}]
    monkeypatch.setattr(win.api, "artist", lambda bid: data)
    win.navigate("artist", "UCx")
    from PySide6.QtWidgets import QApplication
    for _ in range(40):
        QApplication.processEvents()
    texts = [lb.text() for lb in win.page.findChildren(QLabel)]
    assert any("Incluído em" in t for t in texts) and any("Playlists de Coldplay" in t for t in texts)


def _channel_raw():
    thumb = {"musicThumbnailRenderer": {"thumbnail": {"thumbnails": [{"url": "u", "width": 1, "height": 1}]}}}
    video = {"musicTwoRowItemRenderer": {
        "title": {"runs": [{"text": "Clipe", "navigationEndpoint": {"watchEndpoint": {"videoId": "vid1"}}}]},
        "subtitle": {"runs": [{"text": "Vídeo"}]}, "thumbnailRenderer": thumb,
        "navigationEndpoint": {"watchEndpoint": {"videoId": "vid1"}}}}
    raw = {"header": {"musicVisualHeaderRenderer": {
        "title": {"runs": [{"text": "Nermian"}]}, "foregroundThumbnail": thumb,
        "subscriptionButton": {"subscribeButtonRenderer": {"subscribed": False, "subscriberCountText": {
            "runs": [{"text": "10,9 mil inscritos"}]}}}}}}
    raw.update(raw=None)
    raw.pop("raw")
    raw["contents"] = {"singleColumnBrowseResultsRenderer": {"tabs": [{"tabRenderer": {"content": {
        "sectionListRenderer": {"contents": [shelf("Vídeos", [video]),
                                             shelf("Playlists", [two_row("Lista", "Playlist", pid="PL9")])]}}}}]}}
    return raw


def test_channel_page_is_shown_as_an_artist_page():
    """Canal comum do YouTube (quem sobe vídeos): não tem cabeçalho de artista e o ytmusicapi dava KeyError."""
    from ytmusic_leve.api import channel_as_artist
    res = channel_as_artist(_channel_raw(), "UCnermian")
    assert res["name"] == "Nermian" and res["channelId"] == "UCnermian" and res["channel_only"]
    assert res["subscribers"] == "10,9 mil" and res["thumbnails"]
    assert res["videos"]["results"][0]["videoId"] == "vid1"
    assert [e["title"] for e in res["extra"]] == ["Playlists"] and res["extra"][0]["contents"][0]["playlistId"] == "PL9"
    assert channel_as_artist({"header": {"musicImmersiveHeaderRenderer": {}}}, "x") is None


def test_radio_marked_as_album_opens_as_playlist():
    from ytmusic_leve.models import item_kind
    assert item_kind({"resultType": "album", "browseId": "VLRDATfmbG9maSBoaXAgaG9w",
                      "playlistId": "RDATfmbG9maSBoaXAgaG9w"}) == ("playlist", "VLRDATfmbG9maSBoaXAgaG9w")
    assert item_kind({"resultType": "album", "browseId": "MPREb_x"}) == ("album", "MPREb_x")


def test_new_episodes_playlist_is_parsed_from_multirow_items():
    from ytmusic_leve.api import episodes_from_browse
    item = {"musicMultiRowListItemRenderer": {
        "title": {"runs": [{"text": "Episódio 1"}]}, "subtitle": {"runs": [{"text": "há 2 dias"}]},
        "secondTitle": {"runs": [{"text": "Meu Podcast", "navigationEndpoint": {"browseEndpoint": {"browseId": "MPSPabc"}}}]},
        "description": {"runs": [{"text": "resumo"}]},
        "onTap": {"watchEndpoint": {"videoId": "ep1", "playlistSetVideoId": "S1"}},
        "overlay": {"musicItemThumbnailOverlayRenderer": {"content": {"musicPlayButtonRenderer": {
            "accessibilityPlayData": {"accessibilityData": {"label": "Reproduzir Episódio 1 - Meu Podcast - 1 hora, 5 minutos e 9 segundos"}}}}}}}}
    res = episodes_from_browse({"contents": [item]}, "RDPN")
    t = res["tracks"][0]
    assert t["videoId"] == "ep1" and t["artists"][0] == {"name": "Meu Podcast", "id": "MPSPabc"}
    assert t["duration_seconds"] == 3909 and t["duration"] == "1:05:09" and t["setVideoId"] == "S1"
    assert episodes_from_browse({"contents": []}, "RDPN") is None
