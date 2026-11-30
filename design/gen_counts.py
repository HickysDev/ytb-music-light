"""6 jeitos de mostrar a quantidade de músicas nos cards de álbum/single (estilo caixa de CD / cassete) —
dados reais da Taylor Swift (quantidade e duração vindas de get_album)."""
import json
import re
from pathlib import Path

OUT = Path(__file__).parent / "counts"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_counts.json"), encoding="utf-8"))
ITEMS = [dict(r, kind="Álbum") for r in D["albums"][:3]] + [dict(r, kind="Single") for r in D["singles"][:3]]
FONT = '<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Space+Mono:wght@700&display=block" rel="stylesheet">'
S = 176


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;")


def th(r):
    return r["thumbnails"][-1]["url"]


def n(r):
    return int(r.get("trackCount") or 0)


def mus(r):
    return f'{n(r)} {"música" if n(r) == 1 else "músicas"}'


def short_dur(r):
    d = r.get("duration") or ""
    h = re.search(r"(\d+) hora", d)
    m = re.search(r"(\d+) minuto", d)
    mins = (int(h.group(1)) * 60 if h else 0) + (int(m.group(1)) if m else 0)
    return f"{mins} min" if mins else ""


def obj(r, extra="", spine=""):
    if r["kind"] == "Álbum":
        return (f'<div class="jewel"><span class="spine">{spine}</span><img src="{th(r)}"><span class="glare"></span>{extra}</div>')
    return (f'<div class="ccase"><img src="{th(r)}"><div class="win"><i></i><span>{spine}</span><i></i></div>'
            f'<span class="glare"></span>{extra}</div>')


def card(o, r, sub=None, cls=""):
    sub = sub if sub is not None else f'{r["kind"]} • {r.get("year")}'
    return (f'<div class="card {cls}"><div class="sq">{o}</div><div class="t">{esc(r["title"])}</div>'
            f'<div class="s">{sub}</div></div>')


def v1():  # pílula no canto da capa
    return [card(obj(r, f'<span class="pill">♪ {n(r)}</span>'), r) for r in ITEMS]


def v2():  # no subtítulo, junto do tipo e do ano
    return [card(obj(r), r, f'{r["kind"]} • {r.get("year")} • <b>{mus(r)}</b>') for r in ITEMS]


def v3():  # escrito no próprio objeto: lombada da caixa de CD / etiqueta da fita
    out = []
    for r in ITEMS:
        if r["kind"] == "Álbum":
            out.append(card(obj(r, spine=f'<em>{n(r)} FAIXAS</em>'), r))
        else:
            out.append(card(obj(r, spine=f'<em>{mus(r).upper()}</em>'), r))
    return out


def v4():  # ao passar o mouse: número grande sobre a capa (o 1º e o 4º aparecem com hover)
    out = []
    for i, r in enumerate(ITEMS):
        hov = f'<span class="big"><b>{n(r)}</b><i>{"música" if n(r) == 1 else "músicas"} · {short_dur(r)}</i></span>' if i in (0, 3) else ""
        out.append(card(obj(r, hov), r, cls="hot" if hov else ""))
    return out


def v5():  # tracinhos embaixo da capa: um por música (até 20, depois "+N")
    out = []
    for r in ITEMS:
        k = min(n(r), 20)
        ticks = "".join("<i></i>" for _ in range(k)) + (f'<em>+{n(r) - 20}</em>' if n(r) > 20 else "")
        out.append(card(obj(r), r, f'<span class="ticks">{ticks}</span><span class="tl">{r["kind"]} • {r.get("year")} • {n(r)}</span>'))
    return out


def v6():  # selo de duração como em vídeo: "16 · 55 min" no canto inferior da capa
    return [card(obj(r, f'<span class="dur">{n(r)} faixas · {short_dur(r)}</span>'), r) for r in ITEMS]


