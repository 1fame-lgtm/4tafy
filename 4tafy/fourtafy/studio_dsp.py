"""Moteur audio du Studio 4tafy (numpy + scipy).

Toutes les fonctions travaillent sur des tableaux float32 de forme (échantillons, 2) à 44,1 kHz,
avec des valeurs entre -1 et 1.
"""
import wave
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.ndimage import median_filter, uniform_filter

SR = 44100

# (fréquence, nom, type de filtre, Q)
EQ_BANDS = [
    (40, "Sub-basses", "lowshelf", 0.7),
    (120, "Basses", "peak", 0.8),
    (400, "Bas-médiums", "peak", 0.9),
    (1500, "Médiums", "peak", 0.9),
    (5000, "Présence", "peak", 0.9),
    (12000, "Aigus", "highshelf", 0.7),
]

DEFAULT_PARAMS = {
    "gain": 0.0,          # dB
    "eq": [0.0] * len(EQ_BANDS),  # dB par bande
    "speed": 1.0,         # vitesse « vinyle » (tempo + tonalité)
    "pitch": 0,           # demi-tons (garde le tempo)
    "beats": 0,           # 0-100 : impact des attaques (kicks, snares)
    "punch": 0,           # 0-100 : compression
    "reverb": 0,          # 0-100
    "width": 100,         # 0-200 % largeur stéréo
    "pan8d": 0,           # 0-100 : audio 8D
    "lofi": 0,            # 0-100
    "fade_in": 0.0,       # secondes
    "fade_out": 0.0,
    "start": 0.0,         # découpe (secondes du son d'origine)
    "end": None,
    "normalize": False,
}

PRESETS = {
    "Bass Boost": {"eq": [8, 6, 0, 0, 0, 1], "gain": -2, "normalize": True},
    "Slowed + Reverb": {"speed": 0.85, "reverb": 45, "eq": [2, 1, 0, 0, -2, -3]},
    "Nightcore": {"speed": 1.25, "eq": [0, 0, 0, 0, 2, 2]},
    "Audio 8D": {"pan8d": 60, "reverb": 22},
    "Lo-fi": {"lofi": 55, "reverb": 15, "eq": [0, 2, 0, -1, -4, -6]},
    "Voix claire": {"eq": [-3, -2, -1, 3, 4, 2]},
    "Club": {"beats": 55, "punch": 40, "eq": [5, 3, -1, 0, 2, 3], "normalize": True},
}


def params_with(overrides=None):
    p = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULT_PARAMS.items()}
    for k, v in (overrides or {}).items():
        p[k] = list(v) if isinstance(v, list) else v
    return p


# --------------------------------------------------------------------------- égaliseur
def biquad(kind, f0, gain_db, q, sr=SR):
    """Coefficients d'un filtre biquad (formules « Audio EQ Cookbook » de R. Bristow-Johnson)."""
    A = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * f0 / sr
    cs, sn = np.cos(w0), np.sin(w0)
    alpha = sn / (2 * q)
    if kind == "peak":
        b = [1 + alpha * A, -2 * cs, 1 - alpha * A]
        a = [1 + alpha / A, -2 * cs, 1 - alpha / A]
    else:
        sq = 2 * np.sqrt(A) * alpha
        if kind == "lowshelf":
            b = [A * ((A + 1) - (A - 1) * cs + sq), 2 * A * ((A - 1) - (A + 1) * cs), A * ((A + 1) - (A - 1) * cs - sq)]
            a = [(A + 1) + (A - 1) * cs + sq, -2 * ((A - 1) + (A + 1) * cs), (A + 1) + (A - 1) * cs - sq]
        else:  # highshelf
            b = [A * ((A + 1) + (A - 1) * cs + sq), -2 * A * ((A - 1) + (A + 1) * cs), A * ((A + 1) + (A - 1) * cs - sq)]
            a = [(A + 1) - (A - 1) * cs + sq, 2 * ((A - 1) - (A + 1) * cs), (A + 1) - (A - 1) * cs - sq]
    return np.array(b + a) / a[0]


def eq_sos_full(gains, sr=SR):
    """Les 6 bandes, même à 0 dB (filtre neutre) : utile pour garder l'état en temps réel."""
    return np.array([biquad(kind, f, g, q, sr) for (f, _, kind, q), g in zip(EQ_BANDS, gains)])


def eq_sos(gains):
    rows = [biquad(kind, f, g, q) for (f, _, kind, q), g in zip(EQ_BANDS, gains) if abs(g) > 0.05]
    return np.array(rows) if rows else None


