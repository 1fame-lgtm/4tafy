"""Icônes vectorielles dessinées à la main + pochettes générées.

Aucune image externe : tout est dessiné avec QPainter, donc les icônes prennent
automatiquement les couleurs du thème.
"""
import math
import zlib
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF as QFontMetricsF_, QIcon, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QPolygonF)
from PySide6.QtWidgets import QGraphicsBlurEffect, QGraphicsPixmapItem, QGraphicsScene


# --------------------------------------------------------------------------- icônes
def _pen(c, w=2.0):
    return QPen(c, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def _poly(*pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


def _heart_path():
    path = QPainterPath()
    path.moveTo(12, 20.5)
    path.cubicTo(-1.5, 12, 4, 0.5, 12, 6.8)
    path.cubicTo(20, 0.5, 25.5, 12, 12, 20.5)
    return path


def _draw(name, p, c):
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(c))
    if name == "play":
        p.setPen(_pen(c, 1.5)); p.setBrush(c)
        p.drawPolygon(_poly((7.5, 4.5), (19.5, 12), (7.5, 19.5)))
    elif name == "pause":
        p.setPen(Qt.NoPen); p.setBrush(c)
        p.drawRoundedRect(QRectF(6, 4.5, 4.2, 15), 1.2, 1.2)
        p.drawRoundedRect(QRectF(13.8, 4.5, 4.2, 15), 1.2, 1.2)
    elif name == "next":
        p.setPen(_pen(c, 1.2)); p.setBrush(c)
        p.drawPolygon(_poly((5, 5), (15.5, 12), (5, 19)))
        p.drawRoundedRect(QRectF(16.5, 5, 2.6, 14), 1, 1)
    elif name == "prev":
        p.setPen(_pen(c, 1.2)); p.setBrush(c)
        p.drawPolygon(_poly((19, 5), (8.5, 12), (19, 19)))
        p.drawRoundedRect(QRectF(4.9, 5, 2.6, 14), 1, 1)
    elif name == "shuffle":
        a = QPainterPath(); a.moveTo(3, 7); a.lineTo(7, 7); a.cubicTo(13, 7, 11, 17, 17, 17); a.lineTo(20, 17)
        b = QPainterPath(); b.moveTo(3, 17); b.lineTo(7, 17); b.cubicTo(13, 17, 11, 7, 17, 7); b.lineTo(20, 7)
        p.drawPath(a); p.drawPath(b)
        p.drawPolyline(_poly((17, 4), (20, 7), (17, 10)))
        p.drawPolyline(_poly((17, 14), (20, 17), (17, 20)))
    elif name in ("repeat", "repeat_one"):
        path = QPainterPath()
        path.moveTo(17, 6.5); path.lineTo(7, 6.5); path.arcTo(QRectF(3, 6.5, 8, 9), 90, 90); path.lineTo(3, 12)
        path.moveTo(7, 17.5); path.lineTo(17, 17.5); path.arcTo(QRectF(13, 8.5, 8, 9), 270, 90); path.lineTo(21, 12)
        p.drawPath(path)
        p.drawPolyline(_poly((14.5, 3.5), (17.5, 6.5), (14.5, 9.5)))
        p.drawPolyline(_poly((9.5, 14.5), (6.5, 17.5), (9.5, 20.5)))
        if name == "repeat_one":
            f = QFont("Segoe UI", 7); f.setBold(True); p.setFont(f)
            p.drawText(QRectF(8, 7, 8, 10), Qt.AlignCenter, "1")
    elif name == "heart":
        p.drawPath(_heart_path())
    elif name == "heart_full":
        p.setBrush(c); p.drawPath(_heart_path())
    elif name in ("volume", "volume_low", "volume_mute"):
        p.setPen(_pen(c, 1.2)); p.setBrush(c)
        p.drawPolygon(_poly((3, 9), (7, 9), (12, 4.5), (12, 19.5), (7, 15), (3, 15)))
        p.setBrush(Qt.NoBrush); p.setPen(_pen(c))
        if name == "volume_mute":
            p.drawLine(QPointF(15.5, 9), QPointF(21, 15)); p.drawLine(QPointF(21, 9), QPointF(15.5, 15))
        else:
            p.drawArc(QRectF(10, 8, 7, 8), -60 * 16, 120 * 16)
            if name == "volume":
                p.drawArc(QRectF(9, 4.5, 12, 15), -60 * 16, 120 * 16)
    elif name == "queue":
        for y in (6, 11):
            p.drawLine(QPointF(3, y), QPointF(15, y))
        p.drawLine(QPointF(3, 16), QPointF(10, 16))
        p.setBrush(c); p.setPen(_pen(c, 1))
        p.drawPolygon(_poly((14, 13), (21, 17), (14, 21)))
    elif name == "home":
        p.drawPolyline(_poly((3.5, 11), (12, 3.5), (20.5, 11)))
        p.drawPolyline(_poly((6, 9), (6, 20), (18, 20), (18, 9)))
        p.drawPolyline(_poly((10, 20), (10, 14), (14, 14), (14, 20)))
    elif name == "search":
        p.drawEllipse(QRectF(3.5, 3.5, 12, 12)); p.setPen(_pen(c, 2.4))
        p.drawLine(QPointF(14, 14), QPointF(20.5, 20.5))
    elif name == "library":
        p.drawLine(QPointF(5, 4), QPointF(5, 20)); p.drawLine(QPointF(10, 4), QPointF(10, 20))
        p.drawLine(QPointF(14.5, 5), QPointF(19.5, 19.5))
    elif name == "plus":
        p.setPen(_pen(c, 2.2))
        p.drawLine(QPointF(12, 4), QPointF(12, 20)); p.drawLine(QPointF(4, 12), QPointF(20, 12))
    elif name == "download":
        p.drawLine(QPointF(12, 3), QPointF(12, 15))
        p.drawPolyline(_poly((7, 10.5), (12, 15.5), (17, 10.5)))
        p.drawPolyline(_poly((4, 15), (4, 20), (20, 20), (20, 15)))
    elif name == "brush":
        path = QPainterPath(); path.moveTo(20, 3.5); path.lineTo(10.5, 13); path.lineTo(12.5, 15); path.lineTo(21, 5); path.closeSubpath()
        p.setBrush(c); p.drawPath(path)
        tip = QPainterPath(); tip.moveTo(9.5, 14); tip.cubicTo(5, 13.5, 6, 19, 3, 20.5); tip.cubicTo(8, 21, 12, 19.5, 11.5, 16)
        p.drawPath(tip)
    elif name == "dots":
        p.setPen(Qt.NoPen); p.setBrush(c)
        for x in (5, 12, 19):
            p.drawEllipse(QPointF(x, 12), 2, 2)
    elif name == "note":
        p.setBrush(c)
        p.drawEllipse(QRectF(4.5, 15, 6, 5)); p.drawEllipse(QRectF(13.5, 13, 6, 5))
        p.setBrush(Qt.NoBrush)
        p.drawPolyline(_poly((10.5, 17.5), (10.5, 5), (19.5, 3), (19.5, 15.5)))
    elif name == "puzzle":
        path = QPainterPath()
        path.moveTo(4, 8); path.lineTo(9, 8)
        path.arcTo(QRectF(9, 4.5, 4, 4), 200, -220)
        path.lineTo(17, 8); path.lineTo(17, 12)
        path.arcTo(QRectF(17.5, 12, 4, 4), 110, -220)
        path.lineTo(17, 20); path.lineTo(4, 20); path.closeSubpath()
        p.drawPath(path)
    elif name == "sliders":
        for x, y in ((6, 15), (12, 8), (18, 13)):
            p.drawLine(QPointF(x, 4), QPointF(x, 20))
            p.setBrush(c)
            p.drawEllipse(QPointF(x, y), 2.4, 2.4)
    elif name == "chevron_left":
        p.setPen(_pen(c, 2.4))
        p.drawPolyline(_poly((15, 5), (8, 12), (15, 19)))
    elif name == "chevron_right":
        p.setPen(_pen(c, 2.4))
        p.drawPolyline(_poly((9, 5), (16, 12), (9, 19)))
    elif name == "close":
        p.drawLine(QPointF(6, 6), QPointF(18, 18)); p.drawLine(QPointF(18, 6), QPointF(6, 18))
    elif name == "folder":
        p.drawPolyline(_poly((3, 19), (3, 5), (9, 5), (11, 7.5), (21, 7.5), (21, 19), (3, 19)))
    elif name == "gear":
        p.setPen(_pen(c, 2.6))
        for k in range(8):  # 8 dents
            a = math.radians(k * 45)
            p.drawLine(QPointF(12 + 6.8 * math.cos(a), 12 + 6.8 * math.sin(a)),
                       QPointF(12 + 9.3 * math.cos(a), 12 + 9.3 * math.sin(a)))
        p.setPen(_pen(c, 2.0))
        p.drawEllipse(QPointF(12, 12), 6.4, 6.4)
        p.drawEllipse(QPointF(12, 12), 2.5, 2.5)
    elif name == "mic":
        p.drawRoundedRect(QRectF(9, 3, 6, 11), 3, 3)
        p.drawArc(QRectF(5.5, 4.5, 13, 12.5), 180 * 16, 180 * 16)
        p.drawLine(QPointF(12, 17), QPointF(12, 20.5))
        p.drawLine(QPointF(8.5, 20.5), QPointF(15.5, 20.5))
    elif name == "link":
        p.drawRoundedRect(QRectF(2.5, 8.5, 10, 7), 3.5, 3.5)
        p.drawRoundedRect(QRectF(11.5, 8.5, 10, 7), 3.5, 3.5)
    elif name == "sparkle":  # étoile à 4 branches + petite étoile (Nouveautés)
        p.setPen(_pen(c, 1.0)); p.setBrush(c)
        for cx, cy, r in ((10.5, 13.5, 8.2), (18.6, 5.4, 3.6)):
            k = r * 0.16
            path = QPainterPath(); path.moveTo(cx, cy - r)
            path.quadTo(cx + k, cy - k, cx + r, cy); path.quadTo(cx + k, cy + k, cx, cy + r)
            path.quadTo(cx - k, cy + k, cx - r, cy); path.quadTo(cx - k, cy - k, cx, cy - r)
            p.drawPath(path)
    elif name == "wand":  # baguette magique (Effets)
        p.setPen(_pen(c, 2.2))
        p.drawLine(QPointF(4, 20), QPointF(14.5, 9.5))
        p.setPen(_pen(c, 1.0)); p.setBrush(c)
        for cx, cy, r in ((17.5, 6, 3.6), (9.5, 4.5, 2.2), (20, 13, 2.0)):
            k = r * 0.18
            star = QPainterPath(); star.moveTo(cx, cy - r)
            star.quadTo(cx + k, cy - k, cx + r, cy); star.quadTo(cx + k, cy + k, cx, cy + r)
            star.quadTo(cx - k, cy + k, cx - r, cy); star.quadTo(cx - k, cy - k, cx, cy - r)
            p.drawPath(star)
    elif name == "eq":  # égaliseur : 3 curseurs horizontaux
        for y, x in ((6, 15), (12, 8), (18, 13)):
            p.drawLine(QPointF(3.5, y), QPointF(20.5, y))
            p.setBrush(c)
            p.drawEllipse(QPointF(x, y), 2.6, 2.6)
            p.setBrush(Qt.NoBrush)
    elif name == "stage":  # mode scène : les deux enceintes de la sono, posées sur la scène
        for x0 in (2.5, 13.5):
            p.setPen(_pen(c, 1.8)); p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(x0, 3, 8, 15.5), 1.8, 1.8)
            p.drawEllipse(QPointF(x0 + 4, 13.2), 2.4, 2.4)
            p.setPen(Qt.NoPen); p.setBrush(c)
            p.drawEllipse(QPointF(x0 + 4, 7.3), 1.3, 1.3)
        p.setPen(_pen(c, 1.8))
        p.drawLine(QPointF(2, 21.5), QPointF(22, 21.5))
    elif name == "phone":   # iPhone : contour arrondi + haut-parleur
        p.drawRoundedRect(QRectF(6.5, 2.5, 11, 19), 2.8, 2.8)
        p.drawLine(QPointF(10.6, 5.4), QPointF(13.4, 5.4))
    elif name == "mini":    # mini-lecteur : fenêtre + petite fenêtre en bas à droite (image dans l'image)
        p.drawRoundedRect(QRectF(2.5, 4.5, 19, 15), 2.6, 2.6)
        p.setPen(Qt.NoPen); p.setBrush(c)
        p.drawRoundedRect(QRectF(11.5, 11.5, 8, 6), 1.4, 1.4)
    elif name == "grid":     # vue en grille : 4 carrés arrondis
        for x, y in ((3.5, 3.5), (13, 3.5), (3.5, 13), (13, 13)):
            p.drawRoundedRect(QRectF(x, y, 7.5, 7.5), 1.8, 1.8)
    elif name == "list":     # vue en liste : 3 lignes avec puces
        for y in (6, 12, 18):
            p.drawLine(QPointF(8.5, y), QPointF(21, y))
        p.setPen(Qt.NoPen); p.setBrush(c)
        for y in (6, 12, 18):
            p.drawEllipse(QPointF(4, y), 1.4, 1.4)
    elif name == "sidebar":  # menu latéral : fenêtre avec une colonne à gauche
        p.drawRoundedRect(QRectF(2.5, 4.5, 19, 15), 2.6, 2.6)
        p.drawLine(QPointF(9, 4.5), QPointF(9, 19.5))
        p.setPen(_pen(c, 1.4))
        p.drawLine(QPointF(4.6, 8.5), QPointF(6.9, 8.5))
        p.drawLine(QPointF(4.6, 11.5), QPointF(6.9, 11.5))
    elif name == "cinema":   # mode cinéma : un bout de pellicule
        p.drawRoundedRect(QRectF(2.5, 4.5, 19, 15), 2.6, 2.6)
        p.drawLine(QPointF(7.2, 4.5), QPointF(7.2, 19.5))
        p.drawLine(QPointF(16.8, 4.5), QPointF(16.8, 19.5))
        p.setPen(_pen(c, 1.4))
        for y in (9.5, 14.5):
            p.drawLine(QPointF(2.5, y), QPointF(7.2, y))
            p.drawLine(QPointF(16.8, y), QPointF(21.5, y))
    elif name == "expand":  # agrandir : deux flèches vers les coins
        p.drawPolyline(_poly((14, 4), (20, 4), (20, 10)))
        p.drawLine(QPointF(20, 4), QPointF(13.5, 10.5))
        p.drawPolyline(_poly((10, 20), (4, 20), (4, 14)))
        p.drawLine(QPointF(4, 20), QPointF(10.5, 13.5))
    elif name == "history":  # souvenirs : horloge entourée d'une flèche qui revient en arrière
        path = QPainterPath(); path.arcMoveTo(QRectF(3.5, 3.5, 17, 17), 160); path.arcTo(QRectF(3.5, 3.5, 17, 17), 160, -320)
        p.drawPath(path)
        p.drawPolyline(_poly((2.6, 6.8), (4.1, 10.6), (7.9, 9.3)))
        p.drawPolyline(_poly((12, 7.5), (12, 12), (15, 14)))
    elif name == "person":
        p.drawEllipse(QPointF(12, 8.3), 4, 4)
        path = QPainterPath(); path.moveTo(4.5, 20.5)
        path.cubicTo(5, 15.2, 8.4, 13.9, 12, 13.9); path.cubicTo(15.6, 13.9, 19, 15.2, 19.5, 20.5)
        p.drawPath(path)
    elif name == "help":                       # rond + point d'interrogation (Besoin d'aide ?)
        p.drawEllipse(QPointF(12, 12), 8.6, 8.6)
        path = QPainterPath(); path.moveTo(9.4, 9.6)
        path.cubicTo(9.6, 7.9, 10.7, 7.1, 12.1, 7.1); path.cubicTo(13.7, 7.1, 14.8, 8.1, 14.8, 9.5)
        path.cubicTo(14.8, 11.4, 12.2, 11.6, 12.2, 13.6)
        p.drawPath(path)
        p.setPen(Qt.NoPen); p.setBrush(c)
        p.drawEllipse(QPointF(12.2, 16.6), 1.15, 1.15)

    elif name in ("up", "down"):               # flèche (monter / descendre dans la playlist)
        if name == "down":
            p.translate(0, 24); p.scale(1, -1)
        p.drawLine(QPointF(12, 19), QPointF(12, 5.5))
        p.drawPolyline(_poly((6.5, 11), (12, 5.5), (17.5, 11)))
    elif name == "trash":
        p.drawLine(QPointF(4.5, 7), QPointF(19.5, 7))
        p.drawPolyline(_poly((9.5, 7), (10, 4.5), (14, 4.5), (14.5, 7)))
        p.drawPolyline(_poly((6.5, 7), (7.4, 19.5), (16.6, 19.5), (17.5, 7)))
        p.drawLine(QPointF(10.2, 10.5), QPointF(10.2, 16.2)); p.drawLine(QPointF(13.8, 10.5), QPointF(13.8, 16.2))
    elif name == "edit":                       # crayon
        p.drawPolygon(_poly((5, 19), (5.6, 15.4), (15.6, 5.4), (18.6, 8.4), (8.6, 18.4)))
        p.drawLine(QPointF(13.6, 7.4), QPointF(16.6, 10.4))
    elif name == "check":
        p.setPen(_pen(c, 2.4))
        p.drawPolyline(_poly((5, 12.8), (10, 17.6), (19.2, 7)))
    elif name == "moon":
        a = QPainterPath(); a.addEllipse(QPointF(11.4, 12.6), 8, 8)
        b = QPainterPath(); b.addEllipse(QPointF(15.8, 8.8), 7, 7)
        p.setPen(Qt.NoPen); p.setBrush(c)
        p.drawPath(a.subtracted(b))
    elif name == "sun":
        p.setBrush(c)
        p.drawEllipse(QPointF(12, 12), 3.8, 3.8)
        for k in range(8):
            x, y = math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)
            p.drawLine(QPointF(12 + 7 * x, 12 + 7 * y), QPointF(12 + 9.2 * x, 12 + 9.2 * y))
    elif name == "flame":
        path = QPainterPath(); path.moveTo(12.6, 2.6)
        path.cubicTo(13.6, 7, 18.8, 9.2, 18.8, 14.6); path.cubicTo(18.8, 18.7, 15.7, 21.4, 12, 21.4)
        path.cubicTo(8.2, 21.4, 5.2, 18.7, 5.2, 14.8); path.cubicTo(5.2, 12.2, 6.5, 10.2, 7.9, 8.8)
        path.cubicTo(8.3, 10.6, 9.1, 11.6, 10.2, 12); path.cubicTo(9.6, 8.2, 10.4, 5, 12.6, 2.6)
        p.setPen(Qt.NoPen); p.setBrush(c)
        p.drawPath(path)
    elif name == "star":
        p.setPen(_pen(c, 1.4)); p.setBrush(c)
        p.drawPolygon(QPolygonF([QPointF(12 + r * math.sin(k * math.pi / 5), 12.6 - r * math.cos(k * math.pi / 5))
                                 for k in range(10) for r in ((9 if k % 2 == 0 else 3.9),)]))
    elif name == "trophy":
        path = QPainterPath(); path.moveTo(7, 4); path.lineTo(17, 4); path.lineTo(17, 9)
        path.cubicTo(17, 12.4, 14.8, 14.4, 12, 14.4); path.cubicTo(9.2, 14.4, 7, 12.4, 7, 9); path.closeSubpath()
        p.drawPath(path)
        p.drawArc(QRectF(3.4, 5.4, 7, 6), 100 * 16, 130 * 16)
        p.drawArc(QRectF(13.6, 5.4, 7, 6), 80 * 16, -130 * 16)
        p.drawLine(QPointF(12, 14.4), QPointF(12, 19.6))
        p.drawLine(QPointF(8, 19.8), QPointF(16, 19.8))
    elif name == "quiz":                       # blind test : note de musique dans un rond
        p.drawEllipse(QPointF(12, 12), 9.2, 9.2)
        p.setPen(_pen(c, 1.8))
        p.drawPolyline(_poly((11, 15.2), (11, 7.8), (15, 6.8), (15, 9)))
        p.setPen(Qt.NoPen); p.setBrush(c)
        p.drawEllipse(QPointF(9.4, 15.3), 1.9, 1.6)
    elif name == "mix":                        # deux sons superposés
        p.drawEllipse(QPointF(9, 12), 5.6, 5.6)
        p.drawEllipse(QPointF(15, 12), 5.6, 5.6)


