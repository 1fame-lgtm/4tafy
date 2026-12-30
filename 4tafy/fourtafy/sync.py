"""Synchro entre appareils (PC, Linux, iPhone) : mêmes playlists, titres likés et écoutes partout.

La fusion est dans sync_core.py. Ici : le service (quand synchroniser, réseau, sons à reprendre) et sa fenêtre.
Le site 4tafy ne garde qu'un bloc chiffré : le code, seul à pouvoir l'ouvrir, reste sur tes appareils.
Un fichier par profil d'écoute : PROFILE_DIR/sync.json (code, dernier état, correspondances).
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request
import uuid

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLayout, QLineEdit, QMessageBox, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import config, sync_core as core
from .online_share import ShareError, site

EVERY = 300            # secondes entre deux synchros quand rien ne change ici
QUIET = 12             # après un changement ici, attendre qu'on ait fini
AUTO_MAX = 30          # sons repris tout seuls ; au-delà, on demande (bouton « Télécharger »)
TRIES = 2              # essais par son


def _call(method, url, token, body=None, rev=None):
    """→ (code HTTP, octets, révision)"""
    h = {"User-Agent": f"4tafy/{config.VERSION}", "Authorization": f"Bearer {token}"}
    if rev is not None:
        h["X-Rev"] = str(rev)
    if body is not None:
        h["Content-Type"] = "application/octet-stream"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, method=method, headers=h), timeout=40) as r:
            return r.status, r.read(), int(r.headers.get("X-Rev") or 0)
    except urllib.error.HTTPError as e:
        if e.code in (409, 410) or e.code == 404 and e.headers.get("X-Sync"):
            return e.code, b"", 0              # un 404 sans X-Sync ne vient pas de la synchro : simple erreur, on réessaie
        raise ShareError(f"Le site a répondu une erreur (HTTP {e.code}).") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ShareError("Pas de connexion : la synchro reprendra toute seule.") from None


class SyncService(QObject):
    changed = Signal()                     # état affiché (fenêtre, réglages)
    _got = Signal(object)                  # réponse du thread réseau

    def __init__(self, main):
        super().__init__(main)
        self.m = main
        self.file = config.PROFILE_DIR / "sync.json"
        self.busy, self.error, self.missing = False, "", []
        try:
            self.d = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.d = {}
        self._seen = main.lib.rev
        self._seen_at = self._last = 0.0
        self._wait = 0.0
        self._got.connect(self._next)
        self.timer = QTimer(self, interval=4000, timeout=self._tick)
        if self.on:
            self.timer.start()
            QTimer.singleShot(5000, self.now)

    # ---------------------------------------------------------------- réglages
    @property
    def code(self):
        return self.d.get("code", "")

    @property
    def on(self):
        return bool(self.code)

    @property
    def auto(self):
        return self.d.get("auto", True)

    def set_auto(self, v):
        self.d["auto"] = bool(v)
        self._save()
        if v:
            self.fetch_missing(AUTO_MAX)

    def _save(self):
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.d, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.file)

    def start(self, code):
        self.d = {"code": code, "auto": self.auto, "state": core.new_state(uuid.uuid4().hex[:8])}
        self._save()
        self.error, self.missing = "", []
        self.timer.start()
        self.now()

    def stop(self, everywhere=False):
        """Coupe la synchro ici ; `everywhere` efface aussi le bloc du serveur. La bibliothèque ne change pas."""
        code, self.d = self.code, {"auto": self.auto}
        self._save()
        self.timer.stop()
        self.missing, self.error = [], ""
        if everywhere and code:
            def job():
                try:
                    k = core.Keys(code)
                    _call("DELETE", f"{site()}/api/sync/{k.room}", k.token)
                except ShareError:
                    pass                       # sans connexion : le serveur l'effacera après 6 mois sans visite
            threading.Thread(target=job, daemon=True).start()
        self.changed.emit()

    # ---------------------------------------------------------------- quand
    def _tick(self):
        t, rev = time.monotonic(), self.m.lib.rev
        if rev != self._seen:
            self._seen, self._seen_at = rev, t
            return
        if self.busy or t < self._wait:
            return
        if self._seen_at and t - self._seen_at >= QUIET or t - self._last >= EVERY:
            self.now()

    def now(self):
        if not self.on or self.busy:
            return
        self.busy = True
        self._seen_at = 0.0
        self._last = time.monotonic()
        self.changed.emit()
        self._net("GET", None, 0)

    def _net(self, method, body, round_):
        code, st = self.code, self.d["state"]
        rev = st["rev"]

        def job():
            try:
                k = core.Keys(code)
                status, data, new = _call(method, f"{site()}/api/sync/{k.room}", k.token,
                                          None if body is None else k.seal(body), rev)
                doc = k.open(data) if status == 200 and method == "GET" else None
                out = (code, method, round_, status, doc, new, "")
            except (ShareError, ValueError) as e:
                out = (code, method, round_, 0, None, 0, str(e))
            except Exception as e:                      # noqa: BLE001 - toujours rendre la main à l'interface
                out = (code, method, round_, 0, None, 0, f"Synchro impossible : {e}")
            try:
                self._got.emit(out)
            except RuntimeError:
                pass                                    # 4tafy vient de se fermer
        threading.Thread(target=job, daemon=True).start()

    # ---------------------------------------------------------------- déroulement (thread de l'interface)
    def _next(self, r):
        code, method, round_, status, doc, new, error = r
        if code != self.code:                           # synchro coupée ou changée entre-temps
            self.busy = False
            return
        if error:
            return self._end(error)
        st = self.d["state"]
        if method == "PUT" and status != 410:
            if status == 200:
                st["rev"], st["base"] = new, st["doc"]
                return self._end("")
            if round_ >= 4:
                return self._end("Un autre appareil synchronise en même temps, nouvel essai bientôt.")
            st["rev"] = -1                              # quelqu'un est passé avant : relire puis refusionner
            return self._net("GET", None, round_ + 1)
        if status == 410:                               # arrêtée « partout » depuis un autre appareil
            self.busy = False
            self.stop()
            return self.m.toast("Synchro arrêtée depuis un autre appareil")
        if status == 404:
            doc, st["rev"] = st["doc"], 0              # jamais créée, ou effacée après 6 mois : (re)créer avec ce qu'on a
        elif status == 204:
            doc = st["doc"]                             # rien de neuf ailleurs
        else:
            st["rev"] = new
        try:
            merged = self._merge(st, doc)
        except Exception as e:                          # noqa: BLE001
            import traceback
            traceback.print_exc()
            return self._end(f"Synchro impossible : {e}")
        if merged != doc or status == 404:
            self._save()
            return self._net("PUT", merged, round_)
        st["base"] = merged
        self._end("")

    def _end(self, error):
        self.busy, self.error = False, error
        if error:
            self._wait = time.monotonic() + 60
        else:
            self.d["at"] = time.time()
            self._wait = 0.0
        self._save()
        self.changed.emit()
        if not error and self.auto and len(self.missing) <= AUTO_MAX:
            self.fetch_missing(AUTO_MAX)

    def _merge(self, st, remote):
        lib = self.m.lib
        with lib.lock:
            tracks = lib.all_tracks()
            base = st["base"]
            ours = core.collect(st, remote, tracks, lib.playlists, int(time.time() * 1000))
            merged = core.merge(ours, remote, base)
            todo = core.plan(st, merged, tracks, lib.playlists)
            for tid, fields in todo["tracks"].items():
                lib.tracks[tid].update(fields)
            for p in todo["playlists"]:
                pl = lib.get_playlist(p["id"]) if p["id"] else None
                if pl is None:
                    pl = {"id": p["doc"] if not lib.get_playlist(p["doc"]) else uuid.uuid4().hex[:12], "cover": "",
                          "created": time.time()}
                    lib.playlists.append(pl)
                    st["pls"][p["doc"]] = pl["id"]
                pl.update(name=p["name"], description=p["description"], tracks=p["tracks"])
            if todo["delete"]:
                lib.playlists = [p for p in lib.playlists if p["id"] not in todo["delete"]]
            self.missing = todo["missing"]
            if todo["tracks"] or todo["playlists"] or todo["delete"]:
                lib.save()
                self.m.schedule_refresh()
                self.m.sync_player_buttons()
            self._seen, self._seen_at = lib.rev, 0.0    # ces changements-là viennent d'ici
        return merged

    # ---------------------------------------------------------------- sons à reprendre
    def fetch_list(self):
        tried = self.d.get("state", {}).get("tried", {})
        return [(k, r) for k, r in self.missing if core.fetchable(k, r) and tried.get(k, 0) < TRIES]

    def fetch_missing(self, limit=None):
        """Sons présents sur un autre appareil : repris de leur source, un par un, par l'import habituel."""
        if not self.on or self.m.worker.total > self.m.worker.done:
            return 0
        todo = self.fetch_list()[:limit]
        tried = self.d["state"]["tried"]
        for k, r in todo:
            tried[k] = tried.get(k, 0) + 1
            title, artist, album = r["m"]
            item = {"key": k, "title": title, "artist": artist, "album": album, "duration": r["d"], "cover": ""}
            if k.startswith("Youtube:"):
                item.update(kind="youtube", url=f"https://www.youtube.com/watch?v={k[8:]}")
            self.m.worker.add_search(item)
        if todo:
            self._save()
            self.changed.emit()
        return len(todo)

    def summary(self):
        """Ligne d'état, dans la fenêtre et les réglages."""
        from .i18n import tr
        if not self.on:
            return tr("Désactivée")
        if self.busy:
            return tr("Synchronisation…")
        if self.error:
            return tr(self.error)
        at = self.d.get("at")
        if not at:
            return tr("Prête")
        mn = int((time.time() - at) / 60)
        return tr("À jour, à l'instant") if mn < 1 else tr(f"À jour, il y a {mn} min") if mn < 60 else \
            tr(f"À jour, il y a {mn // 60} h")


class SyncDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        from .phone_sync import QrView
        from .settings_page import Switch
        self.m, self.s = main, main.sync
        self.setWindowTitle("Synchroniser mes appareils")
        self.setMinimumWidth(620)
        root = QVBoxLayout(self)
        root.setSizeConstraint(QLayout.SetMinimumSize)
        root.setContentsMargins(26, 24, 26, 20)
        root.setSpacing(12)

        def label(text, name="sub"):
            w = QLabel(text)
            w.setObjectName(name)
            w.setWordWrap(True)
            return w

        def button(text, fn, name="dlg"):
            b = QPushButton(text)
            b.setObjectName(name)
            b.setCursor(Qt.PointingHandCursor)
            b.setAutoDefault(False)
            b.clicked.connect(lambda: fn())
            return b
        root.addWidget(label("Synchroniser mes appareils", "h2"))
        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)

        # ---- pas encore de synchro
        off = QWidget()
        v = QVBoxLayout(off)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        v.addWidget(label("Tes playlists, tes titres likés et tes écoutes deviennent les mêmes sur ton PC, ton Linux et "
                          "ton iPhone. Tout est chiffré ici avant de partir : le site 4tafy ne peut rien lire."))
        v.addSpacing(6)
        v.addWidget(label("Premier appareil", "rowtitle"))
        v.addWidget(button("Créer ma synchro", self._create, "accent"), 0, Qt.AlignLeft)
        v.addSpacing(14)
        v.addWidget(label("J'ai déjà une synchro sur un autre appareil", "rowtitle"))
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Code affiché sur l'autre appareil")
        self.input.returnPressed.connect(self._join)
        row.addWidget(self.input, 1)
        row.addWidget(button("Relier", self._join))
        v.addLayout(row)
        self.bad = label("", "small")
        v.addWidget(self.bad)
        v.addStretch()
        self.pages.addWidget(off)

        # ---- synchro active
        on = QWidget()
        h = QHBoxLayout(on)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(26)
        self.qr = QrView(196)
        h.addWidget(self.qr, 0, Qt.AlignTop)
        v = QVBoxLayout()
        v.setSpacing(8)
        v.addWidget(label("Ajouter un appareil", "rowtitle"))
        v.addWidget(label("iPhone : scanne le QR code avec l'appareil photo. PC ou Linux : ouvre cette fenêtre dans son "
                          "4tafy et tape le code."))
        self.codelbl = QLabel()
        self.codelbl.setObjectName("rowtitle")
        self.codelbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        cr = QHBoxLayout()
        cr.addWidget(self.codelbl)
        cr.addStretch()
        cr.addWidget(button("Copier", self._copy))
        v.addLayout(cr)
        v.addWidget(label("Garde ce code pour toi : il donne accès à tes playlists.", "small"))
        v.addSpacing(8)
        self.status = label("")
        self.now_btn = button("Synchroniser", self.s.now)
        sr = QHBoxLayout()
        sr.addWidget(self.status, 1)
        sr.addWidget(self.now_btn)
        v.addLayout(sr)
        self.auto = Switch(lambda: main.settings.colors)
        self.auto.setChecked(self.s.auto)
        self.auto.toggled.connect(self.s.set_auto)
        ar = QHBoxLayout()
        ar.addWidget(label("Télécharger ici les sons ajoutés ailleurs"), 1)
        ar.addWidget(self.auto)
        v.addLayout(ar)
        self.miss = label("", "small")
        self.miss_btn = button("Télécharger", self._fetch)
        mr = QHBoxLayout()
        mr.addWidget(self.miss, 1)
        mr.addWidget(self.miss_btn)
        v.addLayout(mr)
        v.addStretch()
        h.addLayout(v, 1)
        self.pages.addWidget(on)

        foot = QHBoxLayout()
        self.stop_btn = button("Arrêter la synchro…", self._stop)
        foot.addWidget(self.stop_btn)
        foot.addStretch()
        foot.addWidget(button("Terminé", self.accept))
        root.addLayout(foot)
        self.s.changed.connect(self.refresh)
        self._t = QTimer(self, interval=20000, timeout=self.refresh)
        self._t.start()
        self.refresh()
        self.resize(660, 440)

    def refresh(self):
        s = self.s
        self.pages.setCurrentIndex(1 if s.on else 0)
        self.stop_btn.setVisible(s.on)
        if not s.on:
            return
        self.qr.set_text(core.link(s.code))
        self.codelbl.setText(core.show_code(s.code))
        self.status.setText(s.summary())
        self.now_btn.setEnabled(not s.busy)
        get, all_ = len(s.fetch_list()), len(s.missing)
        parts = []
        if get:
            parts.append(f"{get} son(s) à télécharger ici.")
        if all_ - get:
            parts.append(f"{all_ - get} son(s) seulement sur un autre appareil (fichiers perso ou introuvables).")
        from .i18n import tr
        self.miss.setText(" ".join(tr(x) for x in parts))
        self.miss.setVisible(bool(parts))
        self.miss_btn.setVisible(bool(get))

    def _create(self):
        self.s.start(core.new_code())
        self.refresh()

    def _join(self):
        code = core.parse_code(self.input.text())
        if not code:
            self.bad.setText("Ce code n'est pas bon : il fait 20 lettres et chiffres, par exemple 4T2K-…")
            return
        self.bad.setText("")
        self.s.start(code)
        self.refresh()

    def _copy(self):
        QGuiApplication.clipboard().setText(core.show_code(self.s.code))
        self.m.toast("Code copié")

    def _fetch(self):
        n = self.s.fetch_missing()
        self.m.toast(f"{n} son(s) en téléchargement" if n else "Un import est déjà en cours, réessaie après.")

    def _stop(self):
        box = QMessageBox(self)
        box.setWindowTitle("Arrêter la synchro")
        box.setText("Tes playlists et tes sons restent sur chaque appareil, ils ne se mettront simplement plus à jour "
                    "entre eux.")
        here = box.addButton("Seulement ici", QMessageBox.AcceptRole)
        every = box.addButton("Partout", QMessageBox.DestructiveRole)
        box.addButton("Annuler", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() in (here, every):
            self.s.stop(everywhere=box.clickedButton() is every)
            self.refresh()
