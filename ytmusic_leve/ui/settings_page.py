"""Configurações como página, com menu lateral (Áudio, Reprodução, Sistema, Conta, Sobre).

As mudanças valem na hora: cada controle chama ctx.apply_setting(chave, valor), que devolve False se
falhar (o controle volta ao estado anterior).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QSlider, QStackedWidget, QVBoxLayout,
                               QWidget)

from .controls import SegmentedControl, ToggleSwitch
from .pages import BasePage

SECTIONS = ["Áudio", "Reprodução", "Sistema", "Conta", "Sobre"]
QUALITY = [("high", "Alta"), ("normal", "Normal"), ("low", "Baixa")]


def row(title: str, desc: str, control: QWidget) -> QWidget:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(4, 12, 4, 12)
    col = QVBoxLayout()
    col.setSpacing(2)
    t = QLabel(title)
    t.setStyleSheet("font-weight:700")
    d = QLabel(desc)
    d.setObjectName("muted")
    d.setWordWrap(True)
    col.addWidget(t)
    col.addWidget(d)
    h.addLayout(col, 1)
    h.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
    return w


def box(*rows: QWidget) -> QFrame:
    f = QFrame()
    f.setObjectName("box")
    v = QVBoxLayout(f)
    v.setContentsMargins(16, 4, 16, 4)
    for r in rows:
        v.addWidget(r)
    return f


class SettingsPage(BasePage):
    def __init__(self, ctx, section="Áudio"):
        super().__init__(ctx)
        self.section = section if section in SECTIONS else "Áudio"
        self.controls: dict[str, QWidget] = {}

    def load(self):
        self.status.hide()
        self.h1("Configurações")
        body = QHBoxLayout()
        body.setSpacing(26)
        nav = QVBoxLayout()
        nav.setSpacing(2)
        self.nav: dict[str, QPushButton] = {}
        for name in SECTIONS:
            b = QPushButton(name)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, n=name: self.show_section(n))
            nav.addWidget(b)
            self.nav[name] = b
        nav.addStretch(1)
        nw = QWidget()
        nw.setLayout(nav)
        nw.setFixedWidth(180)
        body.addWidget(nw)
        self.pages = QStackedWidget()
        st = self.ctx.settings_state() if hasattr(self.ctx, "settings_state") else {}
        self._build(st)
        body.addWidget(self.pages, 1)
        self.lay.addLayout(body)
        self.show_section(self.section)

    # ---------------------------------------------------------------- seções
    def _section(self, name, content):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        h = QLabel(name)
        h.setStyleSheet("font-size:16pt; font-weight:800;")
        v.addWidget(h)
        v.addWidget(content)
        v.addStretch(1)
        self.pages.addWidget(w)
        self._index[name] = self.pages.count() - 1

    def _build(self, st):
        self._index = {}
        q = SegmentedControl(QUALITY, st.get("quality", "high"))
        q.changed.connect(lambda k: self._apply("quality", k, lambda: q.set_current(self._last.get("quality", "high"))))
        norm = ToggleSwitch(bool(st.get("normalize", True)))
        norm.toggled.connect(lambda on: self._apply("normalize", on, lambda: self._revert(norm, on)))
        self.controls.update(quality=q, normalize=norm)
        self._section("Áudio", box(row("Qualidade", "Alta usa ~130 kbps; Baixa economiza dados.", q),
                                   row("Normalizar volume", "Abaixa faixas mais altas que o padrão, sem distorcer.", norm)))

        from .widgets import JumpSlider
        cf = JumpSlider(Qt.Orientation.Horizontal)
        cf.setRange(0, 12)
        cf.setValue(int(st.get("crossfade", 0)))
        cf.setFixedWidth(160)
        lbl = QLabel()
        lbl.setFixedWidth(70)
        lbl.setStyleSheet("font-weight:700")

        def show_cf(v):
            lbl.setText("Desligado" if v == 0 else f"{v} s")
        show_cf(cf.value())
        cf.valueChanged.connect(show_cf)
        # aplica ao soltar; por teclado/roda, com debounce
        self._cf_timer = QTimer(self, singleShot=True, interval=400)
        self._cf_timer.timeout.connect(lambda: self._apply("crossfade", cf.value(), None))
        cf.valueChanged.connect(lambda _v: None if cf.isSliderDown() else self._cf_timer.start())
        cf.sliderReleased.connect(lambda: (self._cf_timer.stop(), self._apply("crossfade", cf.value(), None)))
        cfw = QWidget()
        ch = QHBoxLayout(cfw)
        ch.setContentsMargins(0, 0, 0, 0)
        ch.addWidget(cf)
        ch.addWidget(lbl)
        self.controls["crossfade"] = cf
        self._section("Reprodução", box(row("Crossfade", "Mistura o fim de uma música com o começo da próxima.", cfw)))

        notify = ToggleSwitch(bool(st.get("notify", False)))
        notify.toggled.connect(lambda on: self._apply("notify", on, lambda: self._revert(notify, on)))
        start = ToggleSwitch(st.get("startup", "off") in ("on", "stale"))
        start.toggled.connect(lambda on: self._apply("startup", on, lambda: self._revert(start, on)))
        anim = SegmentedControl([("on", "Ligadas"), ("auto", "Seguir o Windows"), ("off", "Desligadas")],
                                st.get("motion", "on"))
        anim.changed.connect(lambda k: self._apply("motion", k, lambda: anim.set_current(self._last.get("motion", "on"))))
        self.controls.update(notify=notify, startup=start, motion=anim)
        desc = "Abre minimizado na bandeja ao ligar o computador."
        if st.get("startup") == "stale":
            desc += " O atalho atual aponta para outra pasta e será corrigido."
        self._section("Sistema", box(row("Avisar troca de música", "Mostra uma notificação quando a janela não está em foco.", notify),
                                     row("Iniciar com o Windows", desc, start),
                                     row("Animações", "“Seguir o Windows” respeita “Mostrar animações”. Indicadores de "
                                         "carregamento continuam visíveis (parados) com as animações desligadas.", anim)))

        acc = QWidget()
        ah = QHBoxLayout(acc)
        ah.setContentsMargins(4, 12, 4, 12)
        name = self.ctx.user_name if getattr(self.ctx, "user_name", None) else None
        av = QLabel((name or "?")[:1].upper())
        av.setFixedSize(40, 40)
        av.setAlignment(Qt.AlignmentFlag.AlignCenter)
        av.setObjectName("avatar")
        info = QLabel(name or "Sem login")
        info.setStyleSheet("font-weight:700")
        ah.addWidget(av)
        ah.addWidget(info, 1)
        logged = bool(getattr(self.ctx, "logged_in", False))
        b = QPushButton("Sair da conta" if logged else "Entrar")
        b.setObjectName("ghost" if logged else "primary")
        b.clicked.connect(lambda: self.ctx.account.logout() if logged else self.ctx.account.show_login())
        ah.addWidget(b)
        self._section("Conta", box(acc))

        about = QLabel(self._about_text())
        about.setObjectName("muted")
        about.setWordWrap(True)
        about.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        from .. import updater
        if updater.available():  # cópia do código com git (não no .exe): atualizar pelo git, em qualquer computador
            self._section("Sobre", box(self._updates_row(), about))
        else:
            self._section("Sobre", box(about))
        self._last = dict(st)

    def _updates_row(self) -> QWidget:
        """Atualizar pelo git: Verificar → (se há novidades e nada a perder) Atualizar e reiniciar."""
        from .. import dispatcher, updater
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(4, 12, 4, 12)
        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel("Atualizações")
        t.setStyleSheet("font-weight:700")
        info = QLabel("Usa o app em mais de um computador? Puxe aqui o que foi enviado ao git pelo outro.")
        info.setObjectName("muted")
        info.setWordWrap(True)
        col.addWidget(t)
        col.addWidget(info)
        h.addLayout(col, 1)
        btn = QPushButton("Verificar")
        btn.setObjectName("ghost")
        h.addWidget(btn)
        self.upd_info, self.upd_btn = info, btn
        mode = {"v": "check"}

        def alive():
            from shiboken6 import isValid
            return isValid(w)  # a página pode ter sido fechada enquanto o git respondia

        def busy(text):
            info.setText(text)
            btn.setEnabled(False)

        def show_status(st):
            btn.setEnabled(True)
            mode["v"] = "check"
            btn.setText("Verificar de novo")
            if not st.ok:
                info.setText(st.error)
            elif st.ahead and st.behind:
                info.setText(f"Os dois lados mudaram ({st.ahead} aqui, {st.behind} no git). Resolva pelo terminal: "
                             "git pull --rebase.")
            elif st.behind and st.dirty:
                info.setText(f"Há {st.behind} novidade(s), mas existem alterações aqui ainda não salvas no git "
                             f"({', '.join(st.dirty[:3])}{'…' if len(st.dirty) > 3 else ''}). Salve (commit) antes de atualizar.")
            elif st.behind:
                info.setText(f"Há {st.behind} novidade(s) no git.")
                mode["v"] = "update"
                btn.setText("Atualizar e reiniciar")
            else:
                info.setText("Você está na versão mais recente." + (
                    f" Há {st.ahead} alteração(ões) aqui ainda não enviada(s) (git push)." if st.ahead else ""))

        def show_result(res):
            if res.ok and res.updated:
                info.setText("Atualizado! Reiniciando o app…")
                QTimer.singleShot(1200, self.ctx.restart_app)
                return
            btn.setEnabled(True)
            btn.setText("Verificar de novo")
            mode["v"] = "check"
            info.setText(res.message)

        def failed(e):
            btn.setEnabled(True)
            info.setText("Não foi possível consultar o git.")

        def click():
            if mode["v"] == "update":
                busy("Atualizando…")
                dispatcher.run_async(updater.update, on_ok=show_result, on_err=failed, guard=alive)
            else:
                busy("Consultando o git…")
                dispatcher.run_async(updater.status, on_ok=show_status, on_err=failed, guard=alive)
        btn.clicked.connect(click)
        return w

    @staticmethod
    def _about_text():
        try:
            import yt_dlp
            ytv = yt_dlp.version.__version__
        except Exception:  # noqa: BLE001
            ytv = "?"
        try:
            from importlib.metadata import version
            yma = version("ytmusicapi")
        except Exception:  # noqa: BLE001
            yma = "?"
        return (f"YouTube Music Light\nyt-dlp {ytv} · ytmusicapi {yma}\n\n"
                "Se o áudio parar de funcionar depois de uma mudança do YouTube, atualize os componentes:\n"
                "pip install -U yt-dlp yt-dlp-ejs ytmusicapi")

    def show_section(self, name):
        from . import motion
        changed = self.pages.currentIndex() != self._index[name]
        self.section = name
        for n, b in self.nav.items():
            b.setChecked(n == name)
        self.pages.setCurrentIndex(self._index[name])
        if changed and self.isVisible():
            motion.fade_in(self.pages.currentWidget(), 150)

    # ---------------------------------------------------------------- aplicar
    def _apply(self, key, value, revert):
        ok = self.ctx.apply_setting(key, value)
        if ok:
            self._last[key] = value
        elif revert:
            revert()
        return ok

    @staticmethod
    def _revert(sw, on):
        sw.blockSignals(True)
        sw.setChecked(not on)
        sw.blockSignals(False)
        sw.update()
