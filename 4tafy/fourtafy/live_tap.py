"""« Lecteur fantôme » pour les plugins en direct.

Il suit le lecteur principal (titre en cours, position, pause) et décode le morceau en mémoire :
- analyse : peek(n) donne les échantillons qui sont en train d'être entendus (visualiseur…) ;
- sortie : start_output(traitement) joue le son lui-même, traité bloc par bloc (karaoké, effets intégrés…),
  pendant que le lecteur principal se tait (Player.redirect).

Le son des sorties est calculé dans un FIL AUDIO à part : si l'interface est occupée un instant (page qui se
charge, paroles animées…), le son ne se coupe pas. Le morceau est décodé en flux (il joue dès ses premières
secondes, le suivant est préparé à l'avance) et le son ne saute jamais tout seul : c'est le lecteur principal,
muet, qui se recale sur ce qu'on entend.
"""
import sys
import time

import numpy as np
from PySide6.QtCore import QIODevice, QObject, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat, QAudioSink, QMediaPlayer

from .audio_out import read_pcm
from .player import REPEAT_ALL, REPEAT_ONE

# Qualité : la chaîne en direct tourne à 48 kHz en virgule flottante (32 bits), le format natif de Windows et
# de la plupart des cartes son : pas de conversion de fréquence en plus (l'Opus de YouTube est déjà en 48 kHz),
# pas d'arrondi en 16 bits. Repli en 16 bits seulement si la sortie refuse le format flottant.
SR = 48000
BUFFER = 4096          # réserve de la sortie : 85 ms
JUMP_FADE = 256        # fondu d'un recalage (6 ms)

# Sorties en direct en cours (effets intégrés, karaoké…) et effets intégrés au lecteur (mode scène, égaliseur) :
# ces derniers s'appliquent, dans l'ordre, à la fin de CHAQUE sortie en direct. Si aucun effet de la page Effets
# ne joue déjà le son, une seule sortie « intégrée » le joue pour eux : jamais de son en double.
outputs = set()        # TrackShadow qui jouent le son en ce moment
listeners = []         # appelés quand cet ensemble change
effects = []           # [(ordre, effet)] ; effet.active() -> bool, effet.process(shadow, bloc) -> bloc
hq_wanted = None       # fn() -> bool : sortie haute qualité (tous les sons passent par la chaîne 4tafy)
crossfade = 0.0        # fondu enchaîné entre deux sons (s, 0 = aucun) : réglé par le Mode DJ
trim_gaps = True       # … en sautant les blancs de fin et de début
pitch = 0.0            # tonalité de l'écoute, en demi-tons (mode karaoké)
taps = []              # fn(bloc) : reçoivent une copie de ce qu'on entend, à plein volume (retour Discord)
local_mute = False     # le son part seulement vers `taps`


def _outputs_changed():
    for fn in list(listeners):
        fn()


def add_effect(fx, order):
    effects.append((order, fx))
    effects.sort(key=lambda e: e[0])


def remove_effect(fx):
    effects[:] = [e for e in effects if e[1] is not fx]


_builtin = None


class _Hub(QObject):
    """Vit dans le fil audio : y crée, relance et arrête les sorties (QAudioSink + source de données)."""

    def __init__(self):
        super().__init__()
        self.sinks = {}

    @Slot(object, object)
    def open(self, shadow, device):
        self.close(shadow)
        fmt = QAudioFormat()
        fmt.setSampleRate(SR)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Float)
        if not device.isFormatSupported(fmt):
            fmt.setSampleFormat(QAudioFormat.Int16)
        shadow._float_out = fmt.sampleFormat() == QAudioFormat.Float
        bpf = fmt.bytesPerFrame()
        dev = _Pull(shadow._render, bpf)
        dev.open(QIODevice.ReadOnly)
        sink = QAudioSink(device, fmt)
        sink.setBufferSize(BUFFER * bpf)
        sink.start(dev)
        self.sinks[id(shadow)] = (sink, dev)

    @Slot(object)
    def close(self, shadow):
        pair = self.sinks.pop(id(shadow), None)
        if pair:
            sink, dev = pair
            sink.stop()
            dev.close()
            sink.deleteLater()
            dev.deleteLater()

    @Slot()
    def close_all(self):
        for key in list(self.sinks):
            sink, dev = self.sinks.pop(key)
            sink.stop()
            dev.close()


class _HubPort(QObject):
    """Côté interface : envoie les demandes au fil audio sans jamais l'attendre."""
    open = Signal(object, object)
    close = Signal(object)
    close_all = Signal()


_thread = None
_hub = None
_port = None


