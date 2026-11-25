"""6 organizações da página de Podcast, na moldura C (progresso e retomada da Fase 3)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

P = json.load(open(Path(__file__).with_name("data_podcast.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "podcast"
OUT.mkdir(exist_ok=True)
e, ic = H.e, H.ic
EPS = P["eps"]
PROG = {1: 0.58, 3: 1.0}  # episódio 2 pela metade; 4 concluído (simulação do progresso local)


def acts(first="Tocar o mais recente"):
    return (f'<div class="acts"><button class="cta">{first}</button><button class="ghost">Salvar na biblioteca</button></div>')


def state(i, ep):
    p = PROG.get(i)
    if p == 1.0:
        return '<span class="done">Ouvido</span>'
    if p:
        return f'<span class="left">Faltam 40 min</span><span class="pb"><i style="width:{int(p * 100)}%"></i></span>'
    return f'<span class="dur">{e(ep["dur"])}</span>'


def row(i, ep, desc=True, thumb=True):
    d = f'<p>{e(ep["desc"])}</p>' if desc else ""
    img = f'<img src="{e(ep["img"])}">' if thumb else ""
    return (f'<li class="ep{" nothumb" if not thumb else ""}{" inprog" if 0 < PROG.get(i, 0) < 1 else ""}">{img}<div class="tx"><b>{e(ep["title"])}</b>{d}'
            f'<div class="st">{state(i, ep)}<span class="v">{e(ep["views"] or "")}</span></div></div>'
            f'<span class="more" title="Salvar para mais tarde">{ic("save", "i s")}</span></li>')


def header(cls="hd"):
    return (f'<div class="{cls}"><img class="cv" src="{e(P["img"])}"><div class="meta"><small>Podcast · {e(P["author"])}</small>'
            f'<h1>{e(P["title"])}</h1><p class="ds">{e(P["desc"][:150])}…</p>{acts()}</div></div>')


def layout(n):
    if n == 1:
        return (f'<div class="blur"><div class="bg" style="background-image:url(\'{e(P["img"])}\')"></div>{header("hd on")}</div>'
                f'<h2 class="mt">Episódios</h2><ol class="eps">{"".join(row(i, x) for i, x in enumerate(EPS[:4]))}</ol>')
    if n == 2:
        cards = "".join(f'<figure class="vc"><div class="th"><img src="{e(x["img"])}"><em>{e(x["dur"])}</em>'
                        f'{"<span class=pbv><i style=width:58%></i></span>" if i == 1 else ""}</div><figcaption><b>{e(x["title"])}</b>'
                        f'<span>{e(x["views"] or "")}</span></figcaption></figure>' for i, x in enumerate(EPS[:6]))
        return header("hd sm") + f'<h2 class="mt">Episódios</h2><div class="vgrid">{cards}</div>'
    if n == 3:
        x = EPS[1]
        cont = (f'<div class="cont"><img src="{e(x["img"])}"><div><small>Continuar ouvindo</small><b>{e(x["title"])}</b>'
                f'<div class="st"><span class="left">Faltam 40 min de {e(x["dur"])}</span></div><span class="pb big"><i style="width:58%"></i></span>'
                f'<button class="cta">Continuar de 55:12</button></div></div>')
        return header("hd sm") + cont + f'<h2 class="mt">Todos os episódios</h2><ol class="eps">{"".join(row(i, x, False) for i, x in enumerate(EPS[:4]))}</ol>'
    if n == 4:
        return (f'<div class="fix"><aside><img class="cv" src="{e(P["img"])}"><small>Podcast · {e(P["author"])}</small><h1>{e(P["title"])}</h1>'
                f'<p class="ds">{e(P["desc"][:220])}…</p>{acts("Tocar mais recente")}</aside>'
                f'<ol class="eps">{"".join(row(i, x) for i, x in enumerate(EPS[:5]))}</ol></div>')
    if n == 5:
        trs = "".join(f'<tr><td class="t">{e(x["title"])}</td><td>{state(i, x)}</td><td class="r">{e(x["views"] or "")}</td></tr>'
                      for i, x in enumerate(EPS[:10]))
        return header("hd sm") + f'<table class="tbl"><thead><tr><th>Episódio</th><th>Duração / progresso</th><th class="r">Visualizações</th></tr></thead><tbody>{trs}</tbody></table>'
    x = EPS[0]
    hero = (f'<div class="hero"><img src="{e(x["img"])}"><div><small>Episódio mais recente · {e(P["title"])}</small><h1>{e(x["title"])}</h1>'
            f'<p>{e(x["desc"])}</p><div class="st"><span class="dur">{e(x["dur"])}</span><span class="v">{e(x["views"])}</span></div>'
            f'<div class="acts"><button class="cta">Tocar episódio</button><button class="ghost">Salvar para mais tarde</button></div></div></div>')
    return hero + f'<h2 class="mt">Episódios anteriores</h2><ol class="eps">{"".join(row(i + 1, y, False) for i, y in enumerate(EPS[1:5]))}</ol>'


EXTRA = """
.acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.acts button{white-space:nowrap}.cta{background:#F0CF9C;color:#2C2315;font-weight:800;padding:9px 18px;border-radius:20px}
.ghost{border:1px solid rgba(240,207,156,.45);padding:9px 15px;border-radius:20px;font-weight:600}.mt{margin-top:18px}
.hd{display:grid;grid-template-columns:190px minmax(0,1fr);gap:26px;align-items:end;margin-top:6px}.cv{width:190px;height:190px;border-radius:14px;object-fit:cover;display:block}
.meta small,.fix small,.hero small,.cont small{color:#F0CF9C;font-weight:700}.meta h1{font:800 50px/1 Manrope;letter-spacing:-1.4px;margin:6px 0 8px}.ds{color:#C8BFB0;font-size:13.5px;line-height:1.5}
.hd.sm{grid-template-columns:130px minmax(0,1fr)}.hd.sm .cv{width:130px;height:130px}.hd.sm h1{font-size:38px}.hd.sm .ds{display:none}
.blur{position:relative;margin:-8px -28px 0;padding:28px 28px 22px;overflow:hidden}.bg{position:absolute;inset:-40px;background-size:cover;background-position:center;filter:blur(38px) saturate(1.2);opacity:.55}
.blur::after{content:"";position:absolute;inset:0;background:linear-gradient(0deg,#2C2315 2%,rgba(44,35,21,.25))}.blur .hd{position:relative;z-index:1}
.eps{list-style:none;display:grid;gap:6px}.ep{display:grid;grid-template-columns:120px minmax(0,1fr) 30px;gap:14px;align-items:center;padding:8px;border-radius:12px}
.ep.inprog{background:rgba(240,207,156,.08)}.ep img{width:120px;height:68px;border-radius:8px;object-fit:cover}.ep b{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ep p{color:#C8BFB0;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:2px}.st{display:flex;align-items:center;gap:12px;margin-top:6px;font-size:12.5px;color:#C8BFB0}
.pb{width:110px;height:4px;border-radius:2px;background:rgba(255,255,255,.15);display:inline-block;position:relative}.pb i{position:absolute;inset:0 auto 0 0;background:#F0CF9C;border-radius:2px}
.pb.big{width:100%;height:5px;margin:10px 0 14px;display:block}.left{color:#F0CF9C;font-weight:600;white-space:nowrap}.done{color:#9FD39A;font-weight:600}.more{color:#C8BFB0;display:grid;place-items:center}.i.s{width:18px;height:18px}
.vgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}.th{position:relative}.th img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:12px;display:block}
.th em{position:absolute;right:8px;bottom:8px;font-style:normal;font-size:12px;font-weight:700;background:rgba(26,21,14,.85);padding:2px 7px;border-radius:6px}
.pbv{position:absolute;left:0;right:0;bottom:0;height:4px;background:rgba(255,255,255,.2);border-radius:0 0 12px 12px;overflow:hidden}.pbv i{position:absolute;inset:0 auto 0 0;background:#F0CF9C}
.vc figcaption{padding-top:8px}.vc b{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-size:14px}.vc span{color:#C8BFB0;font-size:12.5px}
.cont{display:grid;grid-template-columns:240px minmax(0,1fr);gap:22px;margin-top:20px;padding:18px;border-radius:16px;background:rgba(240,207,156,.08)}
.cont img{width:240px;aspect-ratio:16/9;object-fit:cover;border-radius:12px}.cont b{display:block;font:800 20px Manrope;margin:4px 0 2px}
.fix{display:grid;grid-template-columns:240px minmax(0,1fr);gap:26px;margin-top:6px}.fix .cv{width:240px;height:240px;margin-bottom:14px}.fix h1{font:800 32px Manrope;margin:4px 0 8px}
.fix .ep{grid-template-columns:100px minmax(0,1fr) 26px}.fix .ep img{width:100px;height:56px}
.tbl{width:100%;border-collapse:collapse;margin-top:18px;font-size:14px;table-layout:fixed}.tbl th{text-align:left;color:#C8BFB0;font-weight:600;font-size:13px;padding:6px 10px;border-bottom:1px solid rgba(240,207,156,.18)}
.tbl td{padding:9px 10px;color:#C8BFB0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tbl .t{color:#F6EFE3;font-weight:600;width:58%}.tbl .r{text-align:right;width:150px}.tbl td .pb{margin-left:10px}
.hero{display:grid;grid-template-columns:360px minmax(0,1fr);gap:26px;margin-top:6px;align-items:center}.hero img{width:360px;aspect-ratio:16/9;object-fit:cover;border-radius:16px}
.hero h1{font:800 30px/1.1 Manrope;letter-spacing:-.5px;margin:6px 0 8px}.hero p{color:#C8BFB0;font-size:13.5px;line-height:1.5}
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
