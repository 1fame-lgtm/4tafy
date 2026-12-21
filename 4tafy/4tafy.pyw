"""Lance 4tafy SANS fenêtre de terminal (double-clic sur ce fichier).

Les fichiers .pyw sont ouverts par pythonw.exe : seule l'interface apparaît.
Si plusieurs Python sont installés et que Windows en choisit un qui n'a pas les composants de 4tafy,
ce lanceur retrouve tout seul le bon Python et se relance avec. S'il n'y en a aucun, il propose
d'installer les composants (en arrière-plan, sans terminal).
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REQUIRED = ("PySide6", "yt_dlp", "mutagen", "numpy", "scipy")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def message(text, flags=0x40):
    try:
        import ctypes
        return ctypes.windll.user32.MessageBoxW(None, text, "4tafy", flags)
    except Exception:
        return 0


def missing_modules():
    import importlib.util
    return [m for m in REQUIRED if importlib.util.find_spec(m) is None]


def other_pythons():
    """Les autres Python installés (liste du lanceur « py » de Windows), du plus récent au plus ancien."""
    try:
        out = subprocess.run(["py", "-0p"], capture_output=True, text=True, timeout=15,
                             creationflags=NO_WINDOW).stdout
    except Exception:
        return []
    paths = []
    for line in out.splitlines():
        parts = line.split()
        if parts and parts[-1].lower().endswith("python.exe") and os.path.exists(parts[-1]):
            if os.path.normcase(os.path.dirname(parts[-1])) != os.path.normcase(os.path.dirname(sys.executable)):
                paths.append(parts[-1])
    return paths


def has_components(python):
    code = "import importlib.util as u, sys; sys.exit(any(u.find_spec(m) is None for m in %r))" % (REQUIRED,)
    try:
        return subprocess.run([python, "-c", code], timeout=30, creationflags=NO_WINDOW).returncode == 0
    except Exception:
        return False


missing = missing_modules()
if missing and not os.environ.get("FOURTAFY_PYW_RELAUNCHED"):
    for python in other_pythons():
        if has_components(python):
            pythonw = os.path.join(os.path.dirname(python), "pythonw.exe")
            exe = pythonw if os.path.exists(pythonw) else python
            subprocess.Popen([exe, os.path.abspath(__file__), *sys.argv[1:]], cwd=HERE,
                             env=dict(os.environ, FOURTAFY_PYW_RELAUNCHED="1"),
                             creationflags=0x00000008 | 0x00000200 | NO_WINDOW, close_fds=True)
            sys.exit(0)

if missing:
    if message("Premier lancement : 4tafy va installer les composants manquants\n"
               f"({', '.join(missing)}).\n\nCela peut prendre une ou deux minutes, sans fenêtre de terminal. "
               "4tafy s'ouvrira tout seul à la fin.", flags=0x41) != 1:  # OK / Annuler
        sys.exit(0)
    python = os.path.join(os.path.dirname(sys.executable), "python.exe")
    if not os.path.exists(python):
        python = sys.executable
    result = subprocess.run([python, "-m", "pip", "install", "-q", "-r", os.path.join(HERE, "requirements.txt")],
                            capture_output=True, text=True, creationflags=NO_WINDOW)
    if result.returncode != 0 or missing_modules():
        message("L'installation des composants a échoué :\n\n" + (result.stderr or result.stdout)[-800:],
                flags=0x10)
        sys.exit(1)

os.chdir(HERE)
from fourtafy.app import run  # noqa: E402

run()
