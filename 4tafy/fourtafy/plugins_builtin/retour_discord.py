"""Plugin intégré 4tafy : RETOUR SON vers Discord (ou n'importe quelle autre sortie audio).

Ce que tu entends est envoyé EN DIRECT vers une deuxième sortie audio — par exemple « CABLE Input (VB-Audio Virtual
Cable) » — que Discord utilise comme micro, avec son propre volume, son propre panoramique et un mode mono.

Le retour est branché sur la chaîne du son (live_tap.taps) : tes amis entendent exactement la même chose que toi
(égaliseur, scène, karaoké, vitesse, Mode DJ). Il est joué dans le fil audio : il ne se coupe pas quand l'interface
est occupée. Les deux cartes son n'ont pas tout à fait la même horloge : une petite réserve, lue très légèrement plus
ou moins vite, absorbe l'écart sans saut.
"""
import numpy as np
from scipy import signal
from PySide6.QtCore import Qt, QTimer
from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices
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

from fourtafy import live_tap

SR = live_tap.SR        # 48 kHz : la fréquence de la chaîne en direct
TARGET = int(0.12 * SR) # réserve visée entre les deux sorties
_panel = None


def panel(api):
    global _panel
    _panel = RetourPanel(api)
    return _panel


def stop():
    if _panel is not None:
        _panel.shutdown()


class RetourPanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.player = api.player
        self.open = False          # la 2e sortie est ouverte
        self._float_out = True     # format de la sortie (choisi par le fil audio)
        self._fifo = np.zeros((0, 2), np.float32)   # ce qu'on entend, en attente d'être envoyé (fil audio)
        self._frac = 1.0
        self._filling = True
        self._gains = (0.0, 0.0)   # gains G/D du bloc précédent (transitions sans clic)
        self._hp_sos = signal.butter(2, 40, "hp", fs=SR, output="sos")
        self._hp_zi = np.zeros((1, 2, 2))
        self._comp_zi = np.zeros(1)
        self._level = None         # niveau moyen du titre en cours, pour la mise à niveau automatique
        self._auto = 1.0
        from fourtafy.studio_live import Limiter
        self.limiter = Limiter(ceiling=0.89)  # -1 dB : marge pour le codec de Discord
        self.sent_peak = 0.0       # niveau envoyé vers le câble (pour le vumètre)
        self.recv_peak = 0.0       # niveau réellement reçu sur la sortie du câble (ce qu'entend Discord)
        self.test_left = 0         # échantillons restants du son de test
        self._test_phase = 0
        self.monitor = None
        self.monitor_io = None
        self._silent_for = 0.0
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

        self.optimize = QCheckBox("Optimisé pour Discord : volume fort et constant (recommandé)")
        self.optimize.setChecked(api.load("optimize", True))
        self.optimize.toggled.connect(lambda v: (api.save("optimize", v), self._read()))
        lay.addWidget(self.optimize)
        self.volume = api.ParamSlider("Volume du retour", 0, 200, 1, lambda v: f"{v:.0f} %")
        self.volume.default = 100
        self.volume.set_value(api.load("volume", 100))
        self.volume.changed.connect(lambda v: (api.save("volume", v), self._read()))
        lay.addWidget(self.volume)
        self.pan = api.ParamSlider("Pan stéréo du retour", -100, 100, 1, self._fmt_pan,
                                   tip="Place le son du retour à gauche ou à droite")
        self.pan.default = 0
        self.pan.set_value(api.load("pan", 0))
        self.pan.changed.connect(lambda v: (api.save("pan", v), self._read()))
        lay.addWidget(self.pan)
        self.pan_note = QLabel("Le vocal Discord transmet ton micro en MONO : le pan n'est pas entendu par tes amis "
                               "en vocal. Il fonctionne en partage d'écran (Go Live, stéréo) ou si tu écoutes le câble.")
        self.pan_note.setObjectName("small")
        self.pan_note.setWordWrap(True)
        lay.addWidget(self.pan_note)
        self.mono = QCheckBox("Mono (le pan est alors désactivé : tout le monde entend tout le morceau)")
        self.mono.setChecked(api.load("mono", False))
        self.mono.toggled.connect(lambda v: (api.save("mono", v), self.pan.setEnabled(not v), self._read()))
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
        lay.addLayout(diag)
        lay.addWidget(self.test_btn, 0, Qt.AlignLeft)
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
        self._read()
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

    def _read(self):
        """Copie les réglages : le fil audio ne lit jamais les curseurs lui-même."""
        theta = (self.pan.value() / 100 + 1) * np.pi / 4      # panoramique à puissance constante
        self._mono = self.mono.isChecked()
        if self._mono:
            theta = np.pi / 4
        vol = self.volume.value() / 100
        self._goal = (min(1.0, np.sqrt(2) * np.cos(theta)) * vol, min(1.0, np.sqrt(2) * np.sin(theta)) * vol)
        self._opt = self.optimize.isChecked()

    def _same_output(self):
        """Vrai si la sortie choisie est celle qu'on écoute déjà : on entendrait tout en double."""
        from fourtafy.audio_out import output_device
        dev = self._device()
        return dev is not None and dev.id() == output_device().id()

    def _toggle(self, on):
        if on and (self._device() is None or self._same_output()):
            self.enabled.setChecked(False)
            self._status("Choisis d'abord une autre sortie que celle que tu écoutes (par exemple un câble virtuel).")
            self.api.toast("Retour son : choisis une autre sortie que la tienne")
            return
        self.api.save("enabled", on)
        if on:
            self._start_sink()
        else:
            if self.mute_local.isChecked():
                self.mute_local.setChecked(False)
            self._stop_sink()
        self._refresh_status()

    def _mute_local(self, on):
        live_tap.local_mute = bool(on and self.enabled.isChecked())
        if on and not self.enabled.isChecked():
            self.mute_local.setChecked(False)
            self.api.toast("Active d'abord le retour son")

    # ------------------------------------------------------------------ sortie audio
    def _start_sink(self):
        dev = self._device()
        if dev is None:
            self._stop_sink()
            self._status("Aucune sortie audio trouvée.")
            return
        if self._same_output():
            self.enabled.setChecked(False)
            return
        self._filling = True
        if self._tap not in live_tap.taps:
            live_tap.taps.append(self._tap)
        live_tap.route(self.player)
        live_tap.open_sink(self, dev)
        self.open = True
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
        if self._tap in live_tap.taps:
            live_tap.taps.remove(self._tap)
            live_tap.route(self.player)
        if self.open:
            live_tap.close_sink(self)
            self.open = False

    # les deux méthodes suivantes tournent dans le même fil audio : pas besoin de verrou
    def _tap(self, x):
        """Reçoit ce qu'on entend, bloc par bloc."""
        if len(self._fifo) > SR:                   # la 2e sortie ne lit plus : on ne garde que le plus récent
            self._fifo = self._fifo[-TARGET:]
        self._fifo = np.concatenate([self._fifo, x])

    def _pull(self, frames):
        """Lit la réserve à peine plus ou moins vite pour qu'elle garde la même taille."""
        have = len(self._fifo)
        if self._filling:
            if have < TARGET:
                return None
            self._fifo, self._frac, self._filling = self._fifo[-TARGET:], 1.0, False
            have = TARGET
            fresh = True
        else:
            fresh = False
        rate = 1.0 + float(np.clip((have - TARGET) / SR * 0.05, -0.003, 0.003))
        if have < frames * rate + 4:               # réserve vide : on s'éteint sans clic et on la reconstitue
            self._filling = True
            tail = self._fifo[: frames]
            out = np.zeros((frames, 2), np.float32)
            out[:len(tail)] = tail * np.linspace(1, 0, len(tail), dtype=np.float32)[:, None]
            self._fifo = np.zeros((0, 2), np.float32)
            return out
        from fourtafy.studio_live import _frac
        out = _frac(self._fifo, self._frac + np.arange(frames) * rate).astype(np.float32)
        end = self._frac + frames * rate
        cut = max(0, int(end) - 1)
        self._fifo, self._frac = self._fifo[cut:], end - cut
        if fresh:
            k = min(frames, 512)
            out[:k] *= np.linspace(0, 1, k, dtype=np.float32)[:, None]
        return out

    def _render(self, frames):
        """Appelé par la 2e sortie : les `frames` prochains échantillons."""
        out = np.zeros((frames, 2), np.float32)
        x = self._pull(frames) if frames else None
        if self.test_left > 0:  # bip de test (440 Hz, avec fondu) : marche même sans musique
            n = min(frames, self.test_left)
            t = (self._test_phase + np.arange(n)) / SR
            env = np.minimum(1, np.minimum(t * 20, self.test_left / SR * 20 - np.arange(n) / SR * 20))
            out[:n] = (0.5 * np.sin(2 * np.pi * 440 * t) * np.clip(env, 0, 1))[:, None]
            self._test_phase += n
            self.test_left -= n
        elif x is not None:
            if self._mono:
                x = np.repeat(x.mean(axis=1, keepdims=True), 2, axis=1)
            gl, gr = self._goal
            if self._opt:
                self._follow(x)
                gl, gr = gl * self._auto, gr * self._auto
            ramp = np.linspace(0, 1, frames, dtype=np.float32)
            pl, pr = self._gains
            x = np.stack([x[:, 0] * (pl + (gl - pl) * ramp), x[:, 1] * (pr + (gr - pr) * ramp)], axis=1)
            self._gains = (gl, gr)
            out = self._discord_chain(x) if self._opt else x
        if frames:              # limiteur à anticipation : jamais de saturation, sans « pompage »
            out = self.limiter.process(out.astype(np.float32))
        self.sent_peak = max(self.sent_peak * 0.7, float(np.abs(out).max()) if frames else 0.0)
        if self._float_out:
            return out.astype("<f4").tobytes()
        return (np.clip(out, -1, 1) * 32767).astype("<i2").tobytes()

    def _follow(self, x):
        """Mise à niveau automatique : tous les morceaux partent aussi fort, sans que le volume « respire »."""
        p = float(np.mean(x ** 2))
        if p > 10 ** (-4.5):
            if self._level is None:
                self._level, self._heard = p, 0.0
            self._heard += len(x) / SR
            a = np.exp(-len(x) / SR / min(12.0, 0.4 + self._heard))    # rapide au début du titre, puis très lent
            self._level = a * self._level + (1 - a) * p
            goal = 10 ** (float(np.clip(-14 - 10 * np.log10(self._level), -6, 12)) / 20)
            self._auto += 0.08 * (goal - self._auto)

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

    def play_test(self):
        if not self.enabled.isChecked():
            self.enabled.setChecked(True)
        if not self.enabled.isChecked():
            return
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
            self.diag.setText("4tafy envoie le son mais rien n'arrive au bout du câble : dans Windows (Paramètres → "
                              "Son), vérifie que « CABLE Input » et « CABLE Output » sont activés, puis clique sur "
                              "Actualiser.")
        elif sending and self.recv_peak > 0.003:
            self.diag.setText("Le son arrive bien sur le câble. Si tes amis n'entendent rien, c'est un réglage de "
                              "Discord (voir ci-dessous).")
        elif not sending and not self.player.is_playing() and self.test_left <= 0:
            self.diag.setText("Lance une musique (ou clique sur « Son de test ») pour vérifier que le son arrive.")

    def _on_track(self, _t):
        self._level = None          # nouveau titre : on remesure son niveau
        self._refresh_status()

    def shutdown(self):
        self._meter_timer.stop()
        live_tap.local_mute = False
        self._stop_sink()
