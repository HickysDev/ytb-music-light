"""6 jeitos de diferenciar música, playlist, podcast, artista e álbum nas fileiras do Início (itens reais)."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "kinds"
OUT.mkdir(exist_ok=True)
P = json.load(open(Path(__file__).with_name("data_kinds.json"), encoding="utf-8"))
ORDER = [("track", 0), ("playlist", 0), ("podcast", 0), ("artist", 0), ("album", 0), ("playlist", 1)]
ITEMS = [P[k][i] for k, i in ORDER if k in P and len(P[k]) > i]
FONT = '<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=block" rel="stylesheet">'
LBL = {"track": "Música", "playlist": "Playlist", "podcast": "Podcast", "artist": "Artista", "album": "Álbum"}
COL = {"track": "#F0CF9C", "playlist": "#8FB8FF", "podcast": "#B48CFF", "artist": "#7FD8C8", "album": "#F29BB8"}
ICO = {
    "track": '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
    "playlist": '<path d="M4 6h11M4 11h11M4 16h7"/><path d="M17 17V9l4-1"/><circle cx="15" cy="17" r="2"/>',
    "podcast": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
    "artist": '<circle cx="12" cy="8" r="4"/><path d="M4.5 21a7.5 7.5 0 0 1 15 0"/>',
    "album": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2.5"/>',
}


def ic(k, s=14, c="currentColor"):
    return (f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2.2" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICO[k]}</svg>')


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;")


def cover(it, extra="", shape=""):
    return f'<div class="cov {shape}"><img src="{it["thumb"]}">{extra}</div>'


def card(it, cov, sub=None):
    sub = esc(it["sub"]) if sub is None else sub
    return f'<div class="card">{cov}<div class="t">{esc(it["title"])}</div><div class="s">{sub}</div></div>'


def shape_of(k):
    return "circle" if k == "artist" else ""


def v1():  # selo com ícone + nome do tipo no canto da capa
    return [card(it, cover(it, f'<span class="badge">{ic(it["kind"], 12)} {LBL[it["kind"]]}</span>', shape_of(it["kind"])))
            for it in ITEMS]


def v2():  # tipo colorido no começo do subtítulo
    return [card(it, cover(it, shape=shape_of(it["kind"])),
                 f'<b style="color:{COL[it["kind"]]}">{LBL[it["kind"]]}</b> • {esc(it["sub"])}') for it in ITEMS]


def v3():  # formato da capa pelo tipo: música quadrada, playlist com pilha, podcast arredondado, artista círculo, álbum com disco
    out = []
    for it in ITEMS:
        k = it["kind"]
        if k == "playlist":
            c = (f'<div class="pile"><span class="ly l2" style="background-image:url({it["thumb"]})"></span>'
                 f'<span class="ly l1" style="background-image:url({it["thumb"]})"></span>{cover(it)}</div>')
        elif k == "album":
            c = f'<div class="disc-w"><span class="disc"></span>{cover(it)}</div>'
        else:
            c = cover(it, shape={"artist": "circle", "podcast": "round", "track": ""}[k])
        out.append(card(it, c))
    return out


def v4():  # faixa de cor fina no topo da capa + ícone no rodapé
    return [card(it, cover(it, f'<span class="topbar" style="background:{COL[it["kind"]]}"></span>', shape_of(it["kind"])),
                 f'<span class="ik" style="color:{COL[it["kind"]]}">{ic(it["kind"], 13)}</span> {esc(it["sub"])}') for it in ITEMS]


def v5():  # ícone grande e translúcido no canto inferior da capa (como marca-d'água)
    return [card(it, cover(it, f'<span class="wm">{ic(it["kind"], 34, "#fff")}</span>', shape_of(it["kind"]))) for it in ITEMS]


def v6():  # moldura própria: música sem moldura, playlist com borda dupla, podcast com faixa "EP." de episódio, artista com anel
    out = []
    for it in ITEMS:
        k = it["kind"]
        extra = {"track": "", "playlist": '<span class="dbl"></span>', "podcast": '<span class="onair">🎙 PODCAST</span>',
                 "artist": "", "album": '<span class="lbl">ÁLBUM</span>'}[k]
        cls = {"artist": "circle ring", "playlist": "", "podcast": "round"}.get(k, "")
        out.append(card(it, cover(it, extra, cls)))
    return out


CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{background:linear-gradient(160deg,#3a2c1c,#241a10 50%,#150f09);color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;width:1300px;height:340px;overflow:hidden}
.tag{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px;z-index:9}
.sec{padding:60px 28px 0}.row{display:flex;gap:22px}.card{width:176px}
.cov{position:relative;width:176px;height:176px;border-radius:8px;overflow:hidden;background:#000}.cov img{width:100%;height:100%;object-fit:cover;display:block}
.cov.circle{border-radius:50%}.cov.round{border-radius:26px}
.t{font-weight:700;margin-top:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.s{color:#C8BFB0;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.badge{position:absolute;left:8px;top:8px;display:flex;align-items:center;gap:5px;background:rgba(14,11,8,.82);font:800 11px Manrope;padding:3px 8px 3px 6px;border-radius:10px}
.circle .badge{left:50%;top:auto;bottom:10px;transform:translateX(-50%)}
.pile{position:relative;width:176px;height:176px}.pile .cov{position:absolute;left:0;bottom:0;width:164px;height:164px;box-shadow:0 6px 14px rgba(0,0,0,.5)}
.ly{position:absolute;width:164px;height:164px;border-radius:8px;background-size:cover;filter:brightness(.45)}.l1{left:6px;top:6px}.l2{left:12px;top:0;filter:brightness(.3)}
.disc-w{position:relative;width:176px;height:176px}.disc-w .cov{width:150px}.disc{position:absolute;right:0;top:8px;width:160px;height:160px;border-radius:50%;
background:repeating-radial-gradient(circle,#141414 0 2px,#202020 2px 3px)}.disc::after{content:"";position:absolute;inset:36%;border-radius:50%;background:#F29BB8}
.topbar{position:absolute;left:0;right:0;top:0;height:5px}.ik{vertical-align:-2px}
.wm{position:absolute;right:10px;bottom:8px;opacity:.85;filter:drop-shadow(0 2px 6px rgba(0,0,0,.7))}.circle .wm{right:50%;transform:translateX(50%)}
.dbl{position:absolute;inset:6px;border:2px solid rgba(255,255,255,.75);border-radius:5px;box-shadow:0 0 0 4px rgba(0,0,0,.25)}
.onair{position:absolute;left:0;right:0;bottom:0;padding:5px 10px;background:#B48CFF;color:#1d1430;font:800 11px Manrope;letter-spacing:.6px}
.ring{box-shadow:0 0 0 3px #7FD8C8}.lbl{position:absolute;right:0;top:12px;background:#F29BB8;color:#2a1820;font:800 10px Manrope;padding:3px 8px;border-radius:6px 0 0 6px}
"""


def page(v, items):
    names = {1: "Selo com ícone + tipo na capa", 2: "Tipo colorido no subtítulo", 3: "Formato da capa pelo tipo",
             4: "Faixa de cor + ícone", 5: "Ícone de marca-d'água", 6: "Moldura própria por tipo"}
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{CSS}</style></head><body>'
            f'<span class="tag">{v} · {names[v]}</span><div class="sec"><div class="row">{"".join(items)}</div></div></body></html>')


if __name__ == "__main__":
    for v, fn in ((1, v1), (2, v2), (3, v3), (4, v4), (5, v5), (6, v6)):
        (OUT / f"{v}.html").write_text(page(v, fn()), encoding="utf-8")
    print("ok")
