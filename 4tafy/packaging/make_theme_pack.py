"""Fabrique le « Pack de thèmes » de 4tafy : 10 thèmes qui changent tout le look (couleurs, forme des boutons,
contours, menu, polices, fond d'écran dessiné ici même).

    python packaging/make_theme_pack.py ["dossier de sortie"]

Puis dans 4tafy : Personnaliser → Mes thèmes → « Charger un pack de thèmes… » → choisir ce dossier.
Polices utilisées : uniquement celles livrées avec Windows 10 / 11.
"""
import json
import math
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen,  # noqa: E402
                           QRadialGradient)

W, H = 1920, 1080
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "Pack de thèmes"


def col(hex_color, a=255):
    c = QColor(hex_color)
    c.setAlpha(a)
    return c


def canvas(fill):
    img = QImage(W, H, QImage.Format_RGB32)
    img.fill(QColor(fill))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    return img, p


def vgrad(p, stops, rect=None):
    rect = rect or QRectF(0, 0, W, H)
    g = QLinearGradient(0, rect.top(), 0, rect.bottom())
    for pos, c in stops:
        g.setColorAt(pos, QColor(c))
    p.fillRect(rect, g)


def glow(p, x, y, r, c, a):
    g = QRadialGradient(QPointF(x, y), r)
    g.setColorAt(0, col(c, a))
    g.setColorAt(1, col(c, 0))
    p.fillRect(QRectF(x - r, y - r, 2 * r, 2 * r), g)


def vignette(p, a=150):
    g = QRadialGradient(QPointF(W / 2, H / 2), W * 0.75)
    g.setColorAt(0.55, QColor(0, 0, 0, 0))
    g.setColorAt(1, QColor(0, 0, 0, a))
    p.fillRect(QRectF(0, 0, W, H), g)


# =========================================================================== fonds d'écran
def wp_synthwave(rnd):
    img, p = canvas("#07021a")
    hz = H * 0.60
    vgrad(p, [(0, "#05010f"), (0.55, "#2a0845"), (1, "#5b0f5e")], QRectF(0, 0, W, hz))
    for _ in range(260):  # étoiles
        p.fillRect(QRectF(rnd.random() * W, rnd.random() * hz * 0.8, 2, 2), col("#ffffff", rnd.randint(40, 200)))
    cx, cy, r = W / 2, hz - H * 0.06, H * 0.26  # soleil rayé
    sun = QPainterPath()
    sun.addEllipse(QPointF(cx, cy), r, r)
    clip = QPainterPath()
    clip.addRect(QRectF(0, 0, W, hz))
    p.save()
    p.setClipPath(sun.intersected(clip))
    vgrad(p, [(0, "#ffe259"), (0.5, "#ff7a59"), (1, "#ff2bd6")], QRectF(cx - r, cy - r, 2 * r, 2 * r))
    for k in range(7):
        y = cy + r * 0.05 + k * r * 0.13
        p.fillRect(QRectF(cx - r, y, 2 * r, 3 + k * 2.2), QColor("#2a0845"))
    p.restore()
    glow(p, cx, cy, r * 1.9, "#ff2bd6", 70)
    p.fillRect(QRectF(0, hz, W, H - hz), QColor("#0a0218"))  # sol + grille en perspective
    vp = QPointF(W / 2, hz)
    for width, a in ((7, 40), (2, 200)):
        p.setPen(QPen(col("#ff2bd6", a), width))
        for i in range(1, 15):
            y = hz + (H - hz) * (i / 14) ** 2.1
            p.drawLine(QPointF(0, y), QPointF(W, y))
        for i in range(-16, 17):
            p.drawLine(vp, QPointF(W / 2 + i * W / 10, H))
    g = QLinearGradient(0, hz - 30, 0, hz + 60)
    g.setColorAt(0, col("#ff2bd6", 0))
    g.setColorAt(0.4, col("#ff9df0", 140))
    g.setColorAt(1, col("#ff2bd6", 0))
    p.fillRect(QRectF(0, hz - 30, W, 90), g)
    p.end()
    return img


def wp_scanlines(rnd):
    img, p = canvas("#000000")
    glow(p, W * 0.5, H * 0.45, W * 0.7, "#0b3d18", 255)
    for _ in range(9000):
        p.fillRect(QRectF(rnd.random() * W, rnd.random() * H, 1, 1), col("#33ff66", rnd.randint(8, 40)))
    p.setPen(QPen(col("#000000", 120), 1))
    for y in range(0, H, 3):
        p.drawLine(0, y, W, y)
    vignette(p, 230)
    p.end()
    return img