def icon(name, color="#ffffff", size=48):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 24.0, size / 24.0)
    _draw(name, p, QColor(color))
    p.end()
    return QIcon(pm)


def _squircle(rect, n=5.0, steps=160):
    """Forme « squircle » des icônes macOS (super-ellipse)."""
    path = QPainterPath()
    cx, cy = rect.center().x(), rect.center().y()
    a, b = rect.width() / 2, rect.height() / 2
    for i in range(steps + 1):
        t = 2 * math.pi * i / steps
        c, s_ = math.cos(t), math.sin(t)
        x = cx + a * math.copysign(abs(c) ** (2 / n), c)
        y = cy + b * math.copysign(abs(s_) ** (2 / n), s_)
        path.moveTo(x, y) if i == 0 else path.lineTo(x, y)
    path.closeSubpath()
    return path


def _shift(color, hue_delta, light=100):
    h, s_, v, a = color.getHsv()
    c = QColor.fromHsv((max(h, 0) + hue_delta) % 360, s_, v, a)
    return c.lighter(light) if light >= 100 else c.darker(int(10000 / light))


_icon_cache = {}


# --------------------------------------------------------------------------- logo officiel de 4tafy
# © 4tafy, tous droits réservés (voir LICENCE-LOGO.md). Une seule description des formes, reprise partout :
# icône de l'appli, .ico, icônes iPhone, logo du site (packaging/brand/make_brand.py).
BRAND_RED = "#fa2d48"
BRAND_INK = "#1c1c1e"
# icône (carré de 1024) : 5 barres arrondies blanches (x, y, largeur, hauteur) sur fond rouge à coins arrondis
ICON_BARS = ((180, 550, 110, 174), (313, 409, 110, 315), (446, 268, 110, 456), (579, 131, 110, 760),
             (712, 550, 110, 174))
