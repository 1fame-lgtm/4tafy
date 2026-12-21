"""Thèmes en fichiers et PACKS de thèmes.

Un thème = un fichier .json (+ éventuellement son image de fond à côté) :

    {"app": "4tafy", "format": 2, "name": "Néon Tokyo", "description": "…",
     "colors": {"bg": "#…", "panel": "#…", "card": "#…", "hover": "#…", "accent": "#…", "text": "#…",
                "subtext": "#…", "border": "#…"},
     "style": {"buttons": "pill", "borders": "neon", "nav": "bar", …},      ← la FORME (voir themes.STYLE_DEFAULTS)
     "wallpaper": "neon_tokyo.png",                                        ← chemin relatif au fichier .json
     "wallpaper_dim": 20, "wallpaper_blur": 0, "panel_opacity": 72, "radius": 16,
     "font_family": "Segoe UI", "font_size": 10, "accent_glow": false, "window_shadow": true}

Un pack = un dossier qui contient plusieurs thèmes. « Charger un pack » copie ses thèmes (et leurs images) dans
~/4tafy/themes/<nom du pack>/ : ils apparaissent dans Personnaliser → Mes thèmes. Rien n'est jamais supprimé.
"""
import json
import shutil
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap

from .config import THEMES_DIR
from .themes import COLOR_LABELS, STYLE_DEFAULTS

# réglages du look qu'un thème peut changer (en plus des couleurs, de la forme et du fond)
LOOK_VALUES = ("wallpaper_dim", "wallpaper_blur", "panel_opacity", "radius", "font_family", "font_size",
               "accent_glow", "window_shadow")
IMPORTED = "Importés"


def read_theme(path):
    """Le thème contenu dans ce fichier, ou None si ce n'est pas un thème 4tafy."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("app") != "4tafy" or not isinstance(data.get("colors"), dict):
        return None
    data.setdefault("name", Path(path).name.split(".")[0])
    return data


def wallpaper_path(data, base_dir):
    wp = data.get("wallpaper") or ""
    if not wp:
        return None
    p = Path(wp)
    if not p.is_absolute():
        p = Path(base_dir) / p
    return p if p.exists() else None


def installed_themes():
    """[(fichier, thème)] de ~/4tafy/themes (packs et thèmes importés), rangés par pack puis par ordre."""
    out = []
    if THEMES_DIR.exists():
        for f in THEMES_DIR.rglob("*.json"):
            data = read_theme(f)
            if data:
                out.append((f, data))
    out.sort(key=lambda x: (x[0].parent != THEMES_DIR, x[0].parent.name.lower(), x[1].get("order", 99),
                            x[1]["name"].lower()))
    return out


def _copy_theme(src, data, dest_dir):
    dest_dir.mkdir(parents=True, exist_ok=True)
    wp = wallpaper_path(data, src.parent)
    if wp is not None:
        shutil.copy2(wp, dest_dir / wp.name)
        data = dict(data, wallpaper=wp.name)   # chemin relatif : le thème reste déplaçable
    elif data.get("wallpaper"):
        data = dict(data, wallpaper="")
    dest = dest_dir / src.name
    dest.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return dest


def install_pack(folder):
    """Copie tous les thèmes d'un dossier (pack) dans ~/4tafy/themes/<nom du pack>/. Renvoie la liste installée."""
    folder = Path(folder)
    files = sorted(folder.glob("*.json")) or sorted(folder.glob("*/*.json"))
    done = []
    for f in files:
        data = read_theme(f)
        if data:
            done.append(_copy_theme(f, data, THEMES_DIR / folder.name))
    return done


ZIP_KEEP = (".json", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".txt")
ZIP_MAX = 300 * 1024 * 1024


def install_zip(path):
    """Installe un pack téléchargé en .zip (site 4tafy → Packs de thèmes) sans le décompresser soi-même.
    Le pack prend le nom du dossier du zip (ou du fichier). On ne garde que les thèmes et leurs images, chaque
    fichier à plat dans le dossier du pack (aucun chemin du zip n'est suivi). Renvoie la liste installée."""
    import tempfile
    import zipfile
    path = Path(path)
    try:
        z = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as e:
        raise ValueError("ce fichier .zip est abîmé ou n'en est pas un") from e
    with z:
        infos = [i for i in z.infolist() if not i.is_dir() and Path(i.filename).suffix.lower() in ZIP_KEEP]
        if sum(i.file_size for i in infos) > ZIP_MAX:
            raise ValueError("ce pack est trop gros")
        tops = {i.filename.replace("\\", "/").split("/")[0] for i in infos if "/" in i.filename.replace("\\", "/")}
        name = tops.pop() if len(tops) == 1 else path.stem
        name = "".join(c for c in name if c not in '<>:"/\\|?*').strip(" .") or "Pack"
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / name
            folder.mkdir()
            for i in infos:
                (folder / Path(i.filename.replace("\\", "/")).name).write_bytes(z.read(i))
            done = install_pack(folder)
    if not done:
        raise ValueError("aucun thème 4tafy dans ce .zip")
    return done


