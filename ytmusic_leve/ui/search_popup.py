"""Caixa de sugestões da busca (estilo Spotify): abre sob o campo enquanto se digita.

Campo vazio: buscas recentes (cada uma com ×) e "Limpar histórico". Digitando: Sugestões (texto, com o que foi
digitado em negrito), Artistas e álbuns (chips com foto) e Músicas (capa, nome, artista · álbum, duração), mais
"Ver todos os resultados". ↑/↓ escolhe, Enter abre, Esc fecha. As linhas não pegam o foco: o campo continua com o
cursor, então dá para seguir digitando.
"""
from __future__ import annotations

import html

from PySide6.QtCore import QEvent, QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from .. import images
from ..models import best_thumb, item_kind, make_track
from .widgets import ImageView, icon

MAX_SUGG = 4
MAX_CHIPS = 3
MAX_SONGS = 3
MAX_RECENT = 5     # recentes: poucas e compactas (o histórico guarda 20)
WIDTH = 560
SHADOW = 14          # margem transparente em volta para a sombra
BG = QColor(36, 25, 25)


class _Thumb(ImageView):
    """Miniatura com o brilho de "carregando" até a imagem chegar."""

    def __init__(self, size, circle=False, radius=6):
        super().__init__(size, circle=circle, radius=radius)
        from . import motion
        self._shim = motion.Shimmer(self, radius=radius, circle=circle)

    def load(self, url, transform=None, max_dim=None):
        if url and self._pm is None:
            self._shim.start()
        super().load(url, transform, max_dim)

    def set_pixmap(self, pm, animate=True):
        self._shim.stop()
        super().set_pixmap(pm, animate)


class _Item(QWidget):
    """Linha/chip escolhível: realce no hover e na seleção do teclado; clique ativa."""

    def __init__(self, popup, action, radius=8):
        super().__init__()
        self.popup, self.action, self.radius = popup, action, radius
        self.selected = False
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_selected(self, on: bool):
        if on != self.selected:
            self.selected = on
            self.update()

    def enterEvent(self, e):
        self.popup.select_item(self)
        super().enterEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.popup.activate(self)
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def mousePressEvent(self, e):
        e.accept()  # não deixa o clique cair na janela (que tiraria o foco do campo)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 26 if self.selected else 12 if self.chip else 0))
        p.drawRoundedRect(QRectF(self.rect()), self.radius, self.radius)
        p.end()

    chip = False


def _muted(text: str, size: int = 0) -> QLabel:
    lb = QLabel(text)
    lb.setStyleSheet("color: rgba(246,239,227,0.62);" + (f" font-size: {size}px;" if size else ""))
    return lb


def _icon_label(name: str, size: int = 18) -> QLabel:
    lb = QLabel()
    lb.setFixedSize(40, 30)
    lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lb.setPixmap(icon(name, size, "#C8BFB0").pixmap(size, size))
    return lb


