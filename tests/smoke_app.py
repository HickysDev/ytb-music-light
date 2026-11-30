"""Smoke do app real: abre a janela, percorre as telas, tira prints, toca (volume 0) e mede RAM.
Uso: python tests/smoke_app.py <pasta_saida>
Grava o andamento em <pasta_saida>/ANDAMENTO-smoke.txt."""
import os
import sys
import tempfile
import time
from pathlib import Path

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "shots").resolve()
OUT.mkdir(parents=True, exist_ok=True)
os.environ["YTML_DATA_DIR"] = tempfile.mkdtemp(prefix="ytml-smoke-")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psutil  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402

from ytmusic_leve.app import App, setup_logging  # noqa: E402

PROG = OUT / "ANDAMENTO-smoke.txt"
PROG.write_text("", encoding="utf-8")
results = []


def say(msg):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    with PROG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


def rss_mb():
    p = psutil.Process()
    own = p.memory_info().rss
    kids = sum(c.memory_info().rss for c in p.children(recursive=True) if c.is_running())
    return own / 1e6, kids / 1e6


setup_logging()
app = App(sys.argv[:1])
assert app.claim_single_instance(), "já existe uma instância aberta"
app.build()
app.win.resize(1360, 860)
app.win.show()
app.ctl.set_volume(0)
w, ctl = app.win, app.ctl

steps = []


def step(name, fn, wait_ms):
    steps.append((name, fn, wait_ms))


def shot(name):
    def f():
        w.grab().save(str(OUT / f"{name}.png"))
        say(f"   print: {name}.png")
    return f


def check(desc, cond):
    ok = bool(cond())
    results.append((desc, ok))
    say(f"   {'OK  ' if ok else 'FALHA'} {desc}")


def page_cards():
    from ytmusic_leve.ui.widgets import Card, TrackList
    return len(w.page.findChildren(Card)) + len([t for t in w.page.findChildren(TrackList) if t.tracks])


step("Início", lambda: say(f"   RAM ociosa: {sum(rss_mb()):.0f} MB"), 9000)
step("print início", lambda: (check("Início com conteúdo", lambda: page_cards() > 3), shot("01-inicio")()), 100)
step("Explorar", lambda: w.navigate("explore"), 9000)
step("print explorar", lambda: (check("Explorar com conteúdo", lambda: page_cards() > 10), shot("02-explorar")()), 100)
step("Busca", lambda: (w.search.setText("coldplay"), w.search.returnPressed.emit()), 8000)
step("print busca", lambda: (check("Busca com resultados", lambda: page_cards() > 3), shot("03-busca")()), 100)
step("Busca: álbuns", lambda: w.navigate("search", "coldplay", filter="albums", replace=True), 7000)
step("print busca álbuns", lambda: (check("Filtro álbuns com resultados", lambda: page_cards() > 3),
                                    shot("04-busca-albuns")()), 100)
step("Artista", lambda: w.navigate("artist", "UCIaFw5VBEK8qaW6nRpx_qnw"), 9000)
step("print artista", lambda: (check("Página do artista", lambda: page_cards() > 3), shot("05-artista")()), 100)
step("Álbum", lambda: w.navigate("album", "MPREb_pnVvyDhXXd0"), 7000)
step("print álbum", lambda: (check("Página do álbum", lambda: page_cards() >= 1), shot("06-album")()), 100)
def loading_shot():
    import PySide6.QtWidgets as QW
    [b for b in w.page.findChildren(QW.QPushButton) if b.toolTip() == "Tocar"][0].click()
    from PySide6.QtCore import QTimer as _T
    _T.singleShot(700, lambda: (shot("17-carregando")(), check("Loader no play enquanto resolve",
                                                               lambda: w.bar.b_play.loading)))


step("Loader do play", loading_shot, 20000)
step("checa tocando (loader)", lambda: check("Player tocando depois do loader", lambda: ctl.state == "playing"), 100)


