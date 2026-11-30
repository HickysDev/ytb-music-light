"""Mais 6 jeitos (criativos) de diferenciar Álbum, EP e Single — dados do Luan Pereira (os "EP" são exemplo)."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "releases"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_releases.json"), encoding="utf-8"))
ALB = [dict(r, kind="Álbum") for r in D["albums"][:2]]
EPS = [dict(r, kind="EP") for r in D["singles"][6:8]]
SNG = [dict(r, kind="Single") for r in D["singles"][:2]]
ITEMS = ALB + EPS + SNG
FONT = ('<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Caveat:wght@600;700'
        '&family=Space+Mono:wght@700&display=block" rel="stylesheet">')
COL = {"Álbum": "#F0CF9C", "EP": "#7FD8C8", "Single": "#F29BB8"}
TRACKS = ["Intro", "Off Road", "Gosta de Cowboy", "Me Amarro", "10 Segundos", "Hilux 2.0", "Esotérico", "Final"]


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;")


def th(r):
    return r["thumbnails"][-1]["url"]


def v7():  # objetos: álbum = caixa de CD (lombada + brilho), EP = capa de papelão com disco aparecendo, single = cassete
    out = []
    for r in ITEMS:
        k, t = r["kind"], esc(r["title"])
        if k == "Álbum":
            obj = (f'<div class="jewel"><span class="spine"></span><img src="{th(r)}"><span class="glare"></span></div>')
        elif k == "EP":
            obj = (f'<div class="sleeve"><span class="cd"></span><img src="{th(r)}"></div>')
        else:
            obj = (f'<div class="tape"><div class="label"><img src="{th(r)}"><b>{t}</b></div>'
                   f'<div class="reels"><i></i><span></span><i></i></div></div>')
        out.append(f'<div class="obj">{obj}<div class="t">{t}</div><div class="s">{k} • {r.get("year")}</div></div>')
    return f'<div class="row bottom">{"".join(out)}</div>'


def v8():  # ingressos: canhoto picotado com o tipo e o ano; álbum = ingresso inteiro, EP = médio, single = só o canhoto
    out = []
    for r in ITEMS:
        k = r["kind"]
        w = {"Álbum": 330, "EP": 280, "Single": 230}[k]
        out.append(f'<div class="ticket" style="width:{w}px;--c:{COL[k]}"><img src="{th(r)}"><div class="tk">'
                   f'<span class="tt">{k.upper()}</span><b>{esc(r["title"])}</b><span class="ty">Luan Pereira · {r.get("year")}</span>'
                   f'</div><div class="stub"><span>{k[:2].upper()}</span><i>{r.get("year")}</i></div></div>')
    return f'<div class="tickets">{"".join(out)}</div>'


def v9():  # polaroids: álbum polaroid grande reta, EP polaroid média inclinada, single foto pequena com fita
    out = []
    rot = [-3, 2, -6, 5, 8, -7]
    for i, r in enumerate(ITEMS):
        k = r["kind"]
        size = {"Álbum": 176, "EP": 146, "Single": 118}[k]
        out.append(f'<div class="pola {k[0]}" style="transform:rotate({rot[i]}deg)">'
                   f'{"<span class=tape2></span>" if k == "Single" else ""}<img src="{th(r)}" style="width:{size}px;height:{size}px">'
                   f'<div class="hand">{esc(r["title"])}</div><div class="hk">{k.lower()} · {r.get("year")}</div></div>')
    return f'<div class="polas">{"".join(out)}</div>'


def v10():  # neon: moldura brilhante na cor do tipo + letreiro de neon com o tipo
    return '<div class="row">' + "".join(
        f'<div class="neon" style="--c:{COL[r["kind"]]}"><div class="nf"><img src="{th(r)}"></div>'
        f'<div class="sign">{r["kind"]}</div><div class="t">{esc(r["title"])}</div><div class="s">{r.get("year")}</div></div>'
        for r in ITEMS) + '</div>'


def v11():  # estante de discos: lombadas (grossura pelo tipo), uma "puxada" mostrando a capa
    spines = []
    for i, r in enumerate(ITEMS + D["singles"][2:5]):
        k = r.get("kind", "Single")
        if i == 1:
            spines.append(f'<div class="pulled"><img src="{th(r)}"><div class="pt"><b>{esc(r["title"])}</b><span>{k} • {r.get("year")}</span></div></div>')
            continue
        wdt = {"Álbum": 46, "EP": 30, "Single": 18}[k]
        spines.append(f'<div class="spn" style="width:{wdt}px;background-image:linear-gradient(90deg,rgba(0,0,0,.55),rgba(0,0,0,.15) 40%,rgba(0,0,0,.6)),url({th(r)})">'
                      f'<span style="border-color:{COL[k]}">{esc(r["title"])}</span></div>')
    return f'<div class="shelf">{"".join(spines)}</div><div class="plank"></div><div class="legend">' + "".join(
        f'<span><i style="background:{COL[k]}"></i>{k} — lombada {d}</span>' for k, d in (("Álbum", "grossa"), ("EP", "média"), ("Single", "fina"))) + '</div>'


def v12():  # encarte aberto: álbum abre mostrando a lista de faixas, EP abre pela metade, single só a capa
    out = []
    for r in ITEMS:
        k = r["kind"]
        n = {"Álbum": 8, "EP": 4, "Single": 0}[k]
        inner = "".join(f'<li><em>{i + 1}</em>{TRACKS[i]}</li>' for i in range(n))
        panel = (f'<div class="inner {"half" if k == "EP" else ""}" style="--c:{COL[k]}"><span class="ik">{k.upper()} · {n} faixas</span>'
                 f'<ol>{inner}</ol></div>') if n else ""
        out.append(f'<div class="gate"><div class="gf"><img src="{th(r)}">{panel}</div><div class="t">{esc(r["title"])}</div>'
                   f'<div class="s">{k} • {r.get("year")}</div></div>')
    return f'<div class="row bottom">{"".join(out)}</div>'


CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{background:linear-gradient(160deg,#2a2d3a,#1c1e28 50%,#13141b);color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;width:1400px;overflow:hidden}
.tag{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px;z-index:9}
.sec{padding:60px 28px 0}.row{display:flex;gap:18px}.row.bottom{align-items:flex-end}
.t{font-weight:700;margin-top:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:190px}.s{color:#C8BFB0;font-size:13px}
img{display:block;object-fit:cover}
/* 7 */
.obj{width:200px}.jewel{position:relative;width:186px;height:172px;border-radius:4px;background:#0c0c0c;padding:6px 6px 6px 18px;
box-shadow:0 10px 22px rgba(0,0,0,.5),inset 0 0 0 1px rgba(255,255,255,.25)}
.jewel img{width:162px;height:160px}.spine{position:absolute;left:0;top:0;bottom:0;width:14px;background:linear-gradient(90deg,#333,#111);border-right:1px solid rgba(255,255,255,.2)}
.glare{position:absolute;inset:0;background:linear-gradient(120deg,rgba(255,255,255,.22),transparent 35%,transparent 70%,rgba(255,255,255,.08))}
.sleeve{position:relative;width:180px;height:160px}.sleeve img{position:absolute;left:0;bottom:0;width:150px;height:150px;border:4px solid #c9b48a;box-shadow:0 8px 18px rgba(0,0,0,.5)}
.cd{position:absolute;left:62px;top:0;width:118px;height:118px;border-radius:50%;background:conic-gradient(from 30deg,#ddd,#9cf,#fcd,#ddd,#cfe,#ddd);
box-shadow:inset 0 0 0 46px rgba(255,255,255,.25)}.cd::after{content:"";position:absolute;inset:50px;border-radius:50%;background:#1c1e28}
.tape{width:190px;height:122px;border-radius:10px;background:#2b2b31;padding:10px;box-shadow:0 8px 18px rgba(0,0,0,.5),inset 0 0 0 1px rgba(255,255,255,.12)}
.label{display:flex;gap:8px;align-items:center;background:#F29BB8;color:#2a1820;border-radius:4px;padding:5px;height:52px}
.label img{width:42px;height:42px;border-radius:3px}.label b{font:700 12px Manrope;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.reels{display:flex;justify-content:space-between;align-items:center;margin-top:10px;padding:0 18px}.reels i{width:30px;height:30px;border-radius:50%;
border:7px solid #ddd;background:#111}.reels span{flex:1;height:14px;margin:0 8px;background:#151518;border-radius:3px}
/* 8 */
.tickets{display:flex;flex-wrap:wrap;gap:14px}
.ticket{position:relative;display:flex;height:112px;border-radius:12px;background:#24262f;overflow:hidden;box-shadow:0 8px 18px rgba(0,0,0,.4)}
.ticket img{width:112px;height:112px}.tk{flex:1;padding:10px 12px;min-width:0;border-left:3px solid var(--c)}
.tk b{display:block;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tk .ty{color:#C8BFB0;font-size:12px}
.tt{font:700 11px 'Space Mono',monospace;color:var(--c);letter-spacing:1px}
.stub{width:58px;border-left:2px dashed rgba(255,255,255,.25);display:flex;flex-direction:column;align-items:center;justify-content:center;background:var(--c);color:#1a1a22}
.stub span{font:700 20px 'Space Mono',monospace}.stub i{font:700 10px Manrope;font-style:normal}
.ticket::before,.ticket::after{content:"";position:absolute;right:50px;width:16px;height:16px;border-radius:50%;background:#1c1e28}
.ticket::before{top:-8px}.ticket::after{bottom:-8px}
/* 9 */
.polas{display:flex;gap:26px;align-items:center;padding-top:8px}
.pola{position:relative;background:#f4efe6;padding:10px 10px 8px;box-shadow:0 10px 22px rgba(0,0,0,.5);color:#2a2320}
.hand{font:700 19px Caveat;margin-top:6px;max-width:176px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hk{font:600 15px Caveat;color:#7a6a60}.pola.S{padding:6px 6px 4px}.pola.S .hand{font-size:16px;max-width:118px}
.tape2{position:absolute;left:50%;top:-10px;width:56px;height:20px;margin-left:-28px;background:rgba(242,155,184,.7);transform:rotate(-4deg)}
/* 10 */
.neon{width:186px}.nf{padding:6px;border-radius:12px;border:2px solid var(--c);box-shadow:0 0 12px var(--c),0 0 26px color-mix(in srgb,var(--c) 45%,transparent),inset 0 0 10px color-mix(in srgb,var(--c) 40%,transparent)}
.nf img{width:170px;height:170px;border-radius:7px}
.sign{display:inline-block;margin-top:10px;font:800 13px Manrope;letter-spacing:2px;text-transform:uppercase;color:#fff;
text-shadow:0 0 6px var(--c),0 0 14px var(--c),0 0 24px var(--c)}
/* 11 */
.shelf{display:flex;align-items:flex-end;gap:3px;height:230px;padding-left:20px}
.spn{height:210px;background-size:cover;background-position:center;border-radius:3px 3px 0 0;display:flex;align-items:center;justify-content:center;box-shadow:inset 0 0 0 1px rgba(255,255,255,.08)}
.spn span{writing-mode:vertical-rl;transform:rotate(180deg);font:800 11px Manrope;white-space:nowrap;overflow:hidden;max-height:180px;border-left:3px solid;padding-left:3px}
.pulled{position:relative;width:200px;height:230px;margin:0 10px;transform:translateY(-6px) rotate(-3deg)}
.pulled img{width:200px;height:200px;border-radius:4px;box-shadow:0 14px 28px rgba(0,0,0,.6)}
.pt{margin-top:6px}.pt b{display:block}.pt span{color:#C8BFB0;font-size:12.5px}
.plank{height:14px;margin:0 0 0 10px;background:linear-gradient(#6b4a2b,#3f2a17);border-radius:3px;box-shadow:0 8px 16px rgba(0,0,0,.5)}
.legend{display:flex;gap:22px;margin:14px 0 0 20px;color:#C8BFB0;font-size:12.5px}.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}
/* 12 */
.gate{flex:none}.gf{display:flex;box-shadow:0 10px 22px rgba(0,0,0,.45);border-radius:8px;overflow:hidden}
.gf img{width:170px;height:170px}.inner{width:170px;height:170px;background:#f1ebe0;color:#2a2320;padding:10px 12px;border-left:2px solid rgba(0,0,0,.12)}
.inner.half{width:96px;padding:10px 8px}.ik{display:block;font:800 9px Manrope;letter-spacing:.8px;color:#1b1b22;background:var(--c);padding:2px 6px;border-radius:4px;margin-bottom:6px;white-space:nowrap}
.inner ol{list-style:none}.inner li{font:600 11px Manrope;line-height:16.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.inner li em{display:inline-block;width:14px;color:#9a8a7a;font-style:normal}
"""


def page(v, body):
    names = {7: "Objetos: caixa de CD, capa de papelão, cassete", 8: "Ingressos com canhoto", 9: "Polaroids escritas à mão",
             10: "Moldura de neon + letreiro", 11: "Estante de discos (lombadas)", 12: "Encarte aberto com as faixas"}
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{CSS}</style></head><body>'
            f'<span class="tag">{v} · {names[v]}</span><div class="sec">{body}</div></body></html>')


if __name__ == "__main__":
    for v, fn in ((7, v7), (8, v8), (9, v9), (10, v10), (11, v11), (12, v12)):
        (OUT / f"{v}.html").write_text(page(v, fn()), encoding="utf-8")
    print("ok")