ICON_RADIUS = 230
# logo en long (2000 × 859) : les barres rouges forment le « 4 », puis « tafy » en traits ronds de 74
WORD_SIZE = (2000, 859)
WORD_BARS = ((69, 382, 82, 131), (169, 277, 82, 236), (269, 171, 82, 342), (369, 68, 82, 570), (469, 382, 82, 131))
WORD_STROKE = 74
# chaque lettre : liste de commandes ("M", x, y) / ("L", x, y) / ("A", rayon, x, y, sens) [sens 1 = horaire]
WORD_LETTERS = (
    (("M", 719, 165), ("L", 719, 521), ("A", 81, 800, 602, 0), ("L", 822, 602)),          # t
    (("M", 656, 307), ("L", 822, 307)),
    (("C", 1073, 453, 148),),                                                            # a
    (("M", 1221, 307), ("L", 1221, 601)),
    (("M", 1409, 601), ("L", 1409, 185), ("A", 80, 1489, 105, 1), ("L", 1495, 105)),       # f
    (("M", 1340, 307), ("L", 1495, 307)),
    (("M", 1597, 307), ("L", 1597, 453), ("A", 148.5, 1894, 453, 0)),                    # y
    (("M", 1894, 307), ("L", 1894, 628), ("A", 125, 1769, 753, 1), ("L", 1672, 753)),
)


