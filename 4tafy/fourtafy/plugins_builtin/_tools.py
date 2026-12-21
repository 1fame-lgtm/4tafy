"""Outils partagés des plugins « Outils » (pas un plugin : 4tafy ignore les fichiers en « _ »)."""
import json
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


def itunes_search(title, artist, duration=0, country="FR"):
    """Meilleure correspondance dans le catalogue public d'iTunes (gratuit, sans clé). None si rien de sûr."""
    from fourtafy.matcher import core_title, norm, split_artists
    main = (split_artists(artist) or [""])[0]
    term = f"{main} {core_title(title)}".strip()
    try:
        res = http_json("https://itunes.apple.com/search?" + urllib.parse.urlencode(
            {"term": term, "entity": "song", "limit": 10, "country": country})).get("results", [])
    except Exception:
        return None
    best, best_s = None, 0.0
    for r in res:
        s = 60 * SequenceMatcher(None, core_title(title), core_title(r.get("trackName", ""))).ratio()
        s += 30 * SequenceMatcher(None, main, norm(r.get("artistName", ""))).ratio()
        if duration and r.get("trackTimeMillis"):
            d = abs(r["trackTimeMillis"] / 1000 - duration)
            s += 15 if d < 4 else 5 if d < 12 else -15
        for bad in ("karaoke", "instrumental", "remix", "live", "cover"):
            if bad in norm(r.get("trackName", "")) and bad not in norm(title):
                s -= 25
        if s > best_s:
            best, best_s = r, s
    if best is None or best_s < 62:
        return None
    best = dict(best)
    best["score"] = round(best_s)
    best["artwork"] = (best.get("artworkUrl100") or "").replace("100x100bb", "1000x1000bb")
    best["year"] = (best.get("releaseDate") or "")[:4]
    return best


def source_picker(api, label="Source"):
    """Ligne « Source : bibliothèque / playlist » ; renvoie (layout, fonction qui donne les titres)."""
    row = QHBoxLayout()
    row.addWidget(QLabel(label))
    box = QComboBox()
    box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(20)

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
