"""Redesenho "Capa viva": tema dinâmico, Configurações como página, fila com grupos, telas novas."""
import os
import winreg

import pytest

os.environ["YTML_NO_IMAGES"] = "1"

from PySide6.QtGui import QColor, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from tests.ui.test_ui import fx, lists, win  # noqa: E402,F401
from ytmusic_leve.models import Track  # noqa: E402
from ytmusic_leve.ui.theme import DEFAULT, Palette, palette_from_pixmap, theme  # noqa: E402


@pytest.fixture(autouse=True)
def reset_theme():
    theme().current = DEFAULT
    yield
    theme().current = DEFAULT


# ---------------------------------------------------------------- tema
def test_palette_from_solid_pixmap(qapp):
    pm = QPixmap(40, 40)
    pm.fill(QColor("#3366CC"))  # azul
    p = palette_from_pixmap(pm)
    acc = QColor(p.accent)
    assert acc.blue() > acc.red() and QColor(p.bg).lightness() < 60
    assert palette_from_pixmap(QPixmap()) == DEFAULT


def test_theme_emits_only_on_noticeable_change(qapp):
    seen = []
    theme().changed.connect(seen.append)
    try:
        assert not theme().set_palette(Palette(accent="#F1CF9C"))  # quase igual
        assert theme().set_palette(Palette(accent="#99CCFF"))
        assert len(seen) == 1
    finally:
        theme().changed.disconnect(seen.append)


def test_no_global_restyle_and_page_restyled_once(win, qtbot, monkeypatch):
    from PySide6.QtWidgets import QLabel
    calls = []
    monkeypatch.setattr(QApplication, "setStyleSheet", lambda self, s: calls.append(s))
    win.navigate("explore")
    old_page = win.page
    muted = QLabel("x")
    muted.setObjectName("muted")
    old_page.lay.addWidget(muted)
    page_calls = []
    orig = type(win.page).setStyleSheet
    monkeypatch.setattr(type(win.page), "setStyleSheet", lambda self, s: (page_calls.append(self), orig(self, s)))
    for c in ("#99CCFF", "#FF9999", "#99FF99", "#CC99FF"):  # pula faixas rápido
        theme().set_palette(Palette(accent=c))
    qtbot.wait(400)
    win._restyler.flush()
    assert calls == []                          # nenhuma folha global
    assert page_calls == []                     # a página inteira não é repolida (custava 0,6–0,9 s)
    assert "#cc99ff" in muted.styleSheet().lower()   # só quem usa o destaque recebe a cor nova
    win.navigate("home")                        # página nova já nasce com o destaque atual
    assert "#cc99ff" in win.page.styleSheet().lower()


# ---------------------------------------------------------------- configurações
def test_settings_page_applies_and_reverts(win):
    applied = []
    ok = {"value": True}
    win.setting_applier = lambda k, v: (applied.append((k, v)), ok["value"])[1]
    win.settings_state = lambda: {"quality": "high", "normalize": True, "crossfade": 0, "notify": False, "startup": "off"}
    win.navigate("settings")
    page = win.page
    c = page.controls
    c["quality"].buttons["low"].click()
    c["normalize"].click()
    c["notify"].click()
    assert ("quality", "low") in applied and ("normalize", False) in applied and ("notify", True) in applied
    ok["value"] = False
    c["startup"].click()                        # registro falhou: o interruptor volta
    assert ("startup", True) in applied and not c["startup"].isChecked()
    c["crossfade"].setValue(5)
    c["crossfade"].sliderReleased.emit()
    assert ("crossfade", 5) in applied
    page.show_section("Sobre")
    assert page.pages.currentIndex() == page._index["Sobre"]
    assert win.nav_buttons["settings"].isChecked()


def test_app_apply_setting_startup_uses_test_key(qapp, tmp_path):
    from PySide6.QtCore import QSettings
    from tests.conftest import FakeApi, FakeBackend, FakeResolver
    from ytmusic_leve import startup
    from ytmusic_leve.app import App
    from ytmusic_leve.player import PlayerController
    key = r"Software\ytmusic-leve-test\Run2"
    app = App.__new__(App)
    app.settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    app.ctl = PlayerController(FakeApi(), FakeResolver(), FakeBackend())
    app.run_key = key
    try:
        assert app.apply_setting("startup", True) and startup.state(key) == "on"
        assert app.settings_state()["startup"] == "on"
        assert app.apply_setting("startup", False) and startup.state(key) == "off"
        assert app.apply_setting("normalize", False) and not app.ctl.normalize
        assert app.apply_setting("crossfade", 4) and app.ctl.crossfade_secs == 4
        assert not app.apply_setting("desconhecida", 1)
    finally:
        for k in (key, r"Software\ytmusic-leve-test"):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, k)
            except OSError:
                pass