def install_theme_file(path):
    """Copie un seul thème (et son image) dans ~/4tafy/themes/Importés/."""
    path = Path(path)
    data = read_theme(path)
    if not data:
        raise ValueError("ce fichier n'est pas un thème 4tafy")
    if THEMES_DIR in path.parents:   # déjà installé : rien à copier
        return path
    return _copy_theme(path, data, THEMES_DIR / IMPORTED)


def apply_theme(settings, data, base_dir):
    """Applique un thème : couleurs, FORME, fond d'écran, police… (la page Personnaliser se met à jour ensuite).
    Retient le look d'avant pour que les thèmes intégrés (couleurs seules) puissent le remettre."""
    style = settings.data.get("style") if isinstance(settings.data.get("style"), dict) else {}
    restore = style.get("_restore") or {k: settings[k] for k in LOOK_VALUES + ("wallpaper",)}
    settings.colors.update({k: v for k, v in data["colors"].items() if k in COLOR_LABELS and QColor(v).isValid()})
    for k in LOOK_VALUES:
        if k in data:
            settings[k] = data[k]
    new_style = {k: v for k, v in (data.get("style") or {}).items() if k in STYLE_DEFAULTS}
    new_style["_restore"] = restore
    settings["style"] = new_style
    if "wallpaper" in data:
        wp = wallpaper_path(data, base_dir)
        settings["wallpaper"] = str(wp) if wp else ""
    settings["preset"] = data["name"]


def leave_theme(settings):
    """On repasse sur un thème intégré : on enlève la forme du thème et on remet police, fond… d'avant."""
    style = settings.data.get("style") if isinstance(settings.data.get("style"), dict) else {}
    restore = style.get("_restore") or {}
    for k, v in restore.items():
        settings[k] = v
    settings["style"] = {}


def export_theme(settings, dest):
    """Écrit le thème actuel (forme et image de fond comprises, l'image est copiée à côté)."""
    dest = Path(dest)
    data = {"app": "4tafy", "format": 2, "name": dest.name.split(".")[0], "colors": dict(settings.colors)}
    data.update({k: settings[k] for k in LOOK_VALUES})
    style = settings.data.get("style") if isinstance(settings.data.get("style"), dict) else {}
    data["style"] = {k: v for k, v in style.items() if k in STYLE_DEFAULTS}
    wp = Path(settings["wallpaper"]) if settings["wallpaper"] else None
    if wp and wp.exists():
        img = dest.with_name(dest.name.split(".")[0] + "_fond" + wp.suffix.lower())
        if img.resolve() != wp.resolve():
            shutil.copy2(wp, img)
        data["wallpaper"] = img.name
    else:
        data["wallpaper"] = ""
    dest.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return dest


def preview_icon(data, base_dir, w=64, h=44):
    """Aperçu du thème : son image de fond (ou ses couleurs), un panneau, une pastille d'accent."""
    c = data["colors"]
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, w, h), 8, 8)
    p.setClipPath(clip)
    p.fillRect(0, 0, w, h, QColor(c.get("bg", "#000")))
    wp = wallpaper_path(data, base_dir)
    if wp is not None:
        img = QPixmap(str(wp))
        if not img.isNull():
            img = img.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            p.drawPixmap(0, 0, img, (img.width() - w) // 2, (img.height() - h) // 2, w, h)
    st = data.get("style") or {}
    r = {"pill": 6, "square": 1, "sharp": 0}.get(st.get("buttons"), 3)
    panel = QColor(c.get("panel", "#222"))
    panel.setAlpha(225)
    p.setPen(Qt.NoPen)
    p.setBrush(panel)
    p.drawRoundedRect(QRectF(4, 4, w * 0.30, h - 8), r, r)
    p.setBrush(QColor(c.get("accent", "#f00")))
    p.drawRoundedRect(QRectF(w * 0.42, h * 0.58, w * 0.40, h * 0.24), r * 2, r * 2)
    p.setBrush(QColor(c.get("text", "#fff")))
    p.drawRoundedRect(QRectF(w * 0.42, h * 0.20, w * 0.48, 4), 2, 2)
    if st.get("borders") in ("bold", "neon"):
        p.setBrush(Qt.NoBrush)
        p.setPen(QColor(c["text"] if st.get("borders") == "bold" else c["accent"]))
        p.drawRoundedRect(QRectF(w * 0.42, h * 0.58, w * 0.40, h * 0.24), r * 2, r * 2)
    p.end()
    return QIcon(pm)
