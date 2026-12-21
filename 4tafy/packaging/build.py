"""Construit 4tafy pour Windows, sans Python chez l'utilisateur :

  packaging/dist/4tafy/4tafy.exe            l'appli (dossier complet)
  packaging/dist/4tafy-<version>-windows.zip   version portable (dézipper puis lancer 4tafy.exe)
  packaging/dist/4tafy-Setup-<version>.exe     installateur (si Inno Setup 6 est installé)

Utilisation : double-clic sur packaging/build_exe.bat  (ou : python packaging/build.py)
Le numéro de version vient de fourtafy/config.py (VERSION) : change-le AVANT de publier une release.
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DIST = HERE / "dist"
WORK = HERE / "build"
sys.path.insert(0, str(ROOT))


def step(msg):
    print(f"\n=== {msg}", flush=True)


def version():
    ns = {}
    src = (ROOT / "fourtafy" / "config.py").read_text(encoding="utf-8")
    line = next(l for l in src.splitlines() if l.startswith("VERSION"))
    exec(line.split("#")[0], ns)
    return ns["VERSION"]


def find_iscc():
    cands = [shutil.which("iscc"), shutil.which("ISCC")]
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        if base:
            cands.append(os.path.join(base, "Inno Setup 6", "ISCC.exe"))
    return next((c for c in cands if c and os.path.exists(c)), None)


def selftest(exe):
    """Lance 4tafy.exe en mode test (sans fenêtre, dans un dossier de données vide) et lit son rapport."""
    import json
    import tempfile
    step("Auto-test de 4tafy.exe")
    home = Path(tempfile.mkdtemp(prefix="4tafy_test_"))
    (home / "settings.json").write_text(json.dumps({"check_updates": False, "discover": False}), encoding="utf-8")
    (home / "ytdlp_update.json").write_text(json.dumps({"time": time.time()}), encoding="utf-8")
    report = home / "selftest.json"
    env = dict(os.environ, FOURTAFY_HOME=str(home), QT_QPA_PLATFORM="offscreen", FOURTAFY_SELFTEST=str(report))
    audio = next(iter(sorted((Path.home() / "4tafy" / "music").glob("*.mp3"))), None) \
        if (Path.home() / "4tafy" / "music").exists() else None
    if audio:
        env["FOURTAFY_SELFTEST_AUDIO"] = str(audio)
    try:
        code = subprocess.run([str(exe)], env=env, timeout=120).returncode
    except subprocess.TimeoutExpired:
        code = "délai dépassé"
    if not report.exists():
        log = home / "4tafy.log"
        tail = log.read_text(encoding="utf-8", errors="replace")[-2500:] if log.exists() else ""
        sys.exit(f"4tafy.exe ne démarre pas correctement (code {code}).\n{tail}")
    data = json.loads(report.read_text(encoding="utf-8"))
    for k, v in data.items():
        print(f"  {k:10} {v}")
    shutil.rmtree(home, ignore_errors=True)
    if not data.get("ok"):
        sys.exit("L'auto-test a trouvé un problème (voir ci-dessus).")


def main():
    t0 = time.time()
    ver = version()
    print(f"4tafy {ver} — construction de la version Windows")
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        step("Installation de PyInstaller")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "pyinstaller"])

    step("Icône")
    subprocess.check_call([sys.executable, str(HERE / "make_icon.py")])

    step("PyInstaller (quelques minutes)")
    shutil.rmtree(DIST / "4tafy", ignore_errors=True)
    if (DIST / "4tafy").exists():
        sys.exit(f"Impossible de remplacer {DIST / '4tafy'} : ferme 4tafy.exe et les fenêtres / terminaux ouverts "
                 "dans ce dossier, puis relance.")
    subprocess.check_call([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
                           "--distpath", str(DIST), "--workpath", str(WORK), str(HERE / "4tafy.spec")])
    exe = DIST / "4tafy" / "4tafy.exe"
    if not exe.exists():
        sys.exit("4tafy.exe n'a pas été créé")
    selftest(exe)

    step("Version portable (.zip)")
    zip_base = DIST / f"4tafy-{ver}-windows"   # les précédents sont rangés dans « Anciennes versions »
    shutil.make_archive(str(zip_base), "zip", root_dir=DIST, base_dir="4tafy")

    step("Installateur (Inno Setup)")
    iscc = find_iscc()
    setup = None
    if iscc:
        subprocess.check_call([iscc, "/Q", f"/DAppVersion={ver}", str(HERE / "4tafy.iss")])
        setup = DIST / f"4tafy-Setup-{ver}.exe"
    else:
        print("Inno Setup 6 n'est pas installé : pas d'installateur (la version portable .zip est prête).\n"
              "Pour l'avoir : winget install JRSoftware.InnoSetup  puis relance ce script.")

    ranger_anciennes(ver)
    size = sum(f.stat().st_size for f in (DIST / "4tafy").rglob("*") if f.is_file()) / 1e6
    step(f"Terminé en {time.time() - t0:.0f} s")
    print(f"  appli        : {exe}  ({size:.0f} Mo au total)")
    print(f"  portable     : {zip_base}.zip  ({(Path(str(zip_base) + '.zip').stat().st_size / 1e6):.0f} Mo)")
    if setup and setup.exists():
        print(f"  installateur : {setup}  ({setup.stat().st_size / 1e6:.0f} Mo)")
    print("\nPour publier : crée une release GitHub « 4tafy " + ver + " » et joins-y l'installateur "
          "(et/ou le .zip portable). Les 4tafy.exe déjà installés la proposeront tout seuls.")


def ranger_anciennes(ver):
    """Dans dist ne restent que le zip et l'installateur de CETTE version ; ceux des versions
    précédentes vont dans dist/Anciennes versions (rien n'est supprimé)."""
    old = DIST / "Anciennes versions"
    garder = {f"4tafy-{ver}-windows.zip", f"4tafy-Setup-{ver}.exe"}
    for f in list(DIST.glob("4tafy-*-windows.zip")) + list(DIST.glob("4tafy-Setup-*.exe")):
        if f.name in garder:
            continue
        old.mkdir(exist_ok=True)
        dest = old / f.name
        if dest.exists():
            dest = old / f"{f.stem} ({int(f.stat().st_mtime)}){f.suffix}"
        f.replace(dest)
        print(f"  rangé : {f.name} -> Anciennes versions")


if __name__ == "__main__":
    main()
