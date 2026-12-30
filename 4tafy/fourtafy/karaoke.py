"""PAROLES EN KARAOKÉ (bouton micro de la barre de lecture) :
- à gauche, la grande pochette, le titre et le spectre du son ; fenêtre étroite : petite pochette au-dessus ;
- à droite, les paroles ; la ligne chantée s'éclaire mot par mot (blanc + lueur blanche), les autres s'estompent ;
- derrière, les couleurs de la pochette, sombres, qui dérivent lentement ;
- F11 : plein écran, avec son lecteur en bas ; tout s'efface quand la souris ne bouge plus.

Clic sur une ligne = on saute à ce moment du son. Molette = défilement libre quelques secondes.
Bouton réglages : taille du texte, décalage (mémorisé pour chaque son), autres paroles, coller, caler.

FLUIDITÉ : chaque rangée de texte est dessinée UNE fois dans des images en mémoire (nette, floue, lueur) ; à chaque
image (60 / s) on ne fait que les recopier, en ne redessinant que la ligne en cours (tout l'écran seulement
pendant le défilement). L'horloge est lissée pour que le remplissage avance sans à-coups.
"""
import json
import math
import os
import threading
import time
import zlib
from collections import OrderedDict

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen,
                           QImage, QPixmap, QRadialGradient)
from PySide6.QtCore import QObject
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFrame, QHBoxLayout, QLabel,
                               QPlainTextEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from .audio_out import read_pcm
from . import config
from . import graphics as gfx
from . import lyrics as L
from .widgets import ArtistLabel, ClickSlider, ElidedLabel


def cover_color(track, fallback="#fa2d48"):
    """Couleur principale de la pochette, rendue vive et lumineuse (pour briller sur un fond sombre)."""
    img = gfx.track_cover(track, 40, 0).toImage() if track else None
    bins = [[0.0, 0.0, 0.0] for _ in range(24)]   # poids, somme des teintes, somme des saturations
    if img is not None and not img.isNull():
        for y in range(0, img.height(), 2):
            for x in range(0, img.width(), 2):
                c = QColor(img.pixel(x, y))
                h, s, v = c.hsvHueF(), c.hsvSaturationF(), c.valueF()
                if h < 0 or s < 0.22 or v < 0.18:
                    continue  # gris, noir, blanc : pas une « couleur »
                w = s * s * v
                b = bins[int(h * 24) % 24]
                b[0] += w
                b[1] += h * w
                b[2] += s * w
    best = max(bins, key=lambda b: b[0])
    if best[0] < 0.6:  # pochette en noir et blanc : couleur du thème
        c = QColor(fallback)
        return QColor.fromHsvF(max(0.0, c.hsvHueF()), max(0.55, c.hsvSaturationF()), 1.0)
    return QColor.fromHsvF(best[1] / best[0], max(0.5, min(0.85, best[2] / best[0])), 1.0)


# =========================================================================== zone des paroles
def _gauss(a, sigma):
    """Vrai flou gaussien (numpy) d'une petite image de transparence : aucun bord dur, contrairement à un contour épais."""
    import numpy as np
    r = max(1, int(sigma * 2.6))
    k = np.exp(-(np.arange(-r, r + 1) ** 2) / (2.0 * sigma * sigma))
    k /= k.sum()
    for axis in (0, 1):
        pad = [(r, r) if x == axis else (0, 0) for x in (0, 1)]
        b, n = np.pad(a, pad), a.shape[axis]
        out = np.zeros_like(a)
        for j, w in enumerate(k):
            out += w * (b[j:j + n] if axis == 0 else b[:, j:j + n])
        a = out
    return a


def _ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


