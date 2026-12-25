"""Recherche EN LIGNE de sons qu'on n'a pas encore (barre de recherche de l'accueil).

Catalogue : Deezer (public, sans compte) → titres propres, artiste, album, durée exacte, pochette.
Si Deezer ne répond pas ou ne trouve rien : recherche YouTube (yt-dlp).
L'import passe ensuite par l'ImportWorker : comme pour Spotify, la bonne version est retrouvée sur YouTube.
"""
import json
import queue
import re
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal

from .matcher import norm, split_artists

DEEZER = "https://api.deezer.com"
UA = {"User-Agent": "Mozilla/5.0 4tafy"}
LIMIT = 25


def _http(url, timeout=12):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def track_key(title, artist):
    """Sert à savoir si un son est déjà dans la bibliothèque. Le titre COMPLET compte : « One More Time » et
    « One More Time (Radio Edit) » sont deux sons différents."""
    return norm(title or ""), (split_artists(artist or "") or [""])[0]


def _deezer(path, **params):
    for wait in (1.5, 3.0, 0):
        data = json.loads(_http(f"{DEEZER}{path}?" + urllib.parse.urlencode(params)).decode("utf-8"))
        if wait and isinstance(data, dict) and (data.get("error") or {}).get("code") == 4:   # trop de demandes d'un coup
            time.sleep(wait)
            continue
        break
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(data["error"].get("message", "erreur Deezer"))
    return data


def _deezer_item(t):
    album = t.get("album") or {}
    return {
        "key": f"deezer:track:{t['id']}",
        "kind": "deezer",
        "title": t.get("title") or t.get("title_short") or "",
        "artist": (t.get("artist") or {}).get("name", ""),
        "album": album.get("title", ""),
        "duration": float(t.get("duration") or 0),
        "cover": album.get("cover_xl") or album.get("cover_big") or "",
        "thumb": album.get("cover_medium") or album.get("cover_small") or "",
        "explicit": bool(t.get("explicit_lyrics")),
    }


def search_deezer(q, limit=LIMIT):
    data = _deezer("/search", q=q, limit=limit)
    return [_deezer_item(t) for t in data.get("data", [])
            if t.get("type", "track") == "track" and t.get("readable", True)]


def search_itunes(q, limit=LIMIT):
    """Second catalogue (public, sans compte), quand Deezer ne répond pas."""
    url = "https://itunes.apple.com/search?" + urllib.parse.urlencode({"term": q, "entity": "song", "limit": limit, "country": "FR"})
    out = []
    for t in json.loads(_http(url).decode("utf-8")).get("results", []):
        art = t.get("artworkUrl100") or ""
        out.append({"key": f"itunes:track:{t['trackId']}", "kind": "itunes", "title": t.get("trackName") or "",
                    "artist": t.get("artistName") or "", "album": t.get("collectionName") or "",
                    "duration": float(t.get("trackTimeMillis") or 0) / 1000, "cover": art.replace("100x100", "1000x1000"),
                    "thumb": art.replace("100x100", "250x250"), "explicit": t.get("trackExplicitness") == "explicit"})
    return out


def find_artist_exact(name):
    """L'artiste Deezer qui porte exactement ce nom (le plus suivi en cas d'homonymes), sinon None."""
    found = _deezer("/search/artist", q=name, limit=10).get("data", [])
    same = [x for x in found if norm(x.get("name", "")) == norm(name)]
    return max(same, key=lambda x: int(x.get("nb_fan") or 0)) if same else None


def artist_top(name, limit=20):
    """Page Artiste : l'artiste Deezer qui porte CE nom (sinon rien, pour ne pas montrer quelqu'un d'autre)
    et ses titres les plus écoutés. → {"artist": {...} ou None, "items": [...], "thumbs": [(clé, url)]}"""
    a = find_artist_exact(name)
    if not a:
        return {"artist": None, "items": [], "thumbs": []}
    top = _deezer(f"/artist/{a['id']}/top", limit=limit).get("data", [])
    items = [_deezer_item(t) for t in top if t.get("readable", True)]
    picture = a.get("picture_xl") or a.get("picture_big") or ""
    thumbs = [("artist:picture", picture)] if picture and "/artist//" not in picture else []  # « //» = pas de photo
    thumbs += [(it["key"], it["thumb"]) for it in items if it["thumb"]]
    try:
        albums = artist_albums(a["id"], a["name"])
    except Exception:
        albums = []                        # les titres restent affichés sans les albums
    thumbs += [(x["key"], x["thumb"]) for x in albums if x["thumb"]]
    return {"artist": {"name": a["name"], "fans": int(a.get("nb_fan") or 0)}, "items": items, "albums": albums,
            "thumbs": thumbs}


