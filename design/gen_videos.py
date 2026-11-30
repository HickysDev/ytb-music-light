"""4 versões do card de VÍDEO (16:9) para as fileiras de vídeos — com os vídeos reais do perfil do The Mönic."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "videos"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_videos.json"), encoding="utf-8"))[:8]
FONT = '<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=block" rel="stylesheet">'
PLAY = '<svg width="20" height="20" viewBox="0 0 24 24"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>'


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;")


def art(it):
    return ", ".join(a["name"] for a in it.get("artists") or [])


def views(it):
    return f'{it["views"]} visualizações' if it.get("views") else ""


def thumb(it):
    return it["thumbnails"][-1]["url"]


def card(v, it, i):
    t, a, img, vw = esc(it["title"]), esc(art(it)), thumb(it), views(it)
    first = " hot" if i == 0 else ""
    if v == 1:  # larga 16:9, como no YouTube Music: título e "artista • visualizações" embaixo
        return (f'<div class="card{first}" style="width:296px"><div class="cov" style="height:166px"><img src="{img}">'
                f'</div><div class="t">{t}</div><div class="s">{a} • {vw}</div></div>')
    if v == 2:  # estilo YouTube: pílula de visualizações no canto da capa, ▶ ao passar o mouse
        return (f'<div class="card{first}" style="width:280px"><div class="cov" style="height:158px"><img src="{img}">'
                f'<span class="views">{esc(it.get("views") or "")}</span>'
                f'{"<span class=play>" + PLAY + "</span>" if i == 0 else ""}</div>'
                f'<div class="t">{t}</div><div class="s">{a}</div></div>')
    if v == 3:  # cinema: maior, título por cima da imagem num degradê, nada embaixo
        return (f'<div class="card{first}" style="width:356px"><div class="cov" style="height:200px"><img src="{img}">'
                f'<div class="over"><b>{t}</b><span>{a} · {vw}</span></div></div></div>')
    # 4: compacta 16:9 com selo "VÍDEO" e ▶ central na capa
    return (f'<div class="card{first}" style="width:244px"><div class="cov" style="height:137px"><img src="{img}">'
            f'<span class="chip">{PLAY} VÍDEO</span>'
            f'{"<span class=play>" + PLAY + "</span>" if i == 0 else ""}</div>'
            f'<div class="t">{t}</div><div class="s">{a} • {esc(it.get("views") or "")}</div></div>')


CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{background:linear-gradient(160deg,#584321,#2C2315 45%,#1A150E);color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;width:1360px;height:350px;overflow:hidden}
.tag{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px}
.sec{padding:52px 32px 0}.head{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}
h2{font-size:19px;font-weight:700}.all{background:rgba(255,255,255,.08);border-radius:16px;padding:6px 14px;font-weight:600;font-size:13px}
.row{display:flex;gap:4px;overflow:hidden}.card{flex:none;padding:8px;border-radius:12px}.card.hot{background:rgba(255,255,255,.06)}
.cov{position:relative;border-radius:10px;overflow:hidden;background:#000}.cov img{display:block;width:100%;height:100%;object-fit:cover}
.t{font-weight:700;margin-top:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.s{color:#C8BFB0;font-size:13px;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.views{position:absolute;right:8px;bottom:8px;background:rgba(0,0,0,.78);font:700 11.5px Manrope;padding:2px 7px;border-radius:5px}
.play{position:absolute;left:50%;top:50%;width:46px;height:46px;margin:-23px 0 0 -23px;border-radius:50%;background:rgba(14,11,8,.82);display:grid;place-items:center;color:#F6EFE3}
.over{position:absolute;left:0;right:0;bottom:0;padding:34px 14px 12px;background:linear-gradient(transparent,rgba(0,0,0,.88))}
.over b{display:block;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.over span{display:block;color:#D9D2C5;font-size:12.5px;margin-top:2px}
.chip{position:absolute;left:8px;top:8px;display:flex;align-items:center;gap:4px;background:rgba(14,11,8,.78);font:800 10.5px Manrope;letter-spacing:.4px;padding:3px 8px 3px 5px;border-radius:10px}
.chip svg{width:12px;height:12px}
"""


def page(v):
    names = {1: "Larga 16:9 (como no YouTube Music)", 2: "Estilo YouTube: visualizações na capa",
             3: "Cinema: título sobre a imagem", 4: "Compacta com selo VÍDEO"}
    items = "".join(card(v, it, i) for i, it in enumerate(D))
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONT}<style>{CSS}</style></head><body>'
            f'<span class="tag">{v} · {names[v]}</span><div class="sec"><div class="head"><h2>Vídeos</h2>'
            f'<span class="all">Ver tudo</span></div><div class="row">{items}</div></div></body></html>')


if __name__ == "__main__":
    for v in range(1, 5):
        (OUT / f"{v}.html").write_text(page(v), encoding="utf-8")
    print("ok")