class KaraokeView(QWidget):
    seek_requested = Signal(float)   # secondes
    manual_changed = Signal(bool)    # défilement à la main (bouton « Revenir à la ligne »)

    ZOOM = 0.055                     # la ligne chantée s'avance un peu
    LIFT = 0.075                     # les mots chantés se soulèvent (part de la taille du texte)
    SIZES = (0.80, 1.0, 1.24)        # petite, moyenne, grande

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.lines = []
        self.synced = False
        self.loading = False
        self.message = ""
        self.t = 0.0
        self.frac = 0.0              # avancée du son (0..1) : défilement des paroles sans minutage
        self.cur = -1
        self._lay = None             # mise en page en cache
        self._lay_key = None
        self._pix = {}               # images des rangées : (ligne, rangée, sorte) -> QPixmap
        self._layer = None           # brouillon réutilisé pour la rangée en train d'être chantée
        self.scroll = 0.0
        self._manual = None          # défilement à la molette (temporaire)
        self._manual_until = 0.0
        self._manual_on = False
        self._last = time.perf_counter()
        self._born = 0.0             # arrivée des paroles : elles montent l'une après l'autre
        self._drawn_cur = None
        self._drawn_t = None
        self._hover = -1
        self._state = {}             # ligne -> [mise en avant 0..1, opacité, netteté 0..1]
        self._ls = {}                # ligne -> son propre défilement : les lignes suivent avec un léger retard (vague)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_OpaquePaintEvent)   # on dessine nous-mêmes le fond : rien en dessous à repeindre
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    # ------------------------------------------------------------------ données
    def set_lines(self, lines, synced, message="", loading=False, keep=False):
        from .i18n import tr
        self.lines, self.synced, self.message, self.loading = lines, synced, tr(message), loading
        self.cur = -1
        self._lay = None
        self._pix.clear()
        self._state.clear()
        self._ls.clear()
        self._hover = -1
        self._manual = None
        self._set_manual(False)
        if synced:
            self.set_time(self.t)
        if not keep:
            self._born = time.perf_counter()
            self.scroll = self._target() if lines else 0.0
        self.update()

    def relayout(self):
        """Taille du texte changée : tout est remis en page, la ligne en cours reste à sa place."""
        self._lay = None
        self._pix.clear()
        self._ls.clear()
        if self.lines:
            self.scroll = self._target()
        self.update()

    def _font(self):
        s = self.page.m.settings
        f = QFont(s["font_family"])
        size = min(self.width() / 17.0, self.height() / 11.5)
        k = self.SIZES[max(0, min(2, int(s["lyrics_size"])))]
        f.setPixelSize(int(round(max(20, min(62, size)) * k)))
        f.setWeight(QFont.Bold)
        f.setHintingPreference(QFont.PreferNoHinting)     # contours exacts : le texte est dessiné agrandi
        return f

    def _layout(self):
        """Découpe chaque ligne en rangées qui tiennent dans la largeur (les mots ne sont jamais coupés)."""
        key = (self.width(), self.height(), id(self.lines))
        if self._lay is not None and key == self._lay_key:
            return self._lay
        self._pix.clear()
        font = self._font()
        fm = QFontMetricsF(font)
        px = font.pixelSize()
        margin = 26
        maxw = max(120, (self.width() - 2 * margin) / (1 + self.ZOOM))   # la ligne agrandie tient aussi
        row_h = fm.height() * 1.06
        gap = px * 0.74
        y = 0.0
        out = []
        for ln in self.lines:
            pieces = [w[2] for w in ln.words] if ln.words else L._split_words(ln.text)
            rows, row, x = [], [], 0.0
            for k, p in enumerate(pieces):
                w = fm.horizontalAdvance(p)
                if row and x + fm.horizontalAdvance(p.rstrip()) > maxw:
                    rows.append(row)
                    row, x = [], 0.0
                row.append((k, x, w, p))
                x += w
            if row:
                rows.append(row)
            info = []
            for r in rows:
                width = r[-1][1] + fm.horizontalAdvance(r[-1][3].rstrip())
                info.append({"pieces": r, "w": width, "text": "".join(p[3] for p in r), "x": margin})
            h = max(1, len(info)) * row_h
            out.append({"y": y, "h": h, "rows": info})
            y += h + gap
        self._lay = {"lines": out, "font": font, "px": px, "row_h": row_h, "ascent": fm.ascent(), "total": y,
                     "pad": max(16, round(px * 0.8))}
        self._lay_key = key
        return self._lay

    def _pm(self, i, r, kind):
        """Image d'UNE rangée de texte, dessinée une seule fois : « base » (texte blanc net), « soft1 » / « soft2 »
        (flou des lignes éloignées), « glow » (lueur blanche). Marge `pad` tout autour."""
        pm = self._pix.get((i, r, kind))
        if pm is not None:
            return pm
        lay = self._layout()
        row, pad, px = lay["lines"][i]["rows"][r], lay["pad"], lay["px"]
        w, h = row["w"] + 2 * pad, lay["row_h"] + 2 * pad
        dpr = self.devicePixelRatioF()
        # texte net : dessiné à la taille agrandie (la ligne chantée n'est jamais étirée) ; flous : en plus petit
        s = dpr * (1 + self.ZOOM) if kind == "base" else min(dpr, 30.0 / px if kind == "glow" else 1.0)
        img = QImage(max(1, math.ceil(w * s)), max(1, math.ceil(h * s)), QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        path = QPainterPath()
        path.addText(QPointF(pad, pad + lay["ascent"]), lay["font"], row["text"])
        path.setFillRule(Qt.WindingFill)      # polices variables : contours superposés, sinon des trous dans les lettres
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(s, s)
        p.fillPath(path, QColor(255, 255, 255))
        p.end()
        if kind != "base":
            import numpy as np
            a = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes())
            a = a.reshape(img.height(), img.bytesPerLine())[:, 3:img.width() * 4:4].astype(np.float32)
            if kind == "glow":                # une lueur serrée + une plus large, toutes deux très douces
                a = np.clip(_gauss(a, px * s * 0.10) * 0.55 + _gauss(a, px * s * 0.26) * 0.75, 0, 255)
            else:
                a = _gauss(a, px * s * (0.045 if kind == "soft1" else 0.085))
            a = np.repeat(a.astype(np.uint8)[:, :, None], 4, axis=2)
            img = QImage(a.tobytes(), a.shape[1], a.shape[0], a.shape[1] * 4,
                         QImage.Format_ARGB32_Premultiplied).copy()
        pm = QPixmap.fromImage(img)
        pm.setDevicePixelRatio(s)
        if len(self._pix) > 130:  # on garde seulement les lignes proches
            self._pix = {k: v for k, v in self._pix.items() if abs(k[0] - i) < 12}
        self._pix[(i, r, kind)] = pm
        return pm

    def _prepare_ahead(self):
        """Prépare À L'AVANCE les images des lignes qui vont être chantées (une seule par image affichée),
        pour qu'aucun calcul ne tombe pile au changement de ligne."""
        if not self.synced or not self.lines or self._lay is None:
            return
        start = max(0, self.cur)
        for i in range(start, min(len(self.lines), start + 9)):
            kinds = ("base", "glow", "soft1") if i < start + 3 else ("soft1", "soft2")
            for r in range(len(self._lay["lines"][i]["rows"])):
                for kind in kinds:
                    if (i, r, kind) not in self._pix:
                        self._pm(i, r, kind)
                        return

    # ------------------------------------------------------------------ temps
    def set_time(self, t):
        self.t = t
        if self.synced and self.lines:
            i = self.cur if 0 <= self.cur < len(self.lines) and self.lines[self.cur].start <= t else -1
            if i < 0 or (i + 1 < len(self.lines) and self.lines[i + 1].start <= t):
                i = -1
                for k, ln in enumerate(self.lines):
                    if ln.start <= t:
                        i = k
                    else:
                        break
            self.cur = i

    def _target(self):
        lay = self._layout()
        if not lay["lines"]:
            return 0.0
        if not self.synced:          # sans minutage : le texte défile avec l'avancée du son
            low = -self.height() * 0.16
            return max(low, min(lay["total"] - self.height() * 0.72, self.frac * lay["total"] - self.height() * 0.38))
        ln = lay["lines"][max(0, self.cur)]
        return ln["y"] + ln["h"] / 2 - self.height() * 0.40

    def _line_rect(self, i):
        lay = self._layout()
        ln, m = lay["lines"][i], lay["pad"] + lay["lines"][i]["h"] * self.ZOOM + 6
        return QRectF(0, ln["y"] - self._scroll_of(i) - m, self.width(), ln["h"] + 2 * m).toAlignedRect()

    def _motion(self):
        from .fx import STATE
        return STATE["motion"]

    def _goal(self, i):
        """Où doit aller une ligne : (mise en avant, opacité, netteté)."""
        if not self.synced:
            return 0.0, 0.90, 1.0
        if i == self.cur:
            return 1.0, 0.34, 1.0
        manual = self._manual is not None
        d = abs(i - self.cur) if self.cur >= 0 else i + 1
        if i == self._hover and not self.lines[i].dots:
            return 0.0, 0.92, 1.0
        if manual:
            return 0.0, 0.62, 1.0
        a = max(0.16, (0.50 if i > self.cur else 0.42) - 0.065 * (d - 1))
        return 0.0, a, (1.0 if d <= 1 else 0.0) if self._motion() else 1.0

    def _animate(self, dt):
        """Fait glisser chaque ligne vers son état (opacité, netteté, taille) et son défilement (vague).
        Renvoie True si quelque chose bouge encore."""
        if not self.lines:
            return False
        lay = self._layout()
        H = self.height()
        snap = not self._motion()
        moving = not snap and time.perf_counter() - self._born < 1.1
        k = 1 - math.exp(-dt * 9.0)
        for i, ln in enumerate(lay["lines"]):
            top = ln["y"] - self.scroll
            if top > H + 260 or top + ln["h"] < -260:
                self._ls.pop(i, None)
                self._state.pop(i, None)
                continue
            goal = self._goal(i)
            st = self._state.get(i)
            if st is None or snap:
                if st is not None and tuple(st) != goal:
                    moving = True
                self._state[i] = list(goal)
            else:
                for n in range(3):
                    if st[n] != goal[n]:
                        st[n] += (goal[n] - st[n]) * k
                        if abs(goal[n] - st[n]) < 0.004:
                            st[n] = goal[n]
                        moving = True
            if snap or not self.synced:
                self._ls.pop(i, None)
                continue
            s = self._ls.get(i, self.scroll)
            d = i - max(0, self.cur)
            rate = 14.0 if d <= 0 else 14.0 / (1 + 0.28 * d)     # plus la ligne est loin dessous, plus elle traîne
            s += (self.scroll - s) * (1 - math.exp(-dt * rate))
            if abs(self.scroll - s) < 0.3:
                s = self.scroll
            else:
                moving = True
            self._ls[i] = s
        return moving

    def _scroll_of(self, i):
        return self._ls.get(i, self.scroll)

    def _set_manual(self, on):
        if on != self._manual_on:
            self._manual_on = on
            self.manual_changed.emit(on)

    def follow(self):
        """Fin du défilement à la main : on revient à la ligne chantée."""
        self._manual = None
        self._set_manual(False)

    def step(self, playing):
        """Appelé 60 fois / s : avance le défilement et redessine SEULEMENT ce qui a changé."""
        now = time.perf_counter()
        dt = min(0.05, now - self._last)
        self._last = now
        if self.loading:
            return self.update()
        if not self.lines:
            return
        if self._manual is not None and now >= self._manual_until:
            self.follow()
        prev_cur, self._drawn_cur = self._drawn_cur, self.cur
        if self.cur != prev_cur and self.synced and prev_cur is not None:
            st = self._state.get(prev_cur)
            if st is not None:                 # la ligne qui vient d'être chantée repart de sa pleine clarté
                st[1] = 1.0
        moving = self._animate(dt)
        target = self._manual if self._manual is not None else self._target()
        diff = target - self.scroll
        if abs(diff) > 0.35:                   # douce décélération
            self.scroll += diff * (1 - math.exp(-dt * (9.0 if self.synced or self._manual is not None else 3.0)))
            moving = True
        else:
            self.scroll = target
        if moving or self.cur != prev_cur:
            self._drawn_t = self.t
            return self.update()
        if self.synced and self.cur >= 0 and self.t != self._drawn_t:
            self._drawn_t = self.t
            self.update(self._line_rect(self.cur))
        self._prepare_ahead()

    # ------------------------------------------------------------------ souris
    def wheelEvent(self, e):
        if not self.lines:
            return
        base = self._manual if self._manual is not None else self.scroll
        total = self._layout()["total"]
        self._manual = max(-self.height() * 0.4, min(total - self.height() * 0.3, base - e.angleDelta().y() * 0.9))
        self._manual_until = time.perf_counter() + (5.0 if self.synced else 12.0)
        self._set_manual(True)

    def _line_at(self, y):
        lay = self._layout()
        yy = y + self.scroll
        for i, ln in enumerate(lay["lines"]):
            if ln["y"] - 8 <= yy <= ln["y"] + ln["h"] + 8:
                return i
        return -1

    def mouseMoveEvent(self, e):
        i = self._line_at(e.position().y()) if self.synced and self.lines else -1
        ok = i >= 0 and not self.lines[i].dots
        self._hover = i if ok else -1
        self.setCursor(Qt.PointingHandCursor if ok else Qt.ArrowCursor)

    def leaveEvent(self, e):
        self._hover = -1
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        self.page.close_panel()
        if e.button() != Qt.LeftButton or not self.synced or not self.lines:
            return
        i = self._line_at(e.position().y())
        if i >= 0 and not self.lines[i].dots:
            self.follow()
            self.seek_requested.emit(max(0.0, self.lines[i].start))

    def resizeEvent(self, e):
        self.relayout()
        super().resizeEvent(e)

    # ------------------------------------------------------------------ dessin
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.Antialiasing)
        clip = e.rect()
        p.setClipRect(clip)
        self.page.paint_bg(p, self)   # le fond de la page (couleurs de la pochette), sous les paroles
        if self.loading:
            return self._draw_skeleton(p)
        if not self.lines:
            return                     # rien : la page affiche son message par-dessus (voir KaraokePage._say)
        lay = self._layout()
        born = time.perf_counter() - self._born if self._motion() else 9.0
        rank = 0
        for i, ln in enumerate(lay["lines"]):
            top = ln["y"] - self._scroll_of(i)
            if top + ln["h"] < 0 or top > self.height():
                continue
            show = _ease((born - rank * 0.045) / 0.5)      # arrivée : une ligne après l'autre
            rank += 1
            if show <= 0:
                continue
            top += (1 - show) * 28
            m = lay["pad"] + ln["h"] * self.ZOOM + 6
            if top - m > clip.bottom() or top + ln["h"] + m < clip.top():
                continue
            st = self._state.get(i) or list(self._goal(i))
            p.save()
            if st[0] > 0:                                    # la ligne chantée s'avance (ancrée à gauche)
                s = 1.0 + self.ZOOM * _ease(st[0])
                oy = top + ln["h"] / 2
                p.translate(ln["rows"][0]["x"] if ln["rows"] else 26, oy)
                p.scale(s, s)
                p.translate(-(ln["rows"][0]["x"] if ln["rows"] else 26), -oy)
            if self.lines[i].dots:
                self._draw_dots(p, i, top, st, show, lay)
            else:
                for r in range(len(ln["rows"])):
                    self._draw_row(p, i, r, top + r * lay["row_h"], st, show, lay)
            p.restore()

    def _edge(self, y, h):
        """Fondu en haut et en bas : une rangée est déjà invisible quand elle touche le bord."""
        H = self.height()
        fade = max(40.0, H * 0.17)
        x = min(1.0, max(0.0, (min(y + h / 2, H - y - h / 2) - h * 0.45) / fade))
        return x * x * (3 - 2 * x)

    @staticmethod
    def _blit(p, pm, x, y, opacity):
        if opacity > 0.004:
            s = pm.devicePixelRatio()
            p.setOpacity(min(1.0, opacity))
            p.drawPixmap(QRectF(x, y, pm.width() / s, pm.height() / s), pm, QRectF(pm.rect()))

    def _draw_row(self, p, i, r, y, st, show, lay):
        emph, alpha, sharp = st
        pad, row = lay["pad"], lay["lines"][i]["rows"][r]
        edge = self._edge(y, lay["row_h"]) * show
        if edge <= 0.004:
            return
        x0, y0 = row["x"] - pad, y - pad
        lift = lay["px"] * self.LIFT if self._motion() else 0.0
        words = self.lines[i].words
        if i != self.cur or not self.synced or not words:
            y0 -= lift * emph                                # la ligne qui vient d'être chantée se repose
            if sharp < 1:                                    # flou → net en fondu
                far = abs(i - self.cur) >= 4 if self.cur >= 0 else i >= 3
                self._blit(p, self._pm(i, r, "soft2" if far else "soft1"), x0, y0, alpha * edge * (1 - sharp))
            if sharp > 0:
                self._blit(p, self._pm(i, r, "base"), x0, y0, alpha * edge * sharp)
            if emph > 0.02 and i < self.cur:
                self._blit(p, self._pm(i, r, "glow"), x0, y0, 0.55 * emph * edge)
            return
        # ---- ligne chantée
        t = self.t
        base = self._pm(i, r, "base")
        mine = [(px, pw, words[k][0], words[k][1]) for k, px, pw, _s in row["pieces"] if k < len(words)]
        breath = (0.88 + 0.12 * math.sin(time.perf_counter() * 2.4)) if self._motion() else 0.9
        if not mine or t <= mine[0][2]:                      # rangée pas encore commencée
            return self._blit(p, base, x0, y0, alpha * edge)
        if t >= mine[-1][3]:                                 # rangée finie : entière et claire
            self._blit(p, self._pm(i, r, "glow"), x0, y0 - lift, 0.62 * breath * edge)
            return self._blit(p, base, x0, y0 - lift, edge)
        reach, long = 0.0, 0.0
        for px, pw, t0, t1 in mine:
            if t >= t1:
                reach = px + pw
            else:
                if t > t0:
                    k = (t - t0) / max(0.01, t1 - t0)
                    reach = px + pw * k
                    if t1 - t0 > 0.7:                        # note tenue : la lueur monte avec elle
                        long = math.sin(math.pi * k) * min(1.0, (t1 - t0 - 0.7) / 0.8)
                break
        soft = lay["px"] * 0.55                              # bord fondu, sans aucune marche visible
        # 1) la rangée avec ses mots soulevés, dans le brouillon
        s = base.devicePixelRatio()
        if self._layer is None or self._layer.size() != base.size() or self._layer.devicePixelRatio() != s:
            self._layer = QPixmap(base.size())
            self._layer.setDevicePixelRatio(s)
        lyr = self._layer
        lyr.fill(Qt.transparent)
        q = QPainter(lyr)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        W, H = base.width() / s, base.height() / s
        for n, (px, pw, t0, t1) in enumerate(mine):
            up = lift * _ease((t - t0) / max(0.16, min(0.5, t1 - t0))) if t > t0 else 0.0
            a = 0.0 if n == 0 else pad + px
            b = W if n == len(mine) - 1 else pad + px + pw
            q.drawPixmap(QRectF(a, -up, b - a, H), base, QRectF(a * s, 0, (b - a) * s, base.height()))
        q.end()
        self._blit(p, lyr, x0, y0, alpha * edge)             # 2) tout le texte, estompé
        # 3) la partie déjà chantée : le même texte en clair, coupé par un dégradé
        q = QPainter(lyr)
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        g = QLinearGradient(pad + reach - soft * 0.35, 0, pad + reach + soft * 0.65, 0)
        g.setColorAt(0, QColor(0, 0, 0, 255))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        q.fillRect(QRectF(0, 0, W, H), QBrush(g))
        q.end()
        glow = self._pm(i, r, "glow")                        # lueur blanche, plus forte près du mot en cours
        gs = glow.devicePixelRatio()
        gl = QPixmap(glow.size())
        gl.setDevicePixelRatio(gs)
        gl.fill(Qt.transparent)
        q = QPainter(gl)
        q.drawPixmap(0, 0, glow)
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        g = QLinearGradient(pad + reach - lay["px"] * 5, 0, pad + reach + soft, 0)
        g.setColorAt(0, QColor(0, 0, 0, 150))
        g.setColorAt(0.8, QColor(0, 0, 0, 255))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        q.fillRect(QRectF(0, 0, glow.width() / gs, glow.height() / gs), QBrush(g))
        q.end()
        self._blit(p, gl, x0, y0 - lift * 0.6, (0.66 + 0.34 * long) * breath * (0.35 + 0.65 * emph) * edge)
        self._blit(p, lyr, x0, y0, edge)

    def _draw_dots(self, p, i, top, st, show, lay):
        """Intro ou pause sans chant : trois points qui respirent et se remplissent jusqu'à la reprise."""
        ln, px = self.lines[i], lay["px"]
        y, x = top + lay["row_h"] / 2, 26 + px * 0.2
        edge = self._edge(top, lay["row_h"]) * show
        on = i == self.cur
        p.setPen(Qt.NoPen)
        k = 1.0
        if on and self._motion():
            k = 1.0 + 0.10 * math.sin(time.perf_counter() * 2.6)
            k *= 1 - 0.75 * _ease(1 - max(0.0, ln.end - self.t) / 0.45)     # ils se referment juste avant le chant
        for n in range(3):
            a = st[1] * (0.0 if i < self.cur else 0.6)
            if on:
                t0, t1, _w = ln.words[n]
                a = 0.28 + 0.72 * min(1.0, max(0.0, (self.t - t0) / max(0.01, t1 - t0)))
            p.setOpacity(max(0.0, a * edge))
            p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(QPointF(x + n * px * 0.62 * k, y), px * 0.17 * k, px * 0.17 * k)
        p.setOpacity(1.0)

    def _draw_skeleton(self, p):
        """Recherche en cours : la forme des paroles à venir, traversée par un reflet."""
        W, H = self.width(), self.height()
        h = max(16.0, min(30.0, H / 18))
        phase = (time.perf_counter() * 0.75) % 1.6 - 0.3 if self._motion() else 0.5
        g = QLinearGradient((phase - 0.3) * W, 0, (phase + 0.3) * W, 0)
        g.setColorAt(0, QColor(255, 255, 255, 26))
        g.setColorAt(0.5, QColor(255, 255, 255, 66))
        g.setColorAt(1, QColor(255, 255, 255, 26))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        y = H * 0.18
        for k in (0.62, 0.48, 0.74, 0.40, 0.58, 0.66):
            if y + h > H * 0.9:
                break
            p.setOpacity(self._edge(y, h))
            p.drawRoundedRect(QRectF(26, y, (W - 52) * k, h), h * 0.36, h * 0.36)
            y += h * 2.1
        p.setOpacity(1.0)


