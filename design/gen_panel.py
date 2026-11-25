"""6 versões do painel lateral (A seguir / Letra / Relacionados), na moldura C com o Início ao fundo."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

N = json.load(open(Path(__file__).with_name("data_now.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "panel"
OUT.mkdir(exist_ok=True)
e, ic = H.e, H.ic
Q, NOW = N["queue"], N["now"]


def li(q, cur=False, artist=True, dur=True):
    a = f'<span>{e(q["artist"])}</span>' if artist else ""
    d = f'<time>{q["dur"]}</time>' if dur else ""
    return f'<li class="{"cur" if cur else ""}"><img src="{e(q["img"])}"><div><b>{e(q["title"])}</b>{a}</div>{d}</li>'


def tabs(style="pill", active="A seguir"):
    return f'<div class="tabs {style}">' + "".join(f'<a class="{"on" if t == active else ""}">{t}</a>' for t in ("A seguir", "Letra", "Relacionados")) + "</div>"


def tools():
    return '<div class="qt"><span>9 faixas · 38 min</span><a>Salvar como playlist</a><a>Limpar</a></div>'


def panel(n):
    rest = "".join(li(q) for q in Q[1:9])
    if n == 1:
        return f'<aside class="panel p1">{tabs()}{tools()}<ul class="q">{li(Q[0], True)}{rest}</ul></aside>'
    if n == 2:
        return (f'<aside class="panel p2"><div class="nowc"><img src="{e(NOW["img"])}"><div><small>Tocando agora</small><b>{e(NOW["title"])}</b>'
                f'<span>{e(NOW["artist"])}</span></div></div>{tabs("line")}<ul class="q">{rest}</ul></aside>')
    if n == 3:
        mine = "".join(li(q) for q in Q[1:3])
        radio = "".join(li(q) for q in Q[3:9])
        return (f'<aside class="panel p3">{tabs("line")}<p class="src">Tocando de <b>Rádio · Tempo Perdido</b></p>'
                f'<ul class="q">{li(Q[0], True)}</ul><h4>Adicionadas por você</h4><ul class="q">{mine}</ul>'
                f'<h4>A seguir no rádio</h4><ul class="q">{radio}</ul></aside>')
    if n == 4:
        rail = "".join(f'<a class="{"on" if i == 0 else ""}" title="{t}">{ic(k)}</a>' for i, (k, t) in enumerate((("queue", "A seguir"), ("like", "Letra"), ("explore", "Relacionados"))))
        return f'<aside class="panel p4"><nav class="rail">{rail}</nav><div><h3>A seguir</h3>{tools()}<ul class="q">{li(Q[0], True)}{rest}</ul></div></aside>'
    if n == 5:
        return f'<aside class="panel p5"><div class="fl">{tabs()}<ul class="q">{li(Q[0], True)}{rest}</ul></div></aside>'
    return f'<aside class="panel p6">{tabs("mini")}<ul class="q">{li(Q[0], True, False, False)}{"".join(li(q, False, False, False) for q in Q[1:11])}</ul></aside>'


EXTRA = """
.panel .tabs{display:flex;gap:4px;padding:14px 14px 8px}.tabs.pill a{border-radius:14px}.tabs.pill a.on{background:#F0CF9C;color:#2C2315;font-weight:700}
.tabs.line{border-bottom:1px solid rgba(240,207,156,.15);padding-bottom:0}.tabs.line a{border-bottom:2px solid transparent;border-radius:0;padding:8px 12px}.tabs.line a.on{border-color:#F0CF9C;color:#F6EFE3;font-weight:700;background:none}
.qt{display:flex;align-items:center;gap:12px;padding:4px 18px 6px;font-size:12.5px;color:#C8BFB0}.qt span{flex:1}.qt a{color:#F0CF9C;font-weight:700}
.q li.cur{background:rgba(240,207,156,.14)}.q li.cur b{color:#F0CF9C}
.nowc{display:grid;grid-template-columns:96px minmax(0,1fr);gap:14px;align-items:center;margin:14px 14px 6px;padding:12px;border-radius:16px;background:rgba(240,207,156,.1)}
.nowc img{width:96px;height:96px;border-radius:12px;object-fit:cover}.nowc small{color:#F0CF9C;font-weight:700}.nowc b{display:block;font-size:17px;margin:2px 0}.nowc span{color:#C8BFB0;font-size:13px}
.src{padding:10px 18px 2px;color:#C8BFB0;font-size:12.5px}.src b{color:#F6EFE3}.p3 h4{padding:10px 18px 0;font:700 13px Manrope;color:#F0CF9C}
.p4{flex-direction:row!important}.rail{display:flex;flex-direction:column;gap:6px;padding:14px 6px;border-right:1px solid rgba(240,207,156,.12)}
.rail a{width:38px;height:38px;border-radius:10px;display:grid;place-items:center;color:#C8BFB0}.rail a.on{background:#F0CF9C;color:#2C2315}.p4>div{flex:1;min-width:0}
.p4 h3{font:800 18px Manrope;padding:16px 18px 2px}
.p5{background:transparent!important;padding:10px 12px 10px 0}.fl{height:100%;border-radius:20px;background:rgba(0,0,0,.3);box-shadow:0 10px 30px rgba(0,0,0,.25);overflow:hidden;display:flex;flex-direction:column}
.tabs.mini a{padding:5px 9px;font-size:12px}.tabs.mini a.on{background:none;color:#F0CF9C;font-weight:700;border-bottom:2px solid #F0CF9C;border-radius:0}.p6 .q li{grid-template-columns:38px minmax(0,1fr);padding:5px 6px}.p6 .q img{width:38px;height:38px}
"""


def page(n):
    narrow = n == 6
    body_style = ' style="--pw:250px"' if narrow else ""
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{H.BASE}{H.THEMES["C"]}{EXTRA}</style></head><body{body_style}>
{H.sidebar("C", "home")}{H.topbar()}<main>{H.main_content("C")}</main>{panel(n)}{H.player("C")}</body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok")
