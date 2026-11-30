"""Letra sincronizada: LRC, preenchimento de karaokê, LRCLIB e a ordem das fontes."""
from ytmusic_leve import lyrics as L
from ytmusic_leve.lyrics import parse_lrc, parse_lyrics


def test_parse_lrc_multi_tags_and_metadata():
    ly = parse_lrc("[ar:Alguém]\n[00:01.50]um\n[00:03.00][00:09.00]dois\n[00:05.2]três\nsem marca")
    assert ly.synced and [s for s, _ in ly.lines] == [1500, 3000, 5200, 9000]
    assert [t for _, t in ly.lines] == ["um", "dois", "três", "dois"]
    assert parse_lrc("só texto") is None


def test_line_only_lights_whole_line_at_once():
    """Só tempo de linha (YouTube Music, LRCLIB): a linha inteira acende logo no começo — nada de preenchimento
    espalhado pela duração, que "chutava" onde a voz estava."""
    ly = parse_lyrics({"lyrics": [{"text": "a", "start_time": 1000, "end_time": 3000},
                                  {"text": "b", "start_time": 4000}], "hasTimestamps": True})
    assert ly.progress(0, 900) == 0.0 and ly.progress(0, 1000 + L.LINE_IN_MS) == 1.0
    assert 0 < ly.progress(0, 1100) < 1 and not ly.word_synced
    assert ly.end_of(1) == 4000 + L.LAST_LINE_MS
    lrc = parse_lrc("[00:01.00]a\n[00:05.00]b")
    assert lrc.progress(0, 3000) == 1.0


def test_enhanced_lrc_follows_each_word():
    ly = parse_lrc("[00:01.00]<00:01.00>um <00:02.00>dois <00:03.00>tres\n[00:05.00]fim")
    assert ly.word_synced and ly.lines[0] == (1000, "um dois tres") and ly.words[1] == []
    assert ly.progress(0, 999) == 0.0
    half_first = ly.progress(0, 1500)                     # metade de "um "
    assert 0 < half_first < ly.progress(0, 2000) < ly.progress(0, 3500) <= 1.0
    assert ly.progress(0, 2000) == 3 / 12                  # "um " (3 de 12 letras) acesa, "dois" começando
    assert ly.progress(0, 5000) == 1.0
    assert parse_lyrics({"lyrics": "[00:01.00]x", "lrc": True, "source": "LRCLIB"}).synced


def test_lrclib_get_then_search_by_duration(monkeypatch):
    calls = []

    def fake(url):
        calls.append(url)
        if "/get?" in url:
            return None                                    # 404 no /get (álbum diferente)
        return [{"duration": 300, "syncedLyrics": "[00:01.00]longe"},
                {"duration": 201, "plainLyrics": "só texto"},
                {"duration": 199, "syncedLyrics": "[00:01.00]certa"}]
    monkeypatch.setattr(L, "_get_json", fake)
    res = L.lrclib("Artista", "Título", "Álbum", 200)
    assert res["lrc"] and "certa" in res["lyrics"] and len(calls) == 2
    monkeypatch.setattr(L, "_get_json", lambda url: (_ for _ in ()).throw(OSError("sem rede")))
    assert L.lrclib("Artista", "Título") is None          # serviço fora: só fica sem essa fonte


def test_api_prefers_anonymous_synced_then_lrclib(monkeypatch):
    from ytmusic_leve.api import Api

    class Yt:
        def __init__(self, res):
            self.res, self.calls = res, 0

        def get_lyrics(self, bid, timestamps=False):
            self.calls += 1
            return self.res
    api = Api()
    api._auth = {"x": 1}                                   # logado
    monkeypatch.setattr(L, "lrcmux", lambda *a: None)      # (sem rede no teste)
    plain = {"lyrics": "texto", "hasTimestamps": False, "source": "YT"}
    synced = {"lyrics": [{"text": "a", "start_time": 1}], "hasTimestamps": True, "source": "YT"}
    anon, authed = Yt(synced), Yt(plain)
    monkeypatch.setattr(api, "_anon", lambda: anon)
    monkeypatch.setattr(api, "_yt", lambda *a: authed)
    assert api.lyrics("MPLY1", "T", "A")["hasTimestamps"] and authed.calls == 0
    anon.res = plain                                        # sem tempos no YT: tenta o LRCLIB
    monkeypatch.setattr(L, "lrclib", lambda *a: {"lyrics": "[00:01.00]x", "lrc": True, "hasTimestamps": True})
    assert api.lyrics("MPLY1", "T", "A")["lrc"]
    monkeypatch.setattr(L, "lrclib", lambda *a: None)       # nada sincronizado: fica o texto do YT
    assert api.lyrics("MPLY1", "T", "A") is plain
    assert api.lyrics(None, "T", "A") is None


