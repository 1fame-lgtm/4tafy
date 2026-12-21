"""Fabrique le « Pack de thèmes 2 » de 4tafy : 24 thèmes de plus, tous différents du premier pack
(couleurs, forme des boutons, contours, menu, polices des titres et fond d'écran dessiné ici même).

    python packaging/make_theme_pack_2.py ["dossier de sortie"]

Puis dans 4tafy : Personnaliser → Mes thèmes → « Charger un pack de thèmes… » → choisir ce dossier.
Uniquement des réglages connus de 4tafy 1.05 et des polices livrées avec Windows 10 / 11.
"""
import json
import math
import os
import random
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen,  # noqa: E402
                           QPolygonF)

from make_theme_pack import H, W, canvas, col, glow, vgrad, vignette  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "4tafy-themes-2"


# =========================================================================== outils (bruit, conversions)
def _upsample(g, w, h):
    gy, gx = g.shape
    xs, ys = np.linspace(0, gx - 1, w), np.linspace(0, gy - 1, h)
    x0, y0 = np.floor(xs).astype(int), np.floor(ys).astype(int)
    x1, y1 = np.minimum(x0 + 1, gx - 1), np.minimum(y0 + 1, gy - 1)
    fx, fy = xs - x0, ys - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b, c, d = g[np.ix_(y0, x0)], g[np.ix_(y0, x1)], g[np.ix_(y1, x0)], g[np.ix_(y1, x1)]
    top = a + (b - a) * fx[None, :]
    return top + (c + (d - c) * fx[None, :] - top) * fy[:, None]


