"""EFFETS & OUTILS de 4tafy (page « Effets ») : une liste fixe de modules intégrés (fourtafy/plugins_builtin/).
Il n'y a plus d'installation de plugins externes ni de dossier perso : seuls les modules de KEPT sont chargés
(les fichiers d'anciennes versions restés sur le disque sont ignorés, l'updater ne supprimant jamais rien).

Chaque module définit PLUGIN = {"id", "name", "description", "suffix", "params", "type", "category"} et soit
process(audio, sr, params, ctx) (effet appliqué à un son), soit panel(api) -> QWidget (outil / fonction en direct).
"""
import importlib.util
import re
import traceback
from pathlib import Path

import numpy as np

from . import studio_dsp as dsp

BUILTIN_DIR = Path(__file__).resolve().parent / "plugins_builtin"
PARAM_TYPES = {"slider", "bool", "choice", "track"}
# effets, outils et fonctions en direct de la page « Effets » (le reste a été retiré en 1.08 ; « Spatialisation 3D /
# Concert » est devenue le mode scène du lecteur en 1.09)
KEPT = (
    "slowed_reverb", "nightcore",                                                   # effets
    "convertisseur", "coupe_silences", "extracteur_extraits", "normaliseur", "separateur",
    "analyse_qualite", "decoupeur", "doublons", "metadonnees", "pochettes_hd", "tonalite",  # outils
    "crossfade", "ecoute_avec_moi", "karaoke_direct", "minuteur",   # « mini_lecteur » : fusionné dans le
    # mini-lecteur de 4tafy en 1.18 (Ctrl+M, option « l'ouvrir quand je réduis 4tafy » dans Paramètres)
    "notifications", "radio", "retour_discord", "reveil", "statistiques",  # en direct
    # « statut_discord » : remplacé en 1.17 par l'activité Discord automatique (discord_presence.py)
)


class Plugin:
    def __init__(self, path, builtin):
        self.path = Path(path)
        self.builtin = builtin
        self.id = self.path.stem
        self.name = self.path.stem
        self.version = ""
        self.author = ""
        self.description = ""
        self.suffix = self.path.stem
        self.params = []
        self.process = None
        self.kind = "transform"   # « transform » : transforme un son ; « panel » : interface en direct
        self.category = "style"   # rangement dans la page : style / outil / direct
        self.panel = None         # pour les plugins « panel » : fonction panel(api) -> QWidget
        self.module = None
        self.last_output = {}
        self.error = ""

    @property
    def ok(self):
        return (self.process is not None or self.panel is not None) and not self.error

    def defaults(self):
        return {p["key"]: p.get("default") for p in self.params}