def eq_response(gains, freqs):
    """Réponse en dB de l'égaliseur aux fréquences données (pour dessiner la courbe)."""
    sos = eq_sos(gains)
    if sos is None:
        return np.zeros_like(freqs, dtype=float)
    _, h = signal.sosfreqz(sos, worN=freqs, fs=SR)
    return 20 * np.log10(np.maximum(np.abs(h), 1e-6))


# --------------------------------------------------------------------------- tempo / tonalité
def _resample(x, ratio):
    """Change la longueur d'un facteur `ratio` (0.5 = deux fois plus court)."""
    fr = Fraction(ratio).limit_denominator(300)
    if fr == 1:
        return x
    return signal.resample_poly(x, fr.numerator, fr.denominator, axis=0).astype(np.float32)


def _nearest_peak(mag):
    """Pour chaque case de fréquence, l'indice du pic spectral le plus proche (cases en lignes, trames en colonnes)."""
    nb = mag.shape[0]
    k = np.arange(nb, dtype=np.int32)[:, None]
    pad = np.pad(mag, ((2, 2), (0, 0)), mode="edge")
    peak = (mag >= pad[:-4]) & (mag >= pad[1:-3]) & (mag >= pad[3:-1]) & (mag >= pad[4:])
    prev = np.maximum.accumulate(np.where(peak, k, np.int32(-1)), axis=0)
    nxt = np.minimum.accumulate(np.where(peak, k, np.int32(nb * 4))[::-1], axis=0)[::-1]
    use_prev = (prev >= 0) & ((k - prev) <= (nxt - k))
    out = np.where(use_prev, prev, nxt)
    return np.where(out >= nb, k, out)       # trame sans pic : chaque case garde sa phase


def _time_stretch(x, factor, n_fft=2048, hop=512):
    """Allonge (factor > 1) ou raccourcit le son sans changer la tonalité.

    Vocodeur de phase soigné :
    - « verrouillage de phase » (Laroche & Dolson) : les cases autour d'un pic gardent leur écart avec lui → pas
      d'effet métallique ;
    - une seule phase de référence pour les deux côtés, et l'écart gauche / droite d'origine est gardé tel quel →
      l'image stéréo ne bouge pas ;
    - sur une attaque (caisse claire, consonne), les cases qui s'allument reprennent leur phase d'origine → les
      coups restent nets au lieu de s'étaler ;
    - calcul par tranches : la mémoire ne grimpe pas sur un long mix.
    """
    x = np.asarray(x, np.float32)
    n_out = int(round(len(x) * factor))
    half, nb, ch = n_fft // 2, n_fft // 2 + 1, x.shape[1]
    win = signal.windows.hann(n_fft, sym=False).astype(np.float32)[:, None]
    pad = np.concatenate([np.zeros((half, ch), np.float32), x, np.zeros((n_fft + 2 * hop, ch), np.float32)])
    last = (len(pad) - n_fft) // hop - 1                       # dernière trame qui a une suivante
    total = n_out // hop + 1
    out = np.zeros((total * hop + n_fft, ch), np.float32)
    omega = (2 * np.pi * np.arange(nb) * hop / n_fft).astype(np.float32)[:, None]
    two_pi = np.float32(2 * np.pi)
    ref_gain = np.array([1.0, 0.8], np.float32)[:ch]           # jamais nul, même sur un son en opposition de phase
    acc = None
    for j0 in range(0, total, 512):
        steps = np.minimum(np.arange(j0, min(total, j0 + 512)) / factor, last - 1e-3)
        i = steps.astype(int)
        frac = (steps - i).astype(np.float32)
        a, b = i[0], i[-1] + 2
        frames = np.stack([pad[k * hop: k * hop + n_fft] for k in range(a, b)]) * win
        Z = np.fft.rfft(frames, axis=1).astype(np.complex64)   # (trames, cases, côtés)
        M = (Z @ ref_gain).T                                   # référence commune (cases, trames)
        mg, an = np.abs(M), np.angle(M).astype(np.float32)
        q = i - a
        ang0 = an[:, q]
        dphi = an[:, q + 1] - ang0 - omega
        dphi = dphi - two_pi * np.round(dphi / two_pi) + omega
        start = ang0[:, :1] if acc is None else acc
        run = np.concatenate([start, start + np.cumsum(dphi, axis=1, dtype=np.float32)], axis=1)
        # attaques : trames où beaucoup d'énergie apparaît d'un coup
        rise = np.maximum(0, mg[:, 1:] - mg[:, :-1]).sum(axis=0) / (mg[:, :-1].sum(axis=0) + 1e-6)
        hit = np.concatenate([[False], rise > 0.55])[q]
        hit[1:] &= i[1:] != i[:-1]
        if hit.any():
            prev = np.maximum(q - 1, 0)
            reset = hit[None, :] & (mg[:, q] > 1.8 * mg[:, prev])
            cols = np.arange(len(q), dtype=np.int32)[None, :]
            at = np.maximum.accumulate(np.where(reset, cols, np.int32(-1)), axis=1)
            rows = np.arange(nb)[:, None]
            safe = np.maximum(at, 0)
            shift = np.where(at >= 0, ang0[rows, safe] - run[rows, safe], np.float32(0))
            run[:, :-1] += shift
            run[:, -1] += shift[:, -1]
        acc = np.remainder(run[:, -1:], two_pi)
        run = run[:, :-1]
        pk = _nearest_peak((1 - frac) * mg[:, q] + frac * mg[:, q + 1])
        cols = np.arange(len(q))[None, :]
        turn = (run[pk, cols] - ang0[pk, cols]).T              # de combien tourner chaque case (même pour les 2 côtés)
        A0, A1 = Z[q], Z[q + 1]
        f = frac[:, None, None]
        m0 = np.abs(A0)
        Y = A0 * ((1 - f) + f * np.abs(A1) / np.maximum(m0, 1e-9)) * np.exp(1j * turn)[:, :, None]
        y = np.fft.irfft(Y, n=n_fft, axis=1).astype(np.float32) * win
        for k in range(len(q)):
            p = (j0 + k) * hop
            out[p: p + n_fft] += y[k]
    return out[half: half + n_out] / 1.5                        # somme des fenêtres de Hann au carré


