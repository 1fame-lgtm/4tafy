"""Plugin intégré 4tafy : DÉTECTEUR DE DOUBLONS — trouve les sons présents plusieurs fois, même sous des noms différents."""
import threading
from difflib import SequenceMatcher

from fourtafy.i18n import tr
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

PLUGIN = {
    "id": "doublons",
    "name": "Détecteur de doublons",
    "type": "panel",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Trouve les sons en double dans la bibliothèque (même titre écrit autrement ou même lien) et "
                   "garde le meilleur. Tu choisis toi-même ce qui part.",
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
        self.studio = QCheckBox("Ignorer les versions créées avec les effets et le Studio")
        self.studio.setChecked(True)
        lay.addWidget(self.studio)
        self.scan_btn = QPushButton("Chercher les doublons")
        self.scan_btn.setObjectName("accent")
        self.scan_btn.clicked.connect(self.scan)
        row.addWidget(self.scan_btn)
        row.addStretch()
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setObjectName("small")
        lay.addWidget(self.status)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([tr(x) for x in ("Son", "Durée", "Source", "Écoutes")])
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.setFrameShape(QFrame.NoFrame)
        self.tree.hide()                    # rien à montrer avant la recherche
        self.tree.itemChanged.connect(lambda *_: self._count())
        self.tree.setMinimumHeight(300)
        lay.addWidget(self.tree)
        row2 = QHBoxLayout()
        row2.addStretch()
        self.clean_btn = QPushButton("Supprimer les sons cochés")
        self.clean_btn.setObjectName("ghost")
        self.clean_btn.clicked.connect(self.clean)
        self.clean_btn.hide()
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
        return (bool(t.get("liked")), t.get("plays", 0), size, -(t.get("added") or 0))     # à égalité : le plus ancien

    def _show(self, groups):
        from fourtafy.widgets import fmt_time
        self.groups = groups
        self.tree.clear()
        self.scan_btn.setEnabled(True)
        self.tree.blockSignals(True)
        for g in groups:
            g.sort(key=self._score, reverse=True)
            top = QTreeWidgetItem([tr(f"{len(g)} exemplaires : {g[0]['title']}"), "", "", ""])
            top.setFlags(Qt.ItemIsEnabled)
            for k, t in enumerate(g):
                it = QTreeWidgetItem(top, [f"{t['artist']} — {t['title']}" if t["artist"] else t["title"],
                                           fmt_time(t["duration"]), t["source"], str(t.get("plays", 0))])
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                it.setCheckState(0, Qt.Checked if k else Qt.Unchecked)      # coché = à supprimer ; le meilleur reste
                it.setData(0, Qt.UserRole, t["id"])
            self.tree.addTopLevelItem(top)
            top.setExpanded(True)
        self.tree.blockSignals(False)
        extra = sum(len(g) - 1 for g in groups)
        self.status.setText(f"{len(groups)} groupe(s) de doublons, {extra} son(s) en trop. Coché = à supprimer."
                            if groups else "Aucun doublon trouvé.")
        self.tree.setVisible(bool(groups))
        self.clean_btn.setVisible(bool(groups))
        self._count()

    def _picked(self):
        """[(sons gardés, sons à supprimer)] par groupe, selon les cases. On garde toujours au moins un exemplaire."""
        out = []
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            rows = [(top.child(k).data(0, Qt.UserRole), top.child(k).checkState(0) == Qt.Checked)
                    for k in range(top.childCount())]
            keep, drop = [r for r, c in rows if not c], [r for r, c in rows if c]
            if not keep and drop:
                keep, drop = drop[:1], drop[1:]
            out.append((keep, drop))
        return out

    def _count(self):
        n = sum(len(d) for _k, d in self._picked())
        self.clean_btn.setEnabled(n > 0)
        self.clean_btn.setText(f"Supprimer les sons cochés ({n})" if n else "Supprimer les sons cochés")

    def clean(self):
        picked = self._picked()
        victims = [t for _k, d in picked for t in d]
        if not victims:
            return
        if QMessageBox.question(self, "Doublons", f"Supprimer {len(victims)} son(s) en double ?\nL'exemplaire gardé "
                                "prend leur place dans tes playlists.") != QMessageBox.Yes:
            return
        lib = self.api.lib
        for keep, drop in picked:  # le son gardé prend la place exacte des doublons dans les playlists
            gone = set(drop)
            for pl in lib.playlists:
                if not gone & set(pl["tracks"]):
                    continue
                order, put = [], any(k in pl["tracks"] for k in keep)
                for tid in pl["tracks"]:
                    if tid not in gone:
                        order.append(tid)
                    elif not put:
                        order.append(keep[0])
                        put = True
                lib.update_playlist(pl["id"], tracks=order)
        self.api.player.forget(set(victims))
        lib.remove_tracks(victims, delete_files=True)
        self.api.toast(f"{len(victims)} doublon(s) supprimé(s)")
        self.api.main.refresh_all()
        self.tree.clear()
        self.groups = []
        self.clean_btn.setEnabled(False)
        self.status.setText("Nettoyage terminé.")