def wp_paper(rnd):
    img, p = canvas("#f3ead8")
    for _ in range(60000):
        dark = rnd.random() < 0.6
        p.fillRect(QRectF(rnd.random() * W, rnd.random() * H, 1.2, 1.2),
                   col("#5a4630" if dark else "#ffffff", rnd.randint(6, 26)))
    p.setPen(QPen(col("#8a7356", 14), 1))
    for _ in range(420):  # fibres du papier
        x, y = rnd.random() * W, rnd.random() * H
        path = QPainterPath(QPointF(x, y))
        a = rnd.random() * math.tau
        L = rnd.uniform(20, 90)
        path.quadTo(QPointF(x + math.cos(a) * L * 0.5 + rnd.uniform(-8, 8), y + math.sin(a) * L * 0.5 + rnd.uniform(-8, 8)),
                    QPointF(x + math.cos(a) * L, y + math.sin(a) * L))
        p.drawPath(path)
    g = QRadialGradient(QPointF(W / 2, H / 2), W * 0.78)
    g.setColorAt(0.5, col("#d8c39c", 0))
    g.setColorAt(1, col("#b99d6c", 120))
    p.fillRect(QRectF(0, 0, W, H), g)
    p.end()
    return img


def wp_glass(rnd):
    img, p = canvas("#0d0a1e")
    for x, y, r, c, a in ((0.15, 0.20, 0.55, "#7b5cff", 230), (0.85, 0.15, 0.45, "#ff5ca8", 210),
                          (0.70, 0.85, 0.55, "#20c5ff", 200), (0.25, 0.90, 0.40, "#ff9f43", 190),
                          (0.55, 0.45, 0.35, "#b05cff", 150)):
        glow(p, W * x, H * y, W * r, c, a)
    for _ in range(14000):
        p.fillRect(QRectF(rnd.random() * W, rnd.random() * H, 1, 1), col("#ffffff", rnd.randint(4, 14)))
    p.end()
    return img


def wp_vapor(rnd):
    img, p = canvas("#1b0f2e")
    hz = H * 0.62
    vgrad(p, [(0, "#2b1055"), (0.45, "#7c3aa8"), (0.8, "#ff71ce"), (1, "#ffb3e6")], QRectF(0, 0, W, hz))
    cx, cy, r = W * 0.5, hz - H * 0.05, H * 0.24
    sun = QPainterPath()
    sun.addEllipse(QPointF(cx, cy), r, r)
    clip = QPainterPath()
    clip.addRect(QRectF(0, 0, W, hz))
    p.save()
    p.setClipPath(sun.intersected(clip))
    vgrad(p, [(0, "#fff5a5"), (1, "#ff8fd8")], QRectF(cx - r, cy - r, 2 * r, 2 * r))
    for k in range(6):
        p.fillRect(QRectF(cx - r, cy + k * r * 0.15, 2 * r, 4 + k * 2.5), QColor("#ff71ce"))
    p.restore()
    vgrad(p, [(0, "#1a0a33"), (1, "#05010d")], QRectF(0, hz, W, H - hz))
    vp = QPointF(W / 2, hz)
    p.setPen(QPen(col("#01cdfe", 170), 2))
    for i in range(1, 13):
        y = hz + (H - hz) * (i / 12) ** 2
        p.drawLine(QPointF(0, y), QPointF(W, y))
    for i in range(-14, 15):
        p.drawLine(vp, QPointF(W / 2 + i * W / 9, H))
    for side in (-1, 1):  # palmiers stylisés
        bx = W / 2 + side * W * 0.36
        p.setPen(QPen(QColor("#150726"), 14, Qt.SolidLine, Qt.RoundCap))
        trunk = QPainterPath(QPointF(bx, hz + 40))
        trunk.quadTo(QPointF(bx + side * 30, hz - 160), QPointF(bx - side * 10, hz - 330))
        p.drawPath(trunk)
        p.setPen(QPen(QColor("#150726"), 10, Qt.SolidLine, Qt.RoundCap))
        top = QPointF(bx - side * 10, hz - 330)
        for a in range(0, 360, 45):
            leaf = QPainterPath(top)
            ang = math.radians(a)
            leaf.quadTo(QPointF(top.x() + math.cos(ang) * 110, top.y() + math.sin(ang) * 60 - 50),
                        QPointF(top.x() + math.cos(ang) * 190, top.y() + math.sin(ang) * 90 + 30))
            p.drawPath(leaf)
    p.end()
    return img


INVADER = ["00100000100", "00010001000", "00111111100", "01101110110", "11111111111", "10111111101",
           "10100000101", "00011011000"]


