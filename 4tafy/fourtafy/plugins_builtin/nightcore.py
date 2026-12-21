"""Plugin intégré 4tafy : NIGHTCORE / SPED UP (accéléré, plus aigu… ou tonalité conservée)."""

PLUGIN = {
    "id": "nightcore",
    "name": "Nightcore / Sped up",
    "version": "1.0",
    "author": "4tafy",
    "description": "Accélère le son. Mode Nightcore : plus rapide ET plus aigu (voix « chipmunk »). "
                   "Mode Sped up : plus rapide en gardant la tonalité d'origine.",
    "suffix": "Nightcore",
    "params": [
        {"key": "speed", "label": "Vitesse", "type": "slider", "min": 105, "max": 160, "step": 1,
         "default": 125, "unit": " %"},
        {"key": "mode", "label": "Mode", "type": "choice",
         "choices": ["Nightcore (plus aigu)", "Sped up (tonalité gardée)"], "default": "Nightcore (plus aigu)"},
        {"key": "punch", "label": "Punch (compression)", "type": "slider", "min": 0, "max": 60, "step": 1,
         "default": 20, "unit": " %"},
        {"key": "bright", "label": "Brillance", "type": "slider", "min": 0, "max": 6, "step": 0.5,
         "default": 2, "unit": " dB"},
    ],
}


def process(audio, sr, params, ctx):
    p = params
    speed = p["speed"] / 100
    keep = p["mode"].startswith("Sped")
    br = float(p["bright"])
    if keep:
        ctx.set_output(suffix=f"Sped up {p['speed']:.0f} %")
        ctx.progress(0.1, "Accélération (tonalité gardée)…")
        fast = ctx.dsp._time_stretch(audio, 1 / speed)
        y = ctx.effects(fast, punch=p["punch"], eq=[0, 0, 0, 0, br, br], normalize=True)
    else:
        ctx.set_output(suffix=f"Nightcore {p['speed']:.0f} %")
        ctx.progress(0.1, "Accélération…")
        y = ctx.effects(audio, speed=speed, punch=p["punch"], eq=[0, 0, 0, 0, br, br], normalize=True)
    ctx.progress(1.0, "Terminé")
    return y
