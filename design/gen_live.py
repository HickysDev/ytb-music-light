"""4 versões do card de transmissão ao vivo (estação) e 4 da barra do player tocando ao vivo."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "live"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_live.json"), encoding="utf-8"))[:6]


def thumb(it):
    return it["thumbnails"][-1]["url"]


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;")


def artist(it):
    return ", ".join(a["name"] for a in it.get("artists") or [])


FONT = '<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=block" rel="stylesheet">'
DOT = '<i class="dot"></i>'
PLAY = '<svg width="22" height="22" viewBox="0 0 24 24"><path d="M7 4.5v15l13-7.5z" fill="currentColor"/></svg>'
PAUSE = '<svg width="20" height="20" viewBox="0 0 24 24"><path d="M7 4h3.5v16H7zM13.5 4H17v16h-3.5z" fill="currentColor"/></svg>'
STOP = '<svg width="18" height="18" viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor"/></svg>'
EQ = '<span class="eq"><b></b><b></b><b></b></span>'


def ico(path, s=20):
    return (f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{path}</svg>')


I = {
    "prev": '<path d="M18 5v14L8 12z" fill="currentColor" stroke="none"/><path d="M6 5v14"/>',
    "next": '<path d="M6 5v14l10-7z" fill="currentColor" stroke="none"/><path d="M18 5v14"/>',
    "like": '<path d="M7 10v11H4V10zM7 10l4-7c1.5 0 2.5 1 2.5 2.5V9h5.2a2 2 0 0 1 2 2.3l-1.3 7.5a2 2 0 0 1-2 1.7H7"/>',
    "more": '<circle cx="12" cy="5" r="1.6" fill="currentColor"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/><circle cx="12" cy="19" r="1.6" fill="currentColor"/>',
    "vol": '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12"/>',
    "queue": '<path d="M4 6h16M4 12h16M4 18h10"/>', "up": '<path d="m6 15 6-6 6 6"/>',
    "mini": '<rect x="3" y="5" width="18" height="14" rx="2"/><rect x="12" y="12" width="7" height="5" rx="1" fill="currentColor"/>',
    "radio": '<circle cx="12" cy="12" r="2"/><path d="M8.5 8.5a5 5 0 0 0 0 7M15.5 8.5a5 5 0 0 1 0 7M5.5 5.5a9 9 0 0 0 0 13M18.5 5.5a9 9 0 0 1 0 13"/>',
    "goto": '<path d="M5 12h14M13 6l6 6-6 6"/>',
}

BASE = """*{box-sizing:border-box;margin:0;padding:0}
body{background:linear-gradient(160deg,#584321,#2C2315 45%,#1A150E);color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;width:1360px;overflow:hidden}
.tag{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px;z-index:9}
h2{font-size:19px;font-weight:700;margin:0 0 14px}.sec{padding:52px 32px 26px}
.row{display:flex;gap:4px;overflow:hidden}
.card{flex:none;padding:8px;border-radius:12px}.card:first-child{background:rgba(255,255,255,.06)}
.cov{position:relative;border-radius:8px;overflow:hidden;background:#000}.cov img{display:block;width:100%;height:100%;object-fit:cover}
.t{font-weight:700;margin-top:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.s{color:#C8BFB0;font-size:13px;margin-top:2px;display:flex;align-items:center;gap:6px;white-space:nowrap;overflow:hidden}
.live{background:#E02A3A;color:#fff;font:800 10.5px Manrope;letter-spacing:.3px;padding:2px 6px;border-radius:4px;flex:none}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:#FF3B4A;box-shadow:0 0 0 0 rgba(255,59,74,.6);flex:none}
.eq{display:inline-flex;gap:2px;align-items:flex-end;height:12px}.eq b{width:3px;background:currentColor;border-radius:1px}
.eq b:nth-child(1){height:60%}.eq b:nth-child(2){height:100%}.eq b:nth-child(3){height:40%}
button{border:0;background:none;color:#F6EFE3;display:grid;place-items:center}
"""


# ------------------------------------------------------------------ cards
def card(v, it, i):
    t, a, img = esc(it["title"]), esc(artist(it)), thumb(it)
    if v == 1:  # igual ao YouTube Music: capa larga 16:9 + selo vermelho antes do artista
        return (f'<div class="card" style="width:316px"><div class="cov" style="height:169px"><img src="{img}"></div>'
                f'<div class="t">{t}</div><div class="s"><span class="live">AO VIVO</span>{a}</div></div>')
    if v == 2:  # quadrado (como os outros cards) + pílula sobre a capa com ponto pulsando
        return (f'<div class="card" style="width:176px"><div class="cov" style="height:160px"><img src="{img}">'
                f'<span class="pill">{DOT} AO VIVO</span></div><div class="t">{t}</div><div class="s">{a}</div></div>')
    if v == 3:  # largo, com borda vermelha suave + "Estação ao vivo" no lugar do subtítulo
        return (f'<div class="card" style="width:276px"><div class="cov ring" style="height:155px"><img src="{img}">'
                f'<span class="corner">{DOT}</span></div><div class="t">{t}</div>'
                f'<div class="s"><span class="red">● Estação ao vivo</span> · {a}</div></div>')
    # 4: quadrado, faixa escura embaixo da capa com equalizador + AO VIVO; subtítulo "Rádio · Artista"
    return (f'<div class="card" style="width:176px"><div class="cov" style="height:160px"><img src="{img}">'
            f'<span class="band">{EQ} AO VIVO</span></div><div class="t">{t}</div><div class="s">Rádio · {a}</div></div>')


CARD_CSS = """
.pill{position:absolute;left:8px;top:8px;display:flex;align-items:center;gap:6px;background:rgba(14,11,8,.78);
backdrop-filter:blur(6px);padding:4px 9px 4px 8px;border-radius:12px;font:800 11px Manrope;letter-spacing:.3px}
.ring{box-shadow:0 0 0 2px rgba(255,59,74,.85),0 0 18px rgba(255,59,74,.35)}
.corner{position:absolute;right:10px;top:10px;width:22px;height:22px;border-radius:50%;background:rgba(14,11,8,.7);display:grid;place-items:center}
.red{color:#FF6B76;font-weight:700}
.band{position:absolute;left:0;right:0;bottom:0;padding:22px 10px 8px;display:flex;align-items:center;gap:7px;
font:800 11px Manrope;letter-spacing:.4px;color:#fff;background:linear-gradient(transparent,rgba(0,0,0,.85))}
.band .eq{color:#FF5562}
"""


def cards_page(v):
    names = {1: "Capa larga + selo (igual ao YouTube Music)", 2: "Pílula sobre a capa", 3: "Borda vermelha + 'Estação ao vivo'",
             4: "Faixa com equalizador na capa"}
    items = "".join(card(v, it, i) for i, it in enumerate(D))
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{BASE}{CARD_CSS} body{{height:330px}}</style></head>'
            f'<body><span class="tag">{v} · {names[v]}</span><div class="sec"><h2>Para ouvir junto</h2>'
            f'<div class="row">{items}</div></div></body></html>')


# ------------------------------------------------------------------ barra
IT = D[0]


def bar(v):
    img, t, a = thumb(IT), esc(IT["title"]), esc(artist(IT))
    dislike = '<g transform="translate(0 24) scale(1 -1)">' + I["like"] + '</g>'
    rate = f'<button class="b">{ico(dislike, 18)}</button>' \
           f'<button class="b">{ico(I["like"], 18)}</button><button class="b">{ico(I["more"], 18)}</button>'
    right = (f'<button class="b">{ico(I["vol"])}</button><span class="vol"><span style="width:65%"></span></span>'
             f'<button class="b">{ico(I["mini"], 18)}</button><button class="b">{ico(I["queue"])}</button>'
             f'<button class="b">{ico(I["up"])}</button>')
    cover = f'<div class="cv"><img src="{img}"></div>'
    if v == 1:  # fio do topo vira uma linha vermelha cheia (sem bolinha, não clicável); tempo vira o selo
        top = '<div class="seek full"></div>'
        left = (f'<button class="b dim">{ico(I["prev"])}</button><button class="pp">{PAUSE}</button>'
                f'<button class="b">{ico(I["next"])}</button><span class="live">AO VIVO</span>')
        mid = f'{cover}<div class="inf"><b>{t}</b><span>{a}</span></div>{rate}'
    elif v == 2:  # fio "respirando" (brilho correndo); ponto pulsando + há quanto tempo está ouvindo
        top = '<div class="seek flow"></div>'
        left = (f'<button class="b dim">{ico(I["prev"])}</button><button class="pp">{PAUSE}</button>'
                f'<button class="b">{ico(I["next"])}</button><span class="since">{DOT}<b>Ao vivo</b> · ouvindo há 12:48</span>')
        mid = f'{cover}<div class="inf"><b>{t}</b><span>{a}</span></div>{rate}'
    elif v == 3:  # selo junto do título; barra com atraso: dá para voltar e "Ir para o ao vivo"
        top = '<div class="seek dvr"><span style="width:86%"></span><i style="left:86%"></i></div>'
        left = (f'<button class="b">{ico(I["prev"])}</button><button class="pp">{PAUSE}</button>'
                f'<button class="b">{ico(I["next"])}</button><span class="t">−0:42</span>'
                f'<button class="golive">{ico(I["goto"], 14)} Ir para o ao vivo</button>')
        mid = f'{cover}<div class="inf"><b><span class="live sm">AO VIVO</span> {t}</b><span>{a}</span></div>{rate}'
    else:  # 4: sem barra de tempo; ■ parar no lugar de pausar; ícone de rádio + ponto na capa
        top = '<div class="seek glow"></div>'
        left = (f'<button class="pp stop">{STOP}</button><button class="b">{ico(I["next"])}</button>'
                f'<span class="radio">{ico(I["radio"], 18)} Estação ao vivo</span>')
        mid = (f'<div class="cv">{cover}<span class="cdot">{DOT}</span></div><div class="inf"><b>{t}</b>'
               f'<span>{a} · <span class="red">ao vivo</span></span></div>{rate}')
    return f'<footer>{top}<div class="grid"><div class="l">{left}</div><div class="c">{mid}</div><div class="r">{right}</div></div></footer>'


BAR_CSS = """
body{height:170px;display:flex;align-items:flex-end}footer{width:100%;position:relative;background:#140f0a;height:84px}
.grid{display:grid;grid-template-columns:330px 1fr 300px;align-items:center;height:100%;padding:0 18px}
.l,.r{display:flex;align-items:center;gap:6px}.r{justify-content:flex-end}.c{display:flex;align-items:center;gap:12px;justify-content:center;min-width:0}
.b{width:36px;height:36px;border-radius:50%}.b.dim{opacity:.35}.pp{width:46px;height:46px;border-radius:50%}
.pp.stop{background:#F6EFE3;color:#1A150E;width:42px;height:42px}
.cv{position:relative;flex:none}.cv img{width:46px;height:46px;border-radius:4px;object-fit:cover;display:block}
.inf{min-width:0;max-width:360px}.inf b{display:flex;align-items:center;gap:6px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.inf>span{display:block;color:#C8BFB0;font-size:13px}.red{color:#FF6B76;font-weight:700}
.vol{width:90px;height:4px;border-radius:2px;background:rgba(255,255,255,.18);position:relative}.vol span{position:absolute;inset:0 auto 0 0;background:#F6EFE3;border-radius:2px}
.seek{position:absolute;top:0;left:0;right:0;height:3px;background:rgba(255,255,255,.14)}
.seek.full{background:#E02A3A}
.seek.flow{background:linear-gradient(90deg,#7a1a22,#FF3B4A 45%,#ffb3b9 50%,#FF3B4A 55%,#7a1a22)}
.seek.dvr span{position:absolute;inset:0 auto 0 0;background:#F0CF9C}.seek.dvr i{position:absolute;top:50%;width:11px;height:11px;margin:-5.5px 0 0 -5.5px;border-radius:50%;background:#F6EFE3}
.seek.dvr::after{content:"";position:absolute;right:0;top:0;bottom:0;width:14%;background:repeating-linear-gradient(90deg,rgba(255,59,74,.55) 0 4px,transparent 4px 8px)}
.seek.glow{height:2px;background:#FF3B4A;box-shadow:0 0 12px 2px rgba(255,59,74,.55)}
.live{margin-left:8px}.live.sm{margin:0;font-size:9.5px;padding:1px 5px}
.since{margin-left:8px;display:flex;align-items:center;gap:7px;font-size:12.5px;color:#C8BFB0}.since b{color:#F6EFE3}
.t{font-size:12px;color:#C8BFB0;margin-left:8px}
.golive{margin-left:6px;display:flex;align-items:center;gap:5px;background:rgba(224,42,58,.18);color:#FF8F98;font:700 12px Manrope;padding:5px 10px;border-radius:14px}
.radio{margin-left:10px;display:flex;align-items:center;gap:7px;color:#FF8F98;font-weight:700;font-size:13px}
.cdot{position:absolute;right:-3px;top:-3px;width:14px;height:14px;border-radius:50%;background:#140f0a;display:grid;place-items:center}
.cdot .dot{width:8px;height:8px}
"""


def bar_page(v):
    names = {1: "Linha vermelha cheia + selo no lugar do tempo", 2: "Linha com brilho correndo + 'ouvindo há…'",
             3: "Pode voltar no tempo + 'Ir para o ao vivo'", 4: "Sem barra de tempo, ■ parar + 'Estação ao vivo'"}
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{BASE}{BAR_CSS}</style></head>'
            f'<body><span class="tag">{v} · {names[v]}</span>{bar(v)}</body></html>')


if __name__ == "__main__":
    for v in range(1, 5):
        (OUT / f"card-{v}.html").write_text(cards_page(v), encoding="utf-8")
        (OUT / f"barra-{v}.html").write_text(bar_page(v), encoding="utf-8")
    print("ok")