def artist_albums(aid, name, limit=12):
    """Albums et EP de l'artiste, les plus récents d'abord (sans les singles, sauf s'il n'y a que ça)."""
    found = _deezer(f"/artist/{aid}/albums", limit=60).get("data", [])
    big = [x for x in found if x.get("record_type") in ("album", "ep")] or found
    out, seen = [], set()
    for x in sorted(big, key=lambda x: x.get("release_date") or "", reverse=True):
        k = norm(x.get("title", ""))
        if k in seen:                      # même album, version explicite et version propre
            continue
        seen.add(k)
        out.append({"key": f"deezer:album:{x['id']}", "id": x["id"], "title": x.get("title", ""), "artist": name,
                    "creator": name, "count": 0, "year": (x.get("release_date") or "")[:4],
                    "link": x.get("link") or f"https://www.deezer.com/album/{x['id']}",
                    "cover": x.get("cover_xl") or x.get("cover_big") or "",
                    "thumb": x.get("cover_big") or x.get("cover_medium") or ""})
    return out[:limit]


def album_tracks(album):
    """Sons d'un album Deezer (format des résultats de recherche)."""
    data = _deezer(f"/album/{album['id']}/tracks", limit=100).get("data", [])
    out = []
    for t in data:
        if t.get("readable", True):
            it = _deezer_item(t)
            it.update(album=album["title"], cover=album["cover"], thumb=album["thumb"])
            out.append(it)
    return out


def search_youtube(q, limit=15):
    from .matcher import _flat
    out = []
    for c in _flat(f"ytsearch{limit}:{q}", limit):
        channel = (c.get("channel") or "").replace(" - Topic", "")
        artist, title = channel, c["title"]
        if " - " in title:  # « Artiste - Titre » (ou « Titre - Artiste » quand la chaîne est à droite)
            left, right = [s.strip() for s in title.split(" - ", 1)]
            ch = norm(channel)
            swap = ch and ch in norm(right) and ch not in norm(left)
            artist, title = (right, left) if swap else (left, right)
        out.append({
            "key": f"Youtube:{c['id']}", "kind": "youtube", "url": c["url"],
            "title": title, "artist": artist, "album": "", "duration": float(c.get("duration") or 0),
            "cover": "", "thumb": f"https://i.ytimg.com/vi/{c['id']}/mqdefault.jpg", "explicit": False,
        })
    return out


def search(q):
    """Résultats + source utilisée (« Deezer », « iTunes » ou « YouTube »)."""
    try:
        res = search_deezer(q)
        if res:
            return res, "Deezer"
    except Exception:
        pass
    try:
        res = search_itunes(q)
        if res:
            return res, "iTunes"
    except Exception:
        pass
    return search_youtube(q), "YouTube"


# ------------------------------------------------------------------ playlists Deezer
def _playlist_item(p):
    return {"key": f"deezer:playlist:{p['id']}", "id": p["id"], "title": p.get("title", ""),
            "creator": (p.get("user") or p.get("creator") or {}).get("name", ""),
            "count": int(p.get("nb_tracks") or 0), "link": p.get("link") or f"https://www.deezer.com/playlist/{p['id']}",
            "thumb": p.get("picture_medium") or p.get("picture_small") or ""}


def search_playlists(q, limit=8):
    """Playlists publiques Deezer pour ces mots (les plus grosses d'abord parmi les plus pertinentes)."""
    found = [_playlist_item(p) for p in _deezer("/search/playlist", q=q, limit=limit).get("data", [])
             if int(p.get("nb_tracks") or 0) > 0]
    return found


