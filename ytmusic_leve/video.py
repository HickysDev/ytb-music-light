"""Vídeo do "Tocando agora" (modo Vídeo): a imagem do clipe seguindo o áudio.

O áudio continua no caminho de sempre (resolver, cópia local, recuperação, crossfade). A imagem é uma camada
opcional: um segundo QMediaPlayer MUDO com o stream só-de-vídeo do MESMO videoId que está tocando (acima de 360p o
YouTube não junta áudio e vídeo), acompanhando a posição do áudio. Só existe enquanto o Tocando agora está visível no
modo Vídeo; fora disso o player é parado e a fonte solta (nenhum decodificador ligado). 720p avc1 medido: 1–2,6% de CPU.
"""
from __future__ import annotations

import logging
import queue as stdqueue
import shutil
import threading
import time

from PySide6.QtCore import QObject, QUrl, Signal

from .paths import sub_dir
from .stream import EXPIRY_MARGIN, PLAYER_CLIENTS, url_expire

log = logging.getLogger(__name__)

VIDEO_FORMAT = ("136/135/134/bv*[height<=720][vcodec^=avc1][protocol=https]/bv*[height<=720][protocol=https]"
                "/bv*[height<=720]/b[height<=720]/b")  # o fim cobre transmissões ao vivo (só HLS)
SEEK_DRIFT_MS = 350       # deriva acima disso: pula para o lugar
RATE_DRIFT_MS = 80        # entre isso e o de cima: acelera/freia um pouco até alinhar
SEEK_EVERY_S = 1.5        # correção por pulo no máx. 1 vez a cada 1,5 s (pulo custa um travadinho na imagem)
SEEK_LEAD_MS = 150        # o pulo leva um tempo: mira um pouco à frente


def ytdlp_video_extractor():
    """Uma instância YoutubeDL reaproveitada (mesmo cache/JS do áudio); devolve a URL do vídeo sem áudio."""
    import yt_dlp
    opts = {"quiet": True, "no_warnings": True, "noprogress": True, "skip_download": True, "noplaylist": True,
            "format": VIDEO_FORMAT, "cachedir": str(sub_dir("ytdlp-cache-video")), "socket_timeout": 15}
    node = shutil.which("node")
    if node:
        opts["js_runtimes"] = {"node": {"path": node}}
    fast = yt_dlp.YoutubeDL({**opts, "extractor_args": {"youtube": {"player_client": PLAYER_CLIENTS}}})
    slow: list = []

    def extract(video_id: str) -> str:
        url = f"https://www.youtube.com/watch?v={video_id}"
        try:
            info = fast.extract_info(url, download=False)
        except Exception:  # noqa: BLE001 - o cliente rápido recusou: clientes padrão
            if not slow:
                slow.append(yt_dlp.YoutubeDL(opts))
            info = slow[0].extract_info(url, download=False)
        u = info.get("url") or ((info.get("requested_formats") or [{}])[0].get("url"))
        if not u:
            raise RuntimeError("sem formato de vídeo")
        return u
    return extract


class VideoResolver(QObject):
    """Uma thread, um pedido por vez (o mais novo vence), cache por videoId até a URL expirar."""
    resolved = Signal(str, object)  # video_id, url | None

    def __init__(self, extractor_factory=ytdlp_video_extractor, parent=None):
        super().__init__(parent)
        self._factory = extractor_factory
        self._cache: dict[str, tuple[str, float]] = {}
        self._q: stdqueue.Queue = stdqueue.Queue()
        self._lock = threading.Lock()
        self._thread = None
        self._current: str | None = None  # vid sendo extraído agora (pedido repetido não extrai de novo)

    def cached(self, vid: str) -> str | None:
        with self._lock:
            hit = self._cache.get(vid)
        return hit[0] if hit and hit[1] - time.time() > EXPIRY_MARGIN else None

    def request(self, vid: str, force: bool = False):
        if not force:
            url = self.cached(vid)
            if url:
                self.resolved.emit(vid, url)
                return
        if vid == self._current and not force:
            return  # já está sendo extraído: o resultado chega pelo sinal
        while not self._q.empty():  # só o mais novo importa
            try:
                self._q.get_nowait()
            except stdqueue.Empty:
                break
        self._q.put(vid)
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="video-resolver")
            self._thread.start()

    def _run(self):
        try:
            extract = self._factory()
        except Exception as e:  # noqa: BLE001 - yt-dlp quebrado: responde "sem vídeo" e deixa recriar depois
            log.warning("extrator de vídeo indisponível: %s", str(e)[:160])
            self._thread = None
            while True:
                try:
                    vid = self._q.get_nowait()
                except stdqueue.Empty:
                    return
                if vid is not None:
                    self.resolved.emit(vid, None)
        while True:
            vid = self._q.get()
            if vid is None:
                return
            self._current = vid
            try:
                url = extract(vid)
                with self._lock:
                    self._cache[vid] = (url, url_expire(url))
            except Exception as e:  # noqa: BLE001
                log.warning("vídeo de %s indisponível: %s", vid, str(e)[:160])
                url = None
            self._current = None
            self.resolved.emit(vid, url)  # sinal entre threads: chega na thread da UI

    def shutdown(self):
        self._q.put(None)


