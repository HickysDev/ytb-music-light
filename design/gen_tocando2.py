"""6 versões da tela Tocando agora no estilo do YouTube Music (capa grande + painel A seguir/Letra/Relacionados)."""
import bisect
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

N = json.load(open(Path(__file__).with_name("data_now.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "tocando2"
OUT.mkdir(exist_ok=True)
e, ic = H.e, H.ic
NOW, LINES, Q, BIG = N["now"], N["lines"], N["queue"], N["big"]
POS = 102_000
ACTIVE = bisect.bisect_right([ln["t"] for ln in LINES], POS) - 1
while ACTIVE < len(LINES) - 1 and not any(c.isalpha() for c in LINES[ACTIVE]["text"]):
    ACTIVE += 1


def tabs(active="A seguir", style="under"):
    return f'<div class="tb {style}">' + "".join(
        f'<a class="{"on" if t == active else ""}">{t}</a>' for t in ("A seguir", "Letra", "Relacionados")) + "</div>"


def upnext(n=8):
    rows = "".join(f'<li class="{"cur" if i == 0 else ""}"><img src="{e(q["img"])}"><div><b>{e(q["title"])}</b>'
                   f'<span>{e(q["artist"])}</span></div><time>{q["dur"]}</time></li>' for i, q in enumerate(Q[:n]))
    return (f'<div class="qh"><b>Tocando de</b><span>Legião Urbana · Rádio</span></div>'
            f'<div class="auto"><span>Reprodução automática</span><i class="tg"></i></div>'
            f'<div class="chipsq"><a class="on">Tudo</a><a>Descobrir</a><a>Populares</a><a>Mais calmas</a></div>'
            f'<ul class="ql">{rows}</ul>')


def lyrics(before=3, after=8):
    out = []
    for i in range(max(0, ACTIVE - before), min(len(LINES), ACTIVE + after)):
        out.append(f'<p class="{"on" if i == ACTIVE else ("past" if i < ACTIVE else "")}">{e(LINES[i]["text"])}</p>')
    return '<div class="lyr">' + "".join(out) + f'<small>{e(N["source"])}</small></div>'


def info(center=False):
    return (f'<div class="inf{" c" if center else ""}"><h1>{e(NOW["title"])}</h1><p>{e(NOW["artist"])} · {e(NOW["album"])}</p>'
            f'<div class="acts"><button>{ic("like")}</button><button>{ic("save")}</button>'
            f'<button class="pill">Iniciar rádio</button><button class="pill">Ir para o artista</button></div></div>')


def closebtn():
    return f'<button class="close">{ic("back")}Voltar</button>'


def panel(content, cls=""):
    return f'<aside class="np2 {cls}">{content}</aside>'


def layout(n):
    if n == 1:   # fiel ao YouTube Music
        return (f'<div class="v1">{closebtn()}<div class="stage"><img class="cv" src="{e(BIG)}"></div>'
                f'{panel(tabs() + upnext())}</div>')
    if n == 2:   # fundo desfocado da capa, painel de vidro
        return (f'<div class="v2"><div class="bg" style="background-image:url(\'{e(BIG)}\')"></div>{closebtn()}'
                f'<div class="stage"><img class="cv" src="{e(BIG)}">{info(True)}</div>{panel(tabs(style="pill") + upnext(), "glass")}</div>')
    if n == 3:   # capa + informações e ações embaixo
        return (f'<div class="v1">{closebtn()}<div class="stage col"><img class="cv m" src="{e(BIG)}">{info(True)}</div>'
                f'{panel(tabs(style="pill") + upnext())}</div>')
    if n == 4:   # aba Letra aberta ao lado da capa
        return (f'<div class="v1">{closebtn()}<div class="stage col"><img class="cv m" src="{e(BIG)}">{info(True)}</div>'
                f'{panel(tabs("Letra") + lyrics())}</div>')
    if n == 5:   # capa sangrando metade da tela
        return (f'<div class="v5"><div class="half" style="background-image:url(\'{e(BIG)}\')"><div class="fade"></div>'
                f'{closebtn()}<div class="cap"><h1>{e(NOW["title"])}</h1><p>{e(NOW["artist"])}</p></div></div>'
                f'{panel(tabs() + upnext(9), "flat")}</div>')
    # 6: capa com controles grandes embaixo (dispensa olhar a barra)
    ctl = (f'<div class="bigctl"><div class="pr"><time>1:42</time><div class="bar"><span style="width:34%"></span></div>'
           f'<time>5:03</time></div><div class="bb"><button>{ic("shuffle")}</button><button>{ic("prev")}</button>'
           f'<button class="pp">{ic("pause")}</button><button>{ic("next")}</button><button>{ic("repeat")}</button></div></div>')
    return (f'<div class="v1">{closebtn()}<div class="stage col"><img class="cv s" src="{e(BIG)}">'
            f'<h1 class="t6">{e(NOW["title"])}</h1><p class="a6">{e(NOW["artist"])}</p>{ctl}</div>'
            f'{panel(tabs(style="pill") + upnext())}</div>')


EXTRA = """
body{grid-template-columns:var(--sw,210px) 1fr 0}.panel{display:none}main{padding:0;position:relative}
.close{display:inline-flex;align-items:center;gap:6px;position:absolute;left:24px;top:10px;z-index:3;padding:6px 14px 6px 10px;
border-radius:16px;border:1px solid rgba(240,207,156,.35);color:#E6DCCB;font-weight:600;font-size:13px}.close .i{width:16px;height:16px}
.v1,.v2,.v5{position:relative;display:grid;grid-template-columns:minmax(0,1fr) 400px;height:100%}
.stage{display:grid;place-items:center;padding:40px 30px 20px}.stage.col{display:flex;flex-direction:column;align-items:center;justify-content:center}
.cv{width:470px;height:470px;border-radius:12px;object-fit:cover;box-shadow:0 24px 60px rgba(0,0,0,.45)}.cv.m{width:390px;height:390px}.cv.s{width:340px;height:340px}
.inf{margin-top:20px;max-width:520px}.inf.c{text-align:center}.inf h1{font:800 30px/1.15 Manrope;letter-spacing:-.6px}.inf p{color:#C8BFB0;margin-top:4px}
.acts{display:flex;gap:8px;justify-content:center;margin-top:14px}.acts button{height:34px;min-width:34px;display:grid;place-items:center;border-radius:17px;
background:rgba(255,255,255,.08)}.acts .pill{padding:0 14px;font-weight:600;font-size:13px}.acts .i{width:17px;height:17px}
.np2{display:flex;flex-direction:column;min-height:0;background:rgba(0,0,0,.22);padding:8px 14px 0;border-radius:18px 0 0 0}
.np2.glass{background:rgba(20,16,10,.45);backdrop-filter:blur(18px);border-left:1px solid rgba(255,255,255,.06)}.np2.flat{border-radius:0}
.tb{display:flex;gap:2px;margin-bottom:10px}.tb.under{border-bottom:1px solid rgba(255,255,255,.1)}
.tb.under a{flex:1;text-align:center;padding:12px 4px;font-weight:700;font-size:13.5px;letter-spacing:.4px;color:#9C927F;text-transform:uppercase}
.tb.under a.on{color:#F6EFE3;box-shadow:inset 0 -2px 0 #F0CF9C}
.tb.pill{background:rgba(0,0,0,.25);border-radius:14px;padding:4px;margin-top:6px}.tb.pill a{flex:1;text-align:center;padding:7px;border-radius:10px;
font-weight:600;font-size:13.5px;color:#C8BFB0}.tb.pill a.on{background:#F0CF9C;color:#2C2315}
.qh{display:flex;flex-direction:column;padding:2px 6px}.qh b{font-size:12px;color:#9C927F;font-weight:600}.qh span{font-weight:700}
.auto{display:flex;justify-content:space-between;align-items:center;padding:10px 6px;font-weight:600;font-size:13.5px}
.tg{width:36px;height:20px;border-radius:10px;background:#F0CF9C;position:relative}.tg::after{content:"";position:absolute;right:3px;top:3px;width:14px;height:14px;border-radius:50%;background:#2C2315}
.chipsq{display:flex;gap:6px;padding:0 4px 8px;overflow:hidden}.chipsq a{white-space:nowrap;padding:5px 11px;border-radius:14px;background:rgba(255,255,255,.08);font-size:12.5px;font-weight:600}
.chipsq a.on{background:#F6EFE3;color:#2C2315}
.ql{list-style:none;overflow:hidden;flex:1}.ql li{display:grid;grid-template-columns:44px minmax(0,1fr) auto;gap:11px;align-items:center;padding:6px;border-radius:8px}
.ql li.cur{background:rgba(240,207,156,.14)}.ql img{width:44px;height:44px;border-radius:6px;object-fit:cover}
.ql b,.ql span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.ql b{font-size:14px}.ql span,.ql time{color:#C8BFB0;font-size:12.5px}
.lyr{overflow:hidden;padding:4px 8px}.lyr p{font:800 20px/1.4 Manrope;color:rgba(246,239,227,.4);margin:5px 0}.lyr p.past{color:rgba(246,239,227,.22)}
.lyr p.on{color:#F6EFE3;font-size:23px}.lyr small{color:#9C927F;font-size:12px}
.v2 .bg{position:absolute;inset:-80px;background-size:cover;background-position:center;filter:blur(60px) saturate(1.4);opacity:.55;z-index:0}
.v2::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(26,21,14,.25),rgba(26,21,14,.8));z-index:0}
.v2>*{position:relative;z-index:1}.v2>.close{position:absolute;z-index:3}.v2 .stage{display:flex;flex-direction:column;align-items:center;justify-content:center}
.v2 .cv{width:400px;height:400px}
.half{position:relative;background-size:cover;background-position:center}.fade{position:absolute;inset:0;background:linear-gradient(90deg,rgba(26,21,14,0) 40%,rgba(26,21,14,.95)),
linear-gradient(0deg,rgba(26,21,14,.85),rgba(26,21,14,0) 45%)}.cap{position:absolute;left:30px;bottom:26px}.cap h1{font:800 44px Manrope;letter-spacing:-1px}.cap p{color:#E6DCCB;font-size:18px}
.t6{font:800 28px Manrope;margin-top:18px}.a6{color:#C8BFB0}.bigctl{width:420px;margin-top:14px}.pr{display:flex;gap:10px;align-items:center}
.pr time{font-size:12px;color:#C8BFB0}.bb{display:flex;justify-content:center;gap:18px;align-items:center;margin-top:10px}.bb button{width:40px;height:40px;display:grid;place-items:center}
.bb .pp{width:58px;height:58px;border-radius:50%;background:#F6EFE3;color:#2C2315}.bb .i{width:22px;height:22px}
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