def search_all(q):
    """Recherche de l'accueil : sons + playlists. → ({"items", "playlists", "thumbs"}, source)."""
    items, source = search(q)
    try:
        playlists = search_playlists(q) if source == "Deezer" else []
    except Exception:
        playlists = []   # les sons restent affichés même si la recherche de playlists échoue
    thumbs = [(p["key"], p["thumb"]) for p in playlists if p["thumb"]]
    thumbs += [(r["key"], r["thumb"]) for r in items if r.get("thumb")]
    return {"items": items, "playlists": playlists, "thumbs": thumbs}, source


def playlist_tracks(pid, limit=500):
    """Sons d'une playlist Deezer (format des résultats de recherche)."""
    out, index = [], 0
    while len(out) < limit:
        page = _deezer(f"/playlist/{pid}/tracks", index=index, limit=100)
        data = page.get("data", [])
        out += [_deezer_item(t) for t in data if t.get("readable", True)]
        if not page.get("next") or not data:
            break
        index += len(data)
    return out[:limit]


def deezer_collection(url):
    """Lien Deezer (playlist, album, titre ; liens courts deezer.page.link compris) → infos pour l'import :
    {"kind", "name", "cover", "tracks": [{"title", "artist", "duration", "uri", "album", "cover"}]}."""
    if "page.link" in url:   # lien court de l'appli Deezer → vrai lien
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=12) as r:
            url = r.geturl()
    m = re.search(r"deezer\.com/(?:[a-z]{2}/)?(playlist|album|track)/(\d+)", url)
    if not m:
        raise RuntimeError("lien Deezer non reconnu (playlist, album ou titre)")
    kind, did = m.groups()
    info = _deezer(f"/{kind}/{did}")
    if kind == "track":
        items = [_deezer_item(info)]
        name, cover = items[0]["title"], items[0]["cover"]
    elif kind == "album":
        items = [_deezer_item(t) for t in info.get("tracks", {}).get("data", []) if t.get("readable", True)]
        name, cover = info.get("title", ""), info.get("cover_xl") or info.get("cover_big") or ""
        for it in items:
            it.update(album=name, cover=cover)
    else:
        items = playlist_tracks(did)
        name, cover = info.get("title", ""), info.get("picture_xl") or info.get("picture_big") or ""
    tracks = [{"title": it["title"], "artist": it["artist"], "duration": it["duration"], "uri": it["key"],
               "album": it["album"], "cover": it["cover"]} for it in items]
    return {"kind": kind, "name": name, "cover": cover, "tracks": tracks}


class Searcher(QObject):
    """Recherche dans un thread de fond. Seule la DERNIÈRE recherche compte (jeton)."""
    results = Signal(int, object, str, str)   # jeton, résultats, source, erreur
    thumb = Signal(int, str, bytes)           # jeton, clé du résultat, image

    def __init__(self, parent=None):
        super().__init__(parent)
        self.token = 0
        self.jobs = queue.Queue()
        self.pool = ThreadPoolExecutor(max_workers=4)
        threading.Thread(target=self._run, daemon=True).start()

    def search(self, q):
        return self.run(lambda: search(q))

    def artist(self, name):
        """Titres populaires d'un artiste (page Artiste) ; résultats = le dict de artist_top()."""
        return self.run(lambda: (artist_top(name), "Deezer"))

    def run(self, job):
        """job() → (résultats, source). Les vignettes listées sont ensuite téléchargées (signal thumb)."""
        self.token += 1
        self.jobs.put((self.token, job))
        return self.token

    def cancel(self):
        self.token += 1

    def _run(self):
        while True:
            token, job = self.jobs.get()
            while not self.jobs.empty():  # on a retapé entre-temps : on saute aux mots les plus récents
                token, job = self.jobs.get()
            if token != self.token:
                continue
            try:
                res, src = job()
                err = ""
            except Exception as e:
                from .net import friendly_error
                res, src, err = [], "", friendly_error(e)
            if token != self.token:
                continue
            self.results.emit(token, res, src, err)
            thumbs = res.get("thumbs", []) if isinstance(res, dict) else \
                [(r["key"], r["thumb"]) for r in res if r.get("thumb")]
            for key, url in thumbs:
                self.pool.submit(self._thumb, token, key, url)

    def _thumb(self, token, key, url):
        if token != self.token:
            return
        try:
            data = _http(url, timeout=10)
        except Exception:
            return
        if token == self.token and len(data) > 300:
            self.thumb.emit(token, key, data)