class VideoFollower(QObject):
    """Player mudo de imagem que segue o controlador de áudio. start(vid) / stop()."""
    first_frame = Signal()   # 1º quadro da fonte atual (troca capa → vídeo sem tela preta)
    failed = Signal()

    def __init__(self, ctl, resolver: VideoResolver, output, player=None, parent=None):
        super().__init__(parent)
        self.ctl, self.resolver = ctl, resolver
        if player is None:
            from PySide6.QtMultimedia import QMediaPlayer
            player = QMediaPlayer(self)  # sem QAudioOutput: só imagem
        self.p = player
        self.p.setVideoOutput(output)
        sink = output.videoSink() if hasattr(output, "videoSink") else None
        if sink is not None:
            sink.videoFrameChanged.connect(self._frame)
        if hasattr(self.p, "errorOccurred"):
            self.p.errorOccurred.connect(self._error)
        self.vid: str | None = None
        self._url: str | None = None  # fonte carregada agora
        self._got_frame = False
        self._retried = False
        self._last_seek = 0.0
        self.active = False
        resolver.resolved.connect(self._resolved)
        ctl.position_changed.connect(self._sync)
        ctl.state_changed.connect(self._state)
        ctl.seeked.connect(self._seeked)

    # ---- liga/desliga
    def start(self, vid: str):
        if self.active and vid == self.vid:
            return
        self.stop()
        self.active, self.vid, self._got_frame, self._retried = True, vid, False, False
        self.resolver.request(vid)

    def stop(self):
        """Para e solta a fonte: nenhum decodificador nem conexão fica ligado."""
        self.active = False
        self.vid = None
        self._url = None
        self._got_frame = False
        try:
            self.p.stop()
            self.p.setSource(QUrl())
        except RuntimeError:
            pass

    # ---- eventos
    def _resolved(self, vid: str, url):
        if not self.active or vid != self.vid:
            return  # pedido velho (trocou de faixa ou saiu do modo Vídeo)
        if not url:
            self.failed.emit()
            return
        if url == self._url:
            return  # mesma fonte já carregada (resposta repetida): não reinicia o decodificador
        self._url = url
        self.p.setSource(QUrl(url))
        self._live_stopped = False
        if not self._live():
            self.p.setPosition(max(0, self.ctl._last_pos + SEEK_LEAD_MS))
        self._state(self.ctl.state)

    def _frame(self, _f):
        if self.active and not self._got_frame:
            self._got_frame = True
            self.first_frame.emit()

    def _error(self, *_a):
        if not self.active or not self.vid:
            return
        if not self._retried:  # link vencido no meio: pede outro uma vez
            self._retried = True
            self._url = None
            self.resolver.request(self.vid, force=True)
        else:
            self.failed.emit()

    def _live(self) -> bool:
        return bool(getattr(self.ctl, "live", False))

    _live_stopped = False

    def _state(self, s):
        if not self.active:
            return
        if self._live():  # ao vivo: parou = solta; voltou = reabre no ponto atual (como o áudio)
            if s == "playing":
                if self._live_stopped and self.vid:  # voltou: link novo, no ponto atual da transmissão
                    self._live_stopped = False
                    self._url = None
                    self.resolver.request(self.vid, force=True)
                    return
                self.p.play()
            elif s in ("paused", "idle") and not self._live_stopped:
                self.p.stop()
                self._live_stopped = True
            return
        if s == "playing":
            self.p.play()
        else:
            self.p.pause()

    def _seeked(self, ms: int):
        if self.active and not self._live():
            self.p.setPosition(max(0, int(ms) + SEEK_LEAD_MS))
            self._last_seek = time.monotonic()
            self.p.setPlaybackRate(1.0)

    def _sync(self, ms: int):
        """Mantém a imagem junto do áudio: pulo se a deriva for grande, ajuste fino de velocidade se for pequena."""
        if not self.active or self.ctl.state != "playing" or self._live():
            return  # ao vivo: os dois estão no ponto atual da transmissão; não há posição para alinhar
        drift = self.p.position() - int(ms)
        now = time.monotonic()
        if abs(drift) > SEEK_DRIFT_MS:
            if now - self._last_seek >= SEEK_EVERY_S:
                self._last_seek = now
                self.p.setPosition(max(0, int(ms) + SEEK_LEAD_MS))
                self.p.setPlaybackRate(1.0)
        elif abs(drift) > RATE_DRIFT_MS:
            self.p.setPlaybackRate(0.95 if drift > 0 else 1.05)
        elif self.p.playbackRate() != 1.0:
            self.p.setPlaybackRate(1.0)


def video_target(track) -> str | None:
    """videoId cuja imagem mostrar no modo Vídeo (a própria faixa, se ela é um vídeo), ou None."""
    from .models import has_own_video
    return track.video_id if has_own_video(track) else None


_RESOLVER: VideoResolver | None = None


def resolver() -> VideoResolver:
    global _RESOLVER
    if _RESOLVER is None:
        _RESOLVER = VideoResolver()
    return _RESOLVER

