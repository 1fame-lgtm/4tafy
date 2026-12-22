"""Moteur de rendu du Studio — le même pour la pré-écoute en direct ET pour l'enregistrement,
donc le fichier enregistré est exactement ce que tu entends.

Qualité :
- calcul dans un fil (thread) dédié avec une petite réserve d'avance → pas de craquements quand
  l'interface est occupée ;
- tous les réglages « continus » (volume, réverbe, 8D, largeur…) glissent en douceur d'un bloc à
  l'autre → pas de clics quand on bouge un curseur ;
- vitesse lue avec une vraie interpolation (sinus cardinal, 24 points, anti-repliement) → aigus nets ;
- vrai limiteur avec anticipation (lookahead) au lieu d'une saturation ;
- micro-fondu après un saut (déplacement, Original/Modifié, changement de tonalité).
"""
import collections
import threading
import time

import numpy as np
from scipy.ndimage import maximum_filter1d
from PySide6.QtCore import QIODevice, QObject, QTimer, Signal
from PySide6.QtMultimedia import QAudioFormat, QAudioSink
from scipy import signal

from . import studio_dsp as dsp

SR = dsp.SR
LIVE_BLOCK = 1024     # ≈ 23 ms
AHEAD_BLOCKS = 6      # réserve d'avance du fil de calcul (≈ 140 ms)
CEILING = 0.97        # plafond du limiteur (≈ -0,3 dBFS)


