"""4 versões do botão que liga/desliga a letra (barra do player e tela cheia), cada uma desligada e ligada."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "lyrbtn"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_fs.json"), encoding="utf-8"))
IMG = D["img"].replace("w120-h120", "w300-h300")
LINE = "Se a noite vier sem avisar"   # letra fictícia

MIC = ('<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
       'stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>')
LINES = ('<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
         'stroke-linecap="round"><path d="M5 7h14M5 12h11M5 17h7"/></svg>')
QUOTE = ('<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
         'stroke-linejoin="round"><path d="M4 5h16v11H9l-5 4z"/><path d="M8 9h8M8 12h5"/></svg>')


def svg(t, s):
    return t.replace("{s}", str(s))


def v1(on, s=16):  # pílula com texto (atual)
    return f'<span class="b1 {"on" if on else ""}">{svg(LINES, s)}Letra</span>'


def v2(on, s=20):  # microfone (karaokê) que acende, com pontinho embaixo quando ligado
    return f'<span class="b2 {"on" if on else ""}">{svg(MIC, s)}<i></i></span>'


def v3(on, s=0):  # chave liga/desliga com rótulo
    return f'<span class="b3 {"on" if on else ""}"><em>Letra</em><b><u></u></b></span>'


def v4(on, s=20):  # balão de fala com aspas, contorno acende e ganha um traço de destaque
    return f'<span class="b4 {"on" if on else ""}">{svg(QUOTE, s)}<small>{"Letra" if on else ""}</small></span>'


def bar(fn, on):
    sub = (f'<small class="ly">{LINE}</small>' if on else '<small>Official HIGE DANdism</small>')
    return (f'<div class="bar"><span>⏮</span><b class="pl">⏸</b><span>⏭</span><span class="tm">1:21 / 3:34</span>'
            f'<img src="{IMG}"><div class="tt"><div>{D["title"]}</div>{sub}</div><div class="sp"></div>'
            f'<span>⏱</span><span>🔊</span><i class="vol"></i>{fn(on)}<span>⟲</span><span>⤨</span><span>☰</span></div>')


def fs(fn):
    return (f'<div class="fs"><div class="ctl"><span>⏮</span><b class="pl big">⏸</b><span>⏭</span><div class="sp"></div>'
            f'{fn(True, 20)}<span>👍</span><span>🔊</span><i class="vol"></i></div>'
            f'<p class="cur">{LINE}</p><p class="nx">a gente acende o farol</p></div>')


CSS = """*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1100px;height:560px;overflow:hidden}
body{color:#F6EFE3;font:14px/1.35 'Segoe UI','Noto Sans JP',sans-serif;background:linear-gradient(135deg,#3a2414,#17110b 70%);padding:56px 30px}
.tag{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 14px sans-serif;padding:5px 12px;border-radius:12px}
.lbl{font:800 11px sans-serif;letter-spacing:1.4px;color:rgba(246,239,227,.45);margin:14px 0 6px}
.bar{display:flex;align-items:center;gap:14px;height:72px;padding:0 16px;background:rgba(0,0,0,.35);border-radius:12px;font-size:17px}
.bar img{width:44px;height:44px;border-radius:6px;margin-left:40px}.tt small{display:block;color:rgba(246,239,227,.6)}.tt .ly{color:#fff;font-weight:700}
.tm{font-size:12px;color:rgba(246,239,227,.6)}.sp{flex:1}.vol{display:inline-block;width:70px;height:3px;background:#F0CF9C;border-radius:2px}
.pl{width:40px;height:40px;border-radius:50%;background:#F6EFE3;color:#2C2315;display:grid;place-items:center;font-size:14px}.pl.big{width:58px;height:58px}
.fs{width:560px;padding:20px 26px;border-radius:14px;background:rgba(0,0,0,.28)}
.ctl{display:flex;align-items:center;gap:16px;font-size:20px}.cur{font-size:24px;font-weight:800;margin-top:22px}.nx{font-size:16px;font-weight:700;color:rgba(246,239,227,.4);margin-top:4px}
.b1{display:inline-flex;align-items:center;gap:6px;height:30px;padding:0 12px 0 8px;border-radius:15px;background:rgba(255,255,255,.08);color:#C8BFB0;font-weight:700;font-size:13px}
.b1.on{background:#F0CF9C;color:#2C2315}
.b2{position:relative;display:inline-grid;place-items:center;width:36px;height:36px;border-radius:50%;color:#C8BFB0}
.b2.on{color:#F0CF9C;background:rgba(240,207,156,.14)}.b2 i{position:absolute;bottom:-3px;width:5px;height:5px;border-radius:50%;background:#F0CF9C;display:none}.b2.on i{display:block}
.b3{display:inline-flex;align-items:center;gap:8px;font-weight:700;font-size:13px;color:#C8BFB0}.b3.on{color:#F6EFE3}
.b3 b{width:34px;height:20px;border-radius:10px;background:rgba(255,255,255,.18);position:relative}.b3 u{position:absolute;top:3px;left:3px;width:14px;height:14px;border-radius:50%;background:#F6EFE3}
.b3.on b{background:#F0CF9C}.b3.on u{left:17px;background:#2C2315}.b3 em{font-style:normal}
.b4{display:inline-flex;align-items:center;gap:6px;color:#C8BFB0;padding:4px 6px;border-bottom:2px solid transparent}
.b4.on{color:#F0CF9C;border-bottom-color:#F0CF9C}.b4 small{font-weight:800;font-size:12px}
.row{display:flex;gap:30px;align-items:flex-start}
"""
NAMES = {1: "Pílula com texto (atual)", 2: "Microfone de karaokê que acende", 3: "Chave liga/desliga", 4: "Balão de letra com traço"}
for n, fn in enumerate((v1, v2, v3, v4), 1):
    body = (f'<div class="lbl">BARRA DO PLAYER · DESLIGADA</div>{bar(fn, False)}'
            f'<div class="lbl">BARRA DO PLAYER · LIGADA (a linha cantada no lugar do artista)</div>{bar(fn, True)}'
            f'<div class="lbl">TELA CHEIA · LIGADA</div>{fs(fn)}')
    (OUT / f"{n}.html").write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>'
                                   f'<span class="tag">{n} · {NAMES[n]}</span>{body}</body></html>', encoding="utf-8")
print("ok")
