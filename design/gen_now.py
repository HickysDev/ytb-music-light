"""6 organizações da tela Tocando agora (letra real sincronizada), na moldura C."""
import bisect
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

N = json.load(open(Path(__file__).with_name("data_now.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "now"
OUT.mkdir(exist_ok=True)
e, ic = H.e, H.ic
NOW, LINES = N["now"], N["lines"]
POS = 102_000  # 1:42, igual à barra do player
ACTIVE = bisect.bisect_right([l["t"] for l in LINES], POS) - 1
while ACTIVE < len(LINES) - 1 and not any(c.isalpha() for c in LINES[ACTIVE]["text"]):
    ACTIVE += 1  # pula trecho instrumental para mostrar uma linha cantada
POS = LINES[ACTIVE]["t"] + 1200
POS_TXT = f"{POS // 60000}:{POS // 1000 % 60:02d}"
BIG = N["big"]


def lyr(cls="ly", before=3, after=8):
    out = []
    for i in range(max(0, ACTIVE - before), min(len(LINES), ACTIVE + after)):
        st = "on" if i == ACTIVE else ("past" if i < ACTIVE else "")
        out.append(f'<p class="{st}">{e(LINES[i]["text"])}</p>')
    return f'<div class="{cls}">' + "".join(out) + f'<small class="src">{e(N["source"])}</small></div>'


def info(cls="inf"):
    return (f'<div class="{cls}"><h1>{e(NOW["title"])}</h1><p>{e(NOW["artist"])} · {e(NOW["album"] or "")}</p>'
            f'<div class="ia"><button class="ghost sm">{ic("like")}</button><button class="ghost sm">Ir para o artista</button>'
            f'<button class="ghost sm">Iniciar rádio</button></div></div>')


def closebtn():
    return '<button class="close">Fechar (Esc)</button>'


def queue_mini(n=6):
    return '<ul class="qm">' + "".join(
        f'<li><img src="{e(q["img"])}"><div><b>{e(q["title"])}</b><span>{e(q["artist"])}</span></div></li>' for q in N["queue"][1:n + 1]) + "</ul>"


def layout(n):
    if n == 1:
        return (f'{closebtn()}<div class="s1"><div><img class="cv" src="{e(BIG)}">{info()}</div>{lyr()}</div>')
    if n == 2:
        k = [LINES[i]["text"] for i in (ACTIVE - 1, ACTIVE, ACTIVE + 1)]
        return (f'<div class="imm"><div class="bg" style="background-image:url(\'{e(BIG)}\')"></div>{closebtn()}'
                f'<img class="cv" src="{e(BIG)}"><h1>{e(NOW["title"])}</h1><p class="ar">{e(NOW["artist"])}</p>'
                f'<div class="kar"><p class="past">{e(k[0])}</p><p class="on">{e(k[1])}</p><p>{e(k[2])}</p></div></div>')
    if n == 3:
        return (f'<div class="focus">{closebtn()}<div class="mini"><img src="{e(NOW["img"])}"><div><b>{e(NOW["title"])}</b>'
                f'<span>{e(NOW["artist"])}</span></div></div>{lyr("ly big", 2, 6)}</div>')
    if n == 4:
        return (f'{closebtn()}<div class="s4"><div><img class="cv m" src="{e(BIG)}">{info()}</div>{lyr("ly mid", 3, 9)}'
                f'<aside><h2>A seguir</h2>{queue_mini(7)}</aside></div>')
    if n == 5:
        return (f'{closebtn()}<div class="s5"><div class="disc"><div class="grooves"></div><img src="{e(BIG)}"><i></i></div>'
                f'<div>{info("inf left")}{lyr("ly mid", 2, 6)}</div></div>')
    tabs = '<div class="seg"><a class="on">Letra</a><a>A seguir</a><a>Relacionados</a><a>Créditos</a></div>'
    return (f'{closebtn()}<div class="s6"><div><img class="cv" src="{e(BIG)}">{info()}</div><div class="lcard">{tabs}{lyr("ly mid", 3, 7)}</div></div>')


EXTRA = """
body.nopanel{grid-template-columns:var(--sw,210px) 1fr 0}body.nopanel .panel{display:none}
.close{border:1px solid rgba(240,207,156,.35);padding:6px 14px;border-radius:16px;font-weight:600;font-size:13px;color:#C8BFB0;margin-top:4px}
.ghost{border:1px solid rgba(240,207,156,.45);padding:8px 14px;border-radius:18px;font-weight:600;white-space:nowrap}.ghost.sm{padding:6px 12px;font-size:13px;display:inline-flex;align-items:center}
.ghost.sm .i{width:16px;height:16px}.ia{display:flex;gap:8px;margin-top:12px;flex-wrap:wrap}
.cv{width:360px;height:360px;border-radius:18px;object-fit:cover;display:block;box-shadow:0 18px 40px rgba(0,0,0,.35)}
.inf h1{font:800 34px/1.1 Manrope;letter-spacing:-.8px;margin-top:18px}.inf p{color:#C8BFB0;margin-top:4px}
.ly p{font:800 24px/1.35 Manrope;color:rgba(246,239,227,.38);margin:6px 0}.ly p.past{color:rgba(246,239,227,.22)}.ly p.on{color:#F6EFE3}
.ly .src{display:block;color:#C8BFB0;font-size:12px;margin-top:14px}
.s1{display:grid;grid-template-columns:360px minmax(0,1fr);gap:44px;margin-top:14px;align-items:start}
.imm{position:relative;margin:-8px -28px -24px;height:calc(100% + 32px);display:flex;flex-direction:column;align-items:center;padding:16px 28px;overflow:hidden;text-align:center}
.imm .bg{position:absolute;inset:-60px;background-size:cover;background-position:center;filter:blur(50px) saturate(1.3);opacity:.6;z-index:0}
.imm::after{content:"";position:absolute;inset:0;background:linear-gradient(0deg,rgba(26,21,14,.9),rgba(26,21,14,.35));z-index:0}.imm>*{position:relative;z-index:1}
.imm .close{align-self:flex-start}.imm .cv{width:300px;height:300px;margin-top:4px}.imm h1{font:800 34px Manrope;margin-top:16px}.ar{color:#E6DCCB}
.kar{margin-top:14px}.kar p{font:800 20px/1.4 Manrope;color:rgba(246,239,227,.45)}.kar p.on{font-size:30px;color:#F6EFE3}.kar p.past{color:rgba(246,239,227,.28)}
.focus{display:flex;flex-direction:column;height:100%}.focus .close{align-self:flex-start}.mini{display:flex;gap:12px;align-items:center;margin:14px 0 6px}.mini img{width:52px;height:52px;border-radius:8px}
.mini b,.mini span{display:block}.mini span{color:#C8BFB0;font-size:13px}.ly.big{text-align:center;margin-top:8px}.ly.big p{font-size:30px;margin:10px 0}.ly.big p.on{font-size:42px;letter-spacing:-.8px}
.s4{display:grid;grid-template-columns:280px minmax(0,1fr) 260px;gap:30px;margin-top:14px}.cv.m{width:280px;height:280px}.s4 .inf h1{font-size:28px}
.ly.mid p{font-size:21px;margin:5px 0}.s4 aside h2{font:700 17px Manrope;margin-bottom:8px}
.qm{list-style:none;display:grid;gap:4px}.qm li{display:grid;grid-template-columns:44px minmax(0,1fr);gap:10px;align-items:center;padding:5px;border-radius:8px}
.qm img{width:44px;height:44px;border-radius:6px;object-fit:cover}.qm b,.qm span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.qm span{color:#C8BFB0;font-size:12.5px}
.s5{display:grid;grid-template-columns:400px minmax(0,1fr);gap:40px;margin-top:14px;align-items:center}
.disc{position:relative;width:390px;height:390px;border-radius:50%;background:#110d08;box-shadow:0 18px 40px rgba(0,0,0,.4)}
.grooves{position:absolute;inset:0;border-radius:50%;background:repeating-radial-gradient(circle,#15100a 0 2px,#1f1810 2px 4px)}
.disc img{position:absolute;inset:95px;width:200px;height:200px;border-radius:50%;object-fit:cover}.disc i{position:absolute;left:187px;top:187px;width:16px;height:16px;border-radius:50%;background:#1a150e}
.inf.left h1{margin-top:0}.s5 .ly{margin-top:16px}
.s6{display:grid;grid-template-columns:330px minmax(0,1fr);gap:32px;margin-top:14px}.s6 .cv{width:330px;height:330px}
.lcard{background:rgba(0,0,0,.22);border-radius:18px;padding:16px 22px;min-width:0}.seg{display:inline-flex;gap:4px;padding:4px;border-radius:14px;background:rgba(0,0,0,.25);margin-bottom:10px}
.seg a{padding:7px 14px;border-radius:10px;color:#C8BFB0;font-weight:600;font-size:13.5px;white-space:nowrap}.seg a.on{background:#F0CF9C;color:#2C2315}
"""


def page(n):
    nopanel = n in (2, 3, 4)
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{H.BASE}{H.THEMES["C"]}{EXTRA}</style></head><body class="{"nopanel" if nopanel else ""}">
{H.sidebar("C", "none")}{H.topbar()}<main>{layout(n)}</main>{H.queue_panel()}{H.player("C").replace('<time>1:42</time>', f'<time>{POS_TXT}</time>')}</body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok", ACTIVE, LINES[ACTIVE]["text"])
