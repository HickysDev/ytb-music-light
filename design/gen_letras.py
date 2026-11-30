"""Exemplos de todas as telas onde a letra sincronizada (karaokê) pode aparecer. Letra fictícia (sem direitos)."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "letras"
OUT.mkdir(exist_ok=True)
D = json.load(open(Path(__file__).with_name("data_fs.json"), encoding="utf-8"))
IMG = D["img"].replace("w120-h120", "w600-h600")
TITLE, ARTIST, ALBUM = D["title"], "Official HIGE DANdism", D["album"]
# letra inventada só para o exemplo
LY = ["A cidade acordou devagar", "e o rádio tocava baixinho", "eu contei os minutos sem pressa",
      "esperando você no caminho", "Se a noite vier sem avisar", "a gente acende o farol",
      "e canta mais alto que o vento", "até nascer outro sol", "Ô-ô, mais uma vez", "ô-ô, mais uma vez"]
CUR = 4          # linha atual
FILL = 62        # % da linha atual já cantada (o "preenchimento" de karaokê)


def lines(cls="", around=None, size_cur=None):
    out = []
    rng = range(len(LY)) if around is None else range(max(0, CUR - around[0]), min(len(LY), CUR + around[1] + 1))
    for i in rng:
        t = LY[i]
        if i < CUR:
            out.append(f'<p class="past">{t}</p>')
        elif i == CUR:
            out.append(f'<p class="cur" style="--f:{FILL}%"><span>{t}</span></p>')
        else:
            out.append(f'<p class="next">{t}</p>')
    return f'<div class="ly {cls}">{"".join(out)}</div>'


SRC = '<div class="src">Sincronizada · YouTube Music <span class="off">−0,5 s</span><span class="off">+0,5 s</span></div>'
BAR = (f'<div class="pbar"><div class="seek"><i style="width:38%"></i></div><div class="prow"><span>⏮</span><b>⏸</b><span>⏭</span>'
       f'<span class="tm">1:21 / 3:34</span><img src="{IMG}"><div class="pt"><div>{TITLE}</div><small>{ARTIST}</small></div>'
       f'<div class="sp"></div><span class="lyb on">♪≡</span><span>🔊</span></div></div>')


def s1():  # painel lateral (aba Letra) em karaokê
    return (f'<div class="side"><div class="nav">Início<br>Explorar<br>Biblioteca</div></div><div class="main"><div class="ghost"></div></div>'
            f'<div class="panel"><div class="tabs"><span>A seguir</span><span class="on">Letra</span><span>Relacionados</span></div>'
            f'{lines("small", (3, 4))}{SRC}</div>{BAR}')


def s2():  # Tocando agora (janela normal): Música | Vídeo | Letra
    return (f'<div class="np"><div class="top"><span class="ghostbtn">‹ Voltar</span><div class="seg"><span>Música</span><span>Vídeo</span>'
            f'<span class="on">Letra</span></div><span class="ghostbtn">⛶ Tela cheia</span></div>'
            f'<div class="npbody"><div class="npl"><img src="{IMG}"><h3>{TITLE}</h3><small>{ARTIST}</small></div>'
            f'{lines("mid", (2, 4))}</div></div>{BAR}')


def s3():  # tela cheia, modo letra: a letra no centro, capa pequena no canto
    return (f'<div class="fsbg"></div>{lines("big", (2, 3))}<div class="fsmini"><img src="{IMG}"><div><b>{TITLE}</b><small>{ARTIST}</small>'
            f'</div></div><div class="fsctl"><span>⏮</span><b>⏸</b><span>⏭</span><div class="seek w"><i style="width:38%"></i></div>'
            f'<span class="lyb on">♪≡ Letra</span></div><span class="esc">Esc para sair</span>')


def s4():  # tela cheia cinema (atual) + faixa de letra sob os controles
    return (f'<div class="fsbg"></div><div class="cine"><img src="{IMG}"><div class="info"><small class="kick">TOCANDO AGORA</small>'
            f'<h1>{TITLE}</h1><p>{ARTIST} · {ALBUM}</p><div class="seek w"><i style="width:38%"></i></div>'
            f'<div class="ctl"><span>⏮</span><b>⏸</b><span>⏭</span><span class="lyb on">♪≡</span></div>'
            f'{lines("strip", (1, 1))}</div></div>')


def s5():  # barra do player: a linha atual sob o título (sem abrir nada)
    return (f'<div class="side"><div class="nav">Início<br>Explorar<br>Biblioteca</div></div><div class="main"><div class="ghost"></div></div>'
            f'<div class="pbar big"><div class="seek"><i style="width:38%"></i></div><div class="prow"><span>⏮</span><b>⏸</b><span>⏭</span>'
            f'<span class="tm">1:21 / 3:34</span><img src="{IMG}"><div class="pt"><div>{TITLE}</div>'
            f'<small class="cline"><span style="--f:{FILL}%">♪ {LY[CUR]}</span></small></div><div class="sp"></div>'
            f'<span class="lyb on">♪≡</span><span>🔊</span></div></div><div class="callout">a linha atual troca sozinha,<br>com o preenchimento de karaokê</div>')


def s6():  # miniplayer com a linha atual e a próxima
    return (f'<div class="desk"></div><div class="mini"><img src="{IMG}"><div class="mt"><b>{TITLE}</b><small>{ARTIST}</small></div>'
            f'<div class="mly"><p class="cur" style="--f:{FILL}%"><span>{LY[CUR]}</span></p><p class="next">{LY[CUR + 1]}</p></div>'
            f'<div class="mctl"><span>⏮</span><b>⏸</b><span>⏭</span><span class="lyb on">♪≡</span></div>'
            f'<div class="seek"><i style="width:38%"></i></div></div>')


CSS = f"""*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:1200px;height:740px;overflow:hidden}}
body{{position:relative;color:#F6EFE3;font:15px/1.35 'Segoe UI','Noto Sans JP',sans-serif;background:linear-gradient(135deg,#3a2414,#17110b 70%)}}
.tag{{position:absolute;left:16px;top:12px;background:#F0CF9C;color:#2C2315;font:800 14px sans-serif;padding:5px 12px;border-radius:12px;z-index:50}}
.side{{position:absolute;left:0;top:0;bottom:84px;width:210px;padding:60px 22px;color:rgba(246,239,227,.6);line-height:2.2}}
.main{{position:absolute;left:210px;right:380px;top:0;bottom:84px;padding:60px 30px}}.ghost{{height:100%;border-radius:14px;background:rgba(255,255,255,.04)}}
.panel{{position:absolute;right:0;top:0;bottom:84px;width:380px;background:rgba(0,0,0,.25);border-top-left-radius:18px;padding:52px 26px 16px}}
.tabs{{display:flex;gap:22px;color:rgba(246,239,227,.5);font-weight:700;margin-bottom:18px}}.tabs .on{{color:#F6EFE3;border-bottom:2px solid #F0CF9C;padding-bottom:6px}}
.ly p{{margin:10px 0;font-weight:800;transition:none}}
.ly .past{{color:rgba(246,239,227,.32)}}.ly .next{{color:rgba(246,239,227,.55)}}
.ly .cur span{{background:linear-gradient(90deg,#FFFFFF var(--f),rgba(246,239,227,.5) var(--f));-webkit-background-clip:text;background-clip:text;color:transparent}}
.ly.small p{{font-size:20px}}.ly.small .cur{{font-size:24px}}
.ly.mid{{flex:1;padding-left:40px}}.ly.mid p{{font-size:28px;margin:14px 0}}.ly.mid .cur{{font-size:34px}}
.ly.big{{position:absolute;left:0;right:0;top:120px;text-align:center}}.ly.big p{{font-size:40px;margin:18px 0}}.ly.big .cur{{font-size:54px}}
.ly.big .past{{color:rgba(246,239,227,.22)}}
.ly.strip{{margin-top:26px}}.ly.strip p{{font-size:20px;margin:6px 0}}.ly.strip .cur{{font-size:26px}}
.src{{position:absolute;bottom:22px;left:26px;right:26px;font-size:12px;color:rgba(246,239,227,.45);display:flex;gap:8px;align-items:center}}
.off{{border:1px solid rgba(255,255,255,.2);border-radius:10px;padding:1px 8px}}.src .off:first-of-type{{margin-left:auto}}
.pbar{{position:absolute;left:0;right:0;bottom:0;height:84px;background:rgba(0,0,0,.35)}}
.seek{{height:3px;background:rgba(255,255,255,.18);position:relative}}.seek i{{position:absolute;inset:0 auto 0 0;background:#F0CF9C}}
.seek.w{{height:4px;border-radius:2px;margin:24px 0 18px;flex:1}}
.prow{{display:flex;align-items:center;gap:16px;padding:12px 18px;font-size:18px}}.prow b,.fsctl b,.ctl b,.mctl b{{width:44px;height:44px;border-radius:50%;background:#F6EFE3;color:#2C2315;display:grid;place-items:center;font-size:16px}}
.prow img{{width:46px;height:46px;border-radius:6px;margin-left:120px}}.pt small{{color:rgba(246,239,227,.6)}}.tm{{font-size:13px;color:rgba(246,239,227,.6)}}.sp{{flex:1}}
.lyb{{border-radius:16px;padding:4px 10px;font-size:14px;font-weight:800}}.lyb.on{{background:rgba(240,207,156,.22);color:#F0CF9C}}
.np{{position:absolute;inset:0 0 84px 0;padding:20px 30px}}.top{{display:flex;justify-content:space-between;align-items:center}}
.ghostbtn{{border:1px solid rgba(255,255,255,.25);border-radius:19px;padding:7px 16px;font-weight:700}}
.seg{{display:flex;background:rgba(0,0,0,.35);border-radius:17px;padding:3px}}.seg span{{padding:6px 16px;border-radius:15px;font-weight:700}}.seg .on{{background:rgba(255,255,255,.22)}}
.npbody{{display:flex;align-items:center;gap:20px;padding:30px 40px 0}}.npl{{width:300px;text-align:center}}.npl img{{width:280px;height:280px;border-radius:14px}}
.npl h3{{margin-top:14px;font-size:22px}}.npl small{{color:rgba(246,239,227,.6)}}
.fsbg{{position:absolute;inset:-60px;background:url({IMG}) center/cover;filter:blur(70px) saturate(1.2);opacity:.45}}
.fsmini{{position:absolute;left:40px;bottom:36px;display:flex;align-items:center;gap:14px}}.fsmini img{{width:64px;height:64px;border-radius:10px}}.fsmini small{{display:block;color:rgba(246,239,227,.6)}}
.fsctl{{position:absolute;right:40px;bottom:40px;width:560px;display:flex;align-items:center;gap:16px;font-size:20px}}
.esc{{position:absolute;right:30px;top:20px;font-size:13px;color:rgba(246,239,227,.5)}}
.cine{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;gap:70px}}.cine img{{width:440px;height:440px;border-radius:14px}}
.info{{width:470px}}.kick{{font:800 12px sans-serif;letter-spacing:2px;color:#F0CF9C}}.info h1{{font-size:44px;margin:8px 0}}.info p{{color:rgba(246,239,227,.7)}}
.ctl{{display:flex;align-items:center;gap:18px;font-size:20px}}.ctl .lyb{{margin-left:auto}}
.pbar.big .pt{{max-width:360px}}.cline span{{background:linear-gradient(90deg,#F6EFE3 var(--f),rgba(246,239,227,.5) var(--f));-webkit-background-clip:text;background-clip:text;color:transparent;font-weight:700}}
.callout{{position:absolute;left:470px;bottom:100px;background:#F0CF9C;color:#2C2315;font-weight:700;font-size:13px;padding:8px 12px;border-radius:10px}}
.desk{{position:absolute;inset:0;background:linear-gradient(135deg,#1d2733,#0d1218)}}
.mini{{position:absolute;right:60px;bottom:60px;width:360px;background:rgba(26,21,14,.92);border-radius:16px;padding:16px;box-shadow:0 20px 60px rgba(0,0,0,.6);display:grid;grid-template-columns:64px 1fr;gap:12px}}
.mini img{{width:64px;height:64px;border-radius:10px}}.mt small{{display:block;color:rgba(246,239,227,.6)}}
.mly{{grid-column:1/3}}.mly p{{font-weight:800;margin:4px 0}}.mly .cur{{font-size:18px}}.mly .next{{font-size:14px;color:rgba(246,239,227,.5)}}
.mly .cur span{{background:linear-gradient(90deg,#FFFFFF var(--f),rgba(246,239,227,.5) var(--f));-webkit-background-clip:text;background-clip:text;color:transparent}}
.mctl{{grid-column:1/3;display:flex;align-items:center;gap:16px;font-size:18px}}.mctl .lyb{{margin-left:auto}}.mini .seek{{grid-column:1/3}}
"""
NAMES = {1: "Painel lateral · aba Letra em karaokê", 2: "Tocando agora · Música | Vídeo | Letra",
         3: "Tela cheia · modo Letra", 4: "Tela cheia cinema · faixa de letra",
         5: "Barra do player · linha atual", 6: "Miniplayer · linha atual e próxima"}
for n, fn in enumerate((s1, s2, s3, s4, s5, s6), 1):
    (OUT / f"{n}.html").write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>'
                                   f'{fn()}<span class="tag">{n} · {NAMES[n]}</span></body></html>', encoding="utf-8")
print("ok")
