"""6 organizações da Biblioteca (dados reais da conta, só leitura), na moldura C."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

L = json.load(open(Path(__file__).with_name("data_library.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "library"
OUT.mkdir(exist_ok=True)
e, ic = H.e, H.ic
PL = L["playlists"]
SPECIAL = {"LM", "SE", "RDPN"}  # curtidas, mais tarde, novos episódios
MINE = [p for p in PL if p["owned"]]
SAVED = [p for p in PL if not p["owned"] and p["id"] not in SPECIAL]
TABS = ["Playlists", "Músicas", "Curtidas", "Álbuns", "Artistas", "Inscrições", "Podcasts", "Episódios salvos", "Histórico"]


def owner(p):
    if p["id"] == "LM":
        return f'Playlist automática · {L["liked_count"]} músicas'
    return "Playlist · Hickys" if p["owned"] else "Playlist · YouTube Music"


def card(p, cls="card", circ=False, sub=None):
    return (f'<figure class="{cls}{" circ" if circ else ""}"><img src="{e(p["img"])}"><figcaption><b>{e(p["title"])}</b>'
            f'<span>{e(sub if sub is not None else owner(p))}</span></figcaption></figure>')


def chips(active="Playlists"):
    return '<div class="chips">' + "".join(f'<a class="{"on" if t == active else ""}">{t}</a>' for t in TABS) + "</div>"


def newbtn():
    return '<button class="cta sm">+ Nova playlist</button>'


def layout(n):
    if n == 1:
        return f'<h1>Biblioteca</h1>{chips()}<div class="ltb">{newbtn()}</div><div class="grid">{"".join(card(p, "card g") for p in PL[:10])}</div>'
    if n == 2:
        items = [(p["img"], p["title"], owner(p), False) for p in PL[:6]] + \
                [(a["img"], a["title"], "Artista", True) for a in L["artists"][:3]] + \
                [(a["img"], a["title"], a["sub"], False) for a in L["albums"][:2]]
        rows = "".join(f'<li class="lr"><img class="{"r" if c else ""}" src="{e(i)}"><div><b>{e(t)}</b><span>{e(s)}</span></div></li>' for i, t, s, c in items)
        return (f'<h1>Biblioteca</h1><div class="tools">{chips("Playlists").replace("chips", "chips mini")}</div>'
                f'<div class="tools"><label class="flt">{ic("search")}<input placeholder="Buscar na biblioteca"></label><span class="sort">Recentes ▾</span>{newbtn()}</div>'
                f'<ul class="list">{rows}</ul>')
    if n == 3:
        liked = next(p for p in PL if p["id"] == "LM")
        later = next((p for p in PL if p["id"] == "SE"), None)
        big = (f'<div class="feat"><a class="fb liked"><b>Músicas que gostei</b><span>{L["liked_count"]} músicas</span></a>'
               f'<a class="fb later"><b>Episódios para mais tarde</b><span>Podcasts salvos</span></a>'
               f'<a class="fb hist"><b>Histórico</b><span>{len(L["history"])} tocadas hoje</span></a></div>')
        return (f'<h1>Biblioteca</h1>{big}<section><h2>Suas playlists {newbtn()}</h2><div class="strip">{"".join(card(p) for p in MINE[:6])}</div></section>'
                f'<section><h2>Salvas</h2><div class="strip">{"".join(card(p) for p in SAVED[:6])}</div></section>')
    if n == 4:
        side = "".join(f'<a class="{"on" if t == "Playlists" else ""}">{t}</a>' for t in TABS)
        return (f'<div class="sub"><nav>{side}</nav><div><div class="ltb between"><h1>Playlists</h1>{newbtn()}</div>'
                f'<div class="grid four">{"".join(card(p, "card g") for p in PL[:8])}</div></div></div>')
    if n == 5:
        hist = "".join(f'<li class="lr"><img src="{e(h["img"])}"><div><b>{e(h["title"])}</b><span>{e(h["artist"])}</span></div><time>{h["dur"]}</time></li>' for h in L["history"][:4])
        return (f'<h1>Biblioteca</h1><section><h2>Playlists</h2><div class="strip">{"".join(card(p) for p in PL[:6])}</div></section>'
                f'<section><h2>Artistas</h2><div class="strip">{"".join(card(a, circ=True, sub="Artista") for a in L["artists"][:7])}</div></section>'
                f'<section><h2>Tocadas recentemente</h2><ul class="list two">{hist}</ul></section>')
    return (f'<h1>Biblioteca</h1>{chips()}<div class="ltb">{newbtn()}<span class="sort">Ordenar: recentes ▾</span></div>'
            f'<div class="shelf">{"".join(card(p, "card s") for p in PL[:18])}</div>')


EXTRA = """
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.chips a{padding:7px 14px;border-radius:16px;background:rgba(240,207,156,.12);color:#F6EFE3;font-weight:600;font-size:13.5px}
.chips a.on{background:#F0CF9C;color:#2C2315}.chips.mini{margin-top:6px}.chips.mini a{padding:5px 11px;font-size:12.5px}
.cta{background:#F0CF9C;color:#2C2315;font-weight:800;padding:9px 18px;border-radius:20px;white-space:nowrap}.cta.sm{padding:7px 14px;font-size:13.5px}
.ltb{display:flex;align-items:center;gap:14px;margin:16px 0 10px}.ltb.between{justify-content:space-between;margin-top:0}.sort{color:#C8BFB0;font-weight:600;font-size:13.5px}
.grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:18px}.grid.four{grid-template-columns:repeat(4,minmax(0,1fr))}
.card.g{width:auto}.card.g img{width:100%;height:auto;aspect-ratio:1;border-radius:12px}.card b,.card span{-webkit-line-clamp:1!important}
.card.circ img{border-radius:50%}
.tools{display:flex;align-items:center;gap:12px;margin-top:10px}.flt{display:flex;align-items:center;gap:8px;width:280px;height:34px;padding:0 12px;border-radius:17px;background:rgba(255,255,255,.07);color:#C8BFB0}
.flt input{flex:1;border:0;background:none;color:inherit;font:inherit;font-size:13.5px;outline:none}.flt .i{width:16px;height:16px}
.list{list-style:none;margin-top:12px;display:grid;gap:2px}.list.two{grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:22px}
.lr{display:grid;grid-template-columns:52px minmax(0,1fr) auto;gap:14px;align-items:center;padding:6px 8px;border-radius:10px}.lr img{width:52px;height:52px;border-radius:8px;object-fit:cover}
.lr img.r{border-radius:50%}.lr b,.lr span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.lr span,.lr time{color:#C8BFB0;font-size:13px}
.feat{display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:14px;margin-top:14px}.fb{height:120px;border-radius:16px;padding:16px;display:flex;flex-direction:column;justify-content:flex-end}
.fb b{font:800 20px Manrope}.fb span{color:rgba(246,239,227,.8);font-size:13px}.fb.liked{background:linear-gradient(135deg,#B9733D,#6B3F2A)}
.fb.later{background:linear-gradient(135deg,#4E6B5C,#2C3E35)}.fb.hist{background:linear-gradient(135deg,#5B5072,#332D45)}
section h2 .cta{margin-left:12px;vertical-align:middle}section h2{display:flex;align-items:center}
.sub{display:grid;grid-template-columns:170px minmax(0,1fr);gap:24px;margin-top:8px}.sub nav{display:flex;flex-direction:column;gap:2px;border-right:1px solid rgba(240,207,156,.15);padding-right:12px}
.sub nav a{padding:8px 12px;border-radius:10px;color:#C8BFB0;font-weight:600;font-size:14px}.sub nav a.on{background:rgba(240,207,156,.14);color:#F6EFE3}
.shelf{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:12px}.card.s{width:auto}.card.s img{width:100%;height:auto;aspect-ratio:1;border-radius:8px}
.card.s b{font-size:12.5px}.card.s span{font-size:11.5px}
"""


def page(n):
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{H.BASE}{H.THEMES["C"]}{EXTRA}</style></head><body>
{H.sidebar("C", "library")}{H.topbar()}<main>{layout(n)}</main>{H.queue_panel()}{H.player("C")}</body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok")
