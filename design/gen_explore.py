"""6 organizações da tela Explorar, todas na moldura C (Capa viva)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

X = json.load(open(Path(__file__).with_name("data_explore.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "explore"
OUT.mkdir(exist_ok=True)
e, ic = H.e, H.ic

# tons para blocos de gênero: variações de matiz em volta da paleta da capa (sem cores saturadas demais)
TILE_TONES = ["#6B4E2E", "#4E5B3A", "#3E4F63", "#5E3D4A", "#6A5A30", "#3F5A55", "#5A4A6B", "#6E4436",
              "#44584A", "#5B5236", "#4A4560", "#5F4B3A", "#3D5560", "#664A55", "#56603E", "#4C4A3A"]


def card(it, cls="card"):
    return (f'<figure class="{cls}"><img src="{e(it["img"])}"><figcaption><b>{e(it["title"])}</b>'
            f'<span>{e(it.get("sub", ""))}</span></figcaption></figure>')


def artist(a):
    return f'<figure class="art"><img src="{e(a["img"])}"><figcaption><b>{e(a["title"])}</b><span>{e(a["sub"])}</span></figcaption></figure>'


def trend_row(i, t, big=False):
    return (f'<li class="tr"><em>{i}</em><img src="{e(t["img"])}"><div><b>{e(t["title"])}</b><span>{e(t["artist"])}</span></div></li>')


def chips(items, cls="chips"):
    return f'<div class="{cls}">' + "".join(f"<a>{e(m)}</a>" for m in items) + "</div>"


def layout(n):
    R, T, A, M, G, EP = X["releases"], X["trending"], X["artists"], X["moods"], X["genres"], X["episodes"]
    if n == 1:
        return f'''<h1>Explorar</h1>{chips(M[:14])}
<section><h2>Novos álbuns e singles</h2><div class="strip">{"".join(card(r) for r in R[:6])}</div></section>
<section><h2>Em alta</h2><ol class="trend two">{"".join(trend_row(i + 1, t) for i, t in enumerate(T[:8]))}</ol></section>'''
    if n == 2:
        tiles = "".join(f'<a class="tile" style="background:{TILE_TONES[i % 16]}">{e(m)}</a>' for i, m in enumerate((M[:6] + G)[:16]))
        return f'''<h1>Explorar</h1><section><h2>Humores e gêneros</h2><div class="tiles">{tiles}</div></section>
<section><h2>Novos álbuns e singles</h2><div class="strip">{"".join(card(r) for r in R[:6])}</div></section>'''
    if n == 3:
        arts = "".join(f'<li class="ar"><em>{a["rank"]}</em><img src="{e(a["img"])}"><div><b>{e(a["title"])}</b><span>{e(a["sub"])}</span></div>'
                       f'<i class="t-{a["trend"]}">{ {"up": "▲", "down": "▼"}.get(a["trend"], "–") }</i></li>' for a in A[:8])
        return f'''<h1>Paradas da semana</h1><div class="rank"><section><h2>Músicas em alta</h2><ol class="trend big">
{"".join(trend_row(i + 1, t) for i, t in enumerate(T[:8]))}</ol></section>
<section><h2>Artistas em alta no Brasil</h2><ol class="arts">{arts}</ol></section></div>'''
    if n == 4:
        tabs = '<div class="seg"><a class="on">Lançamentos</a><a>Em alta</a><a>Paradas</a><a>Humores e gêneros</a><a>Podcasts</a></div>'
        return f'''<h1>Explorar</h1>{tabs}<div class="grid5">{"".join(card(r) for r in R[:10])}</div>'''
    if n == 5:
        f = R[0]
        return f'''<div class="feature"><img src="{e(f["img"])}"><div><small>Lançamento da semana</small><h1>{e(f["title"])}</h1>
<p>{e(f["sub"])}</p><div class="acts"><button class="cta">Tocar</button><button class="ghost">Salvar na biblioteca</button></div></div></div>
<section><h2>Mais lançamentos</h2><div class="strip">{"".join(card(r) for r in R[1:7])}</div></section>
{chips(M[:16], "chips soft")}'''
    # 6 — painel duplo
    eps = "".join(f'<li class="ep"><img src="{e(x["img"])}"><div><b>{e(x["title"])}</b><span>{e(x["sub"])} · {e(x["dur"] or "")}</span></div></li>' for x in EP[:3])
    return f'''<h1>Explorar</h1><div class="duo"><section><h2>Novos álbuns e singles</h2><div class="grid3">{"".join(card(r, "card sm") for r in R[:6])}</div></section>
<aside><h2>Em alta</h2><ol class="trend">{"".join(trend_row(i + 1, t) for i, t in enumerate(T[:5]))}</ol>
<h2 class="mt">Podcasts em destaque</h2><ul class="eps">{eps}</ul></aside></div>'''


EXTRA = """
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.chips a{padding:7px 14px;border-radius:16px;background:rgba(240,207,156,.12);color:#F6EFE3;font-weight:600;font-size:13.5px}
.chips.soft{margin-top:26px}.chips.soft a{background:transparent;border:1px solid rgba(240,207,156,.35);color:#C8BFB0}
ol{list-style:none}.trend{display:grid;gap:4px}.trend.two{grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:22px}
.tr{display:grid;grid-template-columns:26px 48px minmax(0,1fr);gap:12px;align-items:center;padding:6px 8px;border-radius:10px}.tr:hover{background:rgba(255,255,255,.05)}
.tr em{font-style:normal;font-weight:800;color:#F0CF9C;text-align:right;font-variant-numeric:tabular-nums}.tr img{width:48px;height:48px;border-radius:8px;object-fit:cover}
.tr b,.tr span,.ar b,.ar span,.ep b,.ep span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tr span,.ar span,.ep span{color:#C8BFB0;font-size:13px}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.tile{height:74px;border-radius:12px;padding:12px 14px;font-weight:800;font-size:16px;display:flex;align-items:flex-end;color:#F6EFE3}
.rank{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:28px}.trend.big .tr{grid-template-columns:34px 56px minmax(0,1fr)}.trend.big em{font-size:22px}.trend.big img{width:56px;height:56px}
.arts{display:grid;gap:4px}.ar{display:grid;grid-template-columns:24px 52px minmax(0,1fr) 16px;gap:12px;align-items:center;padding:6px 8px}
.ar em{font-style:normal;font-weight:800;color:#F0CF9C;text-align:right}.ar img{width:52px;height:52px;border-radius:50%;object-fit:cover}
.ar i{font-style:normal;font-size:11px;color:#C8BFB0}.ar .t-up{color:#9FD39A}.ar .t-down{color:#E9967A}
.seg{display:inline-flex;gap:4px;margin:14px 0 20px;padding:4px;border-radius:14px;background:rgba(0,0,0,.25)}.seg a{padding:8px 16px;border-radius:10px;color:#C8BFB0;font-weight:600;font-size:14px}
.seg a.on{background:#F0CF9C;color:#2C2315}.grid5{display:grid;grid-template-columns:repeat(5,1fr);gap:18px}.grid5 .card{width:auto}.grid5 .card img{width:100%;height:auto;aspect-ratio:1}
.feature{display:grid;grid-template-columns:250px 1fr;gap:28px;align-items:end;margin-top:6px}.feature img{width:250px;height:250px;border-radius:16px;object-fit:cover}
.feature small{color:#F0CF9C;font-weight:700}.feature h1{font:800 48px/1.02 Manrope;letter-spacing:-1.2px;margin:6px 0 8px}.feature p{color:#C8BFB0}
.acts{display:flex;gap:10px;margin-top:16px}.cta{background:#F0CF9C;color:#2C2315;font-weight:800;padding:10px 22px;border-radius:22px}.ghost{border:1px solid rgba(240,207,156,.45);padding:10px 18px;border-radius:22px;font-weight:600}
.duo{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,270px);gap:28px;margin-top:6px}.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.card.sm{width:auto}.card.sm img{width:100%;height:auto;aspect-ratio:1}.mt{margin-top:22px}.eps{list-style:none;display:grid;gap:10px}
.ep{display:grid;grid-template-columns:56px minmax(0,1fr);gap:12px;align-items:center}.ep img{width:56px;height:56px;border-radius:10px;object-fit:cover}
main{overflow:hidden}
"""


def page(n):
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{H.BASE}{H.THEMES["C"]}{EXTRA}</style></head><body>
{H.sidebar("C", "explore")}{H.topbar()}<main>{layout(n)}</main>{H.queue_panel()}{H.player("C")}</body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok")
