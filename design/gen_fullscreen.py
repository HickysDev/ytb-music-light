"""4 versões do modo TELA CHEIA do Tocando agora (1920x1080): só o que está tocando, barra de baixo minimalista."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "fullscreen"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_fs.json"), encoding="utf-8"))
IMG = D["img"].replace("w120-h120", "w900-h900")
TITLE, ARTIST, ALBUM = D["title"], "Official HIGE DANdism", D["album"] or "ミックスナッツEP"
FONT = '<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Noto+Sans+JP:wght@500;700&display=block" rel="stylesheet">'

P = {
    "prev": '<path d="M18 5v14L8 12z" fill="currentColor" stroke="none"/><path d="M6 5v14"/>',
    "next": '<path d="M6 5v14l10-7z" fill="currentColor" stroke="none"/><path d="M18 5v14"/>',
    "pause": '<path d="M7 4h3.5v16H7zM13.5 4H17v16h-3.5z" fill="currentColor" stroke="none"/>',
    "vol": '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16 8.5a5 5 0 0 1 0 7"/>',
    "exit": '<path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/>',
    "heart": '<path d="M7 10v11H4V10zM7 10l4-7c1.5 0 2.5 1 2.5 2.5V9h5.2a2 2 0 0 1 2 2.3l-1.3 7.5a2 2 0 0 1-2 1.7H7"/>',
}


def ic(n, s=26):
    return (f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{P[n]}</svg>')


EXIT = f'<button class="exit">{ic("exit", 22)}</button><span class="esc">Esc para sair</span>'


def v1():  # pílula de vidro flutuante, centralizada embaixo
    return (f'<div class="stage"><img class="cov" src="{IMG}"><h1>{TITLE}</h1><p>{ARTIST} · {ALBUM}</p></div>'
            f'<div class="pill"><button class="b">{ic("prev", 22)}</button><button class="b big">{ic("pause", 24)}</button>'
            f'<button class="b">{ic("next", 22)}</button><span class="t">0:07</span><div class="bar"><span style="width:3%"></span><i style="left:3%"></i></div>'
            f'<span class="t">3:34</span><button class="b sm">{ic("vol", 20)}</button></div>{EXIT}')


def v2():  # sem barra: controles sob o título, fio de progresso na borda e tempos nos cantos
    return (f'<div class="stage up"><img class="cov" src="{IMG}"><h1>{TITLE}</h1><p>{ARTIST} · {ALBUM}</p>'
            f'<div class="ctl"><button class="b">{ic("prev", 26)}</button><button class="b big">{ic("pause", 28)}</button>'
            f'<button class="b">{ic("next", 26)}</button></div></div>'
            f'<div class="edge"><span style="width:3%"></span></div><span class="corner l">0:07</span><span class="corner r">3:34</span>{EXIT}')


def v3():  # barra some: aqui está o estado "mouse mexeu" — degradê com a barra completa, some após 3 s
    return (f'<div class="stage"><img class="cov" src="{IMG}"><h1>{TITLE}</h1><p>{ARTIST} · {ALBUM}</p></div>'
            f'<div class="scrim"><div class="bar wide"><span style="width:3%"></span><i style="left:3%"></i></div>'
            f'<div class="row"><div class="l"><button class="b">{ic("prev", 24)}</button><button class="b big">{ic("pause", 26)}</button>'
            f'<button class="b">{ic("next", 24)}</button><span class="t">0:07 / 3:34</span></div>'
            f'<div class="r"><button class="b">{ic("heart", 22)}</button><button class="b">{ic("vol", 22)}</button></div></div></div>'
            f'{EXIT}<span class="hint">Mexa o mouse para mostrar os controles — somem sozinhos em 3 s</span>')


def v4():  # cinema: capa à esquerda, tudo (título, controles, progresso) numa coluna à direita — sem barra embaixo
    return (f'<div class="cine"><img class="cov" src="{IMG}"><div class="info"><span class="kick">TOCANDO AGORA</span>'
            f'<h1>{TITLE}</h1><p>{ARTIST}</p><p class="al">{ALBUM}</p>'
            f'<div class="bar wide thin"><span style="width:3%"></span><i style="left:3%"></i></div>'
            f'<div class="tt"><span>0:07</span><span>3:34</span></div>'
            f'<div class="ctl l"><button class="b">{ic("prev", 26)}</button><button class="b big">{ic("pause", 30)}</button>'
            f'<button class="b">{ic("next", 26)}</button><span class="sp"></span><button class="b sm">{ic("heart", 22)}</button>'
            f'<button class="b sm">{ic("vol", 22)}</button></div></div></div>{EXIT}')


CSS = f"""*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:1920px;height:1080px;overflow:hidden}}
body{{position:relative;color:#F6EFE3;font:16px/1.4 Manrope,'Noto Sans JP',sans-serif;background:#120d08}}
body::before{{content:"";position:absolute;inset:-80px;background:url({IMG}) center/cover;filter:blur(70px) saturate(1.3);opacity:.6}}
body::after{{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(18,13,8,.25),rgba(18,13,8,.78))}}
body>*{{position:relative;z-index:2}}
.tag{{position:absolute;left:24px;top:20px;background:#F0CF9C;color:#2C2315;font:800 15px Manrope;padding:5px 12px;border-radius:12px;z-index:9}}
button{{border:0;background:none;color:#F6EFE3;display:grid;place-items:center;cursor:pointer}}
.stage{{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;padding-bottom:70px}}
.stage.up{{padding-bottom:0}}
.cov{{width:560px;height:560px;border-radius:18px;object-fit:cover;box-shadow:0 30px 80px rgba(0,0,0,.55)}}
h1{{font-size:46px;font-weight:700;margin-top:40px;text-align:center}}
.stage p,.info p{{font-size:20px;color:#D9D2C5;margin-top:6px}}
.exit{{position:absolute;right:28px;top:22px;width:46px;height:46px;border-radius:50%;background:rgba(255,255,255,.10);backdrop-filter:blur(10px)}}
.esc{{position:absolute;right:84px;top:34px;font-size:13px;color:rgba(246,239,227,.55)}}
.b{{width:54px;height:54px;border-radius:50%}}.b.big{{width:68px;height:68px;background:#F6EFE3;color:#1A150E}}.b.sm{{width:44px;height:44px}}
.t{{font:600 14px Manrope;color:#D9D2C5;font-variant-numeric:tabular-nums;white-space:nowrap}}
.bar{{position:relative;flex:1;height:5px;border-radius:3px;background:rgba(255,255,255,.22)}}
.bar span{{position:absolute;inset:0 auto 0 0;background:#F0CF9C;border-radius:3px}}.bar i{{position:absolute;top:50%;width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%;background:#F6EFE3}}
/* 1 */
.pill{{position:absolute;left:50%;bottom:44px;transform:translateX(-50%);width:880px;height:76px;border-radius:38px;display:flex;align-items:center;gap:14px;padding:0 22px;
background:rgba(30,22,14,.55);border:1px solid rgba(255,255,255,.10);backdrop-filter:blur(22px);box-shadow:0 18px 50px rgba(0,0,0,.5)}}
.pill .b{{width:44px;height:44px}}.pill .b.big{{width:52px;height:52px}}.pill .b.sm{{width:36px;height:36px}}
/* 2 */
.ctl{{display:flex;gap:18px;align-items:center;margin-top:34px}}
.edge{{position:absolute;left:0;right:0;bottom:0;height:4px;background:rgba(255,255,255,.14)}}.edge span{{position:absolute;inset:0 auto 0 0;background:#F0CF9C}}
.corner{{position:absolute;bottom:20px;font:600 14px Manrope;color:rgba(246,239,227,.7)}}.corner.l{{left:28px}}.corner.r{{right:28px}}
/* 3 */
.scrim{{position:absolute;left:0;right:0;bottom:0;height:200px;padding:0 48px 34px;display:flex;flex-direction:column;justify-content:flex-end;gap:16px;
background:linear-gradient(transparent,rgba(0,0,0,.72))}}
.scrim .row{{display:flex;justify-content:space-between;align-items:center}}.scrim .l,.scrim .r{{display:flex;align-items:center;gap:10px}}
.bar.wide{{flex:none;width:100%}}.hint{{position:absolute;left:50%;bottom:222px;transform:translateX(-50%);font-size:13px;color:rgba(246,239,227,.5)}}
/* 4 */
.cine{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;gap:90px;padding:0 120px}}
.cine .cov{{width:640px;height:640px}}.info{{width:640px}}.kick{{font:800 13px Manrope;letter-spacing:2px;color:#F0CF9C}}
.info h1{{text-align:left;margin-top:14px;font-size:56px;line-height:1.15}}.info .al{{font-size:16px;color:#A89F90}}
.bar.thin{{margin-top:46px;height:4px}}.tt{{display:flex;justify-content:space-between;margin-top:12px;font:600 14px Manrope;color:#D9D2C5}}
.ctl.l{{margin-top:22px;justify-content:flex-start}}.sp{{flex:1}}
"""


def page(v, body):
    names = {1: "Pílula de vidro flutuante", 2: "Sem barra: controles sob o título + fio na borda",
             3: "Barra que some e volta com o mouse", 4: "Cinema: tudo na coluna ao lado da capa"}
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{CSS}</style></head><body>'
            f'<span class="tag">{v} · {names[v]}</span>{body}</body></html>')


if __name__ == "__main__":
    for v, fn in ((1, v1), (2, v2), (3, v3), (4, v4)):
        (OUT / f"{v}.html").write_text(page(v, fn()), encoding="utf-8")
    print("ok")
