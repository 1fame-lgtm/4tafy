"""Protection contre le blocage « Sign in to confirm you're not a bot » de YouTube.

YouTube bloque une connexion qui télécharge beaucoup d'un coup. Quand ça arrive, 4tafy :
- réessaie avec d'autres « clients » YouTube (TV, Safari, mobile…) qui sont souvent épargnés ;
- ralentit : un seul son à la fois, avec une petite pause, pendant 30 minutes ;
- met à jour yt-dlp en arrière-plan (les nouvelles versions contournent souvent le blocage) ;
- peut utiliser les cookies du navigateur choisi dans Paramètres (solution officielle de yt-dlp :
  YouTube voit alors une vraie session, comme quand tu regardes une vidéo).
"""
import json
import random
import subprocess
import sys
import threading
import time

from .config import DATA_DIR

BOT_MARKERS = ("sign in to confirm", "not a bot", "confirm you're not", "confirm you’re not", "too many requests",
               "http error 429", "google_abuse", "google.com/sorry", "/sorry/index")
GAP = 0.8                   # secondes minimum entre deux demandes de page à YouTube (pas les fichiers audio)
WAITS = (60, 180, 600, 1800)   # pauses après un blocage : 1, 3, 10 puis 30 min si ça recommence
SLOW_FOR = 30 * 60          # secondes de « mode lent » après un blocage
BROWSERS = [("", "Non (par défaut)"), ("firefox", "Firefox"), ("chrome", "Google Chrome"), ("edge", "Microsoft Edge"),
            ("brave", "Brave"), ("opera", "Opera"), ("vivaldi", "Vivaldi"), ("chromium", "Chromium")]

_settings = None
_slow_until = 0.0
_slow_lock = threading.Lock()
_updated_this_session = False
_gate_lock = threading.Lock()
_last_request = 0.0
_pause_until = 0.0
_level = 0                  # nombre de blocages de suite (remis à zéro après une demande réussie)
STAMP = DATA_DIR / "ytdlp_update.json"


def configure(settings):
    global _settings
    _settings = settings


def is_bot(text):
    t = str(text).lower()
    return any(m in t for m in BOT_MARKERS)


def mark_blocked(text=""):
    """YouTube vient de bloquer : plus aucune demande pendant 1 min (puis 3, 10, 30 si ça recommence ; le
    Retry-After de YouTube est respecté s'il est plus long), mode lent ensuite, mise à jour de yt-dlp.
    On ralentit et on attend : on ne cherche pas à contourner le blocage."""
    global _slow_until, _pause_until, _level
    import re
    m = re.search(r"retry-after\D{0,4}(\d+)", str(text), re.I)
    with _gate_lock:
        wait = max(WAITS[min(_level, len(WAITS) - 1)], int(m.group(1)) if m else 0)
        if time.time() + wait > _pause_until:       # plusieurs sons bloqués en même temps = un seul blocage
            _pause_until = time.time() + wait
            _level += 1
    _slow_until = max(_slow_until, _pause_until + SLOW_FOR)
    update_ytdlp_background(force=True)
    return pause_left()


def pause_left():
    """Secondes avant que 4tafy ait de nouveau le droit de demander quelque chose à YouTube."""
    return max(0.0, _pause_until - time.time())


def gate(check=None):
    """À appeler avant CHAQUE demande de page à YouTube (recherche, infos d'une vidéo) : attend la fin d'une
    pause après blocage, puis espace les demandes d'au moins GAP secondes, une à la fois.
    check() est appelé régulièrement pendant l'attente (pour pouvoir annuler)."""
    global _last_request
    while pause_left() > 0:
        if check:
            check()
        time.sleep(min(1.0, pause_left()))
    with _gate_lock:
        gap = _last_request + GAP - time.time()
        if gap > 0:
            time.sleep(gap)
        _last_request = time.time()