def pitch_shift(x, semitones):
    if not semitones:
        return x
    r = 2 ** (semitones / 12)
    return _resample(_time_stretch(x, r), 1 / r)


# --------------------------------------------------------------------------- dynamique
def _envelope(mono, ms):
    a = np.exp(-1.0 / (SR * ms / 1000))
    return signal.lfilter([1 - a], [1, -a], np.abs(mono)).astype(np.float32)


def transient_boost(x, amount):
    """Fait ressortir les attaques (beats) : enveloppe rapide - enveloppe lente."""
    if amount <= 0:
        return x
    mono = x.mean(axis=1)
    fast, slow = _envelope(mono, 4), _envelope(mono, 70)
    attack = np.clip((fast - slow) / (slow + 1e-4), 0, 3)
    gain = 1 + (amount / 100) * 1.6 * attack
    return x * gain[:, None]


def compress(x, amount):
    if amount <= 0:
        return x
    thr_db = -6 - 24 * amount / 100
    ratio = 2 + 4 * amount / 100
    env = _envelope(x.mean(axis=1), 15)
    env_db = 20 * np.log10(env + 1e-6)
    gr = np.minimum(0, (thr_db - env_db) * (1 - 1 / ratio))
    makeup = -thr_db * (1 - 1 / ratio) * 0.5
    return x * (10 ** ((gr + makeup) / 20))[:, None].astype(np.float32)


# --------------------------------------------------------------------------- effets
def lofi(x, amount):
    if amount <= 0:
        return x
    a = amount / 100
    cutoff = 16000 * (1 - a) + 2800 * a
    sos = signal.butter(4, cutoff, fs=SR, output="sos")
    y = signal.sosfilt(sos, x, axis=0).astype(np.float32)
    bits = 16 - 9 * a
    q = 2 ** bits
    y = np.round(y * q) / q
    rng = np.random.default_rng(4)
    crackle = (rng.random(len(y)) > 0.9997) * rng.normal(0, 0.08 * a, len(y))
    hiss = rng.normal(0, 0.004 * a, len(y))
    return (y + (crackle + hiss)[:, None]).astype(np.float32)


def stereo_width(x, width):
    if width == 100:
        return x
    m = (x[:, 0] + x[:, 1]) / 2
    s = (x[:, 0] - x[:, 1]) / 2 * (width / 100)
    return np.stack([m + s, m - s], axis=1).astype(np.float32)


def audio_8d(x, amount):
    """Le son tourne autour de la tête (panoramique automatique)."""
    if amount <= 0:
        return x
    a = amount / 100
    rate = 0.06 + 0.14 * a
    t = np.arange(len(x)) / SR
    theta = (np.sin(2 * np.pi * rate * t) + 1) * np.pi / 4
    m = x.mean(axis=1)
    moving = np.stack([m * np.cos(theta), m * np.sin(theta)], axis=1) * np.sqrt(2)
    return ((1 - a) * x + a * moving).astype(np.float32)


