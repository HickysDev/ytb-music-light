"""Controlador do player: fila + resolução de stream + backend de áudio + recuperação de falhas."""
from __future__ import annotations

import logging
import random
import time

from PySide6.QtCore import QObject, QTimer, Signal

from . import dispatcher
from .models import Track, has_own_video, is_song, tracks_from, video_twin
from .play_queue import REPEAT_ONE, PlayQueue

log = logging.getLogger(__name__)
# Recuperação de falha de reprodução: espera antes de cada nova tentativa (a janela em que o YouTube recusa
# os links costuma durar ~30 s) e alterna o cliente do YouTube a cada tentativa. len() = número de tentativas.
RECOVER_DELAYS_MS = (0, 2000, 4000, 8000, 15000)
DOWNLOAD_WAIT_MS = 20000  # falhou no meio e o arquivo local ainda está baixando: espera ele no máximo isso
PRELOAD_DELAY_MS = 1500
PRELOAD_COUNT = 2
TARGET_LUFS = -14.0  # referência de normalização (a mesma do Spotify)


def is_live_stream(info) -> bool:
    """Link de transmissão ao vivo: manifesto HLS sem duração (o yt-dlp não dá duration para lives)."""
    return (info is not None and not getattr(info, "local", False) and not info.duration
            and "manifest" in (info.url or ""))


def gain_for_loudness(lkfs: float | None) -> float:
    """Só ATENUA faixas mais altas que a referência; nunca amplifica (evita distorção)."""
    if lkfs is None:
        return 1.0
    return max(0.05, min(1.0, 10 ** ((TARGET_LUFS - lkfs) / 20)))


class QtBackend(QObject):
    """QMediaPlayer + QAudioOutput (backend FFmpeg do Qt)."""
    position = Signal(int)
    duration = Signal(int)
    ended = Signal()
    loaded = Signal()
    failed = Signal(str)
    playing = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        self._M = QMediaPlayer
        self.p = QMediaPlayer(self)
        self.out = QAudioOutput(self)
        self.p.setAudioOutput(self.out)
        # o Qt fixa o dispositivo na criação: trocar a saída do Windows (TV -> headset) não era seguida
        from PySide6.QtMultimedia import QMediaDevices
        self._devs = QMediaDevices(self)
        self._devs.audioOutputsChanged.connect(self._follow_default_output)
        self._vol_lin = 1.0   # volume do usuário já convertido para linear
        self._gain = 1.0      # normalização
        self._ramp = 1.0      # rampa do crossfade
        # qlonglong -> int: conexão signal-signal direta falha com tipos diferentes
        self.p.positionChanged.connect(lambda v: self.position.emit(int(v)))
        self.p.durationChanged.connect(lambda v: self.duration.emit(int(v)))
        self.p.mediaStatusChanged.connect(self._status)
        self.p.errorOccurred.connect(self._error)
        self.p.playbackStateChanged.connect(
            lambda s: self.playing.emit(s == QMediaPlayer.PlaybackState.PlayingState))

    def _status(self, s):
        S = self._M.MediaStatus
        if s == S.EndOfMedia:
            self.ended.emit()
        elif s in (S.LoadedMedia, S.BufferedMedia):
            self.loaded.emit()
        elif s == S.InvalidMedia:
            self.failed.emit("mídia inválida")

    def _error(self, err, msg):
        if err != self._M.Error.NoError:
            self.failed.emit(msg or str(err))

    def set_source(self, url: str):
        from PySide6.QtCore import QUrl
        u = QUrl(url)
        if self.p.source() == u:
            self.p.setSource(QUrl())  # o Qt não reabre a mesma fonte: sem isto, retomar uma live ficava mudo
        self.p.setSource(u)

    def _follow_default_output(self):
        from PySide6.QtMultimedia import QMediaDevices
        d = QMediaDevices.defaultAudioOutput()
        if not d.isNull() and self.out.device().id() != d.id():
            self.out.setDevice(d)

    def play(self):
        self._follow_default_output()
        self.p.play()

    def pause(self):
        self.p.pause()

    def stop(self):
        self.p.stop()

    def seek(self, ms: int):
        self.p.setPosition(int(ms))

    def pos(self) -> int:
        return self.p.position()

    def dur(self) -> int:
        return self.p.duration()

    def set_volume(self, v: float):
        from PySide6.QtMultimedia import QtAudio
        self._vol_lin = QtAudio.convertVolume(max(0.0, v) / 100, QtAudio.VolumeScale.LogarithmicVolumeScale,
                                              QtAudio.VolumeScale.LinearVolumeScale)
        self._apply()

    def set_gain(self, g: float):
        self._gain = g
        self._apply()

    def set_ramp(self, r: float):
        self._ramp = r
        self._apply()

    def _apply(self):
        # ganho e rampa no domínio LINEAR, depois da conversão logarítmica do volume
        self.out.setVolume(self._vol_lin * self._gain * self._ramp)

    def set_muted(self, m: bool):
        self.out.setMuted(m)

    def set_rate(self, r: float):
        try:  # mantém o tom da voz ao acelerar (Qt 6.10+)
            if self.p.pitchCompensationAvailability() != self._M.PitchCompensationAvailability.Unavailable:
                self.p.setPitchCompensation(True)
        except AttributeError:
            pass
        if abs(self.p.playbackRate() - r) > 1e-3:
            self.p.setPlaybackRate(r)


class DualBackend(QObject):
    """Dois QtBackend para o crossfade. Só o player ATIVO fala com o controlador; o segundo
    player é criado apenas no primeiro crossfade (com crossfade 0 é um repasse do QtBackend)."""
    position = Signal(int)
    duration = Signal(int)
    ended = Signal()
    loaded = Signal()
    failed = Signal(str)
    playing = Signal(bool)

    RAMP_MS = 50

    def __init__(self, make=None, parent=None):
        super().__init__(parent)
        self._make = make or (lambda: QtBackend())
        self.players: list = []
        self.active = self._add()
        self._old = None
        self._ramp_total = 0
        self._ramp_n = 0
        self._vol = 80
        self._muted = False
        self._timer = QTimer(self, interval=self.RAMP_MS)
        self._timer.timeout.connect(self.ramp_tick)

    def _add(self):
        p = self._make()
        for name in ("position", "duration", "ended", "loaded", "failed", "playing"):
            src, dst = getattr(p, name), getattr(self, name)
            src.connect(lambda *a, p=p, dst=dst: dst.emit(*a) if p is self.active else None)
        self.players.append(p)
        return p

    @property
    def fading(self) -> bool:
        return self._old is not None

    # ---- crossfade
    def crossfade_to(self, url: str, seconds: float, gain: float = 1.0):
        self._finish_ramp()
        new = next((p for p in self.players if p is not self.active), None) or self._add()
        new.set_volume(self._vol)
        new.set_muted(self._muted)
        new.set_gain(gain)
        new.set_ramp(0.0)
        new.set_rate(1.0)
        # o novo vira ativo ANTES de tocar: signals síncronos de set_source/play têm de chegar ao controlador
        self._old, self.active = self.active, new
        new.set_source(url)
        new.play()
        self._ramp_total = max(1, int(seconds * 1000 / self.RAMP_MS))
        self._ramp_n = 0
        self._timer.start()

    def ramp_tick(self):
        if self._old is None:
            self._timer.stop()
            return
        self._ramp_n += 1
        k = min(1.0, self._ramp_n / self._ramp_total)
        self.active.set_ramp(k)
        self._old.set_ramp(1.0 - k)
        if k >= 1.0:
            self._finish_ramp()

    def _finish_ramp(self):
        self._timer.stop()
        if self._old is not None:
            old, self._old = self._old, None
            old.stop()
            old.set_ramp(1.0)
        self.active.set_ramp(1.0)

    # ---- mesma interface do QtBackend
    def set_source(self, url: str):
        self._finish_ramp()
        self.active.set_source(url)

    def play(self):
        self.active.play()

    def pause(self):
        self._finish_ramp()
        self.active.pause()

    def stop(self):
        self._finish_ramp()
        for p in self.players:
            p.stop()

    def seek(self, ms: int):
        self._finish_ramp()
        self.active.seek(ms)

    def pos(self) -> int:
        return self.active.pos()

    def dur(self) -> int:
        return self.active.dur()

    def set_volume(self, v):
        self._vol = v
        for p in self.players:
            p.set_volume(v)

    def set_muted(self, m: bool):
        self._muted = m
        for p in self.players:
            p.set_muted(m)

    def set_rate(self, r: float):
        self.active.set_rate(r)

    def set_gain(self, g: float):
        self.active.set_gain(g)


