"""6 organizações da página de Playlist, na moldura C (todas com filtrar/ordenar)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

P = json.load(open(Path(__file__).with_name("data_playlist.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "playlist"
OUT.mkdir(exist_ok=True)
e, ic = H.e, H.ic
T = P["tracks"]
TITLE = "All Time Feel Good Classic Rock Songs"
INFO = "Playlist da comunidade · 5,5 mi visualizações"
COUNT = f'{P["count"]} faixas · {P["duration"]}'
IMG = P["img"]
CUR = 1  # faixa tocando (índice)


def acts(small=False):
    extra = "" if small else '<button class="ghost">Rádio</button><button class="ghost">Salvar na biblioteca</button>'
    return f'<div class="acts"><button class="cta">Tocar</button><button class="ghost">Aleatório</button>{extra}</div>'


def toolbar():
    return (f'<div class="tools"><label class="flt">{ic("search")}<input placeholder="Filtrar nesta playlist"></label>'
            '<span class="sort">Ordem padrão ▾</span></div>')


def sub(t):
    return t["artist"] + (f' · {t["album"]}' if t["album"] else "")


def rows(n=8, thumbs=True, big=False, nums=False):
    out = []
    for i, t in enumerate(T[:n]):
        img = f'<img src="{e(t["img"])}">' if thumbs else ""
        num = f"<em>{i + 1}</em>" if nums else ""
        act = f'<span class="ra">{ic("like", "i s")}</span>' if big else ""
        out.append(f'<li class="tr{" big" if big else ""}{" nothumb" if not thumbs else ""}{" cur" if i == CUR else ""}">{num}{img}'
                   f'<div><b>{e(t["title"])}</b><span>{e(sub(t))}</span></div>{act}<time>{t["dur"]}</time></li>')
    return '<ol class="tl">' + "".join(out) + "</ol>"


def head(cls="hd", cover=None):
    cover = cover or f'<img class="cv" src="{e(IMG)}">'
    return (f'<div class="{cls}">{cover}<div class="meta"><small>{INFO}</small><h1>{TITLE}</h1>'
            f'<p class="ct">{e(COUNT)}</p>{acts()}</div></div>')


def layout(n):
    if n == 1:
        return f'<div class="blur"><div class="bg" style="background-image:url(\'{e(IMG)}\')"></div>{head("hd on")}</div>{toolbar()}{rows(6)}'
    if n == 2:
        mosaic = '<div class="mos">' + "".join(f'<img src="{e(t["img"])}">' for t in T[:4]) + "</div>"
        return head("hd", mosaic) + toolbar() + rows(7)
    if n == 3:
        trs = "".join(f'<tr class="{"cur" if i == CUR else ""}"><td class="n">{i + 1}</td><td><div class="tt"><img src="{e(t["img"])}"><b>{e(t["title"])}</b></div></td>'
                      f'<td>{e(t["artist"])}</td><td class="r">{t["dur"]}</td></tr>' for i, t in enumerate(T[:9]))
        return (head("hd sm") + toolbar() + '<table class="tbl"><thead><tr><th class="n">#</th><th>Título</th><th>Artista</th>'
                f'<th class="r">Duração</th></tr></thead><tbody>{trs}</tbody></table>')
    if n == 4:
        return (f'<div class="fix"><aside><img class="cv" src="{e(IMG)}"><small>{INFO}</small><h1>{TITLE}</h1><p class="ct">{e(COUNT)}</p>'
                f'{acts()}</aside><div>{toolbar()}{rows(10)}</div></div>')
    if n == 5:
        return head("hd sm") + toolbar() + rows(6, big=True)
    return (f'<div class="row1"><img class="cv" src="{e(IMG)}"><div><h1>{TITLE}</h1><p>{INFO} · {e(COUNT)}</p></div>{acts(True)}</div>'
            + toolbar() + rows(13, thumbs=False, nums=True))


EXTRA = """
.acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.acts button{white-space:nowrap}.cta{background:#F0CF9C;color:#2C2315;font-weight:800;padding:9px 20px;border-radius:20px}
.ghost{border:1px solid rgba(240,207,156,.45);padding:9px 15px;border-radius:20px;font-weight:600}
.hd{display:grid;grid-template-columns:200px minmax(0,1fr);gap:26px;align-items:end;margin-top:6px}.cv{width:200px;height:200px;border-radius:14px;object-fit:cover;display:block}
.meta small,.fix small{color:#F0CF9C;font-weight:700}.meta h1,.fix h1{font:800 40px/1.05 Manrope;letter-spacing:-1.1px;margin:6px 0 8px}.ct{color:#C8BFB0}
.blur{position:relative;margin:-8px -28px 0;padding:28px 28px 22px;overflow:hidden}.bg{position:absolute;inset:-40px;background-size:cover;background-position:center;filter:blur(38px) saturate(1.2);opacity:.55}
.blur::after{content:"";position:absolute;inset:0;background:linear-gradient(0deg,#2C2315 2%,rgba(44,35,21,.25))}.blur .hd{position:relative;z-index:1}
.tools{display:flex;align-items:center;gap:12px;margin:16px 0 6px}.flt{display:flex;align-items:center;gap:8px;width:300px;height:34px;padding:0 12px;border-radius:17px;background:rgba(255,255,255,.07);color:#C8BFB0}
.flt input{flex:1;border:0;background:none;color:inherit;font:inherit;font-size:13.5px;outline:none}.flt .i{width:16px;height:16px}.sort{color:#C8BFB0;font-size:13.5px;font-weight:600}
.tl{list-style:none}.tr{display:grid;grid-template-columns:44px minmax(0,1fr) 50px;gap:12px;align-items:center;padding:6px 10px;border-radius:10px}
.tr img{width:44px;height:44px;border-radius:7px;object-fit:cover}.tr b,.tr span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tr div span{color:#C8BFB0;font-size:13px}
.tr time{color:#C8BFB0;text-align:right;font-variant-numeric:tabular-nums}.tr.cur{background:rgba(240,207,156,.12)}.tr.cur b{color:#F0CF9C}
.tr.big{grid-template-columns:64px minmax(0,1fr) 36px 50px;padding:8px 10px}.tr.big img{width:64px;height:64px;border-radius:10px}.tr.big b{font-size:16px}
.ra{display:grid;place-items:center;color:#C8BFB0}.i.s{width:18px;height:18px}
.tr.nothumb{grid-template-columns:30px minmax(0,1fr) 50px;padding:5px 10px}.tr em{font-style:normal;color:#C8BFB0;text-align:right;font-variant-numeric:tabular-nums}
.tr.nothumb div{display:flex;gap:10px;align-items:baseline;min-width:0}.tr.nothumb b{flex:none;max-width:60%}.tr.nothumb.cur em{color:#F0CF9C}
.mos{display:grid;grid-template-columns:1fr 1fr;width:200px;height:200px;border-radius:14px;overflow:hidden}.mos img{width:100px;height:100px;object-fit:cover}
.hd.sm{grid-template-columns:150px minmax(0,1fr)}.hd.sm .cv{width:150px;height:150px}.hd.sm h1{font-size:34px}
.tbl{width:100%;border-collapse:collapse;font-size:14px;table-layout:fixed}.tbl th{text-align:left;color:#C8BFB0;font-weight:600;font-size:13px;padding:6px 10px;border-bottom:1px solid rgba(240,207,156,.18)}
.tbl td{padding:6px 10px;color:#C8BFB0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tbl .n{width:40px;text-align:right}.tbl .r{width:80px;text-align:right}.tbl th:nth-child(2){width:55%}
.tt{display:flex;align-items:center;gap:10px;overflow:hidden}.tt img{width:36px;height:36px;border-radius:6px;object-fit:cover}.tt b{color:#F6EFE3;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tbl tr.cur td{background:rgba(240,207,156,.12)}.tbl tr.cur b,.tbl tr.cur .n{color:#F0CF9C}
.fix{display:grid;grid-template-columns:240px minmax(0,1fr);gap:28px;margin-top:6px}.fix .cv{width:240px;height:240px;margin-bottom:14px}.fix h1{font-size:30px}.fix .tools{margin-top:0}
.row1{display:grid;grid-template-columns:84px minmax(0,1fr) auto;gap:18px;align-items:center;margin-top:8px}.row1 .cv{width:84px;height:84px;border-radius:10px}
.row1 h1{font:800 26px Manrope;letter-spacing:-.4px}.row1 p{color:#C8BFB0;margin-top:2px;font-size:13.5px}.row1 .acts{margin:0}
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
