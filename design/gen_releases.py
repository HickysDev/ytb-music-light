"""6 jeitos de diferenciar Álbum, EP e Single — cada exemplo mostra os três tipos lado a lado (dados do Luan Pereira;
os dois "EP" são singles reetiquetados só para o exemplo)."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "releases"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_releases.json"), encoding="utf-8"))
ALB = [dict(r, kind="Álbum") for r in D["albums"][:2]]
EPS = [dict(r, kind="EP") for r in D["singles"][6:8]]
SNG = [dict(r, kind="Single") for r in D["singles"][:2]]
ITEMS = ALB + EPS + SNG
FONT = '<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=block" rel="stylesheet">'
COL = {"Álbum": "#F0CF9C", "EP": "#7FD8C8", "Single": "#F29BB8"}


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;")


def th(r):
    return r["thumbnails"][-1]["url"]


def base(r, extra_cov="", sub=None, size=160, cls=""):
    sub = sub if sub is not None else f'{r["kind"]} • {r.get("year") or ""}'
    return (f'<div class="card {cls}" style="width:{size + 16}px"><div class="cov" style="width:{size}px;height:{size}px">'
            f'<img src="{th(r)}">{extra_cov}</div><div class="t">{esc(r["title"])}</div><div class="s">{sub}</div></div>')


def v1():  # etiqueta colorida no canto da capa
    return "".join(base(r, f'<span class="tag1" style="background:{COL[r["kind"]]}">{r["kind"].upper()}</span>',
                        sub=str(r.get("year") or "")) for r in ITEMS)


def v2():  # disco de vinil saindo da capa: álbum = LP inteiro, EP = meio disco, single = compacto pequeno
    out = []
    for r in ITEMS:
        k = r["kind"]
        disc = {"Álbum": ("lp", 150, 62), "EP": ("ep", 128, 40), "Single": ("sg", 96, 26)}[k]
        out.append(f'<div class="card v2" style="width:{160 + 16 + disc[2]}px"><div class="vw" style="width:{160 + disc[2]}px">'
                   f'<span class="disc {disc[0]}" style="width:{disc[1]}px;height:{disc[1]}px;left:{160 + disc[2] - disc[1]}px;'
                   f'top:{(160 - disc[1]) // 2}px"></span><div class="cov" style="width:160px;height:160px"><img src="{th(r)}"></div></div>'
                   f'<div class="t">{esc(r["title"])}</div><div class="s">{k} • {r.get("year")}</div></div>')
    return "".join(out)


def v3():  # tamanho = peso do lançamento: álbum grande, EP médio, single pequeno (alinhados pela base)
    sizes = {"Álbum": 196, "EP": 160, "Single": 128}
    return "".join(base(r, size=sizes[r["kind"]], cls="v3") for r in ITEMS)


def v4():  # pilha: álbum = 2 capas atrás, EP = 1, single = nenhuma
    out = []
    for r in ITEMS:
        n = {"Álbum": 2, "EP": 1, "Single": 0}[r["kind"]]
        layers = "".join(f'<span class="stack s{i}" style="background-image:url({th(r)})"></span>' for i in range(n, 0, -1))
        out.append(f'<div class="card v4" style="width:176px"><div class="pile">{layers}<div class="cov" '
                   f'style="width:160px;height:160px"><img src="{th(r)}"></div></div>'
                   f'<div class="t">{esc(r["title"])}</div><div class="s">{r["kind"]} • {r.get("year")}</div></div>')
    return "".join(out)


def v5():  # faixa de cor no pé da capa + tipo colorido no subtítulo
    return "".join(base(r, f'<span class="strip" style="background:{COL[r["kind"]]}"></span>',
                        sub=f'<b style="color:{COL[r["kind"]]}">{r["kind"]}</b> • {r.get("year")}') for r in ITEMS)


def v6():  # prateleiras com formato próprio: álbuns grandes, EPs médios com ícone, singles em lista compacta
    alb = "".join(base(r, size=180, sub=str(r.get("year"))) for r in ALB)
    eps = "".join(base(r, '<span class="epi">EP</span>', size=140, sub=str(r.get("year"))) for r in EPS)
    sng = "".join(f'<div class="srow"><img src="{th(r)}"><div><b>{esc(r["title"])}</b><span>Single • {r.get("year")}</span>'
                  f'</div></div>' for r in SNG + D["singles"][2:4])
    return (f'<div class="shelves"><div><h3>Álbuns</h3><div class="row">{alb}</div></div>'
            f'<div><h3>EPs</h3><div class="row">{eps}</div></div>'
            f'<div><h3>Singles</h3><div class="slist">{sng}</div></div></div>')


CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{background:linear-gradient(160deg,#2a2d3a,#1c1e28 50%,#13141b);color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;width:1400px;overflow:hidden}
.tag{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px;z-index:9}
.sec{padding:56px 28px 0}.row{display:flex;gap:6px;align-items:flex-end}
.card{flex:none;padding:8px;border-radius:12px}
.cov{position:relative;border-radius:8px;overflow:hidden;background:#000}.cov img{display:block;width:100%;height:100%;object-fit:cover}
.t{font-weight:700;margin-top:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.s{color:#C8BFB0;font-size:13px;margin-top:2px}
.tag1{position:absolute;left:8px;top:8px;color:#1A150E;font:800 10.5px Manrope;letter-spacing:.5px;padding:3px 8px;border-radius:6px}
.vw{position:relative;height:160px}.disc{position:absolute;border-radius:50%;
background:radial-gradient(circle,#d8c08a 0 9%,#111 10% 13%,#1b1b1b 14% 100%);box-shadow:inset 0 0 0 2px #000,0 6px 14px rgba(0,0,0,.5)}
.disc.lp{background:repeating-radial-gradient(circle,#161616 0 2px,#202020 2px 3px),#111}
.disc.lp::after,.disc.ep::after,.disc.sg::after{content:"";position:absolute;left:50%;top:50%;width:30%;height:30%;margin:-15% 0 0 -15%;border-radius:50%;background:#F0CF9C}
.disc.ep{background:repeating-radial-gradient(circle,#161616 0 2px,#202020 2px 3px)}.disc.ep::after{background:#7FD8C8}
.disc.sg{background:repeating-radial-gradient(circle,#161616 0 2px,#202020 2px 3px)}.disc.sg::after{background:#F29BB8;width:40%;height:40%;margin:-20% 0 0 -20%}
.vw .cov{position:absolute;left:0;top:0;box-shadow:6px 0 14px rgba(0,0,0,.5)}
.pile{position:relative;width:160px;height:160px;margin-top:14px}
.stack{position:absolute;width:160px;height:160px;border-radius:8px;background-size:cover;filter:brightness(.45) saturate(.6)}
.stack.s1{transform:translate(7px,-7px)}.stack.s2{transform:translate(14px,-14px);filter:brightness(.3) saturate(.5)}
.pile .cov{position:absolute;left:0;top:0;box-shadow:0 6px 14px rgba(0,0,0,.5)}
.strip{position:absolute;left:0;right:0;bottom:0;height:5px}
.epi{position:absolute;right:8px;bottom:8px;width:30px;height:30px;border-radius:50%;background:rgba(14,11,8,.8);color:#7FD8C8;
display:grid;place-items:center;font:800 10px Manrope}
.shelves{display:grid;grid-template-columns:auto auto 1fr;gap:34px;align-items:start}h3{font-size:16px;margin:0 0 6px 8px}
.slist{display:grid;grid-template-columns:1fr;gap:6px}.srow{display:flex;gap:12px;align-items:center;padding:6px;border-radius:10px;background:rgba(255,255,255,.04)}
.srow img{width:52px;height:52px;border-radius:6px;object-fit:cover}.srow b{display:block;font-size:14px}.srow span{color:#C8BFB0;font-size:12.5px}
"""


def page(v, body):
    names = {1: "Etiqueta colorida na capa", 2: "Disco de vinil saindo da capa", 3: "Tamanho pelo tipo",
             4: "Pilha de capas (álbum > EP > single)", 5: "Faixa de cor + tipo colorido", 6: "Prateleiras com formato próprio"}
    inner = body if v == 6 else f'<div class="row">{body}</div>'
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{CSS}</style></head><body>'
            f'<span class="tag">{v} · {names[v]}</span><div class="sec">{inner}</div></body></html>')


if __name__ == "__main__":
    for v, fn in ((1, v1), (2, v2), (3, v3), (4, v4), (5, v5), (6, v6)):
        (OUT / f"{v}.html").write_text(page(v, fn()), encoding="utf-8")
    print("ok")