def fbm(rnd, octaves=5, base=3, w=W, h=H):
    """Bruit fractal doux, valeurs ~0..1."""
    rs = np.random.default_rng(rnd.randint(0, 2 ** 31))
    out = np.zeros((h, w), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        gx = base * 2 ** o + 1
        gy = max(2, int(gx * h / w) + 1)
        out += amp * _upsample(rs.random((gy, gx)).astype(np.float32), w, h)
        total += amp
        amp *= 0.5
    return out / total


def to_qimage(rgb):
    arr = np.ascontiguousarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
    h, w, _ = arr.shape
    return QImage(arr.tobytes(), w, h, 3 * w, QImage.Format_RGB888).convertToFormat(QImage.Format_RGB32)


def hexf(c):
    q = QColor(c)
    return np.array([q.redF(), q.greenF(), q.blueF()], np.float32)


def stars(p, rnd, n, top=1.0, big=0, color="#ffffff"):
    for _ in range(n):
        p.fillRect(QRectF(rnd.random() * W, rnd.random() * H * top, 1.6, 1.6), col(color, rnd.randint(40, 210)))
    for _ in range(big):
        x, y = rnd.random() * W, rnd.random() * H * top
        glow(p, x, y, rnd.uniform(8, 18), color, 200)


def stroke(p, path, color, layers):
    """Trait lumineux : plusieurs passes (largeur, opacité) de la plus large à la plus fine."""
    p.setBrush(Qt.NoBrush)
    for width, a in layers:
        p.setPen(QPen(col(color, a), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)


def speckle(p, rnd, n, color, amax=20):
    for _ in range(n):
        p.fillRect(QRectF(rnd.random() * W, rnd.random() * H, 1.3, 1.3), col(color, rnd.randint(4, amax)))


# =========================================================================== fonds d'écran
def wp_aurora(rnd):
    img, p = canvas("#020617")
    vgrad(p, [(0, "#020617"), (0.55, "#0b1a33"), (1, "#14284a")])
    stars(p, rnd, 500, top=0.7, big=6)
    for colr, y0, amp in (("#34f5c5", 0.16, 70), ("#22d3ee", 0.24, 55), ("#a78bfa", 0.12, 45)):
        f1, f2, ph = rnd.uniform(0.002, 0.004), rnd.uniform(0.006, 0.011), rnd.uniform(0, 6)
        for x in range(0, W, 3):
            top = H * y0 + math.sin(x * f1 + ph) * amp + math.sin(x * f2) * amp * 0.4
            hgt = 230 + math.sin(x * f2 * 0.7 + ph) * 120
            g = QLinearGradient(0, top, 0, top + hgt)
            g.setColorAt(0, col(colr, 0))
            g.setColorAt(0.75, col(colr, 70))
            g.setColorAt(1, col(colr, 0))
            p.fillRect(QRectF(x, top, 3, hgt), g)
    for colr, base, rough in (("#07111f", 0.74, 90), ("#030712", 0.84, 60)):
        poly = [QPointF(0, H)]
        x, y = 0.0, H * base
        while x <= W + 40:
            poly.append(QPointF(x, y))
            x += rnd.uniform(40, 120)
            y = min(H * 0.97, max(H * (base - 0.14), y + rnd.uniform(-rough, rough)))
        poly.append(QPointF(W, H))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(colr))
        p.drawPolygon(QPolygonF(poly))
    vignette(p, 150)
    p.end()
    return img


def wp_galaxy(rnd):
    img, p = canvas("#05030f")
    for _ in range(60):  # nébuleuse le long d'une bande diagonale
        t = rnd.random()
        x = W * (0.1 + 0.8 * t) + rnd.uniform(-160, 160)
        y = H * (0.85 - 0.7 * t) + rnd.uniform(-140, 140)
        glow(p, x, y, rnd.uniform(140, 420), rnd.choice(("#7c3aed", "#db2777", "#2563eb", "#9333ea")),
             rnd.randint(18, 55))
    stars(p, rnd, 1400, big=28, color="#f5f3ff")
    p.setPen(QPen(col("#ffffff", 120), 1))
    for _ in range(10):  # étoiles brillantes en croix
        x, y, L = rnd.random() * W, rnd.random() * H, rnd.uniform(8, 20)
        p.drawLine(QPointF(x - L, y), QPointF(x + L, y))
        p.drawLine(QPointF(x, y - L), QPointF(x, y + L))
    vignette(p, 160)
    p.end()
    return img


def wp_abyss(rnd):
    img, p = canvas("#020c17")
    vgrad(p, [(0, "#0e5a8a"), (0.45, "#082f4f"), (1, "#020a14")])
    p.setPen(Qt.NoPen)
    for _ in range(8):  # rayons de lumière venant de la surface
        x = rnd.uniform(0, W)
        w0, w1, tilt = rnd.uniform(30, 80), rnd.uniform(160, 320), rnd.uniform(-220, 220)
        g = QLinearGradient(0, 0, 0, H * 0.9)
        g.setColorAt(0, col("#bfe9ff", rnd.randint(30, 55)))
        g.setColorAt(1, col("#bfe9ff", 0))
        p.setBrush(g)
        p.drawPolygon(QPolygonF([QPointF(x - w0, 0), QPointF(x + w0, 0), QPointF(x + tilt + w1, H * 0.9),
                                 QPointF(x + tilt - w1, H * 0.9)]))
    p.setBrush(Qt.NoBrush)
    for k in range(6):  # reflets ondulés en surface
        path = QPainterPath(QPointF(0, 30 + k * 18))
        for x in range(0, W + 40, 40):
            path.lineTo(QPointF(x, 30 + k * 18 + math.sin(x * 0.01 + k) * 8))
        p.setPen(QPen(col("#d6f3ff", 25), 2))
        p.drawPath(path)
    for _ in range(320):
        p.fillRect(QRectF(rnd.random() * W, rnd.random() * H, 2, 2), col("#cfefff", rnd.randint(20, 90)))
    for _ in range(45):  # bulles
        x, y, r = rnd.random() * W, rnd.random() * H, rnd.uniform(3, 14)
        p.setPen(QPen(col("#d6f3ff", 70), 1.2))
        p.drawEllipse(QPointF(x, y), r, r)
        p.fillRect(QRectF(x - r * 0.4, y - r * 0.5, r * 0.3, r * 0.3), col("#ffffff", 90))
    vignette(p, 170)
    p.end()
    return img


def wp_beach(rnd):
    img, p = canvas("#120a1f")
    hz = H * 0.62
    vgrad(p, [(0, "#2b1055"), (0.4, "#7b2f8f"), (0.75, "#ff6a88"), (1, "#ffb88c")], QRectF(0, 0, W, hz))
    sun_x, r = W * 0.62, H * 0.13
    glow(p, sun_x, hz, r * 4, "#ff9a5c", 120)
    sun = QPainterPath()
    sun.addEllipse(QPointF(sun_x, hz), r, r)
    clip = QPainterPath()
    clip.addRect(QRectF(0, 0, W, hz))
    p.save()
    p.setClipPath(sun.intersected(clip))
    vgrad(p, [(0, "#fff3b0"), (1, "#ff9a5c")], QRectF(sun_x - r, hz - r, 2 * r, 2 * r))
    p.restore()
    vgrad(p, [(0, "#4a2150"), (0.3, "#2a1236"), (1, "#0d0716")], QRectF(0, hz, W, H - hz))
    for k in range(70):  # reflet du soleil sur l'eau
        y = hz + 6 + k * (H - hz) / 70
        half = r * (1.1 - k / 90) * rnd.uniform(0.5, 1.2)
        p.fillRect(QRectF(sun_x - half, y, 2 * half, rnd.uniform(1.5, 3.5)), col("#ffc38a", max(0, 170 - k * 2)))
    p.setPen(QPen(col("#ffffff", 18), 1))
    for _ in range(140):
        x, y = rnd.random() * W, hz + rnd.random() * (H - hz)
        p.drawLine(QPointF(x, y), QPointF(x + rnd.uniform(20, 70), y))
    vignette(p, 140)
    p.end()
    return img


def wp_cyber(rnd):
    img, p = canvas("#06030f")
    vgrad(p, [(0, "#05020c"), (0.6, "#1a0b2e"), (1, "#3a0f45")])
    glow(p, W * 0.5, H * 1.05, W * 0.55, "#ff2bd6", 110)
    for layer, (colr, hmin, hmax, lit) in enumerate((("#170c2c", 0.25, 0.6, 0.0), ("#0d071c", 0.35, 0.7, 0.12),
                                                     ("#05030b", 0.45, 0.85, 0.22))):
        x = -rnd.uniform(0, 60)
        while x < W:
            bw = rnd.uniform(60, 170)
            top = H * (1 - rnd.uniform(hmin, hmax))
            p.fillRect(QRectF(x, top, bw, H - top), QColor(colr))
            if lit:
                for wy in range(int(top) + 10, H - 10, 16):
                    for wx in range(int(x) + 8, int(x + bw) - 8, 12):
                        if rnd.random() < lit:
                            p.fillRect(QRectF(wx, wy, 5, 8),
                                       col(rnd.choice(("#ff2bd6", "#00e5ff", "#ffd166", "#a78bfa")),
                                           rnd.randint(110, 230)))
            x += bw + rnd.uniform(4, 22)
    p.setPen(QPen(col("#9be7ff", 40), 1))
    for _ in range(1100):  # pluie
        x, y, L = rnd.random() * W, rnd.random() * H, rnd.uniform(14, 34)
        p.drawLine(QPointF(x, y), QPointF(x - L * 0.25, y + L))
    g = QLinearGradient(0, H * 0.7, 0, H)
    g.setColorAt(0, col("#ff2bd6", 0))
    g.setColorAt(1, col("#2a0a3a", 170))
    p.fillRect(QRectF(0, 0, W, H), g)
    p.end()
    return img


def wp_topo(rnd):
    img, p = canvas("#f2ede4")
    speckle(p, rnd, 30000, "#7a6a55", 16)
    p.setBrush(Qt.NoBrush)
    for _ in range(7):
        cx, cy = rnd.uniform(-100, W + 100), rnd.uniform(-100, H + 100)
        harm = [(k, rnd.uniform(0.04, 0.16), rnd.uniform(0, 6)) for k in (2, 3, 5)]
        for lvl in range(16):
            rad = 26 + lvl * 30
            path = QPainterPath()
            for i in range(121):
                a = i / 120 * math.tau
                rr = rad * (1 + sum(amp * math.sin(k * a + ph) for k, amp, ph in harm))
                pt = QPointF(cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.8)
                path.moveTo(pt) if i == 0 else path.lineTo(pt)
            major = lvl % 5 == 4
            p.setPen(QPen(col("#a8957a", 170 if major else 110), 1.8 if major else 1.1))
            p.drawPath(path)
    p.end()
    return img


def wp_circuit(rnd):
    img, p = canvas("#04201c")
    vgrad(p, [(0, "#062a25"), (1, "#03140f")])
    step = 24
    gold = "#c9a227"
    for _ in range(170):
        x = rnd.randint(0, W // step) * step
        y = rnd.randint(0, H // step) * step
        path = QPainterPath(QPointF(x, y))
        d = rnd.choice(((1, 0), (0, 1), (-1, 0), (0, -1)))
        for _ in range(rnd.randint(8, 34)):
            if rnd.random() < 0.18:
                d = rnd.choice(((1, 1), (1, -1), (-1, 1), (-1, -1), (1, 0), (0, 1), (-1, 0), (0, -1)))
            x, y = x + d[0] * step, y + d[1] * step
            path.lineTo(QPointF(x, y))
        p.setPen(QPen(col(gold, rnd.randint(90, 170)), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(col("#e6c35c", 200))
        p.drawEllipse(QPointF(x, y), 4, 4)
    for _ in range(9):  # puces
        cw, ch = rnd.uniform(90, 200), rnd.uniform(60, 120)
        cx, cy = rnd.uniform(0, W - cw), rnd.uniform(0, H - ch)
        p.setPen(QPen(col(gold, 140), 1.5))
        for i in range(6, int(cw) - 6, 12):
            p.drawLine(QPointF(cx + i, cy - 8), QPointF(cx + i, cy))
            p.drawLine(QPointF(cx + i, cy + ch), QPointF(cx + i, cy + ch + 8))
        p.setBrush(QColor("#0a2e28"))
        p.drawRoundedRect(QRectF(cx, cy, cw, ch), 4, 4)
    vignette(p, 170)
    p.end()
    return img


def wp_marble(rnd):
    n = fbm(rnd, octaves=6, base=3)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    veins = np.abs(np.sin((xx * 0.0035 + yy * 0.0021 + n * 7.0) * math.pi)) ** 0.25
    gray = 0.95 - (1 - veins) * 0.28
    base = np.stack([gray * 0.99, gray * 0.975, gray * 0.955], axis=-1)
    n2 = fbm(rnd, octaves=5, base=2)
    gold = np.abs(np.sin((xx * 0.0022 - yy * 0.0031 + n2 * 9.0) * math.pi))
    mask = np.clip((0.035 - gold) / 0.035, 0, 1)[..., None]
    rgb = base * (1 - mask) + hexf("#c49a3a") * mask
    return to_qimage(rgb)


def wp_lowpoly(rnd):
    img, p = canvas("#160f2e")
    step = 120
    cols, rows = W // step + 2, H // step + 2
    pts = [[QPointF((i - 1) * step + rnd.uniform(-45, 45), (j - 1) * step + rnd.uniform(-45, 45))
            for i in range(cols + 1)] for j in range(rows + 1)]
    cols, rows = cols + 1, rows + 1
    stops = [hexf("#1e1446"), hexf("#7a2a8c"), hexf("#e0457b"), hexf("#ffa45c")]

    def colour(x, y):
        t = min(1.0, max(0.0, x / W * 0.65 + y / H * 0.35)) * (len(stops) - 1)
        i = min(len(stops) - 2, int(t))
        c = stops[i] + (stops[i + 1] - stops[i]) * (t - i)
        c = np.clip(c * rnd.uniform(0.9, 1.08), 0, 1)
        return QColor.fromRgbF(*c)

    for j in range(rows - 1):
        for i in range(cols - 1):
            a, b, c, d = pts[j][i], pts[j][i + 1], pts[j + 1][i], pts[j + 1][i + 1]
            for tri in ((a, b, c), (b, d, c)):
                cx = sum(q.x() for q in tri) / 3
                cy = sum(q.y() for q in tri) / 3
                colr = colour(cx, cy)
                p.setBrush(colr)
                p.setPen(QPen(colr.lighter(112), 1))
                p.drawPolygon(QPolygonF(list(tri)))
    vignette(p, 120)
    p.end()
    return img


def wp_neon_bar(rnd):
    img, p = canvas("#120a10")
    bh, bw = 42, 118
    for row in range(H // bh + 1):
        off = (row % 2) * bw / 2
        for k in range(-1, W // bw + 2):
            v = rnd.randint(-6, 6)
            p.fillRect(QRectF(k * bw + off + 3, row * bh + 3, bw - 6, bh - 6),
                       QColor(30 + v, 17 + v, 24 + v))
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0, QColor(0, 0, 0, 60))
    g.setColorAt(1, QColor(0, 0, 0, 160))
    p.fillRect(QRectF(0, 0, W, H), g)
    glow(p, W * 0.3, H * 0.42, 380, "#ff3d7f", 70)
    glow(p, W * 0.72, H * 0.66, 360, "#38bdf8", 60)
    ring = QPainterPath()
    ring.addEllipse(QPointF(W * 0.3, H * 0.42), 170, 170)
    stroke(p, ring, "#ff3d7f", ((30, 22), (16, 50), (8, 110), (3.5, 255)))
    stroke(p, ring, "#ffe1ec", ((1.2, 230),))
    wave = QPainterPath(QPointF(W * 0.52, H * 0.66))
    for i in range(1, 60):
        x = W * 0.52 + i * 8
        wave.lineTo(QPointF(x, H * 0.66 + math.sin(i * 0.45) * 46))
    stroke(p, wave, "#38bdf8", ((26, 22), (14, 50), (7, 110), (3, 255)))
    stroke(p, wave, "#e0f6ff", ((1.1, 230),))
    p.end()
    return img


def wp_dunes(rnd):
    img, p = canvas("#f7c58b")
    vgrad(p, [(0, "#fbe3b0"), (0.45, "#f7b98a"), (1, "#e48a5a")])
    glow(p, W * 0.7, H * 0.22, 420, "#fff2cf", 160)
    layers = 6
    for k in range(layers):
        base = H * (0.42 + k * 0.1)
        path = QPainterPath(QPointF(0, H))
        path.lineTo(QPointF(0, base))
        x = 0.0
        while x < W:
            nx = x + rnd.uniform(280, 520)
            path.cubicTo(QPointF(x + (nx - x) * 0.4, base - rnd.uniform(40, 120)),
                         QPointF(x + (nx - x) * 0.7, base + rnd.uniform(-30, 40)), QPointF(nx, base + rnd.uniform(-20, 30)))
            x = nx
        path.lineTo(QPointF(W, H))
        path.closeSubpath()
        light = QColor.fromHsvF(0.07, 0.45 + k * 0.06, 0.98 - k * 0.09)
        dark = QColor.fromHsvF(0.05, 0.6 + k * 0.05, 0.78 - k * 0.1)
        g = QLinearGradient(0, base - 80, 0, H)
        g.setColorAt(0, light)
        g.setColorAt(1, dark)
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawPath(path)
    speckle(p, rnd, 26000, "#6b3a1c", 22)
    p.end()
    return img


def wp_frost(rnd):
    img, p = canvas("#eaf4fb")
    vgrad(p, [(0, "#f5fafe"), (1, "#d5e8f5")])

    def branch(x, y, a, L, depth, alpha):
        if depth == 0 or L < 3:
            return
        nx, ny = x + math.cos(a) * L, y + math.sin(a) * L
        p.setPen(QPen(col("#8fbcd9", alpha), max(0.6, depth * 0.45), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x, y), QPointF(nx, ny))
        for side in (-1, 1):
            if rnd.random() < 0.8:
                branch(x + (nx - x) * 0.55, y + (ny - y) * 0.55, a + side * math.radians(60), L * 0.42, depth - 1,
                       alpha)
        branch(nx, ny, a + rnd.uniform(-0.2, 0.2), L * 0.75, depth - 1, alpha)

    for _ in range(46):  # givre qui part des bords
        edge = rnd.choice(("l", "r", "t", "b"))
        x = {"l": 0, "r": W}.get(edge, rnd.random() * W)
        y = {"t": 0, "b": H}.get(edge, rnd.random() * H)
        a = {"l": 0, "r": math.pi, "t": math.pi / 2, "b": -math.pi / 2}[edge] + rnd.uniform(-0.7, 0.7)
        branch(x, y, a, rnd.uniform(60, 140), 6, rnd.randint(90, 150))
    for _ in range(14):  # flocons
        x, y, L = rnd.random() * W, rnd.random() * H, rnd.uniform(14, 34)
        for k in range(6):
            branch(x, y, k * math.pi / 3, L, 3, 160)
    for _ in range(30):
        glow(p, rnd.random() * W, rnd.random() * H, rnd.uniform(60, 200), "#ffffff", 70)
    p.end()
    return img


def wp_seventies(rnd):
    img, p = canvas("#fbf1dc")
    sun = QPainterPath()
    sun.addEllipse(QPointF(W * 0.72, H * 0.42), 230, 230)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#f2b134"))
    p.drawPath(sun)
    colours = ["#7c4a1e", "#a8551c", "#c2410c", "#e07a1f", "#f2b134", "#f6d78b"]
    ph = rnd.uniform(0, 6)
    for k, colr in enumerate(colours):
        path = QPainterPath(QPointF(0, H))
        for x in range(0, W + 30, 30):
            y = H * 0.5 + k * 64 + math.sin(x * 0.0035 + ph) * 90 - x * 0.12
            path.lineTo(QPointF(x, y))
        path.lineTo(QPointF(W, H))
        path.closeSubpath()
        p.setBrush(QColor(colr))
        p.drawPath(path)
    speckle(p, rnd, 18000, "#5a3a1a", 14)
    p.end()
    return img


def wp_comic(rnd):
    img, p = canvas("#fff3b0")
    fx, fy = W * 0.15, H * 0.2
    p.setPen(Qt.NoPen)
    for k in range(64):  # rayons de vitesse
        a0 = k / 64 * math.tau
        a1 = a0 + math.tau / 128
        p.setBrush(QColor("#fffbe0") if k % 2 else QColor("#ffe98a"))
        far = 3000
        p.drawPolygon(QPolygonF([QPointF(fx, fy), QPointF(fx + math.cos(a0) * far, fy + math.sin(a0) * far),
                                 QPointF(fx + math.cos(a1) * far, fy + math.sin(a1) * far)]))
    step = 18
    for y in range(0, H + step, step):  # trame de points (plus gros vers le bas à droite)
        for x in range(0, W + step, step):
            t = max(0.0, (x / W) * 0.6 + (y / H) * 0.6 - 0.45)
            r = min(step * 0.48, t * step * 0.9)
            if r > 0.6:
                p.setBrush(col("#e11d48", 150))
                p.drawEllipse(QPointF(x + (y // step % 2) * step / 2, y), r, r)
    p.end()
    return img


def wp_blueprint(rnd):
    img, p = canvas("#0b3d91")
    vgrad(p, [(0, "#0d47a8"), (1, "#0a3478")])
    for step, a in ((20, 22), (100, 55)):
        p.setPen(QPen(col("#ffffff", a), 1))
        for x in range(0, W, step):
            p.drawLine(x, 0, x, H)
        for y in range(0, H, step):
            p.drawLine(0, y, W, y)
    pen = QPen(col("#eaf3ff", 150), 1.6)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    cx, cy = W * 0.68, H * 0.45
    for r in (220, 150, 60):
        p.drawEllipse(QPointF(cx, cy), r, r)
    p.drawLine(QPointF(cx - 280, cy), QPointF(cx + 280, cy))
    p.drawLine(QPointF(cx, cy - 280), QPointF(cx, cy + 280))
    for k in range(12):
        a = k * math.tau / 12
        p.drawLine(QPointF(cx + math.cos(a) * 150, cy + math.sin(a) * 150),
                   QPointF(cx + math.cos(a) * 220, cy + math.sin(a) * 220))
    rx, ry, rw, rh = W * 0.12, H * 0.55, 420, 240
    p.drawRect(QRectF(rx, ry, rw, rh))
    p.drawRect(QRectF(rx + 40, ry + 40, 160, 100))
    p.drawArc(QRectF(rx + 240, ry + 60, 140, 140), 0, 180 * 16)
    p.setPen(QPen(col("#eaf3ff", 110), 1.2, Qt.DashLine))
    p.drawLine(QPointF(rx, ry - 40), QPointF(rx + rw, ry - 40))
    for xx in (rx, rx + rw):
        p.drawLine(QPointF(xx, ry - 52), QPointF(xx, ry - 28))
    vignette(p, 140)
    p.end()
    return img


def wp_slate(rnd):
    n = fbm(rnd, octaves=6, base=4)
    base = hexf("#1f2e27")
    rgb = base[None, None, :] * (0.82 + n[..., None] * 0.38)
    img = to_qimage(rgb)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    for _ in range(26):  # traces de craie effacée
        glow(p, rnd.random() * W, rnd.random() * H, rnd.uniform(120, 340), "#e8efe9", rnd.randint(8, 22))
    chalk = "#f1f5ef"
    path = QPainterPath(QPointF(W * 0.55, H * 0.7))   # onde sonore à la craie
    for i in range(1, 90):
        x = W * 0.55 + i * 8
        path.lineTo(QPointF(x + rnd.uniform(-1, 1), H * 0.7 + math.sin(i * 0.5) * (60 - i * 0.5) + rnd.uniform(-2, 2)))
    stroke(p, path, chalk, ((5, 40), (2.5, 140)))
    circ = QPainterPath()
    circ.addEllipse(QPointF(W * 0.22, H * 0.3), 110, 96)
    stroke(p, circ, chalk, ((5, 30), (2.4, 120)))
    arrow = QPainterPath(QPointF(W * 0.3, H * 0.42))
    arrow.quadTo(QPointF(W * 0.42, H * 0.62), QPointF(W * 0.53, H * 0.66))
    arrow.moveTo(QPointF(W * 0.53, H * 0.66))
    arrow.lineTo(QPointF(W * 0.515, H * 0.63))
    arrow.moveTo(QPointF(W * 0.53, H * 0.66))
    arrow.lineTo(QPointF(W * 0.508, H * 0.675))
    stroke(p, arrow, chalk, ((4, 30), (2.2, 120)))
    speckle(p, rnd, 20000, "#ffffff", 18)
    p.end()
    return img


def wp_ink(rnd):
    img, p = canvas("#f5f1e8")
    speckle(p, rnd, 40000, "#8a7a5c", 14)
    p.setPen(Qt.NoPen)
    for _ in range(3):  # coups de pinceau
        x0, y0 = rnd.uniform(-100, W * 0.5), rnd.uniform(H * 0.15, H * 0.85)
        x1, y1 = x0 + rnd.uniform(700, 1300), y0 + rnd.uniform(-260, 260)
        cxa, cya = rnd.uniform(x0, x1), rnd.uniform(0, H)
        width = rnd.uniform(30, 70)
        for i in range(700):
            t = i / 700
            x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cxa + t ** 2 * x1
            y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cya + t ** 2 * y1
            r = width * math.sin(math.pi * min(1, t * 1.1)) ** 0.6 * rnd.uniform(0.8, 1.05)
            p.setBrush(col("#1a1714", 14))
            p.drawEllipse(QPointF(x + rnd.uniform(-3, 3), y + rnd.uniform(-3, 3)), r, r * 0.8)
        for _ in range(40):
            p.setBrush(col("#1a1714", rnd.randint(60, 180)))
            r = rnd.uniform(1, 5)
            p.drawEllipse(QPointF(x1 + rnd.uniform(-90, 90), y1 + rnd.uniform(-90, 90)), r, r)
    p.setBrush(col("#b91c1c", 220))
    p.drawEllipse(QPointF(W * 0.86, H * 0.78), 58, 58)
    p.setBrush(col("#f5f1e8", 210))
    p.drawRect(QRectF(W * 0.86 - 22, H * 0.78 - 22, 44, 44))
    p.setBrush(col("#b91c1c", 220))
    p.drawRect(QRectF(W * 0.86 - 12, H * 0.78 - 12, 24, 24))
    p.end()
    return img


def wp_pixel(rnd):
    pal = [QColor("#0b2e13"), QColor("#2f6b2f"), QColor("#7fa83a"), QColor("#c4d86b")]
    w, h = 240, 135
    small = QImage(w, h, QImage.Format_RGB32)
    small.fill(pal[3])
    p = QPainter(small)
    p.setPen(Qt.NoPen)
    p.setBrush(pal[2])
    p.drawEllipse(QPointF(180, 32), 15, 15)
    for _ in range(5):  # nuages
        x, y = rnd.randint(0, w), rnd.randint(8, 50)
        p.setBrush(pal[2])
        for k in range(4):
            p.drawRect(x + k * 5, y - (k % 2) * 3, 8, 5)
    for layer, (colr, base, amp) in enumerate(((pal[2], 82, 10), (pal[1], 96, 8), (pal[0], 112, 5))):
        ph = rnd.uniform(0, 6)
        for x in range(w):
            top = int(base + math.sin(x * 0.05 * (layer + 1) + ph) * amp)
            p.fillRect(x, top, 1, h - top, colr)
    for _ in range(9):  # sapins
        x = rnd.randint(4, w - 8)
        top = 100 + rnd.randint(-6, 6)
        p.fillRect(x + 2, top + 8, 2, 4, pal[0])
        for k in range(4):
            p.fillRect(x + 2 - k, top + k * 2, 2 + 2 * k, 2, pal[0])
    p.end()
    return small.scaled(W, H, Qt.IgnoreAspectRatio, Qt.FastTransformation)


def wp_candy(rnd):
    img, p = canvas("#ffe3ef")
    p.setPen(Qt.NoPen)
    for k in range(-20, 60):  # rayures pastel en diagonale
        x = k * 90
        p.setBrush(QColor("#ffd1e4") if k % 2 else QColor("#ffeef5"))
        p.drawPolygon(QPolygonF([QPointF(x, 0), QPointF(x + 90, 0), QPointF(x + 90 - H * 0.6, H),
                                 QPointF(x - H * 0.6, H)]))
    colours = ("#ff8fab", "#7dd3fc", "#fde68a", "#a7f3d0", "#c4b5fd", "#fdba74")
    for _ in range(520):  # vermicelles
        x, y, a = rnd.random() * W, rnd.random() * H, rnd.uniform(0, math.pi)
        L = rnd.uniform(10, 20)
        p.setPen(QPen(QColor(rnd.choice(colours)), 5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x, y), QPointF(x + math.cos(a) * L, y + math.sin(a) * L))
    for _ in range(18):
        glow(p, rnd.random() * W, rnd.random() * H, rnd.uniform(120, 260), "#ffffff", 90)
    p.end()
    return img


def wp_coffee(rnd):
    img, p = canvas("#1a0f0a")
    vgrad(p, [(0, "#2d1a11"), (1, "#0f0805")])
    glow(p, W * 0.7, H * 0.55, 520, "#6b3f24", 120)
    cx, cy = W * 0.7, H * 0.55
    path = QPainterPath(QPointF(cx, cy))
    for i in range(1, 900):  # spirale « latte art »
        a = i * 0.05
        r = 2.2 * a * 6
        path.lineTo(QPointF(cx + math.cos(a) * r, cy + math.sin(a) * r * 0.82))
    stroke(p, path, "#e8cfb0", ((14, 18), (6, 60)))
    for _ in range(22):  # grains de café
        x, y, s = rnd.random() * W * 0.55, rnd.random() * H, rnd.uniform(18, 34)
        p.save()
        p.translate(x, y)
        p.rotate(rnd.uniform(0, 180))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#3b2416"))
        p.drawEllipse(QPointF(0, 0), s, s * 0.68)
        p.setPen(QPen(QColor("#1d0f08"), 3, Qt.SolidLine, Qt.RoundCap))
        line = QPainterPath(QPointF(-s * 0.8, 0))
        line.cubicTo(QPointF(-s * 0.3, -s * 0.25), QPointF(s * 0.3, s * 0.25), QPointF(s * 0.8, 0))
        p.drawPath(line)
        p.restore()
    for k in range(3):  # vapeur
        path = QPainterPath(QPointF(W * 0.62 + k * 70, H * 0.3))
        for i in range(1, 40):
            path.lineTo(QPointF(W * 0.62 + k * 70 + math.sin(i * 0.3 + k) * 22, H * 0.3 - i * 8))
        stroke(p, path, "#ffffff", ((18, 10), (8, 16)))
    vignette(p, 160)
    p.end()
    return img


def _leaf(p, x, y, s, angle, colr, alpha):
    p.save()
    p.translate(x, y)
    p.rotate(angle)
    path = QPainterPath(QPointF(-s, 0))
    path.cubicTo(QPointF(-s * 0.4, -s * 0.7), QPointF(s * 0.5, -s * 0.6), QPointF(s, 0))
    path.cubicTo(QPointF(s * 0.5, s * 0.6), QPointF(-s * 0.4, s * 0.7), QPointF(-s, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(col(colr, alpha))
    p.drawPath(path)
    p.setPen(QPen(col("#3b1a0a", min(255, alpha)), 1.4))
    p.drawLine(QPointF(-s * 1.15, 0), QPointF(s * 0.9, 0))
    p.restore()


def wp_autumn(rnd):
    img, p = canvas("#1e100a")
    vgrad(p, [(0, "#2e170d"), (1, "#100804")])
    for _ in range(26):
        glow(p, rnd.random() * W, rnd.random() * H, rnd.uniform(60, 180),
             rnd.choice(("#f97316", "#facc15", "#dc2626")), rnd.randint(20, 50))
    colours = ("#f97316", "#dc2626", "#facc15", "#b45309", "#ea580c")
    for _ in range(26):  # feuilles floues (loin)
        _leaf(p, rnd.random() * W, rnd.random() * H, rnd.uniform(40, 80), rnd.uniform(0, 360), rnd.choice(colours), 50)
    for _ in range(70):
        _leaf(p, rnd.random() * W, rnd.random() * H, rnd.uniform(14, 34), rnd.uniform(0, 360), rnd.choice(colours),
              rnd.randint(150, 230))
    vignette(p, 150)
    p.end()
    return img


def wp_storm(rnd):
    n = fbm(rnd, octaves=6, base=3)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    shade = 0.10 + n * 0.32 * (1.15 - yy * 0.6)
    rgb = np.stack([shade * 0.78, shade * 0.86, shade * 1.06], axis=-1)
    img = to_qimage(rgb)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)

    def bolt(x, y, L, depth):
        path = QPainterPath(QPointF(x, y))
        for _ in range(int(L)):
            x += rnd.uniform(-26, 26)
            y += rnd.uniform(16, 32)
            path.lineTo(QPointF(x, y))
            if depth and rnd.random() < 0.12:
                bolt(x, y, L * 0.4, depth - 1)
        stroke(p, path, "#c7d2fe", ((22, 18), (10, 45), (4, 140), (1.6, 255)))

    glow(p, W * 0.62, H * 0.2, 420, "#a5b4fc", 70)
    bolt(W * 0.62, 0, 22, 2)
    for _ in range(700):
        x, y = rnd.random() * W, rnd.random() * H
        p.setPen(QPen(col("#cbd5e1", 30), 1))
        p.drawLine(QPointF(x, y), QPointF(x - 4, y + 22))
    p.end()
    return img


def wp_holo(rnd):
    n = fbm(rnd, octaves=4, base=2)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    hue = (xx / W * 0.55 + yy / H * 0.35 + n * 0.5) % 1.0
    s, v = 0.32 + 0.08 * np.sin(xx * 0.004), 0.97 - 0.04 * n
    i = np.floor(hue * 6).astype(int) % 6
    f = hue * 6 - np.floor(hue * 6)
    pp, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    r = np.choose(i, [v, q, pp, pp, t, v])
    g = np.choose(i, [t, v, v, q, pp, pp])
    b = np.choose(i, [pp, pp, t, v, v, q])
    sheen = 0.06 * np.sin((xx * 0.6 + yy) * 0.008) ** 8
    return to_qimage(np.stack([r, g, b], axis=-1) + sheen[..., None])


def wp_carbon(rnd):
    tile = np.zeros((16, 16), np.float32)
    for y in range(16):
        for x in range(16):
            horizontal = ((x // 8) + (y // 8)) % 2 == 0
            u = (y % 8) / 7 if horizontal else (x % 8) / 7
            tile[y, x] = 0.10 + 0.10 * math.sin(u * math.pi)
    tiled = np.tile(tile, (H // 16 + 1, W // 16 + 1))[:H, :W]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    light = 1.0 + 0.55 * np.exp(-(((xx - W * 0.3) / (W * 0.45)) ** 2 + ((yy - H * 0.2) / (H * 0.6)) ** 2))
    val = tiled * light
    rgb = np.stack([val * 1.0, val * 1.0, val * 1.08], axis=-1)
    return to_qimage(rgb)


# =========================================================================== les 24 thèmes
def T(file, name, wp, description, colors, style, look):
    return dict(file=file, name=name, wp=wp, description=description, colors=dict(zip(
        ("bg", "panel", "card", "hover", "accent", "text", "subtext", "border"), colors)), style=style,
        look=dict(dict(wallpaper_dim=20, panel_opacity=70, radius=14, font_family="Segoe UI", font_size=10,
                       accent_glow=False, window_shadow=True), **look))


THEMES = [
    T("aurore", "Aurore boréale", wp_aurora, "Ciel du Grand Nord : voiles d'aurore vert et violet, montagnes, verre dépoli.",
      ("#050b16", "#0b1626", "#10203a", "#17304f", "#34f5c5", "#e8fbff", "#8fb3c9", "#1c3550"),
      dict(buttons="pill", borders="none", nav="accent", slider="line", scrollbar="thin", cards="filled",
           title_font="Segoe UI", title_weight=300, title_size=26, density="comfy", window_outline="none",
           sidebar="clear", player_bar="clear"),
      dict(wallpaper_dim=14, panel_opacity=52, radius=20)),
    T("galaxie", "Galaxie", wp_galaxy, "Nébuleuses violettes et roses, mille étoiles, contours fins couleur lavande.",
      ("#07040f", "#0f0a1f", "#171030", "#221846", "#c084fc", "#f5f0ff", "#a99bc9", "#2a1f4d"),
      dict(buttons="rounded", borders="neon", nav="bar", slider="thick", scrollbar="thin", cards="outlined",
           title_font="Bahnschrift", title_weight=600, title_size=22, window_outline="accent", sidebar="clear",
           player_bar="clear"),
      dict(wallpaper_dim=18, panel_opacity=60, radius=16)),
    T("abysses", "Abysses", wp_abyss, "Grand bleu : rayons de lumière sous la surface, bulles, titres en italique.",
      ("#031420", "#06213a", "#0a2c4a", "#0f3a5f", "#38bdf8", "#e6f6ff", "#86afc9", "#123f63"),
      dict(buttons="rounded", borders="none", nav="accent", slider="line", scrollbar="thin", cards="filled",
           title_font="Georgia", title_weight=700, title_size=22, title_italic=True, density="comfy",
           window_outline="none", sidebar="clear", player_bar="clear"),
      dict(wallpaper_dim=16, panel_opacity=55, radius=18)),
    T("plage", "Plage au couchant", wp_beach, "Soleil qui se couche sur la mer, reflets dorés, panneaux chauds.",
      ("#1f1020", "#2a1426", "#371b31", "#45223d", "#ff8a5c", "#fff1ea", "#d6a8b0", "#4a2440"),
      dict(buttons="pill", borders="none", nav="accent", slider="thick", scrollbar="thin", cards="filled",
           title_font="Trebuchet MS", title_weight=700, title_size=22, window_outline="none", sidebar="accent",
           player_bar="clear"),
      dict(wallpaper_dim=18, panel_opacity=58, radius=18, font_family="Trebuchet MS")),
    T("cyberpunk", "Cyberpunk", wp_cyber, "Ville sous la pluie, fenêtres néon cyan et magenta, angles nets.",
      ("#05030b", "#0b0718", "#120c24", "#1b1236", "#00e5ff", "#e8faff", "#8f9cc2", "#22305a"),
      dict(buttons="sharp", borders="neon", nav="bar", slider="line", scrollbar="thin", cards="outlined",
           title_font="Bahnschrift", title_weight=700, title_size=22, window_outline="accent", sidebar="clear",
           player_bar="clear"),
      dict(wallpaper_dim=20, panel_opacity=70, radius=4, font_family="Bahnschrift")),
    T("topographie", "Topographie", wp_topo, "Carte de randonnée : courbes de niveau sur papier beige, terracotta.",
      ("#f2ede4", "#ebe4d8", "#e3dacb", "#d9cdb9", "#d9480f", "#2b2620", "#7a6e60", "#cfc2ad"),
      dict(buttons="square", borders="none", nav="bar", slider="line", scrollbar="thin", cards="outlined",
           title_font="Corbel", title_weight=700, title_size=22, window_outline="none", sidebar="clear",
           player_bar="clear"),
      dict(wallpaper_dim=0, panel_opacity=70, radius=6, font_family="Corbel", font_size=11)),
    T("circuit", "Circuit imprimé", wp_circuit, "Pistes dorées et puces sur carte verte, police technique, compact.",
      ("#03140f", "#06211b", "#0a2b24", "#0f3a31", "#f5c542", "#eef8f2", "#8fb3a5", "#164a3e"),
      dict(buttons="square", borders="neon", nav="bar", slider="line", scrollbar="thin", cards="outlined",
           title_font="Consolas", title_weight=700, title_size=18, density="compact", window_outline="accent"),
      dict(wallpaper_dim=14, panel_opacity=80, radius=4)),
    T("marbre", "Marbre & Or", wp_marble, "Marbre blanc veiné d'or, titres à l'ancienne, beaucoup d'air.",
      ("#f4f2ee", "#ffffff", "#f0ede6", "#e6e1d6", "#b8892d", "#1f1d1a", "#7d766b", "#ddd6c8"),
      dict(buttons="square", borders="none", nav="bar", slider="line", scrollbar="thin", cards="flat",
           title_font="Palatino Linotype", title_weight=700, title_size=24, density="comfy", window_outline="none",
           sidebar="clear", player_bar="clear"),
      dict(wallpaper_dim=0, panel_opacity=72, radius=8)),
    T("lowpoly", "Low poly", wp_lowpoly, "Facettes géométriques du violet à l'orange, formes douces.",
      ("#160f2e", "#201640", "#2a1d52", "#352566", "#ff7ab6", "#fff0f7", "#c3a6c9", "#3a2a6a"),
      dict(buttons="rounded", borders="none", nav="accent", slider="thick", scrollbar="thin", cards="filled",
           title_font="Franklin Gothic Medium", title_weight=400, title_size=24, sidebar="clear", player_bar="clear"),
      dict(wallpaper_dim=16, panel_opacity=62, radius=14)),
    T("bar_neon", "Néon de bar", wp_neon_bar, "Mur de briques et tubes néon rose et bleu qui brillent.",
      ("#120a10", "#1a0f17", "#24141f", "#2f1a29", "#ff3d7f", "#ffeef4", "#c49aab", "#3d2232"),
      dict(buttons="pill", borders="neon", nav="bar", slider="line", scrollbar="thin", cards="outlined",
           title_font="Segoe UI", title_weight=700, title_size=22, window_outline="accent", sidebar="clear",
           player_bar="clear"),
      dict(wallpaper_dim=14, panel_opacity=68, radius=18)),
    T("dunes", "Dunes", wp_dunes, "Désert au soleil : dunes dorées, panneaux couleur sable sombre.",
      ("#2a1a10", "#34200f", "#432a16", "#53351c", "#f59e0b", "#fff4e6", "#d1b08a", "#5c3d22"),
      dict(buttons="rounded", borders="none", nav="accent", slider="thick", scrollbar="thin", cards="filled",
           title_font="Constantia", title_weight=700, title_size=22, title_italic=True, sidebar="clear",
           player_bar="clear"),
      dict(wallpaper_dim=22, panel_opacity=60, radius=16)),
    T("givre", "Givre", wp_frost, "Cristaux de glace sur fond clair, grands titres fins, très arrondi.",
      ("#eef6fb", "#f7fbfe", "#e3eff7", "#d6e8f4", "#0284c7", "#0b2233", "#5b7a8f", "#c9dde9"),
      dict(buttons="pill", borders="soft", nav="accent", slider="line", scrollbar="thin", cards="filled",
           title_font="Segoe UI", title_weight=300, title_size=26, density="comfy", window_outline="none",
           sidebar="clear", player_bar="clear"),
      dict(wallpaper_dim=0, panel_opacity=65, radius=22)),
    T("annees70", "Années 70", wp_seventies, "Vagues orange, moutarde et brun, gros soleil, ambiance vinyle.",
      ("#fbf1dc", "#f6e7c8", "#f1dcb3", "#ead09d", "#c2410c", "#3b2414", "#8a6a4c", "#e0c79a"),
      dict(buttons="pill", borders="none", nav="accent", slider="thick", scrollbar="thin", cards="filled",
           title_font="Bahnschrift", title_weight=700, title_size=24, player_bar="accent"),
      dict(wallpaper_dim=0, panel_opacity=85, radius=20, font_family="Trebuchet MS")),
    T("bd", "Bande dessinée", wp_comic, "Trame de points et rayons de vitesse, titres d'affiche, rouge vif.",
      ("#fff8d6", "#ffffff", "#fff1b8", "#ffe58a", "#e11d48", "#1a1a1a", "#555555", "#e8d58a"),
      dict(buttons="square", borders="neon", nav="accent", slider="thick", scrollbar="thin", cards="outlined",
           title_font="Impact", title_weight=400, title_size=26),
      dict(wallpaper_dim=0, panel_opacity=90, radius=6)),
    T("blueprint", "Plan d'architecte", wp_blueprint, "Papier calque bleu, grille et tracés techniques, police machine.",
      ("#0a2f6e", "#0c3a85", "#104593", "#1452a8", "#9ad1ff", "#eaf3ff", "#9db8e0", "#2c62b8"),
      dict(buttons="sharp", borders="neon", nav="bar", slider="line", scrollbar="thin", cards="outlined",
           title_font="Lucida Console", title_weight=400, title_size=18, density="compact", window_outline="accent"),
      dict(wallpaper_dim=12, panel_opacity=75, radius=2)),
    T("ardoise", "Ardoise", wp_slate, "Tableau d'école : ardoise verte, traces et dessins à la craie.",
      ("#1d2b25", "#23342d", "#2b3f37", "#344b41", "#f3e9a8", "#f1f5ef", "#a9b9b0", "#3d554a"),
      dict(buttons="rounded", borders="none", nav="bar", slider="line", scrollbar="thin", cards="filled",
           title_font="Candara", title_weight=700, title_size=24, sidebar="clear", player_bar="clear"),
      dict(wallpaper_dim=10, panel_opacity=70, radius=10, font_family="Candara", font_size=11)),
    T("encre", "Encre de Chine", wp_ink, "Papier de riz, grands coups de pinceau et sceau rouge, épuré.",
      ("#f7f4ee", "#fbf9f5", "#efebe3", "#e5dfd3", "#b91c1c", "#161412", "#6e675d", "#ddd5c7"),
      dict(buttons="square", borders="none", nav="bar", slider="line", scrollbar="thin", cards="flat",
           title_font="Cambria", title_weight=700, title_size=24, title_italic=True, density="comfy",
           window_outline="none", sidebar="clear", player_bar="clear"),
      dict(wallpaper_dim=0, panel_opacity=70, radius=4)),
    T("pixel", "Pixel rétro", wp_pixel, "Paysage en gros pixels, quatre verts, police machine, angles droits.",
      ("#0b2e13", "#123a1b", "#1a4a24", "#25602f", "#c4d86b", "#e8f2c8", "#8fae6a", "#2f6b2f"),
      dict(buttons="sharp", borders="soft", nav="accent", slider="thick", scrollbar="thin", cards="outlined",
           title_font="Lucida Console", title_weight=700, title_size=18, density="compact", window_outline="accent"),
      dict(wallpaper_dim=16, panel_opacity=88, radius=0, font_family="Lucida Console")),
    T("bonbon", "Bonbon", wp_candy, "Rayures roses et vermicelles pastel, tout rond et doux.",
      ("#fff0f6", "#ffffff", "#ffe3ef", "#ffd1e4", "#ec4899", "#3a1d2e", "#8e5f78", "#f6c7dc"),
      dict(buttons="pill", borders="none", nav="accent", slider="thick", scrollbar="thin", cards="filled",
           title_font="Trebuchet MS", title_weight=700, title_size=24, density="comfy", window_outline="none",
           sidebar="clear", player_bar="clear"),
      dict(wallpaper_dim=0, panel_opacity=78, radius=22, font_family="Trebuchet MS")),
    T("cafe", "Café", wp_coffee, "Espresso, latte art et grains de café, tons caramel.",
      ("#1b120d", "#241812", "#2f2018", "#3b2a1f", "#d4a373", "#f6ece3", "#b59a85", "#4a3528"),
      dict(buttons="rounded", borders="none", nav="accent", slider="line", scrollbar="thin", cards="filled",
           title_font="Georgia", title_weight=700, title_size=22, sidebar="clear", player_bar="clear"),
      dict(wallpaper_dim=16, panel_opacity=68, radius=14)),
    T("automne", "Automne", wp_autumn, "Feuilles orange et rouges qui tombent, lumière chaude du soir.",
      ("#1e120c", "#2a1810", "#351f14", "#43281a", "#f97316", "#fff1e7", "#c9a088", "#4f2e1d"),
      dict(buttons="rounded", borders="soft", nav="accent", slider="thick", scrollbar="thin", cards="filled",
           title_font="Palatino Linotype", title_weight=700, title_size=22, title_italic=True, sidebar="clear",
           player_bar="clear"),
      dict(wallpaper_dim=18, panel_opacity=66, radius=14)),
    T("orage", "Orage", wp_storm, "Nuages lourds, éclair et pluie, accents électriques.",
      ("#0d1117", "#131a24", "#1a2330", "#222e3e", "#a5b4fc", "#e6ecf5", "#8b97a8", "#263243"),
      dict(buttons="sharp", borders="neon", nav="bar", slider="line", scrollbar="thin", cards="outlined",
           title_font="Bahnschrift", title_weight=700, title_size=22, window_outline="accent", sidebar="clear",
           player_bar="clear"),
      dict(wallpaper_dim=14, panel_opacity=70, radius=6)),
    T("holographique", "Holographique", wp_holo, "Reflets irisés lilas, menthe et pêche, panneaux en verre.",
      ("#f3f0ff", "#ffffff", "#f5f3ff", "#ece8ff", "#7c3aed", "#1e1b2e", "#6b6584", "#ddd6fe"),
      dict(buttons="pill", borders="none", nav="accent", slider="thick", scrollbar="thin", cards="filled",
           title_font="Segoe UI", title_weight=300, title_size=26, density="comfy", window_outline="none",
           sidebar="clear", player_bar="clear"),
      dict(wallpaper_dim=0, panel_opacity=50, radius=24)),
    T("carbone", "Carbone", wp_carbon, "Fibre de carbone et rouge course, sportif et net.",
      ("#0e0e10", "#151517", "#1c1c1f", "#26262a", "#ef4444", "#f4f4f5", "#9a9aa2", "#2a2a2f"),
      dict(buttons="sharp", borders="soft", nav="bar", slider="thick", scrollbar="thin", cards="outlined",
           title_font="Bahnschrift", title_weight=800, title_size=22),
      dict(wallpaper_dim=8, panel_opacity=88, radius=4, font_family="Bahnschrift")),
]

README = """PACK DE THÈMES 4TAFY — N° 2
==========================

24 nouveaux thèmes, tous différents du premier pack. Chacun change tout le look de 4tafy :
couleurs, forme des boutons, contours, menu de gauche, curseurs, police des titres et fond d'écran.

  Aurore boréale · Galaxie · Abysses · Plage au couchant · Cyberpunk · Topographie
  Circuit imprimé · Marbre & Or · Low poly · Néon de bar · Dunes · Givre
  Années 70 · Bande dessinée · Plan d'architecte · Ardoise · Encre de Chine · Pixel rétro
  Bonbon · Café · Automne · Orage · Holographique · Carbone

INSTALLER LE PACK
-----------------
1. Ouvre 4tafy (version 1.05 ou plus) → Personnaliser.
2. Section « Mes thèmes » → bouton « Charger un pack de thèmes… ».
3. Choisis CE dossier.
4. Clique sur un thème pour l'appliquer. Pour revenir au look d'avant, clique sur un thème
   de la section « Thèmes » (macOS Sombre, 4tafy, Océan…).

Les thèmes sont copiés dans ton dossier 4tafy : tu peux ensuite déplacer ou supprimer ce dossier-ci.
Le premier pack (Néon Tokyo, Terminal, Papier…) reste installé à côté.
"""


def main():
    app = QGuiApplication(sys.argv)  # noqa: F841
    OUT.mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(THEMES, 1):
        img = t["wp"](random.Random(i * 104729 + 7))
        img.save(str(OUT / f"{t['file']}.png"), "PNG")
        data = {"app": "4tafy", "format": 2, "name": t["name"], "description": t["description"], "order": i,
                "colors": t["colors"], "style": t["style"], **t["look"], "wallpaper_blur": 0,
                "wallpaper": f"{t['file']}.png"}
        (OUT / f"{t['file']}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  {i:2}. {t['name']}", flush=True)
    (OUT / "LISEZ-MOI.txt").write_text(README, encoding="utf-8")
    print("pack :", OUT)


if __name__ == "__main__":
    main()
