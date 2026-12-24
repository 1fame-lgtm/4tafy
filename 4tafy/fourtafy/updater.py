"""Mises à jour de 4tafy depuis le dépôt GitHub (https://github.com/1fame-lgtm/4tafy).

- regarde la dernière release (numéro de version le plus haut) ;
- télécharge son zip, le décompresse en mémoire et compare fichier par fichier avec ta copie ;
- AVANT d'écrire, sauvegarde tous les fichiers qui vont être remplacés (~/4tafy/sauvegardes/…zip),
  ce qui permet de revenir en arrière en un clic ;
- AJOUTE les nouveaux fichiers et REMPLACE ceux qui ont changé. Ne SUPPRIME JAMAIS aucun fichier : ce que la
  release ne contient pas reste tel quel (ni tes données ~/4tafy, ni tes plugins, ni rien d'autre) ;
- se fait toute seule au lancement, sans question (jamais pendant que la musique joue) ;
- ne remplace pas une copie que tu as modifiée toi-même (ta version de travail).
"""
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .config import DATA_DIR

REPO = "1fame-lgtm/4tafy"
BRANCH = "main"
REPO_URL = f"https://github.com/{REPO}"
APP_DIR = Path(__file__).resolve().parent.parent       # dossier qui contient main.py et fourtafy/
STATE_FILE = APP_DIR / ".4tafy_update.json"
BACKUP_DIR = DATA_DIR / "sauvegardes"
SKIP_PARTS = {"__pycache__", ".git", ".github"}
SKIP_NAMES = {STATE_FILE.name}                                 # état de TA copie : jamais pris dans un zip
SKIP_PREFIXES = ("packaging/build/", "packaging/dist/")         # sorties de build, si elles sont dans le zip
UA = {"User-Agent": "4tafy-updater", "Accept": "application/vnd.github+json"}


def _norm(data):
    return data.replace(b"\r\n", b"\n")


def _hash(data):
    return hashlib.sha1(_norm(data)).hexdigest()