def skeleton_shot():
    w.navigate("artist", "UCt8Ihy3hj9uHGXKTpO214AQ")
    from PySide6.QtCore import QTimer as _T
    from ytmusic_leve.ui.motion import SkeletonView
    _T.singleShot(400, lambda: (shot("18-skeleton")(), say(f"   skeleton visível: {bool(w.page.findChildren(SkeletonView))}")))


step("Skeleton", skeleton_shot, 8000)


def perf():
    import time as _t
    from ytmusic_leve.ui.theme import theme, Palette
    root = w.centralWidget()
    t0 = _t.perf_counter()
    for _ in range(20):
        root.repaint()
    ms = (_t.perf_counter() - t0) * 1000 / 20
    say(f"   repaint do fundo por quadro: {ms:.1f} ms")
    results.append((f"Repaint do fundo {ms:.1f} ms (< 12 ms)", ms < 12))
    pr = psutil.Process()
    pr.cpu_percent(None)
    _t.sleep(0)


step("Desempenho do fundo", perf, 100)


def cpu_measure(label, key):
    def start():
        psutil.Process().cpu_percent(None)
    def end():
        v = psutil.Process().cpu_percent(None) / psutil.cpu_count()
        say(f"   CPU {label}: {v:.1f}% (média da máquina)")
        results.append((f"CPU {label} {v:.1f}% (< {key}%)", v < key))
    return start, end


_cv = cpu_measure("tocando, janela visível", 3)
step("CPU visível (início)", lambda: (w.panel.show(), _cv[0]()), 6000)
step("CPU visível (fim)", _cv[1], 100)
_ch = cpu_measure("tocando, janela oculta", 1)
step("CPU oculta (início)", lambda: (w.hide(), _ch[0]()), 6000)
step("CPU oculta (fim)", lambda: (_ch[1](), w.show()), 1500)

step("Volta ao álbum (já tocando)", lambda: w.navigate("album", "MPREb_pnVvyDhXXd0"), 7000)
step("checa tocando", lambda: (check("Player tocando", lambda: ctl.state == "playing" and ctl.position > 1000),
                               shot("07-tocando-fila")()), 100)
step("Letra", lambda: w.panel.tabs.setCurrentIndex(1), 7000)
step("print letra", shot("08-letra"), 100)
step("Relacionados", lambda: w.panel.tabs.setCurrentIndex(2), 8000)
step("print relacionados", lambda: (check("Relacionados carregado", lambda: w.panel.rel_view is not None),
                                    shot("09-relacionados")()), 100)
step("Playlist", lambda: (w.panel.tabs.setCurrentIndex(0),
                          w.navigate("playlist", "RDCLAK5uy_kNueKS0Wo4zrtTFdYSa571cAP4a6z8GcA")), 9000)
step("print playlist", lambda: (check("Playlist com faixas", lambda: page_cards() >= 1), shot("10-playlist")()), 100)
step("Podcast", lambda: w.navigate("podcast", "MPSPPLB_vaUBxT31VNC7K6MiolTP-r2nWqzGNi"), 8000)
step("print podcast", lambda: (check("Podcast com episódios", lambda: page_cards() >= 1), shot("11-podcast")()), 100)
step("Próxima faixa", ctl.next, 6000)
step("checa próxima", lambda: check("Avançou e voltou a tocar", lambda: ctl.state == "playing" and ctl.queue.index == 1), 100)
step("Humores", lambda: w.navigate("moods"), 7000)
step("print humores", shot("12-humores"), 100)
step("RAM tocando + 10 páginas", lambda: None, 15000)


def mem():
    from ytmusic_leve import images
    own, kids = rss_mb()
    fi = psutil.Process().memory_full_info()
    priv = fi.private / 1e6
    uss = fi.uss / 1e6
    say(f"   RAM working set: app {own:.0f} MB + subprocessos {kids:.0f} MB = {own + kids:.0f} MB"
        f" (cache de imagens {images.loader()._bytes / 1e6:.0f} MB)")
    say(f"   RAM privada (como no Gerenciador de Tarefas): {priv:.0f} MB; exclusiva (USS): {uss:.0f} MB")
    results.append((f"RAM privada {priv + kids:.0f} MB (< 200 MB)", priv + kids < 200))


