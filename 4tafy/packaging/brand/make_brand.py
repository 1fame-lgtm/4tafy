"""Fabrique tous les fichiers du logo officiel de 4tafy depuis fourtafy/graphics.py (une seule description des
formes) : SVG du site, PNG, .ico de Windows, icônes iPhone, icône AltStore, logo Discord.
© 4tafy, tous droits réservés (LICENCE-LOGO.md).

    python packaging/brand/make_brand.py [dossier du dépôt]
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]                      # code PC (fourtafy/)
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QColor  # noqa: E402

app = QGuiApplication(sys.argv)
from fourtafy import graphics as g  # noqa: E402

REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else None   # dépôt git (site, iPhone, AltStore)


def svg_icon():
    bars = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{w / 2:g}"/>' for x, y, w, h in g.ICON_BARS)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><title>4tafy</title>'
            f'<rect width="1024" height="1024" rx="{g.ICON_RADIUS}" fill="{g.BRAND_RED}"/>'
            f'<g fill="#fff">{bars}</g></svg>\n')


def svg_word(ink):
    W, H = g.WORD_SIZE
    bars = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{w / 2:g}"/>' for x, y, w, h in g.WORD_BARS)
    paths = []
    for letter in g.WORD_LETTERS:
        d = ""
        for c in letter:
            if c[0] in "ML":
                d += f"{c[0]}{c[1]:g} {c[2]:g}"
            elif c[0] == "A":
                d += f"A{c[1]:g} {c[1]:g} 0 0 {c[4]} {c[2]:g} {c[3]:g}"
            else:
                paths.append(f'<circle cx="{c[1]}" cy="{c[2]}" r="{c[3]}"/>')
        if d:
            paths.append(f'<path d="{d}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="64 63 1872 732"><title>4tafy</title>'
            f'<g fill="{g.BRAND_RED}">{bars}</g>'
            f'<g fill="none" stroke="{ink}" stroke-width="{g.WORD_STROKE}" stroke-linecap="round" '
            f'stroke-linejoin="round">{"".join(paths)}</g></svg>\n')


def png_icon(size, rounded=True):
    im = QImage(size, size, QImage.Format_ARGB32 if rounded else QImage.Format_RGB32)
    im.fill(QColor(0, 0, 0, 0) if rounded else QColor(g.BRAND_RED))
    p = QPainter(im)
    g.draw_brand_icon(p, size, rounded=rounded)
    p.end()
    return im


def png_word(height, ink):
    W, H = g.WORD_SIZE
    im = QImage(round(W * height / H), height, QImage.Format_ARGB32)
    im.fill(QColor(0, 0, 0, 0))
    p = QPainter(im)
    g.draw_wordmark(p, height, ink=ink)
    p.end()
    return im


out = HERE
(out / "icone.svg").write_text(svg_icon(), encoding="utf-8")
(out / "logo.svg").write_text(svg_word(g.BRAND_INK), encoding="utf-8")
(out / "logo-clair.svg").write_text(svg_word("#ffffff"), encoding="utf-8")
png_icon(1024).save(str(out / "icone-1024.png"))
png_word(400, g.BRAND_INK).save(str(out / "logo-400.png"))
png_word(400, "#ffffff").save(str(out / "logo-clair-400.png"))
png_icon(512).save(str(ROOT / "packaging" / "logo_discord.png"))
g.save_ico(g.app_icon(), str(ROOT / "packaging" / "4tafy.ico"))
print("logo : packaging/brand, logo_discord.png, 4tafy.ico")

if REPO:
    pub = REPO / "site" / "public"
    (pub / "logo.svg").write_text(svg_icon(), encoding="utf-8")            # favicon + petite icône
    (pub / "logo-4tafy.svg").write_text(svg_word(g.BRAND_INK), encoding="utf-8")
    (pub / "logo-4tafy-clair.svg").write_text(svg_word("#ffffff"), encoding="utf-8")
    png_icon(180, rounded=False).save(str(pub / "apple-touch-icon.png"))
    png_icon(512, rounded=False).save(str(REPO / "altstore" / "icon.png"))
    ios = REPO / "ios_app" / "ios" / "Runner" / "Assets.xcassets" / "AppIcon.appiconset"
    for f in ios.glob("Icon-App-*.png"):
        side = QImage(str(f)).width()
        png_icon(side, rounded=False).save(str(f))        # iPhone : carré plein, sans transparence
    print("dépôt : site, AltStore, icônes iPhone")
