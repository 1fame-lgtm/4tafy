"""Plugin intégré 4tafy : SLOWED + REVERB (le style « TikTok » : ralenti, grave, plein d'espace)."""

PLUGIN = {
    "id": "slowed_reverb",
    "name": "Slowed + Reverb",
    "version": "1.0",
    "author": "4tafy",
    "description": "Ralentit le son (plus grave, plus planant), ajoute une grande réverbe et un léger grain. "
                   "Le style « slowed + reverb » de TikTok en un clic.",
    "suffix": "Slowed + Reverb",
    "params": [
        {"key": "speed", "label": "Vitesse", "type": "slider", "min": 70, "max": 95, "step": 1,
         "default": 85, "unit": " %"},
        {"key": "reverb", "label": "Réverbe", "type": "slider", "min": 0, "max": 100, "step": 1,
         "default": 45, "unit": " %"},
        {"key": "bass", "label": "Graves en plus", "type": "slider", "min": 0, "max": 8, "step": 0.5,
         "default": 3, "unit": " dB"},
        {"key": "grain", "label": "Grain vinyle", "type": "slider", "min": 0, "max": 40, "step": 1,
         "default": 8, "unit": " %"},
        {"key": "width", "label": "Largeur stéréo", "type": "slider", "min": 80, "max": 160, "step": 1,
         "default": 120, "unit": " %"},
    ],
}


def process(audio, sr, params, ctx):
    p = params
    ctx.progress(0.1, "Ralenti + réverbe…")
    b = float(p["bass"])
    y = ctx.effects(audio, speed=p["speed"] / 100, reverb=p["reverb"], lofi=p["grain"], width=p["width"],
                    eq=[b, b * 0.6, 0, 0, -1.5, -3])
    ctx.progress(0.9, "Mise au même volume…")
    return ctx.match(y, audio)