def _load(path, builtin):
    pl = Plugin(path, builtin)
    try:
        modname = "fourtafy_plugin_" + re.sub(r"\W", "_", pl.id)
        spec = importlib.util.spec_from_file_location(modname, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        meta = getattr(mod, "PLUGIN", None)
        if not isinstance(meta, dict):
            raise ValueError("le fichier doit définir PLUGIN = {...}")
        pl.kind = meta.get("type", "transform")
        pl.category = meta.get("category") or ("direct" if pl.kind == "panel" else "style")
        pl.module = mod
        if pl.kind == "panel":
            if not callable(getattr(mod, "panel", None)):
                raise ValueError("un plugin « panel » doit définir une fonction panel(api) qui renvoie un widget")
            pl.panel = mod.panel
        fn = getattr(mod, "process", None)
        if pl.kind != "panel" and not callable(fn):
            raise ValueError("le fichier doit définir une fonction process(audio, sr, params, ctx)")
        pl.id = str(meta.get("id") or pl.id)
        pl.name = str(meta.get("name") or pl.id)
        pl.version = str(meta.get("version", ""))
        pl.author = str(meta.get("author", ""))
        pl.description = str(meta.get("description", ""))
        pl.suffix = str(meta.get("suffix") or pl.name)
        params = []
        for p in meta.get("params", []):
            if p.get("type") not in PARAM_TYPES or "key" not in p:
                raise ValueError(f"réglage invalide : {p}")
            params.append(dict(p, label=p.get("label", p["key"])))
        pl.params = params
        pl.process = fn if pl.kind != "panel" else None
    except Exception as e:
        pl.error = f"{type(e).__name__} : {e}"
        traceback.print_exc()
    return pl


def discover():
    """Les effets et outils intégrés (liste KEPT), dans cet ordre."""
    return [_load(BUILTIN_DIR / f"{name}.py", True) for name in KEPT]


# --------------------------------------------------------------------------- exécution
class Context:
    """Outils mis à disposition des plugins."""

    def __init__(self, sr, bpm=0, progress=None):
        self.sr = sr
        self.bpm = bpm
        self.dsp = dsp
        self._progress = progress
        self.output = {}   # format du fichier créé (voir set_output)

    def set_output(self, fmt=None, bitrate=None, suffix=None):
        """Choisit le format du fichier créé : fmt = mp3 / wav / flac / ogg, bitrate en kbit/s (mp3)."""
        if fmt:
            self.output["format"] = fmt
        if bitrate:
            self.output["bitrate"] = int(bitrate)
        if suffix:
            self.output["suffix"] = suffix

    def progress(self, frac, text=""):
        if self._progress:
            self._progress(max(0.0, min(1.0, float(frac))), text)

    def estimate_bpm(self, audio):
        return dsp.estimate_bpm(audio)

    def effects(self, audio, **params):
        """Moteur d'effets du Studio : speed, pitch, reverb, lofi, eq=[6 gains], width, pan8d, beats, punch,
        gain, fade_in, fade_out, normalize… (mêmes réglages que la page Studio)."""
        from .studio_live import render_offline
        return render_offline(audio, dsp.params_with(params))[0]

    def match(self, y, ref, shift=0.0, ceiling=0.94):
        """Remet y au même volume perçu que ref (+ shift dB), crêtes adoucies : l'effet ne sonne ni plus faible ni
        plus fort que le reste de la bibliothèque."""
        return self.to_lufs(y, dsp.loudness_lufs(ref) + shift, ceiling)

    def to_lufs(self, y, target, ceiling=0.94):
        """Amène y au volume perçu demandé (LUFS). Le limiteur fait perdre un peu de volume : on mesure et on
        corrige, sans jamais écraser le son (3 dB de rattrapage au plus)."""
        lu = dsp.loudness_lufs(y)
        if lu <= -60 or target <= -60:
            return y.astype(np.float32)
        gain = min(12.0, target - lu)
        out = self.limit((y * 10 ** (gain / 20)).astype(np.float32), ceiling)
        for _ in range(2):
            miss = target - dsp.loudness_lufs(out)
            if miss < 0.15:
                break
            gain += min(1.5, miss * 1.3)
            out = self.limit((y * 10 ** (gain / 20)).astype(np.float32), ceiling)
        return out

    def limit(self, x, ceiling=0.97):
        """Limiteur sans saturation (le même que celui du Studio)."""
        from .studio_live import Limiter
        lim = Limiter(ceiling=ceiling)
        L = 2 * Limiter.LOOK
        y = lim.process(np.concatenate([x, np.zeros((L, 2), np.float32)]).astype(np.float32))
        return y[L:]


class PluginAPI:
    """Ce que reçoit un plugin « panel » : accès au lecteur, à la bibliothèque et à ses réglages.

    api.player (signaux track_changed, playing_changed ; api.player.mp = QMediaPlayer),
    api.lib, api.toast(msg), api.colors(), api.load(clé, défaut), api.save(clé, valeur),
    api.AudioLoader (décodage d'un fichier en numpy), api.ParamSlider (curseur 4tafy), api.dsp
    """

    def __init__(self, main, plugin_id):
        from .studio_page import AudioLoader, ParamSlider
        self.main = main
        self.player = main.player
        self.lib = main.lib
        self.settings = main.settings
        self.dsp = dsp
        self.AudioLoader = AudioLoader
        self.ParamSlider = ParamSlider
        self.plugin_id = plugin_id

    def toast(self, msg):
        self.main.toast(msg)

    def colors(self):
        return self.main.settings.colors

    def load(self, key, default=None):
        return self.settings.data.get("plugin_params", {}).get(self.plugin_id, {}).get(key, default)

    def save(self, key, value):
        self.settings.data.setdefault("plugin_params", {}).setdefault(self.plugin_id, {})[key] = value
        self.settings.save()


def stop_panel(plugin):
    """Arrête proprement un plugin « panel » (fonction stop() facultative du plugin)."""
    fn = getattr(plugin.module, "stop", None) if plugin.module else None
    if callable(fn):
        try:
            fn()
        except Exception:
            traceback.print_exc()


def run(plugin, audio, params, bpm=0, progress=None):
    """Exécute un plugin et vérifie son résultat."""
    if not plugin.ok:
        raise RuntimeError(plugin.error or "effet indisponible")
    full = dict(plugin.defaults(), **(params or {}))
    ctx = Context(dsp.SR, bpm, progress)
    out = plugin.process(audio.astype(np.float32, copy=True), dsp.SR, full, ctx)
    plugin.last_output = dict(ctx.output)
    out = np.asarray(out, dtype=np.float32)
    if out.ndim == 1:
        out = np.stack([out, out], axis=1)
    if out.ndim != 2 or out.shape[1] != 2 or len(out) < dsp.SR // 10:
        raise RuntimeError(f"l'effet a renvoyé un son invalide (forme {out.shape})")
    out = np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)
    return np.clip(out, -1, 1)
