"""6 organizações da tela Configurações (opções reais do app), na moldura C."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_home as H  # noqa: E402

OUT = Path(__file__).parent / "settings"
OUT.mkdir(exist_ok=True)


def tog(on):
    return f'<span class="tg{" on" if on else ""}"><i></i></span>'


def seg(opts, active):
    return '<span class="sg">' + "".join(f'<a class="{"on" if o == active else ""}">{o}</a>' for o in opts) + "</span>"


def slider(v, label):
    return f'<span class="sl"><span class="tr"><i style="width:{v}%"></i><b style="left:{v}%"></b></span><em>{label}</em></span>'


ITEMS = [
    ("Áudio", "Qualidade", "Alta usa ~130 kbps; Baixa economiza dados.", seg(["Alta", "Normal", "Baixa"], "Alta")),
    ("Áudio", "Normalizar volume", "Abaixa faixas mais altas que o padrão, sem distorcer.", tog(True)),
    ("Reprodução", "Crossfade", "Mistura o fim de uma música com o começo da próxima.", slider(25, "3 s")),
    ("Sistema", "Avisar troca de música", "Mostra uma notificação quando a janela não está em foco.", tog(False)),
    ("Sistema", "Iniciar com o Windows", "Abre minimizado na bandeja ao ligar o computador.", tog(True)),
]
ACCOUNT = ('<div class="acc"><span class="avatar">H</span><div><b>Hickys</b><span>@Hickysgamer</span></div>'
           '<button class="ghost">Sair da conta</button></div>')


def rows(items, desc=True):
    return "".join(f'<div class="rw"><div><b>{t}</b>{f"<span>{d}</span>" if desc else ""}</div>{c}</div>' for _, t, d, c in items)


def grouped():
    out = ""
    for g in ("Áudio", "Reprodução", "Sistema"):
        out += f'<section class="grp"><h2>{g}</h2><div class="box">{rows([i for i in ITEMS if i[0] == g])}</div></section>'
    return out + f'<section class="grp"><h2>Conta</h2><div class="box">{ACCOUNT}</div></section>'


def layout(n):
    if n == 1:
        return f'<div class="dim"></div><div class="dlg"><h1>Configurações</h1>{rows(ITEMS, False)}{ACCOUNT}<div class="ft"><button class="ghost">Cancelar</button><button class="cta">Salvar</button></div></div>'
    if n == 2:
        return f'<h1>Configurações</h1>{grouped()}'
    if n == 3:
        nav = "".join(f'<a class="{"on" if g == "Áudio" else ""}">{g}</a>' for g in ("Áudio", "Reprodução", "Sistema", "Conta", "Sobre"))
        return (f'<h1>Configurações</h1><div class="two"><nav>{nav}</nav><div><h2 class="h">Áudio</h2>'
                f'<div class="box">{rows([i for i in ITEMS if i[0] == "Áudio"])}</div></div></div>')
    if n == 4:
        cards = "".join(f'<div class="cd"><small>{g}</small><b>{t}</b><span>{d}</span><div class="cc">{c}</div></div>' for g, t, d, c in ITEMS)
        return f'<h1>Configurações</h1><div class="cards">{cards}<div class="cd">{ACCOUNT}</div></div>'
    if n == 5:
        return '<h1>Início</h1><p class="ghosttext">(conteúdo da página continua aqui)</p>'
    return (f'<h1>Configurações</h1><div class="w11">' + "".join(
        f'<div class="wr"><span class="ico">{H.ic(ic)}</span><div><b>{t}</b><span>{d}</span></div>{c}</div>'
        for (g, t, d, c), ic in zip(ITEMS, ("volume", "volume", "shuffle", "queue", "home"))) + f'<div class="wr">{ACCOUNT}</div></div>')


EXTRA = """
.tg{display:inline-block;width:42px;height:24px;border-radius:12px;background:rgba(255,255,255,.18);position:relative;flex:none}.tg i{position:absolute;left:3px;top:3px;width:18px;height:18px;border-radius:50%;background:#C8BFB0}
.tg.on{background:#F0CF9C}.tg.on i{left:21px;background:#2C2315}
.sg{display:inline-flex;padding:3px;border-radius:12px;background:rgba(0,0,0,.25);flex:none}.sg a{padding:6px 12px;border-radius:9px;color:#C8BFB0;font-weight:600;font-size:13px}.sg a.on{background:#F0CF9C;color:#2C2315}
.sl{display:flex;align-items:center;gap:10px;flex:none}.sl .tr{width:150px;height:4px;border-radius:2px;background:rgba(255,255,255,.18);position:relative}
.sl .tr i{position:absolute;inset:0 auto 0 0;background:#F0CF9C;border-radius:2px}.sl .tr b{position:absolute;top:-6px;width:16px;height:16px;margin-left:-8px;border-radius:50%;background:#F6EFE3}.sl em{font-style:normal;font-weight:700;width:30px}
.rw{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:14px 4px;border-bottom:1px solid rgba(240,207,156,.1)}.rw:last-child{border:0}
.rw b{display:block;font-weight:700}.rw span{display:block;color:#C8BFB0;font-size:13px;margin-top:2px}
.acc{display:flex;align-items:center;gap:12px;padding:12px 4px}.acc div{flex:1}.acc b{display:block}.acc span{color:#C8BFB0;font-size:13px}
.acc .avatar{flex:none;width:40px;height:40px;border-radius:50%;display:grid;place-items:center;font-weight:800;background:#F0CF9C;color:#2C2315}
.ghost{border:1px solid rgba(240,207,156,.45);padding:8px 14px;border-radius:18px;font-weight:600;white-space:nowrap}.cta{background:#F0CF9C;color:#2C2315;font-weight:800;padding:8px 18px;border-radius:18px}
.dim{position:fixed;inset:0;background:rgba(10,8,5,.6);z-index:5}.dlg{position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);width:520px;z-index:6;border-radius:18px;padding:22px 24px;
background:linear-gradient(160deg,#3d2f19,#2C2315);box-shadow:0 30px 60px rgba(0,0,0,.5)}.dlg h1{font:800 24px Manrope;margin-bottom:6px}.ft{display:flex;justify-content:flex-end;gap:8px;margin-top:12px}
h1{font:800 32px Manrope;letter-spacing:-.5px;margin-top:6px}.grp{margin-top:18px}.grp h2{font:700 15px Manrope;color:#F0CF9C;margin-bottom:6px}
.box{background:rgba(0,0,0,.2);border-radius:14px;padding:4px 16px}.two{display:grid;grid-template-columns:180px minmax(0,1fr);gap:26px;margin-top:16px}
.two nav{display:flex;flex-direction:column;gap:2px}.two nav a{padding:9px 12px;border-radius:10px;color:#C8BFB0;font-weight:600}.two nav a.on{background:rgba(240,207,156,.14);color:#F6EFE3}.h{font:800 20px Manrope;margin-bottom:10px}
.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin-top:16px}.cd{background:rgba(0,0,0,.2);border-radius:16px;padding:16px;display:flex;flex-direction:column;gap:4px;min-height:150px}
.cd small{color:#F0CF9C;font-weight:700}.cd b{font-weight:800;font-size:16px}.cd span{color:#C8BFB0;font-size:13px}.cc{margin-top:auto;padding-top:10px}.cd .acc{padding:0;margin-top:auto;flex-wrap:wrap}.cd .acc div{min-width:120px}
.slide{grid-area:panel;background:#21190f;border-left:1px solid rgba(240,207,156,.15);padding:18px 20px;overflow:hidden}.slide h1{font-size:22px;margin:0 0 6px}
.slide .rw{flex-wrap:wrap;gap:8px}.slide .grp{margin-top:12px}.ghosttext{color:#C8BFB0;margin-top:8px}
.w11{display:grid;gap:6px;margin-top:16px}.wr{display:grid;grid-template-columns:40px minmax(0,1fr) auto;gap:14px;align-items:center;background:rgba(0,0,0,.2);border-radius:10px;padding:12px 16px}
.wr .ico{width:36px;height:36px;border-radius:8px;display:grid;place-items:center;background:rgba(240,207,156,.12);color:#F0CF9C}.wr b{display:block}.wr span{color:#C8BFB0;font-size:13px}.wr .acc{grid-column:1/-1;padding:0}
"""


def page(n):
    panel = (f'<aside class="slide"><h1>Configurações</h1>{grouped()}</aside>' if n == 5 else H.queue_panel())
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family={H.FONTS["C"]}&display=block" rel="stylesheet">
<style>{H.BASE}{H.THEMES["C"]}{EXTRA}</style></head><body>
{H.sidebar("C", "none")}{H.topbar()}<main>{layout(n)}</main>{panel}{H.player("C")}</body></html>'''


if __name__ == "__main__":
    for n in range(1, 7):
        (OUT / f"{n}.html").write_text(page(n), encoding="utf-8")
    print("ok")
