"""Outils partagés des plugins « en direct » (fichier ignoré par la découverte des plugins : commence par _)."""
import numpy as np
from scipy import signal


class StreamConv:
    """Convolution en flux pour des blocs de taille variable (recouvrement-addition)."""

    def __init__(self, ir):
        self.ir = ir.astype(np.float32)
        self.tail = np.zeros((len(ir) - 1, 2), np.float32)

    def process(self, x):
        n = len(x)
        y = signal.oaconvolve(x, self.ir, axes=0).astype(np.float32)
        y[: len(self.tail)] += self.tail
        self.tail = y[n:].copy()
        return y[:n]


class StreamFilter:
    """Filtre IIR (sos) appliqué en flux, état conservé entre les blocs."""

    def __init__(self, sos, channels=2):
        self.sos = sos
        self.zi = np.zeros((len(sos), 2) + ((channels,) if channels > 1 else ()))

    def process(self, x):
        y, self.zi = signal.sosfilt(self.sos, x, axis=0, zi=self.zi)
        return y.astype(np.float32)


def live_panel_module(cls):
    """Fabrique les fonctions panel(api)/stop() d'un plugin dont le panneau a une méthode shutdown()."""
    holder = {}

    def panel(api):
        holder["w"] = cls(api)
        return holder["w"]

    def stop():
        w = holder.pop("w", None)
        if w is not None:
            w.shutdown()

    return panel, stop
