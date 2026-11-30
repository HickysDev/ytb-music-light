"""6 variações do estilo "objetos" (tipos 7), todas QUADRADAS — Álbum, EP e Single como objetos físicos diferentes.
Dados do Luan Pereira (os "EP" são singles reetiquetados só para o exemplo)."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "releases"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_releases.json"), encoding="utf-8"))
ALB = [dict(r, kind="Álbum") for r in D["albums"][:2]]
EPS = [dict(r, kind="EP") for r in D["singles"][6:8]]
SNG = [dict(r, kind="Single") for r in D["singles"][:2]]
ITEMS = ALB + EPS + SNG
FONT = '<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Space+Mono:wght@700&display=block" rel="stylesheet">'
S = 176  # lado de todos os objetos


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;")


def th(r):
    return r["thumbnails"][-1]["url"]


def card(obj, r):
    return (f'<div class="card"><div class="sq">{obj}</div><div class="t">{esc(r["title"])}</div>'
            f'<div class="s">{r["kind"]} • {r.get("year")}</div></div>')


def v1():  # caixa de CD (lombada + brilho) / digipak de papelão / caixinha de cassete (capa em cima, janela da fita embaixo)
    out = []
    for r in ITEMS:
        k = r["kind"]
        if k == "Álbum":
            o = f'<div class="jewel"><span class="spine"></span><img src="{th(r)}"><span class="glare"></span></div>'
        elif k == "EP":
            o = f'<div class="digi"><img src="{th(r)}"></div>'
        else:
            o = (f'<div class="ccase"><img src="{th(r)}"><div class="win"><i></i><span></span><i></i></div>'
                 f'<span class="glare"></span></div>')
        out.append(card(o, r))
    return out


def v2():  # vinil: LP (disco preto saindo pela direita, dentro do quadrado) / 10" colorido / compacto em envelope de papel com furo
    out = []
    for r in ITEMS:
        k = r["kind"]
        if k == "Álbum":
            o = f'<div class="vin"><span class="rec lp"></span><img class="vc" src="{th(r)}"></div>'
        elif k == "EP":
            o = f'<div class="vin"><span class="rec ten"></span><img class="vc ep" src="{th(r)}"></div>'
        else:
            o = (f'<div class="env"><img src="{th(r)}"><span class="hole"><img src="{th(r)}"></span>'
                 f'<span class="sev">7"</span></div>')
        out.append(card(o, r))
    return out


def v3():  # CD (disco brilhante atrás) / MiniDisc (casco com obturador) / disquete 3,5" (etiqueta = capa)
    out = []
    for r in ITEMS:
        k = r["kind"]
        if k == "Álbum":
            o = f'<div class="cdw"><span class="cdd"></span><img src="{th(r)}"></div>'
        elif k == "EP":
            o = (f'<div class="md"><div class="mdl"><img src="{th(r)}"></div><span class="shut"></span>'
                 f'<span class="mdt">MD · EP</span></div>')
        else:
            o = (f'<div class="fd"><span class="fsh"><i></i></span><div class="flab"><img src="{th(r)}"></div>'
                 f'<span class="fhd">HD</span></div>')
        out.append(card(o, r))
    return out


def v4():  # espessura: álbum = caixa grossa (box), EP = caixa fina, single = folha de papel (sem volume)
    out = []
    for r in ITEMS:
        d = {"Álbum": 16, "EP": 7, "Single": 0}[r["kind"]]
        side = (f'<span class="bx-r" style="width:{d}px;background-image:url({th(r)})"></span>'
                f'<span class="bx-b" style="height:{d}px;background-image:url({th(r)})"></span>') if d else ""
        o = (f'<div class="box" style="--d:{d}px">{side}<img src="{th(r)}" style="width:{S - d}px;height:{S - d}px">'
             f'{"<span class=paper></span>" if not d else ""}</div>')
        out.append(card(o, r))
    return out


def v5():  # obi japonês: faixa de papel na lateral com o tipo (álbum = faixa larga, EP = estreita, single = adesivo redondo)
    out = []
    for r in ITEMS:
        k = r["kind"]
        if k == "Álbum":
            extra = f'<span class="obi"><b>ÁLBUM</b><i>{r.get("year")}</i></span>'
        elif k == "EP":
            extra = '<span class="obi slim"><b>EP</b></span>'
        else:
            extra = '<span class="sticker">SINGLE</span>'
        out.append(card(f'<div class="cov">{extra and ""}<img src="{th(r)}">{extra}</div>', r))
    return out


def v6():  # material: álbum = plástico brilhante, EP = papelão fosco (textura), single = papel com a ponta dobrada
    out = []
    for r in ITEMS:
        k = r["kind"]
        if k == "Álbum":
            o = f'<div class="mat gloss"><img src="{th(r)}"><span class="g2"></span></div>'
        elif k == "EP":
            o = f'<div class="mat matte"><img src="{th(r)}"><span class="grain"></span></div>'
        else:
            o = f'<div class="mat dog"><img src="{th(r)}"><span class="fold"></span></div>'
        out.append(card(o, r))
    return out


CSS = f"""*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:linear-gradient(160deg,#2a2d3a,#1c1e28 50%,#13141b);color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;width:1400px;height:330px;overflow:hidden}}
.tag{{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px;z-index:9}}
.sec{{padding:60px 28px 0}}.row{{display:flex;gap:22px}}
.card{{width:{S}px}}.sq{{position:relative;width:{S}px;height:{S}px}}
.t{{font-weight:700;margin-top:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}.s{{color:#C8BFB0;font-size:13px}}
img{{display:block;object-fit:cover}}
.glare{{position:absolute;inset:0;pointer-events:none;background:linear-gradient(125deg,rgba(255,255,255,.28),transparent 32%,transparent 68%,rgba(255,255,255,.1))}}
/* 1 */
.jewel{{position:absolute;inset:0;background:#0b0b0b;padding:5px 5px 5px 17px;border-radius:3px;box-shadow:0 10px 22px rgba(0,0,0,.55),inset 0 0 0 1px rgba(255,255,255,.28)}}
.jewel img{{width:100%;height:100%}}.spine{{position:absolute;left:0;top:0;bottom:0;width:13px;background:repeating-linear-gradient(#2c2c2c 0 3px,#1a1a1a 3px 6px);border-right:1px solid rgba(255,255,255,.25)}}
.digi{{position:absolute;inset:0;background:#c9b48a;padding:9px;border-radius:2px;box-shadow:0 10px 22px rgba(0,0,0,.5);
background-image:repeating-linear-gradient(45deg,rgba(0,0,0,.04) 0 2px,transparent 2px 4px)}}.digi img{{width:100%;height:100%;filter:saturate(.85)}}
.ccase{{position:absolute;inset:0;background:#15151a;border-radius:4px;padding:6px;box-shadow:0 10px 22px rgba(0,0,0,.5),inset 0 0 0 1px rgba(255,255,255,.22)}}
.ccase img{{width:100%;height:118px;border-radius:2px}}.win{{display:flex;align-items:center;justify-content:space-between;height:40px;margin-top:6px;padding:0 22px;
background:linear-gradient(#3a3a42,#2a2a30);border-radius:3px}}.win i{{width:24px;height:24px;border-radius:50%;border:6px solid #e5e5e5;background:#111}}
.win span{{flex:1;height:10px;margin:0 8px;background:#121214;border-radius:2px}}
/* 2 */
.vin{{position:absolute;inset:0}}.vc{{position:absolute;left:0;top:0;width:150px;height:{S}px;box-shadow:6px 0 14px rgba(0,0,0,.55)}}.vc.ep{{width:150px}}
.rec{{position:absolute;top:8px;right:0;width:160px;height:160px;border-radius:50%}}
.rec.lp{{background:repeating-radial-gradient(circle,#141414 0 2px,#202020 2px 3px)}}.rec.lp::after,.rec.ten::after{{content:"";position:absolute;inset:34%;border-radius:50%;background:#F0CF9C}}
.rec.ten{{background:repeating-radial-gradient(circle,#2a8f80 0 2px,#3fb3a2 2px 3px);top:20px;width:136px;height:136px}}.rec.ten::after{{background:#F6EFE3}}
.env{{position:absolute;inset:0;background:#e9e1d2;border-radius:2px;box-shadow:0 10px 22px rgba(0,0,0,.5)}}.env>img{{width:100%;height:100%;opacity:.0}}
.hole{{position:absolute;left:50%;top:50%;width:96px;height:96px;margin:-48px 0 0 -48px;border-radius:50%;overflow:hidden;box-shadow:inset 0 2px 8px rgba(0,0,0,.4),0 0 0 3px #d8cfbe}}
.hole img{{width:100%;height:100%}}.sev{{position:absolute;right:10px;top:8px;font:700 14px 'Space Mono',monospace;color:#b74a6b}}
/* 3 */
.cdw{{position:absolute;inset:0}}.cdd{{position:absolute;right:-2px;top:6px;width:164px;height:164px;border-radius:50%;
background:conic-gradient(from 20deg,#e8e8e8,#a6d8ff,#f6c8e8,#e8e8e8,#c8f0d8,#e8e8e8);box-shadow:inset 0 0 0 60px rgba(255,255,255,.18)}}
.cdd::after{{content:"";position:absolute;inset:44%;border-radius:50%;background:#1c1e28}}.cdw img{{position:relative;width:150px;height:{S}px;box-shadow:6px 0 14px rgba(0,0,0,.5)}}
.md{{position:absolute;inset:0;background:linear-gradient(145deg,#4a6f86,#2c4a5c);border-radius:8px 8px 8px 22px;padding:10px;box-shadow:0 10px 22px rgba(0,0,0,.5)}}
.mdl{{width:100%;height:110px;border-radius:4px;overflow:hidden}}.mdl img{{width:100%;height:100%}}
.shut{{position:absolute;left:10px;right:44px;bottom:12px;height:34px;background:linear-gradient(#d9dde0,#9aa3a8);border-radius:3px}}
.mdt{{position:absolute;right:10px;bottom:20px;font:700 11px 'Space Mono',monospace;color:#cfe3ef}}
.fd{{position:absolute;inset:0;background:#1d1f25;border-radius:4px 14px 4px 4px;box-shadow:0 10px 22px rgba(0,0,0,.5)}}
.fsh{{position:absolute;left:40px;top:0;width:96px;height:52px;background:linear-gradient(#cfd4d8,#8e979c);border-radius:0 0 3px 3px}}
.fsh i{{position:absolute;left:58px;top:8px;width:18px;height:34px;background:#1d1f25;border-radius:2px}}
.flab{{position:absolute;left:14px;right:14px;bottom:10px;height:100px;background:#f2f0ea;padding:5px;border-radius:2px}}.flab img{{width:100%;height:100%}}
.fhd{{position:absolute;right:8px;top:62px;font:700 10px 'Space Mono',monospace;color:#9aa}}
/* 4 */
.box{{position:absolute;inset:0}}.box img{{position:relative;box-shadow:0 10px 22px rgba(0,0,0,.45)}}
.bx-r{{position:absolute;right:0;top:calc(var(--d) / 2);height:calc({S}px - var(--d));background-size:cover;filter:brightness(.4);transform:skewY(45deg);transform-origin:left}}
.bx-b{{position:absolute;left:calc(var(--d) / 2);bottom:0;width:calc({S}px - var(--d));background-size:cover;filter:brightness(.3);transform:skewX(45deg);transform-origin:top}}
.paper{{position:absolute;inset:0;box-shadow:inset 0 0 0 1px rgba(255,255,255,.35);background:linear-gradient(transparent 60%,rgba(255,255,255,.08))}}
.box img{{z-index:1}}
/* 5 */
.cov{{position:absolute;inset:0;border-radius:4px;overflow:hidden;box-shadow:0 10px 22px rgba(0,0,0,.45)}}.cov img{{width:100%;height:100%}}
.obi{{position:absolute;left:12px;top:0;bottom:0;width:34px;background:#F0CF9C;color:#2C2315;display:flex;flex-direction:column;align-items:center;
justify-content:space-between;padding:8px 0;box-shadow:2px 0 8px rgba(0,0,0,.35)}}.obi b{{writing-mode:vertical-rl;font:800 13px Manrope;letter-spacing:3px}}
.obi i{{font:800 9px Manrope;font-style:normal;writing-mode:vertical-rl}}.obi.slim{{width:22px;background:#7FD8C8;justify-content:center}}.obi.slim b{{font-size:11px}}
.sticker{{position:absolute;right:10px;top:10px;width:58px;height:58px;border-radius:50%;background:#F29BB8;color:#2a1820;display:grid;place-items:center;
font:800 10px Manrope;letter-spacing:.5px;transform:rotate(-14deg);box-shadow:0 4px 10px rgba(0,0,0,.35)}}
/* 6 */
.mat{{position:absolute;inset:0;border-radius:3px;overflow:hidden;box-shadow:0 10px 22px rgba(0,0,0,.5)}}.mat img{{width:100%;height:100%}}
.gloss{{box-shadow:0 10px 22px rgba(0,0,0,.5),inset 0 0 0 1px rgba(255,255,255,.35)}}
.g2{{position:absolute;inset:0;background:linear-gradient(130deg,rgba(255,255,255,.45),rgba(255,255,255,.05) 30%,transparent 55%,rgba(255,255,255,.12) 80%,transparent)}}
.matte img{{filter:saturate(.75) contrast(.92)}}.grain{{position:absolute;inset:0;background:repeating-linear-gradient(0deg,rgba(201,180,138,.10) 0 1px,transparent 1px 3px),
repeating-linear-gradient(90deg,rgba(0,0,0,.06) 0 1px,transparent 1px 3px);mix-blend-mode:overlay}}
.dog{{clip-path:polygon(0 0,100% 0,100% 78%,78% 100%,0 100%)}}.fold{{position:absolute;right:0;bottom:0;width:22%;height:22%;
background:linear-gradient(315deg,transparent 50%,#e9e1d2 50%,#cfc6b6);box-shadow:-3px -3px 6px rgba(0,0,0,.35)}}
"""


def page(v, items):
    names = {1: "Caixa de CD · digipak · caixinha de cassete", 2: "Vinil: LP · 10\" colorido · compacto no envelope",
             3: "CD · MiniDisc · disquete", 4: "Espessura: caixa grossa · caixa fina · papel",
             5: "Faixa obi (álbum larga · EP estreita · adesivo no single)", 6: "Material: brilho · papelão fosco · papel dobrado"}
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{CSS}</style></head><body>'
            f'<span class="tag">{v} · {names[v]}</span><div class="sec"><div class="row">{"".join(items)}</div></div></body></html>')


if __name__ == "__main__":
    for v, fn in ((1, v1), (2, v2), (3, v3), (4, v4), (5, v5), (6, v6)):
        (OUT / f"obj-{v}.html").write_text(page(v, fn()), encoding="utf-8")
    print("ok")
