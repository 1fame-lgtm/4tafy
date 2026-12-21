"""Plugin intégré 4tafy : DÉTECTEUR DE DOUBLONS — trouve les sons présents plusieurs fois, même sous des noms différents."""
import threading
from difflib import SequenceMatcher

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

PLUGIN = {
    "id": "doublons",
    "name": "Détecteur de doublons",
    "type": "panel",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Trouve les sons en double dans la bibliothèque (même titre écrit autrement, même lien, ou même "
                   "audio) et garde le meilleur en un clic.",
}


def panel(api):
    return DoublonsPanel(api)


class DoublonsPanel(QWidget):
    progress = Signal(str)
    done = Signal(object)

    def __init__(self, api):
        super().__init__()
        from fourtafy.matcher import core_title, norm
        self.api, self.core, self.norm = api, core_title, norm
        self.groups = []
        self.progress.connect(lambda m: self.status.setText(m))
        self.done.connect(self._show)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        row = QHBoxLayout()
        self.studio = QCheckBox("Ignorer les versions Studio / plugins (ce ne sont pas des doublons)")
        self.studio.setChecked(True)
        row.addWidget(self.studio)
        row.addStretch()
        self.scan_btn = QPushButton("Chercher les doublons")
        self.scan_btn.setObjectName("accent")
        self.scan_btn.clicked.connect(self.scan)
        row.addWidget(self.scan_btn)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setObjectName("small")
        lay.addWidget(self.status)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Son", "Durée", "Source", "Écoutes"])
        self.tree.setColumnWidth(0, 460)
        self.tree.setMinimumHeight(300)
        lay.addWidget(self.tree)
        row2 = QHBoxLayout()
        row2.addStretch()
        self.clean_btn = QPushButton("Garder le meilleur de chaque groupe, supprimer les autres")
        self.clean_btn.setObjectName("ghost")
        self.clean_btn.clicked.connect(self.clean)
        self.clean_btn.setEnabled(False)
        row2.addWidget(self.clean_btn)
        lay.addLayout(row2)

    def scan(self):
        tracks = [t for t in self.api.lib.all_tracks() if not (self.studio.isChecked() and t["source"] == "studio")]
        self.scan_btn.setEnabled(False)
        self.status.setText(f"Analyse de {len(tracks)} sons…")

        def work():
            keyed = [(t, self.norm(self.core(t["title"])), self.norm((t["artist"] or "").split(",")[0])) for t in tracks]
            parent = list(range(len(keyed)))

            def find(i):
                while parent[i] != i:
                    parent[i] = parent[parent[i]]
                    i = parent[i]
                return i

            for i in range(len(keyed)):
                ti, ki, ai = keyed[i]
                for j in range(i + 1, len(keyed)):
                    tj, kj, aj = keyed[j]
                    same_link = ti.get("source_id") and ti["source_id"] == tj.get("source_id")
                    close = abs((ti["duration"] or 0) - (tj["duration"] or 0)) < 4
                    similar = close and SequenceMatcher(None, ki, kj).ratio() > 0.82 and \
                        (not ai or not aj or SequenceMatcher(None, ai, aj).ratio() > 0.6)
                    if same_link or similar:
                        parent[find(i)] = find(j)
                if i % 50 == 0:
                    self.progress.emit(f"Comparaison… {i}/{len(keyed)}")
            groups = {}
            for i in range(len(keyed)):
                groups.setdefault(find(i), []).append(keyed[i][0])
            self.done.emit([g for g in groups.values() if len(g) > 1])

        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def _score(t):
        """Le « meilleur » exemplaire : liké, puis le plus écouté, puis le fichier le plus lourd (meilleure qualité)."""
        import os
        size = os.path.getsize(t["path"]) if t.get("path") and os.path.exists(t["path"]) else 0
        return (bool(t.get("liked")), t.get("plays", 0), size)

    def _show(self, groups):
        from fourtafy.widgets import fmt_time
        self.groups = groups
        self.tree.clear()
        self.scan_btn.setEnabled(True)
        for g in groups:
            g.sort(key=self._score, reverse=True)
            top = QTreeWidgetItem([f"{len(g)} exemplaires : {g[0]['title']}", "", "", ""])
            for k, t in enumerate(g):
                QTreeWidgetItem(top, [("✔ garder  " if k == 0 else "✖ supprimer  ") + f"{t['artist']} — {t['title']}",
                                      fmt_time(t["duration"]), t["source"], str(t.get("plays", 0))])
            self.tree.addTopLevelItem(top)
            top.setExpanded(True)
        extra = sum(len(g) - 1 for g in groups)
        self.status.setText(f"{len(groups)} groupe(s) de doublons, {extra} son(s) en trop." if groups
                            else "Aucun doublon trouvé 🎉")
        self.clean_btn.setEnabled(bool(groups))

    def clean(self):
        victims = [t["id"] for g in self.groups for t in g[1:]]
        if QMessageBox.question(self, "Doublons", f"Supprimer {len(victims)} son(s) en double ?\nLe meilleur exemplaire "
                                "de chaque groupe est gardé (et reste dans tes playlists).") != QMessageBox.Yes:
            return
        lib = self.api.lib
        for g in self.groups:  # le son gardé prend la place des doublons dans les playlists
            keep = g[0]["id"]
            for pl in lib.playlists:
                if any(t["id"] in pl["tracks"] for t in g[1:]) and keep not in pl["tracks"]:
                    lib.add_to_playlist(pl["id"], [keep])
        self.api.player.forget(set(victims))
        lib.remove_tracks(victims, delete_files=True)
        self.api.toast(f"{len(victims)} doublon(s) supprimé(s)")
        self.api.main.refresh_all()
        self.tree.clear()
        self.groups = []
        self.clean_btn.setEnabled(False)
        self.status.setText("Nettoyage terminé.")