# ---------------------------------------------------------------- fila com grupos e origem
def tr(n):
    return [Track(f"v{i}", f"T{i}", duration=200) for i in range(n)]


def test_queue_headers_multiple_sequences_and_origin(win):
    ctl, panel = win.ctl, win.panel
    ctl.play_tracks(tr(6), 0, origin="Álbum · Teste")
    q = ctl.queue
    ctl.add([Track("u1", "U1")])
    q.entries.insert(3, type(q.entries[0])(Track("u2", "U2"), user=True))  # user, contexto, user, contexto
    ctl.queue_changed.emit()
    heads = {i: panel._header_for(i) for i in range(len(q.entries))}
    assert heads[1] == "Adicionadas por você" and heads[2] == "A seguir"
    assert heads[3] == "Adicionadas por você" and heads[4] == "A seguir" and heads[0] is None
    assert "Álbum · Teste" in panel.origin_lbl.text()
    view = panel.queue_view
    h_head = view.sizeHintForIndex(view.model_.index(1)).height()
    h_plain = view.sizeHintForIndex(view.model_.index(5)).height()
    assert h_head > h_plain
    ctl.jump(4)                                  # depois de pular, os cabeçalhos são recalculados
    assert panel._header_for(1) is None and view.sizeHintForIndex(view.model_.index(1)).height() == h_plain


# ---------------------------------------------------------------- telas
def test_rank_list_numbering_and_play_offset(win):
    from ytmusic_leve.ui.pages import RankList
    win.navigate("explore")
    rl = win.page.findChildren(RankList)[0]
    left, right = rl.columns
    assert right.model_.start == len(left.tracks)
    right.play.emit(1)
    assert win.ctl.queue.index == len(left.tracks) + 1
    assert [e.track.video_id for e in win.ctl.queue.entries] == [t.video_id for t in rl.tracks]


def test_search_top_card_and_no_duplicate_songs(win):
    win.navigate("search", "coldplay")
    page = win.page
    assert hasattr(page, "top_card")
    texts = [b.text() for b in page.top_card.findChildren(QPushButton)]
    assert "Rádio" in texts and "Aleatório" in texts
    ids = [t.video_id for tl in lists(page) for t in tl.tracks]
    assert len(ids) == len(set(ids))            # as 4 do lado do destaque não se repetem


def test_search_top_card_is_clickable_and_has_menu(win):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    win.navigate("search", "coldplay")
    card = win.page.top_card
    opened = []
    win.open_item = lambda item: opened.append(item)
    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(8, 8))
    assert len(opened) == 1                                   # o cartão inteiro abre o item
    assert any(b.toolTip() == "Mais opções" for b in card.findChildren(QPushButton))
    n = len(opened)
    next(b for b in card.findChildren(QPushButton) if b.text() == "Rádio").click()
    assert len(opened) == n                                   # o botão não dispara o clique do cartão


def test_search_top_card_track(win):
    def top_track(q, filter=None, limit=20):
        res = fx("search_all")
        song = next(r for r in res if r.get("resultType") == "song")
        return [dict(song, category="Top result")] + [r for r in res if r is not song]
    win.api.search = top_track
    win.navigate("search", "x")
    texts = [b.text() for b in win.page.top_card.findChildren(QPushButton) if b.text()]
    assert texts == ["Tocar"]


def test_artist_banner_and_about(win):
    from ytmusic_leve.ui.pages import Banner
    win.navigate("artist", "UCx")
    from PySide6.QtWidgets import QLabel
    assert len(win.page.findChildren(Banner)) == 1
    h2 = [lb.text() for lb in win.page.findChildren(QLabel) if lb.objectName() == "h2"]
    assert "Sobre" in h2 and "Top músicas" in h2
    buttons = [b.toolTip() for b in win.page.banner.findChildren(QPushButton)]
    assert "Aleatório" in buttons and "Rádio" in buttons