def wp_arcade(rnd):
    img, p = canvas("#0b0d1f")
    p.setPen(QPen(col("#3b4cff", 22), 1))
    for x in range(0, W, 24):
        p.drawLine(x, 0, x, H)
    for y in range(0, H, 24):
        p.drawLine(0, y, W, y)
    for _ in range(420):
        s = rnd.choice((2, 3, 4))
        p.fillRect(QRectF(int(rnd.random() * W / 4) * 4, int(rnd.random() * H / 4) * 4, s, s),
                   col(rnd.choice(("#ffffff", "#ffd60a", "#00e5ff", "#ff4d8d")), rnd.randint(70, 230)))
    for (x, y, px, c, a) in ((0.08, 0.12, 9, "#00e5ff", 90), (0.82, 0.20, 7, "#ff4d8d", 80),
                             (0.70, 0.78, 10, "#ffd60a", 70), (0.18, 0.80, 6, "#7cff6b", 70)):
        for j, row in enumerate(INVADER):
            for i, bit in enumerate(row):
                if bit == "1":
                    p.fillRect(QRectF(W * x + i * px, H * y + j * px, px, px), col(c, a))
    p.end()
    return img


def wp_forest(rnd):
    img, p = canvas("#06140e")
    vgrad(p, [(0, "#0f2a1c"), (1, "#040c08")])
    for _ in range(140):
        r = rnd.uniform(18, 120)
        c = rnd.choice(("#8bd450", "#c9f27c", "#4fb38a", "#f2e27c"))
        glow(p, rnd.random() * W, rnd.random() * H, r, c, rnd.randint(25, 95))
    for _ in range(60):  # quelques lucioles nettes
        x, y = rnd.random() * W, rnd.random() * H
        glow(p, x, y, 6, "#f7ffb0", 220)
    vignette(p, 200)
    p.end()
    return img


