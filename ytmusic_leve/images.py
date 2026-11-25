"""Carregador de imagens assíncrono (QNetworkAccessManager, sem threads próprias).

Cache em disco (QNetworkDiskCache, 200 MB) + cache LRU de QPixmap em memória (300 itens).
"""
from __future__ import annotations

import os
import weakref
from collections import OrderedDict

from PySide6.QtCore import QObject, QUrl, Qt
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtNetwork import (QNetworkAccessManager, QNetworkDiskCache, QNetworkReply,
                               QNetworkRequest)

from .paths import sub_dir

MEM_BYTES = 16 * 1024 * 1024  # cache de imagens decodificadas em memória
MAX_DIM = 480                 # imagens maiores são reduzidas ao entrar no cache


def dpr() -> float:
    from PySide6.QtGui import QGuiApplication
    scr = QGuiApplication.primaryScreen()
    return max(1.0, scr.devicePixelRatio()) if scr else 1.0


def px(size: int) -> int:
    """Tamanho em pixels físicos para pedir a miniatura (nítida em telas com escala)."""
    return int(round(size * dpr()))


class ImageLoader(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.nam = QNetworkAccessManager(self)
        cache = QNetworkDiskCache(self)
        cache.setCacheDirectory(str(sub_dir("img-cache")))
        cache.setMaximumCacheSize(200 * 1024 * 1024)
        self.nam.setCache(cache)
        self._mem: OrderedDict[str, QPixmap] = OrderedDict()
        self._bytes = 0
        self._pending: dict[str, list] = {}
        self._maxdim: dict[str, int] = {}
        self.offline = os.environ.get("YTML_NO_IMAGES") == "1"  # testes de UI sem rede

    def cached(self, url: str) -> QPixmap | None:
        pm = self._mem.get(url)
        if pm is not None:
            self._mem.move_to_end(url)
        return pm

    def load(self, url: str | None, callback, owner: QObject | None = None, max_dim: int | None = None):
        """callback(QPixmap) na thread da UI. Se `owner` for destruído antes, não chama.
        max_dim: teto de tamanho ao entrar no cache (padrão 480; o banner do artista pede 1000)."""
        if not url or self.offline:
            return
        if max_dim:
            self._maxdim[url] = max_dim
        pm = self.cached(url)
        if pm is not None:
            callback(pm)
            return
        ref = weakref.ref(owner) if owner is not None else None
        waiting = self._pending.get(url)
        if waiting is not None:
            waiting.append((callback, ref))
            return
        self._pending[url] = [(callback, ref)]
        req = QNetworkRequest(QUrl(url))
        req.setAttribute(QNetworkRequest.Attribute.CacheLoadControlAttribute,
                         QNetworkRequest.CacheLoadControl.PreferCache)
        req.setTransferTimeout(15000)
        reply = self.nam.get(req)
        reply.finished.connect(lambda: self._done(url, reply))

    def _done(self, url: str, reply: QNetworkReply):
        cbs = self._pending.pop(url, [])
        pm = QPixmap()
        if reply.error() == QNetworkReply.NetworkError.NoError:
            pm.loadFromData(reply.readAll())
        reply.deleteLater()
        if pm.isNull():
            return
        lim = self._maxdim.pop(url, MAX_DIM)
        if pm.width() > lim or pm.height() > lim:
            pm = pm.scaled(lim, lim, Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
        old = self._mem.pop(url, None)
        if old is not None:
            self._bytes -= _size(old)
        self._mem[url] = pm
        self._bytes += _size(pm)
        while self._bytes > MEM_BYTES and len(self._mem) > 1:
            _, ev = self._mem.popitem(last=False)
            self._bytes -= _size(ev)
        for cb, ref in cbs:
            if ref is not None:
                obj = ref()
                if obj is None:
                    continue
                try:
                    obj.objectName()  # levanta RuntimeError se o C++ já foi destruído
                except RuntimeError:
                    continue
            try:
                cb(pm)
            except RuntimeError:
                pass


def cover(pm: QPixmap, w: int, h: int, radius: int = 0) -> QPixmap:
    """Recorte "cover" (preenche w x h cortando o excesso) com cantos arredondados, na densidade da tela."""
    if pm.isNull():
        return pm
    ratio = dpr()
    W, H = int(round(w * ratio)), int(round(h * ratio))
    sc = pm.scaled(W, H, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    sc = sc.copy((sc.width() - W) // 2, (sc.height() - H) // 2, W, H)
    out = QPixmap(W, H)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if radius:
        path = QPainterPath()
        path.addRoundedRect(0, 0, W, H, radius * ratio, radius * ratio)
        p.setClipPath(path)
    p.drawPixmap(0, 0, sc)
    p.end()
    out.setDevicePixelRatio(ratio)
    return out


def blurred(pm: QPixmap, w: int, h: int) -> QPixmap:
    """Desfoque barato: reduz a 12 px e amplia suavemente (sem QGraphicsBlurEffect)."""
    if pm.isNull():
        return pm
    tiny = pm.scaled(12, max(1, int(12 * h / max(1, w))), Qt.AspectRatioMode.IgnoreAspectRatio,
                     Qt.TransformationMode.SmoothTransformation)
    mid = tiny.scaled(48, max(1, int(48 * h / max(1, w))), Qt.AspectRatioMode.IgnoreAspectRatio,
                      Qt.TransformationMode.SmoothTransformation)
    return mid.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


def _size(pm: QPixmap) -> int:
    return pm.width() * pm.height() * 4


def fit(pm: QPixmap, size: int, radius: int = 6, circle: bool = False) -> QPixmap:
    """Recorta ao centro em quadrado, escala (na densidade da tela) e arredonda os cantos."""
    if pm.isNull():
        return pm
    ratio = dpr()
    logical = size
    size = int(round(size * ratio))
    radius = radius * ratio
    s = min(pm.width(), pm.height())
    sq = pm.copy((pm.width() - s) // 2, (pm.height() - s) // 2, s, s)
    sq = sq.scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    out = QPixmap(size, size)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    if circle:
        path.addEllipse(0, 0, size, size)
    else:
        path.addRoundedRect(0, 0, size, size, radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, sq)
    p.end()
    out.setDevicePixelRatio(ratio)
    return out


LOADER: ImageLoader | None = None


def loader() -> ImageLoader:
    global LOADER
    if LOADER is None:
        LOADER = ImageLoader()
    return LOADER
