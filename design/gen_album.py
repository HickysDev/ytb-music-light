"""6 organizações da página de Álbum, na moldura C."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

AL = json.load(open(Path(__file__).with_name("data_album.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "album"
OUT.mkdir(exist_ok=True)
e = H.e
IMG = AL["img"]
INFO = f'{AL["type"]} · {AL["year"]}'
COUNT = f'{AL["count"]} músicas · {AL["duration"]}'


def acts():
    return ('<div class="acts"><button class="cta">Tocar</button><button class="ghost">Aleatório</button>'
            '<button class="ghost">Rádio</button><button class="ghost">Salvar na biblioteca</button></div>')


def rows(tracks, plays=True, cur=2):
    out = []
    for i, t in enumerate(tracks):
        pl = f'<span class="pl">{e(t["plays"])}</span>' if plays else ""
        out.append(f'<li class="tk{" cur" if t["n"] == cur else ""}"><em>{t["n"]}</em><div><b>{e(t["title"])}</b>'
                   f'<span>{e(t["artists"])}</span></div>{pl}<time>{t["dur"]}</time></li>')
    return '<ol class="tl">' + "".join(out) + "</ol>"


def related():
    cards = "".join(f'<figure class="card"><img src="{e(r["img"])}"><figcaption><b>{e(r["title"])}</b><span>{e(r["sub"])}</span></figcaption></figure>'
                    for r in AL["related"][:6])
    return f'<section><h2>Você também pode gostar</h2><div class="strip">{cards}</div></section>'


def header(cls="hd", size=""):
    return (f'<div class="{cls}"><img class="cv" src="{e(IMG)}"><div class="meta"><small>{e(INFO)}</small><h1>{e(AL["title"])}</h1>'
            f'<p class="by"><b>{e(AL["artist"])}</b></p><p class="ct">{e(COUNT)}</p>{acts()}</div></div>')


def layout(n):
    T = AL["tracks"]
    if n == 1:
        return header() + rows(T[:7]) + related()
    if n == 2:
        return (f'<div class="blur"><div class="bg" style="background-image:url(\'{e(IMG)}\')"></div>{header("hd on")}</div>' + rows(T[:6]))
    if n == 3:
        return (f'<div class="fix"><aside><img class="cv" src="{e(IMG)}"><small>{e(INFO)}</small><h1>{e(AL["title"])}</h1>'
                f'<p class="by"><b>{e(AL["artist"])}</b></p><p class="ct">{e(COUNT)}</p>{acts()}<p class="desc">{e(AL["desc"][:180])}…</p></aside>'
                f'<div>{rows(T)}</div></div>')
    if n == 4:
        trs = "".join(f'<tr class="{"cur" if i == 1 else ""}"><td class="n">{t["n"]}</td><td class="t">{e(t["title"])}</td><td>{e(t["artists"])}</td>'
                      f'<td class="r">{e(t["plays"])}</td><td class="r">{t["dur"]}</td></tr>' for i, t in enumerate(T))
        return (header("hd sm") + '<table class="tbl"><thead><tr><th class="n">#</th><th>Título</th><th>Artistas</th>'
                f'<th class="r">Reproduções</th><th class="r">Duração</th></tr></thead><tbody>{trs}</tbody></table>')
    if n == 5:
        return (f'<div class="vinyl"><div class="rec"></div><img class="cv" src="{e(IMG)}"><div class="meta"><small>{e(INFO)}</small>'
                f'<h1>{e(AL["title"])}</h1><p class="by"><b>{e(AL["artist"])}</b> · {e(COUNT)}</p>{acts()}</div></div>' + rows(T[:6]))
    # 6 — compacto
    return (f'<div class="row1"><img class="cv" src="{e(IMG)}"><div><h1>{e(AL["title"])}</h1><p>{e(AL["artist"])} · {e(INFO)} · {e(COUNT)}</p></div>{acts()}</div>'
            f'<div class="two">{rows(T[:5], False)}{rows(T[5:10], False)}</div>' + related())


EXTRA = """
.acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.acts button{white-space:nowrap}.cta{background:#F0CF9C;color:#2C2315;font-weight:800;padding:9px 20px;border-radius:20px}
.ghost{border:1px solid rgba(240,207,156,.45);padding:9px 15px;border-radius:20px;font-weight:600}
.hd{display:grid;grid-template-columns:220px minmax(0,1fr);gap:26px;align-items:end;margin-top:6px}.cv{width:220px;height:220px;border-radius:14px;object-fit:cover;display:block}
.meta small,.fix small{color:#F0CF9C;font-weight:700}.meta h1,.fix h1{font:800 52px/1 Manrope;letter-spacing:-1.6px;margin:6px 0 10px}
.by b{font-weight:700}.ct{color:#C8BFB0;margin-top:2px}
.tl{list-style:none;margin-top:20px}.tk{display:grid;grid-template-columns:30px minmax(0,1fr) 90px 50px;gap:14px;align-items:center;padding:8px 10px;border-radius:10px}
.tk em{font-style:normal;color:#C8BFB0;text-align:right;font-variant-numeric:tabular-nums}.tk b,.tk span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tk div span{color:#C8BFB0;font-size:13px}.tk .pl{color:#C8BFB0;font-size:13px;text-align:right}.tk time{color:#C8BFB0;text-align:right;font-variant-numeric:tabular-nums}
.tk.cur{background:rgba(240,207,156,.12)}.tk.cur b,.tk.cur em{color:#F0CF9C}
.blur{position:relative;margin:-8px -28px 0;padding:30px 28px 24px;overflow:hidden}.bg{position:absolute;inset:-40px;background-size:cover;background-position:center;filter:blur(38px) saturate(1.2);opacity:.55}
.blur::after{content:"";position:absolute;inset:0;background:linear-gradient(0deg,#2C2315 2%,rgba(44,35,21,.25))}.blur .hd{position:relative;z-index:1}
.fix{display:grid;grid-template-columns:260px minmax(0,1fr);gap:28px;margin-top:6px}.fix .cv{width:260px;height:260px;margin-bottom:14px}.fix h1{font-size:38px;letter-spacing:-1px}
.desc{color:#C8BFB0;font-size:13px;margin-top:14px;line-height:1.55}.fix .tl{margin-top:0}.fix .tk{padding:7px 10px}
.hd.sm{grid-template-columns:150px minmax(0,1fr)}.hd.sm .cv{width:150px;height:150px}.hd.sm h1{font-size:40px}
.tbl{width:100%;border-collapse:collapse;margin-top:18px;font-size:14px;table-layout:fixed}.tbl th{text-align:left;color:#C8BFB0;font-weight:600;font-size:13px;padding:6px 10px;border-bottom:1px solid rgba(240,207,156,.18)}
.tbl td{padding:8px 10px;color:#C8BFB0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tbl .t{color:#F6EFE3;font-weight:600}.tbl .n{width:40px;text-align:right}.tbl .r{text-align:right;width:110px}
.tbl th:nth-child(2){width:36%}.tbl tr.cur td{background:rgba(240,207,156,.12)}.tbl tr.cur .t,.tbl tr.cur .n{color:#F0CF9C}
.vinyl{position:relative;display:grid;grid-template-columns:220px minmax(0,1fr);gap:120px;align-items:end;margin-top:6px}
.rec{position:absolute;left:110px;top:6px;width:208px;height:208px;border-radius:50%;background:repeating-radial-gradient(circle,#141009 0 2px,#1d1710 2px 4px);
box-shadow:0 0 0 1px #3a2f22}.rec::after{content:"";position:absolute;inset:76px;border-radius:50%;background:#F0CF9C}.vinyl .cv{position:relative;z-index:1}
.row1{display:grid;grid-template-columns:96px minmax(0,1fr) auto;gap:18px;align-items:center;margin-top:8px}.row1 .cv{width:96px;height:96px;border-radius:10px}
.row1 h1{font:800 32px Manrope;letter-spacing:-.6px}.row1 p{color:#C8BFB0;margin-top:2px}.row1 .acts{margin:0}.row1 .acts .ghost:nth-child(n+3){display:none}
.two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:22px}.two .tk{grid-template-columns:24px minmax(0,1fr) 44px}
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