# =========================================================================== spectre qui réagit à la musique
FPS_BANDS = 30          # images d'analyse par seconde
N_BANDS = 48            # bandes de fréquences (graves → aigus)
SPECTRUM_RATE = 22050


def spectrum_bands(pcm, sr=SPECTRUM_RATE):
    """Son mono int16 → (images, N_BANDS) uint8 : l'énergie de chaque bande, 30 fois par seconde.
    Calculé UNE fois par son (en arrière-plan) ; l'affichage ne fait ensuite que lire ce tableau."""
    import numpy as np
    x = np.asarray(pcm, dtype=np.float32) / 32768.0
    hop, win = sr // FPS_BANDS, 1024
    if len(x) < win + hop:
        return None
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::hop]
    freqs = np.fft.rfftfreq(win, 1.0 / sr)
    edges = np.geomspace(45, min(11000, sr / 2 - 1), N_BANDS + 1)
    lo = np.searchsorted(freqs, edges[:-1])
    hi = np.maximum(lo + 1, np.searchsorted(freqs, edges[1:]))
    window = np.hanning(win).astype(np.float32)
    out = np.empty((len(frames), N_BANDS), np.float32)
    for s in range(0, len(frames), 400):
        mag = np.abs(np.fft.rfft(frames[s:s + 400] * window, axis=1))
        for b in range(N_BANDS):
            out[s:s + 400, b] = mag[:, lo[b]:hi[b]].mean(axis=1)
    db = 20 * np.log10(out + 1e-6)
    ref = np.percentile(db, 97, axis=0)            # chaque bande sur sa propre échelle (les aigus bougent aussi)
    return (np.clip((db - (ref - 38)) / 38, 0, 1) ** 1.4 * 255).astype(np.uint8)


