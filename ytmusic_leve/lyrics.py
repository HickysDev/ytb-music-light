"""Converte a resposta de get_lyrics em linhas com tempo (ou texto estático) e busca letra sincronizada no LRCLIB.

Fontes, em ordem (ver Api.lyrics): YouTube Music sem login (com a conta logada ele devolve a letra SEM tempos),
YouTube Music logado, LRCLIB (lrclib.net, gratuito, sem chave) pelo artista + título + duração.
"""
from __future__ import annotations

import bisect
import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

LRCLIB = "https://lrclib.net/api"
LRCLIB_TIMEOUT = 6
LAST_LINE_MS = 6000     # a última linha não tem "próxima": considera que dura isso
LINE_IN_MS = 220        # sem tempo por palavra: a linha inteira acende rápido (não finge acompanhar a voz)
WORD_MAX_MS = 1200      # uma palavra acende em no máximo isso (pausa longa depois dela não a deixa "pela metade")


@dataclass
class Lyrics:
    lines: list[tuple[int, str]]  # (início em ms, texto); vazio quando não há sincronia
    text: str                     # texto estático (sempre preenchido quando há letra)
    source: str
    ends: list[int] = field(default_factory=list)  # fim de cada linha em ms
    # tempo de cada palavra (LRC "aprimorado": <mm:ss.xx>palavra); lista vazia na linha = só tempo de linha
    words: list[list[tuple[int, str]]] = field(default_factory=list)

    @property
    def synced(self) -> bool:
        return bool(self.lines)

    @property
    def word_synced(self) -> bool:
        return any(self.words)

    def line_at(self, ms: int) -> int:
        """Índice da linha ativa em `ms` (-1 antes da primeira)."""
        starts = [s for s, _ in self.lines]
        return bisect.bisect_right(starts, ms) - 1

    def end_of(self, i: int) -> int:
        if 0 <= i < len(self.ends) and self.ends[i] > self.lines[i][0]:
            return self.ends[i]
        if i + 1 < len(self.lines):
            return self.lines[i + 1][0]
        return self.lines[i][0] + LAST_LINE_MS

    def progress(self, i: int, ms: int) -> float:
        """Quanto da linha i já acendeu em `ms` (0..1).

        Com tempo por palavra, acompanha a voz palavra a palavra. Só com tempo de linha (o normal: YouTube Music e
        LRCLIB não dão o tempo das palavras), a linha inteira acende logo no começo — espalhar o preenchimento pela
        duração da linha "chutava" onde a voz estava e desencontrava do canto."""
        if not (0 <= i < len(self.lines)):
            return 0.0
        start = self.lines[i][0]
        ws = self.words[i] if i < len(self.words) else []
        if not ws:
            return max(0.0, min(1.0, (ms - start) / LINE_IN_MS))
        total = sum(len(w) for _, w in ws) or 1
        done = 0.0
        for k, (t, w) in enumerate(ws):
            if ms < t:
                break
            nxt = ws[k + 1][0] if k + 1 < len(ws) else self.end_of(i)
            done += len(w) * max(0.0, min(1.0, (ms - t) / max(1, min(nxt - t, WORD_MAX_MS))))
        return max(0.0, min(1.0, done / total))


def parse_lyrics(res) -> Lyrics | None:
    if not isinstance(res, dict) or not res.get("lyrics"):
        return None
    src = res.get("source") or ""
    raw = res["lyrics"]
    if isinstance(raw, str):
        if res.get("lrc"):
            return parse_lrc(raw, src)
        return Lyrics([], raw, src)
    rows = []
    for ln in raw:
        text = getattr(ln, "text", None)
        start = getattr(ln, "start_time", None)
        end = getattr(ln, "end_time", None)
        if isinstance(ln, dict):
            text, start, end = ln.get("text"), ln.get("start_time"), ln.get("end_time")
        if text is None or start is None:
            continue
        words = ln.get("words") if isinstance(ln, dict) else None  # (lrcmux) tempo de cada palavra
        ws = [(int(w["start"]), w.get("text") or "") for w in words or [] if isinstance(w, dict) and
              w.get("start") is not None and (w.get("text") or "").strip()]
        rows.append((int(start), text, int(end) if end is not None else 0, ws))
    rows.sort(key=lambda x: x[0])
    if not rows:
        return None
    return Lyrics([(s, t) for s, t, _, _ in rows], "\n".join(t for _, t, _, _ in rows), src,
                  [e for _, _, e, _ in rows], [w for _, _, _, w in rows])


