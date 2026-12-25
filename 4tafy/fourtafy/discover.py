"""DÉCOUVERTES — quand une playlist se termine, la musique continue avec des sons similaires que tu n'as PAS
encore, et une carte « + Ajouter » permet de les mettre dans ta playlist en un clic.

Suggestions : catalogue public de Deezer (artistes similaires, sans compte). Audio : YouTube (yt-dlp).
Les découvertes vivent dans la bibliothèque avec "discover": True (cachées partout) ; celles qu'on ne garde pas
(ni ajoutées, ni likées, ni mises dans une playlist) sont supprimées à la fermeture."""
import json
import queue
import random
import shutil
import threading
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QToolButton, QVBoxLayout, QWidget

from .config import COVERS_DIR, DATA_DIR, MUSIC_DIR
from .matcher import best_match, core_title, fits, norm, split_artists
from .player import REPEAT_OFF

DEEZER = "https://api.deezer.com"
UA = {"User-Agent": "Mozilla/5.0 4tafy"}
AHEAD = 2        # découvertes préparées à l'avance dans la file
MAX_RUN = 25     # découvertes maximum à la suite


# =============================================================================== recherche de sons similaires
def _get(path, **params):
    url = DEEZER + path + ("?" + urllib.parse.urlencode(params) if params else "")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=12) as r:
        data = json.loads(r.read().decode("utf-8"))
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(data["error"].get("message", "erreur Deezer"))
    return data


def find_artist(name):
    """Identifiant Deezer d'un artiste (le résultat dont le nom correspond, sinon le premier)."""
    try:
        res = _get("/search/artist", q=name, limit=5).get("data", [])
    except Exception:
        return None
    for a in res:
        if norm(a["name"]) == norm(name):
            return a["id"]
    return res[0]["id"] if res else None


def track_key(title, artist):
    return norm(core_title(title or "")), (split_artists(artist or "") or [""])[0]


def suggest(seed_artists, exclude, n=40):
    """Sons similaires aux artistes donnés (du plus présent au moins présent), absents de `exclude`.
    Mélange la « radio » Deezer de chaque artiste : surtout des artistes proches, un peu du même artiste."""
    pools, seen = [], set(exclude)
    for name in seed_artists[:5]:
        aid = find_artist(name)
        if not aid:
            continue
        try:
            radio = _get(f"/artist/{aid}/radio", limit=50).get("data", [])
        except Exception:
            radio = []
        pool = []
        for t in radio:
            artist = t.get("artist", {}).get("name", "")
            title = t.get("title_short") or t.get("title") or ""
            key = track_key(title, artist)
            if not key[0] or key in seen:
                continue
            seen.add(key)
            album = t.get("album", {})
            pool.append({"title": title, "artist": artist, "duration": float(t.get("duration") or 0),
                         "album": album.get("title", ""), "cover": album.get("cover_xl") or album.get("cover_big") or "",
                         "same": key[1] == norm(name)})
        pool.sort(key=lambda c: (c["same"], random.random()))
        pools.append(pool)
    out, per_artist = [], Counter()
    while pools and len(out) < n:  # tour à tour dans chaque radio : plus de variété
        for pool in list(pools):
            while pool:
                c = pool.pop(0)
                if per_artist[c["artist"].lower()] < 2:
                    per_artist[c["artist"].lower()] += 1
                    out.append(c)
                    break
            if not pool:
                pools.remove(pool)
    return out[:n]


def _elsewhere(cand, folder, cancel):
    """YouTube demande de ralentir : la même chose sur une autre source (altsource.py), sinon rien pour l'instant."""
    import yt_dlp
    from . import altsource
    for c in altsource.find(cand["title"], cand["artist"], cand["duration"]):
        if cancel.is_set():
            return None
        try:
            with yt_dlp.YoutubeDL({"format": "bestaudio/best", "outtmpl": str(folder / "%(id)s.%(ext)s"), "quiet": True,
                                   "no_warnings": True, "noprogress": True, "noplaylist": True}) as ydl:
                info = ydl.extract_info(c["url"], download=True)
                path = ((info.get("requested_downloads") or [{}])[0]).get("filepath") or ydl.prepare_filename(info)
            if Path(path).exists():
                return path, c["url"], c["title"], str(c["id"])
        except Exception as e:
            altsource.failed(e)
    return None