step("medir RAM", mem, 100)

# ---- recursos da fase 4 (paridade com Spotify/YTM/Deezer/Amazon)
from ytmusic_leve.ui.widgets import FilterBar  # noqa: E402

step("Álbum com filtro", lambda: w.navigate("album", "MPREb_pnVvyDhXXd0"), 7000)
step("filtra", lambda: w.page.findChildren(FilterBar)[0].edit.setText("love"), 600)
step("print filtro", lambda: (check("Filtro reduziu a lista", lambda: 0 < len(w.page.findChildren(FilterBar)[0].tl.tracks)
                                     < len(w.page.findChildren(FilterBar)[0].master)), shot("13-filtro")()), 100)
step("Timer 15 min", lambda: ctl.set_sleep_minutes(15), 1200)
step("checa timer", lambda: check("Timer aparece na barra", lambda: w.bar.b_sleep.text().startswith("14:")
                                  or w.bar.b_sleep.text() == "15:00"), 100)
step("Tocando agora", w.toggle_now_playing, 6000)
step("print tocando agora", lambda: (check("Tela Tocando agora aberta", w.now_playing_visible), shot("14-tocando-agora")()), 100)
step("fecha tocando agora", w.toggle_now_playing, 500)
step("cancela timer", ctl.cancel_sleep, 300)


def mini_shot():
    w.toggle_mini()
    from PySide6.QtCore import QTimer as _T
    _T.singleShot(1500, lambda: (w.mini.grab().save(str(OUT / "15-miniplayer.png")), say("   print: 15-miniplayer.png"),
                                 check("Miniplayer visível e janela escondida", lambda: w.mini.isVisible() and not w.isVisible()),
                                 w.toggle_mini()))


step("Miniplayer", mini_shot, 3500)


step("Configurações", lambda: w.navigate("settings"), 1500)
step("print configurações", lambda: (check("Configurações abertas como página", lambda: w.page.route[0] == "settings"), shot("16-configuracoes")()), 100)


def do_crossfade():
    ctl.set_crossfade(3)
    say("   crossfade 3 s ligado; pulando para perto do fim da faixa")
    ctl.seek(max(0, w.backend_dur() - 7000) if hasattr(w, "backend_dur") else max(0, app.backend.dur() - 7000))


step("Espera preload", lambda: None, 8000)
step("Crossfade real", do_crossfade, 12000)
step("checa crossfade", lambda: check("Crossfade trocou de faixa e segue tocando",
                                      lambda: len(app.backend.players) == 2 and ctl.state == "playing"), 100)
step("RAM com crossfade", mem, 100)
step("Fechar janela (bandeja)", w.close, 1500)
step("checa bandeja", lambda: check("Fechar a janela mantém o áudio", lambda: not w.isVisible() and ctl.state == "playing"), 100)

idx = [0]


def run_next():
    i = idx[0]
    if i >= len(steps):
        ok = sum(1 for _, o in results if o)
        say(f"RESULTADO: {ok}/{len(results)} verificações OK")
        for d, o in results:
            if not o:
                say(f"   falhou: {d}")
        say("FIM")
        t0 = time.time()
        app.save()
        say(f"saindo… (salvar levou {time.time() - t0:.2f}s)")
        app.quit()
        return
    name, fn, wait = steps[i]
    if not name.startswith(("print", "checa", "medir")):
        say(f"[{i + 1}/{len(steps)}] {name}")
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        say(f"   ERRO em {name}: {e!r}")
        results.append((f"{name} sem exceção", False))
    idx[0] += 1
    QTimer.singleShot(wait, run_next)


say(f"Smoke do app real — prints em {OUT}")
QTimer.singleShot(500, run_next)
app.qapp.exec()
