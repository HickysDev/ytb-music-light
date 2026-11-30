"""Animações e loaders.

Regras:
- FEEDBACK (spinner do play, da linha, dos botões, da busca, equalizador, skeleton) sempre aparece;
  com animações desligadas fica parado (arco estático, barras paradas, skeleton sem brilho).
- DECORAÇÃO (fades, rolagem suave, deslizes, interpolação de cor) vai direto ao estado final quando desligada.
- Um único Ticker (~30 fps) serve todos os loaders contínuos e só roda enquanto alguém visível precisa:
  quem pinta chama ticker().want(self) no paintEvent; ao restaurar a janela, o repaint retoma sozinho.
"""
from __future__ import annotations

import math
import time
import weakref

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QRectF, QSize, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

# ------------------------------------------------------------------ ligado/desligado
_mode = {"value": "on"}          # on (padrão) | auto (segue o Windows) | off
_windows = {"value": True}       # "Mostrar animações no Windows"


def read_windows_setting() -> bool:
    try:
        import ctypes
        val = ctypes.c_int(1)
        ok = ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(val), 0)  # SPI_GETCLIENTAREAANIMATION
        return bool(val.value) if ok else True
    except (AttributeError, OSError):
        return True


def set_mode(mode: str):
    _mode["value"] = mode if mode in ("auto", "on", "off") else "auto"


def mode() -> str:
    return _mode["value"]


def refresh_windows():
    _windows["value"] = read_windows_setting()


def enabled() -> bool:
    m = _mode["value"]
    return m == "on" or (m == "auto" and _windows["value"])


def rect_visible(widget, rect) -> bool:
    """rect (coords de widget) aparece de fato? Recorta por todos os pais (ex.: lista dentro de página rolável)."""
    from PySide6.QtCore import QRect
    try:
        r = QRect(rect)
        w = widget
        while w is not None:
            r = r.intersected(w.rect())
            if r.isEmpty():
                return False
            if w.isWindow():
                return True
            r.translate(w.pos())
            w = w.parentWidget()
        return True
    except RuntimeError:
        return False


def on_screen(w) -> bool:
    try:
        win = w.window()
        return w.isVisible() and win.isVisible() and not win.isMinimized()
    except RuntimeError:
        return False


# ------------------------------------------------------------------ ticker compartilhado
class Ticker(QObject):
    def __init__(self):
        super().__init__()
        self.timer = QTimer(self, interval=33)  # ~30 fps: animações decorativas (a 60 fps custava o dobro de CPU)
        self.timer.timeout.connect(self._tick)
        self._subs: dict[int, weakref.ref] = {}

    @property
    def active(self) -> bool:
        return self.timer.isActive()

    def want(self, obj):
        """obj precisa de _motion_tick() -> bool (False = não precisa mais)."""
        if not enabled():
            return
        self._subs[id(obj)] = weakref.ref(obj)
        if not self.timer.isActive():
            self.timer.start()

    def _tick(self):
        if not enabled():  # o usuário desligou: solta todo mundo (indicadores ficam parados)
            self._subs.clear()
            self.timer.stop()
            return
        for k, ref in list(self._subs.items()):
            o = ref()
            keep = False
            if o is not None:
                try:
                    keep = bool(o._motion_tick())
                except RuntimeError:  # C++ destruído
                    keep = False
            if not keep:
                self._subs.pop(k, None)
        if not self._subs:
            self.timer.stop()


_TICKER: Ticker | None = None


def ticker() -> Ticker:
    global _TICKER
    if _TICKER is None:
        _TICKER = Ticker()
    return _TICKER


def phase() -> float:
    return time.monotonic()


# ------------------------------------------------------------------ desenho de loaders
def draw_arc(p: QPainter, rect: QRectF, color: QColor, width: float = 2.5):
    """Arco de carregamento; gira se as animações estiverem ligadas, senão fica parado."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    start = -int((phase() * 360) % 360) * 16 if enabled() else 90 * 16
    p.drawArc(rect, start, 270 * 16)
    p.restore()


def draw_eq(p: QPainter, rect: QRectF, color: QColor, playing: bool):
    """Indicador "tocando": três barras; sobem e descem só se tocando e com animações ligadas."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    w = rect.width() / 5
    t = phase()
    for i in range(3):
        if playing and enabled():
            k = 0.35 + 0.65 * abs(math.sin(t * (5.5 + i * 1.7) + i))
        else:
            k = (0.5, 0.85, 0.65)[i]
        h = rect.height() * k
        x = rect.left() + i * w * 2
        p.drawRoundedRect(QRectF(x, rect.bottom() - h, w, h), w / 2, w / 2)
    p.restore()