def _audio_port():
    global _thread, _hub, _port
    if _port is None:
        _thread = QThread()
        _thread.setObjectName("4tafy-audio")
        _hub = _Hub()
        _hub.moveToThread(_thread)
        _port = _HubPort()
        _port.open.connect(_hub.open)
        _port.close.connect(_hub.close)
        _port.close_all.connect(_hub.close_all)
        _thread.start(QThread.TimeCriticalPriority)
        # le fil audio récupère la main plus vite quand l'interface calcule en Python (5 ms par défaut)
        sys.setswitchinterval(min(sys.getswitchinterval(), 0.002))
    return _port


def _stop_thread():
    global _thread, _hub, _port
    if _thread is not None:
        _port.close_all.emit()
        _thread.quit()
        _thread.wait(1500)
        _thread = _hub = _port = None


def route(player=None):
    """À appeler quand un effet intégré s'allume ou s'éteint : la sortie intégrée joue le son seulement si un
    effet intégré agit et qu'aucune autre sortie en direct (karaoké…) ne le joue déjà."""
    global _builtin
    if _builtin is None:
        if player is None:
            return
        _builtin = _BuiltinOutput(player)
    _builtin.route()


def open_sink(source, device):
    """Ouvre une sortie de plus dans le fil audio ; `source` a une méthode _render(images) -> octets."""
    _audio_port().open.emit(source, device)


def close_sink(source):
    if _port is not None:
        _port.close.emit(source)


def shutdown():
    """À la fermeture de 4tafy, après l'arrêt des effets : coupe la sortie intégrée et le fil audio."""
    global _builtin
    if _builtin is not None:
        _builtin.close()
        _builtin = None
    _stop_thread()


