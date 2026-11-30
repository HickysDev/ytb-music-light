"""6 versões do visual da busca (estilo Spotify): campo + dropdown com sugestões e resultados rápidos."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "busca"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_search.json"), encoding="utf-8"))
Q = D["q"]
ART, ALB, SNG, PLS = D["artist"], D["albums"], D["songs"], D["pls"]
ART["sub"] = "Artista"
for x in ALB:
    x["sub"] = "Álbum · " + x["sub"].split("·", 1)[-1].strip()

SVG = {
    "search": '<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/></svg>',
    "x": '<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    "home": '<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M4 11l8-7 8 7"/><path d="M6 10v10h12V10"/></svg>',
    "play": '<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="currentColor"><path d="M7 4l13 8-13 8z"/></svg>',
    "up": '<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M5 15l7-7 7 7"/></svg>',
    "down": '<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M5 9l7 7 7-7"/></svg>',
    "plus": '<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/></svg>',
}


def ic(n, s=18):
    return SVG[n].replace("{s}", str(s))


def sug(text, on=False):
    rest = text[len(Q):] if text.lower().startswith(Q) else " " + text
    return (f'<div class="r{" on" if on else ""}"><span class="ico">{ic("search", 18)}</span>'
            f'<span><b>{text[:len(Q)]}</b>{rest}</span></div>')


def ent(img, title, sub, right="", circle=False, size=44):
    r = "50%" if circle else "6px"
    return (f'<div class="r"><img src="{img}" style="width:{size}px;height:{size}px;border-radius:{r}"><div class="t"><div>{title}</div>'
            f'<small>{sub}</small></div>{right}</div>')


SEG = '<span class="follow">Seguir</span>'
FIELD = (f'<div class="home">{ic("home", 22)}</div><div class="field"><span class="ico">{ic("search", 22)}</span><span class="q">{Q}</span>'
         f'<span class="clear">{ic("x", 20)}</span></div>')
HINT = (f'<div class="hint"><span class="k">{ic("up", 12)}</span><span class="k">{ic("down", 12)}</span><span>Navegar</span><i></i>'
        f'<span class="k">Enter</span><span>Buscar</span></div>')


def v1():  # clone fiel
    s = "".join(sug(x, i == 1) for i, x in enumerate(D["sug"][:4]))
    return (f'<div class="dd" style="width:470px">{HINT}{s}{ent(ART["img"], ART["name"], ART["sub"], right=SEG, circle=True)}'
            f'{ent(PLS[0]["img"], PLS[0]["name"], PLS[0]["sub"], right=ic("plus", 22))}</div>')


def v2():  # melhor resultado em cartão no topo
    s = "".join(sug(x, i == 0) for i, x in enumerate(D["sug"][1:5]))
    top = (f'<div class="best"><img src="{ART["img"]}"><div><small>MELHOR RESULTADO</small><h3>{ART["name"]}</h3><span class="pill">Artista</span></div>'
           f'<div class="bt"><span class="play">{ic("play", 18)}</span><span class="follow">Seguir</span></div></div>')
    return f'<div class="dd" style="width:520px">{top}<div class="sec">Sugestões</div>{s}{HINT}</div>'


def v3():  # duas colunas: sugestões | resultados rápidos
    s = "".join(sug(x, i == 0) for i, x in enumerate(D["sug"][:5]))
    left = f'<div class="col" style="width:280px"><div class="sec">Sugestões</div>{s}</div>'
    rows = (ent(ART["img"], ART["name"], "Artista", circle=True, size=40) + ent(ALB[0]["img"], ALB[0]["name"], ALB[0]["sub"], size=40)
            + ent(SNG[0]["img"], SNG[0]["name"], SNG[0]["sub"], right=f'<small>{SNG[0]["dur"]}</small>', size=40)
            + ent(PLS[0]["img"], PLS[0]["name"], PLS[0]["sub"], size=40))
    right = f'<div class="col" style="width:460px;border-left:1px solid rgba(255,255,255,.08)"><div class="sec">Resultados rápidos</div>{rows}</div>'
    return f'<div class="dd flex" style="width:740px">{left}{right}</div>'


def v4():  # seções por tipo
    s = "".join(sug(x, i == 0) for i, x in enumerate(D["sug"][:3]))
    chips = (f'<div class="chips"><div class="chip"><img src="{ART["img"]}"><span>{ART["name"]}</span></div>'
             f'<div class="chip"><img src="{ALB[0]["img"]}" style="border-radius:50%"><span>Brand New Eyes</span></div></div>')
    sng = "".join(ent(a["img"], a["name"], a["sub"], right=f'<small>{a["dur"]}</small>', size=40) for a in SNG[:2])
    return (f'<div class="dd" style="width:540px"><div class="sec">Sugestões</div>{s}<div class="sec">Artistas e álbuns</div>{chips}'
            f'<div class="sec">Músicas</div>{sng}</div>')


def v5():  # chips de filtro + lista única com selo de tipo
    tabs = "".join(f'<span class="tab{" on" if i == 0 else ""}">{t}</span>'
                   for i, t in enumerate(("Tudo", "Músicas", "Artistas", "Álbuns", "Playlists", "Podcasts")))

    def badge(t):
        return f'<span class="badge">{t}</span>'
    rows = (sug(D["sug"][1], True) + ent(ART["img"], ART["name"], "Artista", right=badge("Artista"), circle=True)
            + ent(SNG[0]["img"], SNG[0]["name"], SNG[0]["sub"], right=badge("Música"))
            + ent(ALB[0]["img"], ALB[0]["name"], ALB[0]["sub"], right=badge("Álbum"))
            + ent(PLS[0]["img"], PLS[0]["name"], PLS[0]["sub"], right=badge("Playlist")))
    return f'<div class="dd" style="width:520px"><div class="tabs">{tabs}</div>{rows}{HINT}</div>'


def v6():  # paleta de comandos centralizada (Ctrl+K)
    rows = ("<div class='sec'>Ir direto</div>" + ent(ART["img"], ART["name"], "Artista", right='<span class="k">↵ Abrir</span>', circle=True, size=38)
            + ent(SNG[0]["img"], SNG[0]["name"], SNG[0]["sub"], right='<span class="k">↵ Tocar</span>', size=38)
            + ent(ALB[0]["img"], ALB[0]["name"], ALB[0]["sub"], right='<span class="k">↵ Abrir</span>', size=38)
            + "<div class='sec'>Buscar por</div>" + sug(D["sug"][1], True) + sug(D["sug"][3]))
    return (f'<div class="dim"></div><div class="pal"><div class="pin"><span class="ico">{ic("search", 22)}</span><span class="q">{Q}</span>'
            f'<span class="k">Ctrl K</span></div>{rows}<div class="foot"><span class="k">↑↓</span> navegar <span class="k">↵</span> abrir '
            f'<span class="k">Ctrl ↵</span> tocar <span class="k">Esc</span> fechar</div></div>')


CSS = """*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1100px;height:700px;overflow:hidden}
body{position:relative;color:#F6EFE3;font:15px/1.35 'Segoe UI',sans-serif;background:linear-gradient(135deg,#341519,#1b0f10 70%)}
.tag{position:absolute;left:18px;bottom:16px;background:#F0CF9C;color:#2C2315;font:800 14px sans-serif;padding:5px 12px;border-radius:12px;z-index:30}
.bar{position:absolute;left:60px;top:26px;display:flex;align-items:center;gap:12px}
.home{width:48px;height:48px;border-radius:50%;background:rgba(255,255,255,.08);display:grid;place-items:center}
.field{width:470px;height:48px;border-radius:30px;background:rgba(255,255,255,.1);border:2px solid rgba(246,239,227,.85);display:flex;align-items:center;gap:12px;padding:0 18px;font-size:16px}
.field .clear{margin-left:auto;opacity:.8}.ico{opacity:.75;display:grid;place-items:center}
.dd{position:absolute;left:120px;top:84px;background:#2a1a1c;border-radius:12px;padding:8px;box-shadow:0 18px 50px rgba(0,0,0,.55);border:1px solid rgba(255,255,255,.06)}
.dd.flex{display:flex;padding:0}.col{padding:8px}
.hint{display:flex;align-items:center;gap:8px;font-size:12px;color:rgba(246,239,227,.55);padding:6px 10px 8px}.hint i{flex:1}
.k{border:1px solid rgba(255,255,255,.3);border-radius:5px;padding:1px 7px;font-size:11px;color:rgba(246,239,227,.75);display:inline-grid;place-items:center}
.r{display:flex;align-items:center;gap:14px;padding:7px 10px;border-radius:8px;min-height:46px}.r.on{background:rgba(255,255,255,.09)}
.r .ico{width:44px;height:30px}.r span{color:rgba(246,239,227,.7)}.r b{color:#F6EFE3;font-weight:800}
.t{flex:1;min-width:0}.t small{display:block;color:rgba(246,239,227,.6);font-size:13px}.r>small{color:rgba(246,239,227,.6)}
.follow{border:1px solid rgba(246,239,227,.55);border-radius:20px;padding:6px 16px;font-weight:700;font-size:13px}
.sec{font:800 11px sans-serif;letter-spacing:1.4px;text-transform:uppercase;color:rgba(246,239,227,.45);padding:10px 10px 4px}
.best{display:flex;align-items:center;gap:16px;padding:12px;border-radius:10px;background:rgba(255,255,255,.07);margin-bottom:4px}
.best img{width:76px;height:76px;border-radius:50%}.best small{font:800 10px sans-serif;letter-spacing:1.4px;color:#F0CF9C}.best h3{font-size:24px;margin:2px 0 6px}
.pill{background:rgba(255,255,255,.12);border-radius:20px;padding:2px 12px;font-size:12px}.bt{margin-left:auto;display:flex;align-items:center;gap:10px}
.play{width:42px;height:42px;border-radius:50%;background:#F0CF9C;color:#2C2315;display:grid;place-items:center}
.chips{display:flex;gap:12px;padding:6px 10px 6px}.chip{display:flex;align-items:center;gap:10px;background:rgba(255,255,255,.07);border-radius:30px;padding:6px 16px 6px 6px}.chip img{width:38px;height:38px;border-radius:50%}
.tabs{display:flex;gap:8px;padding:6px 8px 10px}.tab{border-radius:20px;background:rgba(255,255,255,.09);padding:5px 14px;font-size:13px;font-weight:600}.tab.on{background:#F6EFE3;color:#2C2315}
.badge{font-size:11px;font-weight:700;border-radius:6px;padding:2px 8px;background:rgba(255,255,255,.1);color:rgba(246,239,227,.7)}
.dim{position:absolute;inset:0;background:rgba(10,6,6,.55)}
.pal{position:absolute;left:50%;top:70px;transform:translateX(-50%);width:640px;background:#2a1a1c;border-radius:16px;box-shadow:0 30px 80px rgba(0,0,0,.65);border:1px solid rgba(255,255,255,.1);padding:8px}
.pin{display:flex;align-items:center;gap:12px;padding:10px 12px 14px;font-size:18px;border-bottom:1px solid rgba(255,255,255,.08);margin-bottom:4px}.pin .k{margin-left:auto}
.foot{padding:10px 12px 4px;font-size:12px;color:rgba(246,239,227,.5);border-top:1px solid rgba(255,255,255,.08);margin-top:6px;display:flex;gap:8px;align-items:center}
.page{position:absolute;left:60px;right:40px;top:200px;display:flex;gap:18px;opacity:.35}.page div{width:190px;height:190px;border-radius:12px;background:rgba(255,255,255,.12)}
"""
NAMES = {1: "Clone do Spotify", 2: "Melhor resultado em cartão", 3: "Duas colunas", 4: "Seções por tipo",
         5: "Filtros + lista única", 6: "Paleta Ctrl+K"}
for n, fn in enumerate((v1, v2, v3, v4, v5, v6), 1):
    page = '<div class="page"><div></div><div></div><div></div><div></div><div></div></div>'
    bar = "" if n == 6 else f'<div class="bar">{FIELD}</div>'
    (OUT / f"{n}.html").write_text(
        f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{page}{bar}{fn()}'
        f'<span class="tag">{n} · {NAMES[n]}</span></body></html>', encoding="utf-8")
print("ok")
