"""Activité Discord automatique : « Écoute 4tafy » (titre, artiste, progression) ou « Joue à 4tafy » quand rien ne
joue, avec un bouton « Télécharger 4tafy » vers le GitHub, que tes amis voient sur ton profil.

Passe par le canal local de l'application Discord de bureau (aucune donnée envoyée sur Internet par 4tafy).
Si Discord n'est pas lancé, 4tafy réessaie tout seul en silence. Désactivable dans Paramètres > Général.
"""
import json
import os
import struct
import threading
import time
import uuid

from PySide6.QtCore import QObject, QTimer

from .config import DISCORD_APP_ID
from .i18n import tr

GITHUB_URL = "https://github.com/1fame-lgtm/4tafy"


class DiscordIPC:
    """Client minimal du protocole Rich Presence de Discord (tuyau nommé local)."""

    def __init__(self, client_id):
        self.client_id = str(client_id)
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
            try:
                self.pipe = open(rf"\\?\pipe\discord-ipc-{i}", "r+b", buffering=0)
                break
            except OSError as e:
                last = e
        else:
            raise ConnectionError("Discord n'est pas lancé") from last
        self._send(0, {"v": 1, "client_id": self.client_id})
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


class DiscordPresence(QObject):
    """Tient l'activité Discord à jour : changement de son, pause, saut dans le morceau, et toutes les 15 s."""

    def __init__(self, window):
        super().__init__(window)
        self.w = window
        self.ipc = DiscordIPC(DISCORD_APP_ID) if DISCORD_APP_ID else None
        self.last_error = ""
        self._busy = False
        self._last_pos = 0
        self._shown = False
        p = window.player
        p.track_changed.connect(lambda _t: self.push())
        p.playing_changed.connect(lambda _p: self.push())
        self.timer = QTimer(self, interval=15000, timeout=self.push)
        self.seek_timer = QTimer(self, interval=1000, timeout=self._detect_seek)
        self.apply()

    @property
    def wanted(self):
        return bool(self.ipc) and bool(self.w.settings["discord_presence"])

    def apply(self):
        """À appeler quand le réglage change."""
        if self.wanted:
            self.timer.start()
            self.seek_timer.start()
            self.push()
        else:
            self.timer.stop()
            self.seek_timer.stop()
            if self._shown:
                self._send(None)

    def _detect_seek(self):
        p = self.w.player
        pos = p.mp.position()
        if p.is_playing() and abs(pos - self._last_pos - 1000) > 2500:
            self.push()                     # saut dans le morceau
        self._last_pos = pos

    def activity(self):
        p = self.w.player
        t = p.current
        buttons = [{"label": tr("Télécharger 4tafy")[:32], "url": GITHUB_URL}]
        if not t:
            return {"type": 0, "details": tr("Lecteur de musique gratuit"), "state": tr("PC et iPhone"),
                    "assets": {"large_text": "4tafy"}, "buttons": buttons}
        act = {"type": 2, "details": t["title"][:128] or "Sans titre",
               "state": (f"{tr('par')} {t['artist']}" if t.get("artist") else "4tafy")[:128],
               "assets": {"large_text": (t.get("album") or "4tafy")[:128]}, "buttons": buttons}
        if len(act["details"]) < 2:
            act["details"] += "  "
        if p.is_playing():
            now = time.time()
            pos = p.mp.position() / 1000
            dur = (p.mp.duration() / 1000) or t.get("duration") or 0
            rate = getattr(p, "rate", 1.0) or 1.0          # vitesse 1,25× : le son finit plus tôt
            act["timestamps"] = {"start": int((now - pos / rate) * 1000)}
            if dur:
                act["timestamps"]["end"] = int((now + (dur - pos) / rate) * 1000)
        else:
            act["state"] = (tr("En pause") + " · " + act["state"])[:128]
        return act

    def push(self):
        if self.wanted:
            self._send(self.activity())

    def _send(self, activity):
        if self.ipc is None or self._busy:
            return
        self._busy = True
        ipc = self.ipc

        def work():
            try:
                ipc.set_activity(activity)
                self._shown = activity is not None
                self.last_error = ""
            except Exception as e:      # Discord fermé ou pas installé : on réessaiera au prochain passage
                ipc.close()
                self.last_error = str(e)
            finally:
                self._busy = False

        threading.Thread(target=work, daemon=True).start()

    def shutdown(self):
        """À la fermeture : retire l'activité. Discord peut mettre du temps à répondre (ou ne jamais le faire) :
        on ne l'attend pas plus d'une seconde, sinon 4tafy restait bloqué à la fermeture."""
        self.timer.stop()
        self.seek_timer.stop()
        ipc, shown = self.ipc, self._shown
        self.ipc = None
        if ipc is None or ipc.pipe is None:
            return

        def bye():
            try:
                if shown:
                    ipc.set_activity(None)
            except Exception:
                pass
            ipc.close()

        t = threading.Thread(target=bye, daemon=True)
        t.start()
        t.join(1.0)
