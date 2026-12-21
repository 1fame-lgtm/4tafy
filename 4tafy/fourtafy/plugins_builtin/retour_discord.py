"""Plugin intégré 4tafy : RETOUR SON vers Discord (ou n'importe quelle autre sortie audio).

La musique en cours est envoyée EN DIRECT vers une deuxième sortie audio — par exemple
« CABLE Input (VB-Audio Virtual Cable) » — que Discord utilise comme micro. Tu continues
d'entendre la musique normalement (c'est le « retour »), et ce qui part sur Discord a son
propre volume, son propre panoramique stéréo et peut être passé en mono.

Le retour suit le lecteur tout seul : lecture, pause, déplacement dans le morceau, titre suivant.
"""
import numpy as np
from scipy import signal
from PySide6.QtCore import QIODevice, Qt, QTimer
from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QAudioSource, QMediaDevices, QMediaPlayer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout,
                               QWidget)

PLUGIN = {
    "id": "retour_discord",
    "name": "Retour son (Discord)",
    "type": "panel",
    "version": "1.0",
    "author": "4tafy",
    "description": "Envoie la musique en direct vers une 2e sortie audio (ex. câble virtuel pour Discord) avec "
                   "son propre volume, pan stéréo et mode mono, pendant que tu continues de l'entendre.",
}

SR = 44100
_panel = None


def panel(api):
    global _panel
    _panel = RetourPanel(api)
    return _panel


def stop():
    if _panel is not None:
        _panel.shutdown()