def reverb_ir(amount):
    """Réponse impulsionnelle stéréo de la réverbe, façon vraie salle :
    - premières réflexions (murs proches), différentes à gauche et à droite → espace large ;
    - queue diffuse dont les aigus s'éteignent plus vite que les médiums (air, matériaux) ;
    - graves coupés dans la réverbe (< 160 Hz) : la basse reste nette, pas de « boue »."""
    a = amount / 100
    decay = 1.2 + 2.6 * a
    n = int(SR * decay)
    t = np.arange(n) / SR
    rng = np.random.default_rng(7)
    lo = signal.butter(2, 900, fs=SR, output="sos")
    hi = signal.butter(2, 4500, btype="high", fs=SR, output="sos")
    cut = signal.butter(2, 160, btype="high", fs=SR, output="sos")
    soft = signal.butter(1, 9000, fs=SR, output="sos")
    pre = int(0.018 * SR)
    irs = []
    for ch in range(2):
        noise = rng.normal(0, 1, n)
        low = signal.sosfilt(lo, noise)
        high = signal.sosfilt(hi, noise)
        mid = noise - low - high
        tail = (low * np.exp(-6.9 * t / (decay * 0.8)) + mid * np.exp(-6.9 * t / decay)
                + high * np.exp(-6.9 * t / (decay * 0.45)))
        tail *= np.clip(t / 0.03, 0, 1)                      # la queue arrive en douceur
        diffuse = np.zeros(n)
        diffuse[pre:] = tail[: n - pre]
        diffuse /= np.sqrt(np.sum(diffuse ** 2))
        early = np.zeros(n)
        for k in range(10):                                  # premières réflexions (≈ 25 % de l'énergie)
            d = int(SR * (0.006 + rng.random() * 0.055)) + 7 * ch
            if d < n:
                early[d] += (1 - 0.08 * k) * rng.choice([-1, 1])
        early *= np.sqrt(0.25 / np.sum(early ** 2))
        ir = signal.sosfilt(soft, signal.sosfilt(cut, diffuse + early))
        irs.append(ir / np.sqrt(np.sum(ir ** 2)))
    return np.stack(irs, axis=1).astype(np.float32)


def reverb_mix(dry, wet, amount):
    a = amount / 100
    return ((1 - 0.35 * a) * dry + 0.55 * a * wet).astype(np.float32)


def reverb(x, amount):
    if amount <= 0:
        return x
    ir = reverb_ir(amount)
    wet = np.stack([signal.oaconvolve(x[:, ch], ir[:, ch])[: len(x)] for ch in range(2)], axis=1)
    return reverb_mix(x, wet, amount)


def fades(x, fade_in, fade_out):
    n = len(x)
    if fade_in > 0:
        k = min(n, int(fade_in * SR))
        x[:k] *= (np.sin(np.linspace(0, np.pi / 2, k)) ** 2)[:, None]
    if fade_out > 0:
        k = min(n, int(fade_out * SR))
        x[n - k:] *= (np.cos(np.linspace(0, np.pi / 2, k)) ** 2)[:, None]
    return x


