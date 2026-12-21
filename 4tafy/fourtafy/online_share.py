"""Partage en ligne : envoie des playlists (vrais fichiers audio + pochettes) sur le site 4tafy (Cloudflare) et donne
un lien. Celui qui l'ouvre écoute ou télécharge dans son navigateur, ou récupère tout dans 4tafy sur iPhone, sans être
sur le même Wi-Fi que le PC. Le lien s'efface tout seul au bout de 7 jours (ou avant : « Supprimer le lien »).

Même format que « Envoyer vers l'iPhone » (manifest, audio/<id>, cover/<id>, plcover/<id>) : l'iPhone lit un partage
en ligne exactement comme le PC sur le Wi-Fi. Les sons WebM / Opus sont convertis en MP3 avant l'envoi.
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .config import VERSION

# Adresse du site : écrite dans le dépôt GitHub (site/url.txt) quand le site est mis en ligne, pour qu'elle puisse
# changer (nom de domaine…) sans nouvelle version de 4tafy. FOURTAFY_SITE la remplace (tests sur un site local).
SITE_FILE = "https://raw.githubusercontent.com/1fame-lgtm/4tafy/main/site/url.txt"
_site = os.environ.get("FOURTAFY_SITE", "").rstrip("/")
DEFAULT_SITE = "https://4tafy.1fame.workers.dev"   # adresse au moment de la version (si GitHub ne répond pas)


def support_url():
    """Page « Besoin d'aide ? » du site (sans attendre le réseau : adresse connue ou adresse par défaut)."""
    return f"{_site or DEFAULT_SITE}/support"


def themes_url():
    """Page « Packs de thèmes » du site."""
    return f"{_site or DEFAULT_SITE}/themes"
CHUNK = 20 * 1024 * 1024          # même taille de morceau que le site (une valeur KV : 25 Mio au plus)
MAX_MB = 300                      # le site refuse au-delà
COVER_MAX = 3 * 1024 * 1024       # une pochette plus grosse n'est pas envoyée (le son l'est quand même)


class ShareError(Exception):
    pass


def site():
    global _site
    if _site:
        return _site
    try:
        req = urllib.request.Request(SITE_FILE, headers={"User-Agent": f"4tafy/{VERSION}"})
        with urllib.request.urlopen(req, timeout=10) as r:
            url = r.read(300).decode("utf-8", "replace").strip().rstrip("/")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ShareError("Site 4tafy injoignable : vérifie ta connexion internet.") from None
    if not url.startswith("https://"):
        raise ShareError("Le site 4tafy n'est pas encore en ligne.")
    _site = url
    return url


