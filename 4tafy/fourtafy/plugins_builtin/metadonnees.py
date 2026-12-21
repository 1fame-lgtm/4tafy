"""Plugin intégré 4tafy : CORRECTEUR DE MÉTADONNÉES — retrouve artiste, titre, album, année et genre
dans le catalogue public d'iTunes, puis applique ce que tu valides."""
import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from fourtafy.plugins_builtin import _tools

PLUGIN = {
    "id": "metadonnees",
    "name": "Correcteur de métadonnées",
    "type": "panel",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Retrouve automatiquement le bon artiste, titre, album, année et genre de tes sons (catalogue "
                   "public iTunes) et corrige ceux que tu coches, pochette HD comprise.",
}


def panel(api):
    return MetaPanel(api)


class MetaPanel(QWidget):
    found = Signal(int, object)
    finished = Signal()

    def __init__(self, api):
        super().__init__()
        self.api = api
        self.rows = []
        self.found.connect(self._on_found)
        self.finished.connect(lambda: (self.go.setEnabled(True), self.status.setText(
            f"Recherche terminée : {sum(1 for r in self.rows if r[1])} proposition(s) sur {len(self.rows)} son(s).")))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        src, self.tracks = _tools.source_picker(api)
        self.only_bad = QCheckBox("Seulement les sons sans album")
        self.only_bad.setChecked(True)
        src.addWidget(self.only_bad)
        self.go = QPushButton("Chercher les bonnes infos")
        self.go.setObjectName("accent")
        self.go.clicked.connect(self.search)
        src.addWidget(self.go)
        lay.addLayout(src)
        self.status = QLabel("")
        self.status.setObjectName("small")
        lay.addWidget(self.status)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Appliquer", "Actuellement", "Proposition (catalogue iTunes)", "Année / genre"])
        self.table.setColumnWidth(0, 80)
        self.table.setColumnWidth(1, 300)
        self.table.setColumnWidth(2, 360)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setMinimumHeight(300)
        lay.addWidget(self.table)
        row = QHBoxLayout()
        self.cover = QCheckBox("Remplacer aussi la pochette par la version HD")
        self.cover.setChecked(True)
        row.addWidget(self.cover)
        row.addStretch()
        self.apply_btn = QPushButton("Appliquer les corrections cochées")
        self.apply_btn.setObjectName("ghost")
        self.apply_btn.clicked.connect(self.apply)
        row.addWidget(self.apply_btn)
        lay.addLayout(row)

    def search(self):
        tracks = [t for t in self.tracks() if not (self.only_bad.isChecked() and t.get("album"))]
        tracks = [t for t in tracks if t["source"] != "studio"]
        self.rows = [[t, None] for t in tracks]
        self.table.setRowCount(len(tracks))
        for i, t in enumerate(tracks):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            chk.setCheckState(Qt.Unchecked)
            self.table.setItem(i, 0, chk)
            self.table.setItem(i, 1, QTableWidgetItem(f"{t['artist']} — {t['title']}"))
            self.table.setItem(i, 2, QTableWidgetItem("recherche…"))
            self.table.setItem(i, 3, QTableWidgetItem(""))
        self.go.setEnabled(False)
        self.status.setText(f"Recherche de {len(tracks)} son(s)…")

        def work():
            for i, t in enumerate(tracks):
                q = t.get("query") or {}
                self.found.emit(i, _tools.itunes_search(q.get("title") or t["title"], q.get("artist") or t["artist"],
                                                        t.get("duration")))
            self.finished.emit()

        threading.Thread(target=work, daemon=True).start()

    def _on_found(self, i, r):
        if i >= len(self.rows):
            return
        self.rows[i][1] = r
        if r:
            self.table.item(i, 2).setText(f"{r['artistName']} — {r['trackName']}  ({r.get('collectionName', '')})")
            self.table.item(i, 3).setText(f"{r['year']} • {r.get('primaryGenreName', '')}")
            self.table.item(i, 0).setCheckState(Qt.Checked)
        else:
            self.table.item(i, 2).setText("aucune correspondance sûre")
        self.status.setText(f"{i + 1}/{len(self.rows)}…")

    def apply(self):
        from fourtafy.config import COVERS_DIR
        sel = [(t, r) for i, (t, r) in enumerate(self.rows) if r and self.table.item(i, 0).checkState() == Qt.Checked]
        if not sel:
            return self.api.toast("Coche au moins une correction")
        lib = self.api.lib
        want_cover = self.cover.isChecked()
        self.apply_btn.setEnabled(False)

        def work():
            for t, r in sel:
                fields = {"artist": r["artistName"], "title": r["trackName"], "album": r.get("collectionName", ""),
                          "year": r["year"], "genre": r.get("primaryGenreName", "")}
                if want_cover and r.get("artwork"):
                    try:
                        fields["cover"] = _tools.download(r["artwork"], COVERS_DIR / f"hd_{t['id']}.jpg")
                    except Exception:
                        pass
                lib.update_track(t["id"], **fields)
            self.finished.emit()

        def done():
            self.apply_btn.setEnabled(True)
            self.api.toast(f"{len(sel)} son(s) corrigé(s)")
            self.api.main.refresh_all()

        self.finished.connect(done, Qt.SingleShotConnection)
        threading.Thread(target=work, daemon=True).start()
