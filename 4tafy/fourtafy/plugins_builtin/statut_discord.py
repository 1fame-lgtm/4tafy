"""Plugin intégré 4tafy : STATUT DISCORD — affiche « Écoute : Titre — Artiste » sur ton profil Discord,
avec la barre de progression (Rich Presence, via le canal local de l'application Discord).

Discord demande un « identifiant d'application » : crée gratuitement une application nommée « 4tafy »
sur discord.com/developers/applications et colle son Application ID dans le plugin.
"""
import json
import os
import struct
import threading
import time
import uuid

from PySide6.QtCore import QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

PLUGIN = {
    "id": "statut_discord",
    "name": "Statut Discord",
    "type": "panel",
    "version": "1.0",
    "author": "4tafy",
    "description": "Affiche « Écoute : Titre — Artiste » sur ton profil Discord avec la progression du morceau "
                   "(Rich Presence).",
}

_panel = None


def panel(api):
    global _panel
    _panel = DiscordPanel(api)
    return _panel


def stop():
    if _panel is not None:
        _panel.shutdown()


class DiscordIPC:
    """Client minimal du protocole Rich Presence de Discord (tuyau nommé local, aucune donnée sur Internet)."""

    def __init__(self, client_id):
        self.client_id = client_id
        self.pipe = None
        self.lock = threading.Lock()

    def _send(self, op, payload):
        data = json.dumps(payload).encode("utf-8")
        self.pipe.write(struct.pack("<II", op, len(data)) + data)
        self.pipe.flush()

    def _recv(self):
        head = self.pipe.read(8)
        if len(head) < 8:
            raise ConnectionError("Discord a fermé la connexion")
        op, length = struct.unpack("<II", head)
        return op, json.loads(self.pipe.read(length).decode("utf-8"))

    def connect(self):
        last = None
        for i in range(10):
            path = rf"\\?\pipe\discord-ipc-{i}"
            try:
                self.pipe = open(path, "r+b", buffering=0)
                break
            except OSError as e:
                last = e
        else:
            raise ConnectionError("Discord n'est pas lancé (application de bureau)") from last
        self._send(0, {"v": 1, "client_id": str(self.client_id)})
        op, data = self._recv()
        if data.get("evt") == "ERROR" or op == 2:
            self.close()
            raise ConnectionError(data.get("data", {}).get("message") or data.get("message") or "refusé par Discord")
        return data.get("data", {}).get("user", {}).get("username", "")

    def set_activity(self, activity):
        with self.lock:
            if self.pipe is None:
                self.connect()
            self._send(1, {"cmd": "SET_ACTIVITY", "args": {"pid": os.getpid(), "activity": activity},
                           "nonce": str(uuid.uuid4())})
            _op, data = self._recv()
            if data.get("evt") == "ERROR":
                raise ConnectionError(data.get("data", {}).get("message", "erreur Discord"))

    def close(self):
        try:
            if self.pipe:
                self.pipe.close()
        except OSError:
            pass
        self.pipe = None


class DiscordPanel(QWidget):
    result = Signal(str)

    def __init__(self, api):
        super().__init__()
        self.api = api
        self.ipc = None
        self.result.connect(self._status)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(10)
        how = QLabel("1. Ouvre discord.com/developers/applications → « New Application » → nomme-la <b>4tafy</b>.<br>"
                     "2. Copie l'<b>Application ID</b> et colle-le ci-dessous.<br>"
                     "3. Dans Discord : Paramètres → Confidentialité de l'activité → active le partage de ton activité.")
        how.setObjectName("sub")
        how.setWordWrap(True)
        lay.addWidget(how)
        row = QHBoxLayout()
        row.addWidget(QLabel("Application ID"))
        self.app_id = QLineEdit(api.load("app_id", ""))
        self.app_id.setPlaceholderText("ex. 1234567890123456789")
        self.app_id.editingFinished.connect(lambda: api.save("app_id", self.app_id.text().strip()))
        row.addWidget(self.app_id, 1)
        portal = QPushButton("Ouvrir le portail Discord")
        portal.setObjectName("ghost")
        portal.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://discord.com/developers/applications")))
        row.addWidget(portal)
        lay.addLayout(row)
        self.enabled = QCheckBox("Afficher ce que j'écoute sur mon profil Discord")
        self.enabled.toggled.connect(self._toggle)
        lay.addWidget(self.enabled)
        self.status = QLabel("")
        self.status.setObjectName("small")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        api.player.track_changed.connect(lambda _t: self._push())
        api.player.playing_changed.connect(lambda _p: self._push())
        self.timer = QTimer(self, interval=15000, timeout=self._push)  # garde le statut à jour (sauts, pauses)
        self._last_pos = 0
        self._seek_timer = QTimer(self, interval=1000, timeout=self._detect_seek)
        if api.load("enabled", False) and self.app_id.text().strip():
            self.enabled.setChecked(True)

    def _status(self, text):
        self.status.setText(text)

    def _toggle(self, on):
        self.api.save("enabled", on)
        self.api.save("app_id", self.app_id.text().strip())
        if on:
            if not self.app_id.text().strip().isdigit():
                self.enabled.setChecked(False)
                return self._status("Colle d'abord l'Application ID de ton application Discord (que des chiffres).")
            self.ipc = DiscordIPC(self.app_id.text().strip())
            self.timer.start()
            self._seek_timer.start()
            self._push()
        else:
            self.timer.stop()
            self._seek_timer.stop()
            self._send(None)
            self._status("Statut désactivé.")

    def _detect_seek(self):
        pos = self.api.player.mp.position()
        if abs(pos - self._last_pos - 1000) > 2500 and self.api.player.is_playing():
            self._push()  # l'utilisateur s'est déplacé dans le morceau
        self._last_pos = pos

    def _activity(self):
        p = self.api.player
        t = p.current
        if not t:
            return None
        act = {"type": 2, "details": t["title"][:128],
               "state": (f"par {t['artist']}" if t["artist"] else "4tafy")[:128],
               "assets": {"large_text": (t.get("album") or "4tafy")[:128]}}
        if p.is_playing():
            now = time.time()
            pos = p.mp.position() / 1000
            dur = (p.mp.duration() / 1000) or t.get("duration") or 0
            act["timestamps"] = {"start": int((now - pos) * 1000)}
            if dur:
                act["timestamps"]["end"] = int((now - pos + dur) * 1000)
        else:
            act["state"] = ("En pause — " + act["state"])[:128]
        return act

    def _push(self):
        if self.enabled.isChecked():
            self._send(self._activity())

    def _send(self, activity):
        ipc = self.ipc
        if ipc is None:
            return

        def work():
            try:
                ipc.set_activity(activity)
                if activity:
                    self.result.emit(f"✔ Statut affiché sur Discord : {activity['details']}")
            except Exception as e:
                ipc.close()
                self.result.emit(f"Discord : {e}. Lance l'application Discord de bureau (le statut réessaiera tout seul).")

        threading.Thread(target=work, daemon=True).start()

    def shutdown(self):
        self.timer.stop()
        self._seek_timer.stop()
        if self.ipc:
            try:
                self.ipc.set_activity(None)
            except Exception:
                pass
            self.ipc.close()
