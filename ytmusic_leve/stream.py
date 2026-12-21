"""Resolve videoId -> URL de áudio com yt-dlp.

Dois workers com uma instância YoutubeDL cada (YoutubeDL não é seguro para uso concorrente):
- "user": pedidos do usuário (prioridade, nunca fica atrás de um preload);
- "preload": próximas faixas da fila.
Os resultados voltam pelo signal `resolved`, emitido de thread do worker (conexão queued no Qt).
"""
from __future__ import annotations

import logging
import queue as stdqueue
import shutil
import threading
import time
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

from PySide6.QtCore import QObject, Signal

from .paths import sub_dir

log = logging.getLogger(__name__)
EXPIRY_MARGIN = 600  # s; URL com menos que isso de vida é re-resolvida
# Cliente do YouTube usado primeiro: o padrão do yt-dlp com JS (TVHTML5) passou a entregar URLs que dão
# 403 e leva ~4 s; o visionos responde em ~1 s com URL válida. Se falhar, cai no padrão do yt-dlp.
PLAYER_CLIENTS = ["visionos"]
# Aquecimento na abertura (sem fila restaurada): um vídeo público para cada worker (ids distintos,
# senão o preload pularia o que o user já tem em andamento)
WARM_ONLY = "__warm_only__"   # pedido interno: só prepara o extrator (importa o yt-dlp), sem extrair nada
WARMUP_USER = "dQw4w9WgXcQ"
_FINAL_ERRORS = ("unavailable", "not available", "private", "premium", "confirm your age")
WARMUP_PRELOAD = "kJQP7kiw5Fk"

# Alta ~133 kbps opus (251) | Normal ~68 kbps (250) | Baixa ~51 kbps (249); AAC como reserva
QUALITY_FORMATS = {
    "high": "251/bestaudio[acodec=opus]/140/bestaudio",
    "normal": "250/251/140/bestaudio",
    "low": "249/250/139/bestaudio",
}
_quality = {"value": "high"}


def set_quality(q: str):
    _quality["value"] = q if q in QUALITY_FORMATS else "high"


def get_quality() -> str:
    return _quality["value"]


@dataclass
class StreamInfo:
    video_id: str
    url: str
    expire: float
    duration: int | None = None
    headers: dict | None = None
    quality: str | None = None  # qualidade com que foi resolvida (None = qualquer)
    local: bool = False         # arquivo do cache de áudio (file:///…), não expira

    def valid(self, now: float | None = None) -> bool:
        fresh = self.expire - (now if now is not None else time.time()) > EXPIRY_MARGIN
        return fresh and (self.quality is None or self.quality == get_quality())


def url_expire(url: str, default_ttl: int = 3 * 3600) -> float:
    try:
        v = parse_qs(urlparse(url).query).get("expire")
        if v:
            return float(v[0])
    except (ValueError, TypeError):
        pass
    return time.time() + default_ttl


def friendly_error(msg: str) -> str:
    m = msg.lower()
    if "sign in to confirm your age" in m or "age" in m and "confirm" in m:
        return "Conteúdo com restrição de idade (requer login)."
    if "not a bot" in m:
        return "O YouTube pediu verificação anti-bot. Tente novamente em alguns minutos."
    if "private" in m:
        return "Vídeo privado."
    if "unavailable" in m or "not available" in m:
        return "Faixa indisponível."
    if "premium" in m:
        return "Conteúdo exclusivo do Premium."
    if "javascript runtime" in m or "challenge" in m:
        return "Falha ao resolver o desafio do YouTube. Atualize: pip install -U yt-dlp yt-dlp-ejs"
    return "Não foi possível obter o áudio: " + msg.splitlines()[0][:160]


def _lower_priority():
    """Thread atual com prioridade abaixo do normal (Windows). Sem efeito em outros sistemas."""
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.SetThreadPriority(k32.GetCurrentThread(), -1)  # THREAD_PRIORITY_BELOW_NORMAL
    except (AttributeError, OSError):
        pass


