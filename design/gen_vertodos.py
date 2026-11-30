"""6 jeitos de mostrar "ver todos" nas seções da barra lateral (dados reais da biblioteca)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402
import gen_lateral as LT  # noqa: E402

OUT = Path(__file__).parent / "vertodos"
OUT.mkdir(exist_ok=True)
e = H.e
PL, POD = LT.PLAYLISTS[:4], LT.PODCASTS[:2]
CHEV = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M6 9l6 6 6-6"/></svg>'
ARROW = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M9 5l7 7-7 7"/></svg>'
GRID = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/></svg>'


def rows(items):
    return "".join(f'<li><img src="{e(i["img"])}"><div><b>{e(i["title"])}</b><span>{e(i["sub"])}</span></div></li>'
                   for i in items)


def head(title, n, right=""):
    return f'<h4><span class="cv">{CHEV}</span>{title}<em>{n}</em><span class="r">{right}</span></h4>'


def section(n, title, items, total):
    more = total - len(items)
    if n == 1:   # "Mostrar mais" abre ali mesmo (sem sair da tela)
        return head(title, total) + f'<ul>{rows(items)}</ul><a class="more1">{CHEV}Mostrar mais {more}</a>'
    if n == 2:   # pílula no cabeçalho, alinhada à direita
        return head(title, total, f'<a class="pill">Ver todos</a>') + f"<ul>{rows(items)}</ul>"
    if n == 3:   # vira uma linha da própria lista
        return head(title, total) + (f'<ul>{rows(items)}<li class="morerow"><i>{GRID}</i><div><b>Ver todas</b>'
                                     f'<span>mais {more} {title.lower()}</span></div></li></ul>')
    if n == 4:   # cabeçalho inteiro clicável com seta ›, como no YouTube Music
        return f'<h4 class="link"><span class="cv">{CHEV}</span>{title}<em>{total}</em><span class="r arrow">{ARROW}</span></h4><ul>{rows(items)}</ul>'
    if n == 5:   # botão discreto de largura total
        return head(title, total) + f'<ul>{rows(items)}</ul><a class="more5">Ver todas ({total})</a>'
    # 6: pilha de capas das que faltam + "+N"
    stack = "".join(f'<img src="{e(i["img"])}" style="z-index:{9 - k}">' for k, i in enumerate(LT.PLAYLISTS[4:7] if title == "Playlists" else LT.PODCASTS[2:3] + LT.PLAYLISTS[5:7]))
    return head(title, total) + f'<ul>{rows(items)}</ul><a class="more6"><span class="stack">{stack}</span><b>+{more}</b><span>Ver todas</span>{ARROW}</a>'


CSS = """
*{box-sizing:border-box;margin:0;padding:0}html,body{width:320px;height:760px;overflow:hidden}
body{background:linear-gradient(170deg,#3b2f1f,#1A150E 70%);color:#F6EFE3;font:14px/1.35 Manrope,sans-serif;padding:16px 12px}
h4{display:flex;align-items:center;gap:6px;font:700 13px Manrope;color:#E6DCCB;padding:12px 8px 6px}
h4 em{font-style:normal;color:#9C927F;font-weight:600}.cv{color:#C8BFB0;display:grid}
h4 .r{margin-left:auto}h4.link{border-radius:10px;background:rgba(255,255,255,.06);padding:10px 10px}h4 .arrow{color:#F0CF9C;display:grid}
ul{list-style:none}li{display:grid;grid-template-columns:38px minmax(0,1fr);gap:10px;align-items:center;padding:5px 8px;border-radius:10px}
li img{width:38px;height:38px;border-radius:7px;object-fit:cover}li b,li span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
li b{font-weight:700;font-size:13.5px}li span{color:#C8BFB0;font-size:12px}
.more1{display:flex;align-items:center;gap:6px;color:#C8BFB0;font-weight:600;font-size:12.5px;padding:6px 10px}
.pill{font-size:11.5px;font-weight:700;color:#2C2315;background:#F0CF9C;padding:3px 10px;border-radius:11px}
.morerow i{width:38px;height:38px;border-radius:7px;display:grid;place-items:center;background:rgba(255,255,255,.08);color:#F0CF9C}
.morerow b{color:#F0CF9C}
.more5{display:block;margin:6px 8px 0;text-align:center;padding:7px;border-radius:16px;border:1px solid rgba(240,207,156,.35);color:#E6DCCB;font-weight:700;font-size:12.5px}
.more6{display:flex;align-items:center;gap:10px;margin:4px 8px 0;padding:6px 8px;border-radius:10px;background:rgba(255,255,255,.05);color:#C8BFB0;font-size:12.5px}
.stack{display:flex;position:relative;width:50px;height:28px}.stack img{width:28px;height:28px;border-radius:6px;object-fit:cover;margin-left:-11px;border:2px solid #241d14;position:relative}
.stack img:first-child{margin-left:0}.more6 b{color:#F6EFE3;font-size:13px}.more6 svg{margin-left:auto;color:#F0CF9C}
.tag{position:absolute;right:10px;bottom:10px;background:#F0CF9C;color:#2C2315;font:800 13px Manrope;padding:4px 10px;border-radius:10px}
"""


def page(n):
    body = section(n, "Playlists", PL, 16) + section(n, "Podcasts", POD, 9)
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{CSS}</style></head><body>{body}<span class="tag">{n}</span></body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok")
