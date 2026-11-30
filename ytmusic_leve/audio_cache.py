"""Cópia local do áudio: a faixa atual e as próximas são baixadas inteiras em segundo plano.

Por quê: o streaming direto do YouTube às vezes cai no meio ("Demuxing failed") ou recusa o link (403)
por alguns segundos. Com o arquivo no disco, uma queda no meio continua do arquivo na mesma posição e a
troca para a próxima faixa não depende da rede.

Download em blocos de 1 MiB com Range (o YouTube corta conexões longas), cada bloco com até 5 tentativas.
Grava em ".part" e só renomeia quando o tamanho bate com o total (nunca toca um arquivo truncado).
Os sinais são emitidos da thread do download (conexão queued): nada de Qt fora da thread da UI.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PySide6.QtCore import QObject, Signal

from .paths import data_dir

log = logging.getLogger(__name__)
CHUNK = 1 << 20
LIMIT_BYTES = 400 * 1024 * 1024
MAX_PARALLEL = 2
RETRY_DELAYS = (0.5, 1, 2, 4)


class _Forbidden(Exception):
    pass


def url_meta(url: str) -> tuple[str, int, str]:
    """(itag, clen, extensão) a partir dos parâmetros da URL do googlevideo."""
    q = parse_qs(urlparse(url).query)
    itag = (q.get("itag") or [""])[0]
    try:
        clen = int((q.get("clen") or ["0"])[0])
    except ValueError:
        clen = 0
    mime = (q.get("mime") or [""])[0]
    return itag, clen, ("m4a" if "mp4" in mime else "webm")


@dataclass
class _Job:
    vid: str
    quality: str
    url: str
    headers: dict
    itag: str
    clen: int
    ext: str
    priority: str
    cancel: threading.Event = field(default_factory=threading.Event)
    running: bool = False


class AudioCache(QObject):
    ready = Signal(str, str)    # video_id, caminho do arquivo completo
    failed = Signal(str, str)   # video_id, motivo ("403" | "rede" | "formato")

    def __init__(self, root: str | Path | None = None, limit: int = LIMIT_BYTES, session_factory=None, parent=None):
        super().__init__(parent)
        self.root = Path(root) if root else data_dir() / "audio-cache"
        self.root.mkdir(parents=True, exist_ok=True)
        self.limit = limit
        self._session_factory = session_factory
        self._lock = threading.Lock()
        self._jobs: dict[str, _Job] = {}
        self._queue: list[str] = []
        self._active = 0
        self._pinned: set[str] = set()
        self._gone: set[str] = set()   # descartados que o Windows não deixou apagar (arquivo aberto)
        self._stop = threading.Event()
        for p in self.root.glob("*.part"):  # sobra de sessão fechada no meio
            try:
                p.unlink()
            except OSError:
                pass
        self.cleanup()

    # ---------------------------------------------------------------- consulta
    def _final(self, vid, quality, ext) -> Path:
        return self.root / f"{vid}.{quality}.{ext}"

    def path(self, vid: str, quality: str) -> str | None:
        """Arquivo completo desta faixa na qualidade pedida (ou None)."""
        for ext in ("webm", "m4a"):
            p = self._final(vid, quality, ext)
            if str(p) not in self._gone and p.exists():
                return str(p)
        return None

    def touch(self, path: str):
        """Tocar do cache conta como uso recente (o LRU é por data de modificação)."""
        try:
            os.utime(path, None)
        except OSError:
            pass

    def downloading(self, vid: str) -> bool:
        with self._lock:
            return vid in self._jobs

    # ---------------------------------------------------------------- pedidos
    def fetch(self, vid: str, info, priority: str = "preload"):
        """Baixa a faixa (se ainda não houver). Um download por (faixa, qualidade)."""
        if self._stop.is_set() or not getattr(info, "url", ""):
            return
        quality = info.quality or "high"
        if self.path(vid, quality):
            return
        itag, clen, ext = url_meta(info.url)
        with self._lock:
            job = self._jobs.get(vid)
            if job is not None:
                if (job.quality, job.itag, job.clen) == (quality, itag, clen):
                    job.url, job.headers = info.url, dict(info.headers or {})  # link novo vale na próxima tentativa
                    if priority == "current" and job.priority != "current":
                        job.priority = "current"
                        if vid in self._queue:
                            self._queue.remove(vid)
                            self._queue.insert(0, vid)
                    return
                job.cancel.set()  # outro formato/qualidade: recomeça do zero
                self._jobs.pop(vid, None)
                if vid in self._queue:
                    self._queue.remove(vid)
            job = _Job(vid, quality, info.url, dict(info.headers or {}), itag, clen, ext, priority)
            self._jobs[vid] = job
            if priority == "current":
                self._queue.insert(0, vid)
            else:
                self._queue.append(vid)
        self._pump()

    def pin(self, vids):
        """Faixas em uso (atual, próxima, a que sai no crossfade): a limpeza não apaga."""
        with self._lock:
            self._pinned = set(v for v in vids if v)

    def discard(self, vid: str):
        """Arquivo local deu problema: some do índice já; apaga se o Windows deixar."""
        for p in self.root.glob(f"{vid}.*"):
            if p.suffix == ".part":
                continue
            try:
                p.unlink()
            except OSError:
                self._gone.add(str(p))

    def shutdown(self):
        self._stop.set()
        with self._lock:
            for job in self._jobs.values():
                job.cancel.set()
            self._queue.clear()

    # ---------------------------------------------------------------- execução
    def _pump(self):
        while True:
            with self._lock:
                if self._active >= MAX_PARALLEL or not self._queue or self._stop.is_set():
                    return
                job = self._jobs.get(self._queue.pop(0))
                if job is None or job.running:
                    continue
                job.running = True
                self._active += 1
            threading.Thread(target=self._run, args=(job,), daemon=True, name=f"audio-{job.vid}").start()

    def _run(self, job: _Job):
        result = None
        try:
            result = self._download(job)
        except Exception as e:  # noqa: BLE001 - qualquer falha vira "rede"
            log.warning("download de %s falhou: %s", job.vid, e)
            result = ("failed", "rede")
        finally:
            with self._lock:
                self._active -= 1
                if self._jobs.get(job.vid) is job:
                    self._jobs.pop(job.vid, None)
        try:
            if result and not job.cancel.is_set():
                kind, value = result
                if kind == "ok":
                    self.ready.emit(job.vid, value)
                    self.cleanup()
                else:
                    self.failed.emit(job.vid, value)
        except Exception:  # noqa: BLE001 - a fila nunca pode parar por causa da limpeza
            log.exception("audio cache")
        finally:
            self._pump()

    def _session(self):
        if self._session_factory:
            return self._session_factory()
        import requests
        return requests.Session()

    def _download(self, job: _Job):
        final = self._final(job.vid, job.quality, job.ext)
        # o itag no nome: um download recomeçado com outro formato nunca continua o .part do anterior
        part = final.with_name(f"{job.vid}.{job.quality}.{job.itag or 'x'}.{job.ext}.part")
        offset = part.stat().st_size if part.exists() else 0
        total = job.clen
        if total and offset > total:
            part.unlink()
            offset = 0
        s = self._session()
        t0 = time.monotonic()
        while not total or offset < total:
            if job.cancel.is_set():
                return None
            end = offset + CHUNK - 1
            if total:
                end = min(end, total - 1)
            data = None
            for attempt in range(len(RETRY_DELAYS) + 1):
                if job.cancel.is_set():
                    return None
                try:
                    r = s.get(job.url, headers={**job.headers, "Range": f"bytes={offset}-{end}"}, timeout=20)
                    if r.status_code == 403:
                        raise _Forbidden()
                    if r.status_code != 206:  # 200 ignorando o Range misturaria o arquivo
                        raise OSError(f"HTTP {r.status_code}")
                    cr = r.headers.get("Content-Range", "")
                    if not total and "/" in cr and cr.rsplit("/", 1)[1].isdigit():
                        total = int(cr.rsplit("/", 1)[1])
                    data = r.content
                    if not data:
                        raise OSError("bloco vazio")
                    break
                except _Forbidden:
                    if attempt >= 1:  # 403 repetido: o link morreu, quem chamou pede outro
                        log.info("download de %s: 403", job.vid)
                        return ("failed", "403")
                except Exception as e:  # noqa: BLE001
                    log.info("download de %s, bloco %d tentativa %d: %s", job.vid, offset, attempt + 1, e)
                if attempt < len(RETRY_DELAYS) and job.cancel.wait(RETRY_DELAYS[attempt]):
                    return None
            if data is None:
                return ("failed", "rede")
            if job.cancel.is_set():  # cancelado durante o pedido: não grava
                return None
            with open(part, "ab") as f:
                f.write(data)
            offset += len(data)
            if not total:
                return ("failed", "formato")
        if part.stat().st_size != total:
            part.unlink()
            return ("failed", "formato")
        os.replace(part, final)
        self._gone.discard(str(final))
        log.info("áudio de %s salvo (%.1f MB em %.1fs)", job.vid, total / 1e6, time.monotonic() - t0)
        return ("ok", str(final))

    # ---------------------------------------------------------------- limite em disco
    def cleanup(self):
        """Mantém a pasta abaixo do limite apagando os menos usados (exceto os fixados e o que está baixando)."""
        try:
            files = [p for p in self.root.iterdir() if p.is_file()]
        except OSError:
            return
        with self._lock:
            pinned = set(self._pinned) | set(self._jobs)
        for g in list(self._gone):  # tenta de novo os que estavam abertos
            try:
                os.remove(g)
                self._gone.discard(g)
            except FileNotFoundError:
                self._gone.discard(g)
            except OSError:
                pass
        sizes, mtimes = {}, {}
        for p in files:  # outro download pode renomear/apagar no meio: ignora o que sumiu
            try:
                st = p.stat()
            except OSError:
                continue
            sizes[p], mtimes[p] = st.st_size, st.st_mtime
        total = sum(sizes.values())
        for p in sorted(sizes, key=mtimes.get):
            if total <= self.limit:
                break
            if p.suffix == ".part" or p.name.split(".")[0] in pinned:
                continue
            try:
                p.unlink()
                total -= sizes[p]
            except OSError:
                pass
