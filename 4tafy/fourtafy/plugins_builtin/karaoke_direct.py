"""Plugin intégré 4tafy : KARAOKÉ EN DIRECT — retire la voix du chanteur pendant l'écoute, sur n'importe quel son, sans
créer de fichier, et change la tonalité pour chanter dans la sienne.

Même méthode que le séparateur (voir studio_dsp.voice_mask) : on retire ce qui est au centre du mixage ET tenu. La
batterie, la basse et la stéréo du morceau restent. C'est un effet de la chaîne en direct, avant la scène et
l'égaliseur : tout se combine."""
import numpy as np
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QLabel, QVBoxLayout, QWidget
from scipy.ndimage import median_filter, uniform_filter1d

from fourtafy import live_tap
from fourtafy.live_tap import SR   # fréquence de la chaîne en direct (48 kHz)
from fourtafy.plugins_builtin._live import live_panel_module
from fourtafy.studio_dsp import voice_mask

PLUGIN = {
    "id": "karaoke_direct",
    "name": "Karaoké en direct",
    "type": "panel",
    "category": "direct",
    "version": "2.0",
    "author": "4tafy",
    "description": "Enlève la voix pendant que tu écoutes, sans toucher à la batterie ni à la basse. Tu peux garder un "
                   "peu de voix pour te guider et changer la tonalité. À utiliser avec la page Paroles.",
}
N, HOP = 4096, 1024
FADE = 0.15        # fondu marche / arrêt (s)


class VoiceRemover:
    """Retire la voix d'un flux de blocs de taille quelconque. Retard : N échantillons (85 ms)."""

    def __init__(self, amount):
        self.win = np.sqrt(0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N) / N)).astype(np.float32)[:, None]
        self.f = np.arange(N // 2 + 1) * SR / N
        self.top = int(np.searchsorted(self.f, 11000))
        self.x = np.zeros((N, 2), np.float32)
        self.ola = np.zeros((N, 2), np.float32)
        self.fin = np.zeros((0, 2), np.float32)
        self.fout = np.zeros((HOP, 2), np.float32)
        self.past = np.zeros((7, self.top), np.float32)
        self.pm = np.zeros(self.top)
        self.ps = np.zeros(self.top)
        self.k = 0
        self.amount = amount

    def run(self, x, amount, low):
        self.fin = np.concatenate([self.fin, x])
        outs = [self.fout]
        while len(self.fin) >= HOP:
            blk, self.fin = self.fin[:HOP], self.fin[HOP:]
            outs.append(self._hop(blk, amount, low))
        buf = np.concatenate(outs)
        self.fout = buf[len(x):]
        return buf[:len(x)]

    def _hop(self, blk, amount, low):
        self.x = np.concatenate([self.x[HOP:], blk])
        Z = np.fft.rfft(self.x * self.win, axis=0)
        t = self.top
        mid = (Z[:t, 0] + Z[:t, 1]) / 2
        pm = uniform_filter1d(np.abs(mid) ** 2, 3)
        ps = uniform_filter1d(np.abs(Z[:t, 0] - Z[:t, 1]) ** 2 / 4, 3)
        self.pm = 0.5 * self.pm + 0.5 * np.maximum(pm, 0)
        self.ps = 0.5 * self.ps + 0.5 * np.maximum(ps, 0)
        mag = np.sqrt(self.pm)
        self.past[self.k % 7] = mag
        self.k += 1
        held = np.median(self.past, axis=0)
        hits = median_filter(mag, size=25)
        mask = uniform_filter1d(voice_mask(self.f[:t], self.pm, self.ps, held, hits, 1.0, low), 3)
        self.amount += 0.5 * (amount - self.amount)
        voice = mask * mid * self.amount
        Z[:t, 0] -= voice
        Z[:t, 1] -= voice
        self.ola += np.fft.irfft(Z, n=N, axis=0).astype(np.float32) * self.win
        out = self.ola[:HOP] / 2.0
        self.ola = np.concatenate([self.ola[HOP:], np.zeros((HOP, 2), np.float32)])
        return out


class KaraokePanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self._chains = {}        # sortie en direct → [VoiceRemover, dosage du fondu]
        self.on = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(10)
        self.enabled = QCheckBox("Enlever la voix")
        self.enabled.toggled.connect(self._toggle)
        lay.addWidget(self.enabled)
        self.guide = api.ParamSlider("Voix gardée pour te guider", 0, 60, 1, lambda v: f"{v:.0f} %")
        self.guide.default = 0
        self.guide.set_value(api.load("guide", 0))
        self.key = api.ParamSlider("Tonalité", -6, 6, 1,
                                   lambda v: "d'origine" if abs(v) < 0.5 else f"{v:+.0f} demi-ton{'s' if abs(v) > 1 else ''}",
                                   tip="Baisse ou monte la musique pour chanter dans ta voix (le tempo ne change pas)")
        self.key.default = 0
        self.key.set_value(api.load("key", 0))
        self.low = api.ParamSlider("Garder les graves sous", 80, 400, 10, lambda v: f"{v:.0f} Hz")
        self.low.default = 130
        self.low.set_value(api.load("low2", 130))
        self.guide.changed.connect(lambda v: (api.save("guide", v), self._read()))
        self.key.changed.connect(lambda v: (api.save("key", int(round(v))), self._read()))
        self.low.changed.connect(lambda v: (api.save("low2", v), self._read()))
        for w in (self.guide, self.key, self.low):
            lay.addWidget(w)
        note = QLabel("Marche le mieux quand la voix est au centre du morceau, ce qui est presque toujours le cas. "
                      "L'écho de la voix peut rester un peu.")
        note.setObjectName("small")
        note.setWordWrap(True)
        lay.addWidget(note)
        self._read()
        live_tap.add_effect(self, -1)       # avant la scène (0) et l'égaliseur (1)
        if api.load("enabled", False):
            self.enabled.setChecked(True)

    def _read(self):
        """Copie les réglages : le fil audio ne lit jamais les curseurs lui-même."""
        self._amount = 1 - self.guide.value() / 100
        self._low = float(self.low.value())
        live_tap.pitch = float(int(round(self.key.value()))) if self.on else 0.0

    def _toggle(self, on):
        self.on = bool(on)
        self.api.save("enabled", self.on)
        self._read()
        live_tap.route(self.api.player)
        if not on:                          # une fois le fondu fini, le son est rendu au lecteur
            QTimer.singleShot(600, self._rest)

    def _rest(self):
        if not self.on:
            self._chains.clear()
            live_tap.route(self.api.player)

    # ------------------------------------------------------------------ son (fil audio)
    def active(self):
        return self.on or any(c[1] > 0 for c in list(self._chains.values()))

    def process(self, shadow, x):
        c = self._chains.get(id(shadow))
        if c is None:
            c = self._chains[id(shadow)] = [VoiceRemover(self._amount), 0.0]
        y = c[0].run(x, self._amount, self._low)
        goal = 1.0 if self.on else 0.0
        if c[1] == goal == 1.0:
            return y
        step = len(x) / (FADE * SR)
        new = min(1.0, c[1] + step) if goal > c[1] else max(0.0, c[1] - step)
        r = np.linspace(c[1], new, len(x), dtype=np.float32)[:, None]
        c[1] = new
        if new <= 0 and not self.on:
            self._chains.pop(id(shadow), None)
        return y * r + x * (1 - r)

    def shutdown(self):
        self.on = False
        live_tap.remove_effect(self)
        live_tap.pitch = 0.0
        live_tap.route()


panel, stop = live_panel_module(KaraokePanel)
