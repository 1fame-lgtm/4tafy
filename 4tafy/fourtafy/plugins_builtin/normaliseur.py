"""Plugin intégré 4tafy : NORMALISEUR — met chaque son au même volume perçu (LUFS).

Mesure le volume perçu (norme EBU R128 / LUFS, comme Spotify ou YouTube), ajuste le gain vers la
cible choisie, puis un limiteur garantit qu'aucune crête ne dépasse le plafond.
Astuce : « Appliquer à → Tous les sons » + « Remplacer les originaux » = toute ta bibliothèque au
même volume, une bonne fois pour toutes.
"""
import numpy as np

TARGETS = {
    "-14 LUFS (Spotify / YouTube)": -14.0,
    "-11 LUFS (fort, style radio)": -11.0,
    "-9 LUFS (très fort, club)": -9.0,
    "-16 LUFS (Apple Music, plus doux)": -16.0,
    "-23 LUFS (TV / diffusion)": -23.0,
}

PLUGIN = {
    "id": "normaliseur",
    "name": "Normaliseur de volume",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Met les sons au même volume perçu (LUFS, comme Spotify / YouTube). Applique-le à toute la "
                   "bibliothèque en remplaçant les originaux pour ne plus jamais toucher au volume.",
    "suffix": "Normalisé",
    "params": [
        {"key": "target", "label": "Cible", "type": "choice", "choices": list(TARGETS),
         "default": "-14 LUFS (Spotify / YouTube)"},
        {"key": "ceiling", "label": "Plafond des crêtes", "type": "slider", "min": -3, "max": -0.1, "step": 0.1,
         "default": -1.0, "unit": " dB"},
    ],
}


def process(audio, sr, params, ctx):
    target = TARGETS.get(params["target"], -14.0)
    ctx.progress(0.2, "Mesure du volume perçu…")
    lu = ctx.dsp.loudness_lufs(audio)
    if lu <= -60:
        raise RuntimeError("son silencieux")
    gain = 10 ** ((target - lu) / 20)
    ctx.set_output(suffix=f"{target:.0f} LUFS")
    ctx.progress(0.6, f"{lu:.1f} LUFS → {target:.0f} LUFS…")
    y = (audio * gain).astype(np.float32)
    y = ctx.limit(y, ceiling=10 ** (params["ceiling"] / 20))
    ctx.progress(1.0, "Terminé")
    return y