def _arc_to(path, r, x, y, sweep):
    """Ajoute un arc de cercle (le plus court) jusqu'à (x, y), comme la commande « A » du SVG."""
    import math
    x0, y0 = path.currentPosition().x(), path.currentPosition().y()
    dx, dy = x - x0, y - y0
    d = math.hypot(dx, dy)
    h = math.sqrt(max(0.0, r * r - (d / 2) ** 2))
    mx, my = (x0 + x) / 2, (y0 + y) / 2
    sgn = 1 if sweep else -1          # centre à droite (horaire) ou à gauche du trajet
    cx, cy = mx - sgn * h * dy / d, my + sgn * h * dx / d
    a0 = math.degrees(math.atan2(-(y0 - cy), x0 - cx))
    a1 = math.degrees(math.atan2(-(y - cy), x - cx))
    ccw = (a1 - a0) % 360                     # Qt : angle positif = sens inverse des aiguilles à l'écran
    span = ccw - 360 if sweep and ccw > 0 else ccw
    path.arcTo(QRectF(cx - r, cy - r, 2 * r, 2 * r), a0, span)


def wordmark_paths():
    """Les traits de « tafy » (QPainterPath, à dessiner avec un stylo de WORD_STROKE, bouts ronds)."""
    out = []
    for letter in WORD_LETTERS:
        path = QPainterPath()
        for cmd in letter:
            if cmd[0] == "M":
                path.moveTo(cmd[1], cmd[2])
            elif cmd[0] == "L":
                path.lineTo(cmd[1], cmd[2])
            elif cmd[0] == "A":
                _arc_to(path, *cmd[1:])
            else:
                path.addEllipse(QPointF(cmd[1], cmd[2]), cmd[3], cmd[3])
        out.append(path)
    return out


