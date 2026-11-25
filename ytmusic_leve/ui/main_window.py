from __future__ import annotations

import logging
from collections import OrderedDict

from PySide6.QtCore import QStringListModel, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QCompleter, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
                               QPushButton, QSplitter, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from .. import dispatcher
from ..models import item_kind, make_track, tracks_from
from .account import AccountBox
from .pages import PAGES
from .settings_page import SettingsPage

PAGES["settings"] = SettingsPage
from .player_bar import PlayerBar, tool
from .side_panel import SidePanel
from .theme import accent_qss, palette_from_pixmap, theme
from .widgets import icon

log = logging.getLogger(__name__)


class RootBackground(QWidget):
    """Fundo em degradê na cor da capa atual (pintado: trocar de música não custa QSS)."""

    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        theme().displayed_changed.connect(self._on_theme)  # método ligado: o Qt desconecta se o widget morrer

    def _on_theme(self, _p):
        self.update()

    def _background(self, pal):
        """Degradê renderizado uma vez por (tamanho, cor) e reaproveitado em toda repintura."""
        from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
        key = (self.width(), self.height(), pal.bg_top, pal.bg, pal.bg_base)
        if getattr(self, "_bg_key", None) != key:
            pm = QPixmap(self.size())
            g = QLinearGradient(0, 0, self.width() * 0.45, self.height())
            g.setColorAt(0.0, QColor(pal.bg_top))
            g.setColorAt(0.38, QColor(pal.bg))
            g.setColorAt(1.0, QColor(pal.bg_base))
            pp = QPainter(pm)
            pp.fillRect(pm.rect(), g)
            pp.end()
            self._bg_pm, self._bg_key = pm, key
        return self._bg_pm

    def paintEvent(self, e):
        from PySide6.QtGui import QPainter
        p = QPainter(self)
        bg = self._background(theme().displayed)
        for r in e.region():  # só as áreas pedidas (não o retângulo que engloba todas)
            p.drawPixmap(r, bg, r)
        p.end()

SHORTCUTS_HELP = """Espaço — tocar/pausar
Ctrl+→ / Ctrl+← — próxima / anterior
Shift+→ / Shift+← — avançar / voltar 10 s
Ctrl+↑ / Ctrl+↓ — volume
Ctrl+M — mudo
Ctrl+F — buscar
Alt+← / Alt+→ — voltar / avançar página
Ctrl+L — letra
Ctrl+Shift+M — miniplayer
Esc — fechar "Tocando agora"
F5 — recarregar página
F1 ou ? — esta ajuda
Ctrl+Q — sair"""


def _move_cursor(w, step: int):
    """Shift+seta num campo de texto: estende a seleção, como o campo faria."""
    if hasattr(w, "cursorForward"):
        (w.cursorForward if step > 0 else w.cursorBackward)(True)
    else:
        from PySide6.QtGui import QTextCursor
        op = QTextCursor.MoveOperation.Right if step > 0 else QTextCursor.MoveOperation.Left
        w.moveCursor(op, QTextCursor.MoveMode.KeepAnchor)


