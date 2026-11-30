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
QPushButton#hdplay {{ background: {a}; border: none; border-radius: 30px; min-width: 60px; max-width: 60px; min-height: 60px; max-height: 60px; padding: 0 0 0 3px; }}
QPushButton#hdmini:checked {{ background: rgba(255,255,255,0.07); }}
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


# ------------------------------------------------------------------ cor de destaque só onde é usada
# Reaplicar accent_qss num contêiner repolê TODOS os descendentes (página: 620–925 ms de uma vez). Na troca de música
# a folha vai só para os widgets que usam a cor (0,4 ms cada), em fatias de até 6 ms por volta do loop.
# Contêineres/páginas recebem a folha inteira uma vez, na criação; a propriedade "_accent" guarda de qual paleta é.
ACCENT_NAMES = frozenset({"primary", "hdplay", "hdmini", "seg", "chip", "nav", "ghost", "link", "muted", "cardsub",
                          "accent", "avatar"})  # espelha os seletores de accent_qss (teste confere)


def accent_key(p: Palette) -> str:
    return "|".join((p.accent, p.text2, p.bg))  # o que accent_qss usa da paleta


def is_accent_target(w) -> bool:
    from PySide6.QtWidgets import QPushButton, QSlider, QTabBar, QToolButton
    return (w.objectName() in ACCENT_NAMES or isinstance(w, (QSlider, QTabBar))
            or (isinstance(w, (QPushButton, QToolButton)) and w.isCheckable()))


def stale_targets(root, key: str) -> list:
    """Alvos sob `root` cuja cor efetiva (folha nossa mais próxima: a própria ou a de um ancestral) não é `key`.
    Widget com folha de outro dono é deixado como está, ele e o que estiver embaixo."""
    from PySide6.QtWidgets import QWidget
    out = []

    def walk(w, eff):
        for c in w.children():
            if not isinstance(c, QWidget):
                continue
            ce = eff
            own = c.property("_accent")
            if c.styleSheet() and own is None:
                continue
            if own is not None:
                ce = own
            if ce != key and is_accent_target(c):
                out.append(c)
            walk(c, ce)
    walk(root, root.property("_accent"))
    return out


class AccentRestyler(QObject):
    """Fila de widgets que precisam da folha de destaque atual. Cada folha trocada faz o Qt refazer o layout da página
    na volta seguinte do loop (~150 ms, inevitável), então a fila só anda com o usuário parado (sem mexer o mouse, rodar,
    clicar ou digitar há 1 s e sem rolagem suave) e em lotes grandes (1–2 relayouts); se ele voltar a mexer, pausa."""
    BUDGET = 0.05
    IDLE = 1.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self._queue: dict[int, object] = {}
        self._timer = QTimer(self, singleShot=True, interval=0)
        self._timer.timeout.connect(self._run)

    @property
    def pending(self) -> int:
        return len(self._queue)

    def enqueue(self, widgets):
        for w in widgets:
            self._queue[id(w)] = w  # dedup por widget
        if self._queue and not self._timer.isActive():
            self._timer.start(0)

    def drop_under(self, root):
        """Página saindo: o que é dela sai da fila."""
        import shiboken6
        for k, w in list(self._queue.items()):
            try:
                if not shiboken6.isValid(w) or w is root or root.isAncestorOf(w):
                    del self._queue[k]
            except RuntimeError:
                del self._queue[k]

    def flush(self):
        """Aplica tudo de uma vez (testes)."""
        while self._queue:
            self._run(budget=None)

    def _run(self, budget=BUDGET):
        import time

        import shiboken6
        if budget is not None:
            from . import mouse, smooth_scroll
            if mouse.idle_for(include_move=True) < self.IDLE or smooth_scroll.any_active():
                self._timer.start(200)
                return
        pal = theme().current  # sempre a paleta do momento: troca no meio da fila não aplica cor velha
        key, css = accent_key(pal), accent_qss(pal)
        t0 = time.perf_counter()
        while self._queue and (budget is None or time.perf_counter() - t0 < budget):
            w = self._queue.pop(next(iter(self._queue)))
            try:
                if not shiboken6.isValid(w):
                    continue
                own = w.property("_accent")
                if (w.styleSheet() and own is None) or own == key:
                    continue
                w.setStyleSheet(css)
                w.setProperty("_accent", key)
            except RuntimeError:
                continue
        if self._queue:
            self._timer.start(0)


THEME: Theme | None = None


def theme() -> Theme:
    global THEME
    if THEME is None:
        THEME = Theme()
    return THEME
