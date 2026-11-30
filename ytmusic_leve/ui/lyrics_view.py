"""Letra em karaokê: relógio da letra (LyricsSync), a lista do painel (KaraokeView) e a linha única (LyricLine)
usada na barra do player e na tela cheia.

O player avisa a posição algumas vezes por segundo; entre um aviso e outro o relógio estima a posição pelo tempo
que passou (só tocando), para o preenchimento da linha andar liso. Cada faixa pode ter um ajuste fino (±0,5 s),
guardado nas preferências.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QTextLayout, QTextOption
from PySide6.QtWidgets import QWidget

from . import motion

STEP_MS = 500
MAX_GUESS_MS = 1500      # não estima mais que isso além do último aviso do player
FOLLOW_AFTER_S = 3.0     # rolou a letra com a roda: volta a seguir a linha atual depois disso

LIT = QColor("#FFFFFF")
FUTURE = QColor(246, 239, 227, 150)
PAST = QColor(246, 239, 227, 80)


class LyricsSync(QObject):
    changed = Signal(object)        # Lyrics | None
    offset_changed = Signal(int)    # ms

    def __init__(self, ctl, prefs=None, parent=None):
        super().__init__(parent)
        self.ctl, self.prefs = ctl, prefs
        self.ly = None
        self.vid = None
        self.offset = 0
        self._pos, self._t = 0, time.monotonic()
        ctl.position_changed.connect(self.on_pos)
        ctl.state_changed.connect(lambda _s: self.on_pos(getattr(ctl, "position", self._pos)))

    def set_lyrics(self, ly):
        cur = self.ctl.current.track.video_id if self.ctl.current else None
        self.ly = ly
        if cur != self.vid:
            self.vid = cur
            self.offset = int(self._pref(f"lyrics/offset/{cur}", 0) or 0) if cur else 0
            self.offset_changed.emit(self.offset)
        self.changed.emit(ly)

    @property
    def synced(self) -> bool:
        return bool(self.ly is not None and self.ly.synced)

    def on_pos(self, ms):
        self._pos, self._t = int(ms), time.monotonic()

    def now(self) -> int:
        """Posição estimada agora (ms), já com o ajuste fino."""
        ms = self._pos
        if getattr(self.ctl, "state", "") == "playing":
            ms += int(min(MAX_GUESS_MS, (time.monotonic() - self._t) * 1000))
        return ms + self.offset

    def line(self) -> tuple[int, float]:
        """(linha atual, quanto dela já foi cantado)."""
        if not self.synced:
            return -1, 0.0
        ms = self.now()
        i = self.ly.line_at(ms)
        return i, self.ly.progress(i, ms)

    def seek_line(self, i: int):
        if self.synced and 0 <= i < len(self.ly.lines):
            self.ctl.seek(max(0, self.ly.lines[i][0] - self.offset))

    def shift(self, delta_ms: int):
        """+ = a letra vem antes (use se ela estiver atrasada); − = depois."""
        self.offset = max(-10_000, min(10_000, self.offset + delta_ms))
        if self.vid and self.prefs is not None:
            if self.offset:
                self.prefs.setValue(f"lyrics/offset/{self.vid}", self.offset)
            else:
                self.prefs.remove(f"lyrics/offset/{self.vid}")
        self.offset_changed.emit(self.offset)

    def _pref(self, key, default):
        return self.prefs.value(key, default) if self.prefs is not None else default


def _layout(text: str, font: QFont, width: float) -> QTextLayout:
    lay = QTextLayout(text or "♪", font)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapMode.WordWrap)
    lay.setTextOption(opt)
    lay.beginLayout()
    y = 0.0
    while True:
        ln = lay.createLine()
        if not ln.isValid():
            break
        ln.setLineWidth(width)
        ln.setPosition(QPointF(0, y))
        y += ln.height()
    lay.endLayout()
    return lay


def _draw_fill(p: QPainter, lay: QTextLayout, pos: QPointF, frac: float, dim: QColor, lit: QColor):
    """Desenha a linha apagada e, por cima, a parte já cantada acesa — linha visual por linha visual."""
    p.setPen(dim)
    lay.draw(p, pos)
    n = lay.lineCount()
    widths = [lay.lineAt(k).naturalTextWidth() for k in range(n)]
    left = frac * sum(widths)
    if left <= 0:
        return
    p.setPen(lit)
    for k in range(n):
        if left <= 0:
            break
        ln = lay.lineAt(k)
        w = min(widths[k], left)
        left -= widths[k]
        r = ln.naturalTextRect().translated(pos)
        p.save()
        p.setClipRect(QRectF(r.x(), r.y() - 2, w, r.height() + 4))
        lay.draw(p, pos)
        p.restore()


class KaraokeView(QWidget):
    """Lista da letra no painel: passadas apagadas, a atual acendendo da esquerda para a direita, próximas médias.
    Segue a linha atual (centralizada); a roda rola livre e o acompanhamento volta sozinho depois de 3 s.
    Clicar numa linha pula a música para ela."""

    def __init__(self, sync: LyricsSync | None, parent=None):
        super().__init__(parent)
        self.sync = sync
        self.ly = None
        self.message = ""
        self._lays: list[QTextLayout] = []
        self._ys: list[float] = []
        self._height = 0.0
        self._w = 0
        self.scroll = 0.0
        self._anim = None
        self._user_scroll_at = 0.0
        self.active = -1
        self.font_ = QFont(self.font())
        self.font_.setPixelSize(19)
        self.font_.setBold(True)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if sync is not None:
            sync.ctl.position_changed.connect(self._on_pos)

    def _on_pos(self, _ms):
        if self.isVisible() and not motion.enabled():  # sem animações: segue pelo aviso do player
            self._motion_tick()

    # ---- conteúdo
    def set_lyrics(self, ly):
        self.ly, self.message = ly, ""
        self.active = -1
        self.scroll = 0.0
        self._relayout()
        self.update()
        motion.ticker().want(self)

    def set_message(self, msg: str):
        self.ly, self.message = None, msg
        self._lays, self._ys = [], []
        self.update()

    def count(self) -> int:
        if self.ly is None:
            return 1 if self.message else 0
        return len(self.ly.lines) if self.ly.synced else len(self.ly.text.split("\n"))

    def _texts(self) -> list[str]:
        if self.ly is None:
            return []
        return [t for _, t in self.ly.lines] if self.ly.synced else self.ly.text.split("\n")

    def _relayout(self):
        self._w = self.width()
        width = max(60, self.width() - 32)
        self._lays, self._ys = [], []
        y = 40.0
        gap = 12
        for t in self._texts():
            lay = _layout(t, self.font_, width)
            self._lays.append(lay)
            self._ys.append(y)
            y += lay.boundingRect().height() + gap
        self._height = y + 40

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.width() != self._w:
            self._relayout()

    # ---- seguir a linha atual
    def _target_scroll(self, i: int) -> float:
        if not (0 <= i < len(self._ys)):
            return self.scroll
        h = self._lays[i].boundingRect().height()
        t = self._ys[i] + h / 2 - self.height() * 0.42
        return max(0.0, min(t, max(0.0, self._height - self.height())))

    def _go(self, target: float):
        if abs(target - self.scroll) < 1:
            return
        if self._anim is not None:
            try:
                self._anim.stop()
            except RuntimeError:
                pass
        self._anim = motion.animate(self, self._set_scroll, self.scroll, target, 420)

    def _set_scroll(self, v):
        self.scroll = float(v)
        self.update()

    def _motion_tick(self):
        if not motion.on_screen(self) or self.sync is None or not self.sync.synced or self.ly is not self.sync.ly:
            return False
        i, _f = self.sync.line()
        if i != self.active:
            self.active = i
            if time.monotonic() - self._user_scroll_at > FOLLOW_AFTER_S:
                self._go(self._target_scroll(i))
        self.update()
        return True

    def showEvent(self, e):
        super().showEvent(e)
        motion.ticker().want(self)

    def wheelEvent(self, e):
        self._user_scroll_at = time.monotonic()
        dy = -e.angleDelta().y() / 120 * 60
        self.scroll = max(0.0, min(self.scroll + dy, max(0.0, self._height - self.height())))
        self.update()
        motion.ticker().want(self)
        e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or self.sync is None or not (self.ly and self.ly.synced):
            return
        y = e.position().y() + self.scroll
        for i, (ly, top) in enumerate(zip(self._lays, self._ys)):
            if top - 6 <= y <= top + ly.boundingRect().height() + 6:
                self._user_scroll_at = 0.0
                self.sync.seek_line(i)
                break

    # ---- desenho
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        if self.ly is None:
            if self.message:
                p.setPen(PAST)
                p.drawText(self.rect().adjusted(16, 40, -16, 0),
                           Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap,
                           self.message)
            p.end()
            return
        synced = self.ly.synced and self.sync is not None and self.sync.ly is self.ly
        cur, frac = self.sync.line() if synced else (-1, 0.0)
        top_vis, bot_vis = self.scroll - 80, self.scroll + self.height() + 80
        for i, (lay, y) in enumerate(zip(self._lays, self._ys)):
            if y > bot_vis or y + lay.boundingRect().height() < top_vis:
                continue
            pos = QPointF(16, y - self.scroll)
            if not synced:
                p.setPen(FUTURE)
                lay.draw(p, pos)
            elif i == cur:
                _draw_fill(p, lay, pos, frac, FUTURE, LIT)
            else:
                p.setPen(PAST if i < cur else FUTURE)
                lay.draw(p, pos)
        p.end()


class LyricLine(QWidget):
    """Uma linha da letra que acende enquanto é cantada (+ a próxima, opcional). Some sozinha quando não há
    letra sincronizada. Usada na barra do player e na tela cheia."""
    has_line = Signal(bool)   # há linha para mostrar (a barra troca o artista por ela)

    WRAP_CUR, WRAP_NEXT = 3, 2   # linhas no modo "inteira" (tela cheia): a frase toda, sem "…"
    SLIDE_PX = 22                # quanto a frase sobe ao trocar (tela cheia)
    SLIDE_S = 0.5                # duração da troca

    def __init__(self, sync: LyricsSync, size: int = 13, next_size: int = 0, parent=None, follow: bool = True,
                 wrap: bool = False):
        super().__init__(parent)
        self.sync = sync
        self.follow = follow  # False: a frase inteira acende quando começa (só o tempo das frases)
        self.wrap = wrap      # True: quebra em várias linhas em vez de cortar com "…"
        self.font_ = QFont(self.font())
        self.font_.setPixelSize(size)
        self.font_.setBold(True)
        self.next_font = None
        if next_size:
            self.next_font = QFont(self.font())
            self.next_font.setPixelSize(next_size)
            self.next_font.setBold(True)
        self.dim = QColor(246, 239, 227, 120)
        self.lit = QColor("#FFFFFF")
        self._i = -2
        self._shown = False
        self._last_text = None   # frase mostrada por último (muda -> começa a animação de troca)
        self._old_text = None    # a que está saindo
        self._t0 = 0.0
        if wrap:  # altura fixa para a maior frase caber: a tela não "pula" quando a frase muda de tamanho
            h = (int(size * 1.3 * self.WRAP_CUR) + (int(next_size * 1.35 * self.WRAP_NEXT) + 10 if next_size else 0)
                 + self.SLIDE_PX)
        else:
            h = int(size * 1.45) + (int(next_size * 1.6) if next_size else 0)
        self.setFixedHeight(h)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        sync.changed.connect(lambda _ly: self._kick())
        sync.ctl.position_changed.connect(self._on_pos)  # (animações desligadas: troca de linha pelo aviso do player)

    def _on_pos(self, _ms):
        if self.isVisible() and not motion.enabled():
            self.update()

    def _kick(self):
        self._i = -2
        self._last_text = self._old_text = None   # letra nova (outra faixa): sem animação de troca
        self.update()
        motion.ticker().want(self)

    def showEvent(self, e):
        super().showEvent(e)
        self._kick()

    def _clamp(self, text: str, font: QFont, lines: int) -> QTextLayout:
        """Frase quebrada na largura. Não coube em `lines` linhas: diminui a letra (até ~65%) antes de qualquer
        corte; só uma frase enorme termina em "…"."""
        lay = _layout(text, font, self.width())
        if lay.lineCount() <= lines:
            return lay
        size = font.pixelSize()
        f = QFont(font)
        for k in range(1, 8):
            f.setPixelSize(max(10, int(size * (1 - 0.05 * k))))
            lay = _layout(text, f, self.width())
            if lay.lineCount() <= lines:
                return lay
        font = f
        lo, hi = 1, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if _layout(text[:mid].rstrip() + "…", font, self.width()).lineCount() <= lines:
                lo = mid
            else:
                hi = mid - 1
        return _layout(text[:lo].rstrip() + "…", font, self.width())

    def _slide_state(self, text):
        """(progresso 0..1 da troca, frase que sai). Troca de frase = a antiga sobe e some, a nova sobe de baixo."""
        now = time.monotonic()
        if text != self._last_text:
            if self._last_text and motion.enabled():
                self._old_text, self._t0 = self._last_text, now
            self._last_text = text
        if self._old_text is None:
            return 1.0, None
        t = (now - self._t0) / self.SLIDE_S
        if t >= 1.0:
            self._old_text = None
            return 1.0, None
        return 1 - (1 - t) ** 3, self._old_text   # sai rápido e desacelera (ease-out)

    def _paint_wrapped(self, p, text, frac, nxt):
        pad = self.SLIDE_PX
        ease, old = self._slide_state(text)
        if old:  # frase que está saindo: sobe e some
            ol = self._clamp(old, self.font_, self.WRAP_CUR)
            p.setOpacity(max(0.0, 1.0 - ease * 1.4))
            _draw_fill(p, ol, QPointF(0, pad - ease * pad), 1.0, self.dim, self.lit)
        y = float(pad)
        if text:
            lay = self._clamp(text, self.font_, self.WRAP_CUR)
            p.setOpacity(ease)  # a nova sobe de baixo aparecendo
            _draw_fill(p, lay, QPointF(0, pad + (1 - ease) * pad * 0.8), frac, self.dim, self.lit)
            y = pad + lay.boundingRect().height() + 10
        if self.next_font is not None and nxt:
            nl = self._clamp(nxt, self.next_font, self.WRAP_NEXT)
            p.setOpacity(1.0)
            p.setPen(QColor(246, 239, 227, int(95 * (0.35 + 0.65 * ease))))
            nl.draw(p, QPointF(0, y + (1 - ease) * pad * 0.5))
        p.setOpacity(1.0)

    def current(self):
        """(texto atual, fração, próximo texto) ou None se não há o que mostrar."""
        if not self.sync.synced:
            return None
        i, frac = self.sync.line()
        lines = self.sync.ly.lines
        if i < 0:  # antes da 1ª linha: com a "próxima" visível mostra o que vem; sozinha, nada
            return ("", 0.0, lines[0][1]) if (lines and self.next_font is not None) else None
        if not lines[i][1].strip() and self.next_font is None:
            return None  # trecho instrumental: a barra volta a mostrar o artista
        nxt = lines[i + 1][1] if i + 1 < len(lines) else ""
        return lines[i][1].strip() or "♪", frac, nxt

    def _motion_tick(self):
        if not motion.on_screen(self):
            return False
        self.update()
        return self.sync.synced

    def paintEvent(self, e):
        cur = self.current()
        shown = cur is not None
        if shown != self._shown:
            self._shown = shown
            self.has_line.emit(shown)
        if cur is None:
            return
        text, frac, nxt = cur
        if not self.follow:
            frac = 1.0 if text else 0.0
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        if self.wrap:
            self._paint_wrapped(p, text, frac, nxt)
            p.end()
            if motion.enabled() and motion.on_screen(self) and self.sync.synced:
                motion.ticker().want(self)
            return
        m = QFontMetrics(self.font_)
        el = m.elidedText(text, Qt.TextElideMode.ElideRight, self.width())
        lay = _layout(el, self.font_, 100_000)
        _draw_fill(p, lay, QPointF(0, 0), frac, self.dim, self.lit)
        if self.next_font is not None and nxt:
            m2 = QFontMetrics(self.next_font)
            p.setFont(self.next_font)
            p.setPen(QColor(246, 239, 227, 95))
            p.drawText(QPointF(0, m.height() + 6 + m2.ascent()), m2.elidedText(nxt, Qt.TextElideMode.ElideRight, self.width()))
        p.end()
        if motion.enabled() and motion.on_screen(self) and self.sync.synced:
            motion.ticker().want(self)


def lyrics_toggle(where: str, size: int = 16):
    """Botão que liga/desliga a letra: microfone, sem texto (só a dica ao passar o mouse); ligado fica dourado
    e ganha um traço embaixo."""
    from PySide6.QtWidgets import QToolButton

    from .widgets import icon
    b = QToolButton()
    b.setCheckable(True)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFixedSize(size + 14, size + 14)
    b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
    b.setIconSize(QSize(size, size))

    def paint(on):
        b.setIcon(icon("mic", size, "#F0CF9C" if on else "#F6EFE3"))  # desligado: mesma cor dos vizinhos
        b.setToolTip(f"Letra {where}: {'ligada' if on else 'desligada'} (clique para {'desligar' if on else 'ligar'})")
        b.setStyleSheet(
            "QToolButton { background: transparent; border: none; border-bottom: 2px solid %s; border-radius: 0;"
            " padding: 2px 0 0 0; }"
            " QToolButton:hover { background: rgba(255,255,255,0.08); border-radius: 6px; }"
            % ("#F0CF9C" if on else "transparent"))
    b.toggled.connect(paint)
    paint(False)
    return b
