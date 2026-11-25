"""6 organizações da tela Busca, na moldura C, com as pílulas do Explorar 1 como filtros."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

S = json.loads(Path(__file__).with_name("data_search.json").read_text(encoding="utf-8").replace("Album •", "Álbum •"))
OUT = Path(__file__).parent / "search"
OUT.mkdir(exist_ok=True)
e, ic = H.e, H.ic
TYPE = {"song": "Música", "video": "Vídeo", "album": "Álbum", "artist": "Artista", "playlist": "Playlist",
        "podcast": "Podcast", "episode": "Episódio", None: ""}
FILTERS = ["Tudo", "Músicas", "Vídeos", "Álbuns", "Artistas", "Playlists", "Podcasts", "Episódios"]


def chips(active="Tudo"):
    return '<div class="chips">' + "".join(f'<a class="{"on" if f == active else ""}">{f}</a>' for f in FILTERS) + "</div>"


def card(it, cls="card", circle=False):
    return (f'<figure class="{cls}{" circ" if circle else ""}"><img src="{e(it["img"])}"><figcaption><b>{e(it["title"])}</b>'
            f'<span>{e(it.get("sub", ""))}</span></figcaption></figure>')


def song_row(s, i=None, cols=False):
    if cols:
        return (f'<tr><td class="n">{i}</td><td><div class="tt"><img src="{e(s["img"])}"><b>{e(s["title"])}</b></div></td>'
                f'<td>{e(s["artist"])}</td><td>{e(s["album"])}</td><td class="d">{s["dur"]}</td></tr>')
    return (f'<li class="sr"><img src="{e(s["img"])}"><div><b>{e(s["title"])}</b><span>{e(s["artist"])} · {e(s["album"])}</span></div>'
            f'<time>{s["dur"]}</time></li>')


def head():
    return f'<h1 class="q">Resultados para “{e(S["query"])}”</h1>'


T = S["top"]


def top_card():
    return (f'<div class="topc"><img src="{e(T["img"])}"><b>{e(T["title"])}</b><span>Artista · {e(T["subs"] or "")} ouvintes mensais</span>'
            f'<div class="acts"><button class="cta">Aleatório</button><button class="ghost">Rádio</button></div></div>')


def layout(n):
    so, al, ar, pl, vi = S["songs"], S["albums"], S["artists"], S["playlists"], S["videos"]
    if n == 1:
        return f'''{head()}{chips()}<div class="hero2"><section><h2>Melhor resultado</h2>{top_card()}</section>
<section><h2>Músicas</h2><ul class="songs">{"".join(song_row(s) for s in so[:4])}</ul></section></div>
<section><h2>Álbuns</h2><div class="strip">{"".join(card(a) for a in al[:6])}</div></section>'''
    if n == 2:
        def grp(title, items, kind, circle=False):
            rows = "".join(f'<li class="gr"><img class="{"r" if circle else ""}" src="{e(i["img"])}"><div><b>{e(i["title"])}</b>'
                           f'<span>{e(i.get("sub") or i.get("artist", ""))}</span></div><em>{kind}</em></li>' for i in items)
            return f'<section class="g"><h2>{title}<a>Ver todos</a></h2><ul>{rows}</ul></section>'
        top = [dict(title=T["title"], sub=f'{T["subs"]} ouvintes mensais', img=T["img"])]
        return (f'{head()}{chips()}<div class="grp">' + grp("Melhor resultado", top, "Artista", True)
                + grp("Músicas", [dict(title=s["title"], sub=f'{s["artist"]} · {s["dur"]}', img=s["img"]) for s in so[:4]], "Música")
                + grp("Álbuns", al[:3], "Álbum") + "</div>")
    if n == 3:
        return f'''<div class="band" style="background-image:linear-gradient(90deg,#2C2315 32%,rgba(44,35,21,.2)),url('{e(T["img"])}')">
<small>Melhor resultado para “{e(S["query"])}”</small><h1>{e(T["title"])}</h1><p>{e(T["subs"] or "")} ouvintes mensais</p>
<div class="acts"><button class="cta">Aleatório</button><button class="ghost">Rádio</button><button class="ghost">Abrir artista</button></div></div>
{chips()}<section><h2>Músicas</h2><ul class="songs two">{"".join(song_row(s) for s in so[:6])}</ul></section>'''
    if n == 4:
        return f'''{head()}{chips()}<div class="cols2"><section><h2>Músicas</h2><ul class="songs">{"".join(song_row(s) for s in so[:7])}</ul></section>
<aside><h2>Artistas</h2><div class="arts">{"".join(card(a, "mini", True) for a in ar[:4])}</div>
<h2 class="mt">Álbuns</h2><div class="arts">{"".join(card(a, "mini") for a in al[:4])}</div></aside></div>'''
    if n == 5:
        rows = "".join(song_row(s, i + 1, True) for i, s in enumerate(so[:9]))
        return f'''{head()}{chips("Músicas")}<table class="tbl"><thead><tr><th class="n">#</th><th>Título</th><th>Artista</th><th>Álbum</th><th class="d">Duração</th></tr></thead>
<tbody>{rows}</tbody></table>'''
    # 6 — mosaico com tipo
    mix = [dict(T, type="artist", sub=f'{T["subs"]} ouvintes')] + [dict(title=s["title"], sub=s["artist"], img=s["img"], type="song") for s in so[:3]] \
        + al[:3] + ar[1:3] + pl[:2] + vi[:1]
    tiles = "".join(f'<figure class="mo{" circ" if m.get("type") == "artist" else ""}"><img src="{e(m["img"])}"><em>{TYPE.get(m.get("type"), "")}</em>'
                    f'<figcaption><b>{e(m["title"])}</b><span>{e(m.get("sub", ""))}</span></figcaption></figure>' for m in mix[:12])
    return f'{head()}{chips()}<div class="mosaic">{tiles}</div>'


EXTRA = """
h1.q{font:800 30px Manrope;letter-spacing:-.4px;margin-top:6px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.chips a{padding:7px 14px;border-radius:16px;background:rgba(240,207,156,.12);color:#F6EFE3;font-weight:600;font-size:13.5px}
.chips a.on{background:#F0CF9C;color:#2C2315}
.hero2{display:grid;grid-template-columns:300px minmax(0,1fr);gap:24px}.topc{background:rgba(255,255,255,.06);border-radius:16px;padding:20px;display:flex;flex-direction:column;gap:6px}
.topc img{width:120px;height:120px;border-radius:50%;object-fit:cover;margin-bottom:8px}.topc b{font:800 28px Manrope}.topc span{color:#C8BFB0}
.acts{display:flex;gap:8px;margin-top:12px}.cta{background:#F0CF9C;color:#2C2315;font-weight:800;padding:9px 18px;border-radius:20px}.ghost{border:1px solid rgba(240,207,156,.45);padding:9px 16px;border-radius:20px;font-weight:600}
.songs{list-style:none;display:grid;gap:2px}.songs.two{grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:22px}
.sr{display:grid;grid-template-columns:48px minmax(0,1fr) auto;gap:12px;align-items:center;padding:6px 8px;border-radius:10px}.sr:first-child{background:rgba(255,255,255,.05)}
.sr img{width:48px;height:48px;border-radius:8px;object-fit:cover}.sr b,.sr span,.gr b,.gr span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sr span,.sr time,.gr span{color:#C8BFB0;font-size:13px}.sr time{font-variant-numeric:tabular-nums}
.grp{display:grid;gap:4px;margin-top:6px}.g h2{display:flex;justify-content:space-between;align-items:baseline}.g h2 a{font:600 13px Manrope;color:#F0CF9C}
.g ul{list-style:none}.gr{display:grid;grid-template-columns:44px minmax(0,1fr) auto;gap:12px;align-items:center;padding:6px 8px;border-radius:10px}
.gr img{width:44px;height:44px;border-radius:8px;object-fit:cover}.gr img.r{border-radius:50%}.gr em{font-style:normal;font-size:12px;color:#C8BFB0;border:1px solid rgba(240,207,156,.3);padding:2px 8px;border-radius:10px}
.g section,.g{margin-top:12px}
.band{height:230px;border-radius:18px;background-size:cover;background-position:right center;padding:26px 30px;display:flex;flex-direction:column;justify-content:flex-end;margin-top:6px}
.band small{color:#F0CF9C;font-weight:700}.band h1{font:800 50px/1 Manrope;letter-spacing:-1.4px;margin:6px 0}.band p{color:#C8BFB0}
.cols2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,230px);gap:26px}.arts{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}
.mini{width:auto}.mini img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:12px;display:block}.mini.circ img{border-radius:50%}
.mini figcaption{padding-top:6px}.mini b,.mini span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:13px}.mini span{color:#C8BFB0;font-size:12px}.mt{margin-top:18px}
.tbl{width:100%;border-collapse:collapse;margin-top:18px;font-size:14px;table-layout:fixed}.tbl th{text-align:left;color:#C8BFB0;font-weight:600;font-size:13px;padding:6px 8px;border-bottom:1px solid rgba(240,207,156,.18)}
.tbl td{padding:7px 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#C8BFB0}.tbl td:nth-child(2){color:#F6EFE3}.tbl .n{width:34px;text-align:right}.tbl .d{width:70px;text-align:right}
.tbl th:nth-child(2){width:40%}.tt{display:flex;align-items:center;gap:10px;overflow:hidden}.tt img{width:36px;height:36px;border-radius:6px}.tt b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tbl tr:first-child td{background:rgba(255,255,255,.05)}.tbl tbody tr:first-child td:nth-child(2) b{color:#F0CF9C}
.mosaic{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:14px;margin-top:18px}.mo{position:relative}.mo img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:12px;display:block}
.mo.circ img{border-radius:50%}.mo em{position:absolute;top:8px;left:8px;font-style:normal;font-size:11px;font-weight:700;background:rgba(26,21,14,.82);color:#F0CF9C;padding:2px 8px;border-radius:9px}
.mo figcaption{padding-top:6px}.mo b,.mo span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:13px}.mo span{color:#C8BFB0;font-size:12px}
"""


def page(n):
    top = H.topbar().replace('placeholder="Buscar músicas, álbuns, artistas e podcasts"', f'value="{e(S["query"])}"')
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{H.BASE}{H.THEMES["C"]}{EXTRA}</style></head><body>
{H.sidebar("C", "none")}{top}<main>{layout(n)}</main>{H.queue_panel()}{H.player("C")}</body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok")
