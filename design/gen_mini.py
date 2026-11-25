"""6 versões do Miniplayer, mostradas sobre uma área de trabalho simulada (tamanho real)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

N = json.load(open(Path(__file__).with_name("data_now.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "mini"
OUT.mkdir(exist_ok=True)
e, ic = H.e, H.ic
NOW = N["now"]
IMG = N["big"]
LINE = "Veja o sol dessa manhã tão cinza"


def ctrls(cls="c"):
    return (f'<div class="{cls}"><button>{ic("prev")}</button><button class="pp">{ic("pause")}</button>'
            f'<button>{ic("next")}</button></div>')


def bar(w=34):
    return f'<div class="pr"><span style="width:{w}%"></span></div>'


def tools():
    return f'<div class="tl"><button title="Sempre no topo">{ic("queue")}</button><button title="Voltar à janela principal">{ic("fwd")}</button></div>'


def mini(n):
    if n == 1:
        return (f'<div class="w w1"><img src="{e(IMG)}"><div class="tx"><div class="top"><b>{e(NOW["title"])}</b>{tools()}</div>'
                f'<span>{e(NOW["artist"])}</span><div class="row">{ctrls()}{bar()}</div></div></div>')
    if n == 2:
        return (f'<div class="w w2" style="background-image:linear-gradient(0deg,rgba(26,21,14,.95) 18%,rgba(26,21,14,0) 62%),url(\'{e(IMG)}\')">'
                f'{tools()}<div class="bt"><b>{e(NOW["title"])}</b><span>{e(NOW["artist"])}</span>{bar()}{ctrls()}</div></div>')
    if n == 3:
        return (f'<div class="w w3"><img src="{e(IMG)}"><div class="tx"><b>{e(NOW["title"])}</b><span>{e(NOW["artist"])}</span></div>'
                f'{ctrls()}<div class="ring"></div></div>')
    if n == 4:
        return (f'<div class="w w4">{tools()}<img src="{e(IMG)}"><b>{e(NOW["title"])}</b><span>{e(NOW["artist"])}</span>{bar()}'
                f'<div class="tm"><time>1:44</time><time>5:03</time></div>{ctrls()}</div>')
    if n == 5:
        return (f'<div class="w w5"><div class="hd"><img src="{e(IMG)}"><div class="tx"><b>{e(NOW["title"])}</b><span>{e(NOW["artist"])}</span></div>{tools()}</div>'
                f'<p class="lyr">{e(LINE)}</p><p class="nx">A tempestade que chega é da cor dos teus olhos</p>'
                f'<div class="row">{ctrls()}{bar()}</div></div>')
    return (f'<div class="w w6"><div class="disc"><img src="{e(IMG)}"><i></i></div><div class="arc"></div>'
            f'{ctrls("c round")}<b class="cap">{e(NOW["title"])}</b></div>')


CSS = """*{box-sizing:border-box;margin:0;padding:0}html,body{width:760px;height:460px;overflow:hidden}
body{font:14px/1.35 Manrope,sans-serif;color:#F6EFE3;background:
 radial-gradient(ellipse at 20% 10%,#3d5a80 0,transparent 55%),radial-gradient(ellipse at 90% 90%,#5c3d63 0,transparent 50%),#1d2433;position:relative}
.desk{position:absolute;inset:0 0 40px 0}.taskbar{position:absolute;left:0;right:0;bottom:0;height:40px;background:rgba(20,22,28,.92);display:flex;align-items:center;justify-content:center;gap:10px}
.taskbar i{width:26px;height:26px;border-radius:6px;background:rgba(255,255,255,.12)}.taskbar i.app{background:#F0CF9C}
.win{position:absolute;left:40px;top:30px;width:430px;height:280px;border-radius:10px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.1)}
.win::before{content:"";position:absolute;left:14px;top:14px;width:120px;height:10px;border-radius:5px;background:rgba(255,255,255,.18)}
.slot{position:absolute;right:36px;bottom:66px}
button{background:none;border:0;color:inherit;cursor:pointer;display:grid;place-items:center}.i{width:18px;height:18px}
.c{display:flex;align-items:center;gap:6px}.c button{width:30px;height:30px;border-radius:50%}.c .pp{width:36px;height:36px;background:#F6EFE3;color:#2C2315}
.pr{height:4px;border-radius:2px;background:rgba(255,255,255,.18);position:relative;flex:1}.pr span{position:absolute;inset:0 auto 0 0;background:#F0CF9C;border-radius:2px}
.tl{display:flex;gap:2px}.tl button{width:24px;height:24px;border-radius:6px;color:#C8BFB0}.tl .i{width:14px;height:14px}
.w{box-shadow:0 18px 40px rgba(0,0,0,.5);background:linear-gradient(160deg,#584321,#2C2315 55%,#1A150E)}
b{font-weight:800}span{color:#C8BFB0;font-size:12.5px}
.w1{width:380px;height:112px;border-radius:14px;padding:10px;display:grid;grid-template-columns:92px minmax(0,1fr);gap:12px}
.w1 img{width:92px;height:92px;border-radius:10px;object-fit:cover}.w1 .top{display:flex;justify-content:space-between;align-items:center}.w1 b,.w1 span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row{display:flex;align-items:center;gap:10px;margin-top:8px}
.w2{width:260px;height:260px;border-radius:18px;background-size:cover;background-position:center;position:relative;padding:12px;display:flex;flex-direction:column;justify-content:space-between}
.w2 .tl{align-self:flex-end;background:rgba(26,21,14,.55);border-radius:8px}.w2 .bt b,.w2 .bt span{display:block}.w2 .pr{margin:10px 0 8px}.w2 .c{justify-content:center}
.w3{width:330px;height:60px;border-radius:30px;padding:6px 8px 6px 6px;display:grid;grid-template-columns:48px minmax(0,1fr) auto;gap:10px;align-items:center;position:relative;overflow:hidden}
.w3 img{width:48px;height:48px;border-radius:50%;object-fit:cover}.w3 b,.w3 span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.w3 b{font-size:13.5px}
.ring{position:absolute;left:0;right:0;bottom:0;height:3px;background:linear-gradient(90deg,#F0CF9C 34%,rgba(255,255,255,.15) 34%)}
.w4{width:220px;height:340px;border-radius:18px;padding:12px;display:flex;flex-direction:column;align-items:center;position:relative}
.w4 .tl{position:absolute;right:8px;top:8px}.w4 img{width:170px;height:170px;border-radius:12px;object-fit:cover;margin-top:14px}
.w4 b{margin-top:12px}.w4 .pr{width:100%;flex:none;margin-top:12px}.tm{display:flex;justify-content:space-between;width:100%;font-size:11px;color:#C8BFB0;margin:4px 0 6px}
.w5{width:400px;height:170px;border-radius:16px;padding:12px 14px}.w5 .hd{display:grid;grid-template-columns:44px minmax(0,1fr) auto;gap:10px;align-items:center}
.w5 img{width:44px;height:44px;border-radius:8px;object-fit:cover}.w5 b,.w5 span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lyr{font:800 21px Manrope;margin-top:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.nx{color:rgba(246,239,227,.42);font-weight:700;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.w5 .row{margin-top:10px}
.w6{width:260px;height:260px;border-radius:50%;position:relative;display:grid;place-items:center;background:#120e09}
.disc{position:absolute;inset:14px;border-radius:50%;background:repeating-radial-gradient(circle,#15100a 0 2px,#1f1810 2px 4px)}
.disc img{position:absolute;inset:62px;width:108px;height:108px;border-radius:50%;object-fit:cover}.disc i{position:absolute;left:111px;top:111px;width:10px;height:10px;border-radius:50%;background:#120e09}
.arc{position:absolute;inset:3px;border-radius:50%;border:4px solid transparent;border-top-color:#F0CF9C;border-right-color:#F0CF9C;transform:rotate(-30deg)}
.c.round{position:absolute;bottom:22px;background:rgba(26,21,14,.8);border-radius:22px;padding:3px 6px}.cap{position:absolute;top:24px;font-size:12px;background:rgba(26,21,14,.8);padding:3px 10px;border-radius:10px}
"""


def page(n):
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet"><style>{CSS}</style></head>
<body><div class="desk"><div class="win"></div><div class="slot">{mini(n)}</div></div>
<div class="taskbar"><i></i><i></i><i class="app"></i><i></i></div></body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok")
