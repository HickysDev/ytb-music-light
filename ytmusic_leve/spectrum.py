"""Espectro do áudio que está tocando (para as barras do fundo da tela cheia).

Usa o QAudioBufferOutput do Qt, que entrega os mesmos buffers que vão para a caixa de som, no ritmo da reprodução.
Só fica ligado com a tela cheia aberta (fora dela o player não gera nada). Sem numpy: o buffer é reduzido a ~12 kHz
(média de 4 amostras) e analisado por uma FFT de 512 pontos em Python puro — cerca de 2–3 ms, ~22 vezes por segundo.
"""
from __future__ import annotations

import cmath
import math
import time
from array import array

from PySide6.QtCore import QObject, QTimer, Signal

N_BANDS = 72
WIN = 512              # amostras (já reduzidas) por análise
DECIM = 4
MIN_INTERVAL = 0.045   # s entre análises (~22/s)
F_LOW, F_HIGH = 35.0, 5200.0

_TW = [cmath.exp(-2j * math.pi * k / WIN) for k in range(WIN // 2)]
_REV = []
_bits = WIN.bit_length() - 1
for _i in range(WIN):
    _REV.append(int(format(_i, f"0{_bits}b")[::-1], 2))
_HANN = [0.5 - 0.5 * math.cos(2 * math.pi * i / (WIN - 1)) for i in range(WIN)]


def fft_mag(samples: list[float]) -> list[float]:
    """Magnitudes (WIN/2) de uma FFT radix-2 iterativa."""
    a = [complex(samples[_REV[i]] * _HANN[_REV[i]], 0.0) for i in range(WIN)]
    size = 2
    while size <= WIN:
        half, step = size // 2, WIN // size
        for start in range(0, WIN, size):
            k = 0
            for j in range(start, start + half):
                t = _TW[k] * a[j + half]
                a[j + half] = a[j] - t
                a[j] += t
                k += step
        size *= 2
    return [abs(a[i]) for i in range(WIN // 2)]


def band_edges(rate: int) -> list[tuple[int, int]]:
    """Faixas log-espaçadas (bins da FFT) de F_LOW a F_HIGH para a taxa já reduzida."""
    eff = rate / DECIM
    hz_per_bin = eff / WIN
    edges = []
    for b in range(N_BANDS):
        lo = F_LOW * (F_HIGH / F_LOW) ** (b / N_BANDS)
        hi = F_LOW * (F_HIGH / F_LOW) ** ((b + 1) / N_BANDS)
        i0 = int(lo / hz_per_bin)
        i1 = max(i0 + 1, int(hi / hz_per_bin))
        edges.append((min(i0, WIN // 2 - 1), min(i1, WIN // 2)))
    return edges


class Spectrum(QObject):
    levels = Signal(object)   # list[float] 0..1 (N_BANDS)

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.enabled = False
        self._outs: dict[int, tuple] = {}     # id(player) -> (player, QAudioBufferOutput)
        self._ring: list[float] = []
        self._last = 0.0
        self._peak = 1e-3                     # ganho automático: faixas baixinhas também mexem as barras
        self._edges: list = []
        self._edges_rate = 0
        # o 2º player do crossfade só nasce depois da troca de faixa: confere de vez em quando se há player sem saída
        self._watch = QTimer(self, interval=1000)
        self._watch.timeout.connect(self.refresh)

    # ---- liga/desliga
    def enable(self, on: bool):
        self.enabled = on
        self._watch.start() if on else self._watch.stop()
        self.refresh()

    def refresh(self):
        """Liga o buffer de saída em todos os players de áudio (o crossfade cria o 2º depois)."""
        players = [getattr(b, "p", None) for b in getattr(self.backend, "players", [self.backend])]
        players = [p for p in players if p is not None and hasattr(p, "setAudioBufferOutput")]
        if self.enabled:
            from PySide6.QtMultimedia import QAudioBufferOutput
            for p in players:
                if id(p) in self._outs:
                    continue
                out = QAudioBufferOutput(self)
                out.audioBufferReceived.connect(lambda buf, p=p: self._buffer(p, buf))
                p.setAudioBufferOutput(out)
                self._outs[id(p)] = (p, out)
        else:
            for p, out in list(self._outs.values()):
                try:
                    p.setAudioBufferOutput(None)
                except RuntimeError:
                    pass
                out.deleteLater()
            self._outs.clear()
            self._ring.clear()

    # ---- análise
    def _is_active(self, player) -> bool:
        act = getattr(self.backend, "active", self.backend)
        return getattr(act, "p", None) is player

    def _buffer(self, player, buf):
        if not self.enabled or not self._is_active(player):
            return
        try:
            fmt = buf.format()
            ch = max(1, fmt.channelCount())
            rate = fmt.sampleRate() or 48000
            mv = buf.constData()
            kind = str(fmt.sampleFormat())
            if "Float" in kind:
                data = array("f")
            elif "Int16" in kind:
                data = array("h")
            else:
                return
            data.frombytes(bytes(mv)[: (len(bytes(mv)) // data.itemsize) * data.itemsize])
        except (RuntimeError, ValueError, TypeError):
            return
        scale = 1.0 if data.typecode == "f" else 1 / 32768
        mono = data[0::ch]  # só o canal esquerdo basta para o desenho
        g = DECIM
        n = (len(mono) // g) * g
        red = [(mono[i] + mono[i + 1] + mono[i + 2] + mono[i + 3]) * (scale / g) for i in range(0, n, g)]
        self._ring.extend(red)
        if len(self._ring) > WIN * 2:
            del self._ring[: len(self._ring) - WIN]
        now = time.monotonic()
        if len(self._ring) < WIN or now - self._last < MIN_INTERVAL:
            return
        self._last = now
        if rate != self._edges_rate:
            self._edges, self._edges_rate = band_edges(rate), rate
        self.levels.emit(self.analyze(self._ring[-WIN:]))

    def analyze(self, window: list[float]) -> list[float]:
        mags = fft_mag(window)
        vals = []
        for i0, i1 in self._edges:
            seg = mags[i0:i1]
            vals.append(max(seg) if seg else 0.0)
        # compensa a queda natural dos agudos e comprime (log) para as barras não ficarem só nos graves
        out = []
        for b, v in enumerate(vals):
            tilt = 1.0 + 2.2 * b / N_BANDS
            out.append(v * tilt)
        peak = max(out) if out else 0.0
        self._peak = max(peak, self._peak * 0.995, 1e-3)
        return [min(1.0, math.sqrt(v / self._peak)) for v in out]