def ytdlp_extractor(cache_name: str):
    """Fábrica do extrator real; cada worker cria o seu (instância YoutubeDL própria)."""
    import yt_dlp

    node = shutil.which("node")
    q0 = get_quality()  # lido uma vez: formato inicial e controle de troca usam o mesmo valor
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "format": QUALITY_FORMATS[q0],
        "skip_download": True,
        "noplaylist": True,
        "cachedir": str(sub_dir(cache_name)),
        "socket_timeout": 15,
    }
    if node:
        opts["js_runtimes"] = {"node": {"path": node}}
    fast = yt_dlp.YoutubeDL({**opts, "extractor_args": {"youtube": {"player_client": PLAYER_CLIENTS}}})
    fallback: list = []  # instância com os clientes padrão, criada só se precisar
    current = {"q": q0}

    def run(ydl, url):
        if ydl.params.get("format") != QUALITY_FORMATS[current["q"]]:  # qualidade mudou nas configurações
            ydl.params["format"] = QUALITY_FORMATS[current["q"]]
            ydl.format_selector = ydl.build_format_selector(QUALITY_FORMATS[current["q"]])
        return ydl.extract_info(url, download=False)

    def slow():
        if not fallback:
            fallback.append(yt_dlp.YoutubeDL(opts))
        return fallback[0]

    def extract(video_id: str, alt: bool = False) -> StreamInfo:
        """alt=True (recuperação depois de um link recusado): começa pelos clientes padrão."""
        current["q"] = get_quality()
        url = f"https://music.youtube.com/watch?v={video_id}"
        first, second = (slow, lambda: fast) if alt else (lambda: fast, slow)
        try:
            info = run(first(), url)
        except Exception as e:  # noqa: BLE001 - um cliente recusou: tenta o outro
            if any(k in str(e).lower() for k in _FINAL_ERRORS):
                raise  # a faixa em si não toca (privada, indisponível…): outro cliente não muda nada
            log.info("cliente %s falhou para %s (%s); tentando o outro", "padrão" if alt else PLAYER_CLIENTS,
                     video_id, str(e)[:120])
            info = run(second(), url)
        url = info.get("url")
        if not url and info.get("requested_formats"):
            url = info["requested_formats"][0].get("url")
        if not url:
            raise RuntimeError("nenhum formato de áudio")
        return StreamInfo(video_id, url, url_expire(url), info.get("duration"), info.get("http_headers"),
                          current["q"])

    return extract


