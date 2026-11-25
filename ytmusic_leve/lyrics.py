"""Converte a resposta de get_lyrics em linhas com tempo (ou texto estático)."""
from __future__ import annotations

import bisect
from dataclasses import dataclass


@dataclass
class Lyrics:
    lines: list[tuple[int, str]]  # (início em ms, texto); vazio quando não há sincronia
    text: str                     # texto estático (sempre preenchido quando há letra)
    source: str

    @property
    def synced(self) -> bool:
        return bool(self.lines)

    def line_at(self, ms: int) -> int:
        """Índice da linha ativa em `ms` (-1 antes da primeira)."""
        starts = [s for s, _ in self.lines]
        return bisect.bisect_right(starts, ms) - 1


def parse_lyrics(res) -> Lyrics | None:
    if not isinstance(res, dict) or not res.get("lyrics"):
        return None
    src = res.get("source") or ""
    raw = res["lyrics"]
    if isinstance(raw, str):
        return Lyrics([], raw, src)
    lines = []
    for ln in raw:
        text = getattr(ln, "text", None)
        start = getattr(ln, "start_time", None)
        if isinstance(ln, dict):
            text, start = ln.get("text"), ln.get("start_time")
        if text is None or start is None:
            continue
        lines.append((int(start), text))
    lines.sort(key=lambda x: x[0])
    if not lines:
        return None
    return Lyrics(lines, "\n".join(t for _, t in lines), src)