class SpectrumLoader(QObject):
    """Le spectre d'un son, sans attendre : les barres bougent dès le premier morceau décodé, puis le tableau s'allonge
    (décoder va bien plus vite que la musique). Gardé en mémoire et sur le disque ; celui du son suivant est préparé."""
    ready = Signal(str, object)   # id du titre, tableau (ou None) ; envoyé plusieurs fois, de plus en plus long
    _got = Signal(object)
    STEPS = (1, 4, 12, 35, 100, 280)            # secondes décodées à partir desquelles on montre ce qu'on a
    KEEP = 150                                  # fichiers gardés sur le disque (~100 Ko chacun)
    _mem = OrderedDict()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dec = None
        self.tid = None
        self.chunks = []
        self._size = self._step = self._shown = 0
        self._next, self._ahead = None, None    # son suivant à préparer, et qui s'en charge
        self._got.connect(self._on_bands)

    @staticmethod
    def _file(tid):
        return config.DATA_DIR / "cache" / "spectrum" / f"{tid}.bin"

    @classmethod
    def cached(cls, tid):
        import numpy as np
        if tid in cls._mem:
            cls._mem.move_to_end(tid)
            return cls._mem[tid]
        try:
            f = cls._file(tid)
            bands = np.frombuffer(zlib.decompress(f.read_bytes()), np.uint8).reshape(-1, N_BANDS)
            os.utime(f)
        except (OSError, ValueError, zlib.error):
            return None
        cls._remember(tid, bands)
        return bands

    @classmethod
    def _remember(cls, tid, bands):
        cls._mem[tid] = bands
        while len(cls._mem) > 12:
            cls._mem.popitem(last=False)

    @classmethod
    def _store(cls, tid, bands):
        try:
            f = cls._file(tid)
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(".tmp")
            tmp.write_bytes(zlib.compress(bands.tobytes(), 6))
            os.replace(tmp, f)
            old = sorted(f.parent.glob("*.bin"), key=lambda x: x.stat().st_mtime)[:-cls.KEEP]
            for x in old:
                x.unlink(missing_ok=True)
        except OSError:
            pass                                # disque plein : il sera recalculé la prochaine fois

    def load(self, tid, path, duration, following=None):
        from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat
        self.stop()
        self.tid, self._next = tid, following
        if not path or duration > 20 * 60 or not os.path.isfile(str(path)):   # mix > 20 min ou fichier absent
            return self.ready.emit(tid, None)
        bands = self.cached(tid)
        if bands is not None:
            self.ready.emit(tid, bands)
            return self._prepare()
        self._size = self._step = self._shown = 0
        dec = QAudioDecoder(self)
        fmt = QAudioFormat()
        fmt.setSampleRate(SPECTRUM_RATE)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.Int16)
        dec.setAudioFormat(fmt)
        dec.setSource(QUrl.fromLocalFile(str(path)))
        dec.bufferReady.connect(lambda: self._chunk(dec))
        dec.finished.connect(lambda: self._done(dec))
        dec.error.connect(lambda _e: self.ready.emit(tid, None) if dec is self.dec else None)
        self.dec = dec
        dec.start()

    def stop(self):
        self.chunks = []
        if self._ahead is not None:
            self._ahead.stop()
        dec, self.dec = self.dec, None
        if dec is not None:
            for sig in (dec.bufferReady, dec.finished, dec.error):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
            dec.stop()
            dec.setSource(QUrl())   # rend le fichier (Windows le verrouille sinon)
            dec.deleteLater()

    def _chunk(self, dec):
        if dec is not self.dec:
            return
        while dec.bufferAvailable():            # tout ce qui est prêt d'un coup : l'interface n'est pas ralentie
            data = read_pcm(dec)
            if not data:
                break
            self.chunks.append(data)
            self._size += len(data)
        if self._step < len(self.STEPS) and self._size >= self.STEPS[self._step] * SPECTRUM_RATE * 2:
            self._step += 1
            self._compute(False)

    def _done(self, dec):
        if dec is self.dec:
            self._compute(True)

    def _compute(self, last):
        chunks, tid = list(self.chunks), self.tid
        if last:
            self.stop()

        def work():
            import numpy as np
            try:
                bands = spectrum_bands(np.frombuffer(b"".join(chunks), dtype=np.int16))
            except Exception:
                bands = None
            if last and bands is not None:
                self._store(tid, bands)
            try:
                self._got.emit((tid, bands, last))
            except RuntimeError:
                pass                            # page fermée entre-temps
        threading.Thread(target=work, daemon=True).start()

    def _on_bands(self, got):
        tid, bands, last = got
        if last and bands is not None:
            self._remember(tid, bands)
        if tid != self.tid:                     # on est déjà passé à un autre son
            return
        n = 0 if bands is None else len(bands)
        if last or n > self._shown:
            self._shown = n
            self.ready.emit(tid, bands)
        if last:
            self._prepare()

    def _prepare(self):
        t, self._next = self._next, None
        if t and self.cached(t["id"]) is None:
            if self._ahead is None:
                self._ahead = SpectrumLoader(self)
            self._ahead.load(t["id"], t.get("path"), t.get("duration") or 0)


class CoverArt(QWidget):
    """La grande pochette : ombre douce, elle bat à peine avec les basses et recule un peu quand la musique est en
    pause. Changement de son : les deux pochettes se fondent."""
    PAD = 34                         # place de l'ombre autour de la pochette

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.level = 0.0             # énergie des basses, 0..1
        self._size = 0.95            # 0,95 en pause → 1 en lecture (ancrée en bas à gauche, au bord du titre)
        self._pm = self._old = None
        self._key = None
        self._t0 = 0.0
        self.setAttribute(Qt.WA_OpaquePaintEvent)   # dessine lui-même le fond

    def side(self):
        return max(10, min(self.width(), self.height()) - 2 * self.PAD)

    def _make(self, t, d, dpr):
        """Pochette arrondie + son ombre, en une seule image (rien à recalculer pendant l'animation)."""
        full = d + 2 * self.PAD
        img = QImage(int(full * dpr), int(full * dpr), QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rad = max(10.0, d * 0.05)
        p.drawImage(QRectF(0, 0, full, full), self._shadow(d, rad))
        clip = QPainterPath()
        r = QRectF(self.PAD, self.PAD, d, d)
        clip.addRoundedRect(r, rad, rad)
        src = gfx.track_cover(t, int(d * dpr), 0)
        p.setClipPath(clip)
        p.drawPixmap(r, src, QRectF(src.rect()))
        p.setClipping(False)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), rad, rad)
        p.end()
        return QPixmap.fromImage(img)

    def _shadow(self, d, rad):
        """Ombre portée vraiment floue (calculée en petit, puis agrandie en douceur)."""
        import numpy as np
        full = d + 2 * self.PAD
        n = 120
        s = n / full
        img = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0))
        p.scale(s, s)
        p.drawRoundedRect(QRectF(self.PAD + 4, self.PAD + 14, d - 8, d - 8), rad, rad)
        p.end()
        a = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes()).reshape(n, img.bytesPerLine())
        a = _gauss(a[:, 3:n * 4:4].astype(np.float32), 10 * s) * 0.42
        out = np.zeros((n, n, 4), np.uint8)
        out[:, :, 3] = a.astype(np.uint8)
        return QImage(out.tobytes(), n, n, n * 4, QImage.Format_ARGB32_Premultiplied).copy()

    def _cover_pm(self):
        t = self.page.m.player.current
        d, dpr = self.side(), self.devicePixelRatioF()
        key = (t["id"] if t else None, t.get("cover") if t else None, d, dpr)
        if self._pm is None or self._key != key:
            fade = self._pm is not None and self._key[2:] == key[2:] and self.page.view._motion()
            self._old = self._pm if fade else None
            self._t0 = time.perf_counter()
            self._pm, self._key = self._make(t, d, dpr), key
        return self._pm

    def step(self, bass, playing, dt):
        motion = self.page.view._motion()
        goal = 1.0 if playing or not motion else 0.95
        size = self._size + (goal - self._size) * (1 - math.exp(-dt * 7))
        level = bass if motion else 0.0
        if abs(size - self._size) > 0.0003 or abs(level - self.level) > 0.01 or self._old is not None:
            self._size, self.level = size, level
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        self.page.paint_bg(p, self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        pm = self._cover_pm()
        k = self._size * (1 + 0.014 * self.level)
        w = (self.side() + 2 * self.PAD) * k
        d = self.side() * (k - 1)
        r = QRectF(self.PAD * (1 - k) - max(0.0, d) / 2, self.height() - w - self.PAD * (1 - k) + max(0.0, d) / 2, w, w)
        p.drawPixmap(r, pm, QRectF(pm.rect()))
        if self._old is not None:
            a = 1 - _ease((time.perf_counter() - self._t0) / 0.45)
            if a <= 0.01:
                self._old = None
            else:
                p.setOpacity(a)
                p.drawPixmap(r, self._old, QRectF(self._old.rect()))


class SpectrumBars(QWidget):
    """Petite ligne de barres blanches sous le titre : le vrai spectre du son, graves à gauche, aigus à droite."""

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.bands = None
        self.levels = [0.0] * N_BANDS
        self.setFixedHeight(34)
        self.setAttribute(Qt.WA_OpaquePaintEvent)

    def set_bands(self, bands):
        self.bands = bands

    def bass(self):
        return sum(self.levels[:8]) / 8.0

    def step(self, t, playing, dt):
        """Les barres montent vite et redescendent doucement (comme un vrai vumètre)."""
        target = None
        if self.bands is not None and playing:
            i = int(t * FPS_BANDS)
            if 0 <= i < len(self.bands):
                target = self.bands[i]
        up, down = 1 - math.exp(-dt * 28), 1 - math.exp(-dt * 6)
        changed = False
        for b in range(N_BANDS):
            goal = (target[b] / 255.0) if target is not None else 0.0
            new = self.levels[b] + (goal - self.levels[b]) * (up if goal > self.levels[b] else down)
            changed = changed or abs(new - self.levels[b]) > 0.002
            self.levels[b] = new
        # l'analyse du son est à 30 images / s : redessiner une image sur deux suffit
        self._odd = not getattr(self, "_odd", False)
        if changed and self._odd:
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        self.page.paint_bg(p, self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255))
        W, H = self.width(), self.height()
        n = max(12, min(N_BANDS, int(W / 7)))
        pitch = W / n
        bw = min(3.5, pitch * 0.5)
        for k in range(n):
            a, b = int(k * N_BANDS / n), max(int(k * N_BANDS / n) + 1, int((k + 1) * N_BANDS / n))
            lvl = max(self.levels[a:b])
            if lvl < 0.03:                    # silence : aucune barre
                continue
            h = bw + lvl * (H - bw - 2)
            p.setOpacity(min(1.0, (lvl - 0.03) * 5) * (0.35 + 0.5 * lvl))
            p.drawRoundedRect(QRectF(k * pitch, H - 1 - h, bw, h), bw / 2, bw / 2)


# =========================================================================== couleurs de la pochette
_PAL = {}