class Spinner(QWidget):
    """Spinner pequeno (botões e campo de busca). Não captura cliques."""

    def __init__(self, size=16, parent=None, color="#F6EFE3"):
        super().__init__(parent)
        self.setFixedSize(QSize(size, size))
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.color = QColor(color)
        self.hide()

    def start(self):
        self.show()
        self.raise_()
        self.update()

    def stop(self):
        self.hide()

    def _motion_tick(self):
        if not on_screen(self):
            return False
        self.update()
        return True

    def paintEvent(self, e):
        p = QPainter(self)
        draw_arc(p, QRectF(2, 2, self.width() - 4, self.height() - 4), self.color, 2)
        p.end()
        if enabled() and on_screen(self):
            ticker().want(self)


class Shimmer(QWidget):
    """Camada de "carregando" sobre uma imagem: tom escuro com um brilho que desliza (parado se as animações estão
    desligadas). Acompanha o tamanho do pai; não captura cliques."""

    def __init__(self, parent, radius: float = 8, circle: bool = False):
        super().__init__(parent)
        self.radius, self.circle = radius, circle
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        parent.installEventFilter(self)
        self.hide()

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Resize and self.isVisible():
            self.setGeometry(self.parentWidget().rect())
        return False

    def start(self):
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.update()

    def stop(self):
        self.hide()

    def _motion_tick(self):
        if not on_screen(self):
            return False
        self.update()
        return True

    def paintEvent(self, e):
        from PySide6.QtGui import QPainterPath
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        path = QPainterPath()
        if self.circle:
            path.addEllipse(r)
        else:
            path.addRoundedRect(r, self.radius, self.radius)
        p.setClipPath(path)
        p.fillRect(r, QColor(20, 16, 12, 120))
        if enabled():
            w = max(1.0, r.width())
            x = (phase() * 0.9 % 1.0) * (w * 2.2) - w * 0.6
            g = QLinearGradient(x - w * 0.35, 0, x + w * 0.35, 0)
            g.setColorAt(0.0, QColor(255, 255, 255, 0))
            g.setColorAt(0.5, QColor(255, 255, 255, 64))
            g.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.fillRect(r, g)
        p.end()
        if enabled() and on_screen(self):
            ticker().want(self)


# ------------------------------------------------------------------ skeleton
class SkeletonView(QWidget):
    """Blocos no formato do conteúdo; brilho deslizante só com animações ligadas."""

    def __init__(self, kind: str = "shelves"):
        super().__init__()
        self.kind = kind
        self.setObjectName("skeleton")
        self.setMinimumHeight(420 if kind == "shelves" else 480)

    def _blocks(self):
        w = self.width()
        out = []
        if self.kind == "shelves":
            for row in range(2):
                y = row * 230
                out.append(QRectF(0, y, 220, 22))
                x = 0
                while x + 160 <= w:
                    out.append(QRectF(x, y + 36, 160, 160))
                    out.append(QRectF(x, y + 204, 130, 12))
                    x += 178
        else:
            out.append(QRectF(0, 0, 200, 200))
            out.append(QRectF(226, 60, min(380, w - 240), 34))
            out.append(QRectF(226, 106, 220, 16))
            out.append(QRectF(226, 150, 300, 34))
            for i in range(5):
                y = 236 + i * 50
                out.append(QRectF(8, y, 40, 40))
                out.append(QRectF(62, y + 6, min(320, w - 80), 12))
                out.append(QRectF(62, y + 26, 180, 10))
        return out

    def _motion_tick(self):
        if not on_screen(self):
            return False
        self.update()
        return True

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        base = QColor(255, 255, 255, 18)
        if enabled():
            x = (phase() * 600) % (self.width() + 400) - 200
            g = QLinearGradient(x - 200, 0, x + 200, 0)
            g.setColorAt(0.0, base)
            g.setColorAt(0.5, QColor(255, 255, 255, 40))
            g.setColorAt(1.0, base)
            p.setBrush(g)
        else:
            p.setBrush(base)
        for r in self._blocks():
            p.drawRoundedRect(r, 8, 8)
        p.end()
        if enabled() and on_screen(self):
            ticker().want(self)


