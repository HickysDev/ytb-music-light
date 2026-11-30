"""6 versões da linha 'artista(s) · álbum' da tela cheia, com mini foto do(s) artista(s) e da capa do álbum."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "quem"
D = json.load(open(Path(__file__).with_name("data_who.json"), encoding="utf-8"))
OFF, CB, BM, ALB = D["offspring"]["img"].replace("w120-h120", "w200-h200"), D["callboy"]["img"].replace("w120-h120", "w200-h200"), D["baby"]["img"].replace("w120-h120", "w200-h200"), D["album"]["img"]
CASES = [  # (título, [(nome, foto)], álbum, capa)
    ("Gone Away", [("The Offspring", OFF)], "Rise And Fall, Rage And Grace", ALB),
    ("RATATATA", [("BABYMETAL", BM), ("Electric Callboy", CB)], "METAL FORTH", ALB),
]


def av(img, s, ring=True, m=0):
    b = "box-shadow:0 0 0 2px #241a14;" if ring else ""
    return f'<img src="{img}" style="width:{s}px;height:{s}px;border-radius:50%;object-fit:cover;margin-left:{m}px;{b}vertical-align:middle">'


def stack(arts, s):
    return "".join(av(i, s, True, 0 if k == 0 else -s * 0.32) for k, (_, i) in enumerate(arts))


def names(arts):
    return ", ".join(n for n, _ in arts)


def cov(img, s, r=6):
    return f'<img src="{img}" style="width:{s}px;height:{s}px;border-radius:{r}px;object-fit:cover;vertical-align:middle">'


def v1(t, arts, alb, c):  # avatares empilhados + nomes · capa pequena + álbum, tudo na mesma linha
    return (f'<div class="row">{stack(arts, 30)}<span>{names(arts)}</span><i>·</i>{cov(c, 30)}<span>{alb}</span></div>')


def v2(t, arts, alb, c):  # uma pílula de vidro só
    return (f'<div class="row pill">{stack(arts, 28)}<span>{names(arts)}</span><b></b>{cov(c, 28)}<span>{alb}</span></div>')


def v3(t, arts, alb, c):  # duas pílulas separadas
    return (f'<div class="row" style="gap:10px"><div class="pill">{stack(arts, 28)}<span>{names(arts)}</span></div>'
            f'<div class="pill">{cov(c, 28)}<span>{alb}</span></div></div>')


def v4(t, arts, alb, c):  # fichas com rótulo ARTISTA / ÁLBUM
    return (f'<div class="row" style="gap:34px;align-items:flex-end"><div class="card"><small>ARTISTA</small><div>{stack(arts, 36)}'
            f'<span>{names(arts)}</span></div></div><div class="card"><small>ÁLBUM</small><div>{cov(c, 36)}<span>{alb}</span></div></div></div>')


def v5(t, arts, alb, c):  # só miniaturas bem pequenas (22 px), texto como hoje
    return (f'<div class="row small">{stack(arts, 22)}<span>{names(arts)}</span><i>·</i>{cov(c, 22, 4)}<span>{alb}</span></div>')


def v6(t, arts, alb, c):  # fotos acima do título, na linha do "TOCANDO AGORA"; subtítulo continua texto
    return (f'<div class="sub">{names(arts)} · {alb}</div>')


def kick(arts, alb, c, v):
    if v == 6:
        return f'<div class="kickrow"><span class="kick">TOCANDO AGORA</span><span class="mini">{stack(arts, 20)}<i>+</i>{cov(c, 20, 4)}</span></div>'
    return '<div class="kickrow"><span class="kick">TOCANDO AGORA</span></div>'


CSS = """*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1100px;height:700px;overflow:hidden}
body{position:relative;color:#F6EFE3;font:16px/1.4 'Segoe UI',sans-serif;background:linear-gradient(135deg,#3a1710,#1b100c 60%);padding:56px 60px}
.tag{position:absolute;left:18px;top:14px;background:#F0CF9C;color:#2C2315;font:800 14px sans-serif;padding:5px 12px;border-radius:12px}
.case{margin-top:26px}.case+.case{margin-top:56px}
.lbl{font:700 11px sans-serif;letter-spacing:1.5px;color:rgba(246,239,227,.4);margin-bottom:6px}
.kickrow{display:flex;align-items:center;gap:16px;height:22px}.kick{font:800 12px sans-serif;letter-spacing:2px;color:#F0CF9C}
.mini{display:inline-flex;align-items:center;gap:6px;color:rgba(246,239,227,.5)}
h1{font-size:44px;line-height:1.15;margin:8px 0 10px}
.row{display:flex;align-items:center;gap:10px;font-size:18px;color:#D9D2C5}.row i{color:rgba(246,239,227,.45);font-style:normal}
.row.small{font-size:16px;gap:8px}
.pill{display:inline-flex;align-items:center;gap:10px;background:rgba(255,255,255,.09);border-radius:30px;padding:5px 16px 5px 6px;font-size:17px}
.row.pill{padding:6px 18px 6px 7px}.pill b{width:1px;height:22px;background:rgba(255,255,255,.22)}
.card{display:flex;flex-direction:column;gap:6px}.card small{font:800 10px sans-serif;letter-spacing:1.6px;color:rgba(246,239,227,.45)}
.card div{display:flex;align-items:center;gap:10px;font-size:18px}
.sub{font-size:18px;color:#D9D2C5}
"""
NAMES = {1: "Avatar + capa na mesma linha", 2: "Uma pílula de vidro só", 3: "Duas pílulas separadas",
         4: "Fichas com rótulo Artista / Álbum", 5: "Miniaturas bem pequenas (22 px)", 6: "Miniaturas junto do 'Tocando agora'"}
FNS = {1: v1, 2: v2, 3: v3, 4: v4, 5: v5, 6: v6}
for n, fn in FNS.items():
    cases = ""
    for k, (t, arts, alb, c) in enumerate(CASES):
        lab = "UM ARTISTA" if k == 0 else "VÁRIOS ARTISTAS (AGRUPADOS NUMA PILHA DE FOTOS)"
        cases += f'<div class="case"><div class="lbl">{lab}</div>{kick(arts, alb, c, n)}<h1>{t}</h1>{fn(t, arts, alb, c)}</div>'
    (OUT / f"{n}.html").write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>'
                                   f'<span class="tag">{n} · {NAMES[n]}</span>{cases}</body></html>', encoding="utf-8")
print("ok")
