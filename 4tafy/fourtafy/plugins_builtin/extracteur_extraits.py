"""Plugin intégré 4tafy : EXTRACTEUR D'EXTRAITS — crée l'extrait le plus accrocheur (le refrain), calé sur les mesures."""
import numpy as np

PLUGIN = {
    "id": "extracteur_extraits",
    "name": "Extracteur d'extraits",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Trouve automatiquement le passage le plus accrocheur (souvent le refrain) et en fait un extrait "
                   "de 15 à 60 s, calé sur les mesures, avec fondus. Idéal pour un statut, une story ou une sonnerie.",
    "suffix": "Extrait",
    "params": [
        {"key": "length", "label": "Durée de l'extrait", "type": "slider", "min": 10, "max": 60, "step": 5, "default": 30, "unit": " s"},
        {"key": "fade", "label": "Fondus", "type": "slider", "min": 0, "max": 4, "step": 0.5, "default": 1.5, "unit": " s"},
    ],
}


def process(audio, sr, params, ctx):
    length = float(params["length"])
    if len(audio) / sr <= length + 2:
        raise RuntimeError("le son est déjà plus court que l'extrait demandé")
    ctx.progress(0.2, "Recherche du passage le plus accrocheur…")
    bpm = ctx.bpm or ctx.estimate_bpm(audio) or 120
    beats = ctx.dsp.beat_track(audio, bpm)
    bars = beats[::4] if len(beats) > 8 else np.arange(0, len(audio) / sr, 2.0)
    onset, fps = ctx.dsp.onset_envelope(audio)
    hop = sr // 4
    n = len(audio) // hop
    rms = np.sqrt(np.mean(audio[: n * hop].reshape(n, hop, 2) ** 2, axis=(1, 2)))
    best, best_s = 0.0, -1.0
    for b in bars:
        if b + length > len(audio) / sr or b < len(audio) / sr * 0.08:   # on évite l'intro pure
            continue
        a, z = int(b * 4), int((b + length) * 4)
        energy = float(np.mean(rms[a:z]))
        rhythm = float(np.mean(onset[int(b * fps): int((b + length) * fps)]))
        s = energy * (1 + 0.15 * rhythm)
        if s > best_s:
            best_s, best = s, b
    i0, i1 = int(best * sr), int((best + length) * sr)
    out = audio[i0:i1].copy()
    f = min(int(params["fade"] * sr) or int(0.01 * sr), len(out) // 3)      # sans fondu : juste de quoi éviter un clic
    r = (np.sin(np.linspace(0, np.pi / 2, f, dtype=np.float32)) ** 2)[:, None]
    out[:f] *= r
    out[-f:] *= r[::-1]
    m, s = divmod(int(best), 60)
    ctx.set_output(suffix=f"Extrait {int(length)} s")
    ctx.progress(1.0, f"Extrait pris à {m}:{s:02d}")
    return out
