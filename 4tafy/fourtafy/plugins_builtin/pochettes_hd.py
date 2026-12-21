"""Plugin intégré 4tafy : POCHETTES HD — remplace les miniatures YouTube floues par les vraies pochettes d'album (1000 px)."""
import threading

from PySide6.QtCore import Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QCheckBox, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from fourtafy.plugins_builtin import _tools

PLUGIN = {
    "id": "pochettes_hd",
    "name": "Pochettes HD",
    "type": "panel",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Remplace les pochettes floues ou rectangulaires (miniatures YouTube) par les vraies pochettes "
                   "d'album en 1000 × 1000, pour toute la bibliothèque ou une playlist.",
}


def panel(api):
    return CoversPanel(api)


def is_low_quality(path):
    if not path:
        return True
    img = QImage(path)
    if img.isNull():
        return True
    w, h = img.width(), img.height()
    return min(w, h) < 600 or abs(w - h) > 0.1 * max(w, h)  # petite, ou rectangulaire (miniature vidéo)


class CoversPanel(QWidget):
    step = Signal(int, int, str)
    finished = Signal(int)

    def __init__(self, api):
        super().__init__()
        self.api = api
        self.step.connect(self._on_step)
        self.finished.connect(self._on_done)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        src, self.tracks = _tools.source_picker(api)
        self.only_bad = QCheckBox("Seulement les pochettes floues ou rectangulaires")
        self.only_bad.setChecked(True)
        src.addWidget(self.only_bad)
        self.go = QPushButton("Récupérer les pochettes HD")
        self.go.setObjectName("accent")
        self.go.clicked.connect(self.start)
        src.addWidget(self.go)
        lay.addLayout(src)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.hide()
        lay.addWidget(self.bar)
        self.status = QLabel("Les pochettes viennent du catalogue public d'iTunes.")
        self.status.setObjectName("small")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

    def start(self):
        from fourtafy.config import COVERS_DIR
        tracks = [t for t in self.tracks() if t["source"] != "studio"]
        if self.only_bad.isChecked():
            tracks = [t for t in tracks if is_low_quality(t.get("cover"))]
        if not tracks:
            return self.status.setText("Toutes les pochettes sont déjà en bonne qualité 👌")
        self.go.setEnabled(False)
        self.bar.setRange(0, len(tracks))
        self.bar.show()
        lib = self.api.lib

        def work():
            ok = 0
            for i, t in enumerate(tracks):
                q = t.get("query") or {}
                r = _tools.itunes_search(q.get("title") or t["title"], q.get("artist") or t["artist"], t.get("duration"))
                if r and r.get("artwork"):
                    try:
                        lib.update_track(t["id"], cover=_tools.download(r["artwork"], COVERS_DIR / f"hd_{t['id']}.jpg"))
                        ok += 1
                    except Exception:
                        pass
                self.step.emit(i + 1, len(tracks), t["title"])
            self.finished.emit(ok)

        threading.Thread(target=work, daemon=True).start()

    def _on_step(self, i, n, title):
        self.bar.setValue(i)
        self.status.setText(f"{i}/{n} — {title[:60]}")

    def _on_done(self, ok):
        from fourtafy import graphics as gfx
        gfx._cover_cache.clear()
        self.go.setEnabled(True)
        self.bar.hide()
        self.status.setText(f"{ok} pochette(s) remplacée(s) par la version HD.")
        self.api.toast(f"{ok} pochette(s) HD")
        self.api.main.refresh_all()