def test_podcast_continue_card_and_states(win):
    win.navigate("podcast", "MPSPx")
    page = win.page
    assert not hasattr(page, "continue_card")
    eps = lists(page)[0].tracks
    ctl = win.ctl
    ctl.ep_progress = {eps[1].video_id: 20_000}         # < 30 s: sem cartão
    win.navigate("podcast", "MPSPx")
    assert not hasattr(win.page, "continue_card")
    ctl.ep_progress = {eps[1].video_id: 600_000}
    ctl.ep_done = {eps[2].video_id: 1}
    win.navigate("podcast", "MPSPx")
    page = win.page
    assert hasattr(page, "continue_card")
    st = page._ep_state
    tl = lists(page)[0]
    assert st(tl.tracks[1])[0] == "progress" and st(tl.tracks[2]) == ("done", "Ouvido", 1.0)
    b = [x for x in page.continue_card.findChildren(QPushButton) if x.text().startswith("Continuar de")][0]
    b.click()
    assert ctl.current.track.video_id == eps[1].video_id


def test_now_playing_starts_with_panel_closed_and_restores(win):
    assert win.panel.isVisible()
    win.toggle_now_playing()
    assert not win.panel.isVisible() and not win.bar.b_panel.isChecked()   # começa fechado
    win.navigate("explore")                     # sair por navegação devolve o estado de antes
    assert win.panel.isVisible() and win.bar.b_panel.isChecked()
    win.toggle_panel()                          # painel fechado pelo usuário
    win.toggle_now_playing()
    win.toggle_panel()                          # abrir o painel com a tela aberta não fecha a tela…
    assert win.now_playing_visible() and win.panel.isVisible()
    win.toggle_now_playing()
    assert win.panel.isVisible()                # …e a escolha vale depois dela
    win.toggle_panel()
    vis = win.panel.isVisible()
    win.navigate("home")                        # navegar com a tela fechada não mexe no painel
    assert win.panel.isVisible() == vis


def test_greeting_updates_with_account_name(win):
    from ytmusic_leve.ui.pages import greeting
    assert win.page.title.text() == greeting(None)
    win.on_account_name("Hickys")
    assert win.page.title.text() == greeting("Hickys")
    win.on_account_name(None)
    assert win.page.title.text() == greeting(None)
    assert greeting("X", 8).startswith("Bom dia") and greeting("X", 15).startswith("Boa tarde")
    assert greeting("X", 22).startswith("Boa noite")


def test_mini_square_keeps_contract(win):
    win.navigate("album", "MPREx")
    lists(win.page)[0].play.emit(1)
    win.toggle_mini()
    m = win.mini
    assert m.width() == m.height() == 260
    assert m.title.toolTip() == win.ctl.current.track.title
    m.b_next.click()
    assert win.ctl.queue.index == 2
    m.close()
    assert win.isVisible() and not m.isVisible()


def test_add_preloads_new_next_and_mini_gets_accent(win):
    from ytmusic_leve.ui.theme import Palette
    ctl = win.ctl
    ctl.play_tracks(tr(3), 0)
    ctl.resolver.ok("v0"); ctl.backend.sim_start()
    ctl.resolver.preloads.clear()
    ctl.add([Track("u", "U")])
    assert ctl.resolver.preloads and ctl.resolver.preloads[-1][0] == "u"
    theme().set_palette(Palette(accent="#99CCFF", bg="#102030"))
    win.toggle_mini()
    assert "#99ccff" in win.mini.styleSheet().lower()
    win.toggle_mini()


def test_theme_resets_without_cover(win):
    from ytmusic_leve.ui.theme import Palette
    theme().set_palette(Palette(accent="#99CCFF", bg="#102030"))
    win._update_theme_from_cover(type("E", (), {"track": Track("n", "N")})())
    assert theme().current == DEFAULT


def test_continue_card_uses_most_recent(win):
    win.navigate("podcast", "MPSPx")
    eps = lists(win.page)[0].tracks
    win.ctl.ep_progress = {eps[1].video_id: 600_000, eps[3].video_id: 700_000}
    win.navigate("podcast", "MPSPx")
    title = [lb.text() for lb in win.page.continue_card.findChildren(type(win.toast_lbl))]
    assert eps[3].title in title


def test_restored_position_shows_on_seek_bar(win):
    """Reiniciar o app: a posição salva chega antes da duração e a barra tem de ficar no lugar certo."""
    from ytmusic_leve.models import Track
    t = Track("ep1", "Ep", duration=3960)
    win.ctl.restore({"queue": [t.to_dict()], "index": 0, "pos": 1603000})
    assert win.bar.slider.maximum() == 3960000 and win.bar.slider.value() == 1603000
    assert win.bar.t_pos.text() == "26:43"
