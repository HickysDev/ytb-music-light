"""Fila de reprodução: lógica pura, sem Qt (testável)."""
from __future__ import annotations

import itertools
import random
from dataclasses import dataclass

from .models import Track

REPEAT_OFF, REPEAT_ALL, REPEAT_ONE = "off", "all", "one"
_uid = itertools.count(1)


@dataclass(eq=False)
class Entry:
    track: Track
    uid: int = 0
    user: bool = False  # adicionada pelo usuário ("Adicionadas por você"), não pelo contexto/rádio

    def __post_init__(self):
        if not self.uid:
            self.uid = next(_uid)


class PlayQueue:
    def __init__(self, rng: random.Random | None = None):
        self.entries: list[Entry] = []
        self.index: int = -1
        self.repeat: str = REPEAT_OFF
        self._original: list[Entry] | None = None  # ordem antes do shuffle
        self._rng = rng or random.Random()

    # ---- consulta ----
    @property
    def shuffle(self) -> bool:
        return self._original is not None

    @property
    def current(self) -> Entry | None:
        return self.entries[self.index] if 0 <= self.index < len(self.entries) else None

    def __len__(self):
        return len(self.entries)

    def upcoming(self, n: int) -> list[Entry]:
        """Próximas n entradas na ordem em que vão tocar (para pré-carregar)."""
        if not self.entries or n <= 0:
            return []
        out = []
        i = self.index
        for _ in range(min(n, len(self.entries) - 1 if self.repeat == REPEAT_ALL else n)):
            i += 1
            if i >= len(self.entries):
                if self.repeat != REPEAT_ALL:
                    break
                i = 0
            if i == self.index:
                break
            out.append(self.entries[i])
        return out

    def video_ids(self) -> set[str]:
        return {e.track.video_id for e in self.entries}

    # ---- montagem ----
    def set_tracks(self, tracks: list[Track], start: int = 0):
        self.entries = [Entry(t) for t in tracks]
        self.index = max(0, min(start, len(self.entries) - 1)) if self.entries else -1
        if self._original is not None:
            self._original = list(self.entries)
            self._shuffle_upcoming()

    def user_block_end(self) -> int:
        """Posição logo depois do bloco de faixas do usuário que começa após a atual."""
        i = self.index + 1
        while i < len(self.entries) and self.entries[i].user:
            i += 1
        return i

    def _orig_pos_after_block(self) -> int:
        cur = self.current
        if cur not in self._original:
            return len(self._original)
        j = self._original.index(cur) + 1
        while j < len(self._original) and self._original[j].user:
            j += 1
        return j

    def add(self, tracks: list[Track], user: bool = True) -> list[Entry]:
        """Do usuário (padrão): entra no fim do bloco "Adicionadas por você", antes do contexto,
        como no Spotify. user=False (autoplay/rádio): vai para o fim da fila."""
        new = [Entry(t, user=user) for t in tracks]
        if user and self.index >= 0:
            pos = self.user_block_end()
            self.entries[pos:pos] = new
            if self._original is not None:
                opos = self._orig_pos_after_block()
                self._original[opos:opos] = new
        else:
            self.entries.extend(new)
            if self._original is not None:
                self._original.extend(new)
        if self.index < 0 and self.entries:
            self.index = 0
        return new

    def play_next(self, tracks: list[Track]) -> list[Entry]:
        new = [Entry(t, user=True) for t in tracks]
        pos = self.index + 1 if self.index >= 0 else 0
        self.entries[pos:pos] = new
        if self._original is not None:
            cur = self.current
            opos = self._original.index(cur) + 1 if cur in self._original else len(self._original)
            self._original[opos:opos] = new
        if self.index < 0 and self.entries:
            self.index = 0
        return new

    def extend_unique(self, tracks: list[Track]) -> list[Entry]:
        """Autoplay/rádio: acrescenta só faixas que ainda não estão na fila."""
        seen = self.video_ids()
        fresh = []
        for t in tracks:
            if t.video_id not in seen:
                seen.add(t.video_id)
                fresh.append(t)
        return self.add(fresh, user=False)

    def remove(self, pos: int) -> bool:
        """Remove a posição. Retorna True se removeu a faixa atual."""
        if not 0 <= pos < len(self.entries):
            return False
        e = self.entries.pop(pos)
        if self._original is not None and e in self._original:
            self._original.remove(e)
        was_current = pos == self.index
        if pos < self.index:
            self.index -= 1
        elif was_current:
            if not self.entries:
                self.index = -1
            elif self.index >= len(self.entries):
                self.index = len(self.entries) - 1 if self.repeat != REPEAT_ALL else 0
        return was_current

    def move(self, src: int, dst: int):
        n = len(self.entries)
        if not (0 <= src < n and 0 <= dst < n) or src == dst:
            return
        cur = self.current
        e = self.entries.pop(src)
        self.entries.insert(dst, e)
        self.index = self.entries.index(cur) if cur else -1
        if e is not cur:
            # o grupo é definido pelo destino: logo após a atual ou junto de outra do usuário = do usuário
            self.e_flag(dst)

    def e_flag(self, pos: int):
        e = self.entries[pos]
        e.user = pos > self.index and (pos == self.index + 1 or self.entries[pos - 1].user)

    def clear(self):
        self.entries = []
        self.index = -1
        if self._original is not None:
            self._original = []

    def jump(self, pos: int) -> Entry | None:
        if 0 <= pos < len(self.entries):
            self.index = pos
            return self.current
        return None

    # ---- navegação ----
    def next(self, auto: bool = False) -> Entry | None:
        """auto=True: fim natural da faixa (respeita repeat one). None = fim da fila."""
        if not self.entries:
            return None
        if auto and self.repeat == REPEAT_ONE:
            return self.current
        if self.index + 1 < len(self.entries):
            self.index += 1
            return self.current
        if self.repeat != REPEAT_OFF:  # ONE+auto já retornou acima
            self.index = 0
            return self.current
        return None

    def prev(self) -> Entry | None:
        if not self.entries:
            return None
        if self.index > 0:
            self.index -= 1
        elif self.repeat == REPEAT_ALL:
            self.index = len(self.entries) - 1
        return self.current

    # ---- modos ----
    def set_shuffle(self, on: bool):
        if on == self.shuffle:
            return
        if on:
            self._original = list(self.entries)
            self._shuffle_upcoming()
        else:
            cur = self.current
            # restaura a ordem original; itens adicionados durante o shuffle já estão nela
            keep = set(map(id, self.entries))
            self.entries = [e for e in self._original if id(e) in keep]
            self._original = None
            self.index = self.entries.index(cur) if cur in self.entries else (0 if self.entries else -1)

    def _shuffle_upcoming(self):
        """A atual vai para o topo, o bloco "Adicionadas por você" fica logo depois (na ordem) e o
        resto é embaralhado. Entradas do usuário fora desse bloco (já tocadas) viram contexto."""
        cur = self.current
        block = self.entries[self.index + 1:self.user_block_end()] if cur is not None else []
        in_block = set(map(id, block))
        rest = [e for e in self.entries if e is not cur and id(e) not in in_block]
        for e in rest:
            e.user = False
        self._rng.shuffle(rest)
        if cur is not None:
            self.entries = [cur] + block + rest
            self.index = 0
        else:
            self.entries = rest
            self.index = 0 if rest else -1

    def cycle_repeat(self) -> str:
        self.repeat = {REPEAT_OFF: REPEAT_ALL, REPEAT_ALL: REPEAT_ONE, REPEAT_ONE: REPEAT_OFF}[self.repeat]
        return self.repeat
