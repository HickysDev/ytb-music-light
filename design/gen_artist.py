"""6 organizações da página de Artista, na moldura C."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

A = json.load(open(Path(__file__).with_name("data_artist.json"), encoding="utf-8"))
SR = json.load(open(Path(__file__).with_name("data_search.json"), encoding="utf-8"))
REL = A["related"] or [dict(x, sub="Artista") for x in SR["artists"][1:7]]  # semelhantes (fixture veio vazia)
OUT = Path(__file__).parent / "artist"
OUT.mkdir(exist_ok=True)
e = H.e
WIDE = re.sub(r"=w\d+-h\d+[^/]*$", "=w1440-h600-p-l90-rj", A["wide"])
LIST = A["listeners"].replace(" ouvintes mensais", "")


def card(it, cls="card", circ=False):
    return (f'<figure class="{cls}{" circ" if circ else ""}"><img src="{e(it["img"])}"><figcaption><b>{e(it["title"])}</b>'
            f'<span>{e(it.get("sub", ""))}</span></figcaption></figure>')


def song(s, i=None, big=False):
    num = f"<em>{i}</em>" if i else ""
    return (f'<li class="so{" big" if big else ""}">{num}<img src="{e(s["img"])}"><div><b>{e(s["title"])}</b>'
            f'<span>{e(s["album"])}</span></div></li>')


def acts(extra=True):
    x = '<button class="ghost">Inscrever-se</button>' if extra else ""
    return f'<div class="acts"><button class="cta">Aleatório</button><button class="ghost">Rádio</button>{x}</div>'


def strip(items, n=6, circ=False):
    return '<div class="strip">' + "".join(card(i, circ=circ) for i in items[:n]) + "</div>"


def layout(n):
    so, al, si, vi = A["songs"], A["albums"], A["singles"], A["videos"]
    if n == 1:
        return f'''<div class="banner" style="background-image:linear-gradient(0deg,#2C2315 2%,rgba(44,35,21,.15) 70%),url('{e(WIDE)}')">
<h1>{e(A["name"])}</h1><p>{e(LIST)} ouvintes mensais · {e(A["subs"])} inscritos</p>{acts()}</div>
<section><h2>Músicas</h2><ul class="songs">{"".join(song(s) for s in so[:5])}</ul></section>
<section><h2>Álbuns</h2>{strip(al)}</section>'''
    if n == 2:
        return f'''<div class="prof"><aside><img class="av" src="{e(A["square"])}"><h1>{e(A["name"])}</h1>
<dl><dt>{e(LIST)}</dt><dd>ouvintes mensais</dd><dt>{e(A["subs"])}</dt><dd>inscritos</dd></dl>{acts()}
<p class="bio">{e(A["bio"][:260])}…</p></aside><div class="pc"><section><h2>Músicas</h2><ul class="songs">{"".join(song(s) for s in so[:5])}</ul></section>
<section><h2>Álbuns</h2>{strip(al, 4)}</section></div></div>'''
    if n == 3:
        tabs = '<div class="seg"><a class="on">Visão geral</a><a>Músicas</a><a>Álbuns</a><a>Singles e EPs</a><a>Vídeos</a><a>Semelhantes</a></div>'
        return f'''<div class="hc"><img src="{e(A["square"])}"><div><h1>{e(A["name"])}</h1><p>{e(LIST)} ouvintes mensais</p></div>{acts()}</div>{tabs}
<div class="ov"><section><h2>Músicas</h2><ul class="songs">{"".join(song(s) for s in so[:5])}</ul></section>
<section><h2>Mais recente</h2>{card(al[0], "card lg")}</section></div>
<section><h2>Singles e EPs</h2>{strip(si)}</section>'''
    if n == 4:
        rows = ""
        for year in sorted({a["year"] for a in al + si if a.get("year")}, reverse=True)[:4]:
            items = [a for a in al + si if a.get("year") == year][:5]
            rows += f'<div class="yr"><b>{year}</b><div class="strip sm">{"".join(card(i, "card sm") for i in items)}</div></div>'
        return f'''<div class="hc"><img src="{e(A["square"])}"><div><h1>{e(A["name"])}</h1><p>{e(LIST)} ouvintes mensais · {len(al)} álbuns</p></div>{acts(False)}</div>
<h2 class="dh">Discografia</h2><div class="disc">{rows}</div>'''
    if n == 5:
        new = si[0] if si else al[0]
        return f'''<div class="hc"><img src="{e(A["square"])}"><div><h1>{e(A["name"])}</h1><p>{e(LIST)} ouvintes mensais</p></div>{acts()}</div>
<div class="top5"><section><h2>Mais tocadas</h2><ol class="songs">{"".join(song(s, i + 1, True) for i, s in enumerate(so[:5]))}</ol></section>
<section class="newr"><h2>Mais recente</h2><img src="{e(new["img"])}"><b>{e(new["title"])}</b><span>{e(new["sub"])}</span>
<button class="cta">Tocar</button></section></div>'''
    # 6 — pôster dividido
    return f'''<div class="split"><div class="ph" style="background-image:linear-gradient(0deg,#2C2315,rgba(44,35,21,0) 55%),url('{e(A["square"].replace("w400-h400", "w800-h800"))}')">
<h1>{e(A["name"])}</h1><p>{e(LIST)} ouvintes mensais</p>{acts()}</div>
<section><h2>Músicas</h2><ul class="songs">{"".join(song(s) for s in so[:5])}</ul></section></div>
<section><h2>Os fãs também curtem</h2>{strip(REL, 6, True)}</section>'''


EXTRA = """
.acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.acts button{white-space:nowrap}.cta{background:#F0CF9C;color:#2C2315;font-weight:800;padding:9px 18px;border-radius:20px}
.ghost{border:1px solid rgba(240,207,156,.45);padding:9px 16px;border-radius:20px;font-weight:600}
.songs{list-style:none;display:grid;gap:2px}.so{display:grid;grid-template-columns:48px minmax(0,1fr);gap:12px;align-items:center;padding:6px 8px;border-radius:10px}
.so img{width:48px;height:48px;border-radius:8px;object-fit:cover}.so b,.so span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.so span{color:#C8BFB0;font-size:13px}
.so:has(em){grid-template-columns:26px 48px minmax(0,1fr)}.so em{font-style:normal;font-weight:800;color:#F0CF9C;text-align:right}
.so.big{grid-template-columns:30px 60px minmax(0,1fr);padding:8px}.so.big img{width:60px;height:60px}.so.big em{font-size:22px}.so.big b{font-size:16px}
.banner{height:300px;margin:-8px -28px 0;padding:26px 28px;background-size:cover;background-position:center 30%;display:flex;flex-direction:column;justify-content:flex-end}
.banner h1{font:800 64px/1 Manrope;letter-spacing:-2px}.banner p{color:#E6DCCB;margin-top:6px}
.prof{display:grid;grid-template-columns:250px minmax(0,1fr);gap:28px;margin-top:8px}.av{width:180px;height:180px;border-radius:50%;object-fit:cover}
.prof h1{font:800 34px Manrope;margin:12px 0 8px}.prof dl{display:grid;grid-template-columns:auto 1fr;gap:2px 8px;align-items:baseline}
.prof dt{font-weight:800;font-size:18px}.prof dd{color:#C8BFB0;font-size:13px}.prof .acts button,.ph .acts button{padding:8px 13px;font-size:13.5px}.bio{color:#C8BFB0;font-size:13px;margin-top:16px;line-height:1.55}.pc section:first-child{margin-top:0}
.hc{display:grid;grid-template-columns:110px minmax(0,1fr) auto;gap:20px;align-items:center;margin-top:6px}.hc img{width:110px;height:110px;border-radius:50%;object-fit:cover}
.hc h1{font:800 40px/1 Manrope;letter-spacing:-1px}.hc p{color:#C8BFB0;margin-top:6px}.hc .acts{margin:0}
.seg{display:inline-flex;gap:4px;margin:18px 0 4px;padding:4px;border-radius:14px;background:rgba(0,0,0,.25)}.seg a{padding:7px 14px;border-radius:10px;color:#C8BFB0;font-weight:600;font-size:13.5px}.seg a.on{background:#F0CF9C;color:#2C2315}
.ov{display:grid;grid-template-columns:minmax(0,1fr) 220px;gap:26px}.card.lg{width:220px}.card.lg img{width:220px;height:220px;border-radius:14px}
.dh{margin-top:20px}.disc{display:grid;gap:14px}.yr{display:grid;grid-template-columns:70px minmax(0,1fr);gap:14px;align-items:start;border-top:1px solid rgba(240,207,156,.15);padding-top:12px}
.yr>b{font:800 26px Manrope;color:#F0CF9C}.strip.sm{gap:14px}.card.sm{width:118px}.card.sm img{width:118px;height:118px;border-radius:10px}.card.sm b{font-size:13px}.card.sm span{font-size:12px}
.top5{display:grid;grid-template-columns:minmax(0,1fr) 230px;gap:28px}.newr{display:flex;flex-direction:column;gap:4px}.newr img{width:230px;height:230px;border-radius:14px;object-fit:cover;margin-bottom:8px}
.newr span{color:#C8BFB0;font-size:13px}.newr .cta{align-self:flex-start;margin-top:10px}
.split{display:grid;grid-template-columns:330px minmax(0,1fr);gap:26px;margin-top:6px}.ph{height:360px;border-radius:18px;background-size:cover;background-position:center;padding:20px;display:flex;flex-direction:column;justify-content:flex-end}
.ph h1{font:800 44px/1 Manrope;letter-spacing:-1px}.ph p{color:#E6DCCB;margin-top:4px}.split section{margin-top:0}
.card.circ img{border-radius:50%}
"""


def page(n):
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{H.BASE}{H.THEMES["C"]}{EXTRA}</style></head><body>
{H.sidebar("C", "none")}{H.topbar()}<main>{layout(n)}</main>{H.queue_panel()}{H.player("C")}</body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok")
