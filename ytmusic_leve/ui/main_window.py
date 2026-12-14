from __future__ import annotations

import json
import logging
from collections import OrderedDict

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu, QPlainTextEdit,
                               QPushButton, QSplitter, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from .. import dispatcher, images
from ..models import best_thumb, item_kind, make_track, subtitle_of, tracks_from
from .account import AccountBox
from .pages import PAGES
from .settings_page import SettingsPage

PAGES["settings"] = SettingsPage
from .player_bar import PlayerBar, tool
from .side_panel import SidePanel
from .theme import AccentRestyler, accent_key, accent_qss, palette_from_pixmap, stale_targets, theme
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

    def paint_under(self, p, widget, rect):
        """Pinta em `p` o trecho do degradê que fica sob `rect` de `widget` (camada da rolagem suave)."""
        from PySide6.QtCore import QRect
        bg = self._background(theme().displayed)
        p.drawPixmap(rect, bg, QRect(widget.mapTo(self, rect.topLeft()), rect.size()))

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
F11 — tela cheia no "Tocando agora"
Esc — sair da tela cheia / fechar "Tocando agora"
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
        self.setWindowTitle("YouTube Music Light")
        self.setWindowIcon(icon("app", 32))
        self.resize(1280, 800)
        self.setMinimumSize(900, 560)
        self.really_quit = False
        self.history: list[tuple] = []
        self.hpos = -1
        self.page = None
        self._meta_cache: OrderedDict[str, dict] = OrderedDict()
        from ..paths import data_dir as _data_dir
        from .page_cache import NavStats, PageCache
        self.page_cache = PageCache(api)                      # páginas visitadas: voltar não recarrega nem mostra loader
        self.nav_stats = NavStats(_data_dir() / "nav-stats.json")  # idas e vindas (só neste computador)
        self._scroll: dict = {}                               # rota -> posição da rolagem ao sair da tela
        self._restore_scroll = False                          # voltando/avançando: devolve a rolagem
        self._prefetching: set = set()                        # páginas sendo pré-carregadas (mouse parado no cartão)
        self.exec_menu = lambda menu, pos: menu.exec(pos)  # substituível nos testes
        self.setting_applier = lambda key, value: True     # o App injeta o real no build()
        self.settings_state = lambda: {}
        self.user_name: str | None = None
        self._panel_before_np: bool | None = None          # visibilidade do painel antes do "Tocando agora"
        self._np_full = False                              # Tocando agora em tela cheia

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
        from .search_popup import SearchPopup
        self.search_popup = SearchPopup(self, self.search)  # sugestões, artistas/álbuns e músicas sob o campo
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
        self._top = top  # engrenagem e conta entram no canto direito (abaixo, depois de criadas)

        # ---- meio: barra lateral | página | painel
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(1)
        side = QWidget()
        side.setObjectName("sidebar")
        side.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        side.setFixedWidth(250)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 18, 12, 14)
        brand = QWidget()  # logo + nome do app no topo da barra lateral
        bl = QHBoxLayout(brand)
        bl.setContentsMargins(8, 0, 8, 14)
        bl.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(icon("app", 34).pixmap(34, 34))
        name = QLabel("YTB Music Light")
        name.setObjectName("brand")
        name.setStyleSheet("font-size:13pt; font-weight:800;")
        name.setToolTip("YouTube Music Light")
        bl.addWidget(logo)
        bl.addWidget(name, 1)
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
        sl.addWidget(self.lib_side, 1)  # a biblioteca vai até o fim da coluna
        b_set = QPushButton(icon("settings", 20), "")
        b_set.setObjectName("topicon")
        b_set.setToolTip("Configurações")
        b_set.setCheckable(True)
        b_set.clicked.connect(lambda: self.navigate("settings"))
        self.nav_buttons["settings"] = b_set
        self.account = AccountBox(self, api)
        self.account.changed.connect(self._on_account_changed)
        self._top.addWidget(b_set)
        self._top.addSpacing(6)
        self._top.addWidget(self.account)
        self.my_playlists: list[tuple[str, str]] = []  # (título, playlistId) das playlists próprias
        self.my_playlist_info: dict[str, tuple[str | None, str]] = {}  # playlistId -> (capa, "123 itens")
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
        from .lyrics_view import LyricsSync
        self.lyrics_sync = LyricsSync(ctl, self._prefs, self)  # relógio da letra (painel, barra e tela cheia)
        self.panel = SidePanel(self, ctl)
        self.panel.lyrics_changed.connect(self.lyrics_sync.set_lyrics)
        ctl.track_changed.connect(lambda _e: QTimer.singleShot(0, self.want_lyrics))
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

        # ---- barra da seleção de faixas (caixinhas nas linhas)
        from .selection_bar import SelectionBar
        self.sel_bar = SelectionBar(self)
        self._sel_list = None
        self.sel_bar.queue.connect(lambda: self._sel_apply(self.add_to_queue))
        self.sel_bar.next_.connect(lambda: self._sel_apply(self.play_next))
        self.sel_bar.clear.connect(self._drop_selection)
        self.sel_bar.all_.connect(self._sel_toggle_all)
        self.sel_bar.remove.connect(self._sel_remove)
        self.sel_bar.save.connect(self._sel_save_menu)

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
        ctl.state_changed.connect(self._update_now_cards)

        self._shortcuts()
        # tema "Capa viva": cor da capa atual -> paleta; folhas pequenas por widget, página com atraso
        self._theme_vid = None
        self._restyler = AccentRestyler(self)
        theme().changed.connect(self._apply_accent)
        theme().about_to_change.connect(self._theme_crossfade)
        theme().on_page_restyle(self._restyle_page)
        ctl.track_changed.connect(self._update_theme_from_cover)
        for w in (self.bar, self.panel, self.split.widget(0)):
            self._set_container_accent(w, theme().current)
        from . import mouse
        mouse.on_input(self._on_user_input)
        # filhos criados depois de uma troca (linhas da biblioteca, letra…) herdam a folha antiga do contêiner:
        # com o usuário parado, uma varredura leve põe a cor certa neles
        self._accent_scan = QTimer(self, interval=2000)
        self._accent_scan.timeout.connect(self._accent_idle_scan)
        self._accent_scan.start()
        self.navigate("home")

    def _theme_crossfade(self):
        """Foto da janela por cima (janela-filha sem foco nem clique) que some em 450 ms a 60 fps."""
        from . import motion
        if not (self.isVisible() and not self.isMinimized() and motion.enabled()):
            return
        np = getattr(self, "now_playing", None)
        if np is not None and getattr(np, "video_showing", False):
            return  # o clipe é desenhado pela GPU: a foto da janela sairia cinza no lugar dele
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

    @staticmethod
    def _set_container_accent(w, pal):
        """Folha inteira no contêiner: só na criação (repolê todos os descendentes)."""
        w.setStyleSheet(accent_qss(pal))
        w.setProperty("_accent", accent_key(pal))

    def _accent_roots(self):
        roots = [self.bar, self.panel, self.split.widget(0)]
        for name in ("now_playing", "mini"):
            w = getattr(self, name, None)
            if w is not None:
                roots.append(w)
        return roots

    def _sync_accent(self, root):
        """Enfileira os widgets de `root` que estão com a cor de outra paleta (aplicados aos poucos)."""
        try:
            self._restyler.enqueue(stale_targets(root, accent_key(theme().current)))
        except RuntimeError:  # já destruído
            pass

    def _restyle_page(self, pal):
        if self.page is not None and _alive(self.page):
            self._sync_accent(self.page)

    def _apply_accent(self, pal):
        for w in self._accent_roots():
            self._sync_accent(w)

    def _accent_idle_scan(self):
        from . import mouse, smooth_scroll
        if mouse.idle_for(include_move=True) < 1.5 or smooth_scroll.any_active() or self._restyler.pending:
            return
        import time
        key = accent_key(theme().current)
        now = time.monotonic()
        for w in self._accent_roots():
            if w.property("_accent") == key and not w.property("_accent_mixed"):
                continue
            w.setProperty("_accent_mixed", True)  # tem filhos com folha própria: a varredura passa a valer sempre
            done = getattr(w, "_accent_scanned", None)
            if done and done[0] == key and now - done[1] < 30:  # já varrido nesta cor: de novo só a cada 30 s
                continue
            w._accent_scanned = (key, now)
            self._sync_accent(w)

    def _on_user_input(self):
        """Roda/clique/tecla durante o crossfade: a foto some na hora (sem "fantasma" sobre a página)."""
        ov = getattr(self, "_xfade", None)
        if ov is not None:
            self._xfade = None
            try:
                ov.close()
                ov.deleteLater()
            except RuntimeError:
                pass

    def _set_palette_when_idle(self, pal, vid, waited=0):
        """Troca de cor espera o usuário parar de rolar/clicar/digitar (até 4 s), para não pesar no meio."""
        if self._theme_vid != vid:
            return
        from . import mouse, smooth_scroll
        if (mouse.idle_for() < 0.7 or smooth_scroll.any_active()) and waited < 4000:
            QTimer.singleShot(200, self, lambda: self._set_palette_when_idle(pal, vid, waited + 200))
            return
        theme().set_palette(pal)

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
            images.loader().load(url, lambda pm: self._theme_vid == vid and self._set_palette_when_idle(
                palette_from_pixmap(pm), vid), owner=self)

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

    def _show(self, route, keep_np=False):
        self._drop_selection()
        kind, args, kw = route
        cls = PAGES.get(kind)
        if cls is None:
            log.warning("rota desconhecida: %s", kind)
            return
        old = self.page
        if old is not None and getattr(old, "route", None) is not None:
            try:
                self._scroll[old.route] = old.verticalScrollBar().value()  # lembra onde estava (voltar devolve)
            except (AttributeError, RuntimeError):
                pass
        self.page = cls(self, *args, **dict(kw))
        self.page.route = route
        self.page._want_scroll = self._scroll.get(route) if self._restore_scroll else None
        self._restore_scroll = False
        self._set_container_accent(self.page, theme().current)
        # ordem importa: a nova vira a atual ANTES de remover a antiga (sem troca "de passagem")
        stay = keep_np and self.now_playing_visible()  # recarga em segundo plano não tira o usuário do Tocando agora
        self.stack.addWidget(self.page)
        if not stay:
            self.stack.setCurrentWidget(self.page)
        if old is not None:
            self._restyler.drop_under(old)
            self.stack.removeWidget(old)
            old.deleteLater()
        for k, b in self.nav_buttons.items():
            b.setChecked(k == kind)
        self.b_back.setEnabled(self.hpos > 0)
        self.b_fwd.setEnabled(self.hpos < len(self.history) - 1)
        self.nav_stats.begin(self.page, False)
        self.page.load()
        if not stay:
            from . import motion
            motion.fade_in(self.page, 220)

    def back(self):
        if self.hpos > 0:
            self.hpos -= 1
            self._restore_scroll = True
            self._show(self.history[self.hpos])

    def forward(self):
        if self.hpos < len(self.history) - 1:
            self.hpos += 1
            self._restore_scroll = True
            self._show(self.history[self.hpos])

    def reload(self):
        if self.hpos >= 0:
            self._show(self.history[self.hpos], keep_np=True)

    def run(self, page, fn, *args, on_ok, on_err=None):
        """Executa fora da UI; descarta o resultado se a página não for mais a atual."""
        return dispatcher.run_async(fn, *args, on_ok=on_ok, on_err=on_err, guard=lambda: page is self.page)

    # ---- tela de abertura
    _splash = None
    _account_settled = False

    def start_splash(self, logged_in: bool):
        """Cobre a janela até a conta ser conferida e o Início estar montado (chamado pelo App na abertura)."""
        from .splash import Splash
        self._splash = Splash(self.centralWidget())
        self._account_settled = not logged_in  # sem login: o Início atual já é o definitivo
        self._splash.set_status("Conferindo sua conta…" if logged_in else "Carregando o Início…")

    def _splash_check(self, page=None, failed=False):
        sp = self._splash
        if sp is None or not _alive(sp):
            self._splash = None
            return
        if not self._account_settled:
            return
        page = page or self.page
        if page is not self.page:
            return
        if failed or not getattr(page, "_building", False):
            self._splash = None
            QTimer.singleShot(0 if failed else 250, sp.finish)  # um instante para as primeiras capas chegarem

    def page_failed(self, page):
        self._splash_check(page, failed=True)

    def after_page_built(self, page):
        if not getattr(page, "_building", False):
            self.nav_stats.done(page)
            want = getattr(page, "_want_scroll", None)
            if want:  # voltou para esta tela: devolve a rolagem de quando saiu
                page._want_scroll = None
                self._restore_scroll_when_tall(page, want)
        if self._splash is not None:
            self._splash_check(page)
        if page is self.page and page.property("_accent") != accent_key(theme().current):
            self._sync_accent(page)  # partes montadas depois de uma troca herdaram a folha antiga da página
        self._highlight_lists()
        self._state_to_lists()
        self._update_now_cards()

    def _restore_scroll_when_tall(self, page, want, tries=20):
        """O conteúdo recém-montado ainda não tem a altura final: espera o layout alcançar a posição pedida."""
        try:
            bar = page.verticalScrollBar()
        except (AttributeError, RuntimeError):
            return
        if bar.maximum() >= want or tries <= 0:
            bar.setValue(want)
            return
        QTimer.singleShot(40, lambda: self._restore_scroll_when_tall(page, want, tries - 1))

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
    CLEAR_HISTORY = "Limpar histórico de buscas"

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

    def forget_search(self, q: str):
        """× de uma busca recente: apaga só ela e redesenha a lista."""
        import json
        h = [x for x in self.search_history() if x.lower() != q.lower()]
        self._prefs.setValue("search/history", json.dumps(h, ensure_ascii=False))
        self.show_search_history()
        if not h:
            self.search_popup.hide()

    def clear_search_history(self):
        self._prefs.setValue("search/history", "[]")
        self.search_popup.hide()
        self.toast("Histórico de buscas apagado.")

    def show_search_history(self):
        h = self.search_history()
        if not h or self.search.text().strip():
            return
        self.search_popup.show_recent(h)

    def search_popup_action(self, kind, data):
        """Linha escolhida na caixa de sugestões."""
        if kind == "search":
            self.search.setText(data)
            self._do_search()
        elif kind == "clear":
            QTimer.singleShot(0, lambda: (self.search.clear(), self.clear_search_history()))
        elif kind == "open":
            q = self.search.text().strip()
            if q:
                self._remember_search(q)
            self.navigate(*data)
        elif kind == "play":
            q = self.search.text().strip()
            if q:
                self._remember_search(q)
            self.play_track(data)

    def _on_search_edited(self, text):
        self._sugg_gen += 1
        self._search_spin.stop()
        if text.strip():
            self._sugg_timer.start()
            if self.search_popup.mode == "recent":
                self.search_popup.hide()  # o histórico não pode ficar aparecendo como se fosse sugestão
        else:
            self._sugg_timer.stop()
            QTimer.singleShot(0, self.show_search_history)

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if obj is self.search:
            t = ev.type()
            if t == QEvent.Type.MouseButtonPress or (
                    t == QEvent.Type.FocusIn
                    and ev.reason() != Qt.FocusReason.ActiveWindowFocusReason):  # não ao voltar do alt-tab
                QTimer.singleShot(0, self._reopen_popup)
            elif t == QEvent.Type.KeyPress:
                pop = self.search_popup
                k = ev.key()
                if k in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                    if not pop.isVisible():
                        self._reopen_popup()
                    pop.move_sel(1 if k == Qt.Key.Key_Down else -1)
                    return True
                if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and pop.activate_selected():
                    return True
            elif t == QEvent.Type.FocusOut and ev.reason() not in (Qt.FocusReason.PopupFocusReason,
                                                                    Qt.FocusReason.ActiveWindowFocusReason):
                QTimer.singleShot(0, lambda: not self.search.hasFocus() and self.search_popup.hide())
        return super().eventFilter(obj, ev)

    def _reopen_popup(self):
        q = self.search.text().strip()
        pop = self.search_popup
        if not q:
            self.show_search_history()
        elif pop.mode == "query" and pop.query == q and pop.items:
            pop._open()
        else:
            self._suggest()

    def _do_search(self):
        q = self.search.text().strip()
        if q:
            self.search_popup.hide()
            self._remember_search(q)
            self.navigate("search", q)

    def _suggest(self):
        """Sugestões de texto e resultados rápidos (artistas, álbuns, músicas) — chegam separados, cada um
        redesenha a caixa; resposta de uma digitação antiga é descartada."""
        q = self.search.text().strip()
        if len(q) < 2:
            return
        self._sugg_gen += 1
        gen = self._sugg_gen
        self._place_search_spinner()
        self._search_spin.start()
        pending = [2]

        def done():
            pending[0] -= 1
            if pending[0] <= 0 and gen == self._sugg_gen:
                self._search_spin.stop()

        def guard():
            if gen != self._sugg_gen or self.search.text().strip() != q:
                if gen == self._sugg_gen:
                    self._search_spin.stop()
                return False
            return True

        def show(**kw):
            done()
            if self.search.hasFocus() or self.search_popup.isVisible():
                self.search_popup.show_query(q, **kw)
        dispatcher.run_async(self.api.suggestions, q, on_ok=lambda items: show(suggestions=list(items or [])),
                             on_err=lambda e: done(), guard=guard)
        dispatcher.run_async(self.api.search, q, on_ok=lambda res: show(results=list(res or [])),
                             on_err=lambda e: done(), guard=guard)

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

    # método da API, argumentos -> o que a página de cada tipo busca (mesma chave que BasePage.fetch usa)
    PAGE_FETCH = {"artist": ("artist", lambda i: (i,)), "album": ("album", lambda i: (i,)),
                  "playlist": ("playlist", lambda i: (i, 200)), "podcast": ("podcast", lambda i: (i,))}

    def prefetch_page(self, kind, _id):
        """Mouse parado num cartão: busca a página em segundo plano e deixa no cache; o clique abre na hora.
        No máximo 2 buscas ao mesmo tempo, e nada se já está no cache."""
        spec = self.PAGE_FETCH.get(kind)
        if spec is None or not _id:
            return
        name, mk = spec
        args = mk(_id)
        key = (name, args)
        if self.page_cache.has(key, name) or key in self._prefetching or len(self._prefetching) >= 2:
            return
        self._prefetching.add(key)
        gens = lambda: (getattr(self.api, "mut_gen", 0), getattr(self.api, "like_gen", 0))  # noqa: E731
        gen_ok = gens()  # o usuário mudou algo no meio: o resultado já nasce velho

        def ok(res):
            self._prefetching.discard(key)
            if res is not None and gen_ok == gens():
                self.page_cache.put(key, name, res)

        dispatcher.run_async(getattr(self.api, name), *args, on_ok=ok, on_err=lambda e: self._prefetching.discard(key))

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
        key = self.recent_key(_id) if kind in ("playlist", "podcast", "artist") else False
        if key:
            self.mark_recent(key)
        now = self.recent_key(_id) if kind in ("playlist", "podcast", "artist", "album") else ""
        if kind == "track":
            t = make_track(item)
            if t:
                self.play_track(t)
        elif kind in ("album", "playlist"):
            label = "Álbum" if kind == "album" else "Playlist"
            self._with_tracks(kind, _id, lambda tr: self.play_list(tr, 0, False, origin=f"{label} · {title}",
                                                                     recent=False, now_key=now, route=(kind, _id)))
        elif kind == "artist":
            rid = item.get("shuffleId") or item.get("radioId")
            if rid:
                self.play_watch(rid, origin=f"Rádio · {title}", recent=False, now_key=now)
            else:
                self.artist_radio(_id, title, now_key=now)
        elif kind == "podcast":
            from .pages import episode_tracks

            def ok(pod):
                eps = episode_tracks(pod, _id)
                if eps:
                    self.play_list(eps, 0, origin=f"Podcast · {(pod or {}).get('title') or title}", recent=False,
                                   now_key=now)
                else:
                    self.toast("Nada para tocar.")
            dispatcher.run_async(self.api.podcast, _id, on_ok=ok, on_err=lambda e: self.toast("Falha ao carregar."))

    def artist_radio(self, browse_id, name, now_key=None):
        """O item do artista nem sempre traz o radioId: busca o artista em segundo plano e toca o rádio.
        (Ação do usuário: toca mesmo que ele troque de página enquanto carrega.)"""
        def ok(a):
            rid = (a or {}).get("radioId") or (a or {}).get("shuffleId")
            if rid:
                self.play_watch(rid, origin=f"Rádio · {name}", now_key=now_key)
            else:
                self.toast("Este artista não tem rádio.")
        dispatcher.run_async(self.api.artist, browse_id, on_ok=ok,
                             on_err=lambda e: self.toast("Não foi possível iniciar o rádio."))

    def play_track(self, track):
        self._set_now_key(None)
        self.ctl.play_radio(track)

    def _page_route(self):
        """(tipo, id) da página aberta, se ela for de uma playlist/álbum/podcast/artista (para "voltar" a ela)."""
        r = getattr(self.page, "route", None)
        if r and r[0] in ("playlist", "album", "podcast", "artist") and r[1]:
            return (r[0], r[1][0])
        return None

    def play_list(self, tracks, index, shuffle=None, origin="Fila", recent=None, now_key=None, route=None):
        """shuffle=None mantém o modo aleatório como está; False (botão Tocar) toca na ordem da lista."""
        self.mark_recent(self._page_recent_key() if recent is None else recent)
        self._set_now_key(now_key if now_key is not None else self._page_now_key())
        self.ctl.play_tracks(list(tracks), index, shuffle, origin=origin, route=route or self._page_route())

    def play_watch(self, playlist_id, radio=False, origin="", recent=None, now_key=None):
        self.mark_recent(self._page_recent_key() if recent is None else recent)
        self._set_now_key(now_key if now_key is not None else self._page_now_key())
        self.ctl.play_watch(playlist_id, radio=radio, origin=origin)

    # ---- card do que está tocando (▶ vira equalizador nele)
    def _page_now_key(self):
        route = getattr(self.page, "route", None)
        if route and route[0] in ("playlist", "podcast", "artist", "album") and route[1]:
            return self.recent_key(route[1][0])
        return ""

    def _set_now_key(self, key):
        self._now_key = key or ""
        self._update_now_cards()

    def restart_app(self):
        """Fecha o app e abre de novo (depois de atualizar pelo git). Um processo à parte espera este sair, por causa
        da instância única."""
        from PySide6.QtCore import QProcess
        from .. import updater
        prog, args = updater.restart_command()
        code = ("import subprocess, time; time.sleep(3); "
                f"subprocess.Popen([{prog!r}] + {args!r}, cwd={str(updater.ROOT)!r}, creationflags=0x00000008)")
        QProcess.startDetached(prog, ["-c", code])
        self.quit_requested.emit()

    def _effective_now_key(self) -> str:
        """Quem está tocando: o que foi marcado ao tocar ou, numa fila restaurada, a página/playlist de origem."""
        key = getattr(self, "_now_key", "")
        if key:
            return key
        panel = getattr(self, "panel", None)
        route = panel._origin_route() if panel is not None else None
        return self.recent_key(route[1]) if route else ""

    def _update_now_cards(self, *_):
        """O que está tocando (playlist/álbum/podcast/artista) aparece como "tocando" em todo lugar que o mostra:
        cards da página, botão grande de Tocar do cabeçalho e linhas da barra lateral."""
        from .widgets import Card, icon
        key = self._effective_now_key()
        state = self.ctl.state if self.ctl.state in ("loading", "playing", "paused") else None
        if hasattr(self, "lib_side"):
            self.lib_side.set_now(key, state)
        page = getattr(self, "page", None)
        if page is None:
            return
        try:
            cards = page.findChildren(Card)
        except RuntimeError:
            return
        for c in cards:
            c.set_now(state if key and c.key == key else None)
        hp = getattr(page, "hd_play", None)
        if hp is not None:
            mine = state if key and key == self._page_now_key() else None
            if hp.property("now") != mine:
                hp.setProperty("now", mine)
                hp.setIcon(icon("pause" if mine == "playing" else "play", 24, "#1A150E"))
                hp.setToolTip({"playing": "Pausar", "paused": "Continuar", "loading": "Carregando…"}.get(mine, "Tocar"))

    # ---- "ouvidos recentemente" (playlists, podcasts e artistas) para a barra lateral
    @staticmethod
    def recent_key(ident) -> str:
        ident = str(ident or "")
        return ident[2:] if ident.startswith("VL") else ident

    def _page_recent_key(self):
        """Tocar a partir da página de uma playlist/podcast/artista conta como "ouvido"."""
        route = getattr(self.page, "route", None)
        if route and route[0] in ("playlist", "podcast", "artist") and route[1]:
            return self.recent_key(route[1][0])
        return None

    def recent_times(self) -> dict:
        if not hasattr(self, "_recent"):
            try:
                self._recent = json.loads(self._prefs.value("library/recent", "{}"))
            except (TypeError, ValueError):
                self._recent = {}
        return self._recent

    def mark_recent(self, key):
        if not key:
            return
        import time
        r = self.recent_times()
        r[key] = time.time()
        if len(r) > 300:  # guarda só os mais recentes
            for k in sorted(r, key=r.get)[:len(r) - 300]:
                r.pop(k, None)
        self._prefs.setValue("library/recent", json.dumps(r))
        self.lib_side.resort()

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

    # ---------------------------------------------------------------- menus (botão direito e ⋮)
    def _menu_for(self, title, sub, thumbs, circle=False):
        from .menus import StyledMenu
        m = StyledMenu(self)
        m.header(title or "", sub or "", best_thumb(thumbs or [], images.px(88)), circle)
        return m

    @staticmethod
    def _extra_icon(label: str):
        """Ícone (e alerta) das ações específicas da página (remover, editar, excluir…)."""
        low = label.lower()
        if low.startswith(("remover", "excluir", "apagar")):
            return "trash", True
        if low.startswith("ignorar"):
            return "close", False
        if low.startswith("editar"):
            return "settings", False
        if low.startswith("tocar"):
            return "play", False
        return None, False

    def ignore_continuing(self, track):
        """Tira o episódio do "Continuar ouvindo" e recarrega o Início sem ele."""
        self.ctl.ignore_episode(track.video_id)
        self.toast("Episódio removido de Continuar ouvindo")
        if getattr(self.page, "route", (None,))[0] == "home":
            self.navigate("home", replace=True)

    def track_menu(self, track, pos, extra=None, queue_ops=True):
        m = self._menu_for(track.title, track.artist_text + (f" · {track.album['name']}" if track.album and
                                                              track.album.get("name") else ""), track.thumbnails)
        for label, fn in extra or []:
            ic, danger = self._extra_icon(label)
            m.act(ic, label, fn, danger=danger)
        if extra:
            m.addSeparator()
        if queue_ops:
            m.act("next", "Tocar em seguida", lambda: self.play_next([track]))
            m.act("queueadd", "Adicionar à fila", lambda: self.add_to_queue([track]))
        m.act("radio", "Iniciar rádio", lambda: self.play_track(track))
        if self.logged_in:
            m.addSeparator()
            liked = track.like == "LIKE"
            m.act("liked" if liked else "like", "Remover curtida" if liked else "Curtir",
                  lambda: self.rate(track, "INDIFFERENT" if liked else "LIKE"))
            self.add_playlist_submenu(m, [track])
            if track.is_episode:
                m.act("save", "Salvar episódio para mais tarde", lambda: self.act(
                    self.api.save_episode, track.video_id, True, ok_msg="Salvo em “Episódios para mais tarde”"))
        m.addSeparator()
        for a in track.artists:
            if a.get("id"):
                kind = "podcast" if a["id"].startswith("MPSP") else "artist"
                m.act("artist", f"Ir para {a['name']}", lambda aid=a["id"], k=kind: self.navigate(k, aid))
        if track.album and track.album.get("id"):
            m.act("library", "Ir para o álbum", lambda: self.navigate("album", track.album["id"]))
        m.act("share", "Copiar link", lambda: self.copy_link(track.url))
        self.exec_menu(m, pos)
        m.deleteLater()

    def item_menu(self, item, pos):
        kind, _id = item_kind(item)
        if kind == "track":
            t = make_track(item)
            if t:
                extra = [("Ignorar em Continuar ouvindo", lambda: self.ignore_continuing(t))]                     if item.get("continuing") else None
                self.track_menu(t, pos, extra=extra)
            return
        if kind not in ("album", "playlist", "artist", "podcast") or not _id:
            return
        title = item.get("title") or item.get("artist") or item.get("name") or ""
        m = self._menu_for(title, subtitle_of(item), item.get("thumbnails"), circle=kind == "artist")
        pid = (item.get("playlistId") or item.get("audioPlaylistId")
               or (_id[2:] if kind == "playlist" and _id.startswith("VL") else _id))
        if kind in ("album", "playlist"):
            m.act("play", "Tocar", lambda: self._with_tracks(kind, _id, lambda tr: self.play_list(
                tr, 0, False, route=(kind, _id))))
            m.act("shuffle", "Aleatório", lambda: self._with_tracks(kind, _id, lambda tr: self.play_list(
                tr, 0, True, route=(kind, _id))))
            m.act("radio", "Iniciar rádio", lambda: self._start_radio(kind, _id, pid, title))
            m.act("next", "Tocar em seguida", lambda: self._with_tracks(kind, _id, self.play_next))
            m.act("queueadd", "Adicionar à fila", lambda: self._with_tracks(kind, _id, self.add_to_queue))
            if self.logged_in:
                m.addSeparator()
                self._library_action(m, kind, _id, pid)
            m.addSeparator()
            art = next((a for a in (item.get("artists") or []) if isinstance(a, dict) and a.get("id")), None)
            if kind == "album" and art:
                k = "podcast" if str(art["id"]).startswith("MPSP") else "artist"
                m.act("artist", f"Ir para {art['name']}", lambda: self.navigate(k, art["id"]))
            m.act("forward", "Abrir", lambda: self.navigate(kind, _id))
            url = (f"https://music.youtube.com/browse/{_id}" if kind == "album"
                   else f"https://music.youtube.com/playlist?list={pid}")
            m.act("share", "Copiar link", lambda: self.copy_link(url))
        elif kind == "artist":
            m.act("play", "Tocar", lambda: self._with_artist(_id, lambda a: a.get("radioId") and self.play_watch(
                a["radioId"], origin=f"Rádio · {a.get('name', '')}")))
            m.act("shuffle", "Aleatório", lambda: self._with_artist(_id, lambda a: a.get("shuffleId") and self.play_watch(
                a["shuffleId"], origin=f"Aleatório · {a.get('name', '')}")))
            m.act("radio", "Iniciar rádio", lambda: self._with_artist(_id, lambda a: a.get("radioId") and self.play_watch(
                a["radioId"], origin=f"Rádio · {a.get('name', '')}")))
            if self.logged_in:
                m.addSeparator()
                self._library_action(m, "artist", _id, _id)
            m.addSeparator()
            m.act("forward", "Abrir", lambda: self.navigate("artist", _id))
            m.act("share", "Copiar link", lambda: self.copy_link(f"https://music.youtube.com/channel/{_id}"))
        else:  # podcast
            m.act("forward", "Abrir", lambda: self.navigate("podcast", _id))
            if self.logged_in:
                m.addSeparator()
                self._library_action(m, "podcast", _id, _id[4:] if _id.startswith("MPSP") else _id)
            m.addSeparator()
            m.act("share", "Copiar link", lambda: self.copy_link(
                f"https://music.youtube.com/playlist?list={_id[4:] if _id.startswith('MPSP') else _id}"))
        self.exec_menu(m, pos)
        m.deleteLater()

    def _start_radio(self, kind, _id, pid, title):
        """Rádio a partir de um álbum/playlist: a 1ª faixa vira a semente."""
        self._with_tracks(kind, _id, lambda tr: self.play_track(tr[0]) if tr else None)

    def _with_artist(self, _id, cb):
        """Dados do artista (do cache das páginas, ou buscados agora) e então cb(dados)."""
        data = self.page_cache.get(("artist", (_id,)), "artist")
        if data is not None:
            return cb(data)

        def ok(res):
            self.page_cache.put(("artist", (_id,)), "artist", res)
            cb(res or {})
        dispatcher.run_async(self.api.artist, _id, on_ok=ok, on_err=lambda e: self.toast("Falha ao carregar."))

    def _library_action(self, m, kind, _id, pid):
        """"Salvar na biblioteca" / "Remover da biblioteca" (artista: Inscrever-se / Cancelar inscrição). O estado
        real chega depois (rede): a ação já aparece e o texto se ajusta quando a resposta vem."""
        names = {"artist": ("Inscrever-se", "Cancelar inscrição", "Inscrito em {}", "Inscrição cancelada"),
                 "podcast": ("Salvar na biblioteca", "Remover da biblioteca", "Salvo na biblioteca",
                             "Removido da biblioteca")}
        off, on_, msg_on, msg_off = names.get(kind, ("Salvar na biblioteca", "Remover da biblioteca",
                                                      "Salvo na biblioteca", "Removido da biblioteca"))
        state = {"on": False, "name": ""}
        act = m.act("save", off, None)

        def show(on):
            state["on"] = bool(on)
            act.setText(on_ if on else off)
            act.setIcon(icon("saved" if on else "save", 18, "#F6EFE3"))

        def toggle():
            on = not state["on"]
            show(on)
            if kind == "artist":
                setter = lambda: self.api.subscribe(_id, on)  # noqa: E731
                section = "artists"
            else:
                setter = lambda: self.api.rate_playlist(pid, "LIKE" if on else "INDIFFERENT")  # noqa: E731
                section = "podcasts" if kind == "podcast" else "playlists"

            def done(_r):
                self.library_changed(section)
                self.toast((msg_on.format(state["name"]) if on else msg_off))

            def fail(e):
                show(not on)
                self.handle_error(e)
            dispatcher.run_async(setter, on_ok=done, on_err=fail)
        act.triggered.connect(lambda _c=False: toggle())

        def learned(res):
            if kind == "artist":
                state["name"] = (res or {}).get("name", "")
                show((res or {}).get("subscribed"))
            else:
                show(res)
        if kind == "artist":
            self._with_artist(_id, lambda a: learned(a))
        elif kind == "podcast":
            dispatcher.run_async(lambda: any(p.get("browseId") == _id for p in self.api.library_podcasts() or []),
                                 on_ok=learned, on_err=lambda e: None)
        else:
            dispatcher.run_async(self.api.in_library, kind, _id, on_ok=learned, on_err=lambda e: None)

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
        self.page_cache.clear()  # outra conta (ou saiu): nada guardado vale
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
        if self._splash is not None and not self._account_settled:
            self._account_settled = True  # o Início recarregado abaixo é o definitivo (antes: resposta em cache
            if _alive(self._splash):      # chegaria antes da marca e a tela esperaria o limite)
                self._splash.set_status("Carregando o Início…")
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

    def toggle_button(self, label_off, label_on, state, setter, on_done=None, icons=None):
        """Botão de liga/desliga (inscrever, salvar): atualiza na hora e desfaz se a ação falhar.
        on_done(on) roda na UI depois do sucesso (ex.: recarregar a barra lateral)."""
        b = QPushButton()
        b.setCheckable(True)
        b.setChecked(state)

        def show(on):
            if icons:  # ícone (cheio quando ligado) + nome no tooltip
                from .style import ACCENT, MUTED
                from .widgets import icon
                b.setIcon(icon(icons[1] if on else icons[0], 18, ACCENT if on else MUTED))
                tip = (label_on if on else label_off).replace(" ✓", "")
                b.setToolTip(tip)
                b.setAccessibleName(tip)
            else:
                b.setText(label_on if on else label_off)
        if icons:
            b.setObjectName("hdmini")
            b.setProperty("icon_toggle", True)
            from PySide6.QtCore import QSize
            b.setIconSize(QSize(18, 18))
        show(state)

        def clicked(on):
            show(on)
            busy(b, True)

            def done(_):
                busy(b, False)
                if on_done:
                    on_done(on)

            def fail(e):
                busy(b, False)
                b.setChecked(not on)
                show(not on)
                self.handle_error(e)
            dispatcher.run_async(setter, on, on_ok=done, on_err=fail, guard=lambda: _alive(b))
        b.clicked.connect(clicked)
        b.set_state = lambda on: (b.setChecked(on), show(on))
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
            self.my_playlist_info = {p["playlistId"]: (best_thumb(p.get("thumbnails") or [], images.px(80)),
                                                       self._count_text(p)) for p in items or []
                                     if p.get("playlistId")}
            self.lib_side.set_playlists(items)
            panel = getattr(self, "panel", None)
            if panel is not None:
                panel.on_queue()  # o "Tocando de <playlist>" de uma fila antiga vira link agora que as playlists chegaram
            self._update_now_cards()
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
        self.page_cache.clear()  # F5 é "buscar de novo": sem cache
        self.reload()
        for kind in ("playlists", "podcasts", "artists"):
            self.library_changed(kind)

    def artist_target(self, track):
        """(tipo, id) para "Ir para o artista": o 1º artista com id (MPSP… é podcast). None se não houver."""
        for a in (track.artists if track else None) or []:
            if a.get("id"):
                return ("podcast" if a["id"].startswith("MPSP") else "artist"), a["id"]
        return None

    @staticmethod
    def _count_text(p) -> str:
        n = p.get("count")
        return f"{n} itens" if n else (p.get("author") if isinstance(p.get("author"), str) else "") or ""

    # ---- seleção em lote (caixinhas nas linhas da lista de faixas)
    def selection_changed(self, tl):
        """Uma lista mudou a seleção: mostra/some a barra de ações. Só uma lista tem seleção por vez."""
        n = len(tl.model_.selected)
        if n:
            old = self._sel_list
            if old is not None and old is not tl:
                try:
                    old.clear_selection()
                except RuntimeError:
                    pass
            self._sel_list = tl
            self.sel_bar.set_count(n, self.logged_in, tl.all_selected(), self._sel_can_remove(tl))
            self._place_sel_bar()
            self.sel_bar.show()
            self.sel_bar.raise_()
        elif self._sel_list is tl:
            self._sel_list = None
            self.sel_bar.hide()

    def _drop_selection(self):
        tl, self._sel_list = self._sel_list, None
        self.sel_bar.hide()
        if tl is not None:
            try:
                tl.clear_selection()
            except RuntimeError:  # a página já foi fechada
                pass

    def _place_sel_bar(self):
        self.sel_bar.adjustSize()
        self.sel_bar.move((self.width() - self.sel_bar.width()) // 2, self.height() - self.bar.height() - 24
                          - self.sel_bar.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.sel_bar.isVisible():
            self._place_sel_bar()

    def _sel_can_remove(self, tl) -> bool:
        """Remover da playlist: só na página de uma playlist sua (ou "Episódios para mais tarde") e se todas as
        faixas marcadas têm o id da posição na playlist (setVideoId)."""
        page = self.page
        if not self.logged_in or page is None or tl not in getattr(page, "track_lists", []):
            return False
        if not (getattr(page, "owned", False) or getattr(page, "raw_id", "") == "SE") or not getattr(page, "raw_id", ""):
            return False
        picked = tl.selected_tracks()
        return bool(picked) and all(t.set_video_id for t in picked)

    def _sel_toggle_all(self):
        if self._sel_list is not None:
            self._sel_list.toggle_all()

    def _select_all_shortcut(self):
        """Ctrl+A: marca todas as faixas da lista principal da página (nos campos de texto, seleciona o texto)."""
        w = QApplication.focusWidget()
        if isinstance(w, (QLineEdit, QPlainTextEdit)):
            w.selectAll()
            return
        lists = [tl for tl in getattr(self.page, "track_lists", []) if getattr(tl, "selectable", False)
                 and tl.model_.rowCount()]
        pick = next((tl for tl in lists if tl.isVisible()), lists[0] if lists else None)  # a que está na tela
        if pick is not None:
            pick.select_all()

    def _sel_remove(self):
        tl = self._sel_list
        tracks = self._sel_tracks()
        if tl is None or not tracks or not self._sel_can_remove(tl):
            return
        from .dialogs import confirm
        n = len(tracks)
        if not confirm(self, "Remover da playlist", f"Remover {n} faixa{'s' if n != 1 else ''} desta playlist?",
                       "Remover", danger=True):
            return
        self.remove_tracks_from_playlist(self.page.raw_id, tl, tracks)

    def _sel_tracks(self):
        tl = self._sel_list
        try:
            return tl.selected_tracks() if tl is not None else []
        except RuntimeError:
            return []

    def _sel_apply(self, fn):
        tracks = self._sel_tracks()
        if tracks:
            fn(tracks)
        self._drop_selection()

    def _sel_save_menu(self, pos):
        from .menus import StyledMenu
        tracks = self._sel_tracks()
        if not tracks:
            return
        m = StyledMenu(self)
        self.fill_playlist_rows(m, tracks, done=lambda: self._drop_selection())
        self.exec_menu(m, pos - QPoint(0, m.sizeHint().height()))
        m.deleteLater()

    def add_playlist_submenu(self, menu, tracks):
        """"Salvar na playlist": cada playlist com a sua capa e o número de itens (como no YouTube Music)."""
        sub = menu.sub("save", "Salvar na playlist") if hasattr(menu, "sub") else menu.addMenu("Salvar na playlist")
        self.fill_playlist_rows(sub, tracks)

    def fill_playlist_rows(self, sub, tracks, done=None):
        """Linhas "Nova playlist" + suas playlists (com capa) em `sub`. `done()` roda depois de salvar."""
        ids = [t.video_id for t in tracks]
        many = len(ids) > 1
        new = lambda: (self.create_playlist_dialog(ids), done() if done else None)  # noqa: E731
        if hasattr(sub, "row"):
            sub.row("Nova playlist", "Criar e salvar aqui", None, new, text="+ Nova playlist…", plus=True)
        else:
            sub.addAction("+ Nova playlist…", new)
        if self.my_playlists:
            sub.addSeparator()
        for title, pid in self.my_playlists[:15]:
            def add(pid=pid, title=title):
                self.act(self.api.add_to_playlist, pid, ids,
                         ok_msg=f"{len(ids)} faixas adicionadas a “{title}”" if many else f"Adicionada a “{title}”",
                         on_done=(lambda _r: done()) if done else None)
            if hasattr(sub, "row"):
                thumb, info = self.my_playlist_info.get(pid, (None, ""))
                sub.row(title, info, thumb, add)
            else:
                sub.addAction(title, add)

    def rate(self, track, rating):
        old = track.like
        twin = getattr(track, "twin", None)  # clipe do modo Vídeo: a avaliação vale para a música (a da biblioteca)
        track.like = rating
        if twin is not None:
            twin.like = rating
        self.like_changed.emit(track)

        def fail(e):
            track.like = old
            if twin is not None:
                twin.like = old
            self.like_changed.emit(track)
            self.handle_error(e)
        msg = {"LIKE": "Adicionada às curtidas", "INDIFFERENT": "Avaliação removida", "DISLIKE": "Não gostei"}[rating]
        dispatcher.run_async(self.api.rate_song, (twin or track).video_id, rating,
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

    def edit_playlist_dialog(self, pid, title, desc, privacy, cover_url=None):
        from .dialogs import PlaylistDialog
        dlg = PlaylistDialog(self, "Editar playlist", title, desc, privacy, cover=True, cover_url=cover_url)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        t, d, p = dlg.values()

        def refresh(_=None):
            self.refresh_my_playlists()
            QTimer.singleShot(1500, self.reload)  # o YouTube demora a refletir

        def cover(_=None):
            if dlg.cover_bytes:
                self.act(self.api.set_playlist_cover, pid, dlg.cover_bytes, ok_msg="Foto da playlist atualizada",
                         on_done=refresh)
            elif dlg.cover_reset:
                self.act(self.api.remove_playlist_cover, pid, ok_msg="Capa automática restaurada", on_done=refresh)
            else:
                refresh()
        self.act(self.api.edit_playlist, pid, t, d, p, ok_msg="Playlist atualizada", on_done=cover)

    def delete_playlist(self, pid, title):
        from .dialogs import confirm
        if not confirm(self, "Excluir playlist", f"Excluir a playlist “{title}”? Isso não pode ser desfeito.",
                       "Excluir", danger=True):
            return
        self.act(self.api.delete_playlist, pid, ok_msg="Playlist excluída",
                 on_done=lambda _: (self.refresh_my_playlists(), self.navigate("library", tab="playlists",
                                                                              replace=True)))

    def remove_from_playlist(self, pid, tl, row):
        self.remove_tracks_from_playlist(pid, tl, [tl.tracks[row]])

    def remove_tracks_from_playlist(self, pid, tl, tracks):
        """Tira da playlist uma ou várias faixas (uma só chamada ao YouTube) e atualiza a lista na tela."""
        items = [{"videoId": t.video_id, "setVideoId": t.set_video_id} for t in tracks]
        gone = {id(t) for t in tracks}

        def done(_):
            self._drop_selection()
            if not _alive(tl):
                return
            bar = getattr(tl, "filter_bar", None)
            if bar is not None:
                for t in tracks:
                    bar.remove(t)  # tira da lista-mestre (não volta ao limpar o filtro)
            else:
                tl.set_tracks([x for x in tl.tracks if id(x) not in gone])
        n = len(items)
        self.act(self.api.remove_from_playlist, pid, items,
                 ok_msg="Removida da playlist" if n == 1 else f"{n} faixas removidas da playlist", on_done=done)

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
        if self._np_full and (np is None or self.stack.currentWidget() is not np):
            self.set_np_fullscreen(False)  # saiu da tela por outro caminho (navegação): devolve o resto da janela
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
        sc("Ctrl+A", self._select_all_shortcut)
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
        sc("Esc", self._escape)
        sc("F11", lambda: self.now_playing_visible() and self.set_np_fullscreen(not self._np_full))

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
            self._set_container_accent(self.mini, theme().current)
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
    def lyrics_wanted(self) -> bool:
        """Alguém mostra a letra fora do painel (linha na barra, faixa na tela cheia)?"""
        if self.bar.lyrics_on():
            return True
        np = getattr(self, "now_playing", None)
        return bool(np is not None and np.fullscreen and np.fs.lyrics_on())

    def want_lyrics(self):
        """Carrega a letra da faixa atual mesmo com o painel fechado, se a barra ou a tela cheia mostram a letra."""
        if self.ctl.current is not None and self.lyrics_wanted():
            self.panel.ensure_lyrics()

    def _show_lyrics_tab(self):
        if self._panel_before_np is not None and not self.panel.isVisible():
            self._panel_before_np = True  # abriu com a tela aberta: vale também depois dela
        self.panel.show()
        self.bar.b_panel.setChecked(True)
        self.panel.tabs.setCurrentIndex(1)

    def now_playing_visible(self) -> bool:
        np = getattr(self, "now_playing", None)
        return np is not None and self.stack.currentWidget() is np

    def changeEvent(self, e):
        super().changeEvent(e)
        if (e.type() == QEvent.Type.WindowStateChange and self._np_full and not self.isFullScreen()
                and not self.isMinimized()):
            # o Windows/Qt desfez a tela cheia sozinho (monitor que dormiu ou mudou, outro app em primeiro plano):
            # só o usuário sai dela (Esc, botão ou F11) — reabre
            log.warning("tela cheia desfeita pelo sistema (estado=%s, tela=%s); reabrindo", self.windowState(),
                        self.screen().name() if self.screen() else "?")
            QTimer.singleShot(0, lambda: self._np_full and not self.isFullScreen() and self.showFullScreen())

    def _escape(self):
        if self.search_popup.isVisible():
            self.search_popup.hide()  # Esc fecha primeiro a caixa de sugestões
        elif self._sel_list is not None:
            self._drop_selection()  # depois, desmarca as faixas selecionadas
        elif self._np_full:
            self.set_np_fullscreen(False)  # Esc sai primeiro da tela cheia; outro Esc volta da tela
        elif self.now_playing_visible():
            self.toggle_now_playing()

    def set_np_fullscreen(self, on: bool):
        """Tela cheia do Tocando agora: some barra lateral, topo e barra de baixo; a janela vai a tela cheia."""
        if not on and self._np_full:
            import traceback
            log.info("tela cheia encerrada por: %s", " < ".join(f.name for f in traceback.extract_stack()[-6:-1][::-1]))
        if on == self._np_full or (on and not self.now_playing_visible()):
            return
        self._np_full = on
        chrome = [self.bar, self.split.widget(0)]
        for i in range(self._top.count()):
            w = self._top.itemAt(i).widget()
            if w is not None:
                chrome.append(w)
        if on:
            self._fs_was = (self.isMaximized(), [(w, w.isVisible()) for w in chrome])
            for w in chrome:
                w.hide()
            self._top.setContentsMargins(0, 0, 0, 0)
            self.showFullScreen()
            QTimer.singleShot(0, self.want_lyrics)  # faixa de letra da tela cheia
        else:
            was_max, vis = getattr(self, "_fs_was", (False, []))
            for w, v in vis:
                w.setVisible(v)
            self._top.setContentsMargins(24, 10, 24, 4)
            self.showMaximized() if was_max else self.showNormal()
        self.now_playing.set_fullscreen(on)

    def toggle_now_playing(self):
        from .now_playing import NowPlaying
        if getattr(self, "now_playing", None) is None:
            self.now_playing = NowPlaying(self.ctl, self.panel, self)
            self.now_playing.close_requested.connect(self.toggle_now_playing)
            self.now_playing.fullscreen_requested.connect(self.set_np_fullscreen)
            self._set_container_accent(self.now_playing, theme().current)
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