class _Pull(QIODevice):
    def __init__(self, fn, bytes_per_frame=4):
        super().__init__()
        self.fn = fn
        self.bpf = bytes_per_frame

    def readData(self, maxlen):
        return self.fn(max(0, maxlen // self.bpf))

    def writeData(self, data):
        return 0

    def bytesAvailable(self):
        return 1 << 20

    def isSequential(self):
        return True


class _Decoder(QObject):
    """Décode un son EN FLUX (QtMultimedia) : les premières secondes sont utilisables tout de suite, la suite
    arrive au fur et à mesure (bien plus vite que la lecture). view() = ce qui est déjà décodé."""
    progress = Signal()

    def __init__(self, path, seconds=0, parent=None):
        super().__init__(parent)
        self.buf = np.zeros((int(SR * (seconds + 5 if seconds > 0 else 300)), 2), np.float32)
        self.n = 0
        self._told = 0
        self.done = False
        self.failed = False
        self.span = None      # (début, fin) de ce qui s'entend vraiment
        fmt = QAudioFormat()
        fmt.setSampleRate(SR)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Float)
        import os
        if not path or not os.path.isfile(str(path)):
            # fichier supprimé ou déplacé : le décodeur FFmpeg de Qt PLANTE l'app sur un fichier absent
            self.dec = None
            self.failed = self.done = True
            return
        self.dec = QAudioDecoder(self)
        self.dec.setAudioFormat(fmt)
        self.dec.bufferReady.connect(self._chunk)
        self.dec.finished.connect(self._finish)
        self.dec.error.connect(self._error)
        self.dec.setSource(QUrl.fromLocalFile(str(path)))
        self.dec.start()

    def view(self):
        return self.buf[:self.n]

    def _chunk(self):
        if self.dec is None:
            return
        data = np.frombuffer(read_pcm(self.dec), np.float32)
        frames = data.size // 2
        if not frames:
            return
        if self.n + frames > len(self.buf):
            bigger = np.zeros((max(len(self.buf) * 2, self.n + frames), 2), np.float32)
            bigger[:self.n] = self.buf[:self.n]
            self.buf = bigger
        self.buf[self.n:self.n + frames] = data[:frames * 2].reshape(-1, 2)
        self.n += frames
        if self._told == 0 or self.n - self._told >= SR // 2:   # au début, puis toutes les 0,5 s décodées
            self._told = self.n
            self.progress.emit()

    def _finish(self):
        self._release()
        if len(self.buf) > self.n + SR:
            self.buf = self.buf[:self.n].copy()    # on rend la mémoire réservée en trop
        self.done = True
        self.progress.emit()

    def _error(self, *_a):
        self._release()
        self.failed = self.n == 0
        self.done = True
        self.progress.emit()

    def _release(self):
        dec, self.dec = self.dec, None
        if dec is not None:
            for sig in (dec.bufferReady, dec.finished, dec.error):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
            dec.stop()
            dec.setSource(QUrl())   # libère le fichier (Windows empêche sinon de le remplacer)
            dec.deleteLater()

    def close(self):
        """Fin de vie : on rend le son décodé et on détruit l'objet. Sans ça il restait accroché au lecteur
        (objet Qt enfant) avec tout le son en mémoire : ~40 Mo de plus à chaque changement de son."""
        self._release()
        self.done = True
        self.buf = np.zeros((0, 2), np.float32)   # le son en cours de fondu garde sa propre vue tant qu'il sert
        self.n = 0
        try:
            self.progress.disconnect()
        except (RuntimeError, TypeError):
            pass
        self.deleteLater()


def sound_span(audio):
    """(début, fin) de ce qui s'entend vraiment, sans les blancs autour (cherchés dans les 20 premières et les
    40 dernières secondes)."""
    n = len(audio)
    hop = SR // 50

    def loud(seg):
        k = len(seg) // hop
        if not k:
            return np.zeros(0, int)
        return np.flatnonzero(np.abs(seg[: k * hop]).reshape(k, -1).max(axis=1) > 0.008)

    head = loud(audio[: 20 * SR])
    a0 = max(0, n - 40 * SR)
    end = loud(audio[a0:])
    start = max(0, int(head[0]) * hop - hop) if len(head) else 0
    return start, (min(n, a0 + (int(end[-1]) + 2) * hop) if len(end) else n)


class _Fade:
    """Un son qui s'efface pendant que le suivant arrive. En fondu enchaîné, ses basses partent en premier : deux
    lignes de basse ne se mélangent jamais (l'astuce des DJ)."""

    def __init__(self, audio, pos, total, speed=None, mix=False):
        self.audio, self.pos, self.speed, self.mix = audio, pos, speed, mix
        self.total, self.done = max(1, int(total)), 0
        self.low = _bass() if mix else None

    def shorten(self):
        """Interrompu (on a changé de son pendant le fondu) : il s'éteint en 40 ms depuis son niveau actuel."""
        if self.mix:
            self.gain0 = np.cos(min(1.0, self.done / self.total) * np.pi / 2)
            self.mix, self.done, self.total = False, 0, int(0.04 * SR)

    gain0 = 1.0

    def read(self, shadow, frames):
        n = min(frames, self.total - self.done)
        seg, self.pos = shadow._fetch(self.audio, self.pos, n, self.speed)
        k = len(seg)
        f = (self.done + np.arange(k, dtype=np.float32)) / self.total
        self.done += n
        out = np.zeros((frames, 2), np.float32)
        if self.mix:
            out[:k] = _swap(seg, self.low, np.cos(f * np.pi / 2), 1 - f)
        else:
            out[:k] = seg * (self.gain0 * (1 - f))[:, None]
        return out

    @property
    def over(self):
        return self.done >= self.total or self.pos >= len(self.audio)


def _bass():
    from scipy import signal
    return [signal.butter(2, 170, fs=SR, output="sos"), np.zeros((1, 2, 2))]


def _swap(x, low, gain, left):
    """Applique `gain` au son, et aux graves un gain qui bascule d'un coup au milieu du fondu. `left` : ce qu'il
    reste du fondu pour le son qui part (1 → 0), ce qui est déjà arrivé pour celui qui entre (0 → 1)."""
    from scipy import signal
    if not len(x):
        return x
    bass, low[1] = signal.sosfilt(low[0], x, axis=0, zi=low[1])
    g = np.clip((left - 0.5) * 5 + 0.5, 0, 1)
    g = g * g * (3 - 2 * g)
    return (x * gain[:, None] + bass * (np.minimum(g, 1.0) - gain)[:, None]).astype(np.float32)


class TrackShadow(QObject):
    """Suit le lecteur principal et joue (ou analyse) le même son, décodé en mémoire.

    Quand il joue le son (start_output), c'est LUI qui donne le tempo : il ne saute jamais tout seul. C'est le
    lecteur principal, muet, qu'on recale discrètement sur ce qu'on entend (barre de lecture, paroles). Le son ne
    saute que si on se déplace soi-même dans le morceau (barre, touches, ligne des paroles), avec un fondu."""
    loaded = Signal()
    _started = Signal()      # émis par le fil audio : les premiers vrais échantillons sont partis

    def __init__(self, player, owner, parent=None):
        super().__init__(parent)
        self.player = player
        self.owner = owner
        self._speed = _Speed()
        self.audio = None
        self.tid = None
        self.pos = 0
        self.active = False
        self.process = None
        self.sink = None      # non vide pendant que la sortie joue (la vraie sortie vit dans le fil audio)
        self._vol = 0.0
        self._local = 1.0     # 0 : muet ici, le son part seulement vers le retour Discord
        self._float_out = True   # format de la sortie (choisi par le fil audio à l'ouverture)
        self._jump = None     # position où aller (appliquée par le fil audio, avec un fondu)
        self._gate = 1.0      # fondu pause / reprise (0 = éteint)
        self._tail = None     # _Fade : la fin du son d'avant, à prendre par le fil audio
        self._fades = []      # … ceux qui s'éteignent en ce moment (fil audio)
        self._intro = None    # [fait, total, filtre] : arrivée du son en fondu enchaîné (fil audio)
        self._xf = 0.0        # fondu enchaîné demandé (s) pour le changement de son en cours
        self._xf_until = 0.0  # le lecteur (muet) recharge : ses arrêts brefs ne sont pas des pauses
        self._ring = 0        # échantillons de silence encore envoyés aux effets (fin de réverbe)
        from .studio_live import Limiter
        self._final = Limiter()
        self._idle = QTimer(self, singleShot=True, interval=15000, timeout=self._suspend)
        self._sleeping = False   # sortie fermée pendant une longue pause (rouverte à la reprise)
        self._mark = None     # (instant, position) du dernier bloc envoyé à la sortie (écrit par le fil audio)
        self._announce = False
        self._redirected = False
        self._decs = {}       # titre → _Decoder (le son en cours et le suivant, préparé à l'avance)
        self._last = None     # dernière position du lecteur vue : (instant, ms)
        self._quiet_until = 0.0
        self._drift = 0.0
        self._last_nudge = 0.0
        self._playing = player.mp.playbackState() == QMediaPlayer.PlayingState
        player.track_changed.connect(self._on_track)
        player.playing_changed.connect(self._on_playing)
        player.mp.positionChanged.connect(self._on_position)
        player.queue_changed.connect(self._on_queue)
        self._started.connect(self._on_started)
        self._timer = QTimer(self, interval=250, timeout=self._sync)

    # ------------------------------------------------------------------ suivi du lecteur
    def start(self):
        self.active = True
        self._playing = self.player.mp.playbackState() == QMediaPlayer.PlayingState
        self._timer.start()
        self._on_track(self.player.current)

    def stop(self):
        self.stop_output()
        self.active = False
        self._timer.stop()
        self.audio, self.tid = None, None
        for dec in self._decs.values():
            dec.close()
        self._decs.clear()

    def _on_playing(self, playing):
        mixing = time.perf_counter() < self._xf_until
        if mixing and not playing and self.player.mp.playbackState() == QMediaPlayer.StoppedState:
            return                     # fondu enchaîné : le lecteur muet s'arrête un instant pour changer de son
        self._playing = bool(playing)
        self._last = None
        self._mark = None
        if self.sink is not None:
            if playing:
                self._idle.stop()
                if self._sleeping and _port is not None:   # retour d'une longue pause : on rouvre la sortie
                    from .audio_out import output_device
                    self._sleeping = False
                    self._gate = 0.0
                    _port.open.emit(self, output_device())
            else:
                self._idle.start()   # longue pause : la sortie se ferme (un flux ouvert empêche le PC de dormir)
        audio = self.audio
        if audio is None:
            return
        target = max(0, min(self.player_pos(), len(audio)))
        if self.sink is None:
            self.pos = target
        elif playing and not mixing and abs(target - self.pos) > SR // 2 + BUFFER:   # ex. « répéter ce titre » : on repart
            self._jump = target

    def _on_track(self, t):
        if not self.active:
            return
        if not t or not t.get("path"):
            self.audio, self.tid = None, None
            return
        if t["id"] == self.tid:
            return
        if self.sink is not None and self.audio is not None and self._playing:
            # l'ancien son s'éteint en 40 ms, ou laisse la place en douceur (Mode DJ)
            self._tail = _Fade(self.audio, min(self.pos, len(self.audio)), (self._xf or 0.04) * SR, self._speed,
                               mix=self._xf > 0)
            self._speed = _Speed()
        self.audio, self.tid = None, t["id"]
        self._jump = None
        self._intro = None
        self._mark = None
        self._last = None
        for k in [k for k in self._decs if k != t["id"]]:   # le son d'avant n'est plus utile
            self._decs.pop(k).close()
        dec = self._decs.get(t["id"])
        if dec is None:
            dec = self._decs[t["id"]] = _Decoder(t["path"], t.get("duration") or 0, self)
        dec.progress.connect(lambda tid=t["id"], d=dec: self._on_progress(tid, d))
        if dec.n or dec.done:
            self._on_progress(t["id"], dec)

    def _on_progress(self, tid, dec):
        if tid != self.tid or self._decs.get(tid) is not dec:
            return
        view = dec.view()
        if self.audio is None:
            if dec.failed:
                return
            target = self.player_pos()
            if not dec.done and len(view) < target + SR:   # pas encore décodé jusqu'où on en est
                return
            # début du son (lecture qui démarre) : on part du tout début, le lecteur principal se calera dessus ;
            # en cours de son : là où en est le lecteur, plus l'avance de la sortie
            self.pos = 0 if target < SR else min(len(view), target + (BUFFER if self.sink is not None else 0))
            self._jump = None
            if self._xf:                  # fondu enchaîné : il entre pendant que l'autre s'efface
                if trim_gaps:
                    self.pos = sound_span(view)[0]
                self._intro = [0, int(self._xf * SR), _bass()]
                self._xf = 0.0
            elif self.sink is not None:
                self._gate = 0.0          # le son commence en fondu (30 ms), sans clic
            self.audio = view
            if self.sink is not None and not self._redirected:
                self._announce = True
            self.loaded.emit()
        else:
            self.audio = view
        if dec.done and self.sink is not None:
            # jamais DANS le signal « fini » d'un décodeur : en créer un autre à ce moment-là fait planter Qt
            QTimer.singleShot(0, self._preload_next)

    def _on_queue(self):
        """La file a changé (son ajouté, ordre changé…) : le son préparé à l'avance suit."""
        dec = self._decs.get(self.tid)
        if self.sink is not None and dec is not None and dec.done:
            self._preload_next()

    def _preload_next(self):
        p = self.player
        if p.index + 1 < len(p.queue):
            nid = p.queue[p.index + 1]
        elif p.repeat == REPEAT_ALL and p.queue:      # répéter tout : on revient au début
            nid = p.queue[0]
        else:
            nid = None
        for k in [k for k in self._decs if k not in (self.tid, nid)]:   # un ancien « suivant » qui ne l'est plus
            self._decs.pop(k).close()
        t = p.lib.get(nid) if nid else None
        if nid is None or nid in self._decs or not t or not t.get("path"):
            return
        self._decs[nid] = _Decoder(t["path"], t.get("duration") or 0, self)

    def _maybe_mix(self):
        """Mode DJ : à l'approche de la fin, on passe au son suivant pendant que celui-ci s'efface."""
        p = self.player
        dec = self._decs.get(self.tid)
        if crossfade <= 0 or not self._playing or not self._redirected or dec is None or not dec.done or \
                p.repeat == REPEAT_ONE or p.stop_after is not None or time.perf_counter() < self._xf_until:
            return
        nxt = p.queue[p.index + 1] if p.index + 1 < len(p.queue) else \
            (p.queue[0] if p.repeat == REPEAT_ALL and p.queue else None)
        nd = self._decs.get(nxt)
        if nxt is None or nxt == self.tid or nd is None or nd.failed or not (nd.done or nd.n > (crossfade + 8) * SR):
            return
        if dec.span is None:
            dec.span = sound_span(dec.view()) if trim_gaps else (0, dec.n)
        rate = getattr(p, "rate", 1.0) or 1.0
        length = min(crossfade, dec.n / SR / 4, nd.n / SR / 4 if nd.done else crossfade)     # sons très courts : fondu plus court
        left = (dec.span[1] - self.pos) / SR / rate
        if not 0.2 < left <= length:
            return
        self._xf = left
        self._xf_until = time.perf_counter() + 1.5
        try:
            p.next(auto=True)
        finally:
            self._xf = 0.0
            if self.tid != nxt:            # le son suivant n'a pas pu s'ouvrir
                self._xf_until = 0.0

    def player_pos(self):
        return int(self.player.mp.position() / 1000 * SR)

    def ready(self):
        return self.audio is not None and self.tid == self.player.current_id

    # ------------------------------------------------------------------ synchro
    def _on_position(self, ms):
        """Un saut du lecteur (barre de lecture, touches, ligne des paroles, « répéter ») : le son suit."""
        t = time.perf_counter()
        last, self._last = self._last, (t, ms)
        if t < self._xf_until:         # le lecteur muet charge le son suivant : ce n'est pas un saut
            return
        if last is None or self.audio is None or t < self._quiet_until:
            return
        expected = last[1] + ((t - last[0]) * 1000 * (getattr(self.player, "rate", 1.0) or 1.0)
                              if self._playing else 0)
        if abs(ms - expected) > 500:
            target = max(0, min(int(ms / 1000 * SR), len(self.audio)))
            if self.sink is None:
                self.pos = target
            else:
                self._jump = target      # le lecteur principal se recalera ensuite sur ce qu'on entend
                self._mark = None
                self._drift = 0.0

    def _sync(self):
        """Toutes les 250 ms : sans sortie, on suit le lecteur ; avec sortie, on recale le LECTEUR (muet) sur ce
        qu'on entend s'il a dérivé (jamais le son)."""
        audio = self.audio
        if audio is None:
            return
        if self._xf_until and time.perf_counter() > self._xf_until:      # fin du changement de son : on revérifie
            self._xf_until = 0.0
            real = self.player.mp.playbackState() == QMediaPlayer.PlayingState
            if real != self._playing:
                self._on_playing(real)
        if self.sink is not None:
            self._maybe_mix()
            audio = self.audio
            if audio is None:
                return
        if self.sink is None:
            self.pos = max(0, min(self.player_pos(), len(audio)))
            return
        mark = self._mark
        now = time.perf_counter()
        if not self._playing or mark is None or now < self._quiet_until or not self._redirected \
                or now - mark[0] > 0.3:          # rien n'est sorti récemment (fin du son…) : on ne touche à rien
            self._drift = 0.0
            return
        rate = getattr(self.player, "rate", 1.0) or 1.0
        heard = min(mark[1], mark[1] - BUFFER * rate + (now - mark[0]) * SR * rate)
        diff = (heard - self.player_pos()) / SR * 1000          # ms ; la position du lecteur est imprécise (±50 ms)
        self._drift += 0.25 * (diff - self._drift)
        if abs(self._drift) > 70 and now - self._last_nudge > 3:
            self._last_nudge = now
            self._quiet_until = now + 0.6
            self._drift = 0.0
            self._last = None
            self.player.mp.setPosition(max(0, int(heard / SR * 1000)))

    # ------------------------------------------------------------------ analyse
    def peek(self, n):
        """Les n derniers échantillons entendus (silence si rien ne joue)."""
        if not self.ready():
            return np.zeros((n, 2), np.float32)
        end = self.player_pos()
        start = max(0, end - n)
        x = self.audio[start:end]
        if len(x) < n:
            x = np.concatenate([np.zeros((n - len(x), 2), np.float32), x])
        return x

    # ------------------------------------------------------------------ sortie traitée
    def start_output(self, process):
        """Joue le son à la place du lecteur principal, avec process(bloc float32 (n,2)) -> bloc.
        Le traitement est appelé dans le fil audio. Le lecteur principal se tait seulement quand ce son-ci est
        prêt et entendu : pas de blanc à l'activation."""
        self.process = process
        from .audio_out import notifier, output_device
        if not getattr(self, "_watching", False):  # changement de sortie : on relance sur le nouvel appareil
            self._watching = True
            notifier.changed.connect(self._on_device_changed)
        restart = self.sink is not None
        if not restart:
            self._vol = 0.0              # le son arrive en fondu (pas de clic quand la sortie démarre)
            from .studio_live import Limiter
            self._final = Limiter()
            if self.audio is not None:
                self.pos = max(0, min(self.player_pos() + BUFFER, len(self.audio)))
                self._jump = None
        self._mark = None
        _audio_port().open.emit(self, output_device())
        self.sink = True
        if not self._playing:
            self._idle.start()
        if not self._redirected and self.audio is not None:
            self._announce = True
        if self not in outputs:
            outputs.add(self)
            _outputs_changed()

    def _suspend(self):
        if self.sink is not None and not self._playing and not self._sleeping and _port is not None:
            self._sleeping = True
            _port.close.emit(self)

    def _on_started(self):
        if self.sink is not None and not self._redirected:   # le son traité arrive : le lecteur se tait à temps
            QTimer.singleShot(int(BUFFER / SR * 1000), self._redirect_now)

    def _redirect_now(self):
        if self.sink is not None and not self._redirected:
            self._redirected = True
            self.player.redirect(self.owner, True)

    def _on_device_changed(self):
        if self.sink is not None and not self._sleeping:
            self.start_output(self.process)

    def stop_output(self, keep_process=False):
        if self.sink is not None:
            if _port is not None:
                _port.close.emit(self)
            self.sink = None
        self._mark = None
        self._announce = False
        self._sleeping = False
        self._idle.stop()
        if not keep_process:
            self.process = None
            self._redirected = False
            self.player.redirect(self.owner, False)
            if self in outputs:
                outputs.discard(self)
                _outputs_changed()

    def _fetch(self, audio, pos, frames, sp):
        """`frames` échantillons à partir de pos, à la vitesse et à la tonalité choisies. Renvoie (bloc, position)."""
        rate = getattr(self.player, "rate", 1.0) or 1.0
        if abs(rate - 1.0) < 1e-6 and not pitch:
            seg = audio[pos: pos + frames]
            return seg, pos + len(seg)
        keep = getattr(self.player, "keep_pitch", True)
        key = (rate, keep, pitch)
        if sp.key != key or abs(sp.heard_pos() - pos) > SR // 4:
            sp.reset(pos)
            sp.key = key
        seg = sp.read(audio, frames, rate, keep, pitch)
        return seg, (max(0, min(len(audio), sp.heard_pos())) if len(seg) else len(audio))

    def _render(self, frames):
        """Appelé dans le fil audio : les `frames` prochains échantillons à jouer.
        Ordre : volume → effets (karaoké, scène, égaliseur) → limiteur final. Le volume passe AVANT : aux volumes
        normaux, rien n'est jamais écrasé ; à fond, les crêtes au-dessus du maximum (95 % des sons décodés en ont)
        sont adoucies au lieu d'être coupées net. Pause, reprise et changement de son se font en fondu (pas de clic)."""
        if not frames:
            return b""
        jump, audio, tail = self._jump, self.audio, self._tail
        if jump is not None:
            self._jump = None
        if tail is not None:
            self._tail = None
            for f in self._fades:
                f.shorten()
            self._fades.append(tail)
        playing = self._playing
        gate0 = self._gate
        x = None
        n = 0
        # (pas de self.ready() ici : pendant que le lecteur ouvre le son suivant, l'ancien continue, sans trou)
        if audio is not None and (playing or gate0 > 0):
            pos = min(self.pos, len(audio))
            if jump is not None and jump != pos:   # on s'est déplacé dans le morceau : fondu de 6 ms
                jump = min(jump, len(audio))
                old = audio[pos: pos + JUMP_FADE]
                self._speed.key = None
                self._intro = None
                pos = jump
            else:
                old = None
            chunk, self.pos = self._fetch(audio, pos, frames, self._speed)
            n = len(chunk)
            if n:
                x = np.zeros((frames, 2), np.float32)
                x[:n] = chunk
                if old is not None:
                    k = min(len(old), n)
                    r = np.linspace(0, 1, k, dtype=np.float32)[:, None]
                    x[:k] = x[:k] * r + old[:k] * (1 - r)
                if self._intro is not None:        # arrivée en fondu enchaîné
                    done, total, low = self._intro
                    f = np.minimum(1, (done + np.arange(frames, dtype=np.float32)) / total)
                    x = _swap(x, low, np.sin(f * np.pi / 2), f)
                    self._intro = [done + frames, total, low] if done + frames < total else None
        elif jump is not None:
            self.pos = jump
        for f in [f for f in self._fades if f.mix]:
            if playing or gate0 > 0:
                seg = f.read(self, frames)
                x = seg if x is None else x + seg
        # pause / reprise en fondu : 80 ms pour s'éteindre, 30 ms pour revenir
        goal = 1.0 if playing else 0.0
        if x is not None and (goal != gate0 or gate0 < 1.0):
            up = goal > gate0
            g = gate0 + np.arange(1, frames + 1, dtype=np.float32) * ((1 if up else -1) / ((0.03 if up else 0.08) * SR))
            g = np.clip(g, 0.0, 1.0)
            self._gate = float(g[-1])
            x = x * g[:, None]
        elif x is None and not playing:
            self._gate = 0.0
        for f in [f for f in self._fades if not f.mix]:   # la fin de l'ancien son s'éteint en 40 ms
            seg = f.read(self, frames)
            x = seg if x is None else x + seg
        self._fades = [f for f in self._fades if not f.over]
        if x is None and self._ring > 0:   # après l'arrêt : la réverbe de la scène finit de sonner
            x = np.zeros((frames, 2), np.float32)
            self._ring -= frames
        elif x is not None:
            self._ring = int(1.5 * SR)
        vol = self.player.effective_volume()
        if x is not None:
            ramp = np.linspace(self._vol, vol, frames, dtype=np.float32)[:, None]
            dry = x if taps else None
            x = x * ramp                       # volume sans clic, AVANT tout
            if self.process is not None:
                x = self.process(x)
            for _order, fx in list(effects):
                if fx.active():
                    x = fx.process(self, x)
            if taps:                           # ce qu'on entend, ramené à plein volume (muet : le son d'origine)
                heard = x / np.maximum(ramp, 0.02) if vol > 0.02 and self._vol > 0.02 else dry
                for fn in list(taps):
                    fn(heard.astype(np.float32))
            if n == frames and playing:
                self._mark = (time.perf_counter(), self.pos)
            if n and self._announce:
                self._announce = False
                self._started.emit()
        else:
            x = np.zeros((frames, 2), np.float32)
            for fn in list(taps):
                fn(x)
        self._vol = vol
        out = self._final.process(x.astype(np.float32))   # filet de sécurité : jamais de saturation
        quiet = 0.0 if local_mute else 1.0
        if quiet != self._local or not quiet:
            out = out * np.linspace(self._local, quiet, frames, dtype=np.float32)[:, None]
            self._local = quiet
        if self._float_out:
            return out.astype("<f4").tobytes()
        return (out * 32767).astype("<i2").tobytes()


class _Speed:
    """Vitesse et tonalité de la lecture en direct (la sortie haute qualité joue le son elle-même, le lecteur Qt
    muet ne fait que suivre). WSOLA en flux (trames de 43 ms qui se recouvrent, recalées sur la ressemblance pour
    éviter les « bégaiements »), suivi d'un rééchantillonnage quand la hauteur change."""
    N = 2048            # taille d'une trame (43 ms à 48 kHz)
    HS = 1024           # pas de sortie (moitié : la fenêtre de Hann se recoupe à 1)
    TOL = 384           # recherche de la meilleure jonction : ± 8 ms

    def __init__(self):
        self.win = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(self.N) / self.N)).astype(np.float32)[:, None]
        self.reset(0)

    def reset(self, pos):
        self.ain = float(pos)                     # position de lecture dans le son (échantillons, en entrée)
        self.prev = None                          # début de la trame précédente (pour la jonction)
        self.ola = np.zeros((self.N, 2), np.float32)
        self.fifo = np.zeros((0, 2), np.float32)
        self.mid = np.zeros((1, 2), np.float32)   # son étiré en attente de rééchantillonnage
        self.frac = 1.0
        self.step = 1.0                           # vitesse de l'étirement seul
        self.first = True
        self.key = None

    def heard_pos(self):
        """Position (en entrée) de ce qui sort maintenant, en tenant compte de la réserve interne."""
        if self.step is None:
            return int(self.ain)
        return int(self.ain - (len(self.fifo) + max(0, len(self.mid) - self.frac)) * self.step)

    def read(self, audio, frames, rate, keep, semitones=0.0):
        ratio = 2 ** (semitones / 12) * (1.0 if keep else rate)      # rééchantillonnage (hauteur)
        if abs(ratio - rate) < 1e-6:                                 # vitesse « vinyle » : rien à étirer
            self.step = None
            return self._resample(audio, frames, rate)
        self.step = rate / ratio
        if abs(ratio - 1) < 1e-6:
            return self._stretch(audio, frames)
        need = int(self.frac + frames * ratio) + 4
        if len(self.mid) < need:
            self.mid = np.concatenate([self.mid, self._stretch(audio, need - len(self.mid))])
        pos = self.frac + np.arange(frames) * ratio
        pos = pos[pos < len(self.mid) - 2]
        if not len(pos):
            return np.zeros((0, 2), np.float32)
        from .studio_live import _frac
        out = _frac(self.mid, pos).astype(np.float32)
        end = self.frac + len(pos) * ratio
        cut = max(0, int(end) - 1)
        self.mid = self.mid[cut:]
        self.frac = end - cut
        return out

    def _stretch(self, audio, frames):
        N, HS, TOL = self.N, self.HS, self.TOL
        L = len(audio)
        chunks = [self.fifo]
        have = len(self.fifo)
        while have < frames:
            a = int(round(self.ain))
            if a >= L:
                break
            c = a
            if self.prev is not None:
                ref = audio[self.prev + HS: self.prev + HS + HS]
                lo = max(0, a - TOL)
                seg = audio[lo: a + TOL + HS]
                if len(ref) == HS and len(seg) >= HS + 1:
                    r = ref.sum(axis=1)
                    sg = seg.sum(axis=1)
                    cor = np.correlate(sg, r, "valid")
                    # ressemblance normalisée : sinon la jonction part vers le passage le plus fort
                    e = np.concatenate([[0.0], np.cumsum(sg.astype(np.float64) ** 2)])
                    cor = cor / np.sqrt(e[HS:] - e[:-HS] + 1e-6)[: len(cor)]
                    if len(cor):
                        c = lo + int(np.argmax(cor))
            fr = audio[c: c + N]
            if len(fr) < N:
                fr = np.concatenate([fr, np.zeros((N - len(fr), 2), np.float32)])
            w = self.win
            if self.first:                        # première trame : pas de trou au début
                w = w.copy()
                w[:HS] = 1.0
                self.first = False
            self.ola += fr * w
            out = self.ola[:HS].copy()
            self.ola = np.concatenate([self.ola[HS:], np.zeros((HS, 2), np.float32)])
            chunks.append(out)
            have += HS
            self.prev = c
            self.ain += HS * self.step
        buf = np.concatenate(chunks) if len(chunks) > 1 else self.fifo
        self.fifo = buf[frames:]
        return buf[:frames]

    def _resample(self, audio, frames, rate):
        from .studio_live import SincReader
        if not hasattr(self, "sinc"):
            self.sinc = SincReader()
        t = self.ain + np.arange(frames, dtype=np.float64) * rate
        t = t[t < len(audio) - 1]
        if not len(t):
            self.ain = float(len(audio))
            return np.zeros((0, 2), np.float32)
        out = self.sinc.read(audio, t, rate)
        self.ain += len(t) * rate
        return out.astype(np.float32)


class _BuiltinOutput(QObject):
    """La sortie partagée des effets intégrés (un seul lecteur fantôme pour la scène et l'égaliseur)."""

    def __init__(self, player):
        super().__init__(player)
        self.shadow = TrackShadow(player, "effets_integres", self)
        listeners.append(self.route)

    def route(self):
        others = [o for o in outputs if o is not self.shadow]
        hq = hq_wanted is not None and hq_wanted()
        own = (hq or any(fx.active() for _o, fx in effects)) and not others
        if own and self.shadow.sink is None:
            self.shadow.start()
            self.shadow.start_output(None)
        elif not own and self.shadow.sink is not None:
            self.shadow.stop()

    def close(self):
        if self.route in listeners:
            listeners.remove(self.route)
        self.shadow.stop()