class _Stream(QIODevice):
    """La sortie « retour » vient lire ici : morceau décodé + volume / pan / mono, à la volée."""

    def __init__(self, owner):
        super().__init__()
        self.o = owner

    def readData(self, maxlen):
        frames = max(0, maxlen // 4)
        return self.o.render(frames)

    def writeData(self, data):
        return 0

    def bytesAvailable(self):
        return 1 << 20

    def isSequential(self):
        return True


class RetourPanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.player = api.player
        self.audio = None          # morceau en cours, décodé (n, 2) float32
        self.audio_tid = None
        self.pos = 0               # position de lecture du retour (échantillons)
        self.sink = None
        self.stream = None
        self._gains = (1.0, 1.0)   # gains G/D du bloc précédent (transitions sans clic)
        self._lim = 1.0            # (ancien limiteur simple, gardé pour le son de test)
        self.track_gain = 1.0      # mise à niveau automatique du titre en cours
        self._hp_sos = signal.butter(2, 40, "hp", fs=SR, output="sos")
        self._hp_zi = np.zeros((1, 2, 2))
        self._comp_zi = np.zeros(1)
        self._comp_gain = 1.0
        from fourtafy.studio_live import Limiter
        self._Limiter = Limiter
        self.limiter = Limiter(ceiling=0.89)  # -1 dB : marge pour le codec de Discord
        self.sent_peak = 0.0       # niveau envoyé vers le câble (pour le vumètre)
        self.recv_peak = 0.0       # niveau réellement reçu sur la sortie du câble (ce qu'entend Discord)
        self.test_left = 0         # échantillons restants du son de test
        self._test_phase = 0
        self.monitor = None
        self.monitor_io = None
        self._silent_for = 0.0
        self.loader = api.AudioLoader(self)
        self.loader.loaded.connect(self._on_loaded)
        self.loader.failed.connect(lambda msg: self._status(f"Son illisible : {msg}"))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(10)
        how = QLabel("Pour Discord : installe un câble audio virtuel (ex. « VB-Audio Virtual Cable », gratuit), "
                     "choisis « CABLE Input » ci-dessous, puis dans Discord → Paramètres → Voix et vidéo, "
                     "mets « CABLE Output » comme périphérique d'entrée.")
        how.setObjectName("sub")
        how.setWordWrap(True)
        lay.addWidget(how)

        row = QHBoxLayout()
        row.addWidget(QLabel("Envoyer vers"))
        self.device_box = QComboBox()
        self.device_box.setMinimumContentsLength(24)
        self.device_box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.device_box.currentIndexChanged.connect(self._device_changed)
        row.addWidget(self.device_box, 1)
        refresh = QPushButton("Actualiser")
        refresh.setObjectName("ghost")
        refresh.clicked.connect(self._fill_devices)
        row.addWidget(refresh)
        lay.addLayout(row)

        self.enabled = QCheckBox("Activer le retour son")
        self.enabled.toggled.connect(self._toggle)
        lay.addWidget(self.enabled)

        self.optimize = QCheckBox("Optimisé pour Discord : volume fort et constant, son plus dense (recommandé)")
        self.optimize.setChecked(api.load("optimize", True))
        self.optimize.toggled.connect(lambda v: (api.save("optimize", v), self._update_gain()))
        lay.addWidget(self.optimize)
        self.volume = api.ParamSlider("Volume du retour", 0, 200, 1, lambda v: f"{v:.0f} %")
        self.volume.default = 100
        self.volume.set_value(api.load("volume", 100))
        self.volume.changed.connect(lambda v: api.save("volume", v))
        lay.addWidget(self.volume)
        self.pan = api.ParamSlider("Pan stéréo du retour", -100, 100, 1, self._fmt_pan,
                                   tip="Place le son du retour à gauche ou à droite")
        self.pan.default = 0
        self.pan.set_value(api.load("pan", 0))
        self.pan.changed.connect(lambda v: api.save("pan", v))
        lay.addWidget(self.pan)
        self.pan_note = QLabel("ℹ Le vocal Discord transmet ton micro en MONO : le pan n'est pas entendu par tes amis "
                               "en vocal. Il fonctionne en partage d'écran (Go Live, stéréo) ou si tu écoutes le câble.")
        self.pan_note.setObjectName("small")
        self.pan_note.setWordWrap(True)
        lay.addWidget(self.pan_note)
        self.mono = QCheckBox("Mono (le pan est alors désactivé : tout le monde entend tout le morceau)")
        self.mono.setChecked(api.load("mono", False))
        self.mono.toggled.connect(lambda v: (api.save("mono", v), self.pan.setEnabled(not v)))
        lay.addWidget(self.mono)
        self.pan.setEnabled(not self.mono.isChecked())
        self.mute_local = QCheckBox("Ne plus entendre la musique chez moi (seulement sur Discord)")
        self.mute_local.setChecked(False)
        self.mute_local.toggled.connect(self._mute_local)
        lay.addWidget(self.mute_local)
        self.status = QLabel("")
        self.status.setObjectName("small")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

        # diagnostic : ce que 4tafy envoie / ce qui arrive vraiment au bout du câble (ce qu'entend Discord)
        diag = QHBoxLayout()
        diag.setSpacing(10)
        self.sent_bar, self.recv_bar = QProgressBar(), QProgressBar()
        for bar in (self.sent_bar, self.recv_bar):
            bar.setRange(0, 600)
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
        self.recv_label = QLabel("Reçu par Discord")
        diag.addWidget(QLabel("Envoyé par 4tafy"))
        diag.addWidget(self.sent_bar, 1)
        diag.addSpacing(10)
        diag.addWidget(self.recv_label)
        diag.addWidget(self.recv_bar, 1)
        self.test_btn = QPushButton("Son de test")
        self.test_btn.setObjectName("ghost")
        self.test_btn.setToolTip("Envoie un bip de 2 secondes dans le retour, même sans musique")
        self.test_btn.clicked.connect(self.play_test)
        diag.addWidget(self.test_btn)
        lay.addLayout(diag)
        self.diag = QLabel("")
        self.diag.setObjectName("small")
        self.diag.setWordWrap(True)
        lay.addWidget(self.diag)
        tips = QLabel("<b>Si tes amis n'entendent rien sur Discord</b> (Paramètres → Voix et vidéo) :<br>"
                      "• <b>Suppression du bruit : Aucune</b> (Krisp efface la musique, il la prend pour du bruit)<br>"
                      "• Désactive « Annulation de l'écho » et « Contrôle automatique du gain »<br>"
                      "• Sensibilité d'entrée : décoche « Déterminer automatiquement » et baisse le seuil au minimum<br>"
                      "• Tu ne t'entends jamais toi-même sur Discord : utilise « Vérifions ça » (test du micro) "
                      "ou demande à un ami")
        tips.setObjectName("sub")
        tips.setWordWrap(True)
        tips.setTextFormat(Qt.RichText)
        lay.addWidget(tips)
        self._meter_timer = QTimer(self, interval=100, timeout=self._meters)
        self._meter_timer.start()

        self.player.track_changed.connect(self._on_track)
        self.player.playing_changed.connect(lambda _p: self._refresh_status())
        self._sync_timer = QTimer(self, interval=300, timeout=self._sync)
        self._sync_timer.start()
        self._fill_devices()
        if api.load("enabled", False) and self.device_box.count():
            self.enabled.setChecked(True)
        self._refresh_status()

    # ------------------------------------------------------------------ interface
    @staticmethod
    def _fmt_pan(v):
        if abs(v) < 1:
            return "Centre"
        return f"Gauche {abs(v):.0f} %" if v < 0 else f"Droite {v:.0f} %"

    def _status(self, text):
        self.status.setText(text)

    def _refresh_status(self):
        if not self.enabled.isChecked():
            self._status("Retour son désactivé.")
            return
        t = self.player.current
        dev = self.device_box.currentText()
        if not t:
            self._status(f"Prêt — envoi vers « {dev} » dès que tu lances une musique.")
        else:
            state = "en cours" if self.player.is_playing() else "en pause"
            self._status(f"Envoi vers « {dev} » ({state}) : {t['title']}")

    def _fill_devices(self):
        saved = self.api.load("device", "")
        default = QMediaDevices.defaultAudioOutput().description()
        self.device_box.blockSignals(True)
        self.device_box.clear()
        for dev in QMediaDevices.audioOutputs():
            label = dev.description() + ("  (sortie actuelle)" if dev.description() == default else "")
            self.device_box.addItem(label, dev.description())
        # on propose d'abord un câble virtuel s'il y en a un
        idx = self.device_box.findData(saved)
        if idx < 0:
            idx = next((i for i in range(self.device_box.count())
                        if "cable" in self.device_box.itemData(i).lower() or "vb-audio" in self.device_box.itemData(i).lower()), 0)
        self.device_box.setCurrentIndex(idx)
        self.device_box.blockSignals(False)
        if self.enabled.isChecked():
            self._start_sink()

    def _device(self):
        name = self.device_box.currentData()
        return next((d for d in QMediaDevices.audioOutputs() if d.description() == name), None)

    def _device_changed(self, _i):
        self.api.save("device", self.device_box.currentData())
        if self.enabled.isChecked():
            self._start_sink()
        self._refresh_status()

    def _toggle(self, on):
        self.api.save("enabled", on)
        if on:
            dev = self._device()
            if dev is not None and dev.description() == QMediaDevices.defaultAudioOutput().description():
                self.api.toast("Attention : le retour part vers ta sortie actuelle (tu entendras le son en double)")
            self._start_sink()
            self._on_track(self.player.current)
        else:
            self._stop_sink()
            if self.mute_local.isChecked():
                self.mute_local.setChecked(False)
        self._refresh_status()

    def _mute_local(self, on):
        self.player.redirect("retour_discord_local", on and self.enabled.isChecked())

    # ------------------------------------------------------------------ sortie audio
    def _start_sink(self):
        self._stop_sink()
        dev = self._device()
        if dev is None:
            self._status("Aucune sortie audio trouvée.")
            return
        fmt = QAudioFormat()
        fmt.setSampleRate(SR)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Int16)
        self.stream = _Stream(self)
        self.stream.open(QIODevice.ReadOnly)
        self.sink = QAudioSink(dev, fmt, self)
        self.sink.setBufferSize(1024 * 4 * 4)   # ≈ 90 ms
        self.sink.start(self.stream)            # jamais suspendue : en pause elle reçoit du silence
        self._start_monitor(dev)

    def _start_monitor(self, out_dev):
        """Écoute l'autre bout du câble (ex. « CABLE Output ») pour vérifier que le son y arrive bien."""
        self._stop_monitor()
        name = out_dev.description()
        twin = name.replace("Input", "Output").replace("input", "output").split(" (")[0]
        dev = next((d for d in QMediaDevices.audioInputs() if d.description().startswith(twin)), None) \
            if twin != name.split(" (")[0] else None
        self.recv_label.setText(f"Reçu par Discord ({dev.description().split(' (')[0]})" if dev else
                                "Reçu par Discord (non mesurable)")
        self.recv_bar.setEnabled(dev is not None)
        if dev is None:
            return
        fmt = QAudioFormat()
        fmt.setSampleRate(SR)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Int16)
        if not dev.isFormatSupported(fmt):
            return
        self.monitor = QAudioSource(dev, fmt, self)
        self.monitor_io = self.monitor.start()

    def _stop_monitor(self):
        if self.monitor is not None:
            self.monitor.stop()
            self.monitor.deleteLater()
            self.monitor = None
            self.monitor_io = None

    def _stop_sink(self):
        self._stop_monitor()
        if self.sink is not None:
            self.sink.stop()
            self.sink.deleteLater()
            self.sink = None
        if self.stream is not None:
            self.stream.close()
            self.stream = None

    def render(self, frames):
        """Appelé par la carte son du retour : renvoie `frames` échantillons stéréo (int16)."""
        out = np.zeros((frames, 2), np.float32)
        a = self.audio
        if self.test_left > 0:  # bip de test (440 Hz, avec fondu) : fonctionne même sans musique
            n = min(frames, self.test_left)
            t = (self._test_phase + np.arange(n)) / SR
            env = np.minimum(1, np.minimum(t * 20, self.test_left / SR * 20 - np.arange(n) / SR * 20))
            out[:n] = (0.5 * np.sin(2 * np.pi * 440 * t) * np.clip(env, 0, 1))[:, None]
            self._test_phase += n
            self.test_left -= n
        elif a is not None and self.player.is_playing() and self.audio_tid == self.player.current_id:
            chunk = a[self.pos: self.pos + frames]
            n = len(chunk)
            self.pos += n
            if n:
                x = chunk.astype(np.float32)
                if self.mono.isChecked():
                    m = x.mean(axis=1, keepdims=True)
                    x = np.repeat(m, 2, axis=1)
                theta = (self.pan.value() / 100 + 1) * np.pi / 4      # panoramique à puissance constante
                vol = self.volume.value() / 100
                gl = min(1.0, np.sqrt(2) * np.cos(theta)) * vol
                gr = min(1.0, np.sqrt(2) * np.sin(theta)) * vol
                if self.optimize.isChecked():
                    gl, gr = gl * self.track_gain, gr * self.track_gain
                ramp = np.linspace(0, 1, n, dtype=np.float32)
                pl, pr = self._gains
                x[:, 0] *= pl + (gl - pl) * ramp
                x[:, 1] *= pr + (gr - pr) * ramp
                self._gains = (gl, gr)
                if self.optimize.isChecked():
                    x = self._discord_chain(x)
                out[:n] = x
        # vrai limiteur à anticipation : jamais de saturation, sans « pompage »
        if frames:
            out = self.limiter.process(out.astype(np.float32))
        self.sent_peak = max(self.sent_peak * 0.7, float(np.abs(out).max()) if frames else 0.0)
        return (np.clip(out, -1, 1) * 32767).astype("<i2").tobytes()

    def _discord_chain(self, x):
        """Coupe des sub-basses inaudibles sur Discord + compression douce (son dense et constant)."""
        x, self._hp_zi = signal.sosfilt(self._hp_sos, x, axis=0, zi=self._hp_zi)
        mono = np.abs(x.mean(axis=1))
        a = np.exp(-1 / (SR * 0.03))
        env, self._comp_zi = signal.lfilter([1 - a], [1, -a], mono, zi=self._comp_zi)
        thr, ratio = 10 ** (-18 / 20), 3.0          # au-dessus de -18 dB, ratio 3:1
        over = np.maximum(env / thr, 1.0)
        gain = over ** (1 / ratio - 1) * 1.9       # + rattrapage de niveau (fort par défaut)
        return (x * gain[:, None]).astype(np.float32)

    def _update_gain(self):
        """Mise à niveau automatique du titre : tous les morceaux sortent aussi fort."""
        a = self.audio
        self.track_gain = 1.0
        if a is None or not self.optimize.isChecked():
            return
        hop = int(SR * 0.05)
        n = len(a) // hop
        if n < 4:
            return
        rms = np.sqrt(np.mean(a[: n * hop].reshape(n, hop, 2) ** 2, axis=(1, 2)))
        active = rms[rms > 10 ** (-45 / 20)]
        if len(active):
            level = 20 * np.log10(np.sqrt(np.mean(active ** 2)))
            self.track_gain = float(10 ** (np.clip(-12 - level, -6, 12) / 20))

    def play_test(self):
        if not self.enabled.isChecked():
            self.enabled.setChecked(True)
        self._test_phase = 0
        self.test_left = 2 * SR

    def _meters(self):
        if self.monitor_io is not None:
            data = bytes(self.monitor_io.readAll())
            if data:
                x = np.frombuffer(data[: len(data) // 4 * 4], dtype="<i2")
                self.recv_peak = max(self.recv_peak * 0.7, float(np.abs(x).max()) / 32768 if len(x) else 0.0)
            else:
                self.recv_peak *= 0.7
        else:
            self.recv_peak *= 0.7
        self.sent_peak *= 0.85
        to_bar = lambda v: int(max(0.0, 60 + 20 * np.log10(max(v, 1e-6))) * 10)
        self.sent_bar.setValue(to_bar(self.sent_peak))
        self.recv_bar.setValue(to_bar(self.recv_peak))
        if not self.enabled.isChecked():
            self.diag.setText("")
            return
        sending = self.sent_peak > 0.01
        if sending and self.monitor is not None and self.recv_peak < 0.003:
            self._silent_for += 0.1
        else:
            self._silent_for = 0.0
        if self._silent_for > 2.0:
            self.diag.setText("⚠ 4tafy envoie le son mais rien n'arrive au bout du câble : dans Windows (Paramètres → "
                              "Son), vérifie que « CABLE Input » et « CABLE Output » sont activés, puis clique sur "
                              "Actualiser.")
        elif sending and self.recv_peak > 0.003:
            self.diag.setText("✔ Le son arrive bien sur le câble. Si tes amis n'entendent rien, c'est un réglage de "
                              "Discord (voir ci-dessous).")
        elif not sending and not self.player.is_playing() and self.test_left <= 0:
            self.diag.setText("Lance une musique (ou clique sur « Son de test ») pour vérifier que le son arrive.")

    # ------------------------------------------------------------------ suivi du lecteur
    def _on_track(self, t):
        if not self.enabled.isChecked():
            return
        if not t or not t.get("path"):
            self.audio, self.audio_tid = None, None
            return
        if t["id"] != self.audio_tid:
            self.audio, self.audio_tid = None, t["id"]
            self._status(f"Préparation du retour : {t['title']}…")
            self.loader.load(t["path"])

    def _on_loaded(self, audio):
        if self.audio_tid == self.player.current_id:
            self.audio = audio
            self._update_gain()
            self._sync(force=True)
            self._refresh_status()

    def _sync(self, force=False):
        """Recale le retour sur le lecteur (déplacement dans le morceau, petite dérive)."""
        if self.audio is None or not self.enabled.isChecked():
            return
        target = int(self.player.mp.position() / 1000 * SR)
        if force or abs(self.pos - target) > int(0.12 * SR) or self.player.mp.playbackState() != QMediaPlayer.PlayingState:
            self.pos = max(0, min(target, len(self.audio)))

    def shutdown(self):
        self._sync_timer.stop()
        self._meter_timer.stop()
        self._stop_sink()
        if self.mute_local.isChecked():
            self.player.redirect("retour_discord_local", False)
