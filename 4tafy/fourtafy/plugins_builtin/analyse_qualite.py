"""Plugin intégré 4tafy : ANALYSE DE QUALITÉ — repère les faux fichiers « haute qualité » (un MP3 128 kbit/s
gonflé), les sons saturés et les volumes extrêmes."""
import threading

import numpy as np
from fourtafy.i18n import tr
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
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


def real_quality(audio, sr=None):
    """Débit réel d'un son. Les encodeurs coupent les aigus NET (une falaise), à une fréquence qui dépend du débit ;
    un morceau naturellement doux, lui, descend en pente. Renvoie (fréquence de coupure, libellé, qualité 0 à 3)."""
    from scipy import signal
    if sr is None:
        from fourtafy.studio_dsp import SR as sr
    mono = audio[sr * 20: sr * 80] if len(audio) > sr * 90 else audio
    f, pxx = signal.welch(mono, fs=sr, nperseg=4096, axis=0)
    db = 10 * np.log10(pxx.max(axis=1) + 1e-20)
    db = np.convolve(db, np.ones(5) / 5, "same")
    step = f[1]
    w = int(500 / step)
    lo, hi = int(9000 / step), int(21300 / step)
    drop = np.array([db[i - w: i].mean() - db[i + w // 2: i + w // 2 + w].mean() for i in range(lo, hi)])
    k = int(np.argmax(drop))
    floor = db[int(21400 / step):].mean() if f[-1] > 21500 else -120
    if drop[k] < 14:                               # pas de falaise : rien n'a été coupé
        top = np.flatnonzero(db[lo:] > floor + 6)
        return float(f[lo + top[-1]]) if len(top) else 9000.0, "sans coupure nette", 3
    cut = float(f[lo + k])
    if cut < 15700:                                # repères mesurés avec l'encodeur MP3 LAME
        return cut, "≈ 96 kbit/s ou moins", 0
    if cut < 17200:
        return cut, "≈ 128 kbit/s", 1
    if cut < 19200:
        return cut, "≈ 160 à 192 kbit/s", 2
    return cut, "≈ 256 kbit/s ou plus", 3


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
        self.go.clicked.connect(self._click)
        src.addWidget(self.go)
        lay.addLayout(src)
        self.status = QLabel("")
        self.status.setObjectName("small")
        lay.addWidget(self.status)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Son", "Qualité réelle", "Saturation", "Volume perçu", "Verdict"])
        head = self.table.horizontalHeader()
        head.setSectionResizeMode(QHeaderView.ResizeToContents)
        head.setSectionResizeMode(0, QHeaderView.Stretch)
        head.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.hide()                   # rien à montrer avant la recherche
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setMinimumHeight(300)
        self.table.setWordWrap(False)
        lay.addWidget(self.table)

    def _click(self):
        if self.go.property("busy"):
            self.queue = self.queue[: self.i + 1]      # on finit le son en cours puis on s'arrête
            self.go.setEnabled(False)
        else:
            self.start()

    def start(self):
        self.queue = list(self.tracks())
        if not self.queue:
            return self.status.setText("Aucun son à analyser.")
        self.table.show()
        self.table.setRowCount(len(self.queue))
        for i, t in enumerate(self.queue):
            self.table.setItem(i, 0, QTableWidgetItem(f"{t['artist']} — {t['title']}" if t["artist"] else t["title"]))
            for c in range(1, 5):
                self.table.setItem(i, c, QTableWidgetItem("…" if c == 1 else ""))
        self.go.setProperty("busy", True)
        self.go.setText("Arrêter")
        self.i = -1
        self._next()

    def _next(self):
        self.i += 1
        if self.i >= len(self.queue):
            self.go.setProperty("busy", False)
            self.go.setText("Analyser")
            self.go.setEnabled(True)
            for r in range(self.i, self.table.rowCount()):      # sons non analysés (arrêt demandé)
                self.table.item(r, 1).setText("")
            self.status.setText(f"Analyse terminée ({len(self.queue)} son(s)).")
            return
        self.status.setText(f"{self.i + 1}/{len(self.queue)}…")
        self.loader.load(self.queue[self.i]["path"])

    def _on_loaded(self, audio):
        i, dsp = self.i, self.api.dsp

        def work():
            try:
                cutoff, label, grade = real_quality(audio)
            except Exception as e:
                return self.row_ready.emit(i, {"error": str(e)})
            self.row_ready.emit(i, {"q": label, "cut": cutoff, "grade": grade, "clip": clipping(audio), "lufs": dsp.loudness_lufs(audio)})

        threading.Thread(target=work, daemon=True).start()

    def _on_row(self, i, r):
        if "error" in r:
            self.table.item(i, 1).setText(tr("illisible"))
        else:
            self.table.item(i, 1).setText(tr(r["q"]))
            self.table.item(i, 1).setToolTip(tr(f"Aigus présents jusqu'à {r['cut'] / 1000:.1f} kHz"))
            self.table.item(i, 2).setText(tr("aucune" if not r["clip"] else f"{r['clip']} passage(s)"))
            self.table.item(i, 3).setText(f"{r['lufs']:.1f} LUFS")
            issues = []
            if r["grade"] < 2:
                issues.append("qualité faible")
            if r["clip"] > 20:
                issues.append("saturé")
            if r["lufs"] > -6:
                issues.append("très compressé")
            elif r["lufs"] < -20:
                issues.append("très faible")
            self.table.item(i, 4).setText(", ".join(tr(x) for x in issues).capitalize() if issues else tr("Bon"))
        self._next()
