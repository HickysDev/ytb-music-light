"""Letra em karaokê: relógio, ajuste fino, painel, barra do player e tela cheia."""
import time

from tests.ui.test_side_and_nowplaying import play_song
from tests.ui.test_ui import win  # noqa: F401
from tests.ui.test_ui_auth import awin  # noqa: F401
from ytmusic_leve.lyrics import parse_lrc

LRC = "[00:01.00]primeira linha\n[00:05.00]segunda linha\n[00:09.00]\n[00:12.00]terceira"


def fresh(w):
    """Preferências de letra zeradas (os testes compartilham o arquivo de preferências)."""
    for k in ("bar/lyrics", "np/fs_lyrics"):
        w._prefs.remove(k)
    w.bar.b_lyr.setChecked(False)
    w.now_playing.fs.b_lyr.setChecked(False) if getattr(w, "now_playing", None) is not None else None


def give(w, text=LRC):
    """Letra sincronizada chegando para a faixa atual (como o painel faz)."""
    ly = parse_lrc(text)
    w.panel._show_lyrics({"lyrics": text, "lrc": True, "source": "LRCLIB", "hasTimestamps": True})
    return w.panel.current_lyrics() or ly


def at(w, ms, playing=False):
    w.ctl.state = "playing" if playing else "paused"
    w.lyrics_sync.on_pos(ms)


def test_sync_line_fraction_and_guess(awin, monkeypatch):
    play_song(awin)
    give(awin)
    s = awin.lyrics_sync
    at(awin, 3000)
    assert s.line() == (0, 1.0)                             # só tempo de linha: a linha inteira já acesa
    at(awin, 4500, playing=True)
    s._t = time.monotonic() - 1.0                           # 1 s sem aviso do player: estima, tocando
    i, f = s.line()
    assert i == 1 and f == 1.0                              # (4,5 s + 1 s estimado = 5,5 s: já na 2ª linha)
    s._t = time.monotonic() - 9                             # muito tempo sem aviso: não estima além de 1,5 s
    assert s.now() == 4500 + 1500


def test_offset_saved_per_track_and_seek(awin):
    t = play_song(awin)
    give(awin)
    s = awin.lyrics_sync
    s.shift(500)
    assert awin._prefs.value(f"lyrics/offset/{t.video_id}") in (500, "500")
    at(awin, 4600)
    assert s.line()[0] == 1                                 # +0,5 s: a 2ª linha (5 s) já vale em 4,6 s
    assert awin.panel.lyr_off.text() == "+0,5 s"
    seeks = []
    awin.ctl.seek = seeks.append
    s.seek_line(2)
    assert seeks == [9000 - 500]                            # clique numa linha: pula para ela (com o ajuste)
    s.shift(-500)
    assert awin._prefs.value(f"lyrics/offset/{t.video_id}") is None


def test_panel_karaoke_view(awin):
    play_song(awin)
    awin.panel.show()
    awin.panel.tabs.setCurrentIndex(1)
    give(awin)
    v = awin.panel.lyr_view
    assert v.count() == 4 and awin.panel.lyr_src.text() == "Sincronizada por linha · LRCLIB"
    assert awin.panel.lyr_plus.isVisibleTo(awin.panel)
    at(awin, 6000)
    v._motion_tick()
    assert v.active == 1
    v.grab()                                                # desenha sem erro (linha acendendo)


def test_bar_shows_current_line_instead_of_artist(awin):
    play_song(awin)
    bar = awin.bar
    bar.b_lyr.setChecked(True)
    give(awin)
    at(awin, 500)                                           # antes da 1ª linha: artista
    bar._refresh_lyric()
    assert bar.artist.isVisibleTo(bar) and not bar.lyric.isVisibleTo(bar)
    at(awin, 2000)
    bar._refresh_lyric()
    assert bar.lyric.isVisibleTo(bar) and not bar.artist.isVisibleTo(bar)
    assert bar.lyric.current()[0] == "primeira linha"
    at(awin, 10_000)                                        # trecho sem letra: volta o artista
    bar._refresh_lyric()
    assert bar.artist.isVisibleTo(bar)
    bar.b_lyr.setChecked(False)                             # desligado: nunca troca
    at(awin, 2000)
    bar._refresh_lyric()
    assert bar.artist.isVisibleTo(bar) and awin._prefs.value("bar/lyrics") in (False, "false")