def busy(button, on: bool):
    """Ação em andamento: botão desabilitado + mini spinner à esquerda do texto."""
    from .motion import Spinner
    sp = getattr(button, "_spinner", None)
    if on:
        if sp is None:
            sp = button._spinner = Spinner(14, button)
        sp.move(8, (button.height() - sp.height()) // 2)
        button.setEnabled(False)
        sp.start()
    else:
        button.setEnabled(True)
        if sp is not None:
            sp.stop()


def _alive(w) -> bool:
    try:
        w.objectName()
        return True
    except RuntimeError:
        return False


class MainWindow(QMainWindow):
    quit_requested = Signal()
    settings_requested = Signal()
    like_changed = Signal(object)  # Track cuja avaliação mudou (barra e Tocando agora ouvem)

    def __init__(self, api, ctl):
        super().__init__()
        self.api, self.ctl = api, ctl
        self.setWindowTitle("YouTube Music Leve")
        self.setWindowIcon(icon("app", 32))
        self.resize(1280, 800)
        self.setMinimumSize(900, 560)
        self.really_quit = False
        self.history: list[tuple] = []
        self.hpos = -1
        self.page = None
        self._meta_cache: OrderedDict[str, dict] = OrderedDict()
        self.exec_menu = lambda menu, pos: menu.exec(pos)  # substituível nos testes
        self.setting_applier = lambda key, value: True     # o App injeta o real no build()
        self.settings_state = lambda: {}
        self.user_name: str | None = None
        self._panel_before_np: bool | None = None          # visibilidade do painel antes do "Tocando agora"

        root = RootBackground()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- barra superior: voltar/avançar + busca
        top = QHBoxLayout()
        top.setContentsMargins(24, 10, 24, 4)
        self.b_back = tool("back", "Voltar (Alt+←)")
        self.b_fwd = tool("forward", "Avançar (Alt+→)")
        self.b_back.clicked.connect(self.back)
        self.b_fwd.clicked.connect(self.forward)
        top.addWidget(self.b_back)
        top.addWidget(self.b_fwd)
        top.addSpacing(12)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Pesquisar músicas, álbuns, artistas, podcasts  (Ctrl+F)")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(560)
        self.search.returnPressed.connect(self._do_search)
        self._sugg_model = QStringListModel(self)
        comp = QCompleter(self._sugg_model, self)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        comp.activated.connect(self._completer_pick)
        self.search.setCompleter(comp)
        self._sugg_timer = QTimer(self, singleShot=True, interval=250)
        self._sugg_timer.timeout.connect(self._suggest)
        self.search.textEdited.connect(self._on_search_edited)
        from .motion import Spinner
        self._search_spin = Spinner(14, self.search)
        self._sugg_gen = 0
        self.search.installEventFilter(self)
        from ..paths import data_dir
        from PySide6.QtCore import QSettings
        self._prefs = QSettings(str(data_dir() / "settings.ini"), QSettings.Format.IniFormat)
        top.addWidget(self.search, 1)
        top.addStretch(1)

        # ---- meio: barra lateral | página | painel
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(1)
        side = QWidget()
        side.setObjectName("sidebar")
        side.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        side.setFixedWidth(250)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 18, 12, 14)
        brand = QLabel("●  Música")
        brand.setObjectName("brand")
        brand.setStyleSheet("font-size:14pt; font-weight:800; padding:0 10px 14px 10px;")
        sl.addWidget(brand)
        self.nav_buttons = {}
        for key, label, ic in (("home", "Início", "home"), ("explore", "Explorar", "explore"),
                               ("library", "Biblioteca", "library")):
            b = QPushButton(icon(ic, 18), "  " + label)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self._nav_root(k))
            sl.addWidget(b)
            self.nav_buttons[key] = b
        self.nav_buttons["library"].setToolTip("Requer login")
        from .library_side import LibrarySide
        self.lib_side = LibrarySide(self)  # sempre visível: ocupa o espaço elástico e prende o rodapé
        sl.addWidget(self.lib_side, 1)
        b_set = QPushButton(icon("settings", 18), "  Configurações")
        b_set.setObjectName("nav")
        b_set.setCheckable(True)
        b_set.clicked.connect(lambda: self.navigate("settings"))
        sl.addWidget(b_set)
        self.nav_buttons["settings"] = b_set
        self.account = AccountBox(self, api)
        self.account.changed.connect(self._on_account_changed)
        self.my_playlists: list[tuple[str, str]] = []  # (título, playlistId) das playlists próprias
        sl.addWidget(self.account)
        split.addWidget(side)
        center = QWidget()
        center.setObjectName("center")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addLayout(top)
        self.stack = QStackedWidget()
        self.stack.currentChanged.connect(self._on_stack_changed)
        cl.addWidget(self.stack, 1)
        split.addWidget(center)
        self.panel = SidePanel(self, ctl)
        split.addWidget(self.panel)
        split.setStretchFactor(1, 1)
        split.setCollapsible(1, False)
        self.split = split
        outer.addWidget(split, 1)

        self.bar = PlayerBar(self, ctl)
        self.bar.toggle_panel.connect(self.toggle_panel)
        self.like_changed.connect(self.bar.on_like_changed)
        self.like_changed.connect(self._repaint_lists)  # 👍/👎 do hover das listas
        outer.addWidget(self.bar)

        # ---- aviso flutuante
        self.toast_lbl = QLabel(self)
        self.toast_lbl.setObjectName("toast")
        self.toast_lbl.hide()
        self._toast_timer = QTimer(self, singleShot=True, interval=3500)
        self._toast_timer.timeout.connect(self._toast_out)
        self._toast_anim = None
        ctl.message.connect(self.toast)
        ctl.track_changed.connect(self._highlight_lists)
        ctl.state_changed.connect(self._state_to_lists)

        self._shortcuts()
        # tema "Capa viva": cor da capa atual -> paleta; folhas pequenas por widget, página com atraso
        self._theme_vid = None
        theme().changed.connect(self._apply_accent)
        theme().about_to_change.connect(self._theme_crossfade)
        theme().on_page_restyle(self._restyle_page)
        ctl.track_changed.connect(self._update_theme_from_cover)
        self._apply_accent(theme().current)
        self.navigate("home")

    def _theme_crossfade(self):
        """Foto da janela por cima (janela-filha sem foco nem clique) que some em 450 ms a 60 fps."""
        from . import motion
        if not (self.isVisible() and not self.isMinimized() and motion.enabled()):
            return
        old = getattr(self, "_xfade", None)
        if old is not None:
            try:
                old.close()
                old.deleteLater()
            except RuntimeError:
                pass
        c = self.centralWidget()
        shot = c.grab()
        f = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput
             | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.NoDropShadowWindowHint)
        ov = QLabel(self, f)
        ov.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        ov.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        ov.setPixmap(shot)
        ov.setGeometry(c.geometry().translated(self.mapToGlobal(c.pos()) - c.pos()))
        ov.show()
        self._xfade = ov

        def done():
            try:
                ov.close()
                ov.deleteLater()
            except RuntimeError:
                pass
            if getattr(self, "_xfade", None) is ov:
                self._xfade = None
        motion.animate(ov, ov.setWindowOpacity, 1.0, 0.0, 450, done)

    def _restyle_page(self, pal):
        try:
            if self.page is not None:
                self.page.setStyleSheet(accent_qss(pal))
        except RuntimeError:  # janela/página já destruída
            pass

    def _apply_accent(self, pal):
        css = accent_qss(pal)
        for w in (self.bar, self.panel, self.split.widget(0)):
            w.setStyleSheet(css)
        for name in ("now_playing", "mini"):
            w = getattr(self, name, None)
            if w is not None:
                w.setStyleSheet(css)

    def _update_theme_from_cover(self, entry):
        from .. import images
        from ..models import best_thumb
        if entry is None:
            return
        vid = entry.track.video_id
        self._theme_vid = vid
        url = best_thumb(entry.track.thumbnails, 120)
        if not url:
            from .theme import DEFAULT
            theme().set_palette(DEFAULT)
        else:
            images.loader().load(url, lambda pm: self._theme_vid == vid and theme().set_palette(palette_from_pixmap(pm)),
                                 owner=self)

    # ================================================================= navegação
    def _nav_root(self, key):
        if key == "library" and not self.logged_in:
            self.nav_buttons["library"].setChecked(False)
            self.toast("Entre na sua conta (canto inferior esquerdo) para ver a biblioteca.")
            return
        self.navigate(key)

    def navigate(self, kind, *args, replace=False, **kw):
        route = (kind, args, tuple(sorted(kw.items())))
        if replace and self.hpos >= 0:
            self.history[self.hpos] = route
        else:
            del self.history[self.hpos + 1:]
            self.history.append(route)
            if len(self.history) > 50:
                self.history.pop(0)
            self.hpos = len(self.history) - 1
        self._show(route)

    def _show(self, route):
        kind, args, kw = route
        cls = PAGES.get(kind)
        if cls is None:
            log.warning("rota desconhecida: %s", kind)
            return
        old = self.page
        self.page = cls(self, *args, **dict(kw))
        self.page.route = route
        self.page.setStyleSheet(accent_qss(theme().current))
        # ordem importa: a nova vira a atual ANTES de remover a antiga (sem troca "de passagem")
        self.stack.addWidget(self.page)
        self.stack.setCurrentWidget(self.page)
        if old is not None:
            self.stack.removeWidget(old)
            old.deleteLater()
        for k, b in self.nav_buttons.items():
            b.setChecked(k == kind)
        self.b_back.setEnabled(self.hpos > 0)
        self.b_fwd.setEnabled(self.hpos < len(self.history) - 1)
        self.page.load()
        from . import motion
        motion.fade_in(self.page, 220)

    def back(self):
        if self.hpos > 0:
            self.hpos -= 1
            self._show(self.history[self.hpos])

    def forward(self):
        if self.hpos < len(self.history) - 1:
            self.hpos += 1
            self._show(self.history[self.hpos])

    def reload(self):
        if self.hpos >= 0:
            self._show(self.history[self.hpos])

    def run(self, page, fn, *args, on_ok, on_err=None):
        """Executa fora da UI; descarta o resultado se a página não for mais a atual."""
        return dispatcher.run_async(fn, *args, on_ok=on_ok, on_err=on_err, guard=lambda: page is self.page)

    def after_page_built(self, page):
        self._highlight_lists()
        self._state_to_lists()

    def _state_to_lists(self, state=None):
        state = state or self.ctl.state
        lists = list(getattr(self.page, "track_lists", []) if self.page is not None else []) + [self.panel.queue_view]
        for tl in lists:
            try:
                tl.set_player_state(state)
            except RuntimeError:
                pass

    def _highlight_lists(self, *_):
        cur = self.ctl.current
        vid = cur.track.video_id if cur else None
        if self.page is None:
            return
        for tl in getattr(self.page, "track_lists", []):
            try:
                row = next((i for i, t in enumerate(tl.tracks) if t.video_id == vid), -1)
                tl.set_highlight(row)
            except RuntimeError:
                pass

    # ================================================================= busca
    CLEAR_HISTORY = "✕ Limpar histórico de buscas"

    def search_history(self) -> list[str]:
        import json
        try:
            h = json.loads(self._prefs.value("search/history", "[]"))
            return [x for x in h if isinstance(x, str)][:20]
        except (ValueError, TypeError):
            return []

    def _remember_search(self, q: str):
        import json
        h = [x for x in self.search_history() if x.lower() != q.lower()]
        h.insert(0, q)
        self._prefs.setValue("search/history", json.dumps(h[:20], ensure_ascii=False))

    def clear_search_history(self):
        self._prefs.setValue("search/history", "[]")
        self._sugg_model.setStringList([])
        self.toast("Histórico de buscas apagado.")

    def show_search_history(self):
        h = self.search_history()
        if not h or self.search.text().strip():
            return
        self._sugg_model.setStringList(h + [self.CLEAR_HISTORY])
        self.search.completer().setCompletionPrefix("")
        self.search.completer().complete()

    def _completer_pick(self, text):
        if text == self.CLEAR_HISTORY:
            QTimer.singleShot(0, lambda: (self.search.clear(), self.clear_search_history()))
            return
        self.search.setText(text)
        self._do_search()

    def _on_search_edited(self, text):
        # o histórico não pode aparecer como se fosse sugestão enquanto se digita
        self._sugg_model.setStringList([])
        self._sugg_gen += 1
        self._search_spin.stop()
        if text.strip():
            self._sugg_timer.start()
        else:
            QTimer.singleShot(0, self.show_search_history)

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if obj is self.search:
            if ev.type() == QEvent.Type.MouseButtonPress or (
                    ev.type() == QEvent.Type.FocusIn
                    and ev.reason() != Qt.FocusReason.ActiveWindowFocusReason):  # não ao voltar do alt-tab
                QTimer.singleShot(0, self.show_search_history)
        return super().eventFilter(obj, ev)

    def _do_search(self):
        q = self.search.text().strip()
        if q:
            self.search.completer().popup().hide()
            self._remember_search(q)
            self.navigate("search", q)

    def _suggest(self):
        q = self.search.text().strip()
        if len(q) < 2:
            return
        self._sugg_gen += 1
        gen = self._sugg_gen
        self._place_search_spinner()
        self._search_spin.start()

        def ok(items):
            self._search_spin.stop()
            self._sugg_model.setStringList(items)

        def err(e):
            self._search_spin.stop()

        def guard():
            if gen != self._sugg_gen or self.search.text().strip() != q:
                if gen == self._sugg_gen:
                    self._search_spin.stop()
                return False
            return True
        dispatcher.run_async(self.api.suggestions, q, on_ok=ok, on_err=err, guard=guard)

    def _place_search_spinner(self):
        s = self._search_spin
        s.move(self.search.width() - s.width() - 34, (self.search.height() - s.height()) // 2)  # antes do "limpar"

    # ================================================================= ações (ctx das páginas)
    def open_item(self, item):
        kind, _id = item_kind(item)
        if kind == "track":
            t = make_track(item)
            if t:
                self.play_track(t)
        elif kind in ("album", "artist", "playlist", "podcast"):
            self.navigate(kind, _id)

    def prefetch(self, track):
        if track and track.video_id:
            self.ctl.prefetch(track.video_id)

    def _repaint_lists(self, _track=None):
        for tl in getattr(self.page, "track_lists", None) or []:
            try:
                tl.viewport().update()
            except RuntimeError:
                pass

    def play_item(self, item):
        """▶ de card ou da barra lateral: toca sem abrir a página."""
        kind, _id = item_kind(item)
        title = item.get("title") or item.get("artist") or item.get("name") or ""
        if kind == "track":
            t = make_track(item)
            if t:
                self.play_track(t)
        elif kind in ("album", "playlist"):
            label = "Álbum" if kind == "album" else "Playlist"
            self._with_tracks(kind, _id, lambda tr: self.play_list(tr, 0, origin=f"{label} · {title}"))
        elif kind == "artist":
            rid = item.get("shuffleId") or item.get("radioId")
            if rid:
                self.play_watch(rid, origin=f"Rádio · {title}")
            else:
                self.artist_radio(_id, title)
        elif kind == "podcast":
            from .pages import episode_tracks

            def ok(pod):
                eps = episode_tracks(pod, _id)
                if eps:
                    self.play_list(eps, 0, origin=f"Podcast · {(pod or {}).get('title') or title}")
                else:
                    self.toast("Nada para tocar.")
            dispatcher.run_async(self.api.podcast, _id, on_ok=ok, on_err=lambda e: self.toast("Falha ao carregar."))

    def artist_radio(self, browse_id, name):
        """O item do artista nem sempre traz o radioId: busca o artista em segundo plano e toca o rádio.
        (Ação do usuário: toca mesmo que ele troque de página enquanto carrega.)"""
        def ok(a):
            rid = (a or {}).get("radioId") or (a or {}).get("shuffleId")
            if rid:
                self.play_watch(rid, origin=f"Rádio · {name}")
            else:
                self.toast("Este artista não tem rádio.")
        dispatcher.run_async(self.api.artist, browse_id, on_ok=ok,
                             on_err=lambda e: self.toast("Não foi possível iniciar o rádio."))

    def play_track(self, track):
        self.ctl.play_radio(track)

    def play_list(self, tracks, index, shuffle=None, origin="Fila"):
        self.ctl.play_tracks(list(tracks), index, shuffle, origin=origin)

    def play_watch(self, playlist_id, radio=False, origin=""):
        self.ctl.play_watch(playlist_id, radio=radio, origin=origin)

    def apply_setting(self, key, value) -> bool:
        """Configurações: repassa ao App (injetado em setting_applier). False = falhou, reverter o controle."""
        try:
            return bool(self.setting_applier(key, value))
        except Exception:  # noqa: BLE001
            log.exception("falha ao aplicar configuração %s", key)
            return False

    def on_account_name(self, name):
        """Nome da conta para a saudação do Início (chega depois, de forma assíncrona)."""
        self.user_name = name
        if self.page is not None and hasattr(self.page, "set_name"):
            self.page.set_name(name)

    def add_to_queue(self, tracks):
        if tracks:
            self.ctl.add(list(tracks))
            self.toast(f"{len(tracks)} faixa(s) adicionada(s) à fila")

    def play_next(self, tracks):
        if tracks:
            self.ctl.play_next(list(tracks))
            self.toast("Vai tocar em seguida")

    def copy_link(self, url):
        QGuiApplication.clipboard().setText(url)
        self.toast("Link copiado")

    def track_menu(self, track, pos, extra=None, queue_ops=True):
        m = QMenu(self)
        for label, fn in extra or []:
            m.addAction(label, fn)
        if extra:
            m.addSeparator()
        if queue_ops:
            m.addAction("Tocar em seguida", lambda: self.play_next([track]))
            m.addAction("Adicionar à fila", lambda: self.add_to_queue([track]))
        m.addAction("Iniciar rádio", lambda: self.play_track(track))
        if self.logged_in:
            m.addSeparator()
            liked = track.like == "LIKE"
            m.addAction("Remover curtida" if liked else "Curtir",
                        lambda: self.rate(track, "INDIFFERENT" if liked else "LIKE"))
            self.add_playlist_submenu(m, [track])
            if track.is_episode:
                m.addAction("Salvar episódio para mais tarde", lambda: self.act(
                    self.api.save_episode, track.video_id, True, ok_msg="Salvo em “Episódios para mais tarde”"))
        m.addSeparator()
        for a in track.artists:
            if a.get("id"):
                kind = "podcast" if a["id"].startswith("MPSP") else "artist"
                m.addAction(f"Ir para {a['name']}", lambda aid=a["id"], k=kind: self.navigate(k, aid))
        if track.album and track.album.get("id"):
            m.addAction("Ir para o álbum", lambda: self.navigate("album", track.album["id"]))
        m.addAction("Copiar link", lambda: self.copy_link(track.url))
        self.exec_menu(m, pos)
        m.deleteLater()

    def item_menu(self, item, pos):
        kind, _id = item_kind(item)
        if kind == "track":
            t = make_track(item)
            if t:
                self.track_menu(t, pos)
            return
        if kind not in ("album", "playlist"):
            return
        m = QMenu(self)
        m.addAction("Tocar", lambda: self._with_tracks(kind, _id, lambda tr: self.play_list(tr, 0)))
        m.addAction("Aleatório", lambda: self._with_tracks(kind, _id, lambda tr: self.play_list(tr, 0, True)))
        m.addAction("Tocar em seguida", lambda: self._with_tracks(kind, _id, self.play_next))
        m.addAction("Adicionar à fila", lambda: self._with_tracks(kind, _id, self.add_to_queue))
        m.addSeparator()
        m.addAction("Abrir", lambda: self.navigate(kind, _id))
        pid = item.get("playlistId") or item.get("audioPlaylistId") or (_id[2:] if kind == "playlist" and _id.startswith("VL") else _id)
        if kind == "album":
            m.addAction("Copiar link", lambda: self.copy_link(f"https://music.youtube.com/browse/{_id}"))
        else:
            m.addAction("Copiar link", lambda: self.copy_link(f"https://music.youtube.com/playlist?list={pid}"))
        self.exec_menu(m, pos)
        m.deleteLater()

    def _with_tracks(self, kind, _id, cb):
        def ok(res):
            res = res or {}
            if kind == "album":
                tr = tracks_from(res.get("tracks"), album={"name": res.get("title") or "", "id": _id},
                                 album_thumbs=res.get("thumbnails"))
            else:
                tr = tracks_from(res.get("tracks"))
            if tr:
                cb(tr)
            else:
                self.toast("Nada para tocar.")
        fn, args = (self.api.album, (_id,)) if kind == "album" else (self.api.playlist, (_id, 200))
        dispatcher.run_async(fn, *args, on_ok=ok, on_err=lambda e: self.toast("Falha ao carregar."))

    def track_meta(self, video_id, cb, guard):
        """IDs de letra/relacionados da faixa (get_watch_playlist), com cache."""
        if video_id in self._meta_cache:
            cb(self._meta_cache[video_id])
            return

        def ok(res):
            meta = {"lyrics": (res or {}).get("lyrics"), "related": (res or {}).get("related")}
            self._meta_cache[video_id] = meta
            while len(self._meta_cache) > 100:
                self._meta_cache.popitem(last=False)
            cb(meta)

        dispatcher.run_async(self.api.watch, video_id, None, False, False, 1, on_ok=ok,
                             on_err=lambda e: cb({}), guard=guard)

    # ================================================================= conta (fase 2)
    @property
    def logged_in(self) -> bool:
        return bool(getattr(self.api, "logged_in", False)) and not self.account.expired

    def _on_account_changed(self, logged: bool):
        self.my_playlists = []
        dispatcher.init().on_session_expired = lambda e: self.account.mark_expired()
        for e in self.ctl.queue.entries:  # avaliação/IDs de playlist são da conta anterior
            e.track.like = None
            e.track.feedback_token = None
            e.track.set_video_id = None
        self.lib_side.set_logged(logged)
        if logged:
            self.refresh_my_playlists()
            self.library_changed("podcasts")
            self.library_changed("artists")
        self.bar.set_logged(logged)
        self.reload()

    def handle_error(self, e, quiet=False):
        """Trata erros de ações da conta. Retorna True se já avisou o usuário."""
        from ..api import LoginRequired, SessionExpired
        if isinstance(e, SessionExpired):
            self.account.mark_expired()
            return True
        if isinstance(e, LoginRequired):
            self.toast(str(e))
            return True
        if not quiet:
            self.toast(f"Não foi possível concluir: {str(e)[:120]}")
        return not quiet

    def act(self, fn, *args, ok_msg=None, on_done=None):
        """Executa uma ação da conta fora da UI, com aviso de sucesso/erro."""
        def ok(res):
            if ok_msg:
                self.toast(ok_msg)
            if on_done:
                on_done(res)
        dispatcher.run_async(fn, *args, on_ok=ok, on_err=self.handle_error)

    def toggle_button(self, label_off, label_on, state, setter, on_done=None):
        """Botão de liga/desliga (inscrever, salvar): atualiza na hora e desfaz se a ação falhar.
        on_done(on) roda na UI depois do sucesso (ex.: recarregar a barra lateral)."""
        b = QPushButton(label_on if state else label_off)
        b.setCheckable(True)
        b.setChecked(state)

        def clicked(on):
            b.setText(label_on if on else label_off)
            busy(b, True)

            def done(_):
                busy(b, False)
                if on_done:
                    on_done(on)

            def fail(e):
                busy(b, False)
                b.setChecked(not on)
                b.setText(label_on if not on else label_off)
                self.handle_error(e)
            dispatcher.run_async(setter, on, on_ok=done, on_err=fail, guard=lambda: _alive(b))
        b.clicked.connect(clicked)
        b.set_state = lambda on: (b.setChecked(on), b.setText(label_on if on else label_off))
        return b

    def sync_toggle(self, b, fn, *args):
        """Busca o estado real (ex.: está na biblioteca?) e atualiza o botão quando chegar."""
        busy(b, True)

        def ok(state):
            b.set_state(bool(state))
            busy(b, False)
        dispatcher.run_async(fn, *args, on_ok=ok, on_err=lambda e: (busy(b, False), self.handle_error(e, True)),
                             guard=lambda: _alive(b))

    def refresh_my_playlists(self, then=None):
        gen = self.account._gen

        def ok(items):
            self.my_playlists = [(p.get("title") or "", p["playlistId"]) for p in items or []
                                 if p.get("owned") and p.get("playlistId")]
            self.lib_side.set_playlists(items)
            if then:
                then()
        dispatcher.run_async(self.api.library_playlists, on_ok=ok, on_err=lambda e: self.handle_error(e, True),
                             guard=lambda: gen == self.account._gen and self.logged_in)

    def library_changed(self, kind):
        """Recarrega uma seção da barra lateral (playlists | podcasts | artists) depois de uma mudança."""
        if not self.logged_in:
            return
        if kind == "playlists":
            self.refresh_my_playlists()
            return
        gen = self.account._gen
        fn, setter = {"podcasts": (self.api.library_podcasts, self.lib_side.set_podcasts),
                      "artists": (self.api.library_subscriptions, self.lib_side.set_artists)}[kind]
        dispatcher.run_async(fn, on_ok=setter, on_err=lambda e: self.handle_error(e, True),
                             guard=lambda: gen == self.account._gen and self.logged_in)

    def _refresh_all(self):
        """F5: recarrega a página e as seções da barra lateral."""
        self.reload()
        for kind in ("playlists", "podcasts", "artists"):
            self.library_changed(kind)

    def artist_target(self, track):
        """(tipo, id) para "Ir para o artista": o 1º artista com id (MPSP… é podcast). None se não houver."""
        for a in (track.artists if track else None) or []:
            if a.get("id"):
                return ("podcast" if a["id"].startswith("MPSP") else "artist"), a["id"]
        return None

    def add_playlist_submenu(self, menu, tracks):
        sub = menu.addMenu("Adicionar a uma playlist")
        ids = [t.video_id for t in tracks]
        sub.addAction("+ Nova playlist…", lambda: self.create_playlist_dialog(ids))
        if self.my_playlists:
            sub.addSeparator()
        for title, pid in self.my_playlists[:40]:
            sub.addAction(title, lambda pid=pid, title=title: self.act(
                self.api.add_to_playlist, pid, ids, ok_msg=f"Adicionada a “{title}”"))

    def rate(self, track, rating):
        old = track.like
        track.like = rating
        self.like_changed.emit(track)

        def fail(e):
            track.like = old
            self.like_changed.emit(track)
            self.handle_error(e)
        msg = {"LIKE": "Adicionada às curtidas", "INDIFFERENT": "Avaliação removida", "DISLIKE": "Não gostei"}[rating]
        dispatcher.run_async(self.api.rate_song, track.video_id, rating,
                             on_ok=lambda _: self.toast(msg), on_err=fail)

    def create_playlist_dialog(self, video_ids=None):
        from .dialogs import PlaylistDialog
        dlg = PlaylistDialog(self, "Nova playlist")
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        title, desc, privacy = dlg.values()

        def done(pid):
            self.refresh_my_playlists()
            if self.page is not None and self.page.route[0] == "library":
                self.reload()
        self.act(self.api.create_playlist, title, desc, privacy, video_ids or None,
                 ok_msg=f"Playlist “{title}” criada", on_done=done)

    def edit_playlist_dialog(self, pid, title, desc, privacy):
        from .dialogs import PlaylistDialog
        dlg = PlaylistDialog(self, "Editar playlist", title, desc, privacy)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        t, d, p = dlg.values()
        self.act(self.api.edit_playlist, pid, t, d, p, ok_msg="Playlist atualizada",
                 on_done=lambda _: (self.refresh_my_playlists(),
                                    QTimer.singleShot(1500, self.reload)))  # o YouTube demora a refletir

    def delete_playlist(self, pid, title):
        from PySide6.QtWidgets import QMessageBox
        r = QMessageBox.question(self, "Excluir playlist",
                                 f"Excluir a playlist “{title}”? Isso não pode ser desfeito.")
        if r != QMessageBox.StandardButton.Yes:
            return
        self.act(self.api.delete_playlist, pid, ok_msg="Playlist excluída",
                 on_done=lambda _: (self.refresh_my_playlists(), self.navigate("library", tab="playlists",
                                                                              replace=True)))

    def remove_from_playlist(self, pid, tl, row):
        t = tl.tracks[row]
        item = {"videoId": t.video_id, "setVideoId": t.set_video_id}

        def done(_):
            if not _alive(tl):
                return
            bar = getattr(tl, "filter_bar", None)
            if bar is not None:
                bar.remove(t)  # tira da lista-mestre (não volta ao limpar o filtro)
            elif t in tl.tracks:
                tl.set_tracks([x for x in tl.tracks if x is not t])
        self.act(self.api.remove_from_playlist, pid, [item], ok_msg="Removida da playlist", on_done=done)

    def remove_history(self, tl, row):
        t = tl.tracks[row]

        def done(_):
            if _alive(tl) and row < len(tl.tracks) and tl.tracks[row] is t:
                tl.set_tracks(tl.tracks[:row] + tl.tracks[row + 1:])
        self.act(self.api.remove_history, [t.feedback_token], ok_msg="Removida do histórico", on_done=done)

    def save_queue_as_playlist(self):
        ids = [e.track.video_id for e in self.ctl.queue.entries]
        if not ids:
            self.toast("A fila está vazia.")
            return
        if not self.logged_in:
            self.toast("Entre na sua conta para salvar a fila.")
            return
        self.create_playlist_dialog(ids)

    # ================================================================= janela
    def toggle_panel(self):
        show = not self.panel.isVisible()
        self.panel.setVisible(show)
        self.bar.b_panel.setChecked(show)
        if self._panel_before_np is not None:
            self._panel_before_np = show  # escolha feita com a tela aberta vale também depois dela
        if show:
            from . import motion
            motion.fade_in(self.panel, 150)

    def _on_stack_changed(self, _i):
        """Tocando agora começa com o painel (A seguir / Letra / Relacionados) fechado — abre pelo botão da
        fila; sair dela por QUALQUER caminho devolve o painel ao estado de antes."""
        np = getattr(self, "now_playing", None)
        if np is not None and self.stack.currentWidget() is np:
            if self._panel_before_np is None:
                self._panel_before_np = self.panel.isVisible()
            self.panel.hide()
            self.bar.b_panel.setChecked(False)
        elif self._panel_before_np is not None:
            self.panel.setVisible(self._panel_before_np)
            self.bar.b_panel.setChecked(self._panel_before_np)
            if self._panel_before_np:
                from . import motion
                motion.fade_in(self.panel, 150)
            self._panel_before_np = None

    def toast(self, msg):
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        from . import motion
        self._stop_toast_anim()  # um aviso novo cancela o fade-out do anterior
        self.toast_lbl.setText(msg)
        self.toast_lbl.adjustSize()
        x = (self.width() - self.toast_lbl.width()) // 2
        y = self.height() - self.bar.height() - 60
        was_visible = self.toast_lbl.isVisible()
        self.toast_lbl.raise_()
        self.toast_lbl.show()
        if motion.enabled() and not was_visible:
            eff = QGraphicsOpacityEffect(self.toast_lbl)
            self.toast_lbl.setGraphicsEffect(eff)

            def step(k):
                eff.setOpacity(k)
                self.toast_lbl.move(x, int(y + 8 * (1 - k)))
            self._toast_anim = motion.animate(self.toast_lbl, step, 0.0, 1.0, 150,
                                              lambda: self.toast_lbl.setGraphicsEffect(None))
        else:
            self.toast_lbl.setGraphicsEffect(None)
            self.toast_lbl.move(x, y)
        self._toast_timer.start()

    def _stop_toast_anim(self):
        if self._toast_anim is not None:
            try:
                self._toast_anim.stop()
            except RuntimeError:
                pass
            self._toast_anim = None

    def _toast_out(self):
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        from . import motion
        if not motion.enabled():
            self.toast_lbl.hide()
            return
        eff = QGraphicsOpacityEffect(self.toast_lbl)
        self.toast_lbl.setGraphicsEffect(eff)

        def done():
            self._toast_anim = None
            self.toast_lbl.hide()
            self.toast_lbl.setGraphicsEffect(None)
        self._toast_anim = motion.animate(self.toast_lbl, eff.setOpacity, 1.0, 0.0, 150, done)

    def _shortcuts(self):
        def sc(keys, fn, ctx=Qt.ShortcutContext.WindowShortcut):
            s = QShortcut(QKeySequence(keys), self)
            s.setContext(ctx)
            s.activated.connect(fn)
            return s

        self._space = sc("Space", self._space_toggle)
        sc("Ctrl+Right", self.ctl.next)
        sc("Ctrl+Left", self.ctl.prev)
        sc("Ctrl+Up", lambda: self.ctl.set_volume(self.ctl.volume + 5))
        sc("Ctrl+Down", lambda: self.ctl.set_volume(self.ctl.volume - 5))
        sc("Ctrl+F", lambda: (self.search.setFocus(), self.search.selectAll()))
        sc("Alt+Left", self.back)
        sc("Alt+Right", self.forward)
        sc("Ctrl+L", self._show_lyrics_tab)
        sc("Ctrl+Q", self.quit_requested.emit)
        sc("Ctrl+M", self.ctl.toggle_mute)
        sc("F5", self._refresh_all)
        sc("Shift+Right", lambda: self._text_or(lambda w: _move_cursor(w, +1),
                                                lambda: self.ctl.seek(self.ctl.position + 10_000)))
        sc("Shift+Left", lambda: self._text_or(lambda w: _move_cursor(w, -1),
                                               lambda: self.ctl.seek(max(0, self.ctl.position - 10_000))))
        sc("?", lambda: self._text_or(lambda w: w.insert("?") if hasattr(w, "insert") else w.insertPlainText("?"),
                                      self.show_shortcuts))
        sc("F1", self.show_shortcuts)
        sc("Ctrl+Shift+M", self.toggle_mini)
        sc("Esc", lambda: self.now_playing_visible() and self.toggle_now_playing())

    def _text_or(self, in_text, otherwise):
        """Atalhos de uma tecla não podem roubar a digitação: num campo, faz o que o campo faria."""
        from PySide6.QtWidgets import QPlainTextEdit
        w = QApplication.focusWidget()
        if isinstance(w, (QLineEdit, QPlainTextEdit)):
            in_text(w)
        else:
            otherwise()

    def show_shortcuts(self):
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(self, "Atalhos do teclado", SHORTCUTS_HELP)

    # ---- miniplayer
    def toggle_mini(self):
        from .mini_player import MiniPlayer
        if getattr(self, "mini", None) is None:
            self.mini = MiniPlayer(self.ctl, save_pos=lambda p: self._prefs.setValue("mini/pos", p))
            self.mini.expand_requested.connect(self.toggle_mini)
            self.mini.setStyleSheet(accent_qss(theme().current))
            theme().displayed_changed.connect(self.mini._on_theme)
            pos = self._prefs.value("mini/pos")
            if pos is not None:
                self.mini.move(pos)
        if self.mini.isVisible():
            self.mini.hide()
            if self.isMinimized():
                self.showNormal()
            else:
                self.show()
            self.raise_()
            self.activateWindow()
        else:
            from . import motion
            self.mini.setWindowOpacity(0.0 if motion.enabled() else 1.0)
            self.mini.show()
            self.mini.raise_()
            motion.animate(self.mini, self.mini.setWindowOpacity, 0.0, 1.0, 150)
            self.hide()

    # ---- tocando agora
    def _show_lyrics_tab(self):
        if self._panel_before_np is not None and not self.panel.isVisible():
            self._panel_before_np = True  # abriu com a tela aberta: vale também depois dela
        self.panel.show()
        self.bar.b_panel.setChecked(True)
        self.panel.tabs.setCurrentIndex(1)

    def now_playing_visible(self) -> bool:
        np = getattr(self, "now_playing", None)
        return np is not None and self.stack.currentWidget() is np

    def toggle_now_playing(self):
        from .now_playing import NowPlaying
        if getattr(self, "now_playing", None) is None:
            self.now_playing = NowPlaying(self.ctl, self.panel, self)
            self.now_playing.close_requested.connect(self.toggle_now_playing)
            self.now_playing.setStyleSheet(accent_qss(theme().current))
            self.stack.addWidget(self.now_playing)
        if self.now_playing_visible():
            self.stack.setCurrentWidget(self.page)
        else:
            self.stack.setCurrentWidget(self.now_playing)
            from . import motion
            motion.fade_in(self.now_playing, 180)

    def _space_toggle(self):
        if isinstance(QApplication.focusWidget(), QLineEdit):
            w = QApplication.focusWidget()
            w.insert(" ")
            return
        self.ctl.toggle()

    def closeEvent(self, e):
        if self.really_quit:
            e.accept()
            return
        e.ignore()
        self.hide()  # continua tocando na bandeja
