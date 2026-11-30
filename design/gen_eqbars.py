"""6 versões do efeito de barras de áudio SUTIL no fundo da tela cheia (1600x900), capa desfocada ligada."""
import json, math, random
from pathlib import Path

OUT = Path(__file__).parent / "eqbars"
D = json.load(open(Path(__file__).with_name("data_fs.json"), encoding="utf-8"))
IMG = D["img"].replace("w120-h120", "w900-h900")
W, H = 1600, 900
random.seed(7)
N = 72
LV = [max(0.08, min(1, 0.5 + 0.5 * math.sin(i * .55) * math.sin(i * .21 + 1) + random.uniform(-.25, .25))) for i in range(N)]


def bars(h_frac, alpha, width=.5, glow=True, mirror=False, color="246,239,227", fade=False):
    """barras ancoradas embaixo (ou espelhadas no centro) em SVG."""
    rh = H * h_frac
    slot = (W - 80) / N
    bw = slot * width
    out = []
    for i, v in enumerate(LV):
        bh = max(3, rh * v)
        x = 40 + i * slot + (slot - bw) / 2
        y = (H - bh) if not mirror else (H * .5 - bh / 2)
        fill = f'url(#fade)' if fade else f'rgba({color},{alpha})'
        if glow:
            out.append(f'<rect x="{x-bw}" y="{y-bw}" width="{bw*3}" height="{bh+bw*2}" rx="{bw*1.5}" fill="rgba({color},{alpha*.18})"/>')
        out.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="{bw/2}" fill="{fill}"/>')
    return "".join(out)


def svg(inner, defs=""):
    return f'<svg class="eq" width="{W}" height="{H}"><defs>{defs}</defs>{inner}</svg>'


def v1():  # barras finas e baixinhas na borda
    return svg(bars(.07, .10, .35, glow=False))


def v2():  # onda suave preenchida, degradê que some para cima
    pts = [(40 + i * (W - 80) / (N - 1), H - 8 - H * .12 * v) for i, v in enumerate(LV)]
    d = f"M40,{H} " + " ".join(f"L{x:.1f},{y:.1f}" for x, y in pts) + f" L{W-40},{H} Z"
    defs = '<linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgba(246,239,227,.10)"/><stop offset="1" stop-color="rgba(246,239,227,0)"/></linearGradient>'
    return svg(f'<path d="{d}" fill="url(#g)"/>', defs)


def v3():  # aurora: manchas de luz da cor da capa respirando embaixo, sem barras
    return '<div class="aurora"></div>'


def v4():  # barras que somem para cima (degradê), cor da capa
    defs = '<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgba(255,196,120,0)"/><stop offset="1" stop-color="rgba(255,196,120,.16)"/></linearGradient>'
    return svg(bars(.22, .16, .5, glow=False, fade=True), defs)


def v5():  # fileira de pontos que sobem
    out = []
    slot = (W - 80) / N
    for i, v in enumerate(LV):
        x = 40 + i * slot + slot / 2
        for k in range(int(v * 7) + 1):
            y = H - 18 - k * 14
            out.append(f'<circle cx="{x}" cy="{y}" r="2.2" fill="rgba(246,239,227,{.12 - k*.012:.3f})"/>')
    return svg("".join(out))


def v6():  # linha central espelhada, finíssima, atrás de tudo
    return svg(bars(.10, .07, .22, glow=False, mirror=True))


CSS = f"""*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{W}px;height:{H}px;overflow:hidden}}
body{{position:relative;color:#F6EFE3;font:16px/1.4 'Segoe UI',sans-serif;background:#120d08}}
.bg{{position:absolute;inset:-60px;background:url({IMG}) center/cover;filter:blur(70px) saturate(1.3);opacity:.55}}
.shade{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(26,21,14,.25),rgba(26,21,14,.8))}}
.eq{{position:absolute;left:0;top:0}}
.aurora{{position:absolute;left:0;right:0;bottom:0;height:300px;background:
 radial-gradient(ellipse 380px 120px at 22% 100%,rgba(255,170,90,.16),transparent),
 radial-gradient(ellipse 460px 150px at 55% 105%,rgba(240,207,156,.13),transparent),
 radial-gradient(ellipse 340px 110px at 85% 100%,rgba(255,120,120,.10),transparent)}}
.tag{{position:absolute;left:20px;top:16px;background:#F0CF9C;color:#2C2315;font:800 14px sans-serif;padding:5px 12px;border-radius:12px;z-index:9}}
.cine{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;gap:80px;padding:0 100px 60px}}
.cov{{width:520px;height:520px;border-radius:16px;filter:blur(7px);box-shadow:0 30px 80px rgba(0,0,0,.5)}}
.info{{width:480px}}.kick{{font:800 12px sans-serif;letter-spacing:2px;color:#F0CF9C}}
h1{{font-size:46px;margin-top:12px;line-height:1.15}}p{{color:#D9D2C5;margin-top:6px}}
.bar{{height:4px;border-radius:2px;background:rgba(255,255,255,.2);margin-top:40px;position:relative}}.bar i{{position:absolute;inset:0 auto 0 0;width:30%;background:#F0CF9C;border-radius:2px}}
.ctl{{display:flex;gap:22px;align-items:center;margin-top:30px;font-size:26px}}.play{{width:64px;height:64px;border-radius:50%;background:#F6EFE3;color:#1A150E;display:grid;place-items:center}}
"""
NAMES = {1: "Fio de barras baixinhas", 2: "Onda suave que some", 3: "Aurora de luz (sem barras)",
         4: "Barras com degradê da cor da capa", 5: "Pontos que sobem", 6: "Linha central espelhada"}


def page(n, eq):
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>'
            f'<div class="bg"></div><div class="shade"></div>{eq}<span class="tag">{n} · {NAMES[n]}</span>'
            f'<div class="cine"><img class="cov" src="{IMG}"><div class="info"><span class="kick">TOCANDO AGORA</span>'
            f'<h1>{D["title"]}</h1><p>Official HIGE DANdism · {D.get("album") or "ミックスナッツEP"}</p>'
            f'<div class="bar"><i></i></div><div class="ctl"><span>⏮</span><span class="play">⏸</span><span>⏭</span></div></div></div>'
            f'</body></html>')


for n, fn in enumerate((v1, v2, v3, v4, v5, v6), 1):
    (OUT / f"{n}.html").write_text(page(n, fn()), encoding="utf-8")
print("ok")