class SearchPopup(QWidget):
    def __init__(self, win, field):
        super().__init__(win)
        self.win, self.field = win, field
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(SHADOW + 8, SHADOW + 8, SHADOW + 8, SHADOW + 8)
        self.lay.setSpacing(2)
        self.items: list[_Item] = []
        self.sel = -1
        self.query = ""
        self.mode = ""           # "recent" | "query"
        self._sugg: list[str] | None = None
        self._results: list | None = None
        self._watching = False
        win.installEventFilter(self)
        self.hide()

    # ------------------------------------------------------------ conteúdo
    def _clear(self):
        self.items, self.sel = [], -1
        while self.lay.count():
            it = self.lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.deleteLater()
            elif it.layout() is not None:
                self._drop_layout(it.layout())

    def _drop_layout(self, lay):
        while lay.count():
            it = lay.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
            elif it.layout() is not None:
                self._drop_layout(it.layout())

    def _section(self, title: str, layout=None):
        lb = QLabel(title.upper())
        lb.setStyleSheet("color: rgba(246,239,227,0.45); font-size: 11px; font-weight: 800; letter-spacing: 1.4px;"
                         " padding: 10px 10px 4px 10px;")
        (layout or self.lay).addWidget(lb, 1)
        lb.show()

    def _add(self, item: _Item, layout=None):
        (layout or self.lay).addWidget(item)
        item.show()  # (a caixa pode já estar aberta: filho novo de pai visível nasce escondido)
        self.items.append(item)
        return item

    def _text_row(self, icon_name: str, html_text: str, action, extra=None, height=44) -> _Item:
        it = _Item(self, action)
        it.setFixedHeight(height)
        h = QHBoxLayout(it)
        h.setContentsMargins(6, 0, 8, 0)
        h.setSpacing(10)
        if icon_name:
            h.addWidget(_icon_label(icon_name))
        else:
            h.addSpacing(40)
        lb = QLabel(html_text)
        lb.setTextFormat(Qt.TextFormat.RichText)
        lb.setStyleSheet("color: rgba(246,239,227,0.72); font-size: 14px;")
        h.addWidget(lb, 1)
        if extra is not None:
            h.addWidget(extra)
        return it

    def show_recent(self, history: list[str]):
        """Campo vazio: buscas recentes (× apaga uma) e "Limpar histórico"."""
        self.mode, self.query = "recent", ""
        self._clear()
        if not history:
            self.hide()
            return
        head = QHBoxLayout()  # título + "Limpar" pequeno à direita (sem ocupar uma linha inteira)
        head.setContentsMargins(0, 0, 6, 0)
        self.lay.addLayout(head)
        self._section("Buscas recentes", head)
        clear = QToolButton()
        clear.setText("Limpar")
        clear.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        clear.setCursor(Qt.CursorShape.PointingHandCursor)
        clear.setToolTip("Limpar histórico de buscas")
        clear.setStyleSheet("QToolButton { border: none; color: rgba(246,239,227,0.5); font-size: 12px; font-weight: 700;"
                            " padding: 8px 8px 0 8px; } QToolButton:hover { color: #F6EFE3; }")
        clear.clicked.connect(lambda: (self.hide(), self.win.search_popup_action("clear", None)))
        head.addWidget(clear)
        clear.show()
        self.clear_btn = clear
        for q in history[:MAX_RECENT]:
            x = QToolButton()
            x.setText("✕")
            x.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            x.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            x.setToolTip("Remover das recentes")
            x.setCursor(Qt.CursorShape.PointingHandCursor)
            x.setStyleSheet("QToolButton { border: none; color: rgba(246,239,227,0.5); padding: 4px 8px; border-radius: 12px; }"
                            " QToolButton:hover { background: rgba(255,255,255,0.12); color: #F6EFE3; }")
            x.clicked.connect(lambda _c=False, q=q: self.win.forget_search(q))
            self._add(self._text_row("timer", html.escape(q), ("search", q), x, height=36))
        self._open()

    def show_query(self, q: str, suggestions=None, results=None):
        """Digitando: guarda o que já chegou (sugestões e/ou resultados) e redesenha."""
        if q != self.query or self.mode != "query":
            self.mode, self.query = "query", q
            self._sugg, self._results = None, None
        if suggestions is not None:
            self._sugg = suggestions
        if results is not None:
            self._results = results
        if self._sugg is None and self._results is None:
            return  # nada chegou ainda: mantém o que estava (sem piscar)
        self._render_query()

    def _render_query(self):
        q = self.query
        keep = self.items[self.sel].action if 0 <= self.sel < len(self.items) else None
        self._clear()
        sugg = [s for s in (self._sugg or []) if s.strip()][:MAX_SUGG] or [q]
        self._section("Sugestões")
        for s in sugg:
            self._add(self._text_row("search", self._bold_prefix(s, q), ("search", s)))
        res = self._results
        if res is None:
            self._loading_rows()
        else:
            chips = self._chips(res)
            if chips:
                self._section("Artistas e álbuns")
                row = QHBoxLayout()
                row.setContentsMargins(6, 2, 6, 6)
                row.setSpacing(10)
                self.lay.addLayout(row)  # antes dos chips: assim eles já nascem filhos da caixa (não viram janela)
                for c in chips:
                    self._add(c, row)
                row.addStretch(1)
            songs = self._songs(res)
            if songs:
                self._section("Músicas")
                for s in songs:
                    self._add(s)
        self._add(self._text_row("forward", f'Ver todos os resultados de <b style="color:#F6EFE3">'
                                            f'{html.escape(q)}</b>', ("search", q)))
        if keep is not None:  # a seleção do teclado sobrevive à chegada dos resultados
            for i, it in enumerate(self.items):
                if it.action == keep:
                    self._set_sel(i)
                    break
        self._open()

    @staticmethod
    def _bold_prefix(s: str, q: str) -> str:
        if s.lower().startswith(q.lower()):
            return (f'<b style="color:#F6EFE3">{html.escape(s[:len(q)])}</b>{html.escape(s[len(q):])}')
        return html.escape(s)

    def _loading_rows(self):
        lb = _muted("Buscando artistas, álbuns e músicas…", 13)
        lb.setContentsMargins(12, 8, 0, 8)
        self.lay.addWidget(lb)
        lb.show()

    def _chips(self, res) -> list[_Item]:
        out = []
        for r in res:
            rt = r.get("resultType") if isinstance(r, dict) else None
            if rt not in ("artist", "album"):
                continue
            kind, _id = item_kind(r)
            if not _id:
                continue
            if rt == "artist":
                name = r.get("artist") or r.get("title") or next(
                    (a.get("name") for a in r.get("artists") or [] if isinstance(a, dict) and a.get("name")), "")
            else:
                name = r.get("title") or ""
            if not name:
                continue
            it = _Item(self, ("open", (kind, _id)), radius=24)
            it.chip = True
            it.setFixedHeight(48)
            it.setToolTip(f"{name} · {'Artista' if rt == 'artist' else 'Álbum'}")
            h = QHBoxLayout(it)
            h.setContentsMargins(6, 0, 14, 0)
            h.setSpacing(10)
            th = _Thumb(36, circle=rt == "artist", radius=6)
            th.load(best_thumb(r.get("thumbnails") or [], images.px(72)))
            h.addWidget(th)
            col = QVBoxLayout()
            col.setSpacing(0)
            nm = QLabel(name)
            nm.setStyleSheet("color: #F6EFE3; font-weight: 600;")
            nm.setMaximumWidth(150)
            nm.setText(nm.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, 150))
            col.addWidget(nm)
            col.addWidget(_muted("Artista" if rt == "artist" else "Álbum", 12))
            h.addLayout(col)
            out.append(it)
            if len(out) >= MAX_CHIPS:
                break
        return out

    def _songs(self, res) -> list[_Item]:
        out = []
        for r in res:
            if not isinstance(r, dict) or r.get("resultType") != "song":
                continue
            t = make_track(r)
            if t is None:
                continue
            it = _Item(self, ("play", t))
            it.setFixedHeight(54)
            h = QHBoxLayout(it)
            h.setContentsMargins(8, 0, 12, 0)
            h.setSpacing(12)
            th = _Thumb(40)
            th.load(best_thumb(t.thumbnails, images.px(80)))
            h.addWidget(th)
            col = QVBoxLayout()
            col.setSpacing(0)
            nm = QLabel()
            nm.setStyleSheet("color: #F6EFE3;")
            nm.setText(nm.fontMetrics().elidedText(t.title, Qt.TextElideMode.ElideRight, 340))
            sub_txt = t.artist_text + (f" · {t.album['name']}" if t.album and t.album.get("name") else "")
            sub = _muted("", 12)
            sub.setText(sub.fontMetrics().elidedText(sub_txt, Qt.TextElideMode.ElideRight, 340))
            col.addWidget(nm)
            col.addWidget(sub)
            h.addLayout(col, 1)
            dur = r.get("duration") or ""
            if dur:
                h.addWidget(_muted(dur, 12))
            it.setToolTip(f"Tocar {t.title}")
            out.append(it)
            if len(out) >= MAX_SONGS:
                break
        return out

    # ------------------------------------------------------------ teclado / ativação
    def select_item(self, item):
        if item in self.items:
            self._set_sel(self.items.index(item))

    def _set_sel(self, i: int):
        if 0 <= self.sel < len(self.items):
            self.items[self.sel].set_selected(False)
        self.sel = i
        if 0 <= i < len(self.items):
            self.items[i].set_selected(True)

    def move_sel(self, delta: int):
        if not self.items:
            return
        n = len(self.items)
        self._set_sel((self.sel + delta) % n if self.sel >= 0 else (0 if delta > 0 else n - 1))

    def activate_selected(self) -> bool:
        if self.isVisible() and 0 <= self.sel < len(self.items):
            self.activate(self.items[self.sel])
            return True
        return False

    def activate(self, item):
        kind, data = item.action
        self.hide()
        self.win.search_popup_action(kind, data)

    # ------------------------------------------------------------ posição / fechar
    def _open(self):
        self.place()
        self.show()
        self.raise_()
        if not self._watching:
            QApplication.instance().installEventFilter(self)
            self._watching = True

    def place(self):
        win = self.win
        pos = self.field.mapTo(win, QPoint(0, self.field.height() + 4))
        w = (self.field.width() if self.mode == "recent" else max(self.field.width(), WIDTH)) + 2 * SHADOW
        self.setFixedWidth(w)
        self.lay.invalidate()
        self.lay.activate()  # linhas recém-criadas: a altura só fica certa depois de o layout ser refeito
        need = self.lay.sizeHint().height()
        h = min(need, win.height() - pos.y() - 10 + SHADOW)
        self.setGeometry(pos.x() - SHADOW, pos.y() - SHADOW, w, max(60, h))

    def hideEvent(self, e):
        super().hideEvent(e)
        if self._watching:
            QApplication.instance().removeEventFilter(self)
            self._watching = False

    def eventFilter(self, obj, ev):
        t = ev.type()
        if obj is self.win and t in (QEvent.Type.Resize, QEvent.Type.Move) and self.isVisible():
            self.place()
        elif t == QEvent.Type.MouseButtonPress and self.isVisible() and hasattr(ev, "globalPosition"):
            gp = ev.globalPosition().toPoint()
            inside = self.rect().contains(self.mapFromGlobal(gp)) or self.field.rect().contains(
                self.field.mapFromGlobal(gp))
            if not inside:
                self.hide()  # clique fora do campo e da caixa: fecha
        return False

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(SHADOW, SHADOW, -SHADOW, -SHADOW)
        for i in range(SHADOW, 0, -2):  # sombra suave
            c = QColor(0, 0, 0, int(36 * (1 - i / SHADOW) ** 2) + 2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(r.adjusted(-i, -i + 4, i, i + 4), 14 + i, 14 + i)
        path = QPainterPath()
        path.addRoundedRect(r, 12, 12)
        p.fillPath(path, BG)
        p.setPen(QColor(255, 255, 255, 18))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.end()
