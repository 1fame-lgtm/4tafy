"""Plugin intégré 4tafy : ANALYSE DE QUALITÉ — repère les faux fichiers « haute qualité » (un MP3 128 kbit/s
gonflé), les sons saturés et les volumes extrêmes."""
import threading

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QAbstractItemView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from fourtafy.plugins_builtin import _tools

PLUGIN = {
    "id": "analyse_qualite",
    "name": "Analyse de qualité",
    "type": "panel",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Analyse la vraie qualité de tes sons : débit réel (repère les faux 320 kbit/s), saturation, "
                   "volume perçu. Idéal pour savoir quels sons remplacer par une meilleure version.",
}


def panel(api):
    return QualityPanel(api)


def real_quality(audio, sr=44100):
    """Fréquence de coupure du spectre → débit réel approximatif (les encodeurs coupent les aigus selon le débit)."""
    mono = audio[sr * 20: sr * 80].mean(axis=1) if len(audio) > sr * 90 else audio.mean(axis=1)
    from scipy import signal
    f, pxx = signal.welch(mono, fs=sr, nperseg=8192)
    db = 10 * np.log10(pxx + 1e-20)
    ref = np.median(db[(f > 1000) & (f < 6000)])
    above = np.where((db > ref - 45) & (f > 8000))[0]
    cutoff = float(f[above[-1]]) if len(above) else 8000.0
    if cutoff < 11500:
        label = "≈ 64-96 kbit/s (faible)"
    elif cutoff < 15800:
        label = "≈ 128 kbit/s"
    elif cutoff < 17800:
        label = "≈ 160-192 kbit/s"
    elif cutoff < 19300:
        label = "≈ 256 kbit/s"
    else:
        label = "≈ 320 kbit/s ou sans perte"
    return cutoff, label


def clipping(audio):
    """Nombre de passages saturés (au moins 3 échantillons de suite au maximum)."""
    hot = np.abs(audio).max(axis=1) > 0.999
    if not hot.any():
        return 0
    runs = np.diff(np.concatenate([[0], hot.astype(int), [0]]))
    starts, ends = np.where(runs == 1)[0], np.where(runs == -1)[0]
    return int(np.sum((ends - starts) >= 3))


class QualityPanel(QWidget):
    row_ready = Signal(int, object)

    def __init__(self, api):
        super().__init__()
        self.api = api
        self.queue = []
        self.loader = api.AudioLoader(self)
        self.loader.loaded.connect(self._on_loaded)
        self.loader.failed.connect(lambda m: self.row_ready.emit(self.i, {"error": m}))
        self.row_ready.connect(self._on_row)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        src, self.tracks = _tools.source_picker(api)
        self.go = QPushButton("Analyser")
        self.go.setObjectName("accent")
        self.go.clicked.connect(self.start)
        src.addWidget(self.go)
        lay.addLayout(src)
        self.status = QLabel("")
        self.status.setObjectName("small")
        lay.addWidget(self.status)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Son", "Qualité réelle", "Saturation", "Volume perçu", "Verdict"])
        self.table.setColumnWidth(0, 330)
        self.table.setColumnWidth(1, 190)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setMinimumHeight(300)
        lay.addWidget(self.table)

    def start(self):
        self.queue = list(self.tracks())
        self.table.setRowCount(len(self.queue))
        for i, t in enumerate(self.queue):
            self.table.setItem(i, 0, QTableWidgetItem(f"{t['artist']} — {t['title']}" if t["artist"] else t["title"]))
            for c in range(1, 5):
                self.table.setItem(i, c, QTableWidgetItem("…" if c == 1 else ""))
        self.go.setEnabled(False)
        self.i = -1
        self._next()

    def _next(self):
        self.i += 1
        if self.i >= len(self.queue):
            self.go.setEnabled(True)
            self.status.setText(f"Analyse terminée ({len(self.queue)} son(s)).")
            return
        self.status.setText(f"{self.i + 1}/{len(self.queue)}…")
        self.loader.load(self.queue[self.i]["path"])

    def _on_loaded(self, audio):
        i, dsp = self.i, self.api.dsp

        def work():
            cutoff, label = real_quality(audio)
            self.row_ready.emit(i, {"q": label, "cut": cutoff, "clip": clipping(audio), "lufs": dsp.loudness_lufs(audio)})

        threading.Thread(target=work, daemon=True).start()

    def _on_row(self, i, r):
        if "error" in r:
            self.table.item(i, 1).setText("illisible")
        else:
            self.table.item(i, 1).setText(f"{r['q']}  ({r['cut'] / 1000:.1f} kHz)")
            self.table.item(i, 2).setText("aucune" if not r["clip"] else f"{r['clip']} passage(s)")
            self.table.item(i, 3).setText(f"{r['lufs']:.1f} LUFS")
            issues = []
            if r["cut"] < 15800:
                issues.append("qualité faible")
            if r["clip"] > 20:
                issues.append("saturé")
            if r["lufs"] > -7:
                issues.append("très compressé")
            elif r["lufs"] < -20:
                issues.append("très faible")
            self.table.item(i, 4).setText("⚠ " + ", ".join(issues) if issues else "✔ bon")
        self._next()
