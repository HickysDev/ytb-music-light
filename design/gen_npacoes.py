"""4 versões da linha de ações do Tocando agora (curtir, salvar, rádio, artista) com ícones."""
from pathlib import Path

OUT = Path(__file__).parent / "npacoes"
OUT.mkdir(exist_ok=True)
FONT = '<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=block" rel="stylesheet">'
TITLE = "Luan Pereira - Rádio do Peão Atualizado - Sertanejo e Hits"
SUB = "Luan Pereira LP"

I = {
    "like": '<path d="M7 10v11H4V10zM7 10l4-7c1.5 0 2.5 1 2.5 2.5V9h5.2a2 2 0 0 1 2 2.3l-1.3 7.5a2 2 0 0 1-2 1.7H7"/>',
    "save": '<path d="M4 6h11M4 11h11M4 16h7M18 13v7M14.5 16.5h7"/>',
    "radio": '<circle cx="12" cy="12" r="2"/><path d="M8.5 8.5a5 5 0 0 0 0 7M15.5 8.5a5 5 0 0 1 0 7M5.5 5.5a9 9 0 0 0 0 13M18.5 5.5a9 9 0 0 1 0 13"/>',
    "artist": '<circle cx="12" cy="8" r="4"/><path d="M4.5 21a7.5 7.5 0 0 1 15 0"/>',
    "share": '<path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7M16 6l-4-4-4 4M12 2v13"/>',
    "more": '<circle cx="12" cy="5" r="1.6" fill="currentColor"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/><circle cx="12" cy="19" r="1.6" fill="currentColor"/>',
}
DIS = '<g transform="translate(0 24) scale(1 -1)">' + I["like"] + '</g>'


def ic(path, s=20):
    return (f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{path}</svg>')


def v1():  # só ícones, círculos iguais, com legenda no tooltip (mostrado no 1º)
    btns = "".join(f'<button class="c">{ic(I[k])}{"<span class=tip>" + tip + "</span>" if k == "save" else ""}</button>'
                   for k, tip in (("like", "Curtir"), ("save", "Salvar em playlist"), ("radio", "Iniciar rádio"),
                                  ("artist", "Ir para o artista"), ("more", "Mais")))
    return f'<div class="acts">{btns}</div>'


def v2():  # pílulas arredondadas com ícone + texto
    btns = "".join(f'<button class="p">{ic(I[k], 18)}<span>{t}</span></button>'
                   for k, t in (("save", "Salvar"), ("radio", "Rádio"), ("artist", "Artista")))
    return f'<div class="acts"><button class="p like">{ic(I["like"], 18)}{ic(DIS, 18)}</button>{btns}</div>'


def v3():  # estilo YouTube Music: grupo 👍|👎 numa pílula + ícones com legenda embaixo
    items = "".join(f'<button class="lab">{ic(I[k], 22)}<span>{t}</span></button>'
                    for k, t in (("save", "Salvar"), ("radio", "Rádio"), ("artist", "Artista"), ("share", "Compartilhar")))
    return (f'<div class="acts"><div class="lab"><div class="pair">{ic(I["like"], 20)}<i></i>{ic(DIS, 20)}</div>'
            f'<span>Avaliar</span></div>{items}</div>')


def v4():  # dock de vidro: uma barra única com ícones e divisórias, curtir em destaque
    return (f'<div class="acts"><div class="dock"><button class="d on">{ic(I["like"], 20)}</button><i></i>'
            f'<button class="d">{ic(I["save"], 20)}</button><button class="d">{ic(I["radio"], 20)}</button>'
            f'<button class="d">{ic(I["artist"], 20)}</button><i></i><button class="d">{ic(I["more"], 20)}</button></div></div>')


CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{width:860px;height:300px;overflow:hidden;color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;
background:radial-gradient(ellipse at 50% 0%,#5a3a2a,#2a1a14 55%,#140d0a)}
.tag{position:absolute;left:14px;top:12px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px}
.wrap{padding-top:96px;text-align:center}h1{font-size:27px;font-weight:800}.sub{color:#C8BFB0;font-size:13px;margin:8px 0 18px}
.acts{display:flex;justify-content:center;align-items:center;gap:10px}
button{border:0;background:none;color:#F6EFE3;display:grid;place-items:center;position:relative}
.c{width:44px;height:44px;border-radius:50%;background:rgba(255,255,255,.10)}
.tip{position:absolute;top:52px;white-space:nowrap;background:#2C2315;border:1px solid rgba(240,207,156,.25);padding:4px 8px;border-radius:6px;font-size:12px}
.p{display:flex;align-items:center;gap:7px;height:38px;padding:0 16px;border-radius:19px;background:rgba(255,255,255,.10);font-weight:700}
.p.like{gap:14px}
.lab{display:flex;flex-direction:column;align-items:center;gap:6px;width:86px;font-size:12px;font-weight:600;color:#D9D2C5}
.lab svg{color:#F6EFE3}
.pair{display:flex;align-items:center;gap:12px;height:40px;padding:0 14px;border-radius:20px;background:rgba(255,255,255,.12)}
.pair i{width:1px;height:20px;background:rgba(255,255,255,.25)}
.lab:not(:first-child)>svg{width:40px;height:40px;padding:9px;border-radius:50%;background:rgba(255,255,255,.10)}
.dock{display:flex;align-items:center;gap:4px;padding:6px;border-radius:28px;background:rgba(20,14,10,.55);border:1px solid rgba(255,255,255,.08);
box-shadow:0 10px 30px rgba(0,0,0,.35);backdrop-filter:blur(12px)}
.dock i{width:1px;height:24px;background:rgba(255,255,255,.14);margin:0 4px}
.d{width:44px;height:44px;border-radius:50%}.d.on{background:#F0CF9C;color:#2C2315}
"""


def page(v, body):
    names = {1: "Só ícones em círculos (legenda no tooltip)", 2: "Pílulas com ícone + texto",
             3: "Estilo YouTube Music: ícones com legenda", 4: "Dock: uma barra só"}
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{CSS}</style></head><body>'
            f'<span class="tag">{v} · {names[v]}</span><div class="wrap"><h1>{TITLE}</h1><div class="sub">{SUB}</div>'
            f'{body}</div></body></html>')


if __name__ == "__main__":
    for v, fn in ((1, v1), (2, v2), (3, v3), (4, v4)):
        (OUT / f"{v}.html").write_text(page(v, fn()), encoding="utf-8")
    print("ok")
