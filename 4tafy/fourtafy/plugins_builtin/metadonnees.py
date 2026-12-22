"""Plugin intégré 4tafy : CORRECTEUR DE MÉTADONNÉES — retrouve artiste, titre, album, année et genre
dans les catalogues publics d'iTunes et de Deezer, puis applique ce que tu valides."""
import threading

from fourtafy.i18n import tr
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from fourtafy.plugins_builtin import _tools

PLUGIN = {
    "id": "metadonnees",
    "name": "Correcteur de métadonnées",
    "type": "panel",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Retrouve automatiquement le bon artiste, titre, album, année et genre de tes sons (catalogues "
                   "publics iTunes et Deezer) et corrige ceux que tu coches, pochette HD comprise.",
}


def panel(api):
    return MetaPanel(api)


class MetaPanel(QWidget):
    found = Signal(int, object)
    finished = Signal(int)
    applied = Signal(int)

    def __init__(self, api):
        super().__init__()
        self.api = api
        self.rows = []
        self.found.connect(self._on_found)
        self._stop = False
        self.finished.connect(self._on_finished)
        self.applied.connect(self._on_applied)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        src, self.tracks = _tools.source_picker(api)
        self.only_bad = QCheckBox("Seulement les sons sans album")
        self.only_bad.setChecked(True)
        self.go = QPushButton("Chercher les bonnes infos")
        self.go.setObjectName("accent")
        self.go.clicked.connect(self._click)
        src.addWidget(self.go)
        lay.addLayout(src)
        lay.addWidget(self.only_bad)
        self.status = QLabel("")
        self.status.setObjectName("small")
        lay.addWidget(self.status)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Appliquer", "Actuellement", "Proposition", "Année / genre"])
        head = self.table.horizontalHeader()
        head.setSectionResizeMode(QHeaderView.ResizeToContents)
        head.setSectionResizeMode(1, QHeaderView.Stretch)
        head.setSectionResizeMode(2, QHeaderView.Stretch)
        head.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.hide()                   # rien à montrer avant la recherche
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setMinimumHeight(300)
        lay.addWidget(self.table)
        row = QHBoxLayout()
        self.cover = QCheckBox("Remplacer aussi la pochette par la version HD")
        self.cover.setChecked(True)
        lay.addWidget(self.cover)
        row.addStretch()
        self.apply_btn = QPushButton("Appliquer les corrections cochées")
        self.apply_btn.setObjectName("ghost")
        self.apply_btn.clicked.connect(self.apply)
        self.apply_btn.setEnabled(False)
        row.addWidget(self.apply_btn)
        lay.addLayout(row)

    def _click(self):
        if self.go.property("busy"):
            self._stop = True
            self.go.setEnabled(False)
        else:
            self.search()

    def _busy(self, on):
        self.go.setProperty("busy", on)
        self.go.setEnabled(True)
        self.go.setText("Arrêter" if on else "Chercher les bonnes infos")

    def _on_finished(self, offline):
        self._busy(False)
        n = sum(1 for r in self.rows if r[1])
        self.apply_btn.setEnabled(n > 0)
        self.status.setText("Connexion impossible : les catalogues ne répondent pas." if offline else
                            f"Recherche terminée : {n} proposition(s) sur {len(self.rows)} son(s).")

    def _on_applied(self, n):
        from fourtafy import graphics as gfx
        gfx._cover_cache.clear()
        self.apply_btn.setEnabled(True)
        self.status.setText(f"{n} son(s) corrigé(s).")
        self.api.toast(f"{n} son(s) corrigé(s)")
        self.api.main.refresh_all()

    def search(self):
        tracks = [t for t in self.tracks() if not (self.only_bad.isChecked() and t.get("album"))]
        tracks = [t for t in tracks if t["source"] != "studio"]
        self.rows = [[t, None] for t in tracks]
        self.table.show()
        self.table.setRowCount(len(tracks))
        for i, t in enumerate(tracks):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            chk.setCheckState(Qt.Unchecked)
            self.table.setItem(i, 0, chk)
            self.table.setItem(i, 1, QTableWidgetItem(f"{t['artist']} — {t['title']}"))
            self.table.setItem(i, 2, QTableWidgetItem(tr("recherche…")))
            self.table.setItem(i, 3, QTableWidgetItem(""))
        if not tracks:
            return self.status.setText("Rien à corriger : tous ces sons ont déjà un album.")
        self._stop = False
        self._busy(True)
        self.apply_btn.setEnabled(False)
        self.status.setText(f"Recherche de {len(tracks)} son(s)…")

        def work():
            down = 0
            for i, t in enumerate(tracks):
                if self._stop:
                    break
                q = t.get("query") or {}
                try:
                    r = _tools.find_info(q.get("title") or t["title"], q.get("artist") or t["artist"], t.get("duration"))
                    down = 0
                except ConnectionError:
                    r, down = None, down + 1
                    if down >= 3:             # plus de connexion : inutile de continuer
                        break
                self.found.emit(i, r)
            self.finished.emit(int(down >= 3))

        threading.Thread(target=work, daemon=True).start()

    def _on_found(self, i, r):
        if i >= len(self.rows):
            return
        self.rows[i][1] = r
        if r:
            self.table.item(i, 2).setText(f"{r['artist']} — {r['title']}  ({r['album']})")
            self.table.item(i, 3).setText(" • ".join(v for v in (r["year"], r["genre"]) if v))
            self.table.item(i, 0).setCheckState(Qt.Checked)
        else:
            self.table.item(i, 2).setText(tr("aucune correspondance sûre"))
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
                fields = {k: r[k] for k in ("artist", "title", "album", "year", "genre") if r[k]}
                if want_cover and r.get("artwork"):
                    try:
                        fields["cover"] = _tools.download(r["artwork"], COVERS_DIR / f"hd_{t['id']}.jpg")
                    except Exception:
                        pass
                lib.update_track(t["id"], **fields)
            self.applied.emit(len(sel))

        threading.Thread(target=work, daemon=True).start()