def download(cand, folder, cancel):
    """Trouve la bonne version (YouTube, sinon une autre source) et la télécharge.
    Renvoie (chemin, url, titre trouvé, identifiant)."""
    import yt_dlp
    from . import ytguard
    from .matcher import Blocked
    if ytguard.throttled():        # YouTube vient de bloquer : les imports passent avant les découvertes
        return _elsewhere(cand, folder, cancel)
    try:
        best, _sure, ranked = best_match(cand["title"], cand["artist"], cand["duration"], wait=False, light=True)
        if not fits(ranked):       # résultats douteux : ailleurs avant d'insister auprès de YouTube
            got = _elsewhere(cand, folder, cancel)
            if got or cancel.is_set():
                return got
            best, _sure, ranked = best_match(cand["title"], cand["artist"], cand["duration"], wait=False)
    except Blocked:
        return _elsewhere(cand, folder, cancel)
    if best is None or cancel.is_set():
        return None
    opts = {"format": "bestaudio/best", "outtmpl": str(folder / "%(id)s.%(ext)s"),
            "noplaylist": True, "quiet": True, "no_warnings": True, "noprogress": True, "retries": 3,
            "restrictfilenames": True, "windowsfilenames": True}
    opts.update(ytguard.extra_opts())
    last = None
    for client in (None, ["tv", "web_safari"], ["android_vr", "ios"]):  # YouTube refuse parfois un client (403)
        if ytguard.pause_left() > 0:
            return _elsewhere(cand, folder, cancel)
        ytguard.gate()
        o = dict(opts, extractor_args=ytguard.LIGHT)
        if client:
            o["extractor_args"] = {"youtube": {"player_client": client}}
            o["format"] = "bestaudio/best"
        try:
            with yt_dlp.YoutubeDL(o) as ydl:
                ytguard.share_player(ydl)
                info = ydl.extract_info(best["url"], download=True)
                path = ""
                for d in info.get("requested_downloads") or []:
                    path = d.get("filepath") or path
                path = path or ydl.prepare_filename(info)
            if Path(path).exists():
                return path, info.get("webpage_url") or best["url"], info.get("title", ""), info.get("id", "")
        except Exception as e:
            last = e
            if ytguard.is_bot(e):
                ytguard.mark_blocked(e)
                return _elsewhere(cand, folder, cancel)
            if cancel.is_set():
                return None
    if last:
        raise last
    return None


class Fetcher(QObject):
    """Thread de fond : cherche les suggestions puis télécharge les sons un par un, à la demande."""
    found = Signal(int, object)          # jeton de session, suggestions
    ready = Signal(int, object, object)  # jeton, suggestion, (chemin, url, titre yt, id yt, pochette)
    failed = Signal(int, object, str)

    def __init__(self, folder):
        super().__init__()
        self.folder = folder
        self.jobs = queue.Queue()
        self.cancel = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        from .importer import download_image
        while True:
            job = self.jobs.get()
            if job is None:
                return
            kind, token, data = job
            try:
                if kind == "suggest":
                    self.found.emit(token, suggest(*data))
                else:
                    res = download(data, self.folder, self.cancel)
                    if res is None:
                        self.failed.emit(token, data, "introuvable")
                        continue
                    cover = download_image(data["cover"], self.folder / f"{res[3]}.jpg") if data.get("cover") else ""
                    self.ready.emit(token, data, res + (cover or "",))
            except Exception as e:
                self.failed.emit(token, data if kind != "suggest" else None, str(e)[:160])