def wp_lava(rnd):
    img, p = canvas("#0c0505")
    vgrad(p, [(0, "#0c0505"), (0.7, "#1a0705"), (1, "#3a0d05")])
    glow(p, W * 0.5, H * 1.05, W * 0.6, "#ff5a1f", 150)
    cracks = []
    for _ in range(26):
        x, y = rnd.random() * W, rnd.random() * H
        a = rnd.random() * math.tau
        path = QPainterPath(QPointF(x, y))
        for _ in range(rnd.randint(8, 22)):
            a += rnd.uniform(-0.8, 0.8)
            L = rnd.uniform(18, 60)
            x, y = x + math.cos(a) * L, y + math.sin(a) * L
            path.lineTo(QPointF(x, y))
        cracks.append(path)
    for width, c, a in ((14, "#ff3d00", 30), (7, "#ff5a1f", 70), (3, "#ff9a3c", 170), (1.2, "#ffe08a", 230)):
        p.setPen(QPen(col(c, a), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for path in cracks:
            p.drawPath(path)
    for _ in range(300):  # braises
        glow(p, rnd.random() * W, rnd.random() * H, rnd.uniform(2, 6), rnd.choice(("#ff9a3c", "#ffd36b")),
             rnd.randint(90, 230))
    vignette(p, 170)
    p.end()
    return img


# =========================================================================== les thèmes
THEMES = [
    dict(file="neon_tokyo", name="Néon Tokyo", wp=wp_synthwave,
         description="Grille néon et soleil synthwave, boutons pilule, contours lumineux.",
         colors=dict(bg="#07060f", panel="#0e0b1f", card="#161230", hover="#221b48", accent="#ff2bd6",
                     text="#f4eaff", subtext="#a99bd6", border="#2c2260"),
         style=dict(buttons="pill", borders="neon", nav="bar", slider="line", scrollbar="thin", cards="outlined",
                    title_font="Bahnschrift", title_weight=700, title_size=20, window_outline="accent",
                    sidebar="clear", player_bar="clear"),
         look=dict(wallpaper_dim=28, panel_opacity=70, radius=16, font_family="Segoe UI", font_size=10,
                   accent_glow=False, window_shadow=True)),
    dict(file="terminal", name="Terminal", wp=wp_scanlines,
         description="Écran phosphore vert : police machine à écrire, angles droits, lignes de balayage.",
         colors=dict(bg="#000000", panel="#020a02", card="#041204", hover="#0a2a0a", accent="#33ff66",
                     text="#b8ffc8", subtext="#4fa866", border="#0f3d16"),
         style=dict(buttons="sharp", borders="neon", nav="bar", slider="line", scrollbar="thin", cards="outlined",
                    title_font="Consolas", title_weight=700, title_size=14, density="compact",
                    window_outline="accent"),
         look=dict(wallpaper_dim=8, panel_opacity=86, radius=0, font_family="Consolas", font_size=10,
                   accent_glow=False, window_shadow=False)),
    dict(file="papier", name="Papier", wp=wp_paper,
         description="Clair, texture de papier, titres en italique à l'encre, encre rouge.",
         colors=dict(bg="#f3ead8", panel="#efe4cf", card="#e8dcc3", hover="#e0d2b5", accent="#b5322a",
                     text="#2a2119", subtext="#7b6a58", border="#c9b896"),
         style=dict(buttons="square", borders="none", nav="bar", slider="line", scrollbar="thin", cards="outlined",
                    title_font="Georgia", title_weight=700, title_size=22, title_italic=True,
                    window_outline="none", sidebar="clear", player_bar="clear"),
         look=dict(wallpaper_dim=0, panel_opacity=62, radius=4, font_family="Constantia", font_size=11,
                   accent_glow=False, window_shadow=True)),
    dict(file="verre", name="Verre", wp=wp_glass,
         description="Panneaux en verre dépoli sur des taches de couleur, très arrondi et aéré.",
         colors=dict(bg="#0d0a1e", panel="#1a1535", card="#241d48", hover="#30285c", accent="#8b7bff",
                     text="#ffffff", subtext="#c3bde8", border="#3a3170"),
         style=dict(buttons="pill", borders="none", nav="accent", slider="thick", scrollbar="thin", cards="filled",
                    title_font="Segoe UI", title_weight=600, title_size=22, density="comfy", sidebar="clear",
                    player_bar="clear"),
         look=dict(wallpaper_dim=12, panel_opacity=38, radius=24, font_family="Segoe UI", font_size=10,
                   accent_glow=False, window_shadow=True)),
    dict(file="brutal", name="Brutal", wp=None,
         description="Néo-brutalisme : gros contours noirs, angles droits, jaune et bleu électrique.",
         colors=dict(bg="#fff7e0", panel="#ffe066", card="#ffffff", hover="#ffd43b", accent="#2f5bff",
                     text="#111111", subtext="#3d3d3d", border="#111111"),
         style=dict(buttons="sharp", borders="bold", nav="accent", slider="thick", scrollbar="bold",
                    cards="outlined", title_font="Impact", title_weight=400, title_size=24, density="comfy",
                    window_outline="bold", player_bar="accent"),
         look=dict(wallpaper_dim=0, panel_opacity=100, radius=0, font_family="Segoe UI", font_size=10,
                   accent_glow=False, window_shadow=False)),
    dict(file="vaporwave", name="Vaporwave", wp=wp_vapor,
         description="Soleil rayé, palmiers et grille cyan ; titres en italique façon années 90.",
         colors=dict(bg="#1b0f2e", panel="#2a1748", card="#35205a", hover="#45296f", accent="#ff71ce",
                     text="#fff0fb", subtext="#c7a6e6", border="#4d2f7a"),
         style=dict(buttons="pill", borders="neon", nav="accent", slider="thick", scrollbar="bold", cards="filled",
                    title_font="Times New Roman", title_weight=700, title_size=24, title_italic=True,
                    window_outline="accent", sidebar="accent", player_bar="accent"),
         look=dict(wallpaper_dim=30, panel_opacity=64, radius=18, font_family="Trebuchet MS", font_size=10,
                   accent_glow=False, window_shadow=True)),
    dict(file="arcade", name="Arcade", wp=wp_arcade,
         description="Borne d'arcade : pixels, envahisseurs, jaune vif et gros contours.",
         colors=dict(bg="#0b0d1f", panel="#12153a", card="#1a1e4d", hover="#252a66", accent="#ffd60a",
                     text="#ffffff", subtext="#9aa3d9", border="#2b3170"),
         style=dict(buttons="square", borders="bold", nav="accent", slider="thick", scrollbar="bold",
                    cards="outlined", title_font="Bahnschrift", title_weight=800, title_size=22,
                    window_outline="accent"),
         look=dict(wallpaper_dim=18, panel_opacity=84, radius=4, font_family="Bahnschrift", font_size=10,
                   accent_glow=False, window_shadow=False)),
    dict(file="foret", name="Forêt", wp=wp_forest,
         description="Lucioles dans les feuillages, titres à l'ancienne, tout en douceur.",
         colors=dict(bg="#0a1410", panel="#10201a", card="#172c23", hover="#1f3a2e", accent="#8bd450",
                     text="#eef7e9", subtext="#9bb8a5", border="#24453a"),
         style=dict(buttons="rounded", borders="none", nav="accent", scrollbar="thin", cards="filled",
                    title_font="Palatino Linotype", title_weight=700, title_size=20, density="comfy",
                    window_outline="none", sidebar="clear", player_bar="clear"),
         look=dict(wallpaper_dim=22, panel_opacity=60, radius=14, font_family="Segoe UI", font_size=10,
                   accent_glow=False, window_shadow=True)),
    dict(file="minimal", name="Minimal", wp=None,
         description="Blanc, noir, rien d'autre : grands titres fins, beaucoup d'air, aucun contour.",
         colors=dict(bg="#ffffff", panel="#fafafa", card="#f4f4f5", hover="#ececee", accent="#111111",
                     text="#111111", subtext="#8a8a8f", border="#e6e6e8"),
         style=dict(buttons="pill", borders="none", nav="bar", slider="line", scrollbar="thin", cards="flat",
                    title_font="Segoe UI", title_weight=300, title_size=26, density="comfy",
                    window_outline="none", sidebar="clear", player_bar="clear"),
         look=dict(wallpaper_dim=0, panel_opacity=100, radius=18, font_family="Segoe UI", font_size=10,
                   accent_glow=False, window_shadow=True)),
    dict(file="lave", name="Lave", wp=wp_lava,
         description="Fissures de lave et braises, titres massifs, contours incandescents.",
         colors=dict(bg="#0c0505", panel="#170909", card="#220d0b", hover="#311310", accent="#ff5a1f",
                     text="#fff1ea", subtext="#c9958a", border="#3d1712"),
         style=dict(buttons="square", borders="neon", nav="bar", slider="thick", scrollbar="bold", cards="outlined",
                    title_font="Impact", title_weight=400, title_size=22, window_outline="accent",
                    sidebar="clear", player_bar="clear"),
         look=dict(wallpaper_dim=24, panel_opacity=72, radius=6, font_family="Segoe UI", font_size=10,
                   accent_glow=False, window_shadow=True)),
]

README = """PACK DE THÈMES 4TAFY
====================

10 thèmes qui changent TOUT le look de 4tafy, pas seulement les couleurs :
forme des boutons, contours, menu de gauche, curseurs, polices des titres, fond d'écran…

  Néon Tokyo  · Terminal · Papier · Verre · Brutal
  Vaporwave   · Arcade   · Forêt  · Minimal · Lave

INSTALLER LE PACK
-----------------
1. Ouvre 4tafy → Personnaliser.
2. Section « Mes thèmes » → bouton « Charger un pack de thèmes… ».
3. Choisis CE dossier (« Pack de thèmes »).
4. Clique sur un thème pour l'appliquer. Pour revenir au look d'avant, clique sur un thème
   de la section « Thèmes » (macOS Sombre, 4tafy, Spotify Classic…).

Les thèmes sont copiés dans ton dossier 4tafy : tu peux ensuite déplacer ou supprimer ce dossier-ci.

FAIRE SON PROPRE THÈME
----------------------
Un thème = un fichier .json (+ son image de fond à côté). Ouvre-en un avec le Bloc-notes pour voir
comment c'est fait, change les couleurs / la forme, renomme-le, puis « Importer un thème… » dans 4tafy.
Ou règle le look que tu veux dans 4tafy puis « Exporter mon thème… ».

Réglages de forme possibles (section "style") :
  buttons        rounded | pill | square | sharp
  borders        soft | none | neon | bold
  nav            soft | accent | bar
  slider         default | thick | line
  scrollbar      default | thin | bold
  cards          flat | filled | outlined
  title_font     nom d'une police installée (ex. "Georgia")
  title_weight   100 à 900        title_size   taille des titres (+ pt)
  title_italic   true | false     density      compact | normal | comfy
  window_outline default | accent | none | bold
  sidebar        panel | clear | accent      player_bar   panel | clear | accent
"""


def main():
    app = QGuiApplication(sys.argv)  # noqa: F841
    OUT.mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(THEMES, 1):
        data = {"app": "4tafy", "format": 2, "name": t["name"], "description": t["description"], "order": i,
                "colors": t["colors"], "style": t["style"], **t["look"], "wallpaper_blur": 0}
        if t["wp"]:
            img = t["wp"](random.Random(i * 7919))
            img.save(str(OUT / f"{t['file']}.png"), "PNG")
            data["wallpaper"] = f"{t['file']}.png"
        else:
            data["wallpaper"] = ""
        (OUT / f"{t['file']}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  {t['name']:<12} {'+ fond' if t['wp'] else ''}")
    (OUT / "LISEZ-MOI.txt").write_text(README, encoding="utf-8")
    print("pack :", OUT)


if __name__ == "__main__":
    main()