# --------------------------------------------------------------------------- rendu complet
def render(audio, p, cache=None):
    """Applique tous les réglages ; renvoie (son, infos).

    `cache` (dict) garde le résultat de l'étape lente (découpe + tonalité) entre deux rendus.
    """
    start = int(max(0.0, p["start"]) * SR)
    end = int(p["end"] * SR) if p["end"] else len(audio)
    key = (start, end, p["pitch"], id(audio))
    if cache is not None and cache.get("key") == key:
        x = cache["data"].copy()
    else:
        x = audio[start:max(start + SR // 10, end)].astype(np.float32, copy=True)
        x = pitch_shift(x, p["pitch"])
        if cache is not None:
            cache["key"], cache["data"] = key, x.copy()
    if abs(p["speed"] - 1) > 1e-3:
        x = _resample(x, 1 / p["speed"])
    sos = eq_sos(p["eq"])
    if sos is not None:
        x = signal.sosfilt(sos, x, axis=0).astype(np.float32)
    x = transient_boost(x, p["beats"])
    x = compress(x, p["punch"])
    x = lofi(x, p["lofi"])
    x = stereo_width(x, p["width"])
    x = audio_8d(x, p["pan8d"])
    x = reverb(x, p["reverb"])
    if p["gain"]:
        x *= 10 ** (p["gain"] / 20)
    x = fades(x, p["fade_in"], p["fade_out"])
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    limited = False
    norm_gain = 1.0
    if p["normalize"] and peak > 0:
        norm_gain = 0.891 / peak  # -1 dBFS
        x *= norm_gain
        peak = 0.891
    elif peak > 1.0:  # protection contre la saturation
        x /= peak * 1.0001
        limited = True
    rms = float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
    info = {"duration": len(x) / SR, "peak_db": 20 * np.log10(max(peak, 1e-6)),
            "rms_db": 20 * np.log10(max(rms, 1e-6)), "limited": limited, "norm_gain": norm_gain}
    return x, info


# --------------------------------------------------------------------------- analyse
def estimate_bpm(audio):
    """Tempo approximatif (BPM) : flux spectral des attaques + autocorrélation en peigne."""
    mono = audio[SR * 5: SR * 95].mean(axis=1)
    if len(mono) < SR * 8:
        mono = audio.mean(axis=1)
    if len(mono) < SR * 4:
        return 0
    mono = signal.resample_poly(mono, 1, 4)  # 11 kHz suffisent
    sr, n_fft, hop = SR / 4, 1024, 128
    _, _, Z = signal.stft(mono, nperseg=n_fft, noverlap=n_fft - hop)
    mag = np.log1p(1000 * np.abs(Z))
    flux = np.maximum(0, np.diff(mag, axis=1)).sum(axis=0)
    flux = np.maximum(flux - signal.medfilt(flux, 15), 0)
    fps = sr / hop
    ac = signal.correlate(flux, flux, mode="full", method="fft")[len(flux) - 1:]
    if ac[0] <= 0:
        return 0
    ac /= ac[0]
    best, best_score = 0, -1.0
    for bpm in np.arange(60, 200, 0.5):
        lag = fps * 60 / bpm
        score = 0.0
        for k, w in ((1, 1.0), (2, 0.5), (3, 0.33), (4, 0.25)):
            L = lag * k
            i = int(L)
            if i + 1 < len(ac):
                fr = L - i
                score += w * ((1 - fr) * ac[i] + fr * ac[i + 1])
        score *= np.exp(-0.5 * (np.log2(bpm / 120) / 0.5) ** 2)  # préférence autour de 120
        if score > best_score:
            best_score, best = score, bpm
    return int(round(best))


def onset_envelope(audio, hop=512):
    """Force des attaques (flux spectral), normalisée. Renvoie (enveloppe, images par seconde)."""
    mono = audio.mean(axis=1)
    _, _, Z = signal.stft(mono, nperseg=2048, noverlap=2048 - hop, boundary=None, padded=False)
    mag = np.log1p(100 * np.abs(Z))
    flux = np.maximum(0, np.diff(mag, axis=1)).mean(axis=0)
    flux = np.maximum(flux - np.convolve(flux, np.ones(43) / 43, "same"), 0)
    return flux / (flux.std() + 1e-9), SR / hop


def beat_period(beats):
    """Durée d'un temps (s), mesurée par régression sur tous les temps : précision bien
    meilleure que la résolution d'analyse (les intervalles un par un sont arrondis)."""
    if len(beats) < 4:
        return 0.0
    return float(np.polyfit(np.arange(len(beats)), beats, 1)[0])


def beat_track(audio, bpm, tightness=100):
    """Instants (secondes) de chaque temps du morceau.

    Suivi par programmation dynamique (D. Ellis, 2007) : suit les petites variations de tempo
    au lieu d'une grille rigide, puis vérifie que les temps tombent sur les kicks et pas sur les contretemps.
    """
    if not bpm:
        return np.array([])
    o, fps = onset_envelope(audio)
    period = 60 * fps / bpm
    g = signal.windows.gaussian(max(3, int(period)), period / 16)
    o = np.convolve(o, g / g.sum() * 4, "same")
    n = len(o)
    if n < 4 * period:
        return np.arange(0, len(audio) / SR, 60 / bpm)
    taus = np.arange(int(period / 2), int(2 * period) + 1)
    pen = -tightness * np.log(taus / period) ** 2
    score = o.copy()
    back = np.full(n, -1)
    for t in range(taus[0], n):
        c = t - taus
        v = c >= 0
        vals = score[c[v]] + pen[v]
        k = int(np.argmax(vals))
        if vals[k] > 0:
            score[t] = o[t] + vals[k]
            back[t] = c[v][k]
    last = n - int(period) + int(np.argmax(score[n - int(period):]))
    beats = []
    while last >= 0:
        beats.append(last)
        last = back[last]
    beats = np.array(beats[::-1], dtype=float) / fps
    # temps sur les attaques graves (kick) et pas sur les contretemps
    low = signal.sosfilt(signal.butter(2, 100, fs=SR, output="sos"), audio.mean(axis=1))
    hop = 512
    m = len(low) // hop
    env = np.sqrt(np.mean(low[: m * hop].reshape(m, hop) ** 2, axis=1))
    att = np.maximum(0, np.diff(env, prepend=env[0]))
    half = float(np.median(np.diff(beats))) / 2 if len(beats) > 2 else 30 / bpm

    def strength(times):
        idx = np.clip(np.round(times * fps).astype(int), 0, m - 3)
        return float(np.mean([att[i: i + 3].max() for i in idx])) if len(idx) else 0.0

    if strength(beats + half) > 1.3 * strength(beats):
        beats = beats + half
    # on prolonge la grille jusqu'au début et à la fin du morceau (pas = tempo moyen précis)
    step = beat_period(beats) or 60 / bpm
    dur = len(audio) / SR
    before = np.arange(beats[0] - step, -1e-9, -step)[::-1] if len(beats) else np.array([])
    after = np.arange(beats[-1] + step, dur, step) if len(beats) else np.arange(0, dur, step)
    return np.concatenate([before, beats, after])


def peaks(audio, buckets=1400):
    mono = np.abs(audio).max(axis=1) if audio.ndim == 2 else np.abs(audio)
    n = len(mono) // buckets
    if n < 1:
        return mono
    return mono[: n * buckets].reshape(buckets, n).max(axis=1)


# --------------------------------------------------------------------------- export
# Format des sons CRÉÉS par 4tafy (Studio, 8D, plugins, fusions, découpes) : FLAC = sans perte (le fichier est
# compressé, et décompressé à la lecture, sans rien perdre). Réglable dans Paramètres (« created_format »).
CREATED_FORMAT = "flac"


def to_int16(x):
    return (np.clip(x, -1, 1) * 32767).astype("<i2")


def to_int16_dither(x):
    """Conversion en 16 bits (qualité CD) avec un dither TPDF : l'arrondi devient un souffle inaudible au lieu
    d'une légère distorsion sur les passages calmes et les fondus."""
    rng = np.random.default_rng()
    d = (rng.random(x.shape, dtype=np.float32) - rng.random(x.shape, dtype=np.float32))
    return np.clip(np.round(np.clip(x, -1, 1) * 32767 + d), -32768, 32767).astype("<i2")


def created_ext():
    """Extension des sons créés selon le réglage (et ce qui est installé)."""
    if CREATED_FORMAT == "flac" and soundfile_available():
        return ".flac"
    if CREATED_FORMAT == "mp3" and mp3_available():
        return ".mp3"
    return ".flac" if soundfile_available() else ".wav"


def write_flac(path, x):
    """FLAC sans perte, 16 bits / 44,1 kHz (qualité CD, comme Apple Music Lossless), compression maximale."""
    import soundfile as sf
    sf.write(str(path), to_int16_dither(x), SR, format="FLAC", subtype="PCM_16",
             compression_level=1.0)


def write_created(path, x):
    """Écrit un son créé dans le format donné par son extension (.flac / .mp3 / .wav)."""
    ext = Path(path).suffix.lower()
    if ext == ".flac":
        return write_flac(path, x)
    if ext == ".mp3":
        return write_mp3(path, x)
    return write_wav(path, x)


def write_wav(path, x):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(to_int16(x).tobytes())


def mp3_available():
    try:
        import lameenc  # noqa: F401
        return True
    except ImportError:
        return False


def write_mp3(path, x, kbps=256):
    import lameenc
    enc = lameenc.Encoder()
    enc.set_bit_rate(kbps)
    enc.set_in_sample_rate(SR)
    enc.set_channels(2)
    enc.set_quality(5)  # qualité standard de LAME : ~2× plus rapide, inaudible à 256 kbps
    data = enc.encode(to_int16(x).tobytes()) + enc.flush()
    with open(path, "wb") as f:
        f.write(data)


# --------------------------------------------------------------------------- outils pour les plugins
def loudness_lufs(x):
    """Volume perçu en LUFS (norme ITU-R BS.1770 / EBU R128 : pondération K, blocs de 400 ms, double seuil)."""
    if len(x) < SR // 2:
        return -70.0
    # les deux filtres de la norme, recalculés pour notre fréquence d'échantillonnage
    k, q = np.tan(np.pi * 1681.974450955533 / SR), 0.7071752369554196
    vh = 10 ** (3.999843853973347 / 20)
    vb = vh ** 0.4996667741545416
    shelf = np.array([vh + vb * k / q + k * k, 2 * (k * k - vh), vh - vb * k / q + k * k,
                      1 + k / q + k * k, 2 * (k * k - 1), 1 - k / q + k * k])
    shelf /= shelf[3]
    k, q = np.tan(np.pi * 38.13547087602444 / SR), 0.5003270373238773
    a0 = 1 + k / q + k * k
    hp = np.array([1, -2, 1, 1, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    y = signal.sosfilt(np.stack([shelf, hp]), x, axis=0)
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    e = np.concatenate([[0.0], np.cumsum(np.sum(y ** 2, axis=1))])
    i = np.arange(0, len(y) - blk + 1, hop)
    if not len(i):
        return -70.0
    ms = (e[i + blk] - e[i]) / blk
    ms = ms[ms > 10 ** ((-70 + 0.691) / 10)]
    if not len(ms):
        return -70.0
    gated = ms[ms > np.mean(ms) * 0.1]
    return float(10 * np.log10(np.mean(gated if len(gated) else ms)) - 0.691)


KEY_NAMES = ["Do", "Do#", "Ré", "Mi♭", "Mi", "Fa", "Fa#", "Sol", "La♭", "La", "Si♭", "Si"]
KEY_SHORT = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
_CAMELOT_MAJ = ["8B", "3B", "10B", "5B", "12B", "7B", "2B", "9B", "4B", "11B", "6B", "1B"]
_CAMELOT_MIN = ["5A", "12A", "7A", "2A", "9A", "4A", "11A", "6A", "1A", "8A", "3A", "10A"]


def chroma(x):
    """Énergie de chaque note (Do → Si) sur tout le morceau : on ne garde que les pics du spectre (les vraies
    notes, pas la batterie), on tient compte de l'accordage du morceau, et chaque instant compte autant."""
    mono = signal.resample_poly(x[: SR * 180].mean(axis=1), 1, 4)
    sr = SR / 4
    n_fft = 8192
    f, _, Z = signal.stft(mono, fs=sr, nperseg=n_fft, noverlap=n_fft // 2)
    lo, hi = int(np.searchsorted(f, 80)), int(np.searchsorted(f, 2100))
    mag = np.abs(Z[lo - 1: hi + 1])
    mid = mag[1:-1]
    pk = (mid > mag[:-2]) & (mid >= mag[2:]) & (mid > 0.02 * mag.max(axis=0, keepdims=True) + 1e-9)
    r, c = np.nonzero(pk)
    if not len(r):
        return np.zeros(12)
    a, b, d = (np.log(mag[r + k, c] + 1e-12) for k in (0, 1, 2))
    off = np.clip(0.5 * (a - d) / (a - 2 * b + d - 1e-12), -0.5, 0.5)       # fréquence exacte du pic (parabole)
    freq = (r + lo + off) * sr / n_fft
    note = 12 * np.log2(freq / 440) + 9
    w = np.sqrt(mid[r, c] / (mag.max(axis=0)[c] + 1e-9)) * np.interp(freq, [80, 130, 700, 2100], [0.6, 1, 1, 0.25])
    tune = np.angle(np.sum(w * np.exp(2j * np.pi * note))) / (2 * np.pi)     # écart au La 440 (en demi-tons)
    note = note - tune
    near = np.round(note)
    w = w * np.exp(-0.5 * ((note - near) / 0.2) ** 2)
    out = np.zeros(12)
    np.add.at(out, near.astype(int) % 12, w)
    return out


def estimate_key(x):
    """Tonalité (méthode Krumhansl-Schmuckler). Renvoie (index de la note, 'majeur'|'mineur', libellé, Camelot)."""
    c = chroma(x)
    best = (-2, 0, "majeur")
    for root in range(12):
        for prof, mode in ((_MAJOR, "majeur"), (_MINOR, "mineur")):
            r = np.corrcoef(c, np.roll(prof, root))[0, 1]
            if r > best[0]:
                best = (r, root, mode)
    _r, root, mode = best
    label = f"{KEY_NAMES[root]} {mode} ({KEY_SHORT[root]}{'m' if mode == 'mineur' else ''})"
    camelot = (_CAMELOT_MIN if mode == "mineur" else _CAMELOT_MAJ)[root]
    return root, mode, label, camelot


def voice_mask(f, pm, ps, held, hits, strength=1.0, low=130):
    """Part de la voix (0 à 1) dans chaque case : au centre, tenue, entre `low` et 11 kHz (voir separate)."""
    center = (pm / (pm + (3.0 * strength) * ps + 1e-12)) ** (2 * strength)
    tonal = held ** 2 / (held ** 2 + 1.5 * hits ** 2 + 1e-12)
    # les consonnes (s, ch, t) ressemblent à la batterie : dans l'aigu on garde donc une part de ce qui claque
    floor = np.interp(f, [0, 3000, 6000], [0.0, 0.05, 0.25])
    band = np.interp(f, [low * 0.7, low, 9000, 11000], [0, 1, 1, 0])
    return np.clip(center * np.maximum(tonal, floor) * band, 0, 1).astype(np.float32)


def separate(x, keep="instrumental", strength=1.0):
    """Sépare la voix du reste, sans IA. keep = « instrumental » (karaoké) ou « voix » (a cappella).

    Trois indices, pour chaque fréquence et à chaque instant :
    1. la voix est au CENTRE : identique à gauche et à droite ;
    2. elle est TENUE (des lignes dans le spectre), alors que la batterie, au centre elle aussi, fait des colonnes :
       la grosse caisse et la caisse claire restent donc dans l'instrumental ;
    3. elle vit entre 110 Hz et 11 kHz : la basse n'est pas touchée.
    Bon résultat sur les mixages stéréo classiques, sans atteindre une IA dédiée.
    """
    n_fft, hop = 4096, 1024
    f, _, ZL = signal.stft(x[:, 0], fs=SR, nperseg=n_fft, noverlap=n_fft - hop)
    _, _, ZR = signal.stft(x[:, 1], fs=SR, nperseg=n_fft, noverlap=n_fft - hop)
    ZL, ZR = ZL.astype(np.complex64), ZR.astype(np.complex64)
    mid = (ZL + ZR) / 2
    pm = np.maximum(uniform_filter(np.abs(mid) ** 2, size=(3, 3)), 0)
    ps = np.maximum(uniform_filter(np.abs(ZL - ZR) ** 2 / 4, size=(3, 3)), 0)
    top = int(np.searchsorted(f, 11000))
    mag = np.sqrt(pm[:top])
    held = median_filter(mag, size=(1, 11))                  # ce qui dure (voix, accords)
    hits = median_filter(mag, size=(25, 1))                  # ce qui claque sur tout le spectre (batterie)
    mask = np.zeros(mid.shape, np.float32)
    mask[:top] = voice_mask(f[:top, None], pm[:top], ps[:top], held, hits, strength)
    mask = uniform_filter(mask, size=(3, 3))
    V = mask * mid
    parts = (V, V) if keep == "voix" else (ZL - V, ZR - V)
    out = [signal.istft(Z, fs=SR, nperseg=n_fft, noverlap=n_fft - hop)[1] for Z in parts]
    n = min(len(out[0]), len(x))
    y = np.zeros((len(x), 2), np.float32)
    y[:n, 0], y[:n, 1] = out[0][:n], out[1][:n]
    return y


def soundfile_available():
    try:
        import soundfile  # noqa: F401
        return True
    except ImportError:
        return False


OUTPUT_FORMATS = {"mp3": "MP3", "wav": "WAV", "flac": "FLAC (sans perte)", "ogg": "OGG Vorbis"}


def write_audio(path, x, fmt="mp3", bitrate=256):
    """Écrit un fichier audio dans le format demandé (mp3 / wav / flac / ogg)."""
    fmt = fmt.lower()
    if fmt == "mp3":
        if not mp3_available():
            raise RuntimeError("le MP3 nécessite le composant « lameenc »")
        return write_mp3(path, x, kbps=int(bitrate))
    if fmt in ("flac", "ogg") and not soundfile_available():
        raise RuntimeError("le FLAC / OGG nécessite le composant « soundfile »")
    if fmt == "flac":
        return write_flac(path, x)
    if fmt == "ogg":
        import soundfile as sf
        # par petits paquets : en un seul bloc, l'encodeur Vorbis déborde de sa pile et ferme 4tafy (> 1 min de son)
        with sf.SoundFile(str(path), "w", SR, 2, format="OGG", subtype="VORBIS", compression_level=0.2) as f:
            for i in range(0, len(x), 16384):
                f.write(np.clip(x[i: i + 16384], -1, 1))
        return
    write_wav(path, x)
