"""Mais 4 versões (bem diferentes) da fileira de VÍDEOS — com os vídeos reais do perfil do The Mönic."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "videos"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_videos.json"), encoding="utf-8"))
FONT = '<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=block" rel="stylesheet">'
PLAY = '<svg width="{s}" height="{s}" viewBox="0 0 24 24"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>'


def play(s=20):
    return PLAY.format(s=s)


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;")


def art(it):
    return ", ".join(a["name"] for a in it.get("artists") or [])


def thumb(it):
    return it["thumbnails"][-1]["url"]


def v5():  # lista em grade: miniatura 16:9 pequena + texto ao lado, 3 colunas x 2 linhas
    cells = "".join(
        f'<div class="li{" hot" if i == 0 else ""}"><div class="lt"><img src="{thumb(it)}">'
        f'{"<span class=lp>" + play(16) + "</span>" if i == 0 else ""}</div>'
        f'<div class="lx"><b>{esc(it["title"])}</b><span>{esc(art(it))}</span><span>{esc(it.get("views") or "")} visualizações</span></div></div>'
        for i, it in enumerate(D[:6]))
    return f'<div class="grid5">{cells}</div>'


def v6():  # destaque grande à esquerda + mosaico 2x2 à direita
    f, rest = D[0], D[1:5]
    big = (f'<div class="feat"><img src="{thumb(f)}"><div class="fo"><span class="kick">{play(12)} Vídeo em destaque</span>'
           f'<b>{esc(f["title"])}</b><span>{esc(art(f))} · {esc(f.get("views") or "")} visualizações</span>'
           f'<button class="fp">{play(18)} Assistir</button></div></div>')
    small = "".join(f'<div class="mi"><img src="{thumb(it)}"><div class="mo"><b>{esc(it["title"])}</b>'
                    f'<span>{esc(it.get("views") or "")} visualizações</span></div></div>' for it in rest)
    return f'<div class="mosaic">{big}<div class="m4">{small}</div></div>'


def v7():  # coverflow: o do centro grande e reto, vizinhos menores, inclinados e escurecidos
    items = D[:7]
    mid = 3
    out = []
    for i, it in enumerate(items):
        d = i - mid
        cls = "cf c0" if d == 0 else f"cf {'l' if d < 0 else 'r'}{min(abs(d), 3)}"
        cap = (f'<div class="cfcap"><b>{esc(it["title"])}</b><span>{esc(art(it))} · {esc(it.get("views") or "")} visualizações</span></div>'
               if d == 0 else "")
        out.append(f'<div class="{cls}"><img src="{thumb(it)}">{"<span class=cfp>" + play(26) + "</span>" if d == 0 else ""}{cap}</div>')
    return f'<div class="flow">{"".join(out)}</div><div class="dots">' + "".join(
        f'<i class="{"on" if i == mid else ""}"></i>' for i in range(len(items))) + '</div>'


def v8():  # mini-player: cada card tem "controles" (barra de progresso + ▶ + título) como um player de vídeo
    cards = "".join(
        f'<div class="pc{" hot" if i == 0 else ""}"><div class="pv"><img src="{thumb(it)}">'
        f'<div class="ctrl"><div class="bar"><span style="width:{[38, 0, 0, 0, 0, 0][i] if i < 6 else 0}%"></span></div>'
        f'<div class="crow">{play(14)}<b>{esc(it["title"])}</b><em>HD</em></div></div></div>'
        f'<div class="pmeta">{esc(art(it))} · {esc(it.get("views") or "")} visualizações</div></div>'
        for i, it in enumerate(D[:5]))
    return f'<div class="row8">{cards}</div>'


CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{background:linear-gradient(160deg,#584321,#2C2315 45%,#1A150E);color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;width:1360px;overflow:hidden}
.tag{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px;z-index:9}
.sec{padding:52px 32px 0}.head{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}
h2{font-size:19px;font-weight:700}.all{background:rgba(255,255,255,.08);border-radius:16px;padding:6px 14px;font-weight:600;font-size:13px}
img{display:block;width:100%;height:100%;object-fit:cover}
b{font-weight:700}
/* 5 */
.grid5{display:grid;grid-template-columns:repeat(3,1fr);gap:6px 18px}
.li{display:flex;gap:12px;align-items:center;padding:6px;border-radius:12px}.li.hot{background:rgba(255,255,255,.07)}
.lt{position:relative;width:168px;height:94px;flex:none;border-radius:8px;overflow:hidden}
.lp{position:absolute;inset:0;display:grid;place-items:center;background:rgba(0,0,0,.35)}
.lx{min-width:0;display:flex;flex-direction:column;gap:2px}.lx b{font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lx span{color:#C8BFB0;font-size:12.5px}
/* 6 */
.mosaic{display:grid;grid-template-columns:1.25fr 1fr;gap:14px;height:340px}
.feat{position:relative;border-radius:14px;overflow:hidden}
.fo{position:absolute;left:0;right:0;bottom:0;padding:60px 22px 20px;background:linear-gradient(transparent,rgba(0,0,0,.9));display:flex;flex-direction:column;gap:4px}
.kick{display:flex;align-items:center;gap:6px;color:#F0CF9C;font:800 11px Manrope;letter-spacing:.5px;text-transform:uppercase}
.fo b{font-size:26px}.fo>span{color:#D9D2C5;font-size:13px}
.fp{margin-top:10px;align-self:flex-start;display:flex;align-items:center;gap:6px;background:#F6EFE3;color:#1A150E;border:0;border-radius:18px;padding:8px 16px;font:800 13px Manrope}
.m4{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:14px}
.mi{position:relative;border-radius:12px;overflow:hidden}
.mo{position:absolute;left:0;right:0;bottom:0;padding:26px 12px 9px;background:linear-gradient(transparent,rgba(0,0,0,.85))}
.mo b{display:block;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.mo span{color:#D9D2C5;font-size:11.5px}
/* 7 */
.flow{position:relative;height:300px;perspective:1100px;display:flex;justify-content:center;align-items:center}
.cf{position:absolute;width:420px;height:236px;border-radius:14px;overflow:hidden;box-shadow:0 18px 40px rgba(0,0,0,.55);transition:none}
.cf::after{content:"";position:absolute;inset:0;background:rgba(14,11,8,.0)}
.c0{z-index:5}
.l1{transform:translateX(-330px) rotateY(32deg) scale(.82);z-index:4}.r1{transform:translateX(330px) rotateY(-32deg) scale(.82);z-index:4}
.l2{transform:translateX(-560px) rotateY(42deg) scale(.66);z-index:3}.r2{transform:translateX(560px) rotateY(-42deg) scale(.66);z-index:3}
.l3{transform:translateX(-730px) rotateY(48deg) scale(.52);z-index:2}.r3{transform:translateX(730px) rotateY(-48deg) scale(.52);z-index:2}
.l1::after,.r1::after{background:rgba(14,11,8,.35)}.l2::after,.r2::after{background:rgba(14,11,8,.55)}.l3::after,.r3::after{background:rgba(14,11,8,.7)}
.cfp{position:absolute;left:50%;top:44%;width:58px;height:58px;margin:-29px 0 0 -29px;border-radius:50%;background:rgba(246,239,227,.92);color:#1A150E;display:grid;place-items:center;z-index:2}
.cfcap{position:absolute;left:0;right:0;bottom:0;padding:40px 16px 12px;background:linear-gradient(transparent,rgba(0,0,0,.88));z-index:2}
.cfcap b{display:block;font-size:17px}.cfcap span{color:#D9D2C5;font-size:12.5px}
.dots{display:flex;gap:6px;justify-content:center;margin-top:6px}.dots i{width:7px;height:7px;border-radius:50%;background:rgba(255,255,255,.25)}.dots i.on{width:22px;border-radius:4px;background:#F0CF9C}
/* 8 */
.row8{display:flex;gap:16px;overflow:hidden}.pc{flex:none;width:300px}
.pv{position:relative;height:169px;border-radius:10px;overflow:hidden;background:#000;box-shadow:0 10px 24px rgba(0,0,0,.4)}
.ctrl{position:absolute;left:0;right:0;bottom:0;padding:22px 10px 8px;background:linear-gradient(transparent,rgba(0,0,0,.85))}
.bar{height:3px;border-radius:2px;background:rgba(255,255,255,.3);margin-bottom:7px}.bar span{display:block;height:100%;background:#FF3B4A;border-radius:2px}
.crow{display:flex;align-items:center;gap:8px}.crow b{flex:1;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.crow em{font:800 9.5px Manrope;font-style:normal;border:1px solid rgba(255,255,255,.6);border-radius:3px;padding:0 3px}
.pmeta{color:#C8BFB0;font-size:12.5px;margin:8px 2px 0}
.pc.hot .pv{outline:2px solid rgba(240,207,156,.7);outline-offset:2px}
"""


def page(v, body, h):
    names = {5: "Lista em grade (miniatura + texto ao lado)", 6: "Destaque grande + mosaico",
             7: "Coverflow (centro em destaque)", 8: "Mini-player (cada card parece um player)"}
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{CSS} body{{height:{h}px}}</style></head><body>'
            f'<span class="tag">{v} · {names[v]}</span><div class="sec"><div class="head"><h2>Vídeos</h2>'
            f'<span class="all">Ver tudo</span></div>{body}</div></body></html>')


if __name__ == "__main__":
    for v, fn, h in ((5, v5, 330), (6, v6, 440), (7, v7, 430), (8, v8, 330)):
        (OUT / f"{v}.html").write_text(page(v, fn(), h), encoding="utf-8")
    print("ok")