def palette_from_cover(track, fallback, pm=None):
    """4 à 5 couleurs dominantes de la pochette (petit k-moyennes), rendues un peu plus vives et assez sombres
    pour que le texte blanc reste lisible. La première sert de fond."""
    key = (track["id"], track.get("cover")) if track else None
    if key in _PAL:
        return _PAL[key]
    import numpy as np
    cols = []
    if track:
        try:
            pm = pm.scaled(48, 48) if pm is not None else gfx.track_cover(track, 48, 0)
            img = pm.toImage().convertToFormat(QImage.Format_RGB888)
            w, h = img.width(), img.height()
            a = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes()).reshape(h, img.bytesPerLine())
            px = a[:, :w * 3].reshape(-1, 3).astype(np.float32)
            rng = np.random.default_rng(3)
            cent = px[rng.choice(len(px), 5, replace=False)]
            for _ in range(8):
                lab = np.argmin(((px[:, None, :] - cent[None]) ** 2).sum(-1), axis=1)
                for k in range(5):
                    m = px[lab == k]
                    if len(m):
                        cent[k] = m.mean(0)
            counts = np.bincount(lab, minlength=5)
            for k in np.argsort(-counts):
                if counts[k] < len(px) * 0.04:
                    continue
                c = QColor(int(cent[k][0]), int(cent[k][1]), int(cent[k][2]))
                hh, ss, vv = c.hsvHueF(), c.hsvSaturationF(), c.valueF()
                c = QColor.fromHsvF(max(0.0, hh), min(1.0, ss * 1.45 + 0.10), min(0.84, max(0.34, vv * 1.12)))
                cols.append(c)
            if cols:   # fond = la couleur la plus sombre ; les taches = les plus vives en premier
                base = min(cols, key=lambda c: c.valueF())
                rest = sorted((c for c in cols if c is not base), key=lambda c: -c.hsvSaturationF() * c.valueF())
                cols = [base] + rest
        except Exception:
            cols = []
    if len(cols) < 2:
        h = max(0.0, QColor(fallback).hsvHueF())
        cols = [QColor.fromHsvF(h, 0.55, 0.35), QColor.fromHsvF((h + 0.08) % 1, 0.6, 0.6),
                QColor.fromHsvF((h + 0.92) % 1, 0.5, 0.5)]
    while len(cols) < 5:
        cols.append(cols[len(cols) % 2])
    _PAL[key] = cols
    return cols


def blend_colors(old, new, mix):
    """Couleurs entre deux palettes (mix : 0 = l'ancienne, 1 = la nouvelle)."""
    if old is None or mix >= 1:
        return new
    k = mix * mix * (3 - 2 * mix)
    return [QColor(*(round(getattr(a, c)() * (1 - k) + getattr(b, c)() * k) for c in ("red", "green", "blue")))
            for a, b in zip(old, new)]


def mesh_image(cols, W, H, ph):
    """Grandes taches des couleurs de la pochette, mélangées et assombries (petite image, à agrandir)."""
    w = 200
    h = max(8, int(w * H / max(1, W)))
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(cols[0])
    q = QPainter(img)
    spots = ((0.18, 0.25, 0.80, 1), (0.88, 0.15, 0.75, 2), (0.72, 0.90, 0.85, 3), (0.12, 0.92, 0.70, 4),
             (0.50, 0.50, 0.50, 1))
    for n, (fx, fy, fr, ci) in enumerate(spots):
        c = QColor(cols[ci % len(cols)])
        x = w * (fx + 0.16 * math.sin(ph * (0.11 + n * 0.023) + n * 1.9))
        y = h * (fy + 0.18 * math.cos(ph * (0.09 + n * 0.031) + n * 0.7))
        g = QRadialGradient(QPointF(x, y), max(w, h) * fr * (0.9 + 0.1 * math.sin(ph * 0.2 + n)))
        for pos, a in ((0, 220), (0.35, 150), (0.7, 45), (1, 0)):      # décroissance douce, sans tache nette
            c.setAlpha(a)
            g.setColorAt(pos, c)
        q.fillRect(0, 0, w, h, g)
    q.fillRect(0, 0, w, h, QColor(8, 8, 12, 112))              # assez sombre pour que le blanc ressorte
    shade = QLinearGradient(0, 0, 0, h)
    shade.setColorAt(0, QColor(8, 8, 12, 40))
    shade.setColorAt(0.4, QColor(8, 8, 12, 0))
    shade.setColorAt(1, QColor(8, 8, 12, 120))
    q.fillRect(0, 0, w, h, shade)
    q.end()
    return img


# =========================================================================== page
def _fmt(ms):
    s = max(0, int(ms // 1000))
    return f"{s // 60}:{s % 60:02d}"


class _Panel(QFrame):
    """Petit panneau flottant (réglages des paroles), dessiné à la main : fond sombre, coins ronds."""

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(24, 24, 28))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 16, 16)

    def mousePressEvent(self, e):
        e.accept()                   # un clic dans le panneau ne le ferme pas


