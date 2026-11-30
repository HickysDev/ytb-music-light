"""Fileiras só de vídeos: destaque grande + mosaico 2x2 (não cards quadrados), páginas de 5 e "Assistir"."""
from tests.ui.test_ui import win  # noqa: F401
from ytmusic_leve.ui.widgets import VideoMosaic, VideoTile, is_video_row


def vid(i, w=800, h=450, **kw):
    return {"title": f"Vídeo {i}", "videoId": f"v{i}", "views": "28 mil",
            "artists": [{"name": "The Mönic", "id": "UCm"}], "thumbnails": [{"url": f"u{i}", "width": w, "height": h}], **kw}


def test_only_rows_of_wide_videos_become_mosaic():
    assert is_video_row([vid(i) for i in range(6)])
    assert not is_video_row([vid(i, 226, 226) for i in range(6)])            # músicas (capa quadrada)
    assert not is_video_row([vid(i, isLive=True) for i in range(6)])         # estações ao vivo: card próprio
    assert not is_video_row([vid(i) for i in range(4)])                      # poucos: fileira normal


def test_mosaic_pages_and_actions(win, qtbot):
    page = win.page
    w = page.carousel([vid(i) for i in range(12)])
    assert isinstance(w, VideoMosaic) and len(w.pages) == 3
    qtbot.addWidget(w)
    w.resize(1000, w.heightForWidth(1000))
    w.show()
    tiles = w.findChildren(VideoTile)
    assert len([t for t in tiles if t.isVisible()]) == 5 and tiles[0].featured
    big, small = tiles[0].geometry(), tiles[1].geometry()
    assert big.width() > 2 * small.width() * 0.9 and abs(big.width() / big.height() - 16 / 9) < 0.05
    w.go(2)
    assert w.page == 2 and len([t for t in w.findChildren(VideoTile) if not t.isHidden()]) == 2
    opened, watched = [], []
    win.open_item = opened.append
    win.play_item = watched.append
    w2 = page.carousel([vid(i) for i in range(6)])
    qtbot.addWidget(w2)
    t0 = w2.tiles[0]
    t0.clicked.emit()
    assert opened and opened[0]["videoId"] == "v0"
    t0.btn.click()                                                           # Assistir: toca e abre no modo Vídeo
    assert watched and win.ctl.video_mode and win.now_playing_visible()


def test_wide_window_keeps_height_and_adds_columns(qtbot):
    w = VideoMosaic([vid(i) for i in range(20)])
    qtbot.addWidget(w)
    w.resize(1600, w.heightForWidth(1600))
    w.show()
    assert w.height() <= VideoMosaic.MAX_H                                    # não vira o foco da página
    assert w.cols >= 3 and len([t for t in w.tiles if t.isVisible()]) == 1 + 2 * w.cols
    w.resize(900, w.heightForWidth(900))                                      # estreitou: volta a 2 colunas
    assert w.cols == 2 and len(w.tiles) == 5


def test_release_frames_by_type(win):
    """Álbum = caixa de CD, EP = digipak, single = cassete; outros tipos e artistas sem moldura."""
    from ytmusic_leve.models import release_kind
    from ytmusic_leve.ui.widgets import ReleaseFrame
    base = {"thumbnails": [{"url": "u", "width": 226, "height": 226}], "year": "2026"}
    alb = {**base, "title": "A", "browseId": "MPREa"}
    ep = {**base, "title": "E", "browseId": "MPREe", "type": "EP"}
    sg = {**base, "title": "S", "browseId": "MPREs", "type": "Single"}
    pl = {**base, "title": "P", "browseId": "VLPLx", "resultType": "playlist"}
    assert [release_kind(x) for x in (alb, ep, sg, pl)] == ["album", "ep", "single", None]
    page = win.page
    kinds = [c.release.kind if c.release else None for c in (page.card_for(x) for x in (alb, ep, sg, pl))]
    assert kinds == ["album", "ep", "single", None]
    for k in ("album", "ep", "single"):
        pm = ReleaseFrame.pixmap(k, 160, 1.0)
        assert not pm.isNull() and ReleaseFrame.pixmap(k, 160, 1.0) is pm       # desenhada uma vez, reaproveitada