def _request(method, url, body=None, headers=None, timeout=120):
    h = {"User-Agent": f"4tafy/{VERSION}"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
            return json.loads(data) if data[:1] in (b"{", b"[") else {}
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("error") or ""
        except Exception:
            msg = ""
        raise ShareError(msg or f"Le site a répondu une erreur (HTTP {e.code}).") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ShareError(f"Site 4tafy injoignable : vérifie ta connexion internet ({e}).") from None


class OnlineShare(QObject):
    """Envoi en arrière-plan. Signaux : progress(fait, total, texte), finished(infos du lien), failed(message)."""
    progress = Signal(int, int, str)
    finished = Signal(dict)
    failed = Signal(str)

    def __init__(self, server, parent=None):
        """server : le PhoneServer de la fenêtre (playlists cochées, manifeste, fichiers, conversion MP3)."""
        super().__init__(parent)
        self.server = server
        self.cancelled = False
        self.thread = None

    def start(self):
        self.cancelled = False
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def cancel(self):
        self.cancelled = True

    # ------------------------------------------------------------------------------------------ envoi
    def _files(self, man):
        """[(kind, id, chemin ou None si à convertir, ext, taille estimée)]"""
        out = []
        for pl in man["playlists"]:
            if pl.get("cover"):
                p = self.server.file_for("plcover", pl["id"])
                if p and os.path.getsize(p) <= COVER_MAX:
                    out.append(("plcover", pl["id"], p, Path(p).suffix[1:].lower(), os.path.getsize(p)))
                else:
                    pl["cover"] = False
        for tid, t in man["tracks"].items():
            if t.get("cover"):
                p = self.server.file_for("cover", tid)
                if p and os.path.getsize(p) <= COVER_MAX:
                    out.append(("cover", tid, p, Path(p).suffix[1:].lower(), os.path.getsize(p)))
                else:
                    t["cover"] = False
            ext = t.get("audio")
            if not ext:
                continue
            tr = self.server.lib.get(tid) or {}
            src = Path(tr.get("path") or "")
            if src.suffix.lower()[1:] == ext:
                out.append(("audio", tid, str(src), ext, src.stat().st_size))
            else:                       # WebM / Opus -> MP3 192 kbps (taille estimée d'après la durée)
                out.append(("audio", tid, None, ext, int(float(t.get("duration") or 240) * 192000 / 8 * 1.05)))
        return out

    def _run(self):
        try:
            self._send()
        except ShareError as e:
            self.failed.emit(str(e))
        except Exception as e:     # noqa: BLE001 - toute erreur doit revenir à la fenêtre
            self.failed.emit(f"Envoi impossible : {e}")

    def _send(self):
        man = self.server.manifest()
        if not man["playlists"]:
            raise ShareError("Coche au moins une playlist.")
        files = self._files(man)
        if not any(k == "audio" for k, *_ in files):
            raise ShareError("Aucun son de ces playlists n'a de fichier à envoyer.")
        total = sum(f[4] for f in files)
        if total > MAX_MB * 1024 * 1024:
            raise ShareError(f"Trop gros pour un lien : environ {total // 1048576} Mo, {MAX_MB} Mo au plus. "
                             "Coche moins de playlists.")
        name = man["playlists"][0]["name"] if len(man["playlists"]) == 1 else f"{len(man['playlists'])} playlists"
        self.progress.emit(0, len(files), "Création du lien…")
        made = _request("POST", f"{site()}/api/shares",
                        json.dumps({"name": name, "bytes": int(total * 1.1) + 1}).encode(),
                        {"Content-Type": "application/json"})
        code, token = made["code"], made["token"]
        auth = {"Authorization": f"Bearer {token}"}
        info = {"code": code, "token": token, "url": made["url"], "app": made["app"],
                "expires": made["expires"], "name": name, "created": int(time.time())}
        sent_audio = 0
        try:
            if self.server.converter:
                self.server.converter.want(self.server.to_convert())
            for i, (kind, ident, path, ext, _size) in enumerate(files):
                if self.cancelled:
                    raise ShareError("Envoi annulé.")
                n_audio = sum(1 for f in files if f[0] == "audio")
                if path is None:
                    self.progress.emit(i, len(files), f"Conversion en MP3 du son {sent_audio + 1} sur {n_audio}…")
                    path = self.server.file_for("audio", ident)
                    if not path:
                        man["tracks"][ident]["audio"] = None     # l'iPhone le retéléchargera depuis YouTube
                        continue
                self.progress.emit(i, len(files), "Envoi des pochettes…" if kind != "audio"
                                   else f"Envoi du son {sent_audio + 1} sur {n_audio}…")
                self._upload(code, auth, kind, ident, path, ext)
                if kind == "audio":
                    sent_audio += 1
            man["pc"] = "4tafy"            # pas le nom de l'ordinateur sur une page publique
            _request("PUT", f"{site()}/api/shares/{code}/manifest", json.dumps(man, ensure_ascii=False).encode(),
                     {**auth, "Content-Type": "application/json"})
        except BaseException:
            try:                         # lien à moitié envoyé : on l'efface
                _request("DELETE", f"{site()}/api/shares/{code}", headers=auth, timeout=20)
            except ShareError:
                pass
            raise
        self.progress.emit(len(files), len(files), "Lien prêt.")
        info["tracks"] = sent_audio
        self.finished.emit(info)

    def _upload(self, code, auth, kind, ident, path, ext):
        size = os.path.getsize(path)
        parts = max(1, -(-size // CHUNK))
        with open(path, "rb") as f:
            for n in range(parts):
                data = f.read(CHUNK)
                for attempt in range(3):          # une coupure réseau passagère ne fait pas tout échouer
                    try:
                        _request("PUT", f"{site()}/api/shares/{code}/{kind}/{ident}?part={n}&parts={parts}&ext={ext}",
                                 data, {**auth, "X-Total-Size": str(size), "Content-Type": "application/octet-stream"},
                                 timeout=300)
                        break
                    except ShareError:
                        if attempt == 2 or self.cancelled:
                            raise
                        time.sleep(2 + attempt * 3)


def delete(info):
    """Supprime un lien tout de suite (avant ses 7 jours)."""
    _request("DELETE", f"{site()}/api/shares/{info['code']}", headers={"Authorization": f"Bearer {info['token']}"},
             timeout=30)


def remember(settings, info):
    """Garde les liens créés (pour pouvoir les supprimer) ; les liens expirés sont oubliés."""
    now = time.time() * 1000
    keep = [s for s in (settings["online_shares"] or []) if s.get("expires", 0) > now]
    keep.append({k: info[k] for k in ("code", "token", "url", "expires", "name")})
    settings["online_shares"] = keep[-50:]
    settings.save()
