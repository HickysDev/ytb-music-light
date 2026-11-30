"""Cache das páginas visitadas + medição das idas e vindas entre telas.

Voltar para uma tela que acabou de ser visitada (ou abrir de novo a mesma) não refaz a busca na internet nem mostra
o carregando: a página é montada na hora com os dados guardados. Cada tipo de dado vale por um tempo (TTL) e tudo que
o usuário muda (curtir, salvar, inscrever, criar/editar playlist, trocar de conta) invalida o que depende disso.

NavStats registra, só neste computador, quantas vezes cada tipo de tela foi aberto, quantas vieram do cache e quanto
levaram para montar (nav-stats.json na pasta de dados): é o que mostra onde o carregando ainda atrapalha.
"""
from __future__ import annotations

import copy
import json
import logging
import time
from collections import OrderedDict

log = logging.getLogger(__name__)

# segundos que cada tipo de dado vale (nome do método da API)
TTL = {
    "home": 120, "explore": 600, "charts": 600, "mood_categories": 3600, "mood_playlists": 600,
    "search": 180, "artist": 300, "artist_albums": 300, "album": 600, "playlist": 120, "podcast": 300,
    "library_playlists": 60, "library_songs": 60, "library_albums": 60, "library_artists": 60,
    "library_subscriptions": 60, "library_podcasts": 60, "liked_songs": 60, "history": 20,
    "upload_songs": 60, "saved_episodes": 60,
}
# o que muda quando o usuário curte/descurte (listas com o estado de curtida)
LIKE_SENSITIVE = {"liked_songs", "library_songs", "playlist", "album", "artist"}
HISTORY_SENSITIVE = {"history"}
MAX_ENTRIES = 40


class PageCache:
    def __init__(self, api=None, clock=time.monotonic):
        self.api, self.clock = api, clock
        self._d: OrderedDict = OrderedDict()
        self.hits = self.misses = 0

    def _gens(self, name: str):
        a = self.api
        return (getattr(a, "mut_gen", 0), getattr(a, "like_gen", 0) if name in LIKE_SENSITIVE else 0,
                getattr(a, "hist_gen", 0) if name in HISTORY_SENSITIVE else 0)

    def get(self, key, name: str):
        """Cópia dos dados guardados, ou None (não há, venceu ou algo que o usuário mudou invalidou)."""
        ttl = TTL.get(name)
        ent = self._d.get(key)
        if ttl is None or ent is None:
            self.misses += 1
            return None
        t, gens, value = ent
        if self.clock() - t > ttl or gens != self._gens(name):
            self._d.pop(key, None)
            self.misses += 1
            return None
        self._d.move_to_end(key)
        self.hits += 1
        return copy.deepcopy(value)  # a página pode mexer nos dados: cada uso recebe os seus

    def put(self, key, name: str, value):
        if name not in TTL or value is None:
            return
        self._d[key] = (self.clock(), self._gens(name), copy.deepcopy(value))
        self._d.move_to_end(key)
        while len(self._d) > MAX_ENTRIES:
            self._d.popitem(last=False)

    def clear(self):
        self._d.clear()

    def has(self, key, name: str) -> bool:
        ent = self._d.get(key)
        ttl = TTL.get(name)
        return bool(ent and ttl is not None and self.clock() - ent[0] <= ttl and ent[1] == self._gens(name))


class NavStats:
    """Contadores por tipo de tela: visitas, quantas vieram do cache e tempo médio para montar (ms)."""

    def __init__(self, path=None):
        self.path = path
        self.data: dict = {}
        self._start: dict = {}
        if path is not None:
            try:
                self.data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.data = {}

    def begin(self, page, cached: bool):
        self._start[id(page)] = (time.perf_counter(), cached)

    def mark_cached(self, page):
        """A página veio do cache (chamado antes de montar): a medição passa a contar como "cache"."""
        st = self._start.get(id(page))
        if st is not None:
            self._start[id(page)] = (st[0], True)

    def done(self, page, route_key: str | None = None):
        st = self._start.pop(id(page), None)
        if st is None:
            return
        ms = (time.perf_counter() - st[0]) * 1000
        kind = getattr(page, "route", ("?",))[0]
        d = self.data.setdefault(kind, {"visitas": 0, "cache": 0, "ms_cache": 0.0, "ms_rede": 0.0, "revisitas": 0})
        d["visitas"] += 1
        key = "ms_cache" if st[1] else "ms_rede"
        n = d["cache"] if st[1] else d["visitas"] - d["cache"] - 1
        if st[1]:
            d["cache"] += 1
            n = d["cache"] - 1
        d[key] = (d[key] * n + ms) / (n + 1)
        log.info("tela %s montada em %.0f ms (%s)", kind, ms, "cache" if st[1] else "rede")

    def save(self):
        if self.path is None:
            return
        try:
            self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