def test_live_station_card_is_wide_and_opens_video(win):
    """Estação ao vivo que o YouTube mostra em 16:9: card retangular, e o clique abre o Tocando agora no modo Vídeo."""
    from ytmusic_leve.models import has_own_video, make_track
    st = {"title": "Station", "videoId": "st1", "isLive": True, "wide": True,
          "artists": [{"name": "X", "id": "UCx"}], "thumbnails": [{"url": "u", "width": 800, "height": 450}]}
    c = win.page.card_for(st)
    assert c.img.width() > c.img.height() and c.live_band is not None
    assert has_own_video(make_track(st))                                     # ao vivo também tem vídeo
    played = []
    win.play_item = played.append
    c.clicked.emit()
    assert played and win.ctl.video_mode and win.now_playing_visible()
    sq = win.page.card_for({**st, "wide": False})
    assert sq.img.width() == sq.img.height()                                 # sem o 16:9 do YouTube: quadrado


def test_two_columns_switch_and_never_clip(qtbot):
    """Seção de músicas do Início em 2 colunas; janela estreita vira uma coluna; altura nunca corta a última linha."""
    from ytmusic_leve.ui.pages import TwoColumns
    from PySide6.QtWidgets import QBoxLayout, QWidget
    a, b = QWidget(), QWidget()
    a.setFixedHeight(340)
    b.setFixedHeight(340)
    tc = TwoColumns(a, b)
    qtbot.addWidget(tc)
    tc.resize(1100, 340)
    tc.show()
    assert tc.box.direction() == QBoxLayout.Direction.LeftToRight and tc.height() == 340
    tc.resize(600, tc.height())
    assert tc.box.direction() == QBoxLayout.Direction.TopToBottom and tc.height() == 680


def test_card_kind_label_and_track_count(win, qtbot):
    """Subtítulo começa com o tipo colorido (sem repetir "Single"); álbum ganha a pílula "♪ N"."""
    from ytmusic_leve.models import kind_label
    from ytmusic_leve.ui.widgets import TrackCountPill
    th = {"thumbnails": [{"url": "u", "width": 226, "height": 226}]}
    sg = {**th, "title": "S", "browseId": "MPREs1", "type": "Single", "year": "2026"}
    pl = {**th, "title": "P", "browseId": "VLPL1", "resultType": "playlist"}
    ar = {**th, "title": "A", "browseId": "UC1", "resultType": "artist", "subscribers": "1 mil"}
    assert [kind_label(x) for x in (sg, pl, ar)] == ["Single", "Playlist", "Artista"]
    TrackCountPill._cache["MPREs1"] = 3
    c = win.page.card_for(sg)
    sub = c.findChild(__import__("PySide6.QtWidgets").QtWidgets.QLabel, "cardsub")
    assert "Single" in sub.text() and sub.text().count("Single") == 1 and "2026" in sub.text()
    assert c.count_pill is not None and c.count_pill.n == 3


def test_continue_listening_shows_only_started_episodes_with_bar(win):
    """Continuar ouvindo: só episódios começados (progresso do YouTube), card largo com barra e "6 min restantes"."""
    from ytmusic_leve.ui.widgets import Card
    base = {"videoType": "MUSIC_VIDEO_TYPE_PODCAST_EPISODE", "duration": "1 h 10 min",
            "thumbnails": [{"url": "u", "width": 800, "height": 450}]}
    started = {**base, "title": "E1", "videoId": "e1", "progress": 90, "progressText": "6 min restantes"}
    fresh = {**base, "title": "E2", "videoId": "e2", "progress": 0, "progressText": "1 h 10 min"}
    page = win.page
    assert page._started(started) and not page._started(fresh)
    c = page.card_for(started)
    assert isinstance(c, Card) and c.progress is not None and c.progress.percent == 90
    assert c.img.width() > c.img.height()
    assert win.ctl.ep_progress.get("e1") == int(70 * 60 * 1000 * 0.9)          # o play retoma de onde parei


def test_video_cards_are_16_9_and_songs_stay_square(win):
    """Vídeo (miniatura 16:9) vira card retangular; música (capa quadrada) continua quadrada."""
    video = {"title": "Roça Em Mim", "videoId": "v1", "views": "1 mi", "wide": True,
             "artists": [{"name": "X", "id": "UCx"}], "thumbnails": [{"url": "u", "width": 800, "height": 450}]}
    song = {"title": "Faixa", "videoId": "s1", "artists": [{"name": "X", "id": "UCx"}],
            "thumbnails": [{"url": "u", "width": 226, "height": 226}]}
    v, s = win.page.card_for(video), win.page.card_for(song)
    assert v.img.width() > v.img.height() and abs(v.img.width() / v.img.height() - 16 / 9) < 0.05
    assert s.img.width() == s.img.height()
