"""6 versões da barra do player (inferior), na paleta "Capa viva"."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

N = json.load(open(Path(__file__).with_name("data_now.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "barra"
OUT.mkdir(exist_ok=True)
e = H.e
IMG = N["now"]["img"]
TITLE, ARTIST, ALBUM = "トキメキAbout you - Tokimeki about you", "HANABIE.", "HOT TOPIC"
POS, DUR, PCT = "0:12", "3:19", 6

P = {
    "play": '<path d="M7 4.5v15l13-7.5z" fill="currentColor" stroke="none"/>',
    "pause": '<path d="M7 4h3.5v16H7zM13.5 4H17v16h-3.5z" fill="currentColor" stroke="none"/>',
    "prev": '<path d="M18 5v14L8 12z" fill="currentColor" stroke="none"/><path d="M6 5v14"/>',
    "next": '<path d="M6 5v14l10-7z" fill="currentColor" stroke="none"/><path d="M18 5v14"/>',
    "shuffle": H.ICONS["shuffle"], "repeat": '<path d="M17 3l3 3-3 3M4 11V9a3 3 0 0 1 3-3h13M7 21l-3-3 3-3M20 13v2a3 3 0 0 1-3 3H4"/>',
    "like": H.ICONS["like"], "dislike": '<g transform="translate(0 24) scale(1 -1)">' + H.ICONS["like"] + '</g>',
    "more": '<circle cx="12" cy="5" r="1.6" fill="currentColor"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/><circle cx="12" cy="19" r="1.6" fill="currentColor"/>',
    "volume": H.ICONS["volume"], "queue": H.ICONS["queue"], "timer": H.ICONS["timer"],
    "mini": '<rect x="3" y="5" width="18" height="14" rx="2"/><rect x="12" y="12" width="7" height="5" rx="1" fill="currentColor"/>',
    "lyrics": '<path d="M5 7h14M5 12h10M5 17h7"/>', "up": '<path d="m6 15 6-6 6 6"/>',
}


def ic(n, s=20, cls=""):
    return (f'<svg class="{cls}" width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{P[n]}</svg>')


def btn(n, s=20, cls="b"):
    return f'<button class="{cls}">{ic(n, s)}</button>'


def bar(cls="pb"):
    return f'<div class="{cls}"><span style="width:{PCT}%"></span><i style="left:{PCT}%"></i></div>'


def info(extra="", cls="inf"):
    return (f'<div class="{cls}"><b>{e(TITLE)}</b><span><a>{e(ARTIST)}</a> • <a>{e(ALBUM)}</a> • 2025</span>{extra}</div>')


def variant(n):
    if n == 1:  # YouTube Music: barra de tempo fina no topo, de ponta a ponta
        return (f'<footer class="v1">{bar("pb top")}<div class="row">'
                f'<div class="l">{btn("prev", 22)}<button class="pp">{ic("pause", 26)}</button>{btn("next", 22)}'
                f'<span class="t">{POS} / {DUR}</span></div>'
                f'<div class="c"><img src="{e(IMG)}">{info()}<div class="rate">{btn("dislike")}{btn("like")}{btn("more")}</div></div>'
                f'<div class="r">{btn("volume")}{btn("repeat")}{btn("shuffle")}{btn("up")}</div></div></footer>')
    if n == 2:  # a de hoje, arrumada: hierarquia clara e menos ícones soltos
        return (f'<footer class="v2"><div class="l"><img src="{e(IMG)}">{info()}{btn("like", 18, "b sm")}</div>'
                f'<div class="c"><div class="ctl">{btn("shuffle", 18, "b sm")}{btn("prev", 22)}<button class="pp w">{ic("pause", 22)}</button>'
                f'{btn("next", 22)}{btn("repeat", 18, "b sm")}</div><div class="prog"><time>{POS}</time>{bar()}<time>{DUR}</time></div></div>'
                f'<div class="r">{btn("lyrics", 18, "b sm")}{btn("queue", 18, "b sm")}{btn("mini", 18, "b sm")}'
                f'{btn("volume", 18, "b sm")}<div class="vol"><span style="width:70%"></span></div></div></footer>')
    if n == 3:  # cartão flutuante (pílula) acima do fundo
        return (f'<div class="float"><footer class="v3"><img src="{e(IMG)}">{info(cls="inf one")}'
                f'<div class="ctl">{btn("prev", 20)}<button class="pp w">{ic("pause", 20)}</button>{btn("next", 20)}</div>'
                f'<div class="prog mid"><time>{POS}</time>{bar()}<time>{DUR}</time></div>'
                f'<div class="r">{btn("like", 18, "b sm")}{btn("queue", 18, "b sm")}{btn("volume", 18, "b sm")}{btn("more", 18, "b sm")}</div>'
                f'</footer></div>')
    if n == 4:  # a cor da capa invade a barra (degradê), capa e título maiores
        return (f'<footer class="v4"><div class="glow" style="background-image:url(\'{e(IMG)}\')"></div>'
                f'<div class="l"><img class="big" src="{e(IMG)}">{info(cls="inf lg")}</div>'
                f'<div class="c"><div class="ctl">{btn("shuffle", 18, "b sm")}{btn("prev", 24)}<button class="pp w lg">{ic("pause", 26)}</button>'
                f'{btn("next", 24)}{btn("repeat", 18, "b sm")}</div><div class="prog"><time>{POS}</time>{bar()}<time>{DUR}</time></div></div>'
                f'<div class="r">{btn("dislike", 18, "b sm")}{btn("like", 18, "b sm")}{btn("queue", 18, "b sm")}{btn("volume", 18, "b sm")}</div></footer>')
    if n == 5:  # compacta: uma linha baixa, tempo como fio no rodapé, extras no ⋯
        return (f'<footer class="v5"><img src="{e(IMG)}"><div class="inf one"><b>{e(TITLE)}</b><span>{e(ARTIST)}</span></div>'
                f'<div class="ctl">{btn("prev", 18, "b sm")}<button class="pp w sm">{ic("pause", 18)}</button>{btn("next", 18, "b sm")}</div>'
                f'<span class="t">{POS} / {DUR}</span><div class="sp"></div>'
                f'{btn("like", 18, "b sm")}{btn("volume", 18, "b sm")}{btn("queue", 18, "b sm")}{btn("more", 18, "b sm")}'
                f'{bar("pb bottom")}</footer>')
    # 6: dois andares — tempo grande em cima com marcas; tudo o mais embaixo
    return (f'<footer class="v6"><div class="top6"><time>{POS}</time>{bar("pb thick")}<time>{DUR}</time></div>'
            f'<div class="row"><div class="l"><img src="{e(IMG)}">{info()}</div>'
            f'<div class="ctl">{btn("shuffle", 18, "b sm")}{btn("prev", 22)}<button class="pp w">{ic("pause", 22)}</button>{btn("next", 22)}{btn("repeat", 18, "b sm")}</div>'
            f'<div class="r">{btn("dislike", 18, "b sm")}{btn("like", 18, "b sm")}{btn("timer", 18, "b sm")}{btn("queue", 18, "b sm")}'
            f'{btn("volume", 18, "b sm")}<div class="vol"><span style="width:70%"></span></div></div></div></footer>')


CSS = """
*{box-sizing:border-box;margin:0;padding:0}html,body{width:1360px;height:170px;overflow:hidden}
body{background:linear-gradient(160deg,#584321,#2C2315 45%,#1A150E);color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;display:flex;align-items:flex-end}
button{border:0;background:none;color:#F6EFE3;cursor:pointer;display:grid;place-items:center}
.b{width:38px;height:38px;border-radius:50%}.b.sm{width:34px;height:34px;color:#C8BFB0}
.pp{width:46px;height:46px;border-radius:50%;color:#F6EFE3}.pp.w{background:#F6EFE3;color:#1A150E}.pp.lg{width:54px;height:54px}.pp.sm{width:36px;height:36px}
footer{width:100%;position:relative}
img{width:56px;height:56px;border-radius:8px;object-fit:cover;flex:none}
.inf{min-width:0}.inf b{display:block;font-weight:700;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.inf span{display:block;color:#C8BFB0;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.inf a{color:#C8BFB0}.inf.lg b{font-size:17px}.inf.one span{font-size:12.5px}
.pb{position:relative;height:4px;border-radius:2px;background:rgba(255,255,255,.18);flex:1}
.pb span{position:absolute;inset:0 auto 0 0;background:#F0CF9C;border-radius:2px}.pb i{position:absolute;top:50%;width:12px;height:12px;margin:-6px 0 0 -6px;border-radius:50%;background:#F6EFE3}
.prog{display:flex;align-items:center;gap:10px;width:100%}.prog time,.t{font-size:12px;color:#C8BFB0;font-variant-numeric:tabular-nums}
.ctl{display:flex;align-items:center;gap:8px}.vol{width:90px;height:4px;border-radius:2px;background:rgba(255,255,255,.18);position:relative}
.vol span{position:absolute;inset:0 auto 0 0;background:#F6EFE3;border-radius:2px}
.v1{background:#140f0a;height:84px}.v1 .pb.top{position:absolute;top:0;left:0;right:0;height:3px;border-radius:0}.v1 .pb.top i{width:10px;height:10px;margin:-5px 0 0 -5px}
.v1 .row{display:grid;grid-template-columns:330px 1fr 280px;align-items:center;height:100%;padding:0 18px}
.v1 .l,.v1 .r{display:flex;align-items:center;gap:6px}.v1 .r{justify-content:flex-end}.v1 .t{margin-left:10px}
.v1 .c{display:flex;align-items:center;gap:14px;justify-content:center;min-width:0}.v1 .c img{width:46px;height:46px;border-radius:4px}.v1 .rate{display:flex}
.v2{display:grid;grid-template-columns:360px 1fr 360px;align-items:center;gap:24px;height:88px;padding:0 18px;background:rgba(0,0,0,.35)}
.v2 .l{display:flex;align-items:center;gap:12px;min-width:0}.v2 .c{display:flex;flex-direction:column;align-items:center;gap:4px;max-width:620px;justify-self:center;width:100%}
.v2 .r{display:flex;align-items:center;gap:4px;justify-content:flex-end}
.float{width:100%;padding:0 16px 14px}.v3{display:flex;align-items:center;gap:16px;height:72px;padding:0 14px 0 8px;border-radius:36px;
background:rgba(40,32,22,.78);backdrop-filter:blur(18px);border:1px solid rgba(255,255,255,.07);box-shadow:0 14px 34px rgba(0,0,0,.45)}
.v3 img{width:56px;height:56px;border-radius:50%}.v3 .inf{width:230px}.v3 .prog.mid{flex:1}.v3 .r{display:flex}
.v4{height:104px;display:grid;grid-template-columns:400px 1fr 330px;align-items:center;gap:24px;padding:0 22px;overflow:hidden;background:#1A150E}
.v4 .glow{position:absolute;inset:-40px;background-size:cover;background-position:center;filter:blur(40px) saturate(1.5);opacity:.45}
.v4::after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,rgba(26,21,14,.2),rgba(26,21,14,.75) 60%)}.v4>*{position:relative;z-index:1}
.v4 .l{display:flex;align-items:center;gap:14px;min-width:0}.v4 img.big{width:76px;height:76px;border-radius:10px;box-shadow:0 8px 20px rgba(0,0,0,.4)}
.v4 .c{display:flex;flex-direction:column;align-items:center;gap:4px}.v4 .r{display:flex;justify-content:flex-end}
.v5{height:62px;display:flex;align-items:center;gap:12px;padding:0 14px;background:#140f0a}.v5 img{width:42px;height:42px;border-radius:6px}
.v5 .inf{width:260px}.v5 .sp{flex:1}.v5 .pb.bottom{position:absolute;left:0;right:0;bottom:0;height:3px;border-radius:0}.v5 .pb.bottom i{display:none}
.v6{background:rgba(0,0,0,.4);padding:8px 18px 10px}.top6{display:flex;align-items:center;gap:12px}.top6 time{font-size:12px;color:#C8BFB0}
.pb.thick{height:6px;border-radius:3px;background:repeating-linear-gradient(90deg,rgba(255,255,255,.18) 0 calc(10% - 2px),transparent calc(10% - 2px) 10%)}
.v6 .row{display:grid;grid-template-columns:420px 1fr 420px;align-items:center;margin-top:6px}.v6 .l{display:flex;gap:12px;align-items:center;min-width:0}
.v6 .ctl{justify-self:center}.v6 .r{display:flex;align-items:center;justify-content:flex-end;gap:2px}
.tag{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px}
"""


def page(n):
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{CSS}</style></head><body><span class="tag">{n}</span>{variant(n)}</body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok")