_TAG = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_WORD = re.compile(r"<(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?>")


def _ms(m) -> int:
    frac = m.group(3) or "0"
    return int(m.group(1)) * 60_000 + int(m.group(2)) * 1000 + int(frac.ljust(3, "0")[:3])


def _split_words(body: str) -> tuple[str, list[tuple[int, str]]]:
    """'<00:01.00>uma <00:01.40>linha' -> ('uma linha', [(1000, 'uma '), (1400, 'linha')])."""
    marks = list(_WORD.finditer(body))
    if not marks:
        return body.strip(), []
    out = []
    for k, m in enumerate(marks):
        end = marks[k + 1].start() if k + 1 < len(marks) else len(body)
        piece = body[m.end():end]
        if piece.strip():
            out.append((_ms(m), piece))
    return _WORD.sub("", body).strip(), out


def parse_lrc(text: str, source: str = "LRCLIB") -> Lyrics | None:
    """Formato LRC: "[mm:ss.xx]linha" (uma linha pode ter várias marcas; [ar:...] e afins são ignorados). No LRC
    "aprimorado" cada palavra tem a sua marca (<mm:ss.xx>) e o preenchimento acompanha a voz."""
    rows = []
    for raw in (text or "").splitlines():
        tags = list(_TAG.finditer(raw))
        if not tags:
            continue
        clean, words = _split_words(raw[tags[-1].end():])
        for m in tags:
            rows.append((_ms(m), clean, words if len(tags) == 1 else []))
    rows.sort(key=lambda x: x[0])
    if not rows:
        return None
    return Lyrics([(s, t) for s, t, _ in rows], "\n".join(t for _, t, _ in rows), source, [],
                  [w for _, _, w in rows])


