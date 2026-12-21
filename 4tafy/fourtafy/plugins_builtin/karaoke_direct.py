"""Plugin intégré 4tafy : MODE KARAOKÉ EN DIRECT — retire la voix du chanteur pendant l'écoute, sur n'importe
quel son, sans créer de fichier. À combiner avec le plugin Paroles pour chanter par-dessus."""
import numpy as np
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from scipy import signal

from fourtafy.plugins_builtin._live import StreamFilter, live_panel_module

PLUGIN = {
    "id": "karaoke_direct",
    "name": "Mode karaoké en direct",
    "type": "panel",
    "category": "direct",
    "version": "1.0",
    "author": "4tafy",
    "description": "Enlève la voix principale pendant que tu écoutes (graves et batterie conservés), avec un "
                   "réglage de voix guide et de tonalité. Parfait avec le plugin Paroles.",
}

from fourtafy.live_tap import SR   # fréquence de la chaîne en direct (48 kHz)


class KaraokePanel(QWidget):
    def __init__(self, api):
        super().__init__()
        from fourtafy.live_tap import TrackShadow
        from fourtafy.studio_live import Limiter
        self.api = api
        self.shadow = TrackShadow(api.player, "karaoke_direct", self)
        self.limiter = Limiter()
        self._band = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        top = QHBoxLayout()
        self.enabled = QCheckBox("Activer le karaoké (enlever la voix)")
        self.enabled.toggled.connect(self._toggle)
        top.addWidget(self.enabled)
        top.addStretch()
        lay.addLayout(top)
        self.amount = api.ParamSlider("Suppression de la voix", 0, 100, 1, lambda v: f"{v:.0f} %")
        self.amount.set_value(api.load("amount", 100))
        self.amount.changed.connect(lambda v: api.save("amount", v))
        self.guide = api.ParamSlider("Voix guide (on l'entend un peu)", 0, 50, 1, lambda v: f"{v:.0f} %")
        self.guide.set_value(api.load("guide", 0))
        self.guide.changed.connect(lambda v: api.save("guide", v))
        self.low = api.ParamSlider("Garder les graves sous", 80, 400, 10, lambda v: f"{v:.0f} Hz")
        self.low.set_value(api.load("low", 180))
        self.low.changed.connect(self._bands)
        for w in (self.amount, self.guide, self.low):
            lay.addWidget(w)
        note = QLabel("Marche le mieux sur les sons où la voix est au centre (la grande majorité des morceaux "
                      "pop, rap, rock). Les réverbes larges de la voix peuvent rester légèrement audibles.")
        note.setObjectName("small")
        note.setWordWrap(True)
        lay.addWidget(note)
        self._bands()
        if api.load("enabled", False):
            self.enabled.setChecked(True)

    def _bands(self, *_):
        self.api.save("low", self.low.value())
        self._lp = StreamFilter(signal.butter(4, self.low.value(), fs=SR, output="sos"), channels=1)
        self._hp = StreamFilter(signal.butter(4, 9000, "high", fs=SR, output="sos"), channels=1)

    def _process(self, x):
        mid = (x[:, 0] + x[:, 1]) * 0.5
        side = (x[:, 0] - x[:, 1]) * 0.5
        # sans voix : la différence gauche − droite (exacte, la voix au centre s'annule), à laquelle on rajoute
        # les graves et l'air du centre (basse, grosse caisse, cymbales) qui ne contiennent presque pas de voix
        keep = self._lp.process(mid) + 0.6 * self._hp.process(mid)
        novoice = np.stack([side + keep, -side + keep], axis=1)
        k = self.amount.value() / 100 * (1 - self.guide.value() / 100)
        y = (1 - k) * x + k * novoice * 1.25
        return self.limiter.process(y.astype(np.float32))

    def _toggle(self, on):
        self.api.save("enabled", on)
        if on:
            self.shadow.start()
            self.shadow.start_output(self._process)
        else:
            self.shadow.stop()

    def shutdown(self):
        self.shadow.stop()


panel, stop = live_panel_module(KaraokePanel)