def request_ok():
    """Une demande à YouTube est passée : le prochain blocage repartira d'une pause de 1 min."""
    global _level
    if _level and pause_left() <= 0:
        _level = 0


def throttled():
    return time.time() < _slow_until


def pace():
    """En mode lent : un téléchargement à la fois, espacés de quelques secondes."""
    if not throttled():
        return None
    _slow_lock.acquire()
    time.sleep(random.uniform(2.5, 5.0))
    return _slow_lock


def cookie_browser():
    return (_settings.data.get("yt_cookies_browser") or "") if _settings is not None else ""


def deno_path():
    """Le moteur JavaScript Deno livré avec 4tafy (à côté du .exe), sinon celui du PC, sinon rien."""
    import os
    import shutil
    from pathlib import Path
    name = "deno.exe" if os.name == "nt" else "deno"
    here = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1] / "packaging" / "vendor"
    for p in (here / name, here / "_internal" / name):
        if p.exists():
            return str(p)
    return shutil.which("deno") or ""


# Pas de liste HLS (flux vidéo en direct, jamais utilisés pour le son) : une demande de moins par titre
LIGHT = {"youtube": {"skip": ["hls"]}}
_players = {}          # lecteur JavaScript de YouTube, le même pour tous les titres


def share_player(ydl):
    """Garde le lecteur JavaScript de YouTube pour toute la session, comme un navigateur, au lieu de le reprendre à
    chaque titre (plusieurs Mo)."""
    try:
        ie = ydl.get_info_extractor("Youtube")
        if isinstance(ie._code_cache, dict):
            ie._code_cache = _players
    except Exception:
        return                                       # yt-dlp a changé : il le reprendra à chaque fois
    while len(_players) > 4:
        _players.pop(next(iter(_players)), None)


def extra_opts():
    """Options yt-dlp communes : moteur JavaScript, cookies du navigateur si activés, requêtes espacées en mode
    lent."""
    o = {}
    deno = deno_path()
    if deno:
        o["js_runtimes"] = {"deno": {"path": deno}}
    b = cookie_browser()
    if b:
        o["cookiesfrombrowser"] = (b,)
    if throttled():
        o["sleep_interval_requests"] = 1.0
    return o


def update_ytdlp_background(force=False):
    """pip install -U yt-dlp en arrière-plan : au plus une fois par session, et au moins tous les 3 jours."""
    global _updated_this_session
    if _updated_this_session:
        return
    try:
        last = json.loads(STAMP.read_text(encoding="utf-8")).get("time", 0)
    except Exception:
        last = 0
    if not force and time.time() - last < 3 * 86400:
        return
    _updated_this_session = True
    from .frozen import FROZEN, download_ytdlp_background
    if FROZEN:  # version .exe : pas de pip, on télécharge l'archive officielle de yt-dlp
        def done(ok, _msg):
            if ok:
                try:
                    STAMP.write_text(json.dumps({"time": time.time()}), encoding="utf-8")
                except OSError:
                    pass
        return download_ytdlp_background(done)

    def job():
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-U",
                            "yt-dlp"], capture_output=True, timeout=600,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            STAMP.write_text(json.dumps({"time": time.time()}), encoding="utf-8")
        except Exception:
            pass

    threading.Thread(target=job, daemon=True).start()


def bot_message():
    if cookie_browser():
        return ("YouTube bloque temporairement les téléchargements (vérification anti-robot), même avec les "
                "cookies du navigateur. Ouvre YouTube dans ce navigateur (connecté à ton compte), regarde une "
                "vidéo, puis réessaie dans quelques minutes.")
    return ("YouTube demande de prouver que tu n'es pas un robot (trop de téléchargements d'un coup). 4tafy ralentit "
            "et met yt-dlp à jour : réessaie dans quelques minutes. Si ça continue : Paramètres → « Cookies "
            "YouTube » → choisis ton navigateur (connecté à YouTube).")