def draw_brand_icon(p, size, bg=BRAND_RED, rounded=True):
    """Dessine l'icône officielle dans un carré size × size (rounded=False : carré plein, pour l'iPhone)."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 1024, size / 1024)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(bg))
    if rounded:
        p.drawRoundedRect(QRectF(0, 0, 1024, 1024), ICON_RADIUS, ICON_RADIUS)
    else:
        p.drawRect(QRectF(0, 0, 1024, 1024))
    p.setBrush(QColor("#ffffff"))
    for x, y, w, h in ICON_BARS:
        p.drawRoundedRect(QRectF(x, y, w, h), w / 2, w / 2)
    p.restore()


def draw_wordmark(p, height, ink=BRAND_INK, red=BRAND_RED):
    """Dessine le logo en long (« 4tafy ») à la hauteur voulue, coin haut gauche en (0, 0)."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    k = height / WORD_SIZE[1]
    p.scale(k, k)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(red))
    for x, y, w, h in WORD_BARS:
        p.drawRoundedRect(QRectF(x, y, w, h), w / 2, w / 2)
    pen = QPen(QColor(ink), WORD_STROKE)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    for path in wordmark_paths():
        p.drawPath(path)
    p.restore()


def wordmark_pixmap(height, ink=BRAND_INK, red=BRAND_RED, dpr=1.0):
    """Logo en long, recadré au plus près des formes (barres x 69..1931, y 68..790 sur 2000 × 859)."""
    k = height / 722
    w = round(1862 * k)
    pm = QPixmap(round(w * dpr), round(height * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.translate(-69 * k, -68 * k)
    g_h = WORD_SIZE[1] * k
    draw_wordmark(p, g_h, ink=ink, red=red)
    p.end()
    return pm


def app_icon(accent=BRAND_RED):
    """Icône de 4tafy (logo officiel). Le fond prend la couleur d'accent du thème ; par défaut le rouge 4tafy."""
    if accent in _icon_cache:
        return _icon_cache[accent]
    ic = QIcon()
    for S in (16, 24, 32, 48, 64, 128, 256, 512):
        pm = QPixmap(S, S)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        draw_brand_icon(p, S, accent)
        p.end()
        ic.addPixmap(pm)
    _icon_cache[accent] = ic
    return ic


def custom_app_icon(path, rounded=True):
    """Icône perso à partir de n'importe quelle image : recadrage carré, lissage, arrondi optionnel."""
    p = Path(path)
    if not path or not p.exists():
        return None
    key = (str(p), rounded, p.stat().st_mtime)
    if key in _icon_cache:
        return _icon_cache[key]
    sq = load_square(str(p), 512)
    if sq is None:
        return None
    if rounded:
        out = QPixmap(512, 512)
        out.fill(Qt.transparent)
        painter = QPainter(out)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        body = QRectF(512 * 0.06, 512 * 0.06, 512 * 0.88, 512 * 0.88)
        painter.setClipPath(_squircle(body))
        painter.drawPixmap(body.toRect(), sq)
        painter.setClipping(False)
        painter.setPen(QPen(QColor(255, 255, 255, 40), 3))
        painter.drawPath(_squircle(body.adjusted(1.5, 1.5, -1.5, -1.5)))
        painter.end()
        sq = out
    ic = QIcon(sq)
    _icon_cache[key] = ic
    return ic


def save_ico(icon, dest):
    """Enregistre une icône au format .ico (pour les raccourcis Windows)."""
    img = icon.pixmap(256, 256).toImage()
    return img.save(str(dest), "ICO")


# --------------------------------------------------------------------------- pochettes
_cover_cache = {}


def _seed_colors(seed):
    h = zlib.crc32(seed.encode("utf-8")) & 0xFFFFFFFF
    hue = h % 360
    hue2 = (hue + 40 + (h >> 9) % 80) % 360
    return QColor.fromHsv(hue, 170, 210), QColor.fromHsv(hue2, 200, 90)


def generated_cover(seed, size, kind="note"):
    if kind == "liked":
        c1, c2 = QColor("#4f46e5"), QColor("#c4b5fd")
    else:
        c1, c2 = _seed_colors(seed or "4tafy")
    pm = QPixmap(size, size)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0, c1); g.setColorAt(1, c2)
    p.fillRect(0, 0, size, size, QBrush(g))
    s = size * 0.42
    p.translate((size - s) / 2, (size - s) / 2)
    p.scale(s / 24, s / 24)
    _draw("heart_full" if kind == "liked" else "note", p, QColor(255, 255, 255, 220))
    p.end()
    return pm


def _rounded(pm, radius):
    if radius <= 0:
        return pm
    out = QPixmap(pm.size())
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, pm.width(), pm.height()), radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, pm)
    p.end()
    return out


