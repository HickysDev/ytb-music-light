"""Grava respostas reais do YouTube Music em tests/fixtures (rodar manualmente quando o formato mudar)."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ytmusic_leve.api import Api

OUT = Path(__file__).parent / "fixtures"
OUT.mkdir(exist_ok=True)
api = Api()


def conv(o):
    if hasattr(o, "__dataclass_fields__"):
        return {k: getattr(o, k) for k in o.__dataclass_fields__}
    raise TypeError(type(o))


def save(name, data):
    (OUT / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, default=conv), encoding="utf-8")
    print("ok", name)
    time.sleep(0.5)
    return data


save("home", api.home(8))
save("explore", api.explore())
save("charts", api.charts("BR"))
cats = save("mood_categories", api.mood_categories())
first = next(iter(cats.values()))[0]
save("mood_playlists", api.mood_playlists(first["params"]))
save("suggestions", api.suggestions("coldp"))
save("search_all", api.search("coldplay"))
for f in ("songs", "videos", "albums", "artists", "playlists", "podcasts", "episodes"):
    save(f"search_{f}", api.search("coldplay", f, 20))
art = save("artist", api.artist(api.search("coldplay", "artists")[0]["browseId"]))
save("artist_albums", api.artist_albums(art["albums"]["browseId"], art["albums"]["params"]))
alb = save("album", api.album(art["albums"]["results"][0]["browseId"]))
pl = api.search("rock classics", "playlists")[0]
save("playlist", api.playlist(pl["browseId"], 60))
w = save("watch", api.watch("M4uG1MmZVl0", limit=25))
save("lyrics", api.lyrics(w["lyrics"]))
save("related", api.related(w["related"]))
pod = api.search("nerdcast", "podcasts")[0]
save("podcast", api.podcast(pod["browseId"]))
