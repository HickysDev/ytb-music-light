"""Gera 6 mockups da tela Início (HTML) com conteúdo real; render via Edge headless."""
import html
import json
import sys
from pathlib import Path

D = json.load(open(Path(__file__).with_name("data_home.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "home"
OUT.mkdir(exist_ok=True)
e = html.escape

FONTS = {
    "A": "Barlow+Condensed:wght@500;600;700&family=Barlow:wght@400;500;600",
    "B": "DM+Serif+Display&family=Work+Sans:wght@400;500;600",
    "C": "Manrope:wght@400;500;700;800",
    "D": "Bebas+Neue&family=Karla:wght@400;500;700",
    "E": "IBM+Plex+Sans:wght@400;500;600",
    "F": "Bricolage+Grotesque:opsz,wght@12..96,400;12..96,600;12..96,800",
}

ICONS = {
    "home": '<path d="M4 11 12 4l8 7M6 10v10h12V10"/>',
    "explore": '<circle cx="12" cy="12" r="8"/><path d="m9 15 6-6"/>',
    "library": '<path d="M5 5v15M10 5v15M15 6l4 13"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/>',
    "search": '<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>',
    "prev": '<path d="M18 5v14L8 12zM6 5v14" fill="currentColor"/>',
    "next": '<path d="M6 5v14l10-7zM18 5v14" fill="currentColor"/>',
    "pause": '<path d="M7 4h3v16H7zM14 4h3v16h-3z" fill="currentColor" stroke="none"/>',
    "shuffle": '<path d="M4 7h4l8 10h4M4 17h4l8-10h4M18 4l3 3-3 3M18 14l3 3-3 3"/>',
    "repeat": '<path d="M5 9h12l-3-3M19 15H7l3 3"/>',
    "volume": '<path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor"/><path d="M16 9a4 4 0 0 1 0 6"/>',
    "queue": '<path d="M4 6h16M4 12h16M4 18h9"/>',
    "timer": '<circle cx="12" cy="13" r="7"/><path d="M12 13V9M9 3h6"/>',
    "like": '<path d="M7 11v9H4v-9zM7 11l4-8c2 0 3 1 3 3v3h5l-2 11H7"/>',
    "save": '<path d="M7 4h10v16l-5-4-5 4z"/>',
    "back": '<path d="m15 5-7 7 7 7"/>', "fwd": '<path d="m9 5 7 7-7 7"/>',
}


def ic(name, cls="i"):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


now, queue, secs = D["now"], D["queue"], D["sections"]


def sidebar(v, active="home"):
    items = [(k, t, k == active) for k, t in (("home", "Início"), ("explore", "Explorar"), ("library", "Biblioteca"))]
    nav = "".join(f'<a class="nav{" on" if on else ""}">{ic(i)}<span>{t}</span></a>' for i, t, on in items)
    return f'''<aside class="side">
  <div class="brand"><span class="dot"></span>Música</div>
  <nav>{nav}</nav>
  <div class="grow"></div>
  <a class="nav">{ic("settings")}<span>Configurações</span></a>
  <div class="acct"><span class="avatar">H</span><div><b>Hickys</b><small>@Hickysgamer</small></div></div>
</aside>'''


def topbar():
    return f'''<header class="top"><button class="ib">{ic("back")}</button><button class="ib">{ic("fwd")}</button>
  <label class="search">{ic("search")}<input placeholder="Buscar músicas, álbuns, artistas e podcasts"></label></header>'''


def cards(sec, n=6, cls="card"):
    out = []
    for it in sec["items"][:n]:
        out.append(f'<figure class="{cls}"><img src="{e(it["img"])}"><figcaption><b>{e(it["title"])}</b>'
                   f'<span>{e(it["sub"])}</span></figcaption></figure>')
    return "".join(out)


def queue_panel():
    rows = "".join(
        f'<li class="{"cur" if i == 0 else ""}"><img src="{e(q["img"])}"><div><b>{e(q["title"])}</b>'
        f'<span>{e(q["artist"])}</span></div><time>{q["dur"]}</time></li>' for i, q in enumerate(queue))
    return f'''<aside class="panel"><div class="tabs"><a class="on">A seguir</a><a>Letra</a><a>Relacionados</a></div>
  <ul class="q">{rows}</ul></aside>'''


def progress(v):
    if v == "A":  # VU segmentado
        segs = "".join(f'<i class="{"lit" if k < 13 else ""}"></i>' for k in range(36))
        return f'<div class="prog"><time>1:42</time><div class="vu">{segs}</div><time>5:03</time></div>'
    if v == "D":  # dial de sintonia
        ticks = "".join(f'<i class="{"big" if k % 5 == 0 else ""}"></i>' for k in range(41))
        return f'<div class="prog"><time>1:42</time><div class="dial">{ticks}<b class="needle" style="left:34%"></b></div><time>5:03</time></div>'
    return '<div class="prog"><time>1:42</time><div class="bar"><span style="width:34%"></span></div><time>5:03</time></div>'


def player(v):
    return f'''<footer class="player">
  <div class="np"><img src="{e(now["img"])}"><div><b>{e(now["title"])}</b><span>{e(now["artist"])}</span></div>
    <button class="ib sm">{ic("like")}</button></div>
  <div class="ctl"><div class="btns"><button class="ib sm">{ic("shuffle")}</button><button class="ib">{ic("prev")}</button>
    <button class="play">{ic("pause")}</button><button class="ib">{ic("next")}</button><button class="ib sm">{ic("repeat")}</button></div>
    {progress(v)}</div>
  <div class="ext"><button class="ib sm">{ic("timer")}</button><button class="ib sm">{ic("volume")}</button>
    <div class="vol"><span style="width:70%"></span></div><button class="ib sm">{ic("queue")}</button></div>
</footer>'''


def main_content(v):
    s0, s1, s2, s3 = secs
    if v == "E":  # compacto: linhas em duas colunas
        def rows(sec, n=8):
            return "".join(f'<li><img src="{e(i["img"])}"><div><b>{e(i["title"])}</b><span>{e(i["sub"])}</span></div></li>'
                           for i in sec["items"][:n])
        return f'''<h1>Início</h1><div class="cols"><section><h2>{e(s0["title"])}</h2><ul class="rows">{rows(s0, 6)}</ul></section>
<section><h2>{e(s3["title"])}</h2><ul class="rows">{rows(s3, 6)}</ul></section></div>
<section><h2>{e(s1["title"])}</h2><div class="strip">{cards(s1, 7)}</div></section>'''
    if v == "F":  # pôster: destaque + mosaico
        return f'''<div class="hero"><img src="{e(now["img"])}"><div><small>Continue ouvindo</small><h1>{e(now["title"])}</h1>
<p>{e(now["artist"])} · rádio com base nesta faixa</p><button class="cta">Continuar rádio</button></div></div>
<section><h2>{e(s0["title"])}</h2><div class="mosaic">{cards(s0, 5)}</div></section>
<section><h2>{e(s3["title"])}</h2><div class="strip">{cards(s3, 6)}</div></section>'''
    if v == "B":  # encarte
        return f'''<h1>Início</h1>
<section><h2>{e(s0["title"])}</h2><div class="strip">{cards(s0, 6)}</div></section>
<section><h2>{e(s3["title"])}</h2><div class="strip">{cards(s3, 6)}</div></section>'''
    return f'''<h1>Bom dia, Hickys</h1>
<section><h2>{e(s0["title"])}</h2><div class="strip">{cards(s0, 6)}</div></section>
<section><h2>{e(s3["title"])}</h2><div class="strip">{cards(s3, 6)}</div></section>'''


BASE = """*{box-sizing:border-box;margin:0;padding:0}html,body{width:1360px;height:860px;overflow:hidden}
body{display:grid;grid-template-columns:var(--sw,210px) 1fr var(--pw,330px);grid-template-rows:56px 1fr 88px;
grid-template-areas:"side top panel" "side main panel" "player player player"}
.side{grid-area:side;display:flex;flex-direction:column;padding:18px 12px;gap:4px}.top{grid-area:top;display:flex;align-items:center;gap:6px;padding:0 24px}
main{grid-area:main;overflow:hidden;padding:8px 28px 24px}.panel{grid-area:panel;overflow:hidden;display:flex;flex-direction:column}
.player{grid-area:player;display:grid;grid-template-columns:330px 1fr 330px;align-items:center;padding:0 18px;gap:24px}
.i{width:20px;height:20px}.sm .i{width:17px;height:17px}button{background:none;border:0;color:inherit;font:inherit;cursor:pointer}
.ib{width:34px;height:34px;display:grid;place-items:center;border-radius:50%}.nav{display:flex;gap:12px;align-items:center;padding:9px 12px;border-radius:8px}
.grow{flex:1}.brand{display:flex;align-items:center;gap:9px;padding:4px 12px 18px}.dot{width:14px;height:14px;border-radius:50%}
.acct{display:flex;gap:10px;align-items:center;padding:10px 8px 0}.acct small,.acct b{display:block}.avatar{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;font-weight:700}
.search{display:flex;align-items:center;gap:10px;margin-left:14px;width:520px;height:38px;padding:0 14px}.search input{flex:1;border:0;background:none;font:inherit;color:inherit;outline:none}
.strip{display:flex;gap:18px;overflow:hidden}.card{width:160px;flex:none}.card img{width:160px;height:160px;object-fit:cover;display:block}
.card figcaption{padding-top:8px}.card b,.card span{display:block;overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
section{margin-top:22px}h2{margin-bottom:12px}.tabs{display:flex;gap:4px;padding:14px 14px 8px}.tabs a{padding:7px 12px}
.q{list-style:none;padding:4px 10px;overflow:hidden}.q li{display:grid;grid-template-columns:44px minmax(0,1fr) auto;gap:12px;align-items:center;padding:7px 8px;border-radius:6px}
.q img{width:44px;height:44px;object-fit:cover}.q b,.q span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.np{display:flex;gap:12px;align-items:center}.np img{width:58px;height:58px;object-fit:cover}.np b,.np span{display:block}
.ctl{display:flex;flex-direction:column;align-items:center;gap:6px}.btns{display:flex;gap:10px;align-items:center}
.play{width:44px;height:44px;border-radius:50%;display:grid;place-items:center}.play .i{width:20px;height:20px}
.prog{display:flex;align-items:center;gap:12px;width:100%;max-width:560px}.prog time{font-variant-numeric:tabular-nums;font-size:12px}
.bar{flex:1;height:4px;border-radius:2px;position:relative}.bar span{position:absolute;inset:0 auto 0 0;border-radius:2px}
.ext{display:flex;gap:8px;align-items:center;justify-content:flex-end}.vol{width:90px;height:4px;border-radius:2px;position:relative}.vol span{position:absolute;inset:0 auto 0 0;border-radius:2px}
"""

THEMES = {
# A — Mesa de som
"A": """:root{--sw:86px}body{background:#23262B;color:#E6E3DC;font:15px/1.4 Barlow,sans-serif}
.side{background:#1C1F23;align-items:center;padding:18px 0;border-right:1px solid #33373D}.side .nav span,.brand,.acct div{display:none}
.side .nav{flex-direction:column;gap:4px;padding:10px 6px;width:70px;border-radius:6px;font:600 11px 'Barlow Condensed';color:#9A968C}
.side .nav span{display:block}.side .nav.on{background:#2C3036;color:#F2A93B;box-shadow:inset 3px 0 #F2A93B}
.avatar{background:#F2A93B;color:#23262B}.top .search{background:#1C1F23;border:1px solid #3A3F46;border-radius:4px;color:#9A968C}
h1{font:700 34px 'Barlow Condensed';letter-spacing:.3px;margin-top:6px}h2{font:600 20px 'Barlow Condensed';color:#E6E3DC}
.card img{border-radius:4px}.card b{font-weight:600;font-size:14px}.card span{color:#9A968C;font-size:13px}
.panel{background:#1C1F23;border-left:1px solid #33373D}.tabs a{font:600 13px 'Barlow Condensed';color:#9A968C;border-bottom:2px solid transparent}.tabs a.on{color:#F2A93B;border-color:#F2A93B}
.q li.cur{background:#2C3036}.q li.cur b{color:#F2A93B}.q span,.q time{color:#9A968C;font-size:13px}.q img{border-radius:3px}
.player{background:#1C1F23;border-top:1px solid #33373D}.np img{border-radius:4px}.np span{color:#9A968C}
.play{background:#F2A93B;color:#23262B;border-radius:6px}.vu{flex:1;display:flex;gap:3px;height:10px}.vu i{flex:1;background:#3A3F46;border-radius:1px}
.vu i.lit{background:linear-gradient(#F2C14B,#F2A93B)}.vol{background:#3A3F46}.vol span{background:#E6E3DC}.prog time{color:#9A968C}""",
# B — Encarte
"B": """body{background:#E9ECEF;color:#1B2A41;font:15px/1.45 'Work Sans',sans-serif}
.side{background:#E9ECEF;border-right:1px solid #CDD3DA}.brand{font:24px 'DM Serif Display'}.dot{background:#2F5DA8;border-radius:2px}
.nav{color:#4A5870;border-radius:2px}.nav.on{color:#1B2A41;font-weight:600;background:#DDE2E8}.avatar{background:#1B2A41;color:#E9ECEF}.acct small{color:#4A5870}
.search{background:#F6F7F9;border:1px solid #CDD3DA;border-radius:2px;color:#4A5870}
h1{font:400 46px/1 'DM Serif Display';margin-top:10px}h2{font:400 26px 'DM Serif Display';border-bottom:1px solid #CDD3DA;padding-bottom:6px}
.card img{border-radius:0;box-shadow:0 1px 0 #CDD3DA}.card b{font-weight:600;font-size:14px}.card span{color:#4A5870;font-size:13px}
.panel{background:#F6F7F9;border-left:1px solid #CDD3DA}.tabs a{color:#4A5870}.tabs a.on{color:#1B2A41;font-weight:600;border-bottom:2px solid #2F5DA8}
.q li.cur{background:#E3E8F0}.q li.cur b{color:#2F5DA8}.q span,.q time{color:#4A5870;font-size:13px}
.player{background:#1B2A41;color:#E9ECEF}.np span,.prog time{color:#AEB9CA}.play{background:#E9ECEF;color:#1B2A41}
.bar,.vol{background:#3A4C68}.bar span{background:#9DB8E6}.vol span{background:#E9ECEF}""",
# C — Capa viva (paleta extraída da capa atual: Tempo Perdido)
"C": """body{background:linear-gradient(160deg,#584321 0%,#2C2315 38%,#1A150E 100%);color:#F6EFE3;font:15px/1.4 Manrope,sans-serif}
.side{background:transparent}.brand{font-weight:800;font-size:18px}.dot{background:#F0CF9C}
.nav{color:#C8BFB0;border-radius:12px;font-weight:500}.nav.on{background:rgba(240,207,156,.14);color:#fff;font-weight:700}
.avatar{background:#F0CF9C;color:#2C2315}.acct small{color:#C8BFB0}.search{background:rgba(255,255,255,.08);border-radius:19px;color:#C8BFB0}
h1{font:800 36px Manrope;letter-spacing:-.6px;margin-top:6px}h2{font:700 19px Manrope}
.card img{border-radius:14px}.card b{font-weight:700;font-size:14px}.card span{color:#C8BFB0;font-size:13px}
.panel{background:rgba(0,0,0,.22);border-radius:18px 0 0 0}.tabs a{color:#C8BFB0;border-radius:14px}.tabs a.on{background:#F0CF9C;color:#2C2315;font-weight:700}
.q li.cur{background:rgba(240,207,156,.14)}.q img{border-radius:8px}.q span,.q time{color:#C8BFB0;font-size:13px}
.player{background:rgba(0,0,0,.35)}.np img{border-radius:10px}.np span,.prog time{color:#C8BFB0}
.play{background:#F6EFE3;color:#2C2315}.bar,.vol{background:rgba(255,255,255,.18)}.bar span{background:#F0CF9C}.vol span{background:#F6EFE3}""",
# D — Rádio antigo
"D": """body{background:#2A1F18;color:#F3E3C0;font:15px/1.4 Karla,sans-serif}
.side{background:#221912;border-right:2px solid #3A2C21}.brand{font:28px 'Bebas Neue';letter-spacing:1px;color:#F3E3C0}.dot{background:#D2462F}
.nav{color:#BFA883;border-radius:4px}.nav.on{color:#F3E3C0;background:#3A2C21}.avatar{background:#D2462F;color:#F3E3C0}.acct small{color:#BFA883}
.search{background:#F3E3C0;color:#5B4632;border-radius:4px}.search input::placeholder{color:#7A6550}
h1{font:44px/1 'Bebas Neue';letter-spacing:1px;margin-top:8px}h2{font:26px 'Bebas Neue';letter-spacing:.8px;color:#E8C98E}
.card img{border-radius:6px;border:3px solid #3A2C21}.card b{font-weight:700;font-size:14px}.card span{color:#BFA883;font-size:13px}
.panel{background:#221912;border-left:2px solid #3A2C21}.tabs a{font:18px 'Bebas Neue';letter-spacing:.8px;color:#BFA883}.tabs a.on{color:#D2462F}
.q li.cur{background:#3A2C21}.q li.cur b{color:#E8C98E}.q span,.q time{color:#BFA883;font-size:13px}.q img{border-radius:4px}
.player{background:#1A130E;border-top:2px solid #3A2C21}.np img{border-radius:4px}.np span,.prog time{color:#BFA883}
.play{background:#D2462F;color:#F3E3C0}.dial{flex:1;height:26px;background:#F3E3C0;border-radius:4px;display:flex;justify-content:space-between;align-items:flex-end;padding:0 8px 4px;position:relative}
.dial i{width:1px;height:6px;background:#7A6550}.dial i.big{height:12px;background:#2A1F18}.needle{position:absolute;top:2px;bottom:2px;width:3px;background:#D2462F;border-radius:2px}
.vol{background:#3A2C21}.vol span{background:#F3E3C0}""",
# E — Compacto
"E": """:root{--sw:190px;--pw:300px}body{background:#F5F6F8;color:#1F2328;font:14px/1.4 'IBM Plex Sans',sans-serif;font-variant-numeric:tabular-nums}
.side{background:#FFFFFF;border-right:1px solid #E3E6EA}.brand{font-weight:600}.dot{background:#E62117}
.nav{color:#57606A;padding:7px 10px;border-radius:6px}.nav.on{background:#F0F2F5;color:#1F2328;font-weight:600}.avatar{background:#1F2328;color:#fff}.acct small{color:#57606A}
.search{background:#fff;border:1px solid #D7DBE0;border-radius:6px;color:#57606A;height:34px}
h1{font:600 22px 'IBM Plex Sans';margin-top:8px}h2{font:600 15px 'IBM Plex Sans';margin-bottom:8px}section{margin-top:16px}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:22px}.rows{list-style:none;background:#fff;border:1px solid #E3E6EA;border-radius:8px}
.rows li{display:grid;grid-template-columns:40px 1fr;gap:10px;align-items:center;padding:7px 10px;border-bottom:1px solid #EEF0F3}.rows li:last-child{border:0}
.rows img{width:40px;height:40px;border-radius:4px;object-fit:cover}.rows b,.rows span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.rows span{color:#57606A;font-size:12.5px}
.card{width:118px}.card img{width:118px;height:118px;border-radius:6px}.card b{font-weight:500;font-size:13px}.card span{color:#57606A;font-size:12px}
.panel{background:#fff;border-left:1px solid #E3E6EA}.tabs a{color:#57606A;font-size:13px}.tabs a.on{color:#1F2328;font-weight:600;border-bottom:2px solid #1F2328}
.q li{grid-template-columns:36px minmax(0,1fr) auto;padding:5px 6px}.q img{width:36px;height:36px;border-radius:4px}.q li.cur b{color:#E62117}.q span,.q time{color:#57606A;font-size:12.5px}
.player{background:#fff;border-top:1px solid #E3E6EA;grid-template-columns:300px 1fr 300px}.np img{width:50px;height:50px;border-radius:4px}.np span,.prog time{color:#57606A}
.play{background:#1F2328;color:#fff;width:38px;height:38px}.bar,.vol{background:#E3E6EA}.bar span{background:#E62117}.vol span{background:#57606A}""",
# F — Pôster
"F": """body{background:linear-gradient(135deg,#2E1F47,#1D2B4A);color:#FFF4EC;font:15px/1.4 'Bricolage Grotesque',sans-serif}
.side{background:rgba(0,0,0,.18)}.brand{font-weight:800;font-size:20px}.dot{background:#FF8A65}
.nav{color:#CBBFD9;border-radius:10px;font-weight:600}.nav.on{color:#2E1F47;background:#FFF4EC}.avatar{background:#FF8A65;color:#2E1F47}.acct small{color:#CBBFD9}
.search{background:rgba(255,255,255,.1);border-radius:10px;color:#CBBFD9}
.hero{display:grid;grid-template-columns:200px 1fr;gap:26px;align-items:end;margin-top:4px}.hero img{width:200px;height:200px;border-radius:16px;object-fit:cover}
.hero small{color:#FF8A65;font-weight:600}.hero h1{font:800 54px/1 'Bricolage Grotesque';letter-spacing:-1.5px;margin:4px 0 6px}.hero p{color:#CBBFD9}
.cta{margin-top:14px;background:#FF8A65;color:#2E1F47;font-weight:700;padding:10px 20px;border-radius:22px}
h2{font:800 22px 'Bricolage Grotesque';letter-spacing:-.3px}.mosaic{display:grid;grid-template-columns:repeat(5,1fr);gap:14px}
.mosaic .card{width:auto}.mosaic .card img{width:100%;height:auto;aspect-ratio:1}.card img{border-radius:12px}.card b{font-weight:600;font-size:14px}.card span{color:#CBBFD9;font-size:12.5px;-webkit-line-clamp:1}
.mosaic .card span{display:none}.panel{background:rgba(0,0,0,.2)}.tabs a{color:#CBBFD9;font-weight:600}.tabs a.on{color:#FF8A65}
.q li.cur{background:rgba(255,138,101,.16)}.q img{border-radius:8px}.q span,.q time{color:#CBBFD9;font-size:13px}
.player{background:#1A1530}.np img{border-radius:10px}.np span,.prog time{color:#CBBFD9}.play{background:#FF8A65;color:#2E1F47}
.bar,.vol{background:rgba(255,255,255,.16)}.bar span{background:#FF8A65}.vol span{background:#FFF4EC}""",
}


def page(v):
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={FONTS[v]}&display=block" rel="stylesheet">
<style>{BASE}{THEMES[v]}</style></head><body>
{sidebar(v)}{topbar()}<main>{main_content(v)}</main>{queue_panel()}{player(v)}</body></html>'''


if __name__ == "__main__":
  for v in (sys.argv[1:] or THEMES):
    (OUT / f"{v}.html").write_text(page(v), encoding="utf-8")
  print("ok")
