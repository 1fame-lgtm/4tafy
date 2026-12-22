"""Plugin intégré 4tafy : MODE DJ — enchaîne les titres en fondu, comme un DJ.

Tout se passe dans la chaîne du son de 4tafy (live_tap) : le mélange passe donc aussi dans l'égaliseur, le mode scène
et le karaoké. Avant la 1.36, un 2e lecteur jouait par-dessus, et le fondu s'arrêtait dès qu'un effet était allumé."""
from PySide6.QtWidgets import QCheckBox, QLabel, QVBoxLayout, QWidget

from fourtafy import live_tap
from fourtafy.plugins_builtin._live import live_panel_module

PLUGIN = {
    "id": "crossfade",
    "name": "Mode DJ",
    "type": "panel",
    "version": "2.0",
    "author": "4tafy",
    "description": "Enchaîne les titres en fondu, sans blanc entre deux sons. Les basses passent d'un titre à l'autre "
                   "au milieu du fondu, comme le fait un DJ.",
}


class CrossfadePanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(10)
        self.enabled = QCheckBox("Enchaîner les titres en fondu")
        self.enabled.setChecked(api.load("enabled", False))
        self.enabled.toggled.connect(lambda v: (api.save("enabled", v), self._apply()))
        lay.addWidget(self.enabled)
        self.length = api.ParamSlider("Durée du fondu", 1, 12, 0.5, lambda v: f"{v:.1f} s")
        self.length.default = 6.0
        self.length.set_value(api.load("length", 6.0))
        self.length.changed.connect(lambda v: (api.save("length", v), self._apply()))
        lay.addWidget(self.length)
        self.trim = QCheckBox("Sauter les blancs à la fin et au début des titres")
        self.trim.setChecked(api.load("trim", True))
        self.trim.toggled.connect(lambda v: (api.save("trim", v), self._apply()))
        lay.addWidget(self.trim)
        note = QLabel("Marche avec les playlists, la file d'attente et « Répéter tout », même avec l'égaliseur ou le mode "
                      "scène. Si tu répètes un seul titre, il n'y a pas de fondu.")
        note.setObjectName("small")
        note.setWordWrap(True)
        lay.addWidget(note)
        self._apply()

    def _apply(self):
        live_tap.crossfade = float(self.length.value()) if self.enabled.isChecked() else 0.0
        live_tap.trim_gaps = self.trim.isChecked()
        live_tap.route(self.api.player)

    def shutdown(self):
        live_tap.crossfade = 0.0
        live_tap.route()


panel, stop = live_panel_module(CrossfadePanel)
