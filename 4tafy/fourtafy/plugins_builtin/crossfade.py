"""Plugin intégré 4tafy : MODE DJ / CROSSFADE AUTO — enchaîne les titres d'une playlist en fondu,
comme un DJ : le titre suivant démarre pendant que le précédent s'efface."""
import math
import time

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import QCheckBox, QLabel, QVBoxLayout, QWidget

PLUGIN = {
    "id": "crossfade",
    "name": "Mode DJ / Crossfade",
    "type": "panel",
    "version": "1.0",
    "author": "4tafy",
    "description": "Enchaîne automatiquement les titres en fondu enchaîné, comme un DJ : le suivant démarre pendant "
                   "que le précédent s'efface. Durée du fondu réglable.",
}

_panel = None


def panel(api):
    global _panel
    _panel = CrossfadePanel(api)
    return _panel


def stop():
    if _panel is not None:
        _panel.shutdown()


class CrossfadePanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.player = api.player
        self.b = QMediaPlayer(self)            # 2e lecteur : joue le début du titre suivant pendant le fondu
        self.b_out = QAudioOutput(self)
        self.b.setAudioOutput(self.b_out)
        from fourtafy.audio_out import bind
        bind(self.b_out)
        self.fading = False
        self.handover = False
        self.next_tid = None
        self.t0 = 0.0
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(10)
        self.enabled = QCheckBox("Enchaîner les titres en fondu (mode DJ)")
        self.enabled.setChecked(api.load("enabled", False))
        self.enabled.toggled.connect(lambda v: (api.save("enabled", v), self._cancel()))
        lay.addWidget(self.enabled)
        self.length = api.ParamSlider("Durée du fondu", 1, 12, 0.5, lambda v: f"{v:.1f} s")
        self.length.default = 6.0
        self.length.set_value(api.load("length", 6.0))
        self.length.changed.connect(lambda v: api.save("length", v))
        lay.addWidget(self.length)
        self.status = QLabel("")
        self.status.setObjectName("small")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        note = QLabel("Fonctionne avec les playlists, la file d'attente et « Répéter tout ». Ignoré en « Répéter ce "
                      "titre » et quand un plugin joue lui-même le son (égaliseur en direct).")
        note.setObjectName("small")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.player.track_changed.connect(self._on_track)
        self.player.mp.mediaStatusChanged.connect(lambda _s: self._try_handover())
        self.timer = QTimer(self, interval=50, timeout=self._tick)
        self.timer.start()

    def _next_track(self):
        p = self.player
        if p.repeat == 2:
            return None
        if p.index + 1 < len(p.queue):
            return p.lib.get(p.queue[p.index + 1])
        if p.repeat == 1 and p.queue:
            return p.lib.get(p.queue[0])
        return None

    def _tick(self):
        p = self.player
        if not self.enabled.isChecked() or p._redirects:
            return
        if self.fading:
            f = min(1.0, (time.time() - self.t0) / self.fade_len)
            base = p.effective_volume()
            p.out.setVolume(base * math.cos(f * math.pi / 2))     # fondu à puissance constante
            self.b_out.setVolume(base * math.sin(f * math.pi / 2))
            if not p.is_playing() and not self.handover:
                # fin du titre = le lecteur s'arrête un instant avant de passer au suivant : ce n'est pas une pause
                ending = p.mp.mediaStatus() == QMediaPlayer.EndOfMedia or p.mp.duration() - p.mp.position() < 800
                if not ending:
                    self._cancel()                                  # vraie pause pendant le fondu
            return
        if not p.is_playing():
            return
        dur, pos = p.mp.duration(), p.mp.position()
        fade = self.length.value()
        nxt = self._next_track()
        if dur <= 0 or not nxt or dur < fade * 3000 or not nxt.get("path"):
            return
        if dur - pos <= fade * 1000 and dur - pos > 300:
            self.next_tid = nxt["id"]
            self.fade_len = max(0.3, (dur - pos) / 1000)
            self.b.setSource(QUrl.fromLocalFile(nxt["path"]))
            self.b_out.setVolume(0.0)
            self.b.play()
            self.t0 = time.time()
            self.fading = True
            self.status.setText(f"Fondu vers « {nxt['title']} »…")

    def _on_track(self, t):
        if not self.fading:
            return
        if t and t["id"] == self.next_tid:
            self.handover = True        # le lecteur principal passe au titre suivant : on reprend au même endroit
            self._try_handover()
        else:
            self._cancel()              # saut manuel pendant le fondu

    def _try_handover(self):
        p = self.player
        if not self.handover or p.mp.duration() <= 0:
            return
        if p.mp.mediaStatus() not in (QMediaPlayer.LoadedMedia, QMediaPlayer.BufferedMedia, QMediaPlayer.BufferingMedia):
            return
        p.mp.setPosition(self.b.position() + 80)
        self.handover = False
        QTimer.singleShot(120, self._finish)

    def _finish(self):
        self.b.stop()
        self.fading = False
        self.player._apply_output()   # volume normal du lecteur principal
        self.status.setText("Enchaînement terminé.")

    def _cancel(self):
        if self.fading or self.handover:
            self.b.stop()
            self.fading = self.handover = False
            self.player._apply_output()
            self.status.setText("")

    def shutdown(self):
        self.timer.stop()
        self._cancel()
