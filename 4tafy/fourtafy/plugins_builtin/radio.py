"""Plugin intégré 4tafy : RADIO AUTO — quand la file d'attente se termine, ajoute des sons proches
de celui qui joue (même artiste, mêmes playlists, tempo et tonalité compatibles si analysés)."""
import collections
import os
import random

from PySide6.QtWidgets import QCheckBox, QLabel, QVBoxLayout, QWidget

PLUGIN = {
    "id": "radio",
    "name": "Radio auto",
    "type": "panel",
    "version": "1.0",
    "author": "4tafy",
    "description": "La musique ne s'arrête jamais : à la fin de la file d'attente, ajoute des sons proches de celui "
                   "qui joue (même artiste, mêmes playlists, tempo / tonalité compatibles).",
}

_panel = None


def panel(api):
    global _panel
    _panel = RadioPanel(api)
    return _panel


def camelot_ok(a, b):
    if not a or not b:
        return False
    na, la, nb, lb = int(a[:-1]), a[-1], int(b[:-1]), b[-1]
    return (la == lb and min((na - nb) % 12, (nb - na) % 12) <= 1) or (na == nb)


class RadioPanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.history = collections.deque(maxlen=40)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(8)
        self.enabled = QCheckBox("Continuer la musique après la fin de la file")
        self.enabled.setChecked(api.load("enabled", False))
        self.enabled.toggled.connect(lambda v: (api.save("enabled", v), self._check()))
        lay.addWidget(self.enabled)
        self.opts = {}
        for key, label, default in (("artist", "Privilégier le même artiste", True),
                                    ("playlists", "Privilégier les sons des mêmes playlists", True),
                                    ("bpm", "Privilégier un tempo et une tonalité proches", True),
                                    ("liked", "Privilégier les titres likés", True),
                                    ("studio", "Inclure les versions créées avec les effets et le Studio", False)):
            cb = QCheckBox(label)
            cb.setChecked(api.load(key, default))
            cb.toggled.connect(lambda v, k=key: api.save(k, v))
            if key == "bpm":
                cb.setToolTip("Marche avec les sons analysés par le « Détecteur de tonalité »")
            self.opts[key] = cb
            lay.addWidget(cb)
        self.count = api.ParamSlider("Sons ajoutés à chaque fois", 1, 15, 1, lambda v: f"{v:.0f}")
        self.count.default = 5
        self.count.set_value(api.load("count", 5))
        self.count.changed.connect(lambda v: api.save("count", int(v)))
        lay.addWidget(self.count)
        self.status = QLabel("")
        self.status.setObjectName("small")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        api.player.track_changed.connect(self._on_track)
        api.player.queue_changed.connect(self._check)

    def _on_track(self, t):
        if t:
            self.history.append(t["id"])
        self._check()

    def _check(self):
        p = self.api.player
        if not self.enabled.isChecked() or not p.current or p.upcoming() or p.repeat:   # « répéter » : rien à ajouter
            return
        picks = self.suggest(p.current, int(self.count.value()))
        if picks:
            p.enqueue([t["id"] for t in picks])
            self.status.setText("Radio : ajouté " + ", ".join(f"« {t['title'][:28]} »" for t in picks[:3])
                                + (" …" if len(picks) > 3 else ""))

    def suggest(self, cur, n):
        lib = self.api.lib
        recent = list(self.history)
        in_pl = {pid for pid in (pl["id"] for pl in lib.playlists if cur["id"] in pl["tracks"])}
        artist = (cur["artist"] or "").split(",")[0].strip().lower()
        scored = []
        for t in lib.all_tracks():
            if t["id"] == cur["id"] or not t.get("path") or not os.path.exists(t["path"]):
                continue
            if t["source"] == "studio" and not self.opts["studio"].isChecked():
                continue
            s = random.random() * 1.5
            if t["id"] in recent:            # déjà entendu : seulement s'il ne reste rien d'autre, le plus ancien d'abord
                s -= 100 + recent.index(t["id"])
            if self.opts["artist"].isChecked() and artist and artist in (t["artist"] or "").lower():
                s += 3
            if self.opts["playlists"].isChecked() and any(t["id"] in pl["tracks"] for pl in lib.playlists
                                                         if pl["id"] in in_pl):
                s += 2
            if self.opts["bpm"].isChecked():
                a, b = cur.get("bpm_est"), t.get("bpm_est")
                if a and b and min(a / b, b / a, abs(a / b - 2) + 1, abs(b / a - 2) + 1) > 0.94:
                    s += 1.5
                if camelot_ok(cur.get("camelot"), t.get("camelot")):
                    s += 1
            if self.opts["liked"].isChecked() and t.get("liked"):
                s += 1
            scored.append((s, t))
        scored.sort(key=lambda x: -x[0])
        out, names = [], {(cur["title"] or "").lower()}
        for _s, t in scored:                 # jamais deux fois le même titre d'affilée (autre version, doublon)
            name = (t["title"] or "").lower()
            if name not in names:
                names.add(name)
                out.append(t)
                if len(out) == n:
                    break
        return out
