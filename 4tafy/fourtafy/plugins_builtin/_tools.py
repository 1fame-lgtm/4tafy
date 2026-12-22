"""Outils partagés des plugins « Outils » (pas un plugin : 4tafy ignore les fichiers en « _ »)."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel

UA = "4tafy/1.0 (lecteur de musique open source)"


def http_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def download(url, dest, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    if len(data) < 2000:
        raise ValueError("image trop petite")
    Path(dest).write_bytes(data)
    return str(dest)


def _score(title, artist, duration, c_title, c_artist, c_dur):
    """Ressemblance entre un son et un résultat du catalogue (sûr à partir de 62)."""
    from fourtafy.matcher import core_title, norm, split_artists
    main = (split_artists(artist) or [""])[0]
    theirs = split_artists(c_artist) or [""]
    s = 60 * SequenceMatcher(None, core_title(title), core_title(c_title)).ratio()
    s += 30 * max(SequenceMatcher(None, main, norm(a)).ratio() for a in theirs)
    if duration and c_dur:
        d = abs(c_dur - duration)
        s += 15 if d < 4 else 5 if d < 12 else -15
    for bad in ("karaoke", "instrumental", "remix", "live", "cover", "sped up", "slowed"):
        if (bad in norm(c_title)) != (bad in norm(title)):
            s -= 25
    return s


_itunes_pause = 0.0      # iTunes refuse au-delà d'une vingtaine de recherches par minute : on le laisse alors souffler


def _itunes(term, title, artist, duration, country):
    global _itunes_pause
    if time.time() < _itunes_pause:
        return None, 0.0
    try:
        res = http_json("https://itunes.apple.com/search?" + urllib.parse.urlencode(
            {"term": term, "entity": "song", "limit": 10, "country": country})).get("results", [])
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            _itunes_pause = time.time() + 65
        return None, 0.0
    best, best_s = None, 0.0
    for r in res:
        s = _score(title, artist, duration, r.get("trackName", ""), r.get("artistName", ""),
                   (r.get("trackTimeMillis") or 0) / 1000)
        if s > best_s:
            best, best_s = r, s
    if best is None:
        return None, 0.0
    return {"artist": best.get("artistName", ""), "title": best.get("trackName", ""),
            "album": best.get("collectionName", ""), "year": (best.get("releaseDate") or "")[:4],
            "genre": best.get("primaryGenreName", ""),
            "artwork": (best.get("artworkUrl100") or "").replace("100x100bb", "1000x1000bb")}, best_s


def _deezer(term, title, artist, duration):
    res = http_json("https://api.deezer.com/search?" + urllib.parse.urlencode({"q": term, "limit": 10})).get("data", [])
    best, best_s = None, 0.0
    for r in res:
        s = _score(title, artist, duration, r.get("title", ""), (r.get("artist") or {}).get("name", ""),
                   r.get("duration") or 0)
        if s > best_s:
            best, best_s = r, s
    if best is None or best_s < 62:
        return None, best_s
    al = best.get("album") or {}
    info = {"artist": (best.get("artist") or {}).get("name", ""), "title": best.get("title", ""),
            "album": al.get("title", ""), "year": "", "genre": "", "artwork": al.get("cover_xl") or ""}
    try:
        more = http_json(f"https://api.deezer.com/album/{al['id']}")
        info["year"] = (more.get("release_date") or "")[:4]
        info["genre"] = ((more.get("genres") or {}).get("data") or [{}])[0].get("name", "")
    except Exception:
        pass
    return info, best_s


def find_info(title, artist, duration=0):
    """Infos officielles d'un son (artist, title, album, year, genre, artwork 1000 px) dans les catalogues publics
    d'iTunes puis de Deezer, gratuits et sans clé. None si rien de sûr. Lève ConnectionError si aucun ne répond."""
    from fourtafy.matcher import core_title, split_artists
    main = (split_artists(artist) or [""])[0]
    term = f"{main} {core_title(title)}".strip()
    fails = 0
    for look in (lambda: _itunes(term, title, artist, duration, "FR"), lambda: _deezer(term, title, artist, duration)):
        try:
            info, s = look()
        except Exception:
            fails += 1
            continue
        if info and s >= 62:
            info["score"] = round(s)
            return info
    if fails == 2:
        raise ConnectionError("les catalogues ne répondent pas")
    return None


def source_picker(api, label="Source"):
    """Ligne « Source : bibliothèque / playlist » ; renvoie (layout, fonction qui donne les titres)."""
    row = QHBoxLayout()
    row.addWidget(QLabel(label))
    box = QComboBox()
    box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(12)

    def fill():
        cur = box.currentData()
        box.clear()
        box.addItem("Toute la bibliothèque", None)
        for p in api.lib.playlists:
            box.addItem(f"Playlist : {p['name']}", p["id"])
        box.setCurrentIndex(max(0, box.findData(cur)))

    fill()
    box.showPopup = (lambda orig: (lambda: (fill(), orig())))(box.showPopup)  # liste à jour à l'ouverture
    row.addWidget(box, 1)

    def tracks():
        pid = box.currentData()
        items = api.lib.playlist_tracks(pid) if pid else api.lib.all_tracks()
        return [t for t in items if t.get("path") and Path(t["path"]).exists()]

    return row, tracks
