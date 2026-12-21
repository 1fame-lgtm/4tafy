"""Plugin intégré 4tafy : DÉCOUPEUR EN MORCEAUX — coupe un long mix ou un album d'une heure en titres
séparés, sur les silences (ou à intervalles réguliers), et range le tout dans une nouvelle playlist."""
import threading
import uuid

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QListWidget, QPushButton, QVBoxLayout, QWidget

PLUGIN = {
    "id": "decoupeur",
    "name": "Découpeur en morceaux",
    "type": "panel",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Coupe un long mix, un album complet ou un podcast en titres séparés (sur les silences, ou toutes "
                   "les X minutes) et les range dans une nouvelle playlist.",
}


def panel(api):
    return CutPanel(api)


class CutPanel(QWidget):
    analysed = Signal(object)
    saved = Signal(object)

    def __init__(self, api):
        super().__init__()
        from fourtafy.widgets import fmt_time
        self.api, self.fmt = api, fmt_time
        self.audio = None
        self.cuts = []
        self.loader = api.AudioLoader(self)
        self.loader.loaded.connect(self._on_loaded)
        self.loader.failed.connect(lambda m: self.status.setText(f"Son illisible : {m}"))
        self.analysed.connect(self._show)
        self.saved.connect(self._on_saved)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        row = QHBoxLayout()
        row.addWidget(QLabel("Son à découper"))
        self.box = QComboBox()
        self.box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.box.setMinimumContentsLength(28)
        row.addWidget(self.box, 1)
        lay.addLayout(row)
        self.mode = QComboBox()
        self.mode.addItems(["Sur les silences", "Toutes les X minutes"])
        self.sil = api.ParamSlider("Silence minimum entre deux titres", 0.3, 5, 0.1, lambda v: f"{v:.1f} s")
        self.sil.set_value(1.5)
        self.thr = api.ParamSlider("Seuil du silence", -70, -25, 1, lambda v: f"{v:.0f} dB")
        self.thr.set_value(-45)
        self.minlen = api.ParamSlider("Durée minimale d'un titre", 20, 300, 10, lambda v: f"{v:.0f} s")
        self.minlen.set_value(60)
        self.every = api.ParamSlider("Couper toutes les", 1, 30, 1, lambda v: f"{v:.0f} min")
        self.every.set_value(5)
        m = QHBoxLayout()
        m.addWidget(QLabel("Méthode"))
        m.addWidget(self.mode)
        m.addStretch()
        an = QPushButton("Analyser")
        an.setObjectName("accent")
        an.clicked.connect(self.analyse)
        m.addWidget(an)
        lay.addLayout(m)
        for w in (self.sil, self.thr, self.minlen, self.every):
            lay.addWidget(w)
        self.list = QListWidget()
        self.list.setMinimumHeight(160)
        lay.addWidget(self.list)
        r2 = QHBoxLayout()
        self.status = QLabel("")
        self.status.setObjectName("small")
        r2.addWidget(self.status, 1)
        self.cut_btn = QPushButton("Découper et créer la playlist")
        self.cut_btn.setObjectName("ghost")
        self.cut_btn.setEnabled(False)
        self.cut_btn.clicked.connect(self.cut)
        r2.addWidget(self.cut_btn)
        lay.addLayout(r2)
        self._fill()

    def showEvent(self, e):
        super().showEvent(e)
        self._fill()

    def _fill(self):
        cur = self.box.currentData()
        self.box.clear()
        for t in sorted(self.api.lib.all_tracks(), key=lambda t: -t["duration"]):
            self.box.addItem(f"{t['title']}  ({self.fmt(t['duration'])})", t["id"])
        self.box.setCurrentIndex(max(0, self.box.findData(cur)))

    def analyse(self):
        t = self.api.lib.get(self.box.currentData())
        if not t:
            return
        self.track = t
        self.status.setText("Chargement…")
        self.loader.load(t["path"])

    def _on_loaded(self, audio):
        self.audio = audio
        sr = 44100
        if self.mode.currentIndex() == 1:
            step = self.every.value() * 60
            cuts = list(np.arange(step, len(audio) / sr - 30, step))
            return self.analysed.emit(cuts)
        hop = int(0.05 * sr)
        n = len(audio) // hop
        rms = np.sqrt(np.mean(audio[: n * hop].reshape(n, hop, 2) ** 2, axis=(1, 2)))
        silent = 20 * np.log10(rms + 1e-9) < self.thr.value()
        need = int(self.sil.value() / 0.05)
        cuts, run, start = [], 0, 0
        for i, s in enumerate(silent):
            if s:
                run += 1
                start = i if run == 1 else start
            else:
                if run >= need:
                    t = (start + run / 2) * hop / sr
                    if not cuts or t - cuts[-1] >= self.minlen.value():
                        if t >= self.minlen.value():
                            cuts.append(t)
                run = 0
        if cuts and len(audio) / sr - cuts[-1] < self.minlen.value() / 2:
            cuts.pop()
        self.analysed.emit(cuts)

    def _show(self, cuts):
        self.cuts = cuts
        self.list.clear()
        edges = [0] + cuts + [len(self.audio) / 44100]
        for k in range(len(edges) - 1):
            self.list.addItem(f"Partie {k + 1} : {self.fmt(edges[k])} → {self.fmt(edges[k + 1])}  "
                              f"({self.fmt(edges[k + 1] - edges[k])})")
        self.status.setText(f"{len(edges) - 1} morceau(x) trouvé(s)." if cuts else
                            "Aucun silence assez long trouvé : baisse le silence minimum ou monte le seuil.")
        self.cut_btn.setEnabled(bool(cuts))

    def cut(self):
        from fourtafy.config import MUSIC_DIR
        t, audio, cuts = self.track, self.audio, list(self.cuts)
        dsp, lib = self.api.dsp, self.api.lib
        self.cut_btn.setEnabled(False)
        self.status.setText("Découpage…")

        def work():
            edges = [0] + cuts + [len(audio) / 44100]
            ids = []
            for k in range(len(edges) - 1):
                seg = audio[int(edges[k] * 44100): int(edges[k + 1] * 44100)].copy()
                f = min(len(seg) // 4, 441)
                seg[:f] *= np.linspace(0, 1, f, dtype=np.float32)[:, None]
                seg[-f:] *= np.linspace(1, 0, f, dtype=np.float32)[:, None]
                dest = MUSIC_DIR / f"Partie_{uuid.uuid4().hex[:8]}{dsp.created_ext()}"
                dsp.write_created(dest, seg)
                new = lib.add_track(title=f"{t['title']} — partie {k + 1}", artist=t["artist"], album=t["title"],
                                    duration=len(seg) / 44100, path=str(dest), cover=t.get("cover", ""),
                                    source="studio")
                ids.append(new["id"])
            pl = lib.create_playlist(f"{t['title']} (découpé)")
            lib.add_to_playlist(pl["id"], ids)
            self.saved.emit((pl, len(ids)))

        threading.Thread(target=work, daemon=True).start()

    def _on_saved(self, res):
        pl, n = res
        self.status.setText(f"{n} morceaux créés dans la playlist « {pl['name']} ».")
        self.api.toast(f"Playlist « {pl['name']} » créée ({n} morceaux)")
        self.api.main.refresh_all()