def _get(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


# fichiers d'une release : l'installateur Windows (4tafy-Setup-x.exe), la version portable (4tafy-x-windows.zip),
# le pack de thèmes (4tafy-Pack-de-themes.zip) et le code source (4tafy.zip). La version Python ne doit JAMAIS
# prendre un autre zip que celui du code.
_NOT_CODE = ("setup", "windows", "win64", "portable", "installer", "exe", "theme", "thème", "pack", "fond",
             "wallpaper", "skin")


def _source_zip(names):
    zips = [n for n in names if n.lower().endswith(".zip")]
    exact = next((n for n in zips if n.lower() in ("4tafy.zip", "source.zip", "4tafy-source.zip")), None)
    return exact or next((n for n in zips if not any(w in n.lower() for w in _NOT_CODE)), None)


def _installer(names):
    """L'installateur de ce système : .exe sous Windows, paquet .deb (x86-64) sous Linux."""
    if sys.platform == "win32":
        return next((n for n in names if n.lower().endswith(".exe")), None)
    return next((n for n in names if n.lower().endswith(".deb") and not any(a in n.lower() for a in ("arm", "aarch"))),
                None)


_DETACH = {"creationflags": 0x00000008 | 0x00000200} if sys.platform == "win32" else {"start_new_session": True}


def installed():
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def parse_version(text):
    """« Realease 1.02 + bug fixes » → (1, 2) ; « v1.10 » → (1, 10). None si aucun numéro."""
    m = re.search(r"(\d+(?:\.\d+)+)", text or "") or re.search(r"\bv?(\d+)\b", text or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def vstr(v):
    """(1, 3) → « 1.03 » (même écriture que les releases : 1.01, 1.02, 1.03…)."""
    if not v:
        return "?"
    return ".".join([str(v[0])] + [f"{x:02d}" if len(v) == 2 else str(x) for x in v[1:]])


def local_label():
    """Version installée, pour l'affichage : la dernière release installée par 4tafy."""
    from .frozen import FROZEN
    if FROZEN:
        from .config import VERSION
        return VERSION
    st = installed()
    if st.get("version"):
        return vstr(st["version"])
    return st.get("label") or "copie installée à la main"


def local_newer_than(date_iso, rels):
    """Fichiers locaux modifiés APRÈS la publication de la release (= ta copie de développement)."""
    t = datetime.fromisoformat(date_iso.replace("Z", "+00:00")).timestamp()
    return [r for r in rels if (APP_DIR / r).exists() and (APP_DIR / r).stat().st_mtime > t + 120]


def _latest_from_page():
    """Même chose que latest_release(), via le flux public des releases (pas de limite de l'API)."""
    import html as _html
    feed = _get(f"https://github.com/{REPO}/releases.atom").decode("utf-8", "replace")
    best = None
    for entry in re.findall(r"<entry>(.*?)</entry>", feed, re.S):
        tag = re.search(r'/releases/tag/([^"]+)"', entry)
        title = re.search(r"<title>(.*?)</title>", entry, re.S)
        date = re.search(r"<updated>(.*?)</updated>", entry)
        if not tag:
            continue
        tag = urllib.parse.unquote(tag.group(1))
        name = _html.unescape(title.group(1).strip()) if title else tag
        v = parse_version(name) or parse_version(tag)
        key = (v or (0,), date.group(1) if date else "")
        if best is None or key > best[0]:
            best = (key, tag, name, v, date.group(1) if date else "")
    if best is None:
        return None
    _key, tag, name, v, date = best
    page = _get(f"https://github.com/{REPO}/releases/expanded_assets/{urllib.parse.quote(tag)}").decode("utf-8", "replace")
    files = [z for z in re.findall(r'href="([^"]+?\.(?:zip|exe|deb))"', page) if "/releases/download/" in z]
    src, setup = _source_zip(files), _installer(files)
    return {"sha": f"tag-{tag}", "label": name, "tag": tag, "version": list(v) if v else None, "date": date,
            "message": name, "zip": ("https://github.com" + src) if src else
            f"https://codeload.github.com/{REPO}/zip/refs/tags/{tag}",
            "installer": ("https://github.com" + setup) if setup else ""}


def latest_release():
    """Release publiée (ni brouillon ni pré-version) qui a le NUMÉRO DE VERSION le plus haut.

    Seules les releases comptent : la branche du dépôt n'est jamais utilisée (elle peut être en retard).
    Renvoie {"sha", "label", "version", "date", "message", "zip"}, ou None s'il n'y a aucune release."""
    try:
        releases = json.loads(_get(f"https://api.github.com/repos/{REPO}/releases?per_page=30"))
    except urllib.error.HTTPError as e:
        if e.code not in (403, 429):
            raise
        return _latest_from_page()  # l'API GitHub limite à 60 vérifications / heure : on lit la page publique
    best = None
    for r in releases:
        if r.get("draft") or r.get("prerelease"):
            continue
        v = parse_version(r.get("name")) or parse_version(r.get("tag_name"))
        key = (v or (0,), r.get("published_at") or "")
        if best is None or key > best[0]:
            best = (key, r, v)
    if best is None:
        return None
    _key, r, v = best
    urls = {a["name"]: a["browser_download_url"] for a in r.get("assets", [])}
    src, setup = _source_zip(list(urls)), _installer(list(urls))
    return {"sha": f"release-{r['id']}", "label": r.get("name") or r["tag_name"], "tag": r["tag_name"],
            "version": list(v) if v else None, "date": r.get("published_at") or r.get("created_at"),
            "message": (r.get("body") or r.get("name") or "").strip().split("\n")[0][:160],
            "zip": urls[src] if src else f"https://codeload.github.com/{REPO}/zip/refs/tags/{r['tag_name']}",
            "installer": urls[setup] if setup else "",
            "check": next(({"size": a.get("size"), "digest": a.get("digest")} for a in r.get("assets", [])
                           if a["name"] == setup), None)}


def file_ok(path, check):
    """Le fichier téléchargé est-il complet et identique à celui de la release (taille, SHA-256) ?"""
    if not check or not Path(path).is_file():
        return False
    if check.get("size") and Path(path).stat().st_size != check["size"]:
        return False
    algo, _, want = (check.get("digest") or "").partition(":")
    if algo != "sha256":
        return bool(check.get("size"))
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest() == want


def download_tree(url=None):
    """Fichiers de la version : {chemin relatif: contenu}. Repère le dossier qui contient fourtafy/."""
    data = _get(url or f"https://codeload.github.com/{REPO}/zip/refs/heads/{BRANCH}", timeout=180)
    z = zipfile.ZipFile(io.BytesIO(data))
    names = [n for n in z.namelist() if not n.endswith("/")]
    roots = sorted({n[: n.rindex("fourtafy/")] for n in names
                    if n.endswith(("fourtafy/__init__.py", "fourtafy/app.py", "fourtafy/main_window.py"))}, key=len)
    if not roots:
        raise RuntimeError("le dépôt ne contient pas le code de 4tafy (dossier fourtafy introuvable)")
    root = roots[0]
    files = {}
    for n in names:
        if not n.startswith(root):
            continue
        rel = n[len(root):]
        if not rel or SKIP_PARTS & set(Path(rel).parts) or rel.endswith((".pyc", ".pyo", ".maj")):
            continue
        if Path(rel).name in SKIP_NAMES or rel.startswith(SKIP_PREFIXES):
            continue
        files[rel] = z.read(n)
    return files


def compare(files):
    """(nouveaux, modifiés). Les fichiers locaux absents du zip ne sont même pas regardés : ils restent."""
    new, changed = [], []
    for rel, content in files.items():
        p = APP_DIR / rel
        if not p.exists():
            new.append(rel)
        elif _norm(p.read_bytes()) != _norm(content):
            changed.append(rel)
    return new, changed


def _state_for(commit, files):
    """État écrit après une mise à jour : la release + l'empreinte de chacun de ses fichiers (sert à voir plus
    tard si tu as modifié un fichier toi-même)."""
    return dict(commit, files={rel: _hash(c) for rel, c in files.items()})


def locally_modified(st, rels):
    """Fichiers que TU as modifiés depuis la dernière mise à jour (différents de ce qu'elle avait installé)."""
    manifest = st.get("files") or {}
    out = []
    for r in rels:
        p = APP_DIR / r
        if r in manifest and p.exists() and _hash(p.read_bytes()) != manifest[r]:
            out.append(r)
    return out


def backup(rels):
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dest = BACKUP_DIR / f"avant_maj_{time.strftime('%Y-%m-%d_%H-%M-%S')}.zip"
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("_4tafy_backup.json", json.dumps({"app_dir": str(APP_DIR), "files": rels,
                                                      "state": installed()}))
        for r in rels:
            p = APP_DIR / r
            if p.exists():
                z.write(p, r)
    return dest


def apply(files, rels, commit):
    """Écrit les fichiers de la release : ajoute les nouveaux, remplace ceux qui ont changé.
    Aucun fichier n'est supprimé. Chaque fichier est d'abord écrit à côté (.maj) puis mis en place d'un coup :
    jamais de fichier à moitié écrit, même si l'ordinateur s'éteint pendant la mise à jour."""
    for r in rels:
        p = APP_DIR / r
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".maj")
        tmp.write_bytes(files[r])
        tmp.replace(p)
    STATE_FILE.write_text(json.dumps(_state_for(commit, files)), encoding="utf-8")


def last_backup():
    backups = sorted(BACKUP_DIR.glob("avant_maj_*.zip")) if BACKUP_DIR.exists() else []
    return backups[-1] if backups else None


def restore(path):
    """Remet les anciennes versions des fichiers remplacés. Rien n'est supprimé : les fichiers que la mise à jour
    avait ajoutés restent là (ils ne gênent pas l'ancienne version)."""
    with zipfile.ZipFile(path) as z:
        meta = json.loads(z.read("_4tafy_backup.json"))
        inside = set(z.namelist())
        for r in meta["files"]:
            if r in inside:
                p = APP_DIR / r
                p.parent.mkdir(parents=True, exist_ok=True)
                tmp = p.with_name(p.name + ".maj")
                tmp.write_bytes(z.read(r))
                tmp.replace(p)
    STATE_FILE.write_text(json.dumps(meta.get("state") or {}), encoding="utf-8")
    path.rename(path.with_name(path.stem + "_restauree.zip"))


def install_requirements():
    from .frozen import FROZEN
    req = APP_DIR / "requirements.txt"
    if FROZEN or not req.exists():
        return
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", str(req)],
                   capture_output=True, timeout=900, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


_pending_installer = None   # version .exe : installateur téléchargé, pas encore lancé
# installation invisible (aucune fenêtre, aucune question) ; l'installateur remplace les fichiers sans rien supprimer
_SILENT = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCANCEL"]


def _launch_installer(relaunch):
    global _pending_installer
    path, _pending_installer = _pending_installer, None
    if sys.platform != "win32":
        _linux_install(path, relaunch)     # à la fermeture ; en cours d'utilisation : _linux_update()
        return
    args = [str(path), *_SILENT] + (["/relaunch=1"] if relaunch else [])
    subprocess.Popen(args, close_fds=True, **_DETACH)


# Linux : l'aide installée avec le paquet, lancée en administrateur par pkexec (voir packaging/linux/installer-maj)
LINUX_HELPER = "/usr/lib/4tafy/installer-maj"
LINUX_LOG = DATA_DIR / "maj_linux.log"
_linux_running = False


def _clean_env():
    """Environnement du système pour les programmes lancés par 4tafy : sans les bibliothèques embarquées."""
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    old = env.pop("LD_LIBRARY_PATH_ORIG", None)
    env.pop("LD_LIBRARY_PATH", None)
    if old:
        env["LD_LIBRARY_PATH"] = old
    return env


def _linux_script(deb, exe, pid, relaunch, log, helper=LINUX_HELPER):
    """Script lancé à part. pkexec demande le mot de passe ; une fois accepté, l'aide écrit « 4TAFY-AUTORISE »,
    attend la fermeture de 4tafy puis installe le paquet. Si 4tafy tourne encore à la fin (mot de passe refusé),
    rien n'est relancé."""
    import shlex
    q = shlex.quote
    run = (f"kill -0 {int(pid)} 2>/dev/null || FOURTAFY_RESTARTED=1 nohup {q(exe)} >/dev/null 2>&1 &"
           if relaunch else ":")
    return (f"exec >{q(str(log))} 2>&1 </dev/null\n"
            f"echo \"$(date) : mise à jour avec {Path(deb).name}\"\n"
            f"pkexec {q(helper)} {q(str(deb))} {int(pid)}\n"
            f"echo \"4TAFY-FIN $?\"\n"
            f"{run}\n")


def _linux_install(path, relaunch):
    """Lance l'installation du .deb. Renvoie le processus, ou None si le système ne sait pas demander le mot de
    passe (pas de pkexec)."""
    import shutil
    if not shutil.which("pkexec") or not Path(LINUX_HELPER).exists():
        return None
    LINUX_LOG.unlink(missing_ok=True)
    script = _linux_script(path, sys.executable, os.getpid(), relaunch, LINUX_LOG)
    return subprocess.Popen(["/bin/sh", "-c", script], close_fds=True, env=_clean_env(), stdin=subprocess.DEVNULL,
                            **_DETACH)


def linux_command(path):
    """Commande à copier dans un terminal quand la demande de mot de passe n'a pas marché."""
    import shlex
    return f"sudo apt install {shlex.quote(str(path))}"


def _linux_update(window, accepted, failed):
    """Demande le mot de passe pendant que 4tafy est ouvert. accepted() : on peut fermer, l'installation attend ;
    failed(chemin du paquet) : refusé ou impossible, 4tafy reste ouvert."""
    global _pending_installer, _linux_running
    from PySide6.QtCore import QTimer
    if _linux_running:
        return
    path, _pending_installer = _pending_installer, None      # refusé : ne pas redemander à la fermeture
    try:
        proc = _linux_install(path, True)
    except OSError:
        proc = None
    if proc is None:
        return failed(path)
    _linux_running = True
    timer = QTimer(window, interval=250)

    def poll():
        global _linux_running
        ended = proc.poll() is not None
        try:
            text = LINUX_LOG.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        if "4TAFY-AUTORISE" in text:
            timer.stop()
            accepted()
        elif ended:
            timer.stop()
            _linux_running = False
            failed(path)

    timer.timeout.connect(poll)
    timer.start()


def install_on_exit():
    """Version .exe : une mise à jour téléchargée pendant l'écoute s'installe quand on ferme 4tafy."""
    if _pending_installer:
        try:
            _launch_installer(relaunch=False)
        except OSError:
            pass


def tried_recently(settings, commit):
    """Cette version a déjà été tentée il y a moins d'un jour, et elle n'est pas installée : on ne recommence pas
    tout seul (sinon 4tafy se fermerait et se relancerait en boucle)."""
    t = settings["update_tried"] or {}
    return t.get("tag") == commit.get("tag") and time.time() - (t.get("at") or 0) < 86400


def remember_try(settings, commit):
    settings["update_tried"] = {"tag": commit.get("tag"), "at": int(time.time())}
    settings.save()


def restart(window, failed=None):
    """Relance 4tafy (même Python, même script) puis ferme celui-ci.
    Version .exe : lance l'installateur de la nouvelle version (qui relance 4tafy à la fin), ou 4tafy.exe."""
    from .frozen import FROZEN
    if FROZEN and _pending_installer and sys.platform != "win32":
        def refused(path):
            window.update_refused(path)
            if failed:
                failed()
        return _linux_update(window, lambda: _quit_for_restart(window), refused)
    _quit_for_restart(window)


def _quit_for_restart(window):
    from .frozen import FROZEN
    from PySide6.QtWidgets import QApplication
    from .app import release_instance_lock
    srv = getattr(QApplication.instance(), "_instance_server", None)
    if srv is not None:
        srv.close()     # le 4tafy relancé doit pouvoir démarrer (un seul 4tafy à la fois)
    release_instance_lock()
    env = dict(os.environ, FOURTAFY_RESTARTED="1")   # le nouveau attend que celui-ci soit fermé
    close = getattr(window, "quit_app", window.close)   # vraiment quitter (pas juste cacher près de l'horloge)
    if FROZEN:
        if _linux_running:
            pass                    # l'installation attend cette fermeture, puis relance 4tafy
        elif _pending_installer:
            _launch_installer(relaunch=True)
        else:
            subprocess.Popen([sys.executable], close_fds=True, env=env, **_DETACH)
        close()
        return
    script = APP_DIR / ("4tafy.pyw" if (APP_DIR / "4tafy.pyw").exists() else "main.py")
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    if script.suffix == ".pyw" and pyw.exists():
        exe = pyw
    subprocess.Popen([str(exe), str(script)], cwd=str(APP_DIR), close_fds=True, env=env, **_DETACH)
    close()


def fmt_date(iso):
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone()
        return d.strftime("%d/%m/%Y à %H:%M")
    except Exception:
        return iso


class Updater(QObject):
    """Fait le travail réseau dans un thread et prévient l'interface par signaux."""
    checked = Signal(object)    # dict : commit, new, changed, newer, up_to_date  — ou {"error": …}
    applied = Signal(object)    # {"ok": bool, "msg": str, "backup": str}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.files = None
        self.result = None

    def check(self):
        def job():
            from .net import friendly_error
            try:
                self.result = self._compute()
            except Exception as e:
                self.result = {"error": friendly_error(e)}
            self.checked.emit(self.result)

        threading.Thread(target=job, daemon=True).start()

    def _compute(self):
        """Pas besoin de numéro de version dans le code : 4tafy retient la release installée, et compare
        sinon le contenu des fichiers avec celui de la release."""
        commit = latest_release()
        if commit is None:
            return {"error": "aucune release publiée sur GitHub pour l'instant"}
        from .frozen import FROZEN
        if FROZEN:  # version .exe : on compare simplement les numéros de version
            from .config import VERSION
            lv, rv = parse_version(VERSION), tuple(commit["version"]) if commit.get("version") else None
            base = {"commit": commit, "local": VERSION, "new": [], "changed": [], "devcopy": [], "frozen": True,
                    "up_to_date": True, "ahead": False}
            if not rv or not lv or rv <= lv:
                return dict(base, ahead=bool(rv and lv and rv < lv))
            return dict(base, up_to_date=False, changed=[commit.get("installer") or "4tafy"])
        st = installed()
        base = {"commit": commit, "local": local_label(), "new": [], "changed": [], "devcopy": [],
                "up_to_date": True, "ahead": False}
        if st.get("sha") == commit["sha"]:
            return base  # déjà cette release
        rv, lv = commit.get("version"), st.get("version")
        if rv and lv and tuple(rv) <= tuple(lv):
            return dict(base, ahead=tuple(rv) < tuple(lv))  # jamais de retour vers une version plus ancienne
        if not rv and st.get("date") and st["date"] >= commit["date"]:
            return base
        files = download_tree(commit["zip"])
        new, changed = compare(files)
        self.files = files
        if not new and not changed:  # mêmes fichiers que la release : on retient qu'elle est installée
            STATE_FILE.write_text(json.dumps(_state_for(commit, files)), encoding="utf-8")
            return dict(base, local=local_label())
        if st.get("files"):
            # fichiers que tu as modifiés toi-même depuis la dernière mise à jour : on ne les écrase pas tout seul
            dev = locally_modified(st, changed)
        else:
            # copie jamais mise à jour par 4tafy ET modifiée après la release : c'est ta copie de travail
            dev = local_newer_than(commit["date"], changed) if not st else []
            if dev:  # tous les fichiers à la même heure = un zip qui vient d'être extrait, pas une copie de travail
                times = [(APP_DIR / r).stat().st_mtime for r in files if (APP_DIR / r).exists()]
                if times and max(times) - min(times) < 120:
                    dev = []
        return dict(base, new=new, changed=changed, devcopy=dev, up_to_date=False)

    def update(self):
        r = self.result
        if r.get("frozen"):
            return self._update_frozen(r)

        threading.Thread(target=lambda: self.applied.emit(self.apply_now()), daemon=True).start()

    def apply_now(self):
        """Sauvegarde puis écrit les fichiers (ajout / remplacement, aucune suppression). Synchrone : utilisé aussi
        à la fermeture de 4tafy quand la mise à jour a attendu la fin de l'écoute."""
        r = self.result or {}
        try:
            rels = r["new"] + r["changed"]
            bak = backup(rels)
            apply(self.files, rels, r["commit"])
            if "requirements.txt" in rels:
                install_requirements()
            return {"ok": True, "backup": str(bak), "msg": f"{len(rels)} fichier(s) ajouté(s) ou remplacé(s). "
                                                           f"Sauvegarde : {bak.name}"}
        except Exception as e:
            return {"ok": False, "msg": f"Échec de la mise à jour : {e}"}

    def _update_frozen(self, r):
        """Version .exe : télécharge l'installateur ; restart() le lancera en fermant 4tafy."""
        def job():
            global _pending_installer
            url = r["commit"].get("installer")
            if not url:
                return self.applied.emit({"ok": False, "msg": f"Cette release n'a pas d'installateur : télécharge "
                                                              f"la nouvelle version sur {REPO_URL}/releases"})
            try:
                import tempfile
                from .frozen import download_file
                check = r["commit"].get("check")
                folder = Path(tempfile.gettempdir())
                if sys.platform != "win32":     # dossier à soi : gardé si le mot de passe est refusé
                    folder = DATA_DIR / "maj"
                    folder.mkdir(parents=True, exist_ok=True)
                dest = folder / Path(urllib.parse.urlparse(url).path).name
                if not file_ok(dest, check):
                    if sys.platform != "win32":
                        for old in folder.glob("4tafy_*.deb*"):
                            old.unlink(missing_ok=True)
                    download_file(url, dest)
                    if check and not file_ok(dest, check):
                        dest.unlink(missing_ok=True)
                        raise OSError("fichier incomplet")
                _pending_installer = dest
                self.applied.emit({"ok": True, "backup": "", "frozen": True,
                                   "msg": "Nouvelle version téléchargée : installation…"})
            except Exception as e:
                from .net import friendly_error
                self.applied.emit({"ok": False, "msg": f"Échec du téléchargement : {friendly_error(e)}"})

        threading.Thread(target=job, daemon=True).start()