CSS = f"""*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:linear-gradient(160deg,#3a1d26,#26141b 50%,#150c10);color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;width:1400px;height:350px;overflow:hidden}}
.tag{{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px;z-index:9}}
.sec{{padding:60px 28px 0}}.row{{display:flex;gap:22px}}
.card{{width:{S}px;padding:0;border-radius:12px}}.card.hot{{background:rgba(255,255,255,.06);box-shadow:0 0 0 8px rgba(255,255,255,.06)}}
.sq{{position:relative;width:{S}px;height:{S}px}}
.t{{font-weight:700;margin-top:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}.s{{color:#C8BFB0;font-size:13px}}.s b{{color:#F6EFE3;font-weight:700}}
img{{display:block;object-fit:cover}}
.glare{{position:absolute;inset:0;pointer-events:none;background:linear-gradient(125deg,rgba(255,255,255,.28),transparent 32%,transparent 68%,rgba(255,255,255,.1))}}
.jewel{{position:absolute;inset:0;background:#0b0b0b;padding:5px 5px 5px 17px;border-radius:3px;box-shadow:0 10px 22px rgba(0,0,0,.55),inset 0 0 0 1px rgba(255,255,255,.28)}}
.jewel img{{width:100%;height:100%}}.spine{{position:absolute;left:0;top:0;bottom:0;width:13px;background:repeating-linear-gradient(#2c2c2c 0 3px,#1a1a1a 3px 6px);border-right:1px solid rgba(255,255,255,.25);display:flex;align-items:center;justify-content:center}}
.spine em{{writing-mode:vertical-rl;transform:rotate(180deg);font:800 8.5px Manrope;font-style:normal;letter-spacing:1px;color:#F0CF9C;background:#0b0b0b;padding:4px 1px}}
.ccase{{position:absolute;inset:0;background:#15151a;border-radius:4px;padding:6px;box-shadow:0 10px 22px rgba(0,0,0,.5),inset 0 0 0 1px rgba(255,255,255,.22)}}
.ccase img{{width:100%;height:118px;border-radius:2px}}.win{{display:flex;align-items:center;justify-content:space-between;height:40px;margin-top:6px;padding:0 18px;
background:linear-gradient(#3a3a42,#2a2a30);border-radius:3px}}.win i{{width:24px;height:24px;border-radius:50%;border:6px solid #e5e5e5;background:#111;flex:none}}
.win span{{flex:1;height:14px;margin:0 8px;background:#121214;border-radius:2px;display:flex;align-items:center;justify-content:center}}
.win span em{{font:700 8.5px 'Space Mono',monospace;font-style:normal;color:#F29BB8;white-space:nowrap}}
.pill{{position:absolute;right:8px;top:8px;background:rgba(14,11,8,.82);font:800 11.5px Manrope;padding:3px 9px;border-radius:10px;box-shadow:0 2px 6px rgba(0,0,0,.4)}}
.big{{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;background:rgba(10,8,6,.62);border-radius:3px}}
.big b{{font:800 46px Manrope;line-height:1}}.big i{{font-style:normal;font-size:12.5px;color:#D9D2C5;margin-top:4px}}
.ticks{{display:flex;gap:2px;margin:6px 0 4px;align-items:center}}.ticks i{{width:5px;height:10px;border-radius:2px;background:#F0CF9C}}
.ticks em{{font:800 10px Manrope;font-style:normal;color:#F0CF9C;margin-left:4px}}.tl{{display:block}}
.dur{{position:absolute;right:8px;bottom:8px;background:rgba(0,0,0,.8);font:700 11px Manrope;padding:2px 7px;border-radius:5px}}
.ccase .dur{{bottom:52px}}
"""


def page(v, items):
    names = {1: "Pílula ♪ no canto da capa", 2: "No subtítulo (tipo • ano • músicas)", 3: "Escrito no objeto (lombada / fita)",
             4: "Número grande ao passar o mouse", 5: "Tracinhos: um por música", 6: "Selo de duração (faixas · minutos)"}
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{CSS}</style></head><body>'
            f'<span class="tag">{v} · {names[v]}</span><div class="sec"><div class="row">{"".join(items)}</div></div></body></html>')


if __name__ == "__main__":
    for v, fn in ((1, v1), (2, v2), (3, v3), (4, v4), (5, v5), (6, v6)):
        (OUT / f"{v}.html").write_text(page(v, fn()), encoding="utf-8")
    print("ok")
