"""Tema "Capa viva": a cor do app acompanha a capa que está tocando.

Custo medido: app.setStyleSheet global ~2,5 s (só na abertura). Por isso a troca de música:
- pinta o degradê do fundo direto no widget raiz (sem QSS);
- reaplica folhas pequenas (accent_qss) só na barra do player, painel, miniplayer e tela cheia (~30 ms);
- reaplica na página atual uma única vez, com um QTimer reiniciável (pular faixas rápido não acumula).
"""
from __future__ import annotations

import colorsys
from dataclasses import dataclass

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPixmap

TEXT = "#F6EFE3"
SMOOTH = True        # transição de cor entre capas
SMOOTH_MS = 450      # duração total
SMOOTH_FRAME = 0.1   # 1 quadro a cada 100 ms (~5 passos): repintar a janela inteira custa caro


@dataclass(frozen=True)
class Palette:
    bg_top: str = "#584321"
    bg: str = "#2C2315"
    bg_base: str = "#1A150E"
    accent: str = "#F0CF9C"
    text2: str = "#C8BFB0"
    text: str = TEXT

    def accent_rgb(self) -> tuple[int, int, int]:
        c = QColor(self.accent)
        return c.red(), c.green(), c.blue()


DEFAULT = Palette()


def _hx(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "#%02X%02X%02X" % (int(r * 255), int(g * 255), int(b * 255))


def palette_from_rgb(r: int, g: int, b: int) -> Palette:
    """Mesma fórmula do mockup: matiz da cor média, luminosidades fixas para legibilidade."""
    h, _l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return Palette(bg_top=_hx(h, .24, min(.45, s + .1)), bg=_hx(h, .13, min(.35, s)), bg_base=_hx(h, .08, min(.3, s)),
                   accent=_hx(h, .78, min(.75, s + .25)), text2=_hx(h, .74, .18))


def palette_from_pixmap(pm: QPixmap) -> Palette:
    if pm is None or pm.isNull():
        return DEFAULT
    img = pm.toImage().scaled(24, 24, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    n = r = g = b = 0
    for x in range(img.width()):
        for y in range(img.height()):
            c = img.pixelColor(x, y)
            r += c.red(); g += c.green(); b += c.blue(); n += 1
    return palette_from_rgb(r // n, g // n, b // n) if n else DEFAULT


def rgba(hex_color: str, a: float) -> str:
    c = QColor(hex_color)
    return f"rgba({c.red()},{c.green()},{c.blue()},{a})"


def accent_qss(p: Palette) -> str:
    """Folha pequena com tudo que depende da cor de destaque (aplicada por widget, não no app)."""
    a, t2 = p.accent, p.text2
    return f"""
QPushButton#primary {{ background: {a}; color: {p.bg}; border: none; border-radius: 19px; padding: 9px 20px; font-weight: 800; }}
QPushButton#primary:hover {{ background: {a}; }}
QPushButton:checked {{ background: {a}; color: {p.bg}; border-radius: 16px; }}
QPushButton#seg:checked {{ background: transparent; color: {p.bg}; }}
QPushButton#chip:checked {{ background: {a}; color: {p.bg}; }}
QPushButton#nav:checked {{ background: {rgba(a, .14)}; color: {TEXT}; border-radius: 12px; }}
QPushButton#ghost {{ background: transparent; border: 1px solid {rgba(a, .45)}; border-radius: 19px; padding: 8px 16px; }}
QPushButton#ghost:hover {{ background: rgba(255,255,255,0.08); }}
QLabel#muted, QLabel#cardsub {{ color: {t2}; }}
QLabel#accent {{ color: {a}; }}
QPushButton#link {{ color: {a}; }}
QSlider::sub-page:horizontal {{ background: {a}; }}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {a}; }}
QToolButton:checked {{ color: {a}; }}
QLabel#avatar {{ background: {a}; color: {p.bg}; border-radius: 17px; font-weight: 800; }}
"""


def lerp_palette(a: Palette, b: Palette, k: float) -> Palette:
    def mix(x, y):
        cx, cy = QColor(x), QColor(y)
        return "#%02X%02X%02X" % tuple(int(round(u + (v - u) * k)) for u, v in
                                      ((cx.red(), cy.red()), (cx.green(), cy.green()), (cx.blue(), cy.blue())))
    return Palette(*(mix(getattr(a, f), getattr(b, f)) for f in ("bg_top", "bg", "bg_base", "accent", "text2", "text")))


def _dist(a: Palette, b: Palette) -> int:
    d = 0
    for x, y in ((a.accent, b.accent), (a.bg, b.bg)):
        o, n = QColor(x), QColor(y)
        d += abs(o.red() - n.red()) + abs(o.green() - n.green()) + abs(o.blue() - n.blue())
    return d


class Theme(QObject):
    changed = Signal(object)            # Palette final (folhas de estilo, restyle da página)
    about_to_change = Signal()          # antes de trocar: a janela tira a "foto" para o crossfade
    displayed_changed = Signal(object)  # Palette exibida, por quadro (só quem pinta)

    def __init__(self):
        super().__init__()
        self.current: Palette = DEFAULT
        self.displayed: Palette = DEFAULT  # durante a transição, a cor intermediária
        self._target: Palette | None = None
        self._anim = None
        self._last_frame = 0.0
        self._page_timer = QTimer(self, singleShot=True, interval=250)
        self._page_cb = None
        self._page_timer.timeout.connect(self._fire_page)

    def _fire_page(self):
        if self._page_cb is not None:
            try:
                self._page_cb(self.current)
            except RuntimeError:  # dono do callback já destruído
                self._page_cb = None

    def set_palette(self, p: Palette) -> bool:
        """Só emite se a cor de destaque mudar de forma perceptível."""
        ref = self._target or self.current  # durante a transição, compara com o destino pendente
        if _dist(ref, p) <= 12:
            return False
        from . import motion
        if self._anim is not None:
            try:
                self._anim.stop()
            except RuntimeError:
                pass
        self._target = p
        start = self.displayed  # pular faixa no meio: continua da cor que está na tela

        def step(k):
            import time as _t
            now = _t.monotonic()
            if k < 1.0 and now - self._last_frame < SMOOTH_FRAME:
                return
            self._last_frame = now
            self.displayed = lerp_palette(start, p, float(k))
            self.displayed_changed.emit(self.displayed)

        def done():
            self._anim = None
            self._target = None
            self.displayed = p
            self.displayed_changed.emit(p)
            self.current = p
            self.changed.emit(p)
            self._page_timer.start()  # reiniciável: várias trocas seguidas = um restyle de página

        # Repintar a janela inteira custa ~45 ms: interpolar quadro a quadro não chega a 60 fps.
        # Em vez disso a janela tira UMA foto (about_to_change), a cor nova é aplicada de uma vez por
        # baixo e a foto some num fade de janela sobreposta (composto pelo Windows, 60 fps).
        if SMOOTH and motion.enabled():
            self.about_to_change.emit()
        done()
        return True

    def on_page_restyle(self, cb):
        self._page_cb = cb


THEME: Theme | None = None


def theme() -> Theme:
    global THEME
    if THEME is None:
        THEME = Theme()
    return THEME