# ------------------------------------------------------------------ transições
def animate(owner: QObject, setter, start, end, ms: int = 180, done=None,
            curve=QEasingCurve.Type.OutCubic) -> QVariantAnimation | None:
    """Anima um valor chamando setter(v). Desligado: setter(end) e done() na hora."""
    if not enabled():
        setter(end)
        if done:
            done()
        return None
    a = QVariantAnimation(owner)
    a.setStartValue(start)
    a.setEndValue(end)
    a.setDuration(ms)
    a.setEasingCurve(curve)

    def safe(v):  # sem referência a `a` (evita ciclo Python <-> objeto Qt)
        try:
            setter(v)
        except RuntimeError:  # alvo destruído no meio (efeito trocado, widget fechado): ignora o quadro
            pass
    a.valueChanged.connect(safe)
    if done:
        a.finished.connect(done)
    a.start(QVariantAnimation.DeletionPolicy.DeleteWhenStopped)
    return a


def fade_in(widget: QWidget, ms: int = 180, done=None):
    """Fade com QGraphicsOpacityEffect só durante a animação (removido no fim)."""
    if not enabled():
        if done:
            done()
        return None
    old = widget.graphicsEffect()
    if isinstance(old, QGraphicsOpacityEffect):  # fade anterior ainda rodando: reaproveita, sem salto
        old.setOpacity(0.0)
    eff = QGraphicsOpacityEffect(widget)
    eff.setOpacity(0.0)
    widget.setGraphicsEffect(eff)

    def finish():
        try:
            if widget.graphicsEffect() is eff:  # um fade mais novo pode ter trocado o efeito
                widget.setGraphicsEffect(None)
        except RuntimeError:
            pass
        if done:
            done()
    return animate(widget, eff.setOpacity, 0.0, 1.0, ms, finish)


def smooth_scroll(bar, target: int, ms: int = 250, owner=None):
    """Rola uma QScrollBar até target; retorna a animação (para cancelar)."""
    target = max(bar.minimum(), min(bar.maximum(), int(target)))
    if not enabled():
        bar.setValue(target)
        return None
    return animate(owner or bar, lambda v: bar.setValue(int(v)), bar.value(), target, ms)


class _Ghost(QWidget):
    """Imagem que some em fade por cima de um widget (filho dele: sem janela nativa, sem efeito gráfico)."""

    def __init__(self, parent, pm):
        super().__init__(parent)
        self.pm, self.a = pm, 1.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setGeometry(parent.rect())

    def paintEvent(self, e):
        p = QPainter(self)
        p.setOpacity(self.a)
        p.drawPixmap(0, 0, self.pm)
        p.end()


def ghost_fade(widget: QWidget, pm, ms: int = 400) -> bool:
    """Mostra `pm` (a imagem que estava no widget) por cima dele e some com ela em fade (~30 quadros/s).
    Mais leve que fade_out_snapshot (que cria uma janela do sistema só para o fade)."""
    if not enabled() or pm is None or pm.isNull() or not widget.isVisible():
        return False
    g = _Ghost(widget, pm)
    g.show()
    g.raise_()
    last = {"t": 0.0}

    def step(v):
        now = time.monotonic()
        if v > 0.0 and now - last["t"] < 0.030:
            return
        last["t"] = now
        g.a = float(v)
        g.update()

    def done():
        try:
            g.hide()
            g.deleteLater()
        except RuntimeError:
            pass
    animate(g, step, 1.0, 0.0, ms, done)
    return True


def fade_out_snapshot(widget: QWidget, ms: int = 260) -> bool:
    """Esconde `widget` com fade: a foto dele vai para uma janela sobreposta (sem foco nem clique) cuja opacidade o
    Windows compõe a 60 fps — o que está embaixo não é repintado a cada quadro. Retorna False se não houve fade."""
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QLabel
    win = widget.window()
    if not (enabled() and widget.isVisible() and win.isVisible() and not win.isMinimized()):
        return False
    shot = widget.grab()
    f = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput
         | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.NoDropShadowWindowHint)
    ov = QLabel(win, f)
    ov.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
    ov.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
    ov.setPixmap(shot)
    ov.setGeometry(QRect(widget.mapToGlobal(widget.rect().topLeft()), widget.size()))
    ov.show()

    def done():
        try:
            ov.close()
            ov.deleteLater()
        except RuntimeError:
            pass
    animate(ov, ov.setWindowOpacity, 1.0, 0.0, ms, done)
    return True