class PlayerController(QObject):
    track_changed = Signal(object)      # Entry | None
    live_changed = Signal(bool)         # a faixa atual é uma transmissão ao vivo (vem do card ou do próprio link)
    video_mode_changed = Signal(bool)   # seletor Música/Vídeo do Tocando agora
    seeked = Signal(int)                # seek do usuário (o vídeo acompanha na hora)
    state_changed = Signal(str)         # idle | loading | playing | paused
    position_changed = Signal(int)      # ms
    duration_changed = Signal(int)      # ms
    queue_changed = Signal()
    modes_changed = Signal()            # shuffle / repeat
    volume_changed = Signal(int, bool)  # volume 0-100, mudo
    message = Signal(str)               # aviso ao usuário
    started_playing = Signal(int, str)  # play_token, video_id (1º PlayingState da reprodução)
    rate_changed = Signal(float)        # velocidade dos podcasts
    sleep_changed = Signal(object)      # segundos restantes (int) | "track" | None (desligado)

    def __init__(self, api, resolver, backend, parent=None, cache=None):
        super().__init__(parent)
        self.api = api
        self.resolver = resolver
        self.backend = backend
        self.cache = cache            # AudioCache (None = só streaming, como nos testes antigos)
        self._recover_gen = 0         # muda a cada tentativa/fonte: timers antigos não agem
        self._resume_target = None    # (ms, monotonic) da retomada: refeita se o player a desfizer
        self._dl_wait: str | None = None   # esperando o arquivo local desta faixa (falhou no meio)
        self._dl_wanted: set[str] = set()  # próximas da fila que devem ser baixadas
        self.video_mode = False             # modo Vídeo (da sessão): músicas com clipe tocam a versão clipe
        self._cp_pending: dict[str, bool] = {}  # buscas de counterpart (clipe) em andamento: vid -> pedido do usuário
        self._cp_retry_at: dict[str, float] = {}  # falhou: não pergunta de novo antes disso
        self.queue = PlayQueue()
        self.token = 0
        self.duration_ms = 0          # última duração avisada (telas abertas depois pegam daqui)
        self.duration_changed.connect(lambda ms: setattr(self, "duration_ms", int(ms)))
        self.state = "idle"
        self.volume = 80
        self.muted = False
        self._waiting_vid: str | None = None
        self._source_vid: str | None = None
        self._stream = None
        self._resume_pos = 0
        self._last_pos = 0
        self._recoveries = 0
        self._fail_streak = 0
        self._autoplay_tok = None    # token da reprodução que pediu autoplay (None = nenhum pendente)
        self._pause_on_start = False  # usuário pausou enquanto a faixa resolvia
        self._playing_since = None    # monotonic do 1º PlayingState desta reprodução
        self._announced = -1
        self._restore_pos = 0
        self._qgen = 0  # muda quando a fila é substituída (descarta respostas da fila antiga)
        self.episode_rate = 1.0  # velocidade dos podcasts (música sempre 1x)
        self.crossfade_secs = 0.0  # 0 = desligado
        self.autoplay = True       # fim da fila: continua com o rádio da última faixa
        self.normalize = False     # o app liga conforme as configurações
        self._gains: dict[str, float] = {}  # cache de ganho por videoId
        self._gain_pending: set[str] = set()
        self._gain_retry_at: dict[str, float] = {}  # falha de rede: não tenta de novo antes disso
        self._xfade_token = -1
        self.ep_progress: dict[str, int] = {}  # videoId do episódio -> posição (ms) onde parou
        self.ep_meta: dict[str, dict] = {}     # videoId -> Track.to_dict() (para listar os episódios começados)
        self.ep_ignored: dict[str, int] = {}   # episódios que tirei do "Continuar ouvindo" (some até eu voltar a ouvir)
        self.ep_done: dict[str, int] = {}      # episódios ouvidos até o fim (ordem de inserção, limite 1000)
        self.origin = ""                       # "Tocando de …" no painel da fila
        self.origin_route: tuple[str, str] | None = None  # (tipo, id) da página de origem: o "Tocando de" vira link
        self._seek_target: tuple[int, float] | None = None  # (ms, monotonic) do seek de retomada
        # ---- timer de desligamento
        self.clock = time.monotonic       # injetável nos testes
        self.sleep_deadline: float | None = None
        self.sleep_end_of_track = False
        self._fade_step_n = -1            # -1 = sem fade em andamento
        self.FADE_STEPS = 50              # 50 x 100 ms = 5 s
        self._sleep_timer = QTimer(self, interval=1000)
        self._sleep_timer.timeout.connect(self._sleep_tick)
        self._fade_timer = QTimer(self, interval=100)
        self._fade_timer.timeout.connect(self._fade_step)

        resolver.resolved.connect(self._on_resolved)
        if cache is not None:
            cache.ready.connect(self._on_cache_ready)
            cache.failed.connect(self._on_cache_failed)
        backend.position.connect(self._on_position)
        backend.duration.connect(self._on_duration)
        backend.ended.connect(self._on_ended)
        backend.loaded.connect(self._on_loaded)
        backend.failed.connect(self._on_failed)
        backend.playing.connect(self._on_playing)
        backend.set_volume(self.volume)

    # ------------------------------------------------------------------ helpers
    @property
    def current(self):
        return self.queue.current

    @property
    def position(self) -> int:
        return self._last_pos

    def _set_state(self, s: str):
        if s != self.state:
            self.state = s
            self.state_changed.emit(s)

    def _current_duration_ms(self) -> int:
        d = self.backend.dur() if self._source_vid else 0
        if d and d > 0:
            return d
        e = self.current
        secs = (self._stream.duration if self._stream and self._stream.duration else None) or (
            e.track.duration if e else None)
        return int(secs * 1000) if secs else 0

    # ------------------------------------------------------------------ início de faixa
    def _reset_track(self, resume_pos: int = 0):
        """Zera o estado por faixa (comum ao início normal e ao crossfade)."""
        self.token += 1
        self._recover_gen += 1
        self._dl_wait = None
        self._resume_target = None
        self._recoveries = 0
        self._pause_on_start = False
        self._playing_since = None
        self._seek_target = None
        self._resume_pos = resume_pos
        self._last_pos = resume_pos
        self._stream = None
        self._source_vid = None

    @property
    def live(self) -> bool:
        e = self.current
        return bool(e and e.track.is_live)

    @staticmethod
    def _no_local(track) -> bool:
        """Não pré-baixa (lives: HLS sem fim; episódios: longos demais para baixar os próximos)."""
        return track.is_episode or track.is_live

    EPISODE_CACHE_MAX = 200 * 1024 * 1024  # episódio maior que isso não é copiado

    @classmethod
    def _episode_cacheable(cls, info) -> bool:
        """O episódio que está tocando também ganha cópia local de segurança (o YouTube corta o stream no meio),
        se o tamanho for conhecido e razoável."""
        from urllib.parse import parse_qs, urlparse
        try:
            clen = int(parse_qs(urlparse(info.url).query).get("clen", ["0"])[0])
        except (ValueError, TypeError):
            return False
        return 0 < clen <= cls.EPISODE_CACHE_MAX

    def _announce_track(self, e, pos: int):
        self._set_state("loading")
        self.track_changed.emit(e)
        self.live_changed.emit(e.track.is_live)
        self.position_changed.emit(pos)
        self.duration_changed.emit(int((e.track.duration or 0) * 1000))

    def _start(self, resume_pos: int = 0, paused: bool = False):
        e = self.current
        if e is not None and self._normalize(e):  # anterior/jump/repetir para uma entrada na versão errada
            self.queue_changed.emit()
        self._reset_track(resume_pos)
        if paused:
            self._pause_on_start = True  # troca Música/Vídeo com a faixa pausada: carrega sem tocar
        self.backend.stop()
        if not e:
            self._waiting_vid = None
            self._set_state("idle")
            self.track_changed.emit(None)
            return
        if e.track.is_live:
            resume_pos = 0  # ao vivo: sempre do ponto atual da transmissão
            self._resume_pos = self._last_pos = 0
        elif resume_pos == 0 and e.track.is_episode:
            resume_pos = self._episode_resume(e.track)
            self._resume_pos = resume_pos
            self._last_pos = resume_pos
        self._announce_track(e, resume_pos)
        if paused:
            self._set_state("paused")
        if self.video_mode and is_song(e.track) and e.track.counterpart is None:
            self._lookup_counterpart(e)  # começou como música: troca só se a resposta chegar ainda carregando
        self._fetch_gain(e.track.video_id)
        local = self._local_info(e.track)
        if local is not None:  # já está no disco: toca sem rede
            self._waiting_vid = None
            self._play_source(e.track.video_id, local)
            return
        self._waiting_vid = e.track.video_id
        # live: sempre um link novo (o guardado reabre num ponto velho da transmissão, ou nem toca)
        self.resolver.request(e.track.video_id, force=e.track.is_live)

    # ------------------------------------------------------------------ cópia local do áudio
    def _quality(self):
        from .stream import get_quality
        return get_quality()

    def _local_info(self, track):
        """StreamInfo do arquivo no disco (ou None). Episódios nunca usam o cache local."""
        if self.cache is None or track is None or track.is_live:  # (episódio já copiado inteiro toca do disco)
            return None
        path = self.cache.path(track.video_id, self._quality())
        if not path:
            return None
        from PySide6.QtCore import QUrl
        from .stream import StreamInfo
        self.cache.touch(path)
        return StreamInfo(track.video_id, QUrl.fromLocalFile(path).toString(), float("inf"),
                          track.duration, None, None, True)

    def _cache_fetch(self, vid, info, priority):
        if (self.cache is not None and info is not None and not getattr(info, "local", False)
                and not is_live_stream(info)):
            self.cache.fetch(vid, info, priority)

    def _pin_in_use(self, extra=None):
        if self.cache is None:
            return
        cur = self.current
        nxt = self.queue.upcoming(1)
        self.cache.pin([cur.track.video_id if cur else None, nxt[0].track.video_id if nxt else None, extra])

    def _play_source(self, vid: str, info):
        """Toca esta fonte (URL do YouTube ou arquivo local) na faixa atual."""
        self._recover_gen += 1
        self._dl_wait = None
        self._stream = info
        self._source_vid = vid
        cur = self.current
        if cur and cur.track.video_id == vid and is_live_stream(info) and not cur.track.is_live:
            cur.track.is_live = True  # o card não dizia (ex.: veio da fila de uma estação): o link diz
            self._resume_pos = self._last_pos = 0
            self.live_changed.emit(True)
        self.backend.set_source(info.url)
        self.backend.set_rate(self.episode_rate if cur and cur.track.is_episode else 1.0)
        self.backend.set_gain(self._gain_of(vid))
        if self._pause_on_start:
            self._pause_on_start = False
            self._set_state("paused")
        else:
            self.backend.play()
        self._pin_in_use()
        if cur and not cur.track.is_live and (not cur.track.is_episode or self._episode_cacheable(info)):
            self._cache_fetch(vid, info, "current")

    def _try_local_fallback(self) -> bool:
        """Falhou no meio: continua do arquivo local (ou espera ele terminar de baixar). False = não deu."""
        e = self.current
        if self.cache is None or not e or e.track.is_live:
            return False
        vid = e.track.video_id
        if self._stream is not None and getattr(self._stream, "local", False):
            log.warning("arquivo local de %s falhou: descartando", vid)
            self.cache.discard(vid)  # nunca volta para o mesmo arquivo (evita laço)
            return False
        local = self._local_info(e.track)
        if local is not None:
            log.info("streaming de %s falhou em %d ms: continuando do arquivo local", vid, self._last_pos)
            self._resume_pos = self._last_pos
            self._seek_target = None
            self.backend.stop()
            self._play_source(vid, local)
            return True
        if self.cache.downloading(vid):
            log.info("streaming de %s falhou: esperando o arquivo local terminar de baixar", vid)
            self._resume_pos = self._last_pos
            self._source_vid = None
            self._stream = None
            self.backend.stop()
            self._set_state("loading")
            self._waiting_vid = vid
            self._dl_wait = vid
            self._recover_gen += 1
            tok, gen = self.token, self._recover_gen
            QTimer.singleShot(DOWNLOAD_WAIT_MS, lambda: self._dl_timeout(tok, gen, vid))
            return True
        return False

    def _waiting_download(self, vid, tok=None, gen=None) -> bool:
        return (self._dl_wait == vid and self._waiting_vid == vid and self._source_vid is None
                and (tok is None or tok == self.token) and (gen is None or gen == self._recover_gen))

    def _dl_timeout(self, tok, gen, vid):
        if self._waiting_download(vid, tok, gen):
            log.warning("arquivo local de %s não ficou pronto a tempo", vid)
            self._dl_wait = None
            self._recover()

    def _on_cache_ready(self, vid, _path):
        if self._waiting_download(vid):
            local = self._local_info(self.current.track) if self.current else None
            self._dl_wait = None
            self._waiting_vid = None
            if local is not None:
                self._play_source(vid, local)  # retoma em _resume_pos (no loaded)
            else:
                self._recover()

    def _on_cache_failed(self, vid, why):
        if self._waiting_download(vid):
            log.info("download de %s falhou (%s) durante a espera: re-resolvendo", vid, why)
            self._dl_wait = None
            self._recover()

    def _on_resolved(self, vid: str, info, err: str, origin: str):
        if info is not None and origin != "user" and vid in self._dl_wanted:
            self._cache_fetch(vid, info, "preload")  # próxima da fila: já baixa para tocar do disco
        if self._dl_wait is not None and vid == self._dl_wait and origin != "user":
            return  # esperando o arquivo local: link de hover/pré-carga não interrompe a espera
        if vid != self._waiting_vid:
            return
        self._waiting_vid = None
        tok = self.token
        if info is None:
            self._fail_streak += 1
            self.message.emit(f"{err} Pulando…" if self._fail_streak < 3 else err)
            if self._fail_streak >= 3:
                self._fail_streak = 0
                self._set_state("paused")
                return
            QTimer.singleShot(1200, lambda: tok == self.token and self._advance(auto=False))
            return
        self._play_source(vid, info)

    def _on_loaded(self):
        if self._resume_pos > 0 and self._source_vid:
            pos, self._resume_pos = self._resume_pos, 0
            self._seek_target = (pos, time.monotonic())  # ignora posições antigas até o seek valer
            self._resume_target = (pos, time.monotonic())
            self.backend.seek(pos)
        elif self._resume_target is not None and self._source_vid:
            # arquivo local abre tão rápido que o seek feito no 1º "loaded" é desfeito quando o Qt termina
            # de abrir (a posição volta a 0): nos avisos seguintes (até 5 s), se não está lá, pula de novo
            target, t0 = self._resume_target
            if time.monotonic() - t0 > 5:
                self._resume_target = None
            elif self.backend.pos() < target - 2000:
                self._seek_target = (target, time.monotonic())
                self.backend.seek(target)

    def _on_playing(self, playing: bool):
        if self._waiting_vid or not self._source_vid:
            return
        e = self.current
        if not e or e.track.video_id != self._source_vid:
            return
        self._set_state("playing" if playing else "paused")
        if playing:
            if self._playing_since is None:
                self._playing_since = time.monotonic()
            if self._announced != self.token:
                self._announced = self.token
                self.started_playing.emit(self.token, self._source_vid)
                tok = self.token
                QTimer.singleShot(PRELOAD_DELAY_MS, lambda: self._preload_if(tok))

    def _preload_if(self, tok: int):
        if tok == self.token and self.state == "playing":
            self.preload_upcoming()

    def warm(self):
        """Abertura do app: aquece os dois workers do resolvedor (nada se já houve pedido de tocar)."""
        from .stream import WARMUP_PRELOAD, WARMUP_USER
        if self._waiting_vid or self._source_vid:
            return
        cur = self.current
        user_vid = cur.track.video_id if cur else WARMUP_USER
        nxt = [e.track.video_id for e in self.queue.upcoming(1)]
        pre_vid = nxt[0] if nxt and nxt[0] != user_vid else WARMUP_PRELOAD
        self.resolver.warm(user_vid, pre_vid)

    def prefetch(self, video_id: str):
        """Mouse parado numa faixa: resolve antes do clique."""
        if video_id == self._dl_wait:
            return
        if video_id and not (self.current and self.current.track.video_id == video_id and self._source_vid):
            self.resolver.prefetch(video_id)

    def preload_upcoming(self):
        changed = False
        for e in self.queue.upcoming(PRELOAD_COUNT):  # versão certa (música/clipe) ANTES de resolver/baixar/fixar
            if self._normalize(e):
                changed = True
            elif self.video_mode and is_song(e.track) and e.track.counterpart is None:
                self._lookup_counterpart(e)
        if changed:
            self.queue_changed.emit()
        ids = [e.track.video_id for e in self.queue.upcoming(PRELOAD_COUNT)]
        cur = self.current
        ids = [i for i in ids if not cur or i != cur.track.video_id]
        if ids:
            self.resolver.preload(ids)
            for i in ids:
                self._fetch_gain(i)
        if self.cache is not None:  # baixa as próximas (músicas) para a troca não depender da rede
            ups = [e for e in self.queue.upcoming(PRELOAD_COUNT) if e.track.video_id in ids and not self._no_local(e.track)]
            self._dl_wanted = {e.track.video_id for e in ups}
            for e in ups:
                info = self.resolver.cached(e.track.video_id)
                if info is not None:
                    self._cache_fetch(e.track.video_id, info, "preload")

    # ------------------------------------------------------------------ modo Vídeo
    def _wanted(self, t):
        """Versão que a entrada deve ter agora: clipe (modo Vídeo, música com clipe) ou a música (modo Música)."""
        if t is None:
            return None
        if self.video_mode and is_song(t) and isinstance(t.counterpart, dict):
            return video_twin(t)
        if not self.video_mode and t.twin is not None:
            return t.twin
        return None

    def _normalize(self, e) -> bool:
        new = self._wanted(e.track) if e is not None else None
        if new is None:
            return False
        e.track = new
        return True

    def set_video_mode(self, on: bool):
        on = bool(on)
        if on == self.video_mode:
            return
        self.video_mode = on  # antes da troca: o _start não pode desfazer
        cur = self.current
        if cur is not None:
            new = self._wanted(cur.track)
            if new is not None:
                self._swap_current(new)
            elif on and is_song(cur.track) and cur.track.counterpart is None:
                self._lookup_counterpart(cur, user=True)
            elif on and is_song(cur.track) and cur.track.counterpart is False:
                self._no_video()
                return
        self.video_mode_changed.emit(on)
        if cur is not None:
            self.preload_upcoming()

    def _no_video(self):
        self.message.emit("Esta música não tem vídeo.")
        self.video_mode = False
        self.video_mode_changed.emit(False)

    def _swap_current(self, new):
        """Troca a faixa atual entre música e clipe, na posição proporcional e no mesmo estado (pausada continua)."""
        e = self.current
        pos = self._last_pos or self._restore_pos
        old_ms = self._current_duration_ms()
        new_ms = int((new.duration or 0) * 1000)
        if pos and old_ms > 0 and new_ms > 0:
            pos = round(pos * new_ms / old_ms)
        elif new_ms > 0:
            pos = min(pos, new_ms)
        paused = self.state in ("paused", "idle")
        e.track = new
        self._restore_pos = 0
        self.queue_changed.emit()
        self._start(resume_pos=pos, paused=paused)

    def _lookup_counterpart(self, entry, user: bool = False):
        """Itens de álbum/playlist/busca não dizem qual é o clipe: pergunta (get_watch_playlist, 1 faixa)."""
        t = entry.track
        vid = t.video_id
        if vid in self._cp_pending:
            self._cp_pending[vid] = self._cp_pending[vid] or user  # pedido do usuário no meio: a resposta vale como dele
            return
        if not user and time.monotonic() < self._cp_retry_at.get(vid, 0):
            return
        self._cp_pending[vid] = user

        def fail():
            self._cp_retry_at[vid] = time.monotonic() + 60
            was_user = self._cp_pending.pop(vid, user)
            if was_user and self.video_mode and self.current is entry and entry.track is t:
                self.message.emit("Não foi possível buscar o vídeo agora.")
                self.video_mode = False
                self.video_mode_changed.emit(False)

        def ok(res):
            tracks = (res or {}).get("tracks") or []
            first = tracks[0] if tracks and tracks[0].get("videoId") == vid else None
            if first is None:  # resposta vazia/estranha: não conclui "sem clipe" (tenta de novo depois)
                fail()
                return
            was_user = self._cp_pending.pop(vid, user)
            cp = first.get("counterpart")
            t.counterpart = cp if isinstance(cp, dict) and cp.get("videoId") else False
            if not t.video_type and first.get("videoType"):
                t.video_type = first["videoType"]
            self._counterpart_known(entry, t, was_user)

        def err(_e):
            fail()
        dispatcher.run_async(self.api.watch, vid, None, False, False, 1, on_ok=ok, on_err=err)

    def _counterpart_known(self, entry, t, user: bool):
        if not self.video_mode or entry.track is not t:  # mudou o modo ou a entrada já trocou
            return
        if entry is self.current:
            if has_own_video(t):  # descobriu que a própria faixa já é um vídeo: só a tela precisa saber
                self.video_mode_changed.emit(True)
                return
            new = self._wanted(t)
            if new is None:
                if user:
                    self._no_video()
                return
            if user or self.state == "loading":  # começou sozinha: só troca se ainda nem tocou
                self._swap_current(new)
        elif entry in self.queue.entries and self._normalize(entry):
            self.queue_changed.emit()
            self.preload_upcoming()  # o clipe da próxima é resolvido/baixado antes de ela começar

    # ------------------------------------------------------------------ normalização
    def _gain_of(self, vid: str) -> float:
        return self._gains.get(vid, 1.0) if self.normalize else 1.0

    def _fetch_gain(self, vid: str):
        if not self.normalize or vid in self._gains or vid in self._gain_pending:
            return
        if self._gain_retry_at.get(vid, 0) > self.clock():
            return
        loud = getattr(self.api, "loudness", None)
        if loud is None:
            return
        self._gain_pending.add(vid)

        def ok(lkfs):
            self._gain_pending.discard(vid)
            self._gains[vid] = gain_for_loudness(lkfs)
            if len(self._gains) > 500:
                self._gains.pop(next(iter(self._gains)))
            if self._source_vid == vid:
                self.backend.set_gain(self._gain_of(vid))

        def err(e):
            self._gain_pending.discard(vid)
            self._gain_retry_at[vid] = self.clock() + 600  # evita repetir a cada preload
            if len(self._gain_retry_at) > 500:
                self._gain_retry_at.pop(next(iter(self._gain_retry_at)))
            log.info("loudness indisponível para %s: %s", vid, type(e).__name__)

        dispatcher.run_async(loud, vid, on_ok=ok, on_err=err)

    def set_normalize(self, on: bool):
        self.normalize = bool(on)
        if self._source_vid:
            self.backend.set_gain(self._gain_of(self._source_vid))
            self._fetch_gain(self._source_vid)

    # ------------------------------------------------------------------ crossfade
    def set_crossfade(self, seconds: float):
        self.crossfade_secs = max(0.0, min(12.0, float(seconds)))

    def _maybe_crossfade(self, ms: int):
        if (self.crossfade_secs <= 0 or self.state != "playing" or self._seek_target is not None
                or self._xfade_token == self.token or self.queue.repeat == REPEAT_ONE
                or self.sleep_deadline is not None or self.sleep_end_of_track or self._fade_step_n >= 0
                or not hasattr(self.backend, "crossfade_to")):
            return
        cur = self.current
        nxt = self.queue.upcoming(1)
        if not cur or not nxt or cur.track.is_episode or nxt[0].track.is_episode:
            return
        cf = int(self.crossfade_secs * 1000)
        dur = self._current_duration_ms()
        if dur <= 2 * cf + 5000 or dur - ms > cf:
            return
        info = self._local_info(nxt[0].track) or self.resolver.cached(nxt[0].track.video_id)
        if info is None:
            return  # próxima ainda não resolvida: segue o fluxo normal no fim
        self._xfade_token = self.token
        e = self.queue.next(auto=True)
        self.queue_changed.emit()
        self._reset_track(0)
        self._xfade_token = self.token  # um disparo por reprodução
        self._waiting_vid = None
        self._stream = info
        self._source_vid = e.track.video_id
        self._announce_track(e, 0)
        self._fetch_gain(e.track.video_id)
        self._pin_in_use(extra=cur.track.video_id)  # a que sai continua aberta durante o crossfade
        self.backend.crossfade_to(info.url, self.crossfade_secs, self._gain_of(e.track.video_id))

    def _on_position(self, ms: int):
        if (self._fail_streak and self._playing_since is not None
                and time.monotonic() - self._playing_since > 10):
            self._fail_streak = 0  # tocou de verdade: a sequência de falhas acabou
        if self._source_vid and not self._waiting_vid and self._resume_pos == 0:
            if self._seek_target is not None:
                target, t0 = self._seek_target
                if ms < target - 5000 and time.monotonic() - t0 < 3:
                    return  # posição de antes do seek de retomada terminar
                self._seek_target = None
            self._last_pos = ms
            self.position_changed.emit(ms)
            cur = self.current
            if cur and cur.track.is_episode and ms > 0 and cur.track.video_id == self._source_vid:
                self._save_ep_progress(self._source_vid, ms)
            self._maybe_crossfade(ms)

    def _on_duration(self, ms: int):
        if ms > 0 and self._source_vid:
            self.duration_changed.emit(ms)

    # ------------------------------------------------------------------ falhas e fim
    def _on_ended(self):
        e = self.current
        if not e or e.track.video_id != self._source_vid or self._waiting_vid:
            return
        if e.track.is_live and self._recoveries < len(RECOVER_DELAYS_MS):
            log.warning("transmissão ao vivo %s parou: reconectando", e.track.video_id)
            self._recover()  # live não "termina": caiu, reconecta
            return
        dur = self._current_duration_ms()
        if dur > 0 and self._last_pos < dur - 3000:
            log.warning("fim prematuro em %s (%d/%d ms): recuperando", e.track.video_id, self._last_pos, dur)
            if self._try_local_fallback():
                return
            if self._recoveries < len(RECOVER_DELAYS_MS):
                self._recover()
                return
        if e.track.is_episode:
            self.ep_progress.pop(e.track.video_id, None)  # ouvido até o fim
            self._mark_done(e.track.video_id)
        if self._should_stop_for_sleep():
            return
        self._advance(auto=True)

    def _on_failed(self, msg: str):
        e = self.current
        if not e or e.track.video_id != self._source_vid or self._waiting_vid:
            return
        log.warning("erro de reprodução em %s: %s", e.track.video_id, msg)
        if self._try_local_fallback():
            return
        if self._recoveries < len(RECOVER_DELAYS_MS):
            self._recover()
        else:
            self._fail_streak += 1
            if self._fail_streak >= 3:
                self._fail_streak = 0
                self.message.emit("Falha ao tocar a faixa.")
                self.backend.stop()
                self._set_state("paused")
                return
            self.message.emit("Falha ao tocar a faixa. Pulando…")
            tok = self.token
            QTimer.singleShot(800, lambda: tok == self.token and self._advance(auto=False))

    def _recover(self):
        """Pede um link novo e retoma na mesma posição; espera mais a cada tentativa e alterna o cliente."""
        e = self.current
        n = self._recoveries
        self._recoveries += 1
        self._pause_on_start = False
        self._resume_pos = 0 if e.track.is_live else self._last_pos
        self._source_vid = None
        self._stream = None
        self._dl_wait = None
        self.backend.stop()
        self._set_state("loading")
        vid = e.track.video_id
        self._waiting_vid = vid
        self._recover_gen += 1
        delays = RECOVER_DELAYS_MS
        delay = delays[min(n, len(delays) - 1)] if delays else 0
        alt = n % 2 == 1
        if n >= 1:
            self.message.emit("O YouTube recusou o áudio; tentando de novo…")
        if delay <= 0:
            self.resolver.request(vid, force=True, alt=alt, rebuild=True)
            return
        tok, gen = self.token, self._recover_gen

        def later():
            if (tok == self.token and gen == self._recover_gen and self._waiting_vid == vid
                    and self._source_vid is None):
                self.resolver.request(vid, force=True, alt=alt, rebuild=True)
        QTimer.singleShot(delay, later)

    def _advance(self, auto: bool):
        before = self.current
        e = self.queue.next(auto=auto)
        if e is not None:
            if auto and self.queue.repeat == REPEAT_ONE and e is before and self._source_vid:
                self.backend.seek(0)
                self.backend.play()
                return
            self.queue_changed.emit()
            self._start()
            return
        self._autoplay(before, keep_state=not auto and self.state in ("playing", "paused"))

    def set_autoplay(self, on: bool):
        self.autoplay = bool(on)

    def _autoplay(self, seed, keep_state: bool = False):
        """Fim da fila: busca o rádio da última faixa. keep_state=True quando o usuário clicou
        Próxima e a faixa atual continua tocando (o estado não muda se o autoplay falhar)."""
        if not self.autoplay:  # reprodução automática desligada
            if keep_state:
                self.message.emit("Fim da fila")
            else:
                self._set_state("idle")
            return
        if not seed:
            self._set_state("idle")
            return
        if self._autoplay_tok == self.token:
            return  # já pedido para esta reprodução
        self._autoplay_tok = tok = self.token
        if not keep_state:
            self._set_state("loading")

        def finish_without_new(msg):
            self._autoplay_tok = None
            self.message.emit(msg)
            if not keep_state:
                self._set_state("idle")

        def ok(res):
            self._autoplay_tok = None
            new = self.queue.extend_unique(tracks_from((res or {}).get("tracks")))
            self.queue_changed.emit()
            if new and self.queue.next() is not None:
                self._start()
            else:
                finish_without_new("Fim da fila.")

        def err(e):
            finish_without_new("Não foi possível carregar mais músicas.")

        def guard():
            return tok == self.token

        dispatcher.run_async(self.api.watch, seed.track.video_id, None, True, False, 25,
                             on_ok=ok, on_err=err, guard=guard)

    # ------------------------------------------------------------------ comandos
    def play_tracks(self, tracks: list[Track], start: int = 0, shuffle: bool | None = None, origin: str = "Fila",
                    route: tuple[str, str] | None = None):
        if not tracks:
            return
        self._user_action()
        self.origin = origin
        self.origin_route = route
        if shuffle is not None and shuffle != self.queue.shuffle:
            self.queue.set_shuffle(shuffle)
            self.modes_changed.emit()
        if shuffle:
            start = random.randrange(len(tracks))
        self._qgen += 1
        self.queue.set_tracks(tracks, start)
        self.queue_changed.emit()
        self._start()

    def play_radio(self, track: Track):
        """Como no YouTube Music: toca a faixa e monta a fila com o "a seguir" dela."""
        self._qgen += 1
        g = self._qgen
        self.origin = f"Rádio · {track.title}"
        self.origin_route = None
        self.queue.set_tracks([track], 0)
        self.queue_changed.emit()
        self._start()
        dispatcher.run_async(
            self.api.watch, track.video_id, None, False, False, 50,
            on_ok=lambda res: self._extend(res),
            on_err=lambda e: log.warning("watch falhou: %s", e),
            guard=lambda: g == self._qgen)

    def play_watch(self, playlist_id: str, radio: bool = False, shuffle: bool = False, origin: str = ""):
        """Rádio/aleatório de uma playlist ou álbum (via get_watch_playlist)."""
        self._qgen += 1
        g = self._qgen
        self.message.emit("Carregando…")

        def ok(res):
            tr = tracks_from((res or {}).get("tracks"))
            if tr:
                self.play_tracks(tr, 0, origin=origin or ("Rádio" if radio else "Fila"))
            else:
                self.message.emit("Nada para tocar.")

        dispatcher.run_async(self.api.watch, None, playlist_id, radio, shuffle, 50, on_ok=ok,
                             on_err=lambda e: self.message.emit("Falha ao carregar a fila."),
                             guard=lambda: g == self._qgen)

    def _extend(self, res):
        new = self.queue.extend_unique(tracks_from((res or {}).get("tracks")))
        if new:
            self.queue_changed.emit()
            if self.state == "playing":
                self.preload_upcoming()

    def add(self, tracks: list[Track]):
        was_empty = not self.queue.entries
        self.queue.add(tracks)
        self.queue_changed.emit()
        if was_empty:
            self._start()
        elif self.state == "playing":
            self.preload_upcoming()  # a faixa adicionada pode ter virado a próxima

    def play_next(self, tracks: list[Track]):
        was_empty = not self.queue.entries
        self.queue.play_next(tracks)
        self.queue_changed.emit()
        if was_empty:
            self._start()
        elif self.state == "playing":
            self.preload_upcoming()

    def jump(self, pos: int):
        self._user_action()
        if self.queue.jump(pos):
            self.queue_changed.emit()
            self._start()

    def remove(self, pos: int):
        was_last = pos == len(self.queue) - 1
        was_current = self.queue.remove(pos)
        self.queue_changed.emit()
        if was_current:
            if was_last and self.queue.repeat != "all":
                self.stop()  # removeu a última e atual: fim da fila
            elif self.queue.current:
                self._start()
            else:
                self.stop()

    def move(self, src: int, dst: int):
        self.queue.move(src, dst)
        self.queue_changed.emit()

    def clear_queue(self):
        self._qgen += 1
        self.queue.clear()
        self.queue_changed.emit()
        self.stop()

    def stop(self):
        self._user_action()
        self.token += 1
        self._waiting_vid = None
        self._source_vid = None
        self._stream = None
        self.backend.stop()
        self._set_state("idle")
        self.track_changed.emit(self.current)

    def next(self):
        self._user_action()
        self._advance(auto=False)

    def prev(self):
        self._user_action()
        if self._source_vid and self._last_pos > 3000 and not self.live:  # live não volta ao início
            self.seek(0)
            return
        if self.queue.prev() is not None:
            self.queue_changed.emit()
            self._start()

    def play(self):
        e = self.current
        if not e:
            return
        if self._waiting_vid and self._pause_on_start:
            self._pause_on_start = False  # desfaz a pausa pedida durante o carregamento
            self._set_state("loading")
            return
        if self.state == "playing" or self.state == "loading":
            return
        if e.track.is_live:  # depois de parar: reconecta no ponto atual da transmissão (não toca atrasado)
            self._start()
            return
        if self._source_vid == e.track.video_id and self._stream and self._stream.valid():
            self.backend.play()
        else:
            # sem fonte (fila restaurada) ou URL perto de expirar: resolve de novo e volta à posição
            pos = self._last_pos or self._restore_pos
            self._restore_pos = 0
            self._start(resume_pos=pos)

    def pause(self):
        self._user_action()
        if self.state == "playing" and self.live:  # ■ parar: ao voltar, reconecta no ao vivo
            self.backend.stop()
            self._set_state("paused")
        elif self.state == "playing":
            self.backend.pause()
        elif self.state == "loading" and self._waiting_vid:
            self._pause_on_start = True
            self._set_state("paused")

    def media_button(self, name: str):
        """Teclas de mídia/overlay do Windows (método de QObject => roda na thread da UI)."""
        {"play": self.play, "pause": self.pause, "next": self.next, "previous": self.prev,
         "stop": self.pause}.get(name, lambda: None)()

    def toggle(self):
        if self.state in ("playing", "loading"):
            self.pause()
        else:
            self.play()

    def seek(self, ms: int):
        self._user_action()
        self._seek_target = None  # seek do usuário substitui o de retomada
        self._resume_target = None
        if self._waiting_vid:
            self._resume_pos = int(ms)  # aplicado quando a mídia carregar
            self._last_pos = int(ms)
            self.position_changed.emit(int(ms))
            self.seeked.emit(int(ms))
            return
        if self._source_vid:
            self._resume_pos = 0  # a retomada pendente (arquivo local abrindo) não desfaz o seek do usuário
            self._last_pos = int(ms)
            self.backend.seek(int(ms))
            self.position_changed.emit(int(ms))
            self.seeked.emit(int(ms))
        elif self.current:
            self._restore_pos = int(ms)
            self._last_pos = int(ms)
            self.position_changed.emit(int(ms))
            self.seeked.emit(int(ms))

    def set_volume(self, v: int):
        self._user_action()
        self.volume = max(0, min(100, int(v)))
        self.backend.set_volume(self.volume)
        if self.muted and self.volume > 0:
            self.muted = False
            self.backend.set_muted(False)
        self.volume_changed.emit(self.volume, self.muted)

    def toggle_mute(self):
        self._user_action()
        self.muted = not self.muted
        self.backend.set_muted(self.muted)
        self.volume_changed.emit(self.volume, self.muted)

    # ------------------------------------------------------------------ timer de desligamento
    def set_sleep_minutes(self, minutes: float):
        self._cancel_fade()
        self.sleep_end_of_track = False
        self.sleep_deadline = self.clock() + minutes * 60
        self._sleep_timer.start()
        self.sleep_changed.emit(self.sleep_remaining())

    def set_sleep_end_of_track(self):
        self._cancel_fade()
        self.sleep_deadline = None
        self.sleep_end_of_track = True
        self._sleep_timer.stop()
        self.sleep_changed.emit("track")

    def cancel_sleep(self):
        armed = self.sleep_deadline is not None or self.sleep_end_of_track
        self._cancel_fade()
        self.sleep_deadline = None
        self.sleep_end_of_track = False
        self._sleep_timer.stop()
        if armed:
            self.sleep_changed.emit(None)

    def sleep_remaining(self):
        if self.sleep_end_of_track:
            return "track"
        if self.sleep_deadline is None:
            return None
        return max(0, int(round(self.sleep_deadline - self.clock())))

    def _sleep_tick(self):
        if self.sleep_deadline is None:
            self._sleep_timer.stop()
            return
        if self._fade_step_n >= 0:
            return
        if self.clock() >= self.sleep_deadline:
            if self.state in ("playing", "loading"):
                self._fade_step_n = 0
                self._fade_timer.start()
            else:
                self.cancel_sleep()  # já estava parado: só desarma
            return
        self.sleep_changed.emit(self.sleep_remaining())

    def _fade_step(self):
        """Uma etapa do fade de 5 s; mexe só no volume do backend (o slider não anda)."""
        if self._fade_step_n < 0:
            self._fade_timer.stop()
            return
        self._fade_step_n += 1
        k = self._fade_step_n / self.FADE_STEPS
        if k >= 1:
            self._fade_timer.stop()
            self._fade_step_n = -1
            self.backend.set_volume(self.volume)  # o próximo "tocar" não sai mudo
            was_active = self.state in ("playing", "loading")
            self.sleep_deadline = None
            self._sleep_timer.stop()
            self.pause()  # o pause do controlador trata também "loading" (troca de faixa no meio do fade)
            self.sleep_changed.emit(None)
            if was_active:
                self.message.emit("Timer: reprodução pausada.")
            return
        self.backend.set_volume(self.volume * (1 - k))

    def _cancel_fade(self):
        if self._fade_step_n >= 0:
            self._fade_step_n = -1
            self._fade_timer.stop()
            self.backend.set_volume(self.volume)

    def _user_action(self):
        """Pausar/pular/buscar/mexer no volume durante o fade = usuário acordado: desarma o timer."""
        if self._fade_step_n >= 0:
            self.cancel_sleep()

    def _should_stop_for_sleep(self) -> bool:
        """Chamado no fim natural da faixa (depois da recuperação de quedas)."""
        if not self.sleep_end_of_track:
            return False
        self.sleep_end_of_track = False
        self.sleep_changed.emit(None)
        # deixa a PRÓXIMA faixa pronta (pausada): ao acordar, Play continua a fila em vez de repetir
        e = self.queue.next(auto=False)
        if e is not None:
            self.queue_changed.emit()
            self.token += 1
            self._source_vid = None
            self._stream = None
            self._waiting_vid = None
            self._last_pos = 0
            self._restore_pos = 0
            self.backend.stop()
            self.track_changed.emit(e)
            self.position_changed.emit(0)
            self.duration_changed.emit(int((e.track.duration or 0) * 1000))
        self._set_state("paused")
        self.message.emit("Timer: parou no fim da faixa.")
        return True

    def set_episode_rate(self, r: float):
        self.episode_rate = max(0.5, min(2.0, float(r)))
        cur = self.current
        if cur and cur.track.is_episode and self._source_vid:
            self.backend.set_rate(self.episode_rate)
        self.rate_changed.emit(self.episode_rate)

    def _save_ep_progress(self, vid: str, ms: int):
        dur = self.backend.dur() if self._source_vid == vid else 0
        if dur and dur > 0 and dur - ms < 60_000:
            self.ep_progress.pop(vid, None)  # praticamente terminado
            self._mark_done(vid)
            return
        self.ep_progress.pop(vid, None)  # reinsere no fim: a ordem do dicionário = mais recente por último
        self.ep_progress[vid] = int(ms)
        cur = self.current
        if cur is not None and cur.track.video_id == vid:  # título/capa/duração para o "Continuar ouvindo"
            self.ep_meta[vid] = cur.track.to_dict()
        self.ep_done.pop(vid, None)  # voltou a ouvir: não está mais "ouvido"
        self.ep_ignored.pop(vid, None)
        if len(self.ep_progress) > 300:
            for k in list(self.ep_progress)[:50]:
                self.ep_progress.pop(k, None)

    def ignore_episode(self, vid: str):
        """Tira o episódio do "Continuar ouvindo" (clique sem querer, ou já ouvido com o tempo errado)."""
        self.ep_progress.pop(vid, None)
        self.ep_meta.pop(vid, None)
        self._mark_done(vid)
        self.ep_ignored.pop(vid, None)
        self.ep_ignored[vid] = 1
        while len(self.ep_ignored) > 1000:
            self.ep_ignored.pop(next(iter(self.ep_ignored)))

    def _mark_done(self, vid: str):
        self.ep_done.pop(vid, None)
        self.ep_done[vid] = 1
        while len(self.ep_done) > 1000:
            self.ep_done.pop(next(iter(self.ep_done)))

    def resume_position(self, track) -> int:
        """Mesma regra da retomada, sem efeitos colaterais (para a UI decidir o cartão "Continuar")."""
        pos = self.ep_progress.get(track.video_id, 0)
        dur = (track.duration or 0) * 1000
        if pos < 30_000 or (dur and dur - pos < 60_000):
            return 0
        return pos

    def update_episode_meta(self, meta: dict) -> list[str]:
        """Grava dados novos de episódios e corrige o autor (id do podcast) nas faixas que já estão na fila."""
        self.ep_meta.update(meta)
        fixed = []
        for e in self.queue.entries:
            m = meta.get(e.track.video_id)
            if m and e.track.is_episode and any(str(a.get("id") or "").startswith("MPSP") for a in m.get("a") or []):
                e.track.artists = [dict(a) for a in m["a"]]
                fixed.append(e.track.video_id)
        return fixed

    def started_episodes(self, limit: int = 50) -> list[dict]:
        """Episódios começados aqui e não terminados (mais recente primeiro), como itens de card do Início."""
        out = []
        for vid in reversed(list(self.ep_progress)):
            d, pos = self.ep_meta.get(vid), self.ep_progress[vid]
            if not d or pos <= 0:
                continue
            dur = int(d.get("d") or 0)
            pct = int(pos / 10 / dur) if dur else 0
            item = {"title": d.get("t") or "", "videoId": vid, "videoType": "MUSIC_VIDEO_TYPE_PODCAST_EPISODE",
                    "thumbnails": d.get("th") or [], "artists": d.get("a") or [], "progress": max(1, min(97, pct))}
            if dur:
                left = max(1, (dur * 1000 - pos) // 60000)
                item["duration"] = f"{dur // 3600} h {dur % 3600 // 60} min" if dur >= 3600 else f"{dur // 60} min"
                item["progressText"] = f"{left} min restantes"
            out.append(item)
            if len(out) >= limit:
                break
        return out

    def _episode_resume(self, track) -> int:
        """Posição para retomar o episódio (0 se quase no início ou quase no fim)."""
        pos = self.ep_progress.get(track.video_id, 0)
        dur = (track.duration or 0) * 1000
        if pos < 30_000 or (dur and dur - pos < 60_000):
            return 0
        from .models import fmt_time
        self.message.emit(f"Retomando de {fmt_time(pos / 1000)}")
        return pos

    def toggle_shuffle(self):
        self.queue.set_shuffle(not self.queue.shuffle)
        self.modes_changed.emit()
        self.queue_changed.emit()
        if self.state == "playing":
            self.preload_upcoming()

    def cycle_repeat(self):
        self.queue.cycle_repeat()
        self.modes_changed.emit()

    # ------------------------------------------------------------------ persistência
    def snapshot(self) -> dict:
        pos = self._last_pos or self._restore_pos
        cur = self.current
        if cur is not None and cur.track.twin is not None:  # salva a música (o modo Vídeo é da sessão)
            a, b = cur.track.duration, cur.track.twin.duration
            if pos and a and b:
                pos = min(round(pos * b / a), b * 1000)
        return {
            "queue": [(e.track.twin or e.track).to_dict() for e in self.queue.entries[:500]],
            "index": self.queue.index,
            "pos": pos,
            "repeat": self.queue.repeat,
            "shuffle": self.queue.shuffle,
            "volume": self.volume,
            "muted": self.muted,
            "ep_rate": self.episode_rate,
            "ep_progress": dict(list(self.ep_progress.items())[-300:]),
            "ep_meta": {k: v for k, v in self.ep_meta.items() if k in self.ep_progress},
            "ep_done": list(self.ep_done)[-1000:],
            "ep_ignored": list(self.ep_ignored)[-1000:],
            "user": [e.user for e in self.queue.entries[:500]],
            "origin": self.origin,
            "origin_route": list(self.origin_route) if self.origin_route else None,
        }

    def restore(self, snap: dict):
        """Restaura sem tocar. Não guarda URLs (expiram)."""
        try:
            self.volume = int(snap.get("volume", self.volume))
            self.muted = bool(snap.get("muted", False))
            self.backend.set_volume(self.volume)
            self.backend.set_muted(self.muted)
            self.volume_changed.emit(self.volume, self.muted)
            self.queue.repeat = snap.get("repeat") if snap.get("repeat") in ("off", "all", "one") else "off"
            self.episode_rate = max(0.5, min(2.0, float(snap.get("ep_rate", 1.0))))
            prog = snap.get("ep_progress") or {}
            self.ep_progress = {str(k): int(v) for k, v in prog.items()} if isinstance(prog, dict) else {}
            meta = snap.get("ep_meta") or {}
            self.ep_meta = {str(k): v for k, v in meta.items() if isinstance(v, dict)} if isinstance(meta, dict) else {}
            done = snap.get("ep_done") or []
            self.ep_done = {str(v): 1 for v in done} if isinstance(done, list) else {}
            ign = snap.get("ep_ignored") or []
            self.ep_ignored = {str(v): 1 for v in ign} if isinstance(ign, list) else {}
            self.origin = str(snap.get("origin") or "")
            r = snap.get("origin_route")
            self.origin_route = (str(r[0]), str(r[1])) if isinstance(r, (list, tuple)) and len(r) == 2 else None
            self._qgen += 1
            tracks = [t for t in (Track.from_dict(d) for d in snap.get("queue") or []) if t]
            idx = int(snap.get("index", 0))
            self.queue.set_tracks(tracks, idx if 0 <= idx < len(tracks) else 0)
            flags = snap.get("user") or []
            if isinstance(flags, list):
                for e, f in zip(self.queue.entries, flags):
                    e.user = bool(f)
            if snap.get("shuffle"):
                # a ordem embaralhada já foi salva; só marca o modo sem embaralhar de novo
                self.queue._original = list(self.queue.entries)
            self._restore_pos = max(0, int(snap.get("pos", 0)))
            self._last_pos = self._restore_pos
        except (TypeError, ValueError) as e:
            log.warning("estado salvo inválido: %s", e)
            self.queue.clear()
        self.modes_changed.emit()
        self.queue_changed.emit()
        if self.current:
            self._set_state("paused")
            self.track_changed.emit(self.current)
            self.position_changed.emit(self._restore_pos)
            self.duration_changed.emit(int((self.current.track.duration or 0) * 1000))
