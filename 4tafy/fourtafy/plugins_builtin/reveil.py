"""Plugin intégré 4tafy : RÉVEIL MUSICAL — lance une playlist à l'heure choisie, avec un volume qui monte en douceur."""
import datetime
import sys

from PySide6.QtCore import QTime, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QTimeEdit,
                               QVBoxLayout, QWidget)

from fourtafy.plugins_builtin._live import live_panel_module

PLUGIN = {
    "id": "reveil",
    "name": "Réveil musical",
    "type": "panel",
    "category": "direct",
    "version": "1.0",
    "author": "4tafy",
    "description": "Te réveille avec la playlist de ton choix à l'heure voulue, certains jours seulement, avec un "
                   "volume qui monte progressivement.",
}

DAYS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]


class AlarmPanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.main = api.main
        self._seen = datetime.datetime.now()      # dernier contrôle de l'heure
        self._set = None                          # dernier volume posé pendant la montée
        self._ramp = QTimer(self, interval=1000, timeout=self._ramp_step)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        top = QHBoxLayout()
        self.enabled = QCheckBox("Activer le réveil")
        self.enabled.setChecked(api.load("enabled", False))
        self.enabled.toggled.connect(lambda v: (api.save("enabled", v), self._awake(v), self._status()))
        top.addWidget(self.enabled)
        top.addStretch()
        top.addWidget(QLabel("Heure"))
        self.time = QTimeEdit(QTime.fromString(api.load("time", "07:30"), "HH:mm"))
        self.time.setDisplayFormat("HH:mm")
        self.time.timeChanged.connect(lambda t: (api.save("time", t.toString("HH:mm")), self._status()))
        top.addWidget(self.time)
        lay.addLayout(top)
        days = QHBoxLayout()
        days.addWidget(QLabel("Jours"))
        saved = api.load("days", [True] * 5 + [False] * 2)
        self.days = []
        for i, d in enumerate(DAYS):
            cb = QCheckBox(d)
            cb.setChecked(saved[i])
            cb.toggled.connect(self._save_days)
            self.days.append(cb)
            days.addWidget(cb)
        days.addStretch()
        lay.addLayout(days)
        g = QGridLayout()
        g.addWidget(QLabel("Playlist"), 0, 0)
        self.pl = QComboBox()
        self.pl.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.pl.setMinimumContentsLength(24)
        self.pl.activated.connect(lambda _i: api.save("playlist", self.pl.currentData()))
        g.addWidget(self.pl, 0, 1)
        self.shuffle = QCheckBox("Ordre aléatoire")
        self.shuffle.setChecked(api.load("shuffle", True))
        self.shuffle.toggled.connect(lambda v: api.save("shuffle", v))
        g.addWidget(self.shuffle, 0, 2)
        lay.addLayout(g)
        self.vol = api.ParamSlider("Volume final", 5, 100, 1, lambda v: f"{v:.0f} %")
        self.vol.set_value(api.load("vol", 60))
        self.vol.changed.connect(lambda v: api.save("vol", v))
        self.ramp = api.ParamSlider("Montée du volume", 0, 10, 0.5, lambda v: f"{v:.1f} min" if v else "immédiat")
        self.ramp.set_value(api.load("ramp", 3))
        self.ramp.changed.connect(lambda v: api.save("ramp", v))
        lay.addWidget(self.vol)
        lay.addWidget(self.ramp)
        row = QHBoxLayout()
        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("small")
        self.status_lbl.setWordWrap(True)
        row.addWidget(self.status_lbl, 1)
        test = QPushButton("Tester maintenant")
        test.setObjectName("ghost")
        test.clicked.connect(self.ring)
        row.addWidget(test)
        lay.addLayout(row)
        self._fill()
        self._status()
        self._awake(self.enabled.isChecked())
        self._check_timer = QTimer(self, interval=5000, timeout=self._check)
        self._check_timer.start()

    def showEvent(self, e):
        super().showEvent(e)
        self._fill()

    def _fill(self):
        want = self.api.load("playlist", "__liked__")
        self.pl.clear()
        self.pl.addItem("Titres likés", "__liked__")
        self.pl.addItem("Toute la bibliothèque", "__all__")
        for p in self.api.lib.playlists:
            self.pl.addItem(p["name"], p["id"])
        self.pl.setCurrentIndex(max(0, self.pl.findData(want)))

    def _save_days(self):
        self.api.save("days", [cb.isChecked() for cb in self.days])
        self._status()

    @staticmethod
    def _awake(on):
        """Tant que le réveil est activé, Windows ne se met pas en veille tout seul (l'écran peut s'éteindre)."""
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x1 if on else 0))

    def _next_ring(self):
        now = datetime.datetime.now()
        t = self.time.time()
        for k in range(8):
            d = now + datetime.timedelta(days=k)
            at = d.replace(hour=t.hour(), minute=t.minute(), second=0, microsecond=0)
            if at > now and self.days[at.weekday()].isChecked():
                return at
        return None

    def _status(self):
        if not self.enabled.isChecked():
            return self.status_lbl.setText("Réveil désactivé.")
        at = self._next_ring()
        if not at:
            return self.status_lbl.setText("Coche au moins un jour.")
        jours = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
        self.status_lbl.setText(f"Prochain réveil : {jours[at.weekday()]} à {at:%H:%M}. "
                                "Laisse le PC allumé et 4tafy ouvert.")

    def _check(self):
        """Sonne si l'heure du réveil est passée depuis le dernier contrôle : même si le PC dormait à la minute
        exacte, il sonne à son réveil (jusqu'à 30 minutes après)."""
        now, since = datetime.datetime.now(), self._seen
        self._seen = now
        if not self.enabled.isChecked():
            return
        t = self.time.time()
        for day in {since.date(), now.date()}:
            at = datetime.datetime.combine(day, datetime.time(t.hour(), t.minute()))
            if since < at <= now and now - at < datetime.timedelta(minutes=30) and self.days[at.weekday()].isChecked():
                self.ring()
                self._status()
                return

    def _ids(self):
        lib, which = self.api.lib, self.pl.currentData()
        if which == "__liked__":
            ids = [t["id"] for t in lib.all_tracks() if t.get("liked")]
        elif which == "__all__":
            ids = [t["id"] for t in lib.all_tracks()]
        else:
            pl = next((p for p in lib.playlists if p["id"] == which), None)
            ids = list(pl["tracks"]) if pl else []
        return ids or [t["id"] for t in lib.all_tracks()]

    def ring(self):
        ids = self._ids()
        if not ids:
            return self.api.toast("Réveil : aucun son dans la bibliothèque")
        p, m = self.api.player, self.main
        p.set_muted(False)
        self._target = int(self.vol.value())
        steps = int(self.ramp.value() * 60)
        self._ramp.stop()
        self._set = 0 if steps else self._target
        m.vol.setValue(self._set)
        m.sync_player_buttons()
        (p.play_shuffled if self.shuffle.isChecked() else p.play_list)(ids)
        self._steps, self._k = steps, 0
        if steps:
            self._ramp.start()
        self.api.toast("Réveil !")

    def _ramp_step(self):
        v = self.main.vol
        if v.value() != self._set or not self.api.player.is_playing() and self._k > 3:
            return self._ramp.stop()         # tu as touché au volume ou mis en pause : on te laisse la main
        self._k += 1
        self._set = round(self._target * min(1, self._k / self._steps))
        v.setValue(self._set)
        if self._k >= self._steps:
            self._ramp.stop()

    def shutdown(self):
        self._ramp.stop()
        self._check_timer.stop()
        self._awake(False)


panel, stop = live_panel_module(AlarmPanel)