# =============================================================================== carte « découverte »
class DiscoverCard(QWidget):
    """Carte en bas à droite pendant qu'une découverte joue : « + Ajouter à la playlist », Passer, ✕."""

    def __init__(self, ctrl):
        super().__init__(ctrl.main.bg)
        self.ctrl = ctrl
        self.tid = None
        self._dismissed = set()
        self.setFixedSize(430, 86)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 10, 10, 10)
        lay.setSpacing(10)
        self.cover = QLabel()
        self.cover.setFixedSize(60, 60)
        lay.addWidget(self.cover)
        col = QVBoxLayout()
        col.setSpacing(1)
        self.kicker = QLabel("DÉCOUVERTE")
        self.title = QLabel()
        self.artist = QLabel()
        for w in (self.kicker, self.title, self.artist):
            col.addWidget(w)
        lay.addLayout(col, 1)
        btns = QVBoxLayout()
        btns.setSpacing(4)
        row = QHBoxLayout()
        row.setSpacing(2)
        self.add = QPushButton("+ Ajouter")
        self.add.setObjectName("accent")
        self.add.setMinimumWidth(96)
        self.add.setCursor(Qt.PointingHandCursor)
        self.add.clicked.connect(lambda: self.ctrl.keep(self.tid, self.ctrl.target_playlist()))
        row.addWidget(self.add)
        self.more = QToolButton()
        self.more.setText("▾")
        self.more.setToolTip("Ajouter ailleurs…")
        self.more.setCursor(Qt.PointingHandCursor)
        self.more.setPopupMode(QToolButton.InstantPopup)
        self.menu = QMenu(self)
        self.menu.aboutToShow.connect(self._fill_menu)
        self.more.setMenu(self.menu)
        row.addWidget(self.more)
        btns.addLayout(row)
        low = QHBoxLayout()
        low.addStretch()
        self.skip = QPushButton("Passer")
        self.skip.setObjectName("ghost")
        self.skip.setCursor(Qt.PointingHandCursor)
        self.skip.clicked.connect(lambda: self.ctrl.player.next())
        low.addWidget(self.skip)
        self.close_btn = QToolButton()
        self.close_btn.setText("✕")
        self.close_btn.setToolTip("Masquer")
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.clicked.connect(self._dismiss)
        low.addWidget(self.close_btn)
        btns.addLayout(low)
        lay.addLayout(btns)
        self.hide()
        ctrl.main.bg.installEventFilter(self)

    def _fill_menu(self):
        self.menu.clear()
        lib = self.ctrl.lib
        self.menu.addAction("Ajouter à la bibliothèque seulement", lambda: self.ctrl.keep(self.tid, None))
        self.menu.addAction("Ajouter aux titres likés", lambda: self.ctrl.keep(self.tid, None, like=True))
        if lib.playlists:
            self.menu.addSeparator()
        for pl in lib.playlists:
            self.menu.addAction(f"Ajouter à « {pl['name']} »", lambda pid=pl["id"]: self.ctrl.keep(self.tid, pid))

    def _dismiss(self):
        self._dismissed.add(self.tid)
        self.hide()

    def show_for(self, t):
        from . import graphics as gfx
        if not t or t["id"] in self._dismissed:
            return self.hide()
        self.tid = t["id"]
        c = self.ctrl.main.settings.colors
        self.cover.setPixmap(gfx.track_cover(t, 60, 8))
        fm = self.title.fontMetrics()
        self.title.setText(fm.elidedText(t["title"], Qt.ElideRight, 190))
        self.artist.setText(fm.elidedText(t["artist"], Qt.ElideRight, 190))
        pl = self.ctrl.lib.get_playlist(self.ctrl.target_playlist() or "")
        name = pl["name"].upper() if pl else ""
        while name and fm.horizontalAdvance(f"DÉCOUVERTE · POUR « {name}… »") > 175:
            name = name[:-1]
        short = name if pl and name == pl["name"].upper() else name.rstrip() + "…"
        self.kicker.setText(f"DÉCOUVERTE · POUR « {short} »" if pl else "DÉCOUVERTE · SON SIMILAIRE")
        self.title.setToolTip(f"{t['title']} — {t['artist']}")
        self.kicker.setStyleSheet(f"color:{c['accent']};font-size:10px;font-weight:700;letter-spacing:1px;"
                                  "background:transparent")
        self.title.setStyleSheet(f"color:{c['text']};font-weight:600;background:transparent")
        self.artist.setStyleSheet(f"color:{c['subtext']};font-size:12px;background:transparent")
        tool = f"QToolButton{{border:none;border-radius:8px;padding:3px 7px;color:{c['subtext']};" \
               f"background:transparent}}QToolButton:hover{{background:{c['card']}}}" \
               "QToolButton::menu-indicator{image:none}"
        self.more.setStyleSheet(tool)
        self.close_btn.setStyleSheet(tool)
        self.add.setText("+ Ajouter")
        self.add.setToolTip(f"Ajouter à « {pl['name']} »" if pl else "Ajouter à ta bibliothèque")
        self.add.setEnabled(True)
        self.place()
        self.show()
        self.raise_()

    def kept(self, label):
        self.add.setText("Ajouté")
        self.add.setToolTip(label)
        self.add.setEnabled(False)
        QTimer.singleShot(2500, self.hide)

    def place(self):
        bg = self.parentWidget()
        m = bg.margin
        self.move(bg.width() - m - self.width() - 18, bg.height() - m - 84 - 14 - self.height())

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Resize and self.isVisible():
            self.place()
        return False

    def paintEvent(self, e):
        c = self.ctrl.main.settings.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(self.rect().adjusted(1, 1, -1, -1), 14, 14)
        bg = QColor(c["panel"])
        bg.setAlpha(250)
        p.fillPath(path, bg)
        acc = QColor(c["accent"])
        acc.setAlpha(120)
        p.setPen(acc)
        p.drawPath(path)


