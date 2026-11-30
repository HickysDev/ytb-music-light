"""Leveza: montagem progressiva das páginas e capas decodificadas fora da thread da UI."""
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, Signal
from PySide6.QtGui import QColor, QImage

from tests.ui.test_ui import win  # noqa: F401
from ytmusic_leve import dispatcher


# ---------------------------------------------------------------- montagem progressiva
class _Ctx:
    def __init__(self):
        self.built = 0

    def after_page_built(self, page):
        self.built += 1


def _page():
    from ytmusic_leve.ui.pages import BasePage
    return BasePage(_Ctx())


def test_progressive_builds_everything_in_order(qtbot):
    d = dispatcher.init()
    old, d.sync = d.sync, False
    try:
        p = _page()
        qtbot.addWidget(p)
        done, order = [], []
        p.progressive([lambda i=i: order.append(i) for i in range(5)], done=lambda: done.append(1))
        assert order == [0]                                   # o 1º na hora…
        qtbot.waitUntil(lambda: done == [1], timeout=2000)    # …o resto aos poucos, na ordem
        assert order == [0, 1, 2, 3, 4] and p.ctx.built == 1  # reaplica estado ao terminar
    finally:
        d.sync = old


def test_progressive_stops_when_page_dies(qtbot):
    d = dispatcher.init()
    old, d.sync = d.sync, False
    try:
        p = _page()
        order = []
        p.progressive([lambda i=i: order.append(i) for i in range(5)])
        import shiboken6
        shiboken6.delete(p)                                   # navegou para outra página (destruída já)
        qtbot.wait(100)
        assert order == [0]
    finally:
        d.sync = old


def test_progressive_is_synchronous_in_tests(qtbot, sync_dispatch):
    p = _page()
    qtbot.addWidget(p)
    order = []
    p.progressive([lambda i=i: order.append(i) for i in range(3)], done=lambda: order.append("fim"))
    assert order == [0, 1, 2, "fim"]


def test_explore_charts_come_after_main_sections(win, qtbot):
    from PySide6.QtWidgets import QLabel
    d = dispatcher.init()
    d.sync = False
    try:
        win.navigate("explore")
        qtbot.waitUntil(lambda: any("Paradas" in lb.text() for lb in win.page.findChildren(QLabel)), timeout=5000)
        qtbot.wait(100)
        titles = [lb.text() for lb in win.page.findChildren(QLabel) if lb.objectName() == "h2"]
        first_chart = next(i for i, t in enumerate(titles) if t.startswith("Paradas"))
        assert all(not t.startswith("Paradas") for t in titles[:first_chart])
        assert not any(t.startswith("Paradas") is False and i > first_chart for i, t in enumerate(titles)
                       if t in ("Novos álbuns e singles", "Em alta", "Novos videoclipes"))
    finally:
        d.sync = True


# ---------------------------------------------------------------- capas decodificadas em thread
def _png(w=600, h=600):
    img = QImage(w, h, QImage.Format.Format_RGB32)
    img.fill(QColor("red"))
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba.data())


class _Reply(QObject):
    finished = Signal()

    def __init__(self, data, ok=True):
        super().__init__()
        self._data, self._ok = data, ok

    def error(self):
        from PySide6.QtNetwork import QNetworkReply
        return QNetworkReply.NetworkError.NoError if self._ok else QNetworkReply.NetworkError.HostNotFoundError

    def readAll(self):
        return QByteArray(self._data)


class _Nam:
    def __init__(self):
        self.gets = []

    def get(self, req):
        r = _Reply(b"")
        self.gets.append((req.url().toString(), r))
        return r


def _loader():
    from ytmusic_leve.images import ImageLoader
    ld = ImageLoader()
    ld.offline = False
    ld.nam = _Nam()
    return ld


def test_decode_off_ui_thread_delivers_pixmap(qtbot):
    ld = _loader()
    got = []
    ld.load("http://x/a.png", got.append)
    ld.load("http://x/a.png", got.append)                     # 2º pedido enquanto baixa: entra na fila
    assert len(ld.nam.gets) == 1
    url, reply = ld.nam.gets[0]
    reply._data = _png()
    ld._done(url, reply)
    ld.load("http://x/a.png", got.append)                     # durante a decodificação: não baixa de novo
    assert len(ld.nam.gets) == 1
    qtbot.waitUntil(lambda: len(got) == 3, timeout=3000)
    assert max(got[0].width(), got[0].height()) <= 480       # reduzida ao entrar no cache
    assert ld.cached("http://x/a.png") is not None


def test_decode_respects_dead_owner_and_failure_retries(qtbot):
    ld = _loader()
    owner = QObject()
    got = []
    ld.load("http://x/b.png", got.append, owner=owner)
    url, reply = ld.nam.gets[0]
    reply._data = _png(50, 50)
    ld._done(url, reply)
    owner.deleteLater()
    qtbot.wait(200)
    assert got == []                                          # dono destruído: sem callback
    ld.load("http://x/c.png", got.append)
    url, reply = ld.nam.gets[-1]
    reply._ok = False
    ld._done(url, reply)                                      # falhou: sai da fila…
    ld.load("http://x/c.png", got.append)
    assert len(ld.nam.gets) == 3                              # …e o próximo pedido tenta de novo


def test_once_per_owner_does_not_stack_callbacks():
    ld = _loader()
    view = QObject()
    for _ in range(50):                                       # repintura a 60 fps pedindo a mesma miniatura
        ld.load("http://x/t.png", lambda pm: None, owner=view, once_per_owner=True)
    assert len(ld._pending["http://x/t.png"]) == 1


def test_bigger_request_during_decode_is_redecoded(qtbot):
    """Banner pede a mesma imagem maior enquanto ela decodificava pequena: não fica borrado no cache."""
    ld = _loader()
    got = []
    ld.load("http://x/big.png", got.append)                   # miniatura (480)
    url, reply = ld.nam.gets[0]
    reply._data = _png(1200, 1200)
    ld._done(url, reply)                                      # decodificando com 480…
    ld.load("http://x/big.png", got.append, max_dim=1000)     # …e o banner pede 1000
    qtbot.waitUntil(lambda: len(got) == 2, timeout=3000)
    assert got[0].width() == 1000 and ld.cached("http://x/big.png").width() == 1000
