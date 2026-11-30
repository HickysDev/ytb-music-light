"""6 versões dos botões do cabeçalho de playlist/álbum com ícones no lugar de texto (moldura C)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

P = json.load(open(Path(__file__).with_name("data_playlist.json"), encoding="utf-8"))
OUT = Path(__file__).parent / "acoes"
OUT.mkdir(exist_ok=True)
e = H.e
IMG = P["img"]

SVG = {
    "play": '<path d="M7 4.5v15l13-7.5z" fill="currentColor" stroke="none"/>',
    "shuffle": H.ICONS["shuffle"],
    "radio": '<circle cx="12" cy="12" r="2" fill="currentColor"/><path d="M8.5 15.5a5 5 0 0 1 0-7M15.5 8.5a5 5 0 0 1 0 7M5.6 18.4a9 9 0 0 1 0-12.8M18.4 5.6a9 9 0 0 1 0 12.8"/>',
    "queue": '<path d="M4 6h12M4 11h12M4 16h7M17 14v6M14 17h6"/>',
    "save": '<path d="M7 4h10v16l-5-4-5 4z"/>',
    "saved": '<path d="M7 4h10v16l-5-4-5 4z" fill="currentColor"/>',
    "more": '<circle cx="5" cy="12" r="1.6" fill="currentColor"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/><circle cx="19" cy="12" r="1.6" fill="currentColor"/>',
    "download": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
}


def ic(name, size=20):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{SVG[name]}</svg>')


def tip(text):
    return f'<span class="tip">{e(text)}</span>'


def header(actions, cover_extra=""):
    return f'''<section class="hd"><div class="cv"><img src="{e(IMG)}">{cover_extra}</div>
<div class="meta"><span class="kick">Playlist</span><h1>Replay Mix</h1><b>YouTube Music</b><span class="mut">Pública</span>
<span class="mut">Uma mistura das músicas que você mais tem escutado nas últimas semanas.</span>{actions}</div></section>'''


def variant(n):
    if n == 1:   # como no YouTube Music: ▶ grande + ícones redondos com contorno
        acts = (f'<div class="acts"><button class="play big">{ic("play", 26)}</button>'
                f'<button class="circ">{ic("shuffle")}</button><button class="circ">{ic("radio")}</button>'
                f'<button class="circ">{ic("queue")}</button><button class="circ hov">{ic("save")}{tip("Salvar na biblioteca")}</button></div>')
        return header(acts)
    if n == 2:   # "Tocar" continua com texto (ação principal); o resto vira ícone
        acts = (f'<div class="acts"><button class="pill">{ic("play", 18)}Tocar</button>'
                f'<button class="sq">{ic("shuffle")}</button><button class="sq">{ic("radio")}</button>'
                f'<button class="sq hov">{ic("queue")}{tip("Adicionar à fila")}</button><button class="sq">{ic("save")}</button></div>')
        return header(acts)
    if n == 3:   # estilo Spotify: ▶ grande, aleatório e salvar visíveis; rádio e fila no menu ⋯
        acts = (f'<div class="acts"><button class="play big">{ic("play", 26)}</button>'
                f'<button class="bare">{ic("shuffle", 26)}</button><button class="bare">{ic("save", 26)}</button>'
                f'<button class="bare">{ic("more", 26)}</button>'
                f'<div class="menu"><a>{ic("radio", 16)}Iniciar rádio</a><a>{ic("queue", 16)}Adicionar à fila</a>'
                f'<a>{ic("download", 16)}Copiar link</a></div></div>')
        return header(acts)
    if n == 4:   # barra única de ícones (segmentada) ao lado do ▶
        acts = (f'<div class="acts"><button class="play">{ic("play", 22)}</button>'
                f'<div class="seg">{ic("shuffle")}<i></i>{ic("radio")}<i></i>{ic("queue")}<i></i>{ic("save")}</div></div>')
        return header(acts)
    if n == 5:   # ▶ e aleatório grandes (as duas ações mais usadas); o resto pequeno e discreto
        acts = (f'<div class="acts"><button class="play big">{ic("play", 26)}</button>'
                f'<button class="play big alt">{ic("shuffle", 24)}</button><span class="gap"></span>'
                f'<button class="mini">{ic("radio", 18)}</button><button class="mini">{ic("queue", 18)}</button>'
                f'<button class="mini">{ic("save", 18)}</button><button class="mini">{ic("more", 18)}</button></div>')
        return header(acts)
    # 6: ▶ flutuando sobre a capa; embaixo do título só ícones discretos
    acts = (f'<div class="acts"><button class="mini">{ic("shuffle", 18)}</button><button class="mini">{ic("radio", 18)}</button>'
            f'<button class="mini">{ic("queue", 18)}</button><button class="mini on">{ic("saved", 18)}</button></div>')
    return header(acts, f'<button class="play big float">{ic("play", 26)}</button>')


CSS = """
*{box-sizing:border-box;margin:0;padding:0}html,body{width:1200px;height:430px;overflow:hidden}
body{background:linear-gradient(160deg,#584321 0%,#2C2315 45%,#1A150E 100%);color:#F6EFE3;font:15px/1.4 Manrope,sans-serif;padding:26px}
button{border:0;background:none;color:inherit;font:inherit;cursor:pointer}
.hd{display:flex;gap:36px;align-items:center;padding:28px;border-radius:22px;background:rgba(0,0,0,.18)}
.cv{position:relative;width:300px;height:300px;flex:none}.cv img{width:300px;height:300px;border-radius:16px;object-fit:cover;display:block}
.meta{display:flex;flex-direction:column;gap:6px;min-width:0}.kick{color:#F0CF9C;font-weight:700;font-size:14px}
h1{font:800 64px/1.05 Manrope;letter-spacing:-1.5px;margin:4px 0 8px}.mut{color:#C8BFB0;font-size:15px}
.acts{display:flex;align-items:center;gap:12px;margin-top:16px;position:relative}
.play{width:52px;height:52px;border-radius:50%;background:#F0CF9C;color:#2C2315;display:grid;place-items:center}
.play.big{width:60px;height:60px;box-shadow:0 8px 22px rgba(0,0,0,.35)}.play svg{margin-left:3px}
.play.alt{background:rgba(255,255,255,.12);color:#F6EFE3}.play.alt svg{margin-left:0}
.circ{width:46px;height:46px;border-radius:50%;border:1.5px solid rgba(240,207,156,.45);display:grid;place-items:center;position:relative}
.circ.hov{background:rgba(255,255,255,.1)}
.pill{display:inline-flex;align-items:center;gap:8px;height:44px;padding:0 22px 0 18px;border-radius:22px;background:#F0CF9C;color:#2C2315;font-weight:800}
.sq{width:44px;height:44px;border-radius:12px;background:rgba(255,255,255,.08);display:grid;place-items:center;position:relative}
.sq.hov{background:rgba(255,255,255,.16)}
.bare{width:44px;height:44px;display:grid;place-items:center;color:#C8BFB0}
.menu{position:absolute;left:150px;top:52px;background:#2A221A;border-radius:12px;padding:6px;box-shadow:0 12px 30px rgba(0,0,0,.5);display:flex;flex-direction:column;min-width:200px;z-index:3}
.menu a{display:flex;align-items:center;gap:10px;padding:9px 12px;border-radius:8px;font-size:14px}.menu a:first-child{background:rgba(255,255,255,.08)}
.seg{display:flex;align-items:center;gap:14px;height:46px;padding:0 18px;border-radius:23px;background:rgba(255,255,255,.08)}
.seg i{width:1px;height:20px;background:rgba(255,255,255,.15)}
.gap{width:8px}.mini{width:38px;height:38px;border-radius:50%;display:grid;place-items:center;color:#C8BFB0;background:rgba(255,255,255,.06)}
.mini.on{color:#F0CF9C}
.float{position:absolute;right:14px;bottom:14px}
.tip{position:absolute;top:-36px;left:50%;transform:translateX(-50%);white-space:nowrap;background:#0f0c08;color:#F6EFE3;font-size:12px;padding:5px 9px;border-radius:7px}
"""


def page(n):
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{CSS}</style></head><body>{variant(n)}</body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok")
