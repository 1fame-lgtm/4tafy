"""Qualité audio de la bibliothèque : ce que valent vraiment les fichiers, et lesquels peuvent être re-téléchargés
en mieux.

Sur YouTube, le meilleur format gratuit est l'Opus (~130-160 kb/s, 48 kHz), meilleur que l'AAC 128 kb/s que
4tafy prenait avant ; avec un compte YouTube Premium connecté (cookies), jusqu'à 256 kb/s. Les sons créés par
4tafy (Studio, 8D…) ne sont pas concernés : ils sont enregistrés dans le format choisi (FLAC sans perte)."""
from pathlib import Path

LOSSLESS = {".flac", ".wav", ".aiff", ".aif", ".alac"}
OPUS = {".webm", ".opus", ".ogg"}
AAC = {".m4a", ".mp4", ".aac"}


def kbps(track):
    """Débit moyen réel du fichier (taille / durée), en kb/s ; 0 si inconnu."""
    try:
        size = Path(track.get("path") or "").stat().st_size
    except OSError:
        return 0
    dur = float(track.get("duration") or 0)
    return int(size * 8 / dur / 1000) if dur > 1 else 0


def kind(track):
    ext = Path(track.get("path") or "").suffix.lower()
    if ext in LOSSLESS:
        return "lossless"
    if ext in OPUS:
        return "opus"
    if ext in AAC:
        return "aac"
    if ext == ".mp3":
        return "mp3"
    return "autre"


def from_youtube(track):
    url = track.get("url") or ""
    return "youtube.com" in url or "youtu.be" in url


def candidates(lib, premium=False):
    """Sons téléchargés depuis YouTube qui peuvent passer en meilleure qualité : l'AAC 128 kb/s d'avant
    (→ Opus), et avec YouTube Premium, tout ce qui est sous ~200 kb/s (→ 256 kb/s)."""
    out = []
    for t in lib.all_tracks():
        if t.get("source") in ("studio", "local") or not from_youtube(t) or not Path(t.get("path") or "").exists():
            continue
        k, rate = kind(t), kbps(t)
        if k == "aac" and (rate < 170 or premium) and not (premium and rate >= 230):
            out.append(t)
        elif premium and k in ("opus", "mp3") and 0 < rate < 200:
            out.append(t)
    return out


def summary(lib):
    """{type: nombre} pour l'affichage (Paramètres → Qualité audio)."""
    counts = {"opus": 0, "aac": 0, "mp3": 0, "lossless": 0, "autre": 0}
    for t in lib.all_tracks():
        if Path(t.get("path") or "").exists():
            counts[kind(t)] += 1
    return counts


def better(old_path, new_path, duration):
    """Le nouveau fichier est-il vraiment mieux que l'ancien ? (sinon on garde l'ancien)"""
    def rate(p):
        try:
            return Path(p).stat().st_size * 8 / max(1.0, duration) / 1000
        except OSError:
            return 0
    old, new = kind({"path": old_path}), kind({"path": new_path})
    r_old, r_new = rate(old_path), rate(new_path)
    if not r_new:
        return False
    rank = {"lossless": 4, "opus": 3, "aac": 2, "mp3": 1, "autre": 0}
    if rank[new] > rank[old]:
        return r_new >= 0.85 * r_old        # l'Opus est plus efficace : un peu moins de kb/s reste mieux
    return r_new > 1.15 * r_old