# =============================================================================== le moteur
class Discover(QObject):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.player = main.player
        self.lib = main.lib
        self.settings = main.settings
        self.folder = DATA_DIR / "decouvertes"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.token = 0            # change à chaque nouvelle session (nouvelle fin de playlist)
        self.session = None       # {"key", "pl", "cands", "count"}
        self.downloading = False
        self._ended = False
        self._prev_tid = None
        self.fetcher = Fetcher(self.folder)
        self.fetcher.found.connect(self._on_found)
        self.fetcher.ready.connect(self._on_ready)
        self.fetcher.failed.connect(self._on_failed)
        self.card = DiscoverCard(self)
        self._cleanup(startup=True)
        self.player.track_changed.connect(self._on_track)
        self.player.mp.mediaStatusChanged.connect(self._on_status)

    def enabled(self):
        return bool(self.settings["discover"])

    def refresh(self):
        """Après un changement de réglage."""
        if not self.enabled():
            self.token += 1
            self.session = None
        cur = self.player.current
        if cur and cur.get("discover") and self.settings["discover_card"]:
            self.card.show_for(cur)
        else:
            self.card.hide()

    def target_playlist(self):
        return (self.session or {}).get("pl") or None

    def _is_disc(self, tid):
        t = self.lib.get(tid)
        return bool(t and t.get("discover"))

    # ------------------------------------------------------------------ suivi du lecteur
    def _on_track(self, t):
        self._ended = False
        prev, self._prev_tid = self._prev_tid, (t["id"] if t else None)
        if prev and prev != self._prev_tid:  # une découverte likée en passant = gardée
            pt = self.lib.get(prev)
            if pt and pt.get("discover") and pt.get("liked"):
                self.keep(prev, None, quiet=True)
        if t and t.get("discover") and self.settings["discover_card"]:
            self.card.show_for(t)
        else:
            self.card.hide()
        if not self.enabled() or not t:
            return
        if t.get("discover"):
            self._feed()
        elif not self.player.upcoming():
            self._start_session()

    def _on_status(self, status):
        # seulement si c'était VRAIMENT le dernier son (sinon le lecteur enchaîne tout seul sur le suivant)
        # et si le minuteur de sommeil n'a pas demandé l'arrêt (sinon une découverte relançait la musique)
        if status == QMediaPlayer.EndOfMedia and not self.player.upcoming() and self.player.stop_after is None:
            QTimer.singleShot(300, lambda tid=self.player.current_id: self._check_ended(tid))

    def _check_ended(self, tid):
        p = self.player
        if not self.enabled() or p.current_id != tid or p.is_playing() or p._want_play or p.upcoming():
            return
        self._ended = True
        if self.session is None:
            self._start_session()
        if self.session is not None and not self.downloading and not self.session.get("cands"):
            self.main.toast("Fin de la playlist : recherche de sons similaires…")

    def _start_session(self):
        p = self.player
        if p.repeat != REPEAT_OFF:
            return  # la file tourne en boucle : elle ne « se termine » jamais
        base = [i for i in (p.original or p.queue) if not self._is_disc(i)]
        if len(base) < 2 and not self.settings["discover_single"]:
            return
        key = tuple(base)
        if self.session and self.session.get("key") == key:
            return self._feed()
        tracks = [self.lib.get(i) for i in base if self.lib.get(i)]
        pl = p.context if self.lib.get_playlist(p.context or "") else None
        if pl is None:  # file lancée autrement : on cherche la playlist qui lui ressemble le plus
            bset, best = set(base), 0.0
            for cand in self.lib.playlists:
                s = set(cand["tracks"])
                j = len(s & bset) / len(s | bset) if s else 0
                if j > best:
                    pl, best = cand["id"], j
            pl = pl if best >= 0.6 else None
        counts = Counter(a for t in tracks for a in split_artists(t["artist"] or "")[:1])
        seeds = [a for a, _n in counts.most_common(6)]
        cur = p.current
        first = (split_artists(cur["artist"] or "") or [None])[0] if cur else None
        if first:
            seeds = [first] + [a for a in seeds if a != first]
        if not seeds:
            return
        everything = self.lib.all_tracks(discoveries=True)
        exclude = {track_key(t["title"], t["artist"]) for t in everything}
        exclude |= {track_key(t["query"].get("title", ""), t["query"].get("artist", ""))
                    for t in everything if t.get("query")}
        self.token += 1
        self.session = {"key": key, "pl": pl, "cands": None, "count": 0}
        self.downloading = False
        self.fetcher.jobs.put(("suggest", self.token, (seeds, exclude, 40)))

    def _on_found(self, token, cands):
        if token != self.token or self.session is None:
            return
        self.session["cands"] = list(cands)
        if not cands and self._ended:
            self.main.toast("Aucun son similaire trouvé (connexion internet ?)")
        self._feed()

    def _upcoming_disc(self):
        up = self.player.upcoming()
        if any(not self._is_disc(i) for i in up):
            return None  # on n'est plus en fin de file (autre chose a été lancé)
        return len(up)

    def _feed(self):
        s = self.session
        if s is None or not self.enabled() or self.downloading or not s.get("cands"):
            return
        n = self._upcoming_disc()
        if n is None or n >= AHEAD or s["count"] >= MAX_RUN:
            return
        self.downloading = True
        self.fetcher.jobs.put(("download", self.token, s["cands"].pop(0)))

    def _on_ready(self, token, cand, res):
        self.downloading = False
        path, url, yt_title, yt_id, cover = res
        t = self.lib.add_track(title=cand["title"], artist=cand["artist"], album=cand.get("album", ""),
                               duration=cand["duration"], path=str(path), cover=cover, source="youtube",
                               source_id=f"Youtube:{yt_id}", url=url, yt_title=yt_title, discover=True,
                               query={"title": cand["title"], "artist": cand["artist"], "duration": cand["duration"]})
        if token != self.token or self.session is None or self._upcoming_disc() is None:
            return  # sera nettoyée à la fermeture
        p = self.player
        p.enqueue([t["id"]])
        self.session["count"] += 1
        if self._ended:  # la playlist était déjà finie : on lance tout de suite
            self._ended = False
            p.jump_to(len(p.queue) - 1)
        self._feed()

    def _on_failed(self, token, cand, msg):
        if cand is not None:
            self.downloading = False
            if token == self.token:
                self._feed()  # suggestion suivante

    # ------------------------------------------------------------------ garder / nettoyer
    def keep(self, tid, pid, like=False, quiet=False):
        """La découverte devient un vrai son de la bibliothèque (fichiers rangés dans le dossier musique)."""
        lib = self.lib
        t = lib.get(tid)
        if not t:
            return
        fields = {}
        if t.get("discover"):
            fields = {"discover": False, "added": time.time()}
            for key, folder in (("path", MUSIC_DIR), ("cover", COVERS_DIR)):
                src = Path(t.get(key) or "")
                if src.is_file() and src.parent.resolve() == self.folder.resolve():
                    dst = folder / (f"Youtube_{src.name}" if key == "path" else f"{tid}{src.suffix}")
                    try:
                        if key == "path" and self.player.current_id == tid:
                            shutil.copy2(src, dst)  # en cours de lecture (fichier verrouillé) : copie
                        else:
                            shutil.move(str(src), dst)
                        fields[key] = str(dst)
                    except OSError:
                        pass
        if like:
            fields["liked"] = True
        lib.update_track(tid, **fields)
        pl = lib.get_playlist(pid) if pid else None
        if pl and tid not in pl["tracks"]:
            lib.add_to_playlist(pid, [tid])
        label = f"Ajouté à « {pl['name']} »" if pl else ("Ajouté aux titres likés" if like else
                                                          "Ajouté à ta bibliothèque")
        if self.card.tid == tid:
            self.card.kept(label)
        if not quiet:
            self.main.toast(f"{t['title']} : {label[0].lower() + label[1:]}")
        self.main.schedule_refresh()
        self.main.sync_player_buttons()

    def _cleanup(self, startup=False):
        """Supprime les découvertes non gardées (likées ou mises dans une playlist = gardées)."""
        in_pl = {x for pl in self.lib.playlists for x in pl["tracks"]}
        drop = []
        for t in self.lib.all_tracks(discoveries=True):
            if not t.get("discover"):
                continue
            if t.get("liked") or t["id"] in in_pl:
                self.keep(t["id"], None, quiet=True)
            else:
                drop.append(t["id"])
        if drop:
            if not startup:
                self.player.forget(set(drop))
            self.lib.remove_tracks(drop)
        used = {Path(t.get(k) or "").name for t in self.lib.all_tracks(discoveries=True) for k in ("path", "cover")}
        for f in self.folder.iterdir():
            if f.name not in used:
                try:
                    f.unlink()
                except OSError:
                    pass  # encore ouvert par le lecteur : supprimé au prochain lancement

    def shutdown(self):
        self.token += 1
        self.fetcher.cancel.set()
        self.fetcher.jobs.put(None)
        self.card.hide()
        self._cleanup()
