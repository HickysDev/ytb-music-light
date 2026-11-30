"""Logo do app: cabeça (círculo escuro) com o triângulo de play, arco de fone de ouvido por cima e duas conchas.
Desenhado em vetor (QPainter) e exportado em assets/: logo.png (1024), logo-NNN.png e app.ico (16–256).
Nos tamanhos pequenos o arco e as conchas engrossam um pouco, para não sumirem."""
import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402

app = QGuiApplication([])
from ytmusic_leve.ui.logo import render  # noqa: E402
OUT = Path(__file__).resolve().parents[1] / "assets"


def png_bytes(img: QImage) -> bytes:
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


def write_ico(path: Path, sizes):
    imgs = [(sz, png_bytes(render(sz))) for sz in sizes]
    head = struct.pack("<HHH", 0, 1, len(imgs))
    off = 6 + 16 * len(imgs)
    ents, blobs = b"", b""
    for sz, data in imgs:
        ents += struct.pack("<BBBBHHII", sz % 256, sz % 256, 0, 0, 1, 32, len(data), off + len(blobs))
        blobs += data
    path.write_bytes(head + ents + blobs)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    render(1024).save(str(OUT / "logo.png"))
    for sz in (16, 24, 32, 48, 64, 128, 256):
        render(sz).save(str(OUT / f"logo-{sz}.png"))
    write_ico(OUT / "app.ico", (16, 24, 32, 48, 64, 128, 256))
    # folha de conferência: fundo claro, escuro e xadrez, em vários tamanhos
    sheet = QImage(900, 330, QImage.Format.Format_ARGB32)
    p = QPainter(sheet)
    p.fillRect(0, 0, 450, 330, QColor("#FFFFFF"))
    p.fillRect(450, 0, 450, 330, QColor("#16110D"))
    x = 20
    for sz in (256, 128, 64, 32, 16):
        for off in (0, 450):
            p.drawImage(off + (x if off == 0 else x), 20, render(sz))
        x += sz + 18 if sz > 32 else sz + 12
    p.end()
    sheet.save(str(OUT.parent / "design" / "logo-conferencia.png"))
    print("ok")