def test_fullscreen_lyric_strip(awin):
    play_song(awin)
    awin.toggle_now_playing()
    fresh(awin)
    awin.set_np_fullscreen(True)
    fs = awin.now_playing.fs
    assert not fs.b_lyr.isChecked() and not fs.lyric.isVisibleTo(fs)   # padrão: desligada (liga só ao clicar)
    fs.b_lyr.click()
    assert fs.b_lyr.isChecked() and awin.lyrics_sync.synced            # ligou: a letra da faixa é buscada na hora
    assert fs.lyric.isVisibleTo(fs)
    give(awin)
    assert fs.lyric.isVisibleTo(fs)
    at(awin, 500)
    assert fs.lyric.current() == ("", 0.0, "primeira linha")       # antes de começar: mostra o que vem
    at(awin, 6000)
    text, frac, nxt = fs.lyric.current()
    assert text == "segunda linha" and frac == 1.0
    fs.b_lyr.setChecked(False)
    assert not fs.lyric.isVisibleTo(fs)
    fs.b_lyr.setChecked(True)
    awin.panel.on_track(awin.ctl.current)                            # troca de faixa: some até a nova letra
    assert not fs.lyric.isVisibleTo(fs)
    awin.set_np_fullscreen(False)


def test_fullscreen_opened_after_lyrics_arrived(awin):
    """Letra carregada antes de abrir a tela cheia: a faixa aparece já na abertura, e o play mostra o estado real."""
    play_song(awin)
    give(awin)
    awin.toggle_now_playing()
    awin.set_np_fullscreen(True)
    fs = awin.now_playing.fs
    assert fs.lyric.isVisibleTo(fs)
    assert fs.b_play.playing == (awin.ctl.state in ("playing", "loading"))
    awin.set_np_fullscreen(False)


def test_fullscreen_takes_known_duration(awin):
    """Tela cheia aberta depois de o player avisar a duração (fila restaurada, faixa sem duração): barra certa."""
    t = play_song(awin)
    t.duration = None
    awin.ctl.duration_changed.emit(200_000)
    awin.ctl._last_pos = 33_000                             # (como o player faz ao avisar a posição)
    awin.toggle_now_playing()
    awin.set_np_fullscreen(True)
    fs = awin.now_playing.fs
    assert fs.slider.maximum() == 200_000 and fs.slider.value() == 33_000 and fs.t_dur.text() == "3:20"
    awin.set_np_fullscreen(False)


def test_fullscreen_whole_phrase_wraps_without_ellipsis(awin):
    """Tela cheia: frase inteira (quebra em linhas, sem "…") e acesa de uma vez — só o tempo das frases."""
    long = "I feel the beat in my veins, and I can not stop it now no matter what"
    play_song(awin)
    give(awin, f"[00:01.00]<00:01.00>{long}\n[00:09.00]próxima")
    awin.toggle_now_playing()
    awin.set_np_fullscreen(True)
    ln = awin.now_playing.fs.lyric
    ln.resize(560, ln.height())                             # (largura da coluna na tela cheia)
    assert not ln.follow and ln.wrap
    lay = ln._clamp(long, ln.font_, ln.WRAP_CUR)
    full = "".join(lay.text())
    assert lay.lineCount() >= 2 and full == long and "…" not in full
    at(awin, 1100)
    ln.grab()                                                # desenha sem erro
    awin.set_np_fullscreen(False)


def test_lyrics_buttons_start_off_and_load_nothing_until_clicked(awin):
    """Letra desligada por padrão (barra e tela cheia): nada é buscado e nada aparece até clicar no microfone."""
    play_song(awin)
    assert not awin.bar.b_lyr.isChecked() and not awin.bar.lyric.isVisibleTo(awin.bar)
    assert awin.bar.artist.isVisibleTo(awin.bar) and not awin.lyrics_wanted()
    asked = []
    awin.panel.ensure_lyrics = lambda: asked.append(1)
    awin.want_lyrics()
    assert asked == []                                       # desligada: não busca a letra
    awin.bar.b_lyr.click()
    assert awin.bar.b_lyr.isChecked() and asked == [1]       # ligou: busca a letra da faixa


def test_fullscreen_lyric_change_slides_old_out_and_new_in(awin, monkeypatch):
    """Troca de frase na tela cheia: a antiga sai (sobe e some) e a nova entra de baixo; ao fim fica só a nova."""
    import time

    from ytmusic_leve.ui import motion
    monkeypatch.setattr(motion, "enabled", lambda: True)   # (nos testes as animações vêm desligadas)
    play_song(awin)
    give(awin)
    awin.toggle_now_playing()
    awin.set_np_fullscreen(True)
    ln = awin.now_playing.fs.lyric
    assert ln.wrap and ln.SLIDE_PX > 0
    ease, old = ln._slide_state("primeira")
    assert old is None and ease == 1.0                      # 1ª frase: aparece sem animar
    ease, old = ln._slide_state("segunda")                  # trocou
    assert old == "primeira" and 0.0 <= ease < 1.0
    ln._t0 = time.monotonic() - 1.0                         # passou o tempo da animação
    ease, old = ln._slide_state("segunda")
    assert old is None and ease == 1.0
    ln._kick()                                              # letra nova (outra faixa): reinicia sem animar
    assert ln._last_text is None and ln._old_text is None
    ln.grab()
    awin.set_np_fullscreen(False)
