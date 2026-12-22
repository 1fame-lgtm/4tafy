"""Plugin intégré 4tafy : DÉTECTEUR DE TONALITÉ + BPM, avec les titres compatibles pour un mashup.

Analyse la note (ex. « La mineur », code Camelot 8A) et le tempo d'un son ou de toute la bibliothèque.
Les résultats sont enregistrés dans la bibliothèque (utiles à la Radio et aux mashups) et l'outil
liste les sons qui se mélangent bien avec celui analysé (tonalité voisine sur la roue Camelot, tempo proche).
"""
import threading

from fourtafy.i18n import tr
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QListWidget, QPushButton, QVBoxLayout, QWidget

PLUGIN = {
    "id": "tonalite",
    "name": "Détecteur de tonalité",
    "type": "panel",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Trouve la tonalité (et son code Camelot) et le BPM d'un son ou de toute la bibliothèque, et "
                   "liste les sons compatibles pour un mashup.",
}


def panel(api):
    return TonalitePanel(api)


def camelot_neighbors(code):
    """Codes Camelot compatibles : même code, ±1, et relatif majeur/mineur."""
    if not code:
        return set()
    n, letter = int(code[:-1]), code[-1]
    wrap = lambda k: (k - 1) % 12 + 1
    return {code, f"{wrap(n + 1)}{letter}", f"{wrap(n - 1)}{letter}", f"{n}{'A' if letter == 'B' else 'B'}"}


class TonalitePanel(QWidget):
    analysed = Signal(str, object)   # id du titre, résultats

    def __init__(self, api):
        super().__init__()
        self.api = api
        self.queue = []
        self.loader = api.AudioLoader(self)
        self.loader.loaded.connect(self._on_loaded)
        self.loader.failed.connect(lambda m: self._skip(f"illisible : {m}"))
        self.analysed.connect(self._on_result)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(10)
        row = QHBoxLayout()
        row.addWidget(QLabel("Son"))
        self.box = QComboBox()
        self.box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.box.setMinimumContentsLength(18)
        row.addWidget(self.box, 1)
        self.one_btn = QPushButton("Analyser")
        self.one_btn.setObjectName("accent")
        self.one_btn.clicked.connect(lambda: self.start([self.box.currentData()]))
        self.all_btn = QPushButton("Analyser toute la bibliothèque")
        self.all_btn.setObjectName("ghost")
        self.all_btn.clicked.connect(self._all)
        self._many = False
        row.addWidget(self.one_btn)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        row2.addWidget(self.all_btn)
        row2.addStretch()
        lay.addLayout(row2)
        self.result = QLabel("Choisis un son puis clique sur « Analyser ».")
        self.result.setObjectName("h3")
        self.result.setWordWrap(True)
        lay.addWidget(self.result)
        self.status = QLabel("")
        self.status.setObjectName("small")
        lay.addWidget(self.status)
        self.match_lab = lab = QLabel("Sons compatibles pour un mashup (tonalité voisine et tempo proche) :")
        lab.setObjectName("sub")
        lay.addWidget(lab)
        self.matches = QListWidget()
        self.matches.setMinimumHeight(160)
        lay.addWidget(self.matches)
        lab.hide()
        self.matches.hide()
        self._fill()
        self.box.currentIndexChanged.connect(lambda _i: self._show(self.box.currentData()))

    def _fill(self):
        cur = self.box.currentData()
        self.box.clear()
        for t in self.api.lib.all_tracks():
            tag = f"   [{t['camelot']} • {t.get('bpm_est', '?')} BPM]" if t.get("camelot") else ""
            self.box.addItem(f"{t['artist']} — {t['title']}{tag}" if t["artist"] else t["title"] + tag, t["id"])
        if cur:
            self.box.setCurrentIndex(max(0, self.box.findData(cur)))

    def _all(self):
        if self._many:                      # pendant l'analyse, le bouton sert d'« Arrêter »
            self.total -= len(self.queue)
            self.queue = []
            self.all_btn.setEnabled(False)
            return
        ids = [t["id"] for t in self.api.lib.all_tracks() if not t.get("camelot")]
        if not ids:
            return self.api.toast("Toute la bibliothèque est déjà analysée")
        self.start(ids)

    def start(self, ids):
        ids = [i for i in ids if i and self.api.lib.get(i)]
        if not ids or self.queue:
            return
        self.queue = list(ids)
        self.total = len(ids)
        self.one_btn.setEnabled(False)
        self._many = len(ids) > 1
        self.all_btn.setEnabled(self._many)
        if self._many:
            self.all_btn.setText("Arrêter")
        self._next()

    def _next(self):
        if not self.queue:
            self.one_btn.setEnabled(True)
            self.all_btn.setEnabled(True)
            self._many = False
            self.all_btn.setText("Analyser toute la bibliothèque")
            self.status.setText(f"Analyse terminée ({self.total} son(s)).")
            self._fill()
            self._show(self.box.currentData())
            return
        self.cur = self.api.lib.get(self.queue.pop(0))
        self.status.setText(f"{self.total - len(self.queue)}/{self.total} — {self.cur['title'][:60]}")
        self.loader.load(self.cur["path"])

    def _on_loaded(self, audio):
        tid, dsp = self.cur["id"], self.api.dsp

        def work():
            try:
                root, mode, label, cam = dsp.estimate_key(audio)
                bpm = dsp.estimate_bpm(audio)
                self.analysed.emit(tid, {"key": label, "camelot": cam, "bpm_est": int(bpm)})
            except Exception as e:
                self.analysed.emit(tid, {"error": str(e)})

        threading.Thread(target=work, daemon=True).start()

    def _skip(self, msg):
        self.api.toast(f"Son ignoré : {msg[:60]}")
        self._next()

    def _on_result(self, tid, res):
        if "error" not in res:
            self.api.lib.update_track(tid, **res)
            if self.total == 1:
                self.box.setCurrentIndex(max(0, self.box.findData(tid)))
        self._next()

    def _show(self, tid):
        t = self.api.lib.get(tid) if tid else None
        self.matches.clear()
        known = bool(t and t.get("camelot"))
        self.match_lab.setVisible(known)
        self.matches.setVisible(known)
        if not t or not t.get("camelot"):
            self.result.setText("Pas encore analysé." if t else "")
            return
        self.result.setText(f"{t['title']} : {tr(t['key'])}  •  Camelot {t['camelot']}  •  ≈ {t.get('bpm_est', '?')} BPM")
        ok = camelot_neighbors(t["camelot"])
        bpm = t.get("bpm_est") or 0
        found = []
        for o in self.api.lib.all_tracks():
            if o["id"] == tid or o.get("camelot") not in ok:
                continue
            ob = o.get("bpm_est") or 0
            ratio = min(ob / bpm, bpm / ob) if bpm and ob else 0
            ratio = max(ratio, min(2 * ob / bpm, bpm / (2 * ob)) if bpm and ob else 0)  # double / moitié
            if ratio > 0.9:
                found.append((ratio, o))
        for ratio, o in sorted(found, key=lambda x: -x[0])[:30]:
            self.matches.addItem(f"{o['artist']} — {o['title']}   ({o['camelot']}, {o.get('bpm_est')} BPM)")
        if not found:
            self.matches.addItem("Aucun son compatible analysé — lance « Analyser toute la bibliothèque ».")