def test_lrcmux_words_win_and_are_parsed(monkeypatch):
    from ytmusic_leve.api import Api
    rows = {"lines": [{"text": "Ai, se eu", "start": 1000, "end": 2000,
                       "words": [{"text": "Ai, ", "start": 1000, "end": 1100}, {"text": "se ", "start": 1400},
                                 {"text": "eu", "start": 1700}]},
                      {"text": "te pego", "start": 2500, "end": 3000}],
            "meta": {"source": {"name": "Deezer"}, "level": "word"}}
    monkeypatch.setattr(L, "_get_json", lambda url: rows)
    res = L.lrcmux("Michel Teló", "Ai Se Eu Te Pego", 166)
    assert res["words"] and res["source"] == "Deezer (lrcmux)"
    ly = parse_lyrics(res)
    assert ly.word_synced and ly.words[0][1] == (1400, "se ") and ly.words[1] == []
    assert ly.progress(0, 1400) == len("Ai, ") / len("Ai, se eu")   # "Ai, " acesa; "se" começando
    api = Api()
    monkeypatch.setattr(api, "_yt", lambda *a: (_ for _ in ()).throw(AssertionError("não deveria ir ao YT")))
    assert api.lyrics("MPLY1", "Ai Se Eu Te Pego", "Michel Teló")["words"]   # palavra a palavra: nem pergunta ao YT
    monkeypatch.setattr(L, "_get_json", lambda url: (_ for _ in ()).throw(OSError("fora")))
    assert L.lrcmux("a", "b") is None


def _w(lines):
    return {"lyrics": [{"text": t, "start_time": s, "end_time": s + 900, "words": [{"text": t, "start": s}]}
                       for s, t in lines], "words": True, "source": "Deezer (lrcmux)", "hasTimestamps": True}


def _yt(lines):
    return {"lyrics": [{"text": t, "start_time": s} for s, t in lines], "hasTimestamps": True}


def test_align_shifts_constant_delay():
    base = [(1000 * i, f"linha {i}") for i in range(1, 9)]
    words = _w([(s + 600, t) for s, t in base])               # fonte 0,6 s atrasada em relação à faixa
    out = L.align_to(words, _yt(base))
    assert [ln["start_time"] for ln in out["lyrics"]] == [s for s, _ in base]
    assert out["lyrics"][0]["words"][0]["start"] == 1000


def test_align_rejects_other_version_and_keeps_when_unsure():
    base = [(1000 * i, f"linha {i}") for i in range(1, 9)]
    scattered = _w([(s + (i * 900), t) for i, (s, t) in enumerate(base)])   # corte diferente: desvio cresce
    assert L.align_to(scattered, _yt(base)) is None
    few = _w([(5000, "outra coisa"), (6000, "linha 1")])                    # quase nada em comum: fica como veio
    assert L.align_to(few, _yt(base)) is few
    near = _w([(s + 50, t) for s, t in base])                               # desvio pequeno: não mexe
    assert L.align_to(near, _yt(base)) is near


def test_align_repeated_chorus_matches_nearest():
    yt = [(1000, "refrão"), (2000, "verso a"), (3000, "refrão"), (4000, "verso b"), (5000, "refrão"), (6000, "fim")]
    words = _w([(s + 300, t) for s, t in yt])
    out = L.align_to(words, _yt(yt))
    assert [ln["start_time"] for ln in out["lyrics"]] == [s for s, _ in yt]
