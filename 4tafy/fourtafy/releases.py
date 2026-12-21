"""NOUVELLES SORTIES DE TES ARTISTES (accueil) : les sons sortis ces dernières semaines par les artistes que tu
écoutes le plus, d'après le catalogue public de Deezer (sans compte), avec « Ajouter » comme la recherche.
Le résultat est gardé quelques heures (releases.json) : l'accueil s'affiche sans attendre internet."""
import datetime
import json
import time
from collections import Counter

from .config import DATA_DIR  # noqa: F401
from . import config as _config
from .matcher import norm
from .online_search import _deezer, _deezer_item, find_artist_exact
from .widgets import artist_names


MAX_AGE = 6 * 3600     # s : au-delà, on redemande à Deezer
DAYS = 60              # « récent » = sorti ces 60 derniers jours
TOP_ARTISTS = 15       # artistes les plus présents / écoutés de la bibliothèque
PER_RELEASE = 3        # sons gardés par album (un album ne remplit pas toute la liste)
MAX_ITEMS = 24
PAUSE = 0.12           # s entre deux artistes (Deezer limite à 50 requêtes / 5 s)


def top_artists(lib, n=TOP_ARTISTS):
    """Artistes de la bibliothèque, du plus présent au moins présent (1 point par son + 1 par écoute)."""
    score, shown = Counter(), {}
    for t in lib.all_tracks():
        for name in artist_names(t["artist"]):
            key = norm(name)
            if key:
                score[key] += 1 + int(t.get("plays") or 0)
                shown.setdefault(key, name)
    return [shown[k] for k, _ in score.most_common(n)]


def artists(lib, settings):
    """Artistes dont on cherche les sorties : ceux que tu suis d'abord, puis les plus présents / écoutés."""
    from .follow import names as followed
    out, seen = [], set()
    for name in followed(settings) + top_artists(lib):
        if norm(name) and norm(name) not in seen:
            seen.add(norm(name))
            out.append(name)
    return out[:max(TOP_ARTISTS, min(30, len(followed(settings))))]


def _date(text):
    try:
        return datetime.date.fromisoformat(text or "")
    except ValueError:
        return None


def fetch(names):
    """Sons des sorties récentes de ces artistes, du plus récent au plus ancien."""
    today = datetime.date.today()
    since = today - datetime.timedelta(days=DAYS)
    out, seen = [], set()
    for name in names:
        artist = find_artist_exact(name)
        time.sleep(PAUSE)
        if not artist:
            continue
        for album in _deezer(f"/artist/{artist['id']}/albums", limit=12).get("data", []):
            released = _date(album.get("release_date"))
            if not released or not since <= released <= today:
                continue
            for t in _deezer(f"/album/{album['id']}/tracks", limit=PER_RELEASE).get("data", []):
                item = _deezer_item(t)
                if not t.get("readable", True) or item["key"] in seen:
                    continue
                seen.add(item["key"])
                item.update(album=album.get("title", ""), released=released.isoformat(), for_artist=name,
                            cover=album.get("cover_xl") or album.get("cover_big") or "",
                            thumb=album.get("cover_medium") or album.get("cover_small") or "")
                out.append(item)
    out.sort(key=lambda it: it["released"], reverse=True)
    return out[:MAX_ITEMS]


def load(names):
    """Sorties récentes (cache de quelques heures, sinon Deezer). Appelé dans un thread."""
    key = sorted(norm(n) for n in names)
    try:
        cached = json.loads((_config.PROFILE_DIR / "releases.json").read_text(encoding="utf-8"))
        if cached["artists"] == key and time.time() - cached["time"] < MAX_AGE:
            return cached["items"]
    except (OSError, ValueError, KeyError):
        pass
    items = fetch(names)
    (_config.PROFILE_DIR / "releases.json").write_text(json.dumps({"time": time.time(), "artists": key, "items": items}, ensure_ascii=False),
                     encoding="utf-8")
    return items


def when(iso):
    """« aujourd'hui », « hier », « il y a 5 jours », « il y a 3 semaines »."""
    days = (datetime.date.today() - datetime.date.fromisoformat(iso)).days
    if days <= 0:
        return "aujourd'hui"
    if days == 1:
        return "hier"
    return f"il y a {days} jours" if days < 14 else f"il y a {days // 7} semaines"