class KaraokePage(QWidget):
    got = Signal(str, object)
    COMPACT = 820                    # largeur sous laquelle la pochette passe en petit, au-dessus des paroles

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.tid = None
        self.data = {}
        self.offset = 0.0
        self.immersive = False
        self.setFocusPolicy(Qt.StrongFocus)     # pour recevoir Espace pendant le calage des paroles
        self.setMouseTracking(True)
        self._dirty = True
        self._last_pos = -1
        self._last_wall = time.perf_counter()
        self._clock = 0.0
        self._clock_wall = time.perf_counter()
        self._tick_wall = time.perf_counter()
        self._phase = 0.0            # dérive des couleurs du fond
        self._phase_drawn = 0.0      # phase utilisée pour peindre : ne change qu'avec un redessin COMPLET de la page
        self._bg_drawn = 0.0
        self._bg_cost = 0.0          # temps mesuré pour peindre le fond (grand écran : on le rafraîchit moins souvent)
        self._bg = self._bg_key = None
        self._cols = self._cols_from = self._cols_key = None
        self._cols_t0 = 0.0
        self._mix = 1.0              # fondu entre les couleurs de deux pochettes
        self._seeking = False
        self._tap = None             # calage en cours : {"texts": [...], "times": [...]}
        self.color = QColor(main.settings.colors["accent"])
        self.got.connect(self._on_got)
        self.spectrum = SpectrumLoader(self)
        self.spectrum.ready.connect(self._on_spectrum)

        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        root = self._root = QHBoxLayout()
        page.addLayout(root, 1)

        # ---- à gauche : grande pochette, titre, spectre
        self.left = QWidget()
        lv = QVBoxLayout(self.left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(0)
        lv.addStretch(1)
        self.art = CoverArt(self)
        lv.addWidget(self.art, 0, Qt.AlignHCenter)
        meta = self._meta = QVBoxLayout()            # aligné sur les bords de la pochette
        meta.setContentsMargins(CoverArt.PAD, 0, CoverArt.PAD, 0)
        meta.setSpacing(3)
        self.title = ElidedLabel("", "ktitle")
        self.artist = ArtistLabel("", "kartist")     # clic → page de l'artiste
        self.artist.artist_clicked.connect(main.show_artist)
        self.bars = SpectrumBars(self)
        meta.addWidget(self.title)
        meta.addWidget(self.artist)
        meta.addSpacing(10)
        meta.addWidget(self.bars)
        lv.addLayout(meta)
        lv.addStretch(1)
        root.addWidget(self.left)

        # ---- à droite : boutons discrets + paroles
        right = QVBoxLayout()
        right.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(6)
        self.mini = QWidget()                        # fenêtre étroite : petite pochette + titre
        ml = QHBoxLayout(self.mini)
        ml.setContentsMargins(26, 0, 0, 0)
        ml.setSpacing(12)
        self.mini_cover = QLabel()
        self.mini_cover.setFixedSize(48, 48)
        mt = QVBoxLayout()
        mt.setSpacing(0)
        self.mini_title = ElidedLabel("", "kmtitle")
        self.mini_artist = ArtistLabel("", "kartist")
        self.mini_artist.artist_clicked.connect(main.show_artist)
        mt.addStretch()
        mt.addWidget(self.mini_title)
        mt.addWidget(self.mini_artist)
        mt.addStretch()
        ml.addWidget(self.mini_cover)
        ml.addLayout(mt, 1)
        head.addWidget(self.mini, 1)
        self._head_gap = QWidget()
        head.addWidget(self._head_gap, 1)
        self.follow_btn = self._small_btn("Revenir à la ligne en cours", "", lambda: self.view.follow())
        self.follow_btn.hide()
        head.addWidget(self.follow_btn)
        self.tune_btn = self._icon_btn("Réglages des paroles", self._toggle_panel)
        self.full_btn = self._icon_btn("Plein écran (F11)", lambda: main.toggle_immersive())
        head.addWidget(self.tune_btn)
        head.addWidget(self.full_btn)
        right.addLayout(head)

        self.view = KaraokeView(self)
        self.view.seek_requested.connect(self._seek)
        self.view.manual_changed.connect(lambda on: self.follow_btn.setVisible(on and self.view.synced))
        right.addWidget(self.view, 1)
        self.empty = self._build_empty()
        right.addWidget(self.empty, 1)
        self.empty.hide()
        self.tapbar = self._build_tapbar()
        right.addWidget(self.tapbar)
        self.tapbar.hide()
        root.addLayout(right, 1)

        # ---- en bas : lecteur, seulement en plein écran (sinon celui de la fenêtre est déjà là)
        self.dock = self._build_dock()
        page.addWidget(self.dock)
        self.dock.hide()
        self.panel = self._build_panel()
        self.panel.hide()
        self._idle = QTimer(self, singleShot=True, interval=2600, timeout=self._sleep)

        self.timer = QTimer(self, interval=15, timeout=self._tick)
        self.timer.setTimerType(Qt.PreciseTimer)   # cadence régulière (le minuteur par défaut est approximatif)
        p = main.player
        p.track_changed.connect(self._on_track)
        p.playing_changed.connect(lambda _on: self._sync_buttons())
        p.position_changed.connect(self._on_position)
        p.duration_changed.connect(self._on_duration)
        main.vol.valueChanged.connect(self._on_main_volume)
        self.apply_theme()

    # ------------------------------------------------------------------ construction
    def _icon_btn(self, tip, slot):
        b = QPushButton()
        b.setObjectName("kicon")
        b.setFixedSize(36, 36)
        b.setIconSize(QSize(20, 20))
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(slot)
        return b

    def _small_btn(self, text, tip, slot, name="kbtn"):
        b = QPushButton(text)
        b.setObjectName(name)
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(slot)
        return b

    def _build_empty(self):
        """Message au milieu quand il n'y a pas de paroles : une icône, une phrase, et quoi faire."""
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(26, 0, 26, 46)
        v.setSpacing(8)
        v.addStretch(1)
        self.e_icon = QLabel()
        self.e_icon.setAlignment(Qt.AlignCenter)
        self.e_title = QLabel()
        self.e_title.setObjectName("ketitle")
        self.e_text = QLabel()
        self.e_text.setObjectName("ketext")
        for lb in (self.e_title, self.e_text):
            lb.setAlignment(Qt.AlignCenter)
            lb.setWordWrap(True)
        v.addWidget(self.e_icon)
        v.addSpacing(4)
        v.addWidget(self.e_title)
        v.addWidget(self.e_text)
        v.addSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch()
        self.paste_btn = self._small_btn("Ajouter les paroles",
                                         "Aucun service n'a les paroles de ce son : colle-les (depuis n'importe "
                                         "quel site), puis cale-les sur le son", self._paste_lyrics, "kmain")
        self.retry_btn = self._small_btn("Chercher à nouveau", "Chercher à nouveau les paroles de ce son",
                                         lambda: self._load(force=True))
        row.addWidget(self.paste_btn)
        row.addWidget(self.retry_btn)
        row.addStretch()
        v.addLayout(row)
        v.addStretch(1)
        return w

    def _build_tapbar(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(26, 0, 0, 0)
        h.setSpacing(8)
        self.tap_lbl = ElidedLabel("", "ktap")
        h.addWidget(self.tap_lbl, 1)
        h.addWidget(self._small_btn("Ligne suivante", "Espace", self._tap_mark, "kmain"))
        h.addWidget(self._small_btn("Annuler la dernière", "Retour arrière", self._tap_undo))
        h.addWidget(self._small_btn("Arrêter", "Échap", lambda: self._tap_stop(save=False)))
        return w

    def _build_dock(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(40, 4, 40, 22)
        v.setSpacing(4)
        seek = QHBoxLayout()
        seek.setSpacing(12)
        self.t_cur, self.t_tot = QLabel("0:00"), QLabel("0:00")
        for lb, al in ((self.t_cur, Qt.AlignRight), (self.t_tot, Qt.AlignLeft)):
            lb.setObjectName("ktime")
            lb.setMinimumWidth(44)
            lb.setAlignment(al | Qt.AlignVCenter)
        self.seek_sl = ClickSlider()
        self.seek_sl.setFocusPolicy(Qt.NoFocus)
        self.seek_sl.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.seek_sl.sliderReleased.connect(self._seek_release)
        self.seek_sl.sliderMoved.connect(lambda v: self.t_cur.setText(_fmt(v)))
        seek.addWidget(self.t_cur)
        seek.addWidget(self.seek_sl, 1)
        seek.addWidget(self.t_tot)
        v.addLayout(seek)
        row = QHBoxLayout()
        row.setSpacing(16)
        side = 190                                   # même largeur à gauche et à droite : boutons bien au centre
        row.addSpacing(side)
        row.addStretch()
        self.b_shuffle = self._icon_btn("Aléatoire", lambda: (self.m._toggle_shuffle(), self._sync_buttons()))
        self.b_prev = self._icon_btn("Précédent", self.m.player.prev)
        self.b_play = QPushButton()
        self.b_play.setObjectName("kplay")
        self.b_play.setFixedSize(46, 46)
        self.b_play.setIconSize(QSize(20, 20))
        self.b_play.setCursor(Qt.PointingHandCursor)
        self.b_play.setFocusPolicy(Qt.NoFocus)
        self.b_play.setToolTip("Lecture / Pause")
        self.b_play.clicked.connect(self.m.toggle_play)
        self.b_next = self._icon_btn("Suivant", lambda: self.m.player.next())
        self.b_repeat = self._icon_btn("Répéter", lambda: (self.m._cycle_repeat(), self._sync_buttons()))
        for b in (self.b_shuffle, self.b_prev, self.b_play, self.b_next, self.b_repeat):
            row.addWidget(b)
        row.addStretch()
        vol = QWidget()
        vol.setFixedWidth(side - 16)
        vh = QHBoxLayout(vol)
        vh.setContentsMargins(0, 0, 0, 0)
        vh.setSpacing(8)
        self.vol_icon = QLabel()
        self.vol_icon.setFixedSize(18, 18)
        self.vol_sl = ClickSlider()                  # pas de molette sur le volume : elle le changeait par erreur
        self.vol_sl.setFocusPolicy(Qt.NoFocus)
        self.vol_sl.setRange(0, 100)
        self.vol_sl.valueChanged.connect(lambda v: self.m.vol.setValue(v))
        vh.addWidget(self.vol_icon)
        vh.addWidget(self.vol_sl, 1)
        row.addWidget(vol)
        v.addLayout(row)
        return w

    def _build_panel(self):
        """Réglages des paroles (bouton en haut à droite) : taille du texte, décalage, autres paroles…"""
        w = _Panel(self)
        v = QVBoxLayout(w)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(10)
        self.info = QLabel()
        self.info.setObjectName("kinfo")
        v.addWidget(self.info)

        def line(text, *widgets):
            box = QWidget()
            h = QHBoxLayout(box)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(6)
            lb = QLabel(text)
            lb.setObjectName("klabel")
            h.addWidget(lb)
            h.addSpacing(18)
            h.addStretch()
            for x in widgets:
                h.addWidget(x)
            v.addWidget(box)
            return box

        self.size_btns = []
        for n, name in enumerate(("Petite", "Moyenne", "Grande")):
            b = self._small_btn(name, "", lambda _=False, k=n: self._set_size(k), "kseg")
            b.setCheckable(True)
            self.size_btns.append(b)
        line("Taille du texte", *self.size_btns)
        self.minus = self._small_btn("−", "Paroles en retard : les afficher plus tôt (−0,25 s)", lambda: self._shift(0.25))
        self.off_lbl = QLabel()
        self.off_lbl.setObjectName("klabel")
        self.off_lbl.setAlignment(Qt.AlignCenter)
        self.off_lbl.setMinimumWidth(64)
        self.plus = self._small_btn("+", "Paroles en avance : les afficher plus tard (+0,25 s)", lambda: self._shift(-0.25))
        self.off_row = line("Décalage", self.minus, self.off_lbl, self.plus)
        self.tap_btn = self._small_btn("Caler les paroles",
                                       "Ces paroles ne sont pas minutées : le son repart du début et tu appuies sur "
                                       "Espace au début de chaque ligne. Ensuite, le karaoké les suit mot à mot.",
                                       self._tap_start, "kmain")
        self.reload = self._small_btn("Autres paroles", "Chercher à nouveau les paroles de ce son",
                                      lambda: self._load(force=True))
        self.paste2 = self._small_btn("Coller des paroles", "Remplacer les paroles de ce son par les tiennes",
                                      self._paste_lyrics)
        v.addSpacing(2)
        for b in (self.tap_btn, self.reload, self.paste2):
            v.addWidget(b)
        return w

    def apply_theme(self):
        # look fixe, façon Apple Music (texte blanc sur les couleurs de la pochette), quel que soit le thème de 4tafy
        self.setStyleSheet(
            "QLabel{background:transparent;color:#ffffff}"
            "QLabel#ktitle{font-size:22px;font-weight:800}"
            "QLabel#kmtitle{font-size:15px;font-weight:700}"
            "QLabel#kartist{color:rgba(255,255,255,0.72);font-size:14px;font-weight:500}"
            "QLabel#kinfo{color:rgba(255,255,255,0.55);font-size:12px}"
            "QLabel#klabel{font-size:13px;font-weight:500}"
            "QLabel#ktime{color:rgba(255,255,255,0.7);font-size:12px}"
            "QLabel#ktap{font-size:13px;font-weight:600}"
            "QLabel#ketitle{font-size:22px;font-weight:700}"
            "QLabel#ketext{color:rgba(255,255,255,0.72);font-size:14px}"
            "QPushButton#kicon{background:transparent;border:none;border-radius:18px;padding:0}"
            "QPushButton#kicon:hover{background:rgba(255,255,255,0.14)}"
            "QPushButton#kplay{background:#ffffff;border:none;border-radius:23px;padding:0}"
            "QPushButton#kplay:hover{background:rgba(255,255,255,0.88)}"
            "QPushButton#kbtn,QPushButton#kseg{background:rgba(255,255,255,0.11);color:#ffffff;border:none;"
            "border-radius:9px;padding:7px 12px;font-size:13px;font-weight:600}"
            "QPushButton#kbtn:hover,QPushButton#kseg:hover{background:rgba(255,255,255,0.20)}"
            "QPushButton#kmain,QPushButton#kseg:checked{background:#ffffff;color:#141416;border:none;"
            "border-radius:9px;padding:7px 14px;font-size:13px;font-weight:600}"
            "QPushButton#kmain:hover{background:rgba(255,255,255,0.88)}"
            "QSlider{background:transparent}"
            "QSlider::groove:horizontal{height:4px;background:rgba(255,255,255,0.22);border-radius:2px;border:none}"
            "QSlider::sub-page:horizontal{background:rgba(255,255,255,0.92);border-radius:2px}"
            "QSlider::add-page:horizontal{background:transparent}"
            "QSlider::handle:horizontal{background:#ffffff;width:12px;height:12px;margin:-4px 0;border-radius:6px;"
            "border:none}")
        self.tune_btn.setIcon(gfx.icon("sliders", "#ffffff"))
        self.full_btn.setIcon(gfx.icon("close" if self.immersive else "expand", "#ffffff"))
        self.e_icon.setPixmap(gfx.icon("mic", "#ffffff", 96).pixmap(QSize(46, 46), self.devicePixelRatioF()))
        self.view.relayout()
        self._update_color()
        self._sync_buttons()
        self._header()
        self._set_size(int(self.m.settings["lyrics_size"]), save=False)

    def _update_color(self):
        """Couleurs du fond = celles de la pochette ; au changement de son, elles se fondent dans les nouvelles."""
        t = self.m.player.current
        self.color = cover_color(t, self.m.settings.colors["accent"])
        key = (t["id"] if t else None, t.get("cover") if t else None, self.color.rgb())
        if key != self._cols_key:
            blend = self._cols is not None and self.isVisible() and self.view._motion()
            self._cols_from = self._mixed() if blend else None
            self._cols, self._cols_key = palette_from_cover(t, self.color), key
            self._cols_t0 = time.perf_counter()
            self._mix = 0.0 if blend else 1.0
        self.update()

    # ------------------------------------------------------------------ tailles
    def resizeEvent(self, e):
        self._arrange()
        super().resizeEvent(e)

    def _arrange(self):
        W, H = self.width(), self.height()
        compact = W < self.COMPACT
        self.left.setVisible(not compact)
        self.mini.setVisible(compact)
        self._head_gap.setVisible(not compact)
        pad = CoverArt.PAD
        if compact:
            self._root.setContentsMargins(4, 12, 16, 10)
            self._root.setSpacing(0)
        else:
            room = H - (110 if self.immersive else 0)
            side = int(max(150, min(W * 0.33, room - 170, 520)))    # titre + artiste + spectre : 170 px
            self.art.setFixedSize(side + 2 * pad, side + 2 * pad)
            self.left.setFixedWidth(side + 2 * pad)
            self._root.setContentsMargins(max(6, int(W * 0.035) - pad + 14), 12, 18, 12)
            self._root.setSpacing(max(0, int(W * 0.045) - pad))
        self._place_panel()

    def _place_panel(self):
        if not self.panel.isVisible():
            return
        self.panel.adjustSize()
        b = self.tune_btn.mapTo(self, QPoint(self.tune_btn.width(), self.tune_btn.height() + 6))
        self.panel.move(max(8, min(b.x(), self.width() - 12) - self.panel.width()), b.y())
        self.panel.raise_()

    def _toggle_panel(self):
        if self.panel.isVisible():
            return self.close_panel()
        self._header()
        self.panel.show()
        self._place_panel()
        from .anim import fade_in
        fade_in(self.panel, 140)

    def close_panel(self):
        """Renvoie True si le panneau était ouvert."""
        was = self.panel.isVisible()
        self.panel.hide()
        return was

    def mousePressEvent(self, e):
        self.close_panel()
        super().mousePressEvent(e)

    def _set_size(self, k, save=True):
        for n, b in enumerate(self.size_btns):
            b.setChecked(n == k)
        if save:
            self.m.settings["lyrics_size"] = k
            self.m.settings.save()
            self.view.relayout()

    # ------------------------------------------------------------------ plein écran
    def set_immersive(self, on):
        """Appelé par la fenêtre (F11) : lecteur en bas de page, tout s'efface quand la souris ne bouge plus."""
        self.immersive = on
        self.close_panel()
        self.full_btn.setIcon(gfx.icon("close" if on else "expand", "#ffffff"))
        self.full_btn.setToolTip("Quitter le plein écran (Échap)" if on else "Plein écran (F11)")
        app = QApplication.instance()
        pol = self.dock.sizePolicy()
        pol.setRetainSizeWhenHidden(on)              # le lecteur s'efface sans faire bouger les paroles
        self.dock.setSizePolicy(pol)
        self.dock.setVisible(on)
        if on:
            app.installEventFilter(self)
            self._idle.start()
        else:
            app.removeEventFilter(self)
            self._idle.stop()
            self._wake()
        self._arrange()
        self._sync_buttons()

    def eventFilter(self, obj, e):
        if self.immersive and e.type() in (QEvent.MouseMove, QEvent.MouseButtonPress, QEvent.KeyPress):
            self._wake()
            self._idle.start()
        return False

    def _chrome(self):
        return (self.dock, self.tune_btn, self.full_btn) if self.immersive else (self.tune_btn, self.full_btn)

    def _wake(self):
        if not getattr(self, "_asleep", False):
            return
        self._asleep = False
        self.unsetCursor()
        from .anim import fade_in
        for w in self._chrome():
            w.show()
            fade_in(w, 160)

    def _sleep(self):
        if not self.immersive or self.panel.isVisible() or self._tap is not None or self._seeking:
            return self._idle.start() if self.immersive else None
        self._asleep = True
        self.view.setCursor(Qt.BlankCursor)
        self.setCursor(Qt.BlankCursor)
        from .anim import fade_out
        for w in self._chrome():
            pol = w.sizePolicy()
            pol.setRetainSizeWhenHidden(True)
            w.setSizePolicy(pol)
            fade_out(w, 320)

    # ------------------------------------------------------------------ lecteur du plein écran
    def _sync_buttons(self):
        p = self.m.player
        on, off = "#ffffff", "#8effffff"
        self.b_play.setIcon(gfx.icon("pause" if p.is_playing() else "play", "#111111"))
        self.b_prev.setIcon(gfx.icon("prev", "#ffffff"))
        self.b_next.setIcon(gfx.icon("next", "#ffffff"))
        self.b_shuffle.setIcon(gfx.icon("shuffle", on if p.shuffle else off))
        self.b_repeat.setIcon(gfx.icon("repeat_one" if p.repeat == 2 else "repeat", on if p.repeat else off))
        self._on_main_volume(self.m.vol.value())

    def _on_main_volume(self, v):
        if self.vol_sl.value() != v:
            self.vol_sl.blockSignals(True)
            self.vol_sl.setValue(v)
            self.vol_sl.blockSignals(False)
        name = "volume_mute" if v == 0 or self.m.player.is_muted() else ("volume_low" if v < 50 else "volume")
        self.vol_icon.setPixmap(gfx.icon(name, "#dddddd").pixmap(QSize(18, 18), self.devicePixelRatioF()))

    def _on_position(self, ms):
        if not self._seeking and self.isVisible():
            self.seek_sl.blockSignals(True)
            self.seek_sl.setValue(ms)
            self.seek_sl.blockSignals(False)
            self.t_cur.setText(_fmt(ms))

    def _on_duration(self, ms):
        self.seek_sl.setRange(0, max(0, ms))
        self.t_tot.setText(_fmt(ms))

    def _seek_release(self):
        self._seeking = False
        self.m.player.seek(self.seek_sl.value())
        self._clock_reset()

    # ------------------------------------------------------------------ cycle de vie
    def showEvent(self, e):
        super().showEvent(e)
        self._arrange()
        if self._dirty or (self.m.player.current_id != self.tid):
            self._load()
        self._on_duration(self.m.player.mp.duration())
        self._on_position(self.m.player.mp.position())
        self._sync_buttons()
        self.view._last = self._tick_wall = time.perf_counter()
        self.timer.start()

    def hideEvent(self, e):
        self.timer.stop()
        self.close_panel()
        super().hideEvent(e)

    def _on_track(self, _t):
        if self._tap is not None and (not self.m.player.current or self.m.player.current_id != self.tid):
            self._tap_stop(save=False)
        self._dirty = True
        if self.isVisible():
            self._load()

    def _on_spectrum(self, tid, bands):
        if tid == self.tid:
            self.bars.set_bands(bands)

    # ------------------------------------------------------------------ paroles
    def _load(self, force=False):
        t = self.m.player.current
        self._dirty = False
        self.tid = t["id"] if t else None
        self.offset = 0.0
        self.data = {}
        self._update_color()
        self._header()
        self.bars.set_bands(None)
        if not t:
            self.spectrum.stop()
            self._say("note", "Rien en lecture", "Lance une musique pour chanter avec ses paroles.")
            return
        self.spectrum.load(t["id"], t.get("path"), t.get("duration") or 0, self.m.player.next_track())
        self._show_lines([], False, loading=True)

        def work(track=dict(t)):
            try:
                d = L.load(track, force, lib=self.m.lib)
            except Exception as e:
                d = {"error": str(e)}
            self.got.emit(track["id"], d or {})

        threading.Thread(target=work, daemon=True).start()

    def _on_got(self, tid, d):
        if tid != self.tid:
            return
        t = self.m.lib.get(tid) or {}
        self._got_tid = tid
        self.data = d
        self.offset = float(d.get("_offset", 0.0))
        title = (t.get("query") or {}).get("title") or t.get("title", "")
        lines = L.parse(d.get("syncedLyrics"), t.get("duration") or 0, d.get("duration") or 0, title,
                        rescale=bool(d.get("_rescale")))
        plain = L.plain_lines(d.get("plainLyrics")) if not lines else []
        self._clock_reset()
        if d.get("instrumental"):
            self._say("note", "Morceau instrumental", "Pas de paroles à chanter sur ce son.", retry=True)
        elif lines:
            self.view.t = self._now()
            self._show_lines(lines, True)
        elif plain:
            self._show_lines(plain, False)
        elif "error" in d:
            self._say("mic", "Connexion impossible", "Le service de paroles ne répond pas. Vérifie ta connexion.",
                      retry=True)
        else:
            self._say("mic", "Pas encore de paroles", "Aucun service n'a les paroles de ce son. Colle-les, puis "
                      "cale-les sur la musique.", paste=True, retry=True)
        self._header()

    def _show_lines(self, lines, synced, loading=False, keep=False):
        self.empty.hide()
        self.view.show()
        self.view.set_lines(lines, synced, loading=loading, keep=keep)

    def _say(self, icon, title, text, paste=False, retry=False):
        """Pas de paroles à afficher : message au milieu, avec les boutons utiles."""
        from .i18n import tr
        self.view.set_lines([], False)
        self.view.hide()
        self.e_icon.setPixmap(gfx.icon(icon, "#ffffff", 96).pixmap(QSize(46, 46), self.devicePixelRatioF()))
        self.e_title.setText(tr(title))
        self.e_text.setText(tr(text))
        self.paste_btn.setVisible(paste)
        self.retry_btn.setVisible(retry)
        self.empty.show()

    def _shift(self, delta):
        self.offset = round(self.offset + delta, 2)
        self._header()
        if self.tid and self.data and "error" not in self.data:
            self.data["_offset"] = self.offset
            try:
                L.CACHE_DIR.mkdir(parents=True, exist_ok=True)
                (L.CACHE_DIR / f"{self.tid}.json").write_text(json.dumps(self.data, ensure_ascii=False),
                                                              encoding="utf-8")
            except OSError:
                pass

    def _seek(self, s):
        self.m.player.seek(int((s - self.offset) * 1000))
        self._clock_reset()

    def _header(self):
        """Titre, artiste, et ce que le panneau de réglages propose pour ce son."""
        t = self.m.player.current
        for lb in (self.title, self.mini_title):
            lb.set_full(t["title"] if t else "Rien en lecture")
        for lb in (self.artist, self.mini_artist):
            lb.set_artist(t.get("artist", "") if t else "")
        ck = (t["id"], t.get("cover")) if t else None
        if ck != getattr(self, "_mini_key", 0):
            self._mini_key = ck
            self.mini_cover.setPixmap(gfx.track_cover(t, 48, 8))
        lines, synced = bool(self.view.lines), self.view.synced and bool(self.view.lines)
        if synced:
            by_word = any("<" in ln for ln in (self.data.get("syncedLyrics") or "").splitlines()[:5])
            kind = "Paroles mot à mot" if by_word else "Paroles synchronisées"
        else:
            kind = "Paroles sans minutage : elles défilent avec le son" if lines else "Pas de paroles pour ce son"
        from .i18n import tr
        self.info.setText(tr(kind))
        tapping = self._tap is not None
        self.off_row.setVisible(bool(synced) and not tapping)
        self.reload.setVisible(bool(t) and not tapping)
        self.paste2.setVisible(bool(t) and not tapping)
        self.tap_btn.setVisible(lines and not synced and not tapping)
        self.tapbar.setVisible(tapping)
        if tapping:
            k, n = len(self._tap["times"]), len(self._tap["texts"])
            self.tap_lbl.set_full(tr("Calage") + f" {k} / {n} · " + tr("Espace au début de chaque ligne"))
        shown = -self.offset                         # affiché comme on le lit : − = plus tôt, + = plus tard
        from . import i18n
        txt = f"{shown:+.2f} s".replace("-", "−") if shown else "0.00 s"
        self.off_lbl.setText(txt if i18n.LANG == "en" else txt.replace(".", ","))
        self._place_panel()

    # ------------------------------------------------------------------ calage des paroles à la main
    def _paste_lyrics(self):
        """Paroles collées à la main (aucun service ne les a) : gardées pour ce son, prêtes à être calées."""
        if not self.tid:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Ajouter les paroles")
        lay = QVBoxLayout(dlg)
        info = QLabel("Colle les paroles du son, une ligne par phrase. Ensuite, « Caler les paroles » les met en "
                      "rythme : Espace au début de chaque ligne.")
        info.setWordWrap(True)
        lay.addWidget(info)
        edit = QPlainTextEdit()
        edit.setMinimumSize(420, 300)
        lay.addWidget(edit)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(dlg.accept)
        box.rejected.connect(dlg.reject)
        lay.addWidget(box)
        if dlg.exec() != QDialog.Accepted:
            return
        lines = [ln.strip() for ln in edit.toPlainText().splitlines() if ln.strip()
                 and not (ln.strip().startswith("[") and ln.strip().endswith("]"))]
        if not lines:
            return
        self.data = {"plainLyrics": "\n".join(lines), "source": "manuel"}
        try:
            L.CACHE_DIR.mkdir(parents=True, exist_ok=True)
            (L.CACHE_DIR / f"{self.tid}.json").write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        self._on_got(self.tid, self.data)

    def _tap_start(self):
        texts = [ln.text for ln in self.view.lines if ln.text and not ln.dots]
        if not texts or not self.tid:
            return
        self._tap = {"texts": texts, "times": []}
        self.close_panel()
        self.offset = 0.0
        self.m.player.seek(0)
        if not self.m.player.is_playing():
            self.m.player.toggle()
        self._clock_reset()
        self._tap_show()
        self.setFocus(Qt.OtherFocusReason)

    def _tap_now(self):
        return max(0.0, self._now() - self.offset)

    def _tap_mark(self):
        tp = self._tap
        if tp is None:
            return
        times = tp["times"]
        t = self._tap_now()
        if times and t <= times[-1] + 0.05:
            return                       # deux appuis trop rapprochés
        times.append(t)
        if len(times) >= len(tp["texts"]):
            self._tap_stop(save=True)
        else:
            self._tap_show()
        self.setFocus(Qt.OtherFocusReason)

    def _tap_undo(self):
        if self._tap and self._tap["times"]:
            self._tap["times"].pop()
            self._tap_show()

    @staticmethod
    def _lrc_stamp(t):
        return f"[{int(t // 60):02d}:{t % 60:05.2f}]"

    def _tap_show(self):
        """Lignes déjà calées (le karaoké les suit) + les suivantes, en attente."""
        tp = self._tap
        lrc = "\n".join(self._lrc_stamp(t) + txt for t, txt in zip(tp["times"], tp["texts"]))
        lines = L.parse(lrc) if lrc else []
        far = 10 ** 6
        lines += [L.Line(far + i, far + i + 1, txt, []) for i, txt in enumerate(tp["texts"][len(tp["times"]):])]
        self._show_lines(lines, True, keep=len(tp["times"]) > 0)
        self._header()

    def _tap_stop(self, save):
        tp, self._tap = self._tap, None
        if save and tp and len(tp["times"]) == len(tp["texts"]) and self.tid:
            lrc = "\n".join(self._lrc_stamp(t) + txt for t, txt in zip(tp["times"], tp["texts"]))
            t = self.m.lib.get(self.tid) or {}
            self.data = dict(self.data, syncedLyrics=lrc, duration=t.get("duration") or 0, _tapped=True)
            self.data.pop("_rescale", None)
            try:
                L.CACHE_DIR.mkdir(parents=True, exist_ok=True)
                (L.CACHE_DIR / f"{self.tid}.json").write_text(json.dumps(self.data, ensure_ascii=False),
                                                              encoding="utf-8")
            except OSError:
                pass
            self.m.toast("Paroles calées : le karaoké les suit maintenant")
            self._on_got(self.tid, self.data)
        elif self.tid:
            self._on_got(self.tid, self.data)          # arrêt : on revient aux paroles telles qu'elles étaient

    def event(self, e):
        # pendant le calage, Espace sert à marquer les lignes (et non à mettre en pause)
        # (getattr : Qt envoie déjà des événements pendant la construction de la page)
        if getattr(self, "_tap", None) is not None and e.type() == QEvent.ShortcutOverride and \
                e.key() in (Qt.Key_Space, Qt.Key_Backspace, Qt.Key_Escape):
            e.accept()
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        if getattr(self, "_tap", None) is not None:
            if e.key() == Qt.Key_Space:
                self._tap_mark()
                return
            if e.key() == Qt.Key_Backspace:
                self._tap_undo()
                return
            if e.key() == Qt.Key_Escape:
                self._tap_stop(save=False)
                return
        super().keyPressEvent(e)

    # ------------------------------------------------------------------ horloge lissée
    def _clock_reset(self):
        self._last_pos = -1
        self._clock = self.m.player.mp.position() / 1000.0
        self._clock_wall = time.perf_counter()

    def _now(self):
        """Position du son (s), avançant régulièrement 60 fois / s. Le lecteur ne donne sa position que par
        à-coups : on avance avec l'horloge de l'ordinateur et on se recale doucement sur le lecteur."""
        mp = self.m.player.mp
        pos = mp.position()
        wall = time.perf_counter()
        playing = self.m.player.is_playing()
        if pos != self._last_pos:
            self._last_pos, self._last_wall = pos, wall
        player_t = (pos + (min(400.0, (wall - self._last_wall) * 1000.0) if playing else 0.0)) / 1000.0
        if not playing:
            self._clock = player_t
        else:
            self._clock += wall - self._clock_wall
            drift = player_t - self._clock
            if abs(drift) > 0.35:     # saut (déplacement dans le son, changement de titre) : on se recale
                self._clock = player_t
            else:                      # petit écart : rattrapé en douceur, sans retour en arrière visible
                self._clock += drift * 0.06
        self._clock_wall = wall
        return self._clock + self.offset

    def _tick(self):
        now = time.perf_counter()
        dt, self._tick_wall = min(0.05, now - self._tick_wall), now
        t = self._now()
        playing = self.m.player.is_playing()
        self.view.set_time(t)
        dur = self.m.player.mp.duration() / 1000 or ((self.m.player.current or {}).get("duration") or 0)
        self.view.frac = min(1.0, max(0.0, t / dur)) if dur else 0.0
        from .fx import STATE
        blending = self._mix < 1
        if (STATE["motion"] and playing) or blending:
            # le fond dérive lentement (20 fois / s au plus ; moins sur un très grand écran, pour garder les paroles
            # à 60 images / s)
            if playing:
                self._phase += dt
            if now - self._bg_drawn > max(0.033 if blending else 0.05, self._bg_cost * 7):
                self._bg_drawn = now
                self._phase_drawn = round(self._phase, 3)   # toute la page passe à la nouvelle phase ensemble
                self._mix = min(1.0, (now - self._cols_t0) / 0.9) if blending else 1.0
                self.update()
        self.view.step(playing)
        if self.left.isVisible():
            self.bars.step(t - self.offset, playing, dt)   # le spectre suit le son, pas le décalage des paroles
            self.art.step(self.bars.bass(), playing, dt)

    def paintEvent(self, _e):
        p = QPainter(self)
        self.paint_bg(p, self)

    # ------------------------------------------------------------------ fond vivant aux couleurs de la pochette
    def paint_bg(self, p, widget):
        """Peint le fond sous `widget` : de grandes taches des couleurs de la pochette qui se mélangent et
        dérivent lentement (comme Apple Music). Agrandi une fois par phase, puis simplement recopié."""
        dpr = self.devicePixelRatioF()
        key = (self.width(), self.height(), dpr, self._phase_drawn, self._mix, self._cols_key)
        if self._bg is None or self._bg_key != key:
            t0 = time.perf_counter()
            img = self._mesh_image()
            pm = QPixmap(max(1, int(self.width() * dpr)), max(1, int(self.height() * dpr)))
            q = QPainter(pm)
            q.setRenderHint(QPainter.SmoothPixmapTransform)
            q.drawImage(QRectF(0, 0, pm.width(), pm.height()), img)
            q.end()
            pm.setDevicePixelRatio(dpr)
            self._bg, self._bg_key = pm, key
            self._bg_cost = time.perf_counter() - t0
        off = widget.mapTo(self, QPoint(0, 0)) if widget is not self else QPoint(0, 0)
        p.drawPixmap(-off.x(), -off.y(), self._bg)

    def _mixed(self):
        """Couleurs affichées en ce moment (pendant le fondu : entre l'ancienne pochette et la nouvelle)."""
        return blend_colors(self._cols_from, self._cols, self._mix)

    def _mesh_image(self):
        return mesh_image(self._mixed(), self.width(), self.height(), self._phase_drawn)

    def sizeHint(self):
        return QSize(900, 600)
