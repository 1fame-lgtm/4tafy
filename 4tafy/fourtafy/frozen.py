"""4tafy en version .exe (PyInstaller) : ce qui change par rapport à la version Python.

- pas de « pip » : python.exe n'existe pas, sys.executable est 4tafy.exe lui-même (le relancer avec
  « -m pip » ouvrirait un 2e 4tafy !). Les composants sont déjà inclus dans l'application ;
- yt-dlp (téléchargements YouTube / TikTok…) doit pourtant suivre les changements des sites : la dernière
  version officielle est téléchargée dans ~/4tafy/ytdlp/yt-dlp.zip et utilisée à la place de celle incluse ;
- les mises à jour de 4tafy passent par l'installateur publié dans les releases GitHub (voir updater.py).
"""
import os
import sys
import threading
import time
import urllib.request
import zipfile

from .config import DATA_DIR

FROZEN = bool(getattr(sys, "frozen", False))
YTDLP_DIR = DATA_DIR / "ytdlp"
YTDLP_ZIP = YTDLP_DIR / "yt-dlp.zip"
YTDLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp"   # archive Python officielle


def exe_path():
    """Chemin de 4tafy.exe (version .exe) ou None (version Python)."""
    return sys.executable if FROZEN else None


def use_updated_ytdlp():
    """À appeler AVANT tout « import yt_dlp » : utilise la version téléchargée si elle existe et est valide."""
    if not FROZEN or not YTDLP_ZIP.exists():
        return
    try:
        with zipfile.ZipFile(YTDLP_ZIP) as z:
            if "yt_dlp/__init__.py" not in z.namelist():
                return
    except (OSError, zipfile.BadZipFile):
        return
    sys.path.insert(0, str(YTDLP_ZIP))


def ytdlp_version():
    try:
        import yt_dlp
        return yt_dlp.version.__version__
    except Exception:
        return "?"


def download_ytdlp(timeout=120):
    """Télécharge la dernière version de yt-dlp (≈ 3 Mo). Active au prochain lancement de 4tafy.
    Renvoie (ok, message)."""
    YTDLP_DIR.mkdir(parents=True, exist_ok=True)
    tmp = YTDLP_ZIP.with_suffix(".tmp")
    try:
        req = urllib.request.Request(YTDLP_URL, headers={"User-Agent": "4tafy-updater"})
        with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
        with zipfile.ZipFile(tmp) as z:
            if "yt_dlp/__init__.py" not in z.namelist():
                raise RuntimeError("fichier inattendu")
            version = z.read("yt_dlp/version.py").decode("utf-8", "replace")
        os.replace(tmp, YTDLP_ZIP)
        import re
        m = re.search(r"__version__\s*=\s*'([^']+)'", version)
        return True, f"yt-dlp {m.group(1) if m else ''} téléchargé : redémarre 4tafy pour l'utiliser."
    except Exception as e:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        from .net import friendly_error
        return False, f"Échec de la mise à jour de yt-dlp : {friendly_error(e)}"


def download_ytdlp_background(done=None):
    def job():
        res = download_ytdlp()
        if done:
            done(*res)

    threading.Thread(target=job, daemon=True).start()


def download_file(url, dest, timeout=600):
    """Téléchargement simple (installateur de la nouvelle version)."""
    req = urllib.request.Request(url, headers={"User-Agent": "4tafy-updater"})
    tmp = str(dest) + ".part"
    with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(512 * 1024)
            if not chunk:
                break
            f.write(chunk)
    os.replace(tmp, dest)
    return dest


def stamp():
    return time.strftime("%Y-%m-%d %H:%M")
