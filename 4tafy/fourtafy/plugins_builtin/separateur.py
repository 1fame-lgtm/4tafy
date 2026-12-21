"""Plugin intégré 4tafy : SÉPARATEUR VOIX / INSTRU (karaoké ou a cappella), sans IA.

La voix principale est presque toujours au centre du mixage (identique à gauche et à droite).
On repère, pour chaque fréquence et à chaque instant, ce qui est « centré », puis on le retire
(instrumental / karaoké) ou on ne garde que lui (voix / a cappella). Les graves restent dans
l'instrumental. Résultat correct sur la plupart des mixages stéréo, pas au niveau d'une IA dédiée.
"""
import numpy as np

PLUGIN = {
    "id": "separateur",
    "name": "Séparateur voix / instru",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Crée une version karaoké (sans la voix) ou a cappella (voix seule) d'un son, par analyse "
                   "stéréo du mixage. Fonctionne sans IA, en quelques secondes.",
    "suffix": "Instrumental",
    "params": [
        {"key": "keep", "label": "Garder", "type": "choice",
         "choices": ["Instrumental (karaoké)", "Voix (a cappella)"], "default": "Instrumental (karaoké)"},
        {"key": "strength", "label": "Force de la séparation", "type": "slider", "min": 40, "max": 160,
         "step": 5, "default": 100, "unit": " %"},
    ],
}


def process(audio, sr, params, ctx):
    dsp = ctx.dsp
    keep = "voix" if params["keep"].startswith("Voix") else "instrumental"
    ctx.set_output(suffix="A cappella" if keep == "voix" else "Instrumental")
    if float(np.mean(np.abs(audio[:, 0] - audio[:, 1]))) < 1e-4:
        raise RuntimeError("ce son est en mono : la séparation a besoin d'un mixage stéréo")
    strength = params["strength"] / 100
    chunk, ov = sr * 30, sr * 2
    out = np.zeros_like(audio)
    pos = 0
    while pos < len(audio):  # par tranches de 30 s : peu de mémoire, raccords en fondu
        a, b = max(0, pos - ov), min(len(audio), pos + chunk + ov)
        y = dsp.separate(audio[a:b], keep, strength)
        y = np.pad(y, ((0, max(0, (b - a) - len(y))), (0, 0)))[: b - a]
        w = np.ones(b - a, np.float32)
        if a > 0:
            w[:ov] = np.linspace(0, 1, ov)
        if b < len(audio):
            w[-ov:] = np.linspace(1, 0, ov)
        out[a:b] += y * w[:, None]
        pos += chunk
        ctx.progress(min(0.9, pos / len(audio)), "Séparation…")
    # on remonte le niveau (la séparation retire de l'énergie)
    lu = dsp.loudness_lufs(out)
    if lu > -60:
        out = out * 10 ** ((-14 - lu) / 20)
    ctx.progress(1.0, "Terminé")
    return ctx.limit(out.astype(np.float32))