class Resolver(QObject):
    # video_id, StreamInfo|None, mensagem de erro ("" se ok), origem ("user"/"preload"/"cache")
    resolved = Signal(str, object, str, str)

    def __init__(self, extractor_factory=ytdlp_extractor, parent=None):
        super().__init__(parent)
        self._cache: dict[str, StreamInfo] = {}
        self._lock = threading.Lock()
        self._factory = extractor_factory
        self._user_q: stdqueue.Queue = stdqueue.Queue()
        self._pre_q: stdqueue.Queue = stdqueue.Queue()
        self._inflight: dict[str, str] = {}  # video_id -> worker
        self._running: dict[str, str] = {}   # worker -> video_id em extração agora
        self._stale: set = set()             # (worker, video_id) cujo resultado foi invalidado por force
        self._hover_vid: str | None = None   # pré-carga pedida pelo mouse parado numa faixa (no máx. 1 pendente)
        self._rebuild: set[str] = set()       # workers cujo extrator deve ser recriado (link recusado)
        self._alt: dict[str, bool] = {}       # vid -> usar o cliente alternativo (recuperação)
        self._stop = threading.Event()
        self._threads = [
            threading.Thread(target=self._run, args=("user", self._user_q, "ytdlp-cache-user"),
                             daemon=True, name="resolver-user"),
            threading.Thread(target=self._run, args=("preload", self._pre_q, "ytdlp-cache-preload"),
                             daemon=True, name="resolver-preload"),
        ]
        for t in self._threads:
            t.start()

    # ---- API pública (thread da UI) ----
    def cached(self, video_id: str) -> StreamInfo | None:
        with self._lock:
            info = self._cache.get(video_id)
            return info if info and info.valid() else None

    def request(self, video_id: str, force: bool = False, alt: bool = False, rebuild: bool = False):
        """Pedido do usuário. Sempre resulta em exatamente um `resolved` para este id
        (do cache, do preload em andamento ou do worker user)."""
        if alt:
            with self._lock:
                self._alt[video_id] = True
        if not force:
            info = self.cached(video_id)
            if info:
                self.resolved.emit(video_id, info, "", "cache")
                return
        with self._lock:
            if rebuild:
                self._rebuild.update(("user", "preload"))  # yt-dlp de vida longa pode ficar velho: links 403
            if force:
                self._cache.pop(video_id, None)
                for w, v in self._running.items():
                    if v == video_id:
                        self._stale.add((w, v))  # resultado em andamento é velho: descartar
            elif self._inflight.get(video_id):
                return  # já está sendo resolvido; o resultado chegará pelo signal
            # só importa o pedido mais recente do usuário; libera os descartados
            for old in self._drain(self._user_q):
                if old != video_id and self._inflight.get(old) == "user":
                    self._inflight.pop(old, None)
            self._inflight[video_id] = "user"
        self._user_q.put(video_id)

    def warm(self, user_vid: str, preload_vid: str):
        """Abertura do app: cada worker importa o yt-dlp e faz a 1ª extração (a mais lenta) antes do clique.
        O lado user só entra com o worker ocioso: nunca drena a fila nem tira um pedido real."""
        if user_vid == WARMUP_USER and preload_vid == WARMUP_PRELOAD:
            # nada restaurado para tocar: só prepara os dois extratores (importa o yt-dlp). A extração de teste que
            # havia aqui custava ~15 s de CPU a cada abertura do app e só adiantava ~1–2 s no 1º clique.
            self._user_q.put(WARM_ONLY)
            self._pre_q.put(WARM_ONLY)
            return
        with self._lock:
            idle = ("user" not in self._running and self._user_q.empty()
                    and "user" not in self._inflight.values())
            fresh = user_vid not in self._inflight and not (self._cache.get(user_vid) and self._cache[user_vid].valid())
            if idle and fresh:
                self._inflight[user_vid] = "user"
                self._user_q.put(user_vid)
        self.preload([preload_vid])

    def prefetch(self, video_id: str):
        """Mouse parado numa faixa: resolve antes do clique, na frente das próximas da fila.
        Só o hover mais recente fica pendente. (Um preload() automático descarta o pendente.)"""
        with self._lock:
            if self._stop.is_set() or video_id in self._inflight or (
                    self._cache.get(video_id) and self._cache[video_id].valid()):
                return
            prev, self._hover_vid = self._hover_vid, video_id
        rest = [v for v in self._drain(self._pre_q) if v != prev and v != video_id]
        for v in [video_id] + rest:
            self._pre_q.put(v)

    def preload(self, video_ids: list[str]):
        self._drain(self._pre_q)
        with self._lock:
            self._hover_vid = None
        for vid in video_ids:
            with self._lock:
                if vid in self._inflight or (self._cache.get(vid) and self._cache[vid].valid()):
                    continue
            self._pre_q.put(vid)

    def invalidate(self, video_id: str | None = None):
        with self._lock:
            if video_id is None:
                self._cache.clear()
            else:
                self._cache.pop(video_id, None)

    def shutdown(self):
        self._stop.set()
        self._user_q.put(None)
        self._pre_q.put(None)

    # ---- workers ----
    @staticmethod
    def _drain(q: stdqueue.Queue) -> list:
        items = []
        try:
            while True:
                items.append(q.get_nowait())
        except stdqueue.Empty:
            pass
        return items

    def _run(self, name: str, q: stdqueue.Queue, cache_name: str):
        extract = None
        _lower_priority()  # trabalho pesado de fundo (yt-dlp, node): não disputa CPU com a interface
        while not self._stop.is_set():
            vid = q.get()
            if vid is None or self._stop.is_set():
                return
            if vid == WARM_ONLY:
                if extract is None:
                    try:
                        extract = self._factory(cache_name)
                        import inspect
                        try:
                            takes_alt = "alt" in inspect.signature(extract).parameters
                        except (TypeError, ValueError):
                            takes_alt = False
                    except Exception as e:  # noqa: BLE001 - yt-dlp quebrado: o pedido real mostra o erro
                        log.info("aquecimento do extrator falhou: %s", str(e)[:120])
                continue
            with self._lock:
                owner = self._inflight.get(vid)
                if name == "preload":
                    if vid == self._hover_vid:
                        self._hover_vid = None
                    if owner or (self._cache.get(vid) and self._cache[vid].valid()):
                        continue
                    self._inflight[vid] = "preload"
                elif owner != "user":
                    continue  # pedido descartado (substituído por outro)
                self._running[name] = vid
            info, err = None, ""
            t0 = time.time()
            with self._lock:
                alt = self._alt.pop(vid, False) if name == "user" else False
                if name in self._rebuild:
                    self._rebuild.discard(name)
                    extract = None
            try:
                if extract is None:
                    extract = self._factory(cache_name)
                    import inspect
                    try:
                        takes_alt = "alt" in inspect.signature(extract).parameters
                    except (TypeError, ValueError):
                        takes_alt = False
                info = extract(vid, alt=True) if (alt and takes_alt) else extract(vid)
            except Exception as e:  # noqa: BLE001 - qualquer falha do yt-dlp vira mensagem
                err = friendly_error(str(e))
                log.warning("resolver %s falhou para %s: %s", name, vid, str(e)[:300])
            with self._lock:
                self._running.pop(name, None)
                if (name, vid) in self._stale:
                    self._stale.discard((name, vid))
                    log.info("resolver %s %s: resultado descartado (pedido forçado depois)", name, vid)
                    continue
                self._inflight.pop(vid, None)
                if info:
                    self._cache[vid] = info
                    if len(self._cache) > 200:
                        for k in [k for k, v in self._cache.items() if not v.valid()]:
                            self._cache.pop(k, None)
            log.info("resolver %s %s em %.1fs %s", name, vid, time.time() - t0, "ok" if info else "erro")
            if not self._stop.is_set():
                self.resolved.emit(vid, info, err, name)