# =========================================================================== briques DSP à état
class PartitionedConvolver:
    """Convolution longue en temps réel (overlap-save, partitions uniformes)."""

    def __init__(self, ir, block):
        self.B = block
        L = len(ir)
        P = max(1, -(-L // block))
        pad = np.zeros((P * block, 2), np.float32)
        pad[:L] = ir
        self.H = np.fft.rfft(pad.reshape(P, block, 2), n=2 * block, axis=1).transpose(2, 0, 1).astype(np.complex64)
        self.fdl = np.zeros_like(self.H)
        self.prev = np.zeros((block, 2), np.float32)

    def adopt(self, other):
        """Reprend l'historique d'entrée d'une autre réverbe (pour enchaîner sans trou)."""
        P = min(self.fdl.shape[1], other.fdl.shape[1])
        self.fdl[:, :P] = other.fdl[:, :P]
        self.prev = other.prev.copy()

    def process(self, x):
        B = self.B
        buf = np.concatenate([self.prev, x])
        self.prev = x.copy()
        X = np.fft.rfft(buf, axis=0).T.astype(np.complex64)
        self.fdl = np.roll(self.fdl, 1, axis=1)
        self.fdl[:, 0] = X
        Y = np.einsum("cpk,cpk->ck", self.fdl, self.H)
        return np.fft.irfft(Y, n=2 * B, axis=1)[:, B:].T.astype(np.float32)


class Limiter:
    """Limiteur à anticipation : la baisse de gain commence ~1,5 ms avant le pic et remonte en douceur.
    Retard introduit : 2 × LOOK échantillons."""
    LOOK = 64

    def __init__(self, ceiling=CEILING, release_ms=120):
        L = self.LOOK
        self.ceiling = ceiling
        self.a = np.exp(-1 / (SR * release_ms / 1000))
        self.r_hist = np.zeros(3 * L)
        self.x_hist = np.zeros((2 * L, 2), np.float32)
        self.zi = np.zeros(1)
        self.engaged = 0

    def process(self, x):
        L = self.LOOK
        n = len(x)
        peak = np.abs(x).max(axis=1)
        r_new = 1 - np.minimum(1.0, self.ceiling / np.maximum(peak, 1e-9))
        R = np.concatenate([self.r_hist, r_new])
        rmax = maximum_filter1d(R, size=2 * L + 1, origin=-L)[: len(R) - 2 * L]  # maximum à venir (2L)
        c = np.concatenate([[0.0], np.cumsum(rmax)])
        need = (c[L + 1: L + 1 + n] - c[1: 1 + n]) / L                  # rampe d'attaque (moyenne sur L)
        rel, self.zi = signal.lfilter([1 - self.a], [1, -self.a], need, zi=self.zi)
        r = np.maximum(need, rel)                                       # relâchement progressif
        X = np.concatenate([self.x_hist, x])
        out = X[:n] * (1 - r)[:, None]
        self.r_hist, self.x_hist = R[-3 * L:], X[-2 * L:]
        if r.max() > 1e-3:
            self.engaged += 1
        return np.clip(out, -1, 1).astype(np.float32)


def _frac(buf, pos):
    """Lit `buf` à des positions non entières (interpolation cubique d'Hermite)."""
    i = np.floor(pos).astype(np.int64)
    f = (pos - i).astype(np.float32)[:, None]
    n = len(buf) - 1
    xm1, x0, x1, x2 = (buf[np.clip(i + k, 0, n)] for k in (-1, 0, 1, 2))
    c1 = 0.5 * (x1 - xm1)
    c2 = xm1 - 2.5 * x0 + 2 * x1 - 0.5 * x2
    c3 = 0.5 * (x2 - xm1) + 1.5 * (x0 - x1)
    return ((c3 * f + c2) * f + c1) * f + x0


class SincReader:
    """Lit un son à n'importe quelle vitesse sans perdre les aigus ni en créer de faux : sinus cardinal fenêtré,
    dont la coupure descend quand on accélère (anti-repliement)."""
    TAPS, PHASES = 24, 2048

    def __init__(self):
        self.key, self.table = None, None
        self.off = np.arange(self.TAPS) - self.TAPS // 2 + 1

    def read(self, src, pos, speed):
        key = round(max(1.0, speed), 2)
        if key != self.key:
            cut = 0.965 / key
            d = self.off[None, :] - (np.arange(self.PHASES) / self.PHASES)[:, None]
            w = np.cos(np.pi * d / self.TAPS) ** 2
            t = cut * np.sinc(cut * d) * w
            self.table, self.key = (t / t.sum(axis=1, keepdims=True)).astype(np.float32), key
        q = np.round(pos * self.PHASES).astype(np.int64)
        i, ph = q // self.PHASES, q % self.PHASES
        lo, hi = int(i[0]) + self.off[0], int(i[-1]) + self.off[-1] + 1
        seg = src[max(0, lo): max(0, hi)]
        if len(seg) < hi - lo:                       # tout début / toute fin du son : on complète par du silence
            full = np.zeros((hi - lo, 2), np.float32)
            a = max(0, -lo)
            full[a: a + len(seg)] = seg
            seg = full
        return np.einsum("bt,btc->bc", self.table[ph], seg[(i - lo)[:, None] + self.off[None, :]])


def reverb_tail(amount):
    """Durée (s) pendant laquelle la réverbe sonne encore après la fin du son."""
    return 1.2 + 2.6 * amount / 100 if amount > 0 else 0.0


# =========================================================================== moteur
class Engine:
    """Applique tous les réglages bloc par bloc, en gardant l'état des filtres."""

    def __init__(self, block=LIVE_BLOCK, limiter=True):
        self.B = block
        self.use_limiter = limiter
        self.orig = None
        self.src = None
        self.p = dsp.params_with()
        self.pos = 0.0            # position (échantillons, dans le temps du son d'origine)
        self.bypass = False
        self.norm_gain = 1.0
        self.ended = False
        self.tail = False         # enregistrement : on laisse la réverbe finir de sonner après la fin
        self.sinc = SincReader()
        self.reset_states()

    # ------------------------------------------------------------------ état
    def reset_states(self):
        n = len(dsp.EQ_BANDS)
        self._eq_key, self._eq_sos, self._eq_zi = None, None, np.zeros((n, 2, 2))
        self._zi_comp = np.zeros(1)
        # impact des beats : crêtes récentes et lissages
        self._hold = int(SR * 0.028)
        self._beat_hist = np.zeros(self._hold, np.float32)
        self._zi_fast, self._zi_slow, self._zi_gain = np.zeros(1), np.zeros(1), np.zeros(1)
        # 8D
        self._angle = 0.0
        self._buf_8d = np.zeros((64, 2), np.float32)
        self._sos_back = signal.butter(1, 5000, fs=SR, output="sos")
        self._sos_shade = signal.butter(1, 1100, fs=SR, output="sos")
        self._zi_back, self._zi_shade = np.zeros((1, 2)), np.zeros((1, 2))
        # lo-fi
        self._lofi_key, self._lofi_sos, self._lofi_zi = None, None, np.zeros((3, 2, 2))
        self._lofi_buf = np.zeros((256, 2), np.float32)
        self._lofi_t = 0
        self._hiss_sos = signal.butter(1, [400, 7000], "bandpass", fs=SR, output="sos")
        self._hiss_zi = np.zeros((1, 2, 2))
        self._pops = np.zeros((512, 2), np.float32)
        # largeur
        self._side_sos = signal.butter(2, 180, "high", fs=SR, output="sos")
        self._side_zi = np.zeros((1, 2))
        self._rev_key, self._rev = None, None
        self._ramps = {}
        self._rng = np.random.default_rng(3)
        self._declick = True
        self.limiter = Limiter()

    def set_audio(self, audio):
        self.orig = audio
        self.src = audio
        self.pos = 0.0
        self.ended = False
        self.reset_states()

    def set_source(self, data):
        self.src = data if data is not None else self.orig

    def set_params(self, p):
        self.p = p

    @property
    def t(self):
        return self.pos / SR

    def end_time(self):
        if self.orig is None:
            return 0.0
        full = len(self.orig) / SR
        return full if self.bypass or not self.p["end"] else min(full, self.p["end"])

    def seek(self, t_orig):
        lo = 0.0 if self.bypass else self.p["start"]
        self.pos = max(lo, min(t_orig, self.end_time() - 0.05)) * SR
        self.ended = False
        self._declick = True

    def speed(self):
        return 1.0 if self.bypass else self.p["speed"]

    # ------------------------------------------------------------------ outils
    def _ramp(self, key, value):
        """Valeur qui glisse de l'ancienne à la nouvelle sur un bloc (évite les clics)."""
        prev = self._ramps.get(key, value)
        self._ramps[key] = value
        if abs(prev - value) < 1e-9:
            return value
        return np.linspace(prev, value, self.B, endpoint=False, dtype=np.float32)

    def _read(self, src, speed):
        """Lecture à vitesse variable (exacte à vitesse normale)."""
        B = self.B
        if speed == 1.0:
            self.pos = float(round(self.pos))
        end = self.end_time() * SR - 2
        pos = self.pos + np.arange(B) * speed
        valid = pos < end
        if not valid.any():
            x = np.zeros((B, 2), np.float32)
        elif speed == 1.0:
            a = int(self.pos)
            x = np.zeros((B, 2), np.float32)
            seg = src[a: a + B]
            x[:len(seg)] = seg
        else:
            x = self.sinc.read(src, pos, speed)
        x[~valid] = 0
        self.pos += B * speed
        if not valid.any():
            self.ended = True
        return x.astype(np.float32)

    # ------------------------------------------------------------------ effets
    def _beats(self, x, amt):
        """Fait claquer les attaques : compare les crêtes du moment au niveau moyen. Les crêtes sont tenues 28 ms
        (plus qu'une période de basse) : le gain ne suit pas l'onde de la basse, qui reste propre."""
        H = self._hold
        lvl = np.concatenate([self._beat_hist, np.abs(x).max(axis=1)])
        self._beat_hist = lvl[-H:]
        peak = maximum_filter1d(lvl, size=H, origin=(H - 1) // 2)[H:]
        af, aslow, ag = (np.exp(-1 / (SR * t)) for t in (0.0015, 0.140, 0.004))
        fast, self._zi_fast = signal.lfilter([1 - af], [1, -af], peak, zi=self._zi_fast)
        slow, self._zi_slow = signal.lfilter([1 - aslow], [1, -aslow], peak, zi=self._zi_slow)
        push = np.clip(fast / (slow + 0.004) - 1.05, 0, 1.2)
        db, self._zi_gain = signal.lfilter([1 - ag], [1, -ag], 7.5 * push, zi=self._zi_gain)      # +9 dB au plus
        return x * (10 ** (amt * (db - 0.8) / 20))[:, None]

    def _lofi(self, x, a):
        """Vieille cassette / vinyle : hauteur qui flotte, bande passante réduite, saturation douce, souffle et
        craquements du disque."""
        B = len(x)
        # pleurage et scintillement : la hauteur ondule très légèrement
        t = (self._lofi_t + np.arange(B)) / SR
        self._lofi_t += B
        d = a * (46 * (1 + np.sin(2 * np.pi * 0.55 * t)) + 8 * (1 + np.sin(2 * np.pi * 1.7 * t + 1))
                 + 1.3 * (1 + np.sin(2 * np.pi * 6.3 * t)))
        buf = np.concatenate([self._lofi_buf, x])
        self._lofi_buf = buf[-256:]
        x = _frac(buf, 256 + np.arange(B) - d)
        k = int(round(a * 100))
        if k != self._lofi_key:
            self._lofi_key = k
            self._lofi_sos = np.vstack([signal.butter(2, 20 + 90 * a, "high", fs=SR, output="sos"),
                                        signal.butter(4, 19000 ** (1 - a) * 2900 ** a, fs=SR, output="sos")])
        y, self._lofi_zi = signal.sosfilt(self._lofi_sos, x, axis=0, zi=self._lofi_zi)
        drive = 1 + 2.2 * a
        y = np.tanh(drive * y + 0.06 * a) - np.tanh(0.06 * a)
        y /= drive ** 0.62
        hiss, self._hiss_zi = signal.sosfilt(self._hiss_sos, self._rng.normal(0, 0.006 * a, (B, 2)), axis=0,
                                             zi=self._hiss_zi)
        pops = np.zeros((B + 512, 2), np.float32)
        pops[:512] = self._pops
        for _ in range(self._rng.poisson((1.5 + 16 * a) * B / SR)):
            n = int(self._rng.integers(30, 400))
            p = np.arange(n)
            c = np.exp(-p / (n / 5)) * np.sin(2 * np.pi * self._rng.uniform(900, 4200) / SR * p + 1)
            amp = min(0.12, 0.008 * float(np.exp(self._rng.normal(0, 0.9)))) * a ** 0.7
            pan = self._rng.uniform(0.35, 1, 2)
            i = int(self._rng.integers(0, B))
            pops[i: i + n] += (c * amp)[:, None] * pan
        self._pops = pops[B:]
        return y + hiss + pops[:B]

    def _width(self, x, w):
        """Largeur stéréo. En élargissant, les graves restent au centre (sinon la basse se vide)."""
        mid = (x[:, 0] + x[:, 1]) / 2
        side = (x[:, 0] - x[:, 1]) / 2
        high, self._side_zi = signal.sosfilt(self._side_sos, side, zi=self._side_zi)
        side = side * np.minimum(w, 1.0) + high * np.maximum(np.subtract(w, 1.0), 0.0)
        return np.stack([mid + side, mid - side], axis=1)

    def _turn(self, x, a, amount, speed_hz):
        """Audio 8D : le son fait le tour de la tête, pour de vrai. Chaque oreille le reçoit avec son retard
        (jusqu'à 0,65 ms) et l'ombre de la tête, et il est un peu plus mat quand il passe derrière."""
        B = len(x)
        th = self._angle + 2 * np.pi * speed_hz * np.arange(B) / SR
        self._angle = float((th[-1] + 2 * np.pi * speed_hz / SR) % (2 * np.pi))
        s, c = np.sin(th) * a, np.cos(th)
        mid = (x[:, 0] + x[:, 1]) / 2
        side = (x[:, 0] - x[:, 1]) / 2
        dull, self._zi_back = signal.sosfilt(self._sos_back, mid, zi=self._zi_back)
        behind = 0.55 * a * (1 - c) / 2
        src = mid * (1 - behind) + dull * behind
        shade, self._zi_shade = signal.sosfilt(self._sos_shade, src, zi=self._zi_shade)
        buf = np.concatenate([self._buf_8d, np.stack([src, shade], axis=1).astype(np.float32)])
        self._buf_8d = buf[-64:]
        at = 64 + np.arange(B)
        ears = []
        for sign in (1, -1):                      # gauche puis droite ; s > 0 : le son est à droite
            far = np.maximum(sign * s, 0)
            near = np.maximum(-sign * s, 0)
            y = _frac(buf, at - 0.00065 * SR * far)
            ears.append(y[:, 0] * (1 - 0.88 * far) * (1 + 0.22 * near) + y[:, 1] * 0.38 * far)
        keep = side * (1 - 0.7 * a)               # un peu de la stéréo d'origine : moins « mono qui bouge »
        return np.stack([ears[0] + keep, ears[1] - keep], axis=1)

    # ------------------------------------------------------------------ un bloc
    def process_block(self):
        B = self.B
        if self.orig is None or (self.ended and not self.tail):
            return np.zeros((B, 2), np.float32)
        p = self.p
        if self.bypass:
            x = self._read(self.orig, 1.0)
            return self._finish(x, limiter=False)
        speed = p["speed"]
        t_out0 = (self.pos / SR - p["start"]) / speed
        x = self._read(self.src, speed)

        # égaliseur
        key = tuple(p["eq"])
        if key != self._eq_key:
            self._eq_key, self._eq_sos = key, dsp.eq_sos_full(p["eq"])
        if any(abs(g) > 0.05 for g in p["eq"]) or np.abs(self._eq_zi).max() > 1e-7:
            x, self._eq_zi = signal.sosfilt(self._eq_sos, x, axis=0, zi=self._eq_zi)

        # impact des beats
        amt = self._ramp("beats", p["beats"] / 100)
        if np.max(amt) > 0:
            x = self._beats(x, amt)

        # compression
        amt = self._ramp("punch", p["punch"] / 100)
        if np.max(amt) > 0:
            # détection RMS (suit le volume perçu, pas chaque crête) + genou doux de 8 dB : plus musical
            thr, ratio, knee = -6 - 24 * amt, 2 + 4 * amt, 8.0
            ac = np.exp(-1 / (SR * 0.020))
            pw, self._zi_comp = signal.lfilter([1 - ac], [1, -ac], np.square(x).mean(axis=1), zi=self._zi_comp)
            over = 10 * np.log10(pw + 1e-12) - thr
            slope = 1 - 1 / ratio
            gr = np.where(over <= -knee / 2, 0.0,
                          np.where(over >= knee / 2, -over * slope, -slope * (over + knee / 2) ** 2 / (2 * knee)))
            x = x * (10 ** ((gr - thr * slope * 0.5) / 20))[:, None]

        # lo-fi
        on = self._ramp("lofi", 1.0 if p["lofi"] > 0 else 0.0)
        if np.max(on) > 0:
            if p["lofi"] > 0:
                self._lofi_amt = float(p["lofi"]) / 100
            wet = self._lofi(x, self._lofi_amt)
            m = on if np.isscalar(on) else on[:, None]
            x = (1 - m) * x + m * wet

        # largeur stéréo
        w = self._ramp("width", p["width"] / 100)
        if not (np.isscalar(w) and w == 1.0):
            x = self._width(x, w)

        # audio 8D
        a = self._ramp("pan8d", p["pan8d"] / 100)
        if np.max(a) > 0:
            x = self._turn(x, a ** 0.6, p["pan8d"], 0.06 + 0.08 * float(p["pan8d"]) / 100)

        # réverbération (fondu enchaîné quand on change la taille de la salle)
        a = self._ramp("reverb", p["reverb"] / 100)
        if np.max(a) > 0 or self._rev is not None:
            k = int(p["reverb"] // 4)
            if p["reverb"] > 0 and k != self._rev_key:
                old = self._rev
                new = PartitionedConvolver(dsp.reverb_ir(max(1, k * 4)), B)
                if old is not None:
                    new.adopt(old)
                    xf = np.linspace(0, 1, B, dtype=np.float32)[:, None]
                    wet = (1 - xf) * old.process(x) + xf * new.process(x)
                else:
                    wet = new.process(x)
                self._rev, self._rev_key = new, k
            else:
                wet = self._rev.process(x) if self._rev is not None else np.zeros_like(x)
            m = a if np.isscalar(a) else a[:, None]
            x = (1 - 0.35 * m) * x + 0.55 * m * wet
            if p["reverb"] == 0 and np.isscalar(a):
                self._rev, self._rev_key = None, None

        # volume (+ normalisation) en douceur
        g = self._ramp("gain", 10 ** (p["gain"] / 20) * (self.norm_gain if p["normalize"] else 1.0))
        x = x * (g if np.isscalar(g) else g[:, None])

        # fondus
        if p["fade_in"] > 0 or p["fade_out"] > 0:
            t = t_out0 + np.arange(B) / SR
            env = np.ones(B)
            if p["fade_in"] > 0:
                env *= np.sin(np.clip(t / p["fade_in"], 0, 1) * np.pi / 2) ** 2
            if p["fade_out"] > 0:
                remaining = (self.end_time() - p["start"]) / speed - t
                env *= np.sin(np.clip(remaining / p["fade_out"], 0, 1) * np.pi / 2) ** 2
            x = x * env[:, None]
        return self._finish(x.astype(np.float32), limiter=self.use_limiter)

    def _finish(self, x, limiter):
        if self._declick:  # micro-fondu de 6 ms après un saut
            k = min(len(x), 256)
            x[:k] *= np.linspace(0, 1, k, dtype=np.float32)[:, None]
            self._declick = False
        if limiter:
            return self.limiter.process(x)
        return np.clip(x, -1, 1).astype(np.float32) if self.use_limiter else x


# =========================================================================== rendu complet (enregistrement)
def render_offline(audio, params, pitched=None, progress=None):
    """Rend le son complet avec le MÊME moteur que la pré-écoute. Renvoie (son, infos)."""
    p = dsp.params_with(params)
    if p["pitch"] and pitched is None:
        pitched = dsp.pitch_shift(audio, int(p["pitch"]))
        n = len(audio)
        pitched = pitched[:n] if len(pitched) >= n else np.pad(pitched, ((0, n - len(pitched)), (0, 0)))
    end = p["end"] or len(audio) / SR
    n_out = int((end - p["start"]) * SR / p["speed"])
    # la réverbe finit de sonner au lieu d'être coupée net (sauf si on a demandé un fondu de fin)
    extra = int(reverb_tail(p["reverb"]) * SR) if p["reverb"] and not p["fade_out"] else 0
    n_all = n_out + extra

    def run(pp, limiter, norm_gain):
        e = Engine(block=4096, limiter=limiter)
        e.set_audio(audio)
        e.set_source(pitched if pp["pitch"] else None)
        e.set_params(pp)
        e.norm_gain = norm_gain
        e.seek(pp["start"])
        e._declick = p["start"] > 0
        e.tail = extra > 0
        delay = 2 * Limiter.LOOK if limiter else 0
        chunks, total = [], 0
        while total < n_all + delay:
            blk = e.process_block()
            chunks.append(blk)
            total += len(blk)
            if progress:
                progress(min(1.0, total / max(1, n_all)))
        y = np.concatenate(chunks)[delay: delay + n_all]
        if extra:                                  # on s'arrête quand on n'entend plus rien
            loud = np.flatnonzero(np.abs(y[n_out:]).max(axis=1) > 0.0015)
            y = y[: n_out + (int(loud[-1]) + 1 if len(loud) else 0)]
            k = min(len(y) - n_out, int(0.3 * SR))
            if k > 0:
                y[-k:] *= (np.cos(np.linspace(0, np.pi / 2, k)) ** 2)[:, None]
        return y, e

    norm_gain = 1.0
    if p["normalize"]:  # 1re passe : mesure du pic sans limiteur
        raw, _ = run(dict(p, normalize=False), limiter=False, norm_gain=1.0)
        peak = float(np.max(np.abs(raw))) if len(raw) else 0.0
        norm_gain = 0.891 / peak if peak > 0 else 1.0
        del raw
    y, e = run(p, limiter=True, norm_gain=norm_gain)
    peak = float(np.max(np.abs(y))) if len(y) else 0.0
    rms = float(np.sqrt(np.mean(y.astype(np.float64) ** 2))) if len(y) else 0.0
    info = {"duration": len(y) / SR, "peak_db": 20 * np.log10(max(peak, 1e-6)),
            "rms_db": 20 * np.log10(max(rms, 1e-6)), "limited": e.limiter.engaged > 0, "norm_gain": norm_gain}
    return y, info


# =========================================================================== lecture en direct
class _RingDevice(QIODevice):
    """La carte son vient piocher ici : on ne fait que copier des données déjà calculées."""

    def __init__(self, player):
        super().__init__(player)
        self.pl = player

    def readData(self, maxlen):
        return self.pl._consume(max(0, maxlen // 4))

    def writeData(self, data):
        return 0

    def bytesAvailable(self):
        return 1 << 20

    def isSequential(self):
        return True


class LivePlayer(QObject):
    """Pré-écoute temps réel : un fil calcule les blocs un peu en avance, la carte son les lit."""
    state_changed = Signal(bool)
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.engine = Engine(LIVE_BLOCK)
        self.lock = threading.RLock()
        self.ring = collections.deque()   # (bloc, position de départ, vitesse, est_le_dernier)
        self.ring_frames = 0
        self._offset = 0                  # échantillons déjà lus du 1er bloc
        self.play_pos = 0.0               # position réellement entendue (échantillons, temps d'origine)
        self.peak = np.zeros(2, np.float32)
        self.playing = False
        self.underruns = 0
        self._started = False
        self._stop = False
        self.device = _RingDevice(self)
        self.device.open(QIODevice.ReadOnly)
        fmt = QAudioFormat()
        fmt.setSampleRate(SR)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Int16)
        from .audio_out import notifier, output_device
        self._fmt = fmt
        self.sink = QAudioSink(output_device(), fmt, self)
        self.sink.setBufferSize(LIVE_BLOCK * 4 * 4)  # ≈ 93 ms
        notifier.changed.connect(self._switch_output)
        self._thread = threading.Thread(target=self._producer, daemon=True)
        self._thread.start()

    # ------------------------------------------------------------------ fil de calcul
    def _producer(self):
        while not self._stop:
            if self.playing and self.ring_frames < AHEAD_BLOCKS * LIVE_BLOCK:
                with self.lock:
                    e = self.engine
                    start, sp = e.pos, e.speed()
                    was_ended = e.ended
                    blk = e.process_block()
                    last = e.ended and not was_ended
                    self.ring.append((blk, start, sp, last))
                    self.ring_frames += len(blk)
            else:
                time.sleep(0.004)

    def _consume(self, frames):
        out = np.zeros((frames, 2), np.float32)
        if not self.playing:  # en pause : la carte son tourne mais reçoit du silence
            return out.astype("<i2").tobytes()
        filled = 0
        ended = False
        with self.lock:
            while filled < frames and self.ring:
                blk, start, sp, last = self.ring[0]
                take = min(frames - filled, len(blk) - self._offset)
                out[filled: filled + take] = blk[self._offset: self._offset + take]
                self._offset += take
                filled += take
                self.play_pos = start + self._offset * sp
                if self._offset >= len(blk):
                    self.ring.popleft()
                    self.ring_frames -= len(blk)
                    self._offset = 0
                    ended = ended or last
        if self.playing and filled < frames:
            self.underruns += 1
        if filled:
            self.peak = np.maximum(self.peak * 0.8, np.abs(out[:filled]).max(axis=0))
        if ended:
            QTimer.singleShot(0, self._on_end)
        return (out * 32767).astype("<i2").tobytes()

    def _flush(self):
        """Vide la réserve et repart de la position entendue (changement instantané)."""
        with self.lock:
            self.ring.clear()
            self.ring_frames = 0
            self._offset = 0

    # ------------------------------------------------------------------ API
    def set_audio(self, audio):
        with self.lock:
            self.engine.set_audio(audio)
            self._flush()
            self.play_pos = 0.0

    def set_params(self, p):
        self.engine.set_params(p)

    def set_source(self, data):
        with self.lock:
            if self.engine.src is (data if data is not None else self.engine.orig):
                return
            self.engine.set_source(data)
            self.resync()

    def set_bypass(self, on):
        with self.lock:
            if self.engine.bypass == on:
                return
            self.engine.bypass = on
            self.resync()

    def resync(self):
        """Applique immédiatement un changement (A/B, tonalité, préréglage) depuis la position entendue."""
        with self.lock:
            pos = self.play_pos / SR if (self.ring or self.playing) else self.engine.t
            self._flush()
            self.engine.seek(pos)
            self.play_pos = self.engine.pos

    def seek(self, t_orig):
        with self.lock:
            self._flush()
            self.engine.seek(t_orig)
            self.play_pos = self.engine.pos

    def position(self):
        """Temps (secondes, son d'origine) de ce qu'on entend."""
        return (self.play_pos if (self.ring or self.playing) else self.engine.pos) / SR

    def output_time(self):
        e = self.engine
        t = self.position()
        if e.bypass:
            return t, e.end_time()
        sp = e.p["speed"]
        return (t - e.p["start"]) / sp, (e.end_time() - e.p["start"]) / sp

    def set_volume(self, v):
        self.sink.setVolume(v)

    def _switch_output(self):
        """La sortie du son a changé (Personnaliser, casque branché…) : on bascule sans perdre la position."""
        from .audio_out import output_device
        vol = self.sink.volume()
        was = self._started and not self._stop
        if self._started:
            self.sink.stop()
        self.sink.deleteLater()
        self.sink = QAudioSink(output_device(), self._fmt, self)
        self.sink.setBufferSize(LIVE_BLOCK * 4 * 4)
        self.sink.setVolume(vol)
        self._started = False
        if was:
            self.sink.start(self.device)
            self._started = True

    def play(self):
        if self.engine.orig is None:
            return
        if self.engine.ended:
            self.seek(0 if self.engine.bypass else self.engine.p["start"])
        # NB : on ne suspend jamais la carte son (resume() de Qt ne repart pas sous Windows) ;
        # en pause elle reçoit du silence, et la lecture reprend exactement où on s'était arrêté.
        # (comparé par nom : l'état renvoyé par la sortie n'est pas du même type que QAudio.* dans ce PySide6)
        if not self._started or self.sink.state().name in ("StoppedState", "SuspendedState"):
            if self._started:
                self.sink.stop()
            self.sink.start(self.device)
            self._started = True
        self.playing = True
        self.state_changed.emit(True)

    def pause(self):
        if self.playing:
            with self.lock:
                self.playing = False
                heard = self.play_pos / SR  # la reprise se fera depuis ce qu'on entendait
                self._flush()
                self.engine.seek(heard)
                self.play_pos = self.engine.pos
        self.state_changed.emit(False)

    def stop(self):
        self._stop = True
        if self._started:
            self.sink.stop()
            self._started = False
        self.playing = False
        self.state_changed.emit(False)

    def _on_end(self):
        self.pause()
        self.seek(0 if self.engine.bypass else self.engine.p["start"])
        self.finished.emit()
