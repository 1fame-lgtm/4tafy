"""Bibliothèque musicale : titres + playlists, sauvegardés dans un simple fichier JSON."""
import json
import os
import threading
import time
import uuid
from pathlib import Path

from . import config as _config
from .config import LIBRARY_FILE, MUSIC_DIR, COVERS_DIR, ensure_dirs

TRACK_DEFAULTS = {
    "title": "Sans titre",
    "artist": "",
    "album": "",
    "duration": 0,        # secondes
    "path": "",           # fichier audio local
    "cover": "",          # image de pochette
    "source": "local",    # youtube / spotify / tiktok / soundcloud / local / web
    "source_id": "",      # identifiant unique côté source (anti-doublons)
    "url": "",
    "added": 0,
    "liked": False,
    "plays": 0,
}
# champs propres à chaque profil d'écoute (voir profiles.py) : gardés dans me.json du profil, pas dans library.json
PERSONAL = ("liked", "plays", "slots")


class Library:
    def __init__(self, path=LIBRARY_FILE):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.rev = 0              # +1 à chaque enregistrement (la synchro voit qu'il y a du nouveau)
        self.tracks = {}
        self.playlists = []
        self.profile = _config.PROFILE_ID
        self._base, self._base_playlists = {}, []     # valeurs du premier profil, remises telles quelles en écrivant
        from . import profiles
        self.shared = profiles.shared()
        self.load()

    # ------------------------------------------------------------------ persistance
    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        for t in data.get("tracks", []):
            tr = dict(TRACK_DEFAULTS, **t)
            self.tracks[tr["id"]] = tr
        self.playlists = data.get("playlists", [])
        if self.profile != "main":
            self._load_personal()

    def _me_file(self):
        return _config.PROFILE_DIR / "me.json"

    def _load_personal(self):
        """Autre profil que le premier : ses likes, écoutes et playlists remplacent ceux écrits dans library.json."""
        self._base = {tid: {k: t[k] for k in PERSONAL if k in t} for tid, t in self.tracks.items()}
        self._base_playlists = self.playlists
        try:
            me = json.loads(self._me_file().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            me = {}
        mine = me.get("tracks", {})
        for tid, t in self.tracks.items():
            for k in PERSONAL:
                t.pop(k, None)
            t.update({"liked": False, "plays": 0})
            t.update(mine.get(tid, {}))
        self.playlists = me.get("playlists", [])

    def _write(self, path, data):
        tmp = Path(path).with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, path)

    def save(self):
        with self.lock:
            self.rev += 1
            ensure_dirs()
            if self.profile == "main":
                self._write(self.path, {"version": 1, "tracks": list(self.tracks.values()),
                                        "playlists": self.playlists})
            else:
                out, mine = [], {}
                for tid, t in self.tracks.items():
                    own = {k: t[k] for k in PERSONAL if t.get(k)}
                    if own:
                        mine[tid] = own
                    base = {k: v for k, v in t.items() if k not in PERSONAL}
                    base.update(self._base.get(tid, {}))
                    out.append(base)
                self._write(self.path, {"version": 1, "tracks": out, "playlists": self._base_playlists})
                _config.PROFILE_DIR.mkdir(parents=True, exist_ok=True)
                self._write(self._me_file(), {"version": 1, "tracks": mine, "playlists": self.playlists})
            self._backup()

    def _backup(self):
        """Une copie datée de library.json par jour dans backups/, les 7 dernières gardées."""
        import shutil
        from datetime import date
        d = self.path.parent / "backups"
        dest = d / f"library-{date.today().isoformat()}.json"
        if dest.exists():
            return
        try:
            d.mkdir(exist_ok=True)
            shutil.copy2(self.path, dest)
            if self.profile != "main" and self._me_file().exists():     # données du profil, dans son dossier
                pd = _config.PROFILE_DIR / "backups"
                pd.mkdir(exist_ok=True)
                shutil.copy2(self._me_file(), pd / f"me-{date.today().isoformat()}.json")
                for old in sorted(pd.glob("me-*.json"))[:-7]:
                    old.unlink()
            for old in sorted(d.glob("library-*.json"))[:-7]:
                old.unlink()
        except OSError:
            pass                     # une sauvegarde ratée ne doit jamais empêcher d'enregistrer

    # ------------------------------------------------------------------ titres
    def add_track(self, **fields):
        with self.lock:
            tr = dict(TRACK_DEFAULTS, **fields)
            tr["id"] = uuid.uuid4().hex[:12]
            tr["added"] = tr["added"] or time.time()
            tr.setdefault("owner", self.profile)
            self.tracks[tr["id"]] = tr
            self.save()
            return tr

    def visible(self, t):
        """Bibliothèque non partagée : chaque profil ne voit que les sons qu'il a importés (sans propriétaire =
        importé avant les profils = au premier profil)."""
        return self.shared or t.get("owner", "main") == self.profile

    def get(self, tid):
        return self.tracks.get(tid)

    def find_by_source(self, source_id):
        if not source_id:
            return None
        with self.lock:
            return next((t for t in self.tracks.values() if t["source_id"] == source_id and not t.get("discover")
                         and self.visible(t)), None)

    def find_by_path(self, path):
        norm = os.path.normcase(os.path.abspath(path))
        with self.lock:
            return next((t for t in self.tracks.values()
                         if t["path"] and not t.get("discover") and self.visible(t) and os.path.normcase(os.path.abspath(t["path"])) == norm), None)

    def update_track(self, tid, **fields):
        with self.lock:
            if tid in self.tracks:
                self.tracks[tid].update(fields)
                self.save()

    def toggle_like(self, tid):
        with self.lock:
            t = self.tracks.get(tid)
            if t:
                t["liked"] = not t["liked"]
                self.save()
                return t["liked"]
        return False

    def remove_tracks(self, tids, delete_files=False):
        with self.lock:
            for tid in tids:
                t = self.tracks.pop(tid, None)
                if not t:
                    continue
                if delete_files:
                    # on ne supprime que ce que 4tafy a lui-même téléchargé
                    for key, folder in (("path", MUSIC_DIR), ("cover", COVERS_DIR)):
                        f = t.get(key)
                        try:
                            if f and Path(f).resolve().is_relative_to(folder.resolve()):
                                Path(f).unlink(missing_ok=True)
                        except OSError:
                            pass
            for pl in self.playlists:
                pl["tracks"] = [x for x in pl["tracks"] if x in self.tracks]
            self.save()

    def all_tracks(self, discoveries=False):
        """Tous les titres. Les « découvertes » (sons similaires écoutés à l'essai, pas encore ajoutés)
        restent cachés, sauf si discoveries=True."""
        with self.lock:
            return sorted((t for t in self.tracks.values() if (discoveries or not t.get("discover")) and self.visible(t)),
                          key=lambda t: t["added"], reverse=True)

    def liked_tracks(self):
        return [t for t in self.all_tracks() if t["liked"]]

    # ------------------------------------------------------------------ playlists
    def create_playlist(self, name, description=""):
        with self.lock:
            pl = {"id": uuid.uuid4().hex[:12], "name": name or "Nouvelle playlist",
                  "description": description, "cover": "", "tracks": [], "created": time.time()}
            self.playlists.append(pl)
            self.save()
            return pl

    def get_playlist(self, pid):
        return next((p for p in self.playlists if p["id"] == pid), None)

    def update_playlist(self, pid, **fields):
        with self.lock:
            pl = self.get_playlist(pid)
            if pl:
                pl.update(fields)
                self.save()

    def delete_playlist(self, pid):
        with self.lock:
            self.playlists = [p for p in self.playlists if p["id"] != pid]
            self.save()

    def add_to_playlist(self, pid, tids):
        with self.lock:
            pl = self.get_playlist(pid)
            if not pl:
                return 0
            n = 0
            for tid in tids:
                if tid in self.tracks and tid not in pl["tracks"]:
                    pl["tracks"].append(tid)
                    n += 1
            self.save()
            return n

    def remove_from_playlist(self, pid, tids):
        with self.lock:
            pl = self.get_playlist(pid)
            if pl:
                pl["tracks"] = [t for t in pl["tracks"] if t not in set(tids)]
                self.save()

    def move_in_playlist(self, pid, tid, delta):
        with self.lock:
            pl = self.get_playlist(pid)
            if not pl or tid not in pl["tracks"]:
                return
            i = pl["tracks"].index(tid)
            j = max(0, min(len(pl["tracks"]) - 1, i + delta))
            pl["tracks"].insert(j, pl["tracks"].pop(i))
            self.save()

    def reorder_in_playlist(self, pid, tids, before=None):
        """Glisser-déposer : pose les sons `tids` (dans leur ordre actuel) juste avant le son `before`
        (None = à la fin de la playlist)."""
        with self.lock:
            pl = self.get_playlist(pid)
            if not pl:
                return
            moving = set(tids)
            block = [t for t in pl["tracks"] if t in moving]
            rest = [t for t in pl["tracks"] if t not in moving]
            i = rest.index(before) if before in rest else len(rest)
            pl["tracks"] = rest[:i] + block + rest[i:]
            self.save()

    def reorder_playlists(self, pids):
        """Nouvel ordre des playlists (barre de gauche, accueil)."""
        with self.lock:
            rank = {pid: i for i, pid in enumerate(pids)}
            self.playlists.sort(key=lambda p: rank.get(p["id"], len(rank)))
            self.save()

    def playlist_tracks(self, pid):
        pl = self.get_playlist(pid)
        if not pl:
            return []
        return [self.tracks[t] for t in pl["tracks"] if t in self.tracks]

    def playlist_cover_track(self, pid):
        return next((t for t in self.playlist_tracks(pid) if t.get("cover")), None)

    def export_m3u(self, pid, dest):
        pl = self.get_playlist(pid)
        with open(dest, "w", encoding="utf-8") as f:
            f.write("#EXTM3U\n")
            f.write(f"#PLAYLIST:{pl['name']}\n")
            for t in self.playlist_tracks(pid):
                f.write(f"#EXTINF:{int(t['duration'])},{t['artist']} - {t['title']}\n{t['path']}\n")
