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
    parts = [(start, end)]
    if params["inner"]:                       # longs silences au milieu : on n'en garde que la durée voulue
        room = int(params["max_gap"] * sr)
        parts, a = [], start
        for i, j in zip(idx[:-1], idx[1:]):
            g0, g1 = (i + 1) * hop, j * hop
            if g1 - g0 > room:                # moitié après le son, moitié avant le suivant : ni fin ni attaque coupées
                parts.append((a, g0 + room // 2))
                a = g1 - (room - room // 2)
        parts.append((a, end))
    f = int(0.012 * sr)
    r = (np.sin(np.linspace(0, np.pi / 2, f, dtype=np.float32)) ** 2)[:, None]
    out = [audio[parts[0][0]: parts[0][1]].copy()]
    for a, z in parts[1:]:                    # raccords en fondu enchaîné : pas de clic
        seg = audio[a:z].copy()
        k = min(f, len(seg), len(out[-1]))
        if k == f:
            seg[:f] = seg[:f] * r + out[-1][-f:] * (1 - r)
            out[-1] = out[-1][:-f]
        out.append(seg)
    cut = np.concatenate(out)
    k = min(len(cut) // 4, f)                 # micro-fondus aux bords
    if k > 0:
        cut[:k] *= np.linspace(0, 1, k, dtype=np.float32)[:, None]
        cut[-k:] *= np.linspace(1, 0, k, dtype=np.float32)[:, None]
    ctx.progress(1.0, f"{(len(audio) - len(cut)) / sr:.1f} s de silence retirées")
    return cut
