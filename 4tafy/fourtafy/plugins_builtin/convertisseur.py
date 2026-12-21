"""Plugin intégré 4tafy : CONVERTISSEUR — MP3, WAV, FLAC ou OGG, débit au choix, un son ou toute une playlist."""

FORMATS = {"MP3": "mp3", "WAV (sans compression)": "wav", "FLAC (sans perte)": "flac", "OGG Vorbis": "ogg"}

PLUGIN = {
    "id": "convertisseur",
    "name": "Convertisseur",
    "category": "outil",
    "version": "1.0",
    "author": "4tafy",
    "description": "Convertit des sons en MP3, WAV, FLAC ou OGG (débit MP3 au choix). Avec « Remplacer les "
                   "originaux », toute une playlist change de format d'un coup.",
    "suffix": "MP3",
    "params": [
        {"key": "format", "label": "Format", "type": "choice", "choices": list(FORMATS), "default": "MP3"},
        {"key": "bitrate", "label": "Débit MP3", "type": "choice",
         "choices": ["128 kbit/s", "192 kbit/s", "256 kbit/s", "320 kbit/s"], "default": "320 kbit/s"},
        {"key": "normalize", "label": "Mettre au même volume (-14 LUFS)", "type": "bool", "default": False},
    ],
}


def process(audio, sr, params, ctx):
    fmt = FORMATS.get(params["format"], "mp3")
    kbps = int(params["bitrate"].split()[0])
    if fmt in ("flac", "ogg") and not ctx.dsp.soundfile_available():
        raise RuntimeError("le FLAC / OGG nécessite le composant « soundfile » (pip install soundfile)")
    label = f"MP3 {kbps}" if fmt == "mp3" else fmt.upper()
    ctx.set_output(fmt=fmt, bitrate=kbps, suffix=label)
    y = audio
    if params["normalize"]:
        ctx.progress(0.3, "Mise au même volume…")
        lu = ctx.dsp.loudness_lufs(audio)
        if lu > -60:
            y = ctx.limit((audio * 10 ** ((-14 - lu) / 20)).astype("float32"), ceiling=0.891)
    ctx.progress(1.0, f"Conversion en {label}")
    return y