def _get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "ytmusic-leve (cliente desktop pessoal)"})
    try:
        with urllib.request.urlopen(req, timeout=LRCLIB_TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


LRCMUX = "https://api.lrcmux.dev/get"
ALIGN_MIN_MATCH = 5       # linhas com o mesmo texto nas duas fontes para dá para comparar
ALIGN_TOLERANCE = 400     # ms em volta do desvio mediano que ainda conta como "mesma versão"
ALIGN_MIN_SHARE = 0.7     # parte das linhas que precisa estar nessa faixa (senão é outra versão da faixa)
ALIGN_MIN_SHIFT = 120     # desvio abaixo disso não vale a pena corrigir


def _norm(t: str) -> str:
    return re.sub(r"\W", "", (t or "").lower())


def _rows_of(res) -> list[tuple[int, str]]:
    out = []
    for ln in (res or {}).get("lyrics") or []:
        text = ln.get("text") if isinstance(ln, dict) else getattr(ln, "text", None)
        start = ln.get("start_time") if isinstance(ln, dict) else getattr(ln, "start_time", None)
        if text and start is not None:
            out.append((int(start), text))
    return out


def align_to(words_res: dict, line_res: dict) -> dict | None:
    """Confere a letra palavra a palavra (lrcmux) contra a sincronizada por linha do YouTube Music, que é da MESMA
    faixa que está tocando. Mesmo texto, desvio constante -> desloca tudo para bater; desvios espalhados (outra
    versão da música, com outro corte) -> None (fica a do YouTube Music). Poucas linhas em comum -> como veio."""
    ymap: dict[str, list[int]] = {}
    for s, t in _rows_of(line_res):
        ymap.setdefault(_norm(t), []).append(s)
    diffs = []
    for ln in words_res.get("lyrics") or []:
        k = _norm(ln.get("text"))
        if k and k in ymap:  # refrão repete: compara com a ocorrência mais perto no tempo (não a 1ª da lista)
            diffs.append(min((ln["start_time"] - s for s in ymap[k]), key=abs))
    if len(diffs) < ALIGN_MIN_MATCH:
        return words_res
    diffs.sort()
    med = diffs[len(diffs) // 2]
    share = sum(1 for d in diffs if abs(d - med) <= ALIGN_TOLERANCE) / len(diffs)
    if share < ALIGN_MIN_SHARE:
        log.info("letra palavra a palavra de outra versão (%.0f%% batem): fica a do YouTube Music", share * 100)
        return None
    if abs(med) < ALIGN_MIN_SHIFT:
        return words_res
    shifted = []
    for ln in words_res["lyrics"]:
        ws = [dict(w, start=w["start"] - med, **({"end": w["end"] - med} if w.get("end") is not None else {}))
              for w in ln.get("words") or [] if isinstance(w, dict) and w.get("start") is not None]
        shifted.append(dict(ln, start_time=ln["start_time"] - med,
                            end_time=(ln["end_time"] - med) if ln.get("end_time") is not None else None,
                            words=ws or ln.get("words")))
    log.info("letra palavra a palavra deslocada %d ms para bater com a faixa", -med)
    return dict(words_res, lyrics=shifted)


def lrcmux(artist: str, title: str, duration: int | None = None) -> dict | None:
    """lrcmux.dev: API pública e gratuita (sem chave) que junta Deezer/KuGou/YouTube Music e devolve, quando existe,
    o TEMPO DE CADA PALAVRA — o que faz o karaokê acompanhar a voz. None se não achou ou o serviço está fora."""
    if not (artist and title):
        return None
    q = {"artist": artist, "title": title, "format": "json", "level": "word"}
    if duration:
        q["duration"] = int(duration)
    try:
        d = _get_json(f"{LRCMUX}?{urllib.parse.urlencode(q)}")
    except Exception as e:  # noqa: BLE001 - rede/serviço fora: só fica sem essa fonte
        log.info("lrcmux indisponível: %s", str(e)[:120])
        return None
    lines = (d or {}).get("lines") or []
    rows = [{"text": ln.get("text") or "", "start_time": ln["start"], "end_time": ln.get("end"),
             "words": ln.get("words")} for ln in lines if isinstance(ln, dict) and ln.get("start") is not None]
    if not rows:
        return None
    src = ((d.get("meta") or {}).get("source") or {}).get("name") or "lrcmux"
    return {"lyrics": rows, "source": f"{src} (lrcmux)", "hasTimestamps": True,
            "words": any(r.get("words") for r in rows)}


def lrclib(artist: str, title: str, album: str | None = None, duration: int | None = None) -> dict | None:
    """Letra do LRCLIB no formato de get_lyrics: sincronizada ({"lrc": True}) ou só texto. None se não houver."""
    if not (artist and title):
        return None
    q = {"artist_name": artist, "track_name": title}
    if album:
        q["album_name"] = album
    if duration:
        q["duration"] = int(duration)
    try:
        hit = _get_json(f"{LRCLIB}/get?{urllib.parse.urlencode(q)}")
        if not hit:  # nome do álbum ou duração diferentes: busca e escolhe a de duração mais próxima
            found = _get_json(f"{LRCLIB}/search?{urllib.parse.urlencode({'artist_name': artist, 'track_name': title})}")
            cands = [c for c in found or [] if c.get("syncedLyrics") or c.get("plainLyrics")]
            if duration:
                cands = [c for c in cands if abs((c.get("duration") or 0) - duration) <= 4]
            cands.sort(key=lambda c: (not c.get("syncedLyrics"), abs((c.get("duration") or 0) - (duration or 0))))
            hit = cands[0] if cands else None
    except Exception as e:  # noqa: BLE001 - rede/serviço fora: só fica sem essa fonte
        log.info("LRCLIB indisponível: %s", str(e)[:120])
        return None
    if not hit:
        return None
    if hit.get("syncedLyrics"):
        return {"lyrics": hit["syncedLyrics"], "lrc": True, "source": "LRCLIB", "hasTimestamps": True}
    if hit.get("plainLyrics"):
        return {"lyrics": hit["plainLyrics"], "source": "LRCLIB", "hasTimestamps": False}
    return None
