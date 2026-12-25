"""Profils d'écoute : une personne = un profil (nom + photo) avec ses titres likés, ses playlists, ses écoutes, son
bilan et ses réglages. Les fichiers de musique et les pochettes restent communs à tout le monde.

- DATA_DIR/profiles.json : {"profiles": [{"id", "name", "photo"}], "current", "ask", "shared"}
- profil « main » (le premier, celui d'avant les profils) : ses fichiers restent à la racine de DATA_DIR, rien ne bouge
- autres profils : DATA_DIR/profiles/<id>/ (settings.json, me.json, stats.json, mixes.json, releases.json, photo.png)
- « shared » : les sons importés sont visibles par tous les profils (sinon chacun ne voit que les siens)
- « ask » : l'écran « Qui écoute ? » s'ouvre à chaque démarrage (même avec un seul profil : on peut en ajouter un)
"""
import json
import os
import shutil
import time
import uuid
from pathlib import Path

from . import config

MAIN = "main"


def _file():
    return config.DATA_DIR / "profiles.json"


def load():
    try:
        d = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d.setdefault("profiles", [])
    if not any(p.get("id") == MAIN for p in d["profiles"]):
        d["profiles"].insert(0, {"id": MAIN, "name": "Moi", "photo": ""})
    d.setdefault("current", MAIN)
    d.setdefault("ask", True)
    d.setdefault("shared", True)
    if not any(p["id"] == d["current"] for p in d["profiles"]):
        d["current"] = MAIN
    return d


def save(d):
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _file().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, _file())


def get(pid, d=None):
    d = d or load()
    return next((p for p in d["profiles"] if p["id"] == pid), None)


def current():
    return get(config.PROFILE_ID) or {"id": MAIN, "name": "Moi", "photo": ""}


def dir_of(pid):
    return config.DATA_DIR if pid == MAIN else config.DATA_DIR / "profiles" / pid


def shared():
    return bool(load()["shared"])


def photo_file(p):
    f = dir_of(p["id"]) / "photo.png" if p.get("photo") else None
    return f if f and f.exists() else None


SWITCHED = False        # 4tafy vient d'être relancé par un changement de profil


def startup_profile():
    """Profil à ouvrir : celui choisi juste avant une relance (changement de profil), sinon le dernier utilisé."""
    global SWITCHED
    pid = os.environ.pop("FOURTAFY_PROFILE", None)
    d = load()
    if pid and get(pid, d):
        SWITCHED = not os.environ.get("FOURTAFY_SELFTEST")
        return pid
    return d["current"]


def should_ask():
    """« Qui écoute ? » au démarrage : option active, et pas une relance de 4tafy."""
    if os.environ.get("FOURTAFY_SELFTEST") or os.environ.get("FOURTAFY_RESTARTED"):
        return False
    return bool(load()["ask"])


def set_current(pid):
    d = load()
    d["current"] = pid
    save(d)


def create(name):
    """Nouveau profil. Il reprend les réglages du profil en cours (sortie son, langue, thème) mais rien de personnel."""
    d = load()
    pid = uuid.uuid4().hex[:8]
    folder = dir_of(pid)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        src = json.loads((dir_of(config.PROFILE_ID) / "settings.json").read_text(encoding="utf-8"))
        for k in ("followed", "releases_notified", "resume", "resume_state", "online_shares", "news_seen"):
            src.pop(k, None)
        (folder / "settings.json").write_text(json.dumps(src, indent=2, ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError):
        pass
    d["profiles"].append({"id": pid, "name": (name or "").strip() or "Profil", "photo": "", "created": time.time()})
    save(d)
    return pid


def update(pid, **fields):
    d = load()
    p = get(pid, d)
    if p:
        p.update(fields)
        save(d)


def set_options(**opts):
    d = load()
    d.update({k: bool(v) for k, v in opts.items() if k in ("ask", "shared")})
    save(d)


def set_photo(pid, src):
    """Photo de profil : recadrée au carré (centre de l'image), 256 px. Renvoie False si l'image est illisible."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    img = QImage(str(src))
    if img.isNull():
        return False
    side = min(img.width(), img.height())
    img = img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)
    img = img.scaled(256, 256, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    folder = dir_of(pid)
    folder.mkdir(parents=True, exist_ok=True)
    if not img.save(str(folder / "photo.png"), "PNG"):
        return False
    update(pid, photo="photo.png", photo_time=time.time())
    return True


def clear_photo(pid):
    try:
        (dir_of(pid) / "photo.png").unlink(missing_ok=True)
    except OSError:
        pass
    update(pid, photo="")


def remove(pid):
    """Supprime un profil (pas le premier) et ses données personnelles. La musique, commune, reste."""
    if pid == MAIN:
        return False
    d = load()
    d["profiles"] = [p for p in d["profiles"] if p["id"] != pid]
    if d["current"] == pid:
        d["current"] = MAIN
    save(d)
    shutil.rmtree(dir_of(pid), ignore_errors=True)
    return True


def liked_count(pid):
    """Nombre de titres likés du profil (affiché sous sa photo dans « Qui écoute ? »)."""
    try:
        if pid == MAIN:
            data = json.loads(config.LIBRARY_FILE.read_text(encoding="utf-8"))
            return sum(1 for t in data.get("tracks", []) if t.get("liked") and not t.get("discover"))
        data = json.loads((dir_of(pid) / "me.json").read_text(encoding="utf-8"))
        return sum(1 for v in data.get("tracks", {}).values() if v.get("liked"))
    except (OSError, ValueError):
        return 0


# ------------------------------------------------------------------ photo ronde
PALETTE = ("#43e97b,#0f766e", "#12c2e9,#1e3c72", "#f7b733,#fc4a1a", "#a18cd1,#5b247a", "#ff6a5a,#b0306a",
           "#8ec5fc,#3b4a9b")


def avatar(p, size, dpr=1.0, ring=None):
    """QPixmap ronde : la photo du profil, sinon son initiale sur un dégradé (couleur fixe par profil)."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
    pm = QPixmap(round(size * dpr), round(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    qp = QPainter(pm)
    qp.setRenderHint(QPainter.Antialiasing)
    qp.setRenderHint(QPainter.SmoothPixmapTransform)
    r = QRectF(0, 0, size, size)
    inner = r.adjusted(3, 3, -3, -3) if ring else r
    clip = QPainterPath()
    clip.addEllipse(inner)
    qp.save()
    qp.setClipPath(clip)
    f = photo_file(p)
    img = QPixmap(str(f)) if f else QPixmap()
    if not img.isNull():
        qp.drawPixmap(inner, img, QRectF(img.rect()))
    else:
        a, b = PALETTE[sum(map(ord, p.get("id", ""))) % len(PALETTE)].split(",")
        g = QLinearGradient(inner.topLeft(), inner.bottomRight())
        g.setColorAt(0, QColor(a))
        g.setColorAt(1, QColor(b))
        qp.fillPath(clip, g)
        font = QFont()
        font.setFamilies(["Inter", "Segoe UI", "Helvetica Neue", "Arial"])
        font.setPixelSize(max(8, round(inner.height() * 0.42)))
        font.setWeight(QFont.Bold)
        qp.setFont(font)
        qp.setPen(QColor("#ffffff"))
        qp.drawText(inner, Qt.AlignCenter, (p.get("name") or "?").strip()[:1].upper() or "?")
    qp.restore()
    if ring:
        qp.setPen(QPen(QColor(ring), 2))
        qp.setBrush(Qt.NoBrush)
        qp.drawEllipse(r.adjusted(1, 1, -1, -1))
    qp.end()
    return pm
