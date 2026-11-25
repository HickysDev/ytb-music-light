"""6 barras laterais com playlists, podcasts e artistas da biblioteca (dados reais), na moldura C."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

L = json.load(open(Path(__file__).with_name("data_library.json"), encoding="utf-8"))
P = json.load(open(Path(__file__).with_name("data_podcast.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "lateral"
OUT.mkdir(exist_ok=True)
e, ic = H.e, H.ic

EP_IDS = ("RDPN", "SE")
PLAYLISTS = [p for p in L["playlists"] if p.get("id") not in EP_IDS and "epis" not in p["title"].lower()]
PODCASTS = ([p for p in L["playlists"] if "epis" in p["title"].lower()]
            + [{"title": P["title"], "sub": "Podcast · " + P["author"], "img": P["img"]}])
ARTISTS = [{"title": a["title"], "sub": "Artista", "img": a["img"]} for a in L["artists"]]
MIXED = [(p, "pl") for p in PLAYLISTS[:5]] + [(PODCASTS[-1], "pod")] + [(a, "ar") for a in ARTISTS[:3]] + \
        [(p, "pl") for p in PLAYLISTS[5:8]] + [(PODCASTS[0], "pl")]

PLUS = '<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>'
PIN = '<svg class="pin" viewBox="0 0 24 24" fill="currentColor"><path d="M16 3l5 5-3 1-4 4 1 5-2 2-4-4-5 5-1-1 5-5-4-4 2-2 5 1 4-4z"/></svg>'
CHEV = '<svg class="chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 9l6 6 6-6"/></svg>'


def nav(compact=False):
    items = (("home", "Início", True), ("explore", "Explorar", False), ("library", "Biblioteca", False))
    if compact:
        return "".join(f'<a class="nav ico{" on" if on else ""}" title="{t}">{ic(i)}</a>' for i, t, on in items)
    return "".join(f'<a class="nav{" on" if on else ""}">{ic(i)}<span>{t}</span></a>' for i, t, on in items)


def row(it, kind, thumb=True, cls=""):
    img = f'<img class="{"round" if kind == "ar" else ""}" src="{e(it["img"])}">' if thumb else ""
    sub = e(it["sub"].split(" · ")[0] if not thumb else it["sub"])
    pin = PIN if "automática" in it["sub"] else ""
    return f'<li class="{cls}">{img}<div><b>{e(it["title"])}</b><span>{pin}{sub}</span></div></li>'


def foot():
    return (f'<a class="nav">{ic("settings")}<span>Configurações</span></a>'
            '<div class="acct"><span class="avatar">H</span><div><b>Hickys</b><small>@Hickysgamer</small></div></div>')


def side(n):
    if n == 1:   # fiel ao YouTube Music: só texto, botão Nova playlist
        lst = "".join(row(it, k, thumb=False) for it, k in MIXED)
        return (f'<aside class="side s1"><div class="brand"><span class="dot"></span>Música</div>{nav()}<hr>'
                f'<button class="newpl">{PLUS}Nova playlist</button><ul class="lib text">{lst}</ul>{foot()}</aside>')
    if n == 2:   # chips de filtro + miniaturas
        lst = "".join(row(it, k) for it, k in MIXED)
        return (f'<aside class="side s2"><div class="brand"><span class="dot"></span>Música</div>{nav()}<hr>'
                f'<div class="chips"><a class="on">Tudo</a><a>Playlists</a><a>Podcasts</a><a>Artistas</a></div>'
                f'<ul class="lib">{lst}</ul>{foot()}</aside>')
    if n == 3:   # seções recolhíveis
        sec = (f'<h4>{CHEV}Playlists<em>{len(PLAYLISTS)}</em><i class="add">{PLUS}</i></h4><ul class="lib sm">'
               + "".join(row(it, "pl") for it in PLAYLISTS[:5]) + '</ul>'
               f'<h4>{CHEV}Podcasts<em>{len(PODCASTS)}</em></h4><ul class="lib sm">'
               + "".join(row(it, "pod") for it in PODCASTS) + '</ul>'
               f'<h4>{CHEV}Artistas<em>{len(ARTISTS)}</em></h4><ul class="lib sm">'
               + "".join(row(it, "ar") for it in ARTISTS[:3]) + '</ul>')
        return (f'<aside class="side s3"><div class="brand"><span class="dot"></span>Música</div>{nav()}<hr>'
                f'<div class="secs">{sec}</div>{foot()}</aside>')
    if n == 4:   # "Sua biblioteca" no estilo Spotify
        lst = "".join(row(it, k, cls="cur" if i == 1 else "") for i, (it, k) in enumerate(MIXED))
        return (f'<aside class="side s4"><div class="brand"><span class="dot"></span>Música</div>{nav()}'
                f'<div class="libbox"><div class="lh"><b>{ic("library")}Sua biblioteca</b><i>{PLUS}</i></div>'
                f'<div class="chips"><a>Playlists</a><a>Podcasts</a><a>Artistas</a></div>'
                f'<div class="sort"><span>{ic("search")}</span><span>Recentes ≡</span></div><ul class="lib">{lst}</ul></div>'
                f'<div class="acct"><span class="avatar">H</span><div><b>Hickys</b><small>@Hickysgamer</small></div></div></aside>')
    if n == 5:   # trilho compacto: só ícones e capas (nome no tooltip)
        covers = "".join(f'<img class="{"round" if k == "ar" else ""}{" cur" if i == 1 else ""}" src="{e(it["img"])}" '
                         f'title="{e(it["title"])}">' for i, (it, k) in enumerate(MIXED[:11]))
        return (f'<aside class="side s5"><span class="dot big"></span>{nav(True)}<hr><i class="addc">{PLUS}</i>'
                f'<div class="rail">{covers}</div><a class="nav ico">{ic("settings")}</a><span class="avatar">H</span></aside>')
    # 6: grade de capas com abas
    grid = "".join(f'<figure><img class="{"round" if k == "ar" else ""}" src="{e(it["img"])}"><figcaption>{e(it["title"])}'
                   f'</figcaption></figure>' for it, k in MIXED[:10])
    return (f'<aside class="side s6"><div class="brand"><span class="dot"></span>Música</div>{nav()}<hr>'
            f'<div class="tabs6"><a class="on">Playlists</a><a>Podcasts</a><a>Artistas</a></div>'
            f'<div class="grid6">{grid}</div>{foot()}</aside>')


WIDTH = {1: 250, 2: 270, 3: 270, 4: 300, 5: 76, 6: 280}

EXTRA = """
hr{border:0;border-top:1px solid rgba(240,207,156,.14);margin:10px 8px}
.side{overflow:hidden}.lib{list-style:none;overflow:hidden;flex:1;min-height:0;display:flex;flex-direction:column;gap:2px;margin-top:6px}
.lib li{display:grid;grid-template-columns:42px minmax(0,1fr);gap:10px;align-items:center;padding:6px 8px;border-radius:10px}
.lib li.cur,.lib li:hover{background:rgba(240,207,156,.12)}
.lib img{width:42px;height:42px;border-radius:7px;object-fit:cover}.lib img.round{border-radius:50%}
.lib b,.lib span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.lib b{font-weight:700;font-size:14px}
.lib span{color:#C8BFB0;font-size:12.5px;display:flex;align-items:center;gap:4px}.pin{width:12px;height:12px;flex:none}
.lib.text li{grid-template-columns:minmax(0,1fr);padding:8px 12px}.lib.text b{font-size:15px}
.newpl{display:flex;align-items:center;justify-content:center;gap:8px;margin:4px 8px 8px;padding:10px;border-radius:22px;
background:rgba(255,255,255,.08);font-weight:700}
.chips{display:flex;gap:6px;flex-wrap:wrap;padding:2px 6px 6px}.chips a{padding:5px 11px;border-radius:14px;background:rgba(255,255,255,.07);
font-size:12.5px;font-weight:600;color:#E6DCCB}.chips a.on{background:#F0CF9C;color:#2C2315}
.secs{flex:1;overflow:hidden}.s3 h4{display:flex;align-items:center;gap:6px;font:700 13px Manrope;color:#E6DCCB;padding:10px 8px 4px;text-transform:none}
.s3 h4 em{font-style:normal;color:#9C927F;font-weight:600}.s3 h4 .add{margin-left:auto;color:#C8BFB0}.s3 h4 .add .i{width:16px;height:16px}
.chev{width:14px;height:14px}.lib.sm li{grid-template-columns:34px minmax(0,1fr);padding:4px 8px}.lib.sm img{width:34px;height:34px}
.lib.sm b{font-size:13.5px}.lib.sm span{font-size:12px}.lib.sm{flex:none}
.libbox{flex:1;min-height:0;display:flex;flex-direction:column;background:rgba(0,0,0,.2);border-radius:14px;margin-top:10px;padding:10px 6px}
.lh{display:flex;align-items:center;justify-content:space-between;padding:2px 8px 10px}.lh b{display:flex;gap:10px;align-items:center}
.sort{display:flex;justify-content:space-between;align-items:center;padding:2px 10px;color:#C8BFB0;font-size:12.5px}.sort .i{width:16px;height:16px}
.s5{align-items:center;padding:18px 8px}.dot.big{width:22px;height:22px;margin:4px 0 14px}.nav.ico{padding:10px;justify-content:center}
.addc{width:42px;height:42px;display:grid;place-items:center;border-radius:12px;background:rgba(255,255,255,.08);margin:4px 0 8px}
.rail{display:flex;flex-direction:column;gap:9px;flex:1;overflow:hidden;align-items:center}.rail img{width:46px;height:46px;border-radius:9px;object-fit:cover}
.rail img.round{border-radius:50%}.rail img.cur{outline:2px solid #F0CF9C;outline-offset:2px}.s5 .avatar{margin-top:8px}
.tabs6{display:flex;gap:4px;padding:0 4px 10px}.tabs6 a{padding:6px 11px;border-radius:12px;font-size:13px;font-weight:600;color:#C8BFB0}
.tabs6 a.on{background:#F0CF9C;color:#2C2315}.grid6{display:grid;grid-template-columns:1fr 1fr;gap:12px 10px;flex:1;overflow:hidden;padding:0 4px}
.grid6 img{width:100%;aspect-ratio:1;border-radius:10px;object-fit:cover;display:block}.grid6 img.round{border-radius:50%}
.grid6 figcaption{font-size:12.5px;font-weight:600;margin-top:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
"""


def page(n):
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{H.BASE}{H.THEMES["C"]}{EXTRA}body{{--sw:{WIDTH[n]}px}}</style></head><body>
{side(n)}{H.topbar()}<main>{H.main_content("C")}</main>{H.queue_panel()}{H.player("C")}</body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok", len(PLAYLISTS), len(PODCASTS), len(ARTISTS))
