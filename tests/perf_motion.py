"""Mede o custo real das animações com a janela VISÍVEL (o smoke roda oculto e não serve para isso).
Uso: python tests/perf_motion.py <pasta_saida>   (a janela aparece por ~40 s, volume 0)"""
import os
import sys
import tempfile
import time
from pathlib import Path

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "shots").resolve()
OUT.mkdir(parents=True, exist_ok=True)
os.environ["YTML_DATA_DIR"] = tempfile.mkdtemp(prefix="ytml-perf-")
os.environ.setdefault("YTML_INSTANCE", "-perf")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import faulthandler  # noqa: E402

import psutil  # noqa: E402

faulthandler.enable(open(str(OUT / "fault-perf.txt"), "w"))
from PySide6.QtCore import QTimer  # noqa: E402

from ytmusic_leve.app import App, setup_logging  # noqa: E402
from ytmusic_leve.ui import motion  # noqa: E402

PROG = OUT / "ANDAMENTO-perf.txt"
PROG.write_text("", encoding="utf-8")


def say(m):
    with PROG.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%H:%M:%S')} {m}\n")


setup_logging()
app = App(sys.argv[:1])
app.claim_single_instance()
app.build()
w, ctl = app.win, app.ctl
w.resize(1360, 860)
w.show()
w.hide()
w.showNormal()  # 2ª exibição, explícita: ignora o "oculto/minimizado" herdado do processo pai
w.raise_()
w.activateWindow()
motion.set_mode("on")
ctl.set_volume(0)
say(f"animações: {motion.enabled()}  janela visível: {w.isVisible()}")
proc = psutil.Process()
ncpu = psutil.cpu_count()


def cpu_window(label, secs, then):
    proc.cpu_percent(None)

    def end():
        v = proc.cpu_percent(None) / ncpu
        say(f"CPU {label}: {v:.2f}% da máquina ({v * ncpu:.1f}% de um núcleo)")
        then()
    QTimer.singleShot(secs * 1000, end)


def step_play():
    w.navigate("album", "MPREb_pnVvyDhXXd0")
    QTimer.singleShot(6000, lambda: ([b for b in w.page.findChildren(__import__("PySide6.QtWidgets").QtWidgets.QPushButton)
                                      if b.toolTip() == "Tocar"][0].click(), say("tocar clicado"),
                                     QTimer.singleShot(900, measure_loading)))


def measure_loading():
    say(f"loader ativo: {w.bar.b_play.loading}  ticker: {motion.ticker().active}")
    cpu_window("carregando (spinners)", 3, wait_playing)


def wait_playing():
    if ctl.state != "playing":
        QTimer.singleShot(500, wait_playing)
        return
    say("tocando")
    QTimer.singleShot(1500, measure_repaint)


def measure_repaint():
    root = w.centralWidget()
    t0 = time.perf_counter()
    for _ in range(20):
        root.repaint()
    ms = (time.perf_counter() - t0) * 1000 / 20
    say(f"repaint da janela inteira (1 quadro da transição de cor): {ms:.1f} ms")
    from ytmusic_leve.ui.theme import Palette, theme
    lag = {"last": time.perf_counter(), "max": 0.0}
    ping = QTimer(interval=10)

    def tick():
        now = time.perf_counter()
        lag["max"] = max(lag["max"], now - lag["last"])
        lag["last"] = now
    ping.timeout.connect(tick)
    ping.start()
    theme().set_palette(Palette(accent="#99CCFF", bg="#102030"))

    def report():
        ping.stop()
        say(f"transição de cor concluída: {theme().current.accent}; maior travada da interface: {lag['max'] * 1000:.0f} ms")
    QTimer.singleShot(700, report)
    say("esperando o pré-carregamento da próxima faixa terminar (yt-dlp roda neste processo)…")
    QTimer.singleShot(15000, lambda: cpu_window("tocando, visível, animações LIGADAS", 8, motion_off))


def motion_off():
    motion.set_mode("off")
    w.panel.queue_view.viewport().update()
    QTimer.singleShot(500, lambda: cpu_window("tocando, visível, animações DESLIGADAS", 8, motion_on_again))


def motion_on_again():
    motion.set_mode("on")
    w.panel.queue_view.viewport().update()
    QTimer.singleShot(300, minimize)


def minimize():
    w.showMinimized()
    QTimer.singleShot(500, lambda: cpu_window("tocando, janela minimizada", 8, finish))


def finish():
    say(f"ticker ativo minimizada: {motion.ticker().active}")
    say("FIM")
    app.quit()


QTimer.singleShot(1500, step_play)
app.qapp.exec()
