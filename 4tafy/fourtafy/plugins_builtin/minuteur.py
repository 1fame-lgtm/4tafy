"""Plugin intégré 4tafy : MINUTEUR DE SOMMEIL — baisse le son en douceur puis met en pause
après le temps choisi (ou à la fin du titre en cours)."""
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget

PLUGIN = {
    "id": "minuteur",
    "name": "Minuteur de sommeil",
    "type": "panel",
    "version": "1.0",
    "author": "4tafy",
    "description": "Baisse le son progressivement puis met en pause après 15, 30, 60 minutes… ou à la fin du titre "
                   "en cours. Parfait pour s'endormir en musique.",
}

FADE = 30.0  # secondes de fondu avant la pause
_panel = None


def panel(api):
    global _panel
    _panel = SleepPanel(api)
    return _panel


def stop():
    if _panel is not None:
        _panel.cancel()


class SleepPanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.end_at = None
        self.end_of_track = False
        self.base = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(10)
        row = QHBoxLayout()
        for m in (15, 30, 45, 60, 90):
            b = QPushButton(f"{m} min")
            b.setObjectName("ghost")
            b.clicked.connect(lambda _=False, m=m: self.start(m))
            row.addWidget(b)
        row.addStretch()
        lay.addLayout(row)
        row = QHBoxLayout()
        self.custom = QSpinBox()
        self.custom.setRange(1, 600)
        self.custom.setValue(api.load("custom", 20))
        self.custom.setSuffix(" min")
        row.addWidget(self.custom)
        go = QPushButton("Lancer")
        go.setObjectName("accent")
        go.clicked.connect(lambda: (api.save("custom", self.custom.value()), self.start(self.custom.value())))
        row.addWidget(go)
        row.addStretch()
        lay.addLayout(row)
        row2 = QHBoxLayout()
        eot = QPushButton("À la fin du titre en cours")
        eot.setObjectName("ghost")
        eot.clicked.connect(self.start_end_of_track)
        row2.addWidget(eot)
        self.cancel_btn = QPushButton("Annuler le minuteur")
        self.cancel_btn.setObjectName("ghost")
        self.cancel_btn.clicked.connect(self.cancel)
        self.cancel_btn.setEnabled(False)
        row2.addWidget(self.cancel_btn)
        row2.addStretch()
        lay.addLayout(row2)
        self.fade = QCheckBox(f"Baisser le son en douceur pendant les {int(FADE)} dernières secondes")
        self.fade.setChecked(api.load("fade", True))
        self.fade.toggled.connect(lambda v: api.save("fade", v))
        lay.addWidget(self.fade)
        self.left = QLabel("Aucun minuteur en cours.")
        self.left.setObjectName("h2")
        lay.addWidget(self.left)
        self.timer = QTimer(self, interval=250, timeout=self._tick)

    def _volume_slider(self):
        return self.api.main.vol.value()

    def start(self, minutes):
        self.cancel(silent=True)
        self.end_at = time.time() + minutes * 60
        self.end_of_track = False
        self.base = self._volume_slider()
        self.timer.start()
        self.cancel_btn.setEnabled(True)
        self.api.toast(f"Minuteur : pause dans {minutes} min")

    def start_end_of_track(self):
        p = self.api.player
        if not p.current:
            return self.api.toast("Aucune musique en cours")
        remaining = max(1.0, (p.mp.duration() - p.mp.position()) / 1000)
        self.cancel(silent=True)
        self.end_of_track = True
        p.stop_after = self._ended          # le lecteur s'arrête tout seul à la fin du titre (jamais au suivant)
        self.end_at = time.time() + remaining
        self.base = self._volume_slider()
        self.timer.start()
        self.cancel_btn.setEnabled(True)
        self.api.toast("Minuteur : pause à la fin du titre en cours")

    def _tick(self):
        p = self.api.player
        if self.end_of_track:  # suit la vraie position (pause, déplacement dans le morceau)
            if not p.current:
                return self.cancel()
            left = max(0.0, (p.mp.duration() - p.mp.position()) / 1000 / (p.rate or 1.0))
            self.end_at = time.time() + left
        left = self.end_at - time.time()
        m, s = divmod(max(0, int(left)), 60)
        self.left.setText(f"Pause dans {m}:{s:02d}")
        if self.fade.isChecked() and left < FADE and self.base is not None:
            p.set_volume(self.base * max(0.0, left / FADE) ** 0.7)
        if left <= 0 and not self.end_of_track:
            if p.is_playing():
                p.toggle()
            self._ended()

    def _ended(self):
        self.timer.stop()
        QTimer.singleShot(400, lambda: self.cancel(silent=True))   # le volume revient une fois le son éteint
        self.left.setText("Bonne nuit. La lecture est en pause.")

    def cancel(self, silent=False):
        self.timer.stop()
        self.api.player.stop_after = None
        if self.base is not None:
            self.api.player.set_volume(self.base)  # on rend le volume d'avant
        self.base = None
        self.end_at = None
        self.cancel_btn.setEnabled(False)
        if not silent:
            self.left.setText("Minuteur annulé.")
