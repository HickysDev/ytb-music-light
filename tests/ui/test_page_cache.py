"""Idas e vindas entre telas: voltar/abrir de novo uma página visitada não refaz a busca nem mostra o loader."""
from tests.ui.test_ui import cards, lists, win  # noqa: F401
from ytmusic_leve.ui.page_cache import PageCache


def calls(win, name, arg=None):
    return [c for c in win.api.calls if c[0] == name and (arg is None or c[1][:1] == (arg,))]


def test_revisiting_a_page_comes_from_cache_without_loader(win):
    win.navigate("artist", "UCx")
    assert len(calls(win, "artist")) == 1
    win.navigate("album", "MPREx")
    win.back()                                          # voltar ao artista
    assert len(calls(win, "artist")) == 1               # nada de novo na internet
    assert win.page._from_cache and win.page._cover is None   # montou na hora: sem capa/esqueleto de carregamento
    assert cards(win.page) or lists(win.page)
    win.forward()
    assert len(calls(win, "album", "MPREx")) == 1       # o álbum também veio do cache


def test_cache_expires_and_user_changes_invalidate(win):
    now = [1000.0]
    pc = PageCache(win.api, clock=lambda: now[0])
    win.page_cache = pc
    win.navigate("album", "MPREx")
    win.navigate("album", "MPREx")
    assert len(calls(win, "album", "MPREx")) == 1       # 2ª vez: cache
    now[0] += 10_000                                    # passou o prazo (TTL)
    win.navigate("album", "MPREx")
    assert len(calls(win, "album", "MPREx")) == 2
    win.api.mut_gen = 1                                 # o usuário salvou/inscreveu/editou algo
    win.navigate("album", "MPREx")
    assert len(calls(win, "album", "MPREx")) == 3
    win.navigate("playlist", "PLx")
    win.api.like_gen = 1                                # curtiu: listas com estado de curtida são refeitas
    win.navigate("playlist", "PLx")
    assert len(calls(win, "playlist")) == 2


def test_cached_data_is_a_copy_and_errors_are_not_cached(win):
    pc = PageCache(win.api)
    pc.put(("album", ("a",)), "album", {"tracks": [1, 2]})
    got = pc.get(("album", ("a",)), "album")
    got["tracks"].append(3)                             # a página mexeu nos dados
    assert pc.get(("album", ("a",)), "album") == {"tracks": [1, 2]}
    assert pc.get(("x", ()), "naoexiste") is None
    pc.put(("album", ("b",)), "album", None)            # resultado vazio/erro: nada guardado
    assert pc.get(("album", ("b",)), "album") is None
    win.page_cache = PageCache(win.api)
    win.api.album = lambda bid: (_ for _ in ()).throw(RuntimeError("fora do ar"))
    win.navigate("album", "MPREfalha")
    assert "Não foi possível carregar" in win.page.status.text()
    assert not win.page_cache.has((("album", ("MPREfalha",))), "album")   # erro não é guardado


def test_back_restores_scroll_and_f5_clears_cache(win, qtbot):
    win.navigate("album", "MPREx")
    win.page.body.setMinimumHeight(4000)                # (conteúdo comprido, rolável)
    win.page.verticalScrollBar().setValue(640)
    win.navigate("artist", "UCx")
    win.back()
    win.page.body.setMinimumHeight(4000)
    qtbot.waitUntil(lambda: win.page.verticalScrollBar().value() == 640, timeout=3000)   # voltou onde estava
    win.navigate("album", "MPREx")
    n = len(calls(win, "album", "MPREx"))
    win._refresh_all()                                  # F5: busca de novo (sem cache)
    assert len(calls(win, "album", "MPREx")) == n + 1


def test_nav_stats_count_visits_and_cache_hits(win, tmp_path):
    from ytmusic_leve.ui.page_cache import NavStats
    win.nav_stats = NavStats(tmp_path / "nav.json")
    win.navigate("album", "MPREx")
    win.navigate("album", "MPREx")
    d = win.nav_stats.data["album"]
    assert d["visitas"] == 2 and d["cache"] == 1
    win.nav_stats.save()
    assert NavStats(tmp_path / "nav.json").data["album"]["visitas"] == 2


def test_hovering_a_card_prefetches_its_page_into_cache(win, qtbot):
    """Mouse parado num cartão de artista/álbum/playlist/podcast: a página é buscada antes do clique."""
    win.navigate("explore")
    win.page_cache.clear()
    win.prefetch_page("album", "MPREhover")
    assert len(calls(win, "album", "MPREhover")) == 1 and win.page_cache.has(("album", ("MPREhover",)), "album")
    win.prefetch_page("album", "MPREhover")                 # já está no cache: não busca de novo
    assert len(calls(win, "album", "MPREhover")) == 1
    win.navigate("album", "MPREhover")                      # o clique abre na hora, sem loader
    assert win.page._from_cache and len(calls(win, "album", "MPREhover")) == 1
    win.prefetch_page("track", "x")                         # tipos sem página: ignorado
    win.prefetch_page("album", None)
    cards_ = [c for c in cards(win.page)]
    assert all(hasattr(c, "dwell") for c in cards_)
