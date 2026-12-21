"""Plugin intégré 4tafy : COUPE-SILENCES — retire les blancs au début et à la fin d'un son,
et (en option) raccourcit les longs silences au milieu. Idéal sur toute une playlist."""
import numpy as np

PLUGIN = {
    "id": "coupe_silences",
    "name": "Coupe-silences",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Retire les blancs au début et à la fin des sons et peut raccourcir les longs silences au "
                   "milieu. Applique-le à toute une playlist pour des enchaînements sans trou.",
    "suffix": "Sans silences",
    "params": [
        {"key": "threshold", "label": "Seuil du silence", "type": "slider", "min": -70, "max": -30, "step": 1,
         "default": -48, "unit": " dB"},
        {"key": "margin", "label": "Marge gardée", "type": "slider", "min": 0, "max": 1000, "step": 10,
         "default": 120, "unit": " ms"},
        {"key": "inner", "label": "Raccourcir aussi les longs silences au milieu", "type": "bool", "default": False},
        {"key": "max_gap", "label": "Silence maximum au milieu", "type": "slider", "min": 0.3, "max": 5,
         "step": 0.1, "default": 1.5, "unit": " s"},
    ],
}


def process(audio, sr, params, ctx):
    hop = int(sr * 0.02)
    n = len(audio) // hop
    if n < 3:
        return audio
    rms = np.sqrt(np.mean(audio[: n * hop].reshape(n, hop, 2) ** 2, axis=(1, 2)))
    loud = 20 * np.log10(rms + 1e-9) > params["threshold"]
    idx = np.where(loud)[0]
    if not len(idx):
        raise RuntimeError("le son est entièrement silencieux à ce seuil")
    margin = int(params["margin"] / 1000 * sr)
    start = max(0, idx[0] * hop - margin)
    end = min(len(audio), (idx[-1] + 1) * hop + margin)
    ctx.progress(0.5, "Découpe…")
    if not params["inner"]:
        cut = audio[start:end].copy()
    else:
        max_gap = int(params["max_gap"] * sr / hop)
        keep = np.ones(n, bool)
        run = 0
        for i in range(idx[0], idx[-1] + 1):
            run = run + 1 if not loud[i] else 0
            if run > max_gap:
                keep[i] = False
        mask = np.repeat(keep, hop)
        mask = np.concatenate([mask, np.ones(len(audio) - len(mask), bool)])
        mask[:start] = False
        mask[end:] = False
        cut = audio[mask].copy()
    f = min(len(cut) // 4, int(0.01 * sr))  # micro-fondus : pas de clic aux bords
    if f > 0:
        cut[:f] *= np.linspace(0, 1, f, dtype=np.float32)[:, None]
        cut[-f:] *= np.linspace(1, 0, f, dtype=np.float32)[:, None]
    removed = (len(audio) - len(cut)) / sr
    ctx.progress(1.0, f"{removed:.1f} s de silence retirées")
    return cut
