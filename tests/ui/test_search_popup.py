"""Caixa de sugestões da busca (estilo Spotify): sugestões, artistas e álbuns, músicas, teclado e recentes."""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from tests.ui.test_ui import win  # noqa: F401


def typed(w, q):
    w.search.setFocus()
    w.search.setText(q)
    w._on_search_edited(q)
    w._suggest()                       # (síncrono nos testes: sugestões e resultados já chegaram)
    return w.search_popup


def key(w, k):
    w.eventFilter(w.search, QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))


def test_popup_shows_suggestions_chips_and_songs(win):
    pop = typed(win, "coldplay")
    assert pop.isVisible() and pop.mode == "query"
    acts = [it.action for it in pop.items]
    sugg = [a for a in acts if a[0] == "search"]
    assert sugg[0] == ("search", "coldplay") and len(sugg) <= 5
    opens = [a[1] for a in acts if a[0] == "open"]
    assert ("artist", "UCIaFw5VBEK8qaW6nRpx_qnw") in opens       # "Melhor resultado" sem browseId: id do canal
    assert any(k == "album" for k, _ in opens) and len(opens) <= 3
    plays = [a[1] for a in acts if a[0] == "play"]
    assert 1 <= len(plays) <= 3 and plays[0].video_id
    assert not any(a.get("name", "").startswith("Tocou") for a in plays[0].artists)   # contagem não vira artista
    assert acts[-1] == ("search", "coldplay")                    # "Ver todos os resultados"


def test_keyboard_navigation_and_enter(win):
    pop = typed(win, "coldplay")
    key(win, Qt.Key.Key_Down)
    key(win, Qt.Key.Key_Down)
    assert pop.sel == 1 and pop.items[1].selected
    key(win, Qt.Key.Key_Up)
    assert pop.sel == 0
    key(win, Qt.Key.Key_Return)                                  # 1ª sugestão: busca completa
    assert win.page.route[0] == "search" and not pop.isVisible()
    assert win.search_history()[0] == "coldplay"


def test_chip_opens_artist_and_song_plays(win):
    pop = typed(win, "coldplay")
    chip = next(it for it in pop.items if it.action[0] == "open" and it.action[1][0] == "artist")
    pop.activate(chip)
    assert win.page.route[0] == "artist" and not pop.isVisible()
    pop = typed(win, "coldplay")
    song = next(it for it in pop.items if it.action[0] == "play")
    pop.activate(song)
    assert win.ctl.current is not None and win.ctl.current.track.video_id == song.action[1].video_id


def test_stale_answer_is_dropped_and_esc_closes(win):
    pop = typed(win, "coldplay")
    win.search.setText("cold")                                   # digitou de novo: resposta de "coldplay" não vale
    gen = win._sugg_gen
    pop.show_query("cold")                                       # nada chegou para "cold": mantém, sem piscar
    assert pop.isVisible() and win._sugg_gen == gen
    win._escape()
    assert not pop.isVisible()


def test_recent_remove_one(win):
    win.clear_search_history()
    for q in ("a1", "b2", "c3"):
        win._remember_search(q)
    win.search.clear()
    win.show_search_history()
    pop = win.search_popup
    assert [it.action for it in pop.items[:3]] == [("search", "c3"), ("search", "b2"), ("search", "a1")]
    win.forget_search("b2")
    QApplication.processEvents()
    assert win.search_history() == ["c3", "a1"]
    assert [it.action for it in pop.items[:2]] == [("search", "c3"), ("search", "a1")]


def test_rows_visible_when_popup_was_already_open(win):
    """Recentes abertas e depois digitar: as linhas novas aparecem (antes nasciam escondidas e a caixa encolhia)."""
    win._remember_search("x")
    win.search.setFocus()
    win.search.clear()
    win.show_search_history()
    pop = typed(win, "coldplay")
    assert all(not it.isHidden() for it in pop.items) and pop.height() > 300