def load_square(path, size):
    """Charge une image et la recadre au centre en carré."""
    if not path or not Path(path).exists():
        return None
    img = QImage(str(path))
    if img.isNull():
        return None
    side = min(img.width(), img.height())
    img = img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)
    return QPixmap.fromImage(img.scaled(size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))


def square_from_bytes(data, size, radius=6):
    """Image téléchargée (pochette en ligne) → carré arrondi, ou None si illisible."""
    img = QImage.fromData(data)
    if img.isNull():
        return None
    side = min(img.width(), img.height())
    img = img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)
    return _rounded(QPixmap.fromImage(img.scaled(size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)), radius)


def cover(path, size, radius=6, seed="", kind="note"):
    key = (path or "", size, radius, seed, kind)
    pm = _cover_cache.get(key)
    if pm is None:
        pm = load_square(path, size) or generated_cover(seed, size, kind)
        pm = _rounded(pm, radius)
        if len(_cover_cache) > 2500:
            _cover_cache.clear()
        _cover_cache[key] = pm
    return pm


def forget_cover(path):
    for k in [k for k in _cover_cache if k[0] == path]:
        _cover_cache.pop(k, None)


def track_cover(track, size, radius=6):
    if not track:
        return cover("", size, radius, "4tafy")
    return cover(track.get("cover", ""), size, radius, track.get("title", "") + track.get("artist", ""))


