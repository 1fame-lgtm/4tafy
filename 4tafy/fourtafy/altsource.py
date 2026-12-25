"""Autre source que YouTube pour l'audio : SoundCloud (écoute publique, sans compte).

Quand YouTube demande de ralentir, 4tafy ne lui envoie plus rien pendant la pause (ytguard.py) : au lieu d'attendre sans
rien faire, il cherche le même titre ici. Dans un gros import, un son sur trois passe aussi par ici dès le départ, pour
moins solliciter YouTube.
On ne prend un son que si c'est sûrement le bon (titre, artiste et durée) : sinon il attend YouTube, comme avant. Les
titres protégés (DRM) et les extraits de 30 s sont laissés de côté. SoundCloud a aussi droit à ses pauses.
"""
import re
import threading
import time

from . import matcher

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

NAME = "SoundCloud"
SURE = 90            # note minimum (matcher.score) : bien plus strict que pour YouTube
MAX_DIFF = (3, 2)    # écart de durée accepté, en secondes : chaîne de l'artiste, autre chaîne
GAP = 1.0            # secondes entre deux recherches
WAIT = 15 * 60       # pause si SoundCloud demande de ralentir
FREE = set("official officiel officielle audio video videoclip clip music musique lyrics lyric paroles visualizer explicit "
           "feat ft featuring with and et x hd hq".split())     # mots sans importance dans un titre
SPREAD_FROM = 30     # import de plus de 30 sons : un sur trois est cherché ici d'abord

_settings = None
_lock = threading.Lock()
_last = 0.0
_pause_until = 0.0


def configure(settings):
    global _settings
    _settings = settings


def available():
    on = _settings is None or _settings.data.get("other_sources", True)
    return bool(on and yt_dlp is not None and time.time() >= _pause_until)


def spread(i, n):
    """Ce son d'un gros import doit-il être cherché ici en premier ?"""
    return n > SPREAD_FROM and i % 3 == 2 and available()


def failed(error, searching=False):
    """SoundCloud a refusé : s'il demande de ralentir, on le laisse tranquille un quart d'heure. (Un 403 sur un seul
    titre veut juste dire qu'il n'est pas disponible ici ; sur la recherche, c'est 4tafy qu'il refuse.)"""
    global _pause_until
    t = str(error).lower()
    if "http error 429" in t or "too many requests" in t or (searching and "http error 403" in t):
        _pause_until = time.time() + WAIT


def search(q, n=12):
    global _last
    with _lock:
        gap = _last + GAP - time.time()
        if gap > 0:
            time.sleep(gap)
        _last = time.time()
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True}
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(f"scsearch{n}:{q}", download=False)
    except Exception as e:
        failed(e, searching=True)
        return []
    return [{"id": e["id"], "title": e.get("title") or "", "channel": e.get("uploader") or "",
             "duration": e.get("duration"), "view_count": e.get("view_count"), "url": e["webpage_url"]}
            for e in (info or {}).get("entries") or [] if e and e.get("id") and e.get("webpage_url")]


def _same(cand, title, artist):
    """Aucun mot en trop dans le titre trouvé : écarte reprises, « type beat », remix, medleys…"""
    text = re.sub(r"[\(\[]\s*prod[^\)\]]*[\)\]]", " ", cand["title"], flags=re.I)
    known = set(matcher.norm(f"{title} {artist}").split()) | FREE
    return all(w in known for w in matcher.norm(text).split())


def find(title, artist, duration):
    """Les versions sûres de ce titre, la meilleure d'abord ; [] si on ne peut pas en être sûr."""
    if not available() or not title or not artist or not duration:
        return []
    out, main = [], (matcher.split_artists(artist) or [""])[0]
    for c in search(f"{artist} {matcher.core_title(title)}"):
        c["score"], c["diff"] = matcher.score(c, title, artist, duration)
        limit = MAX_DIFF[0 if main and main in matcher.norm(c["channel"]) else 1]
        if c["score"] >= SURE and c["diff"] is not None and c["diff"] <= limit and _same(c, title, artist):
            out.append(c)
    return sorted(out, key=lambda c: -c["score"])[:3]