# --------------------------------------------------------------------------- pochettes des mixes
def mix_cover(size, radius, hue, track=None, num=None, icon_name=None, label=""):
    """Daily Mix : pochette d'un son de l'artiste de départ, fondu coloré en bas, « DAILY MIX » + gros numéro.
    Autres mixes : dégradé de couleur, grande icône et nom du mix."""
    key = ("mix", size, radius, hue, (track or {}).get("cover", ""), num, icon_name, label)
    pm = _cover_cache.get(key)
    if pm is not None:
        return pm
    pm = QPixmap(size, size)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    pad = size * 0.085
    if num is not None:
        base = load_square((track or {}).get("cover", ""), size) or generated_cover(
            (track or {}).get("title", "") + (track or {}).get("artist", ""), size)
        p.drawPixmap(0, 0, base)
        g = QLinearGradient(0, size * 0.30, 0, size)
        g.setColorAt(0, QColor.fromHsv(hue, 200, 110, 0))
        g.setColorAt(0.55, QColor.fromHsv(hue, 200, 105, 170))
        g.setColorAt(1, QColor.fromHsv(hue, 210, 95, 245))
        p.fillRect(0, 0, size, size, QBrush(g))
        p.fillRect(QRectF(0, 0, size, size * 0.035), QColor.fromHsv(hue, 170, 235))   # liseré de la couleur du mix
        big = QFont("Segoe UI"); big.setPixelSize(max(10, int(size * 0.30))); big.setWeight(QFont.Black)
        small = QFont("Segoe UI"); small.setPixelSize(max(7, int(size * 0.075))); small.setBold(True)
        small.setLetterSpacing(QFont.AbsoluteSpacing, size * 0.006)
        fb = QFontMetricsF_(big)
        base_y = size - pad
        p.setPen(QColor(255, 255, 255))
        p.setFont(big)
        p.drawText(QPointF(pad - fb.leftBearing(str(num)[0]), base_y - fb.descent() * 0.35), str(num))
        p.setFont(small)
        p.setPen(QColor(255, 255, 255, 225))
        p.drawText(QPointF(pad, base_y - fb.ascent() * 0.78 - size * 0.03), "DAILY MIX")
    else:
        g = QLinearGradient(0, 0, size, size)
        g.setColorAt(0, QColor.fromHsv(hue % 360, 165, 225))
        g.setColorAt(1, QColor.fromHsv((hue + 38) % 360, 205, 92))
        p.fillRect(0, 0, size, size, QBrush(g))
        s = size * 0.34
        p.save()
        p.translate(pad, pad)
        p.scale(s / 24, s / 24)
        _draw(icon_name or "note", p, QColor(255, 255, 255, 235))
        p.restore()
        f = QFont("Segoe UI"); f.setPixelSize(max(8, int(size * 0.115))); f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255))
        fm = QFontMetricsF_(f)
        p.drawText(QPointF(pad, size - pad - fm.descent()), fm.elidedText(label, Qt.ElideRight, size - 2 * pad))
    p.end()
    pm = _rounded(pm, radius)
    _cover_cache[key] = pm
    return pm


# --------------------------------------------------------------------------- fond d'écran
def blurred(pm, radius):
    if radius <= 0 or pm.isNull():
        return pm
    scene = QGraphicsScene()
    item = QGraphicsPixmapItem(pm)
    eff = QGraphicsBlurEffect()
    eff.setBlurRadius(radius)
    eff.setBlurHints(QGraphicsBlurEffect.QualityHint)
    item.setGraphicsEffect(eff)
    scene.addItem(item)
    img = QImage(pm.size(), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    scene.render(p, QRectF(0, 0, pm.width(), pm.height()), QRectF(0, 0, pm.width(), pm.height()))
    p.end()
    return QPixmap.fromImage(img)


def equalizer_bars(p, rect, color, phase=0.0):
    """Petit égaliseur animé dessiné pour le titre en cours de lecture."""
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    w = 3
    gap = 2
    total = 3 * w + 2 * gap
    x0 = rect.center().x() - total / 2
    base = rect.center().y() + 7
    for i in range(3):
        h = 5 + 8 * abs(math.sin(phase + i * 1.3))
        p.drawRoundedRect(QRectF(x0 + i * (w + gap), base - h, w, h), 1, 1)
    p.restore()
