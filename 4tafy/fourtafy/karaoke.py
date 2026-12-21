"""Mode KARAOKÉ (bouton micro de la barre de lecture), façon Apple Music :
- à gauche, la pochette ronde entourée d'un anneau qui bouge avec la musique (vrai spectre du son), le titre,
  la barre de progression, les boutons et le volume ;
- à droite, les paroles alignées à gauche ; la ligne chantée s'éclaire mot par mot (blanc + halo de la couleur
  de la pochette) ;
- derrière, la pochette en grand, très floue.

Clic sur une ligne = on saute à ce moment du son. Molette = défilement libre quelques secondes.
Décalage réglable (mémorisé pour chaque son) si les paroles sont en avance / en retard.

FLUIDITÉ : chaque ligne est dessinée UNE fois dans des images en mémoire (texte, couleur, halo) ; à chaque
image (60 / s) on ne fait que les recopier, en ne redessinant que la ligne en cours (tout l'écran seulement
pendant le défilement). L'horloge est lissée pour que le remplissage avance sans à-coups.
"""
import json
import math
import threading
import time

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF,
                           QImage, QPixmap, QRadialGradient, QTransform)
from PySide6.QtCore import QObject
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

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
class KaraokeView(QWidget):
    seek_requested = Signal(float)   # secondes

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.lines = []
        self.synced = False
        self.message = ""
        self.t = 0.0
        self.cur = -1
        self._lay = None             # mise en page en cache
        self._lay_key = None
        self._pix = {}               # images des lignes : (ligne, « base » / « fill » / « glow ») -> QPixmap
        self.scroll = 0.0
        self._manual = None          # défilement à la molette (temporaire)
        self._manual_until = 0.0
        self._last = time.perf_counter()
        self._drawn_cur = None
        self._drawn_t = None
        self.color = QColor("#fa2d48")
        self._emph = {}              # ligne -> 0..1 : mise en avant (grossit un peu quand elle devient la ligne chantée)
        self._ls = {}                # ligne -> son propre défilement : les lignes suivent avec un léger retard (vague)
        self._lift = {}              # (ligne, mot) -> instant où le mot a commencé (petit saut du mot chanté)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_OpaquePaintEvent)   # on dessine nous-mêmes le fond : rien en dessous à repeindre
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    # ------------------------------------------------------------------ données
    def set_lines(self, lines, synced, message=""):
        from .i18n import tr
        self.lines, self.synced, self.message = lines, synced, tr(message)
        self.cur = -1
        self._lay = None
        self._pix.clear()
        self._manual = None
        self._emph.clear()
        self._ls.clear()
        self.scroll = self._target() if lines else 0.0
        self.update()

    def set_color(self, color):
        if QColor(color) != self.color:
            self.color = QColor(color)
            self._pix = {k: v for k, v in self._pix.items() if k[1] in ("base", "path")}
            self.update()

    def _font(self):
        f = QFont(self.page.m.settings["font_family"])
        f.setPixelSize(int(max(17, min(28, self.width() / 21))))
        f.setWeight(QFont.Bold)
        return f

    def _layout(self):
        """Découpe chaque ligne en rangées qui tiennent dans la largeur (les mots ne sont jamais coupés)."""
        font = self._font()
        key = (self.width(), font.pixelSize(), font.family(), id(self.lines))
        if self._lay is not None and key == self._lay_key:
            return self._lay
        self._pix.clear()
        fm = QFontMetricsF(font)
        margin = 24
        maxw = max(120, self.width() - 2 * margin)   # paroles alignées à gauche, comme Apple Music
        row_h = fm.height() * 1.12
        gap = fm.height() * 0.62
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
        self._lay = {"lines": out, "font": font, "row_h": row_h, "ascent": fm.ascent(), "total": y,
                     "pad": round(row_h * 0.55)}
        self._lay_key = key
        return self._lay

    def _pm(self, i, kind):
        """Image d'une ligne, dessinée une seule fois : « base » (texte blanc), « fill » (texte en couleur),
        « glow » (halo lumineux). Origine = haut de la ligne moins la marge du halo."""
        pm = self._pix.get((i, kind))
        if pm is not None:
            return pm
        lay = self._layout()
        ln, pad = lay["lines"][i], lay["pad"]
        dpr = self.devicePixelRatioF()
        if kind.startswith("glow"):
            dpr /= 2  # halo en demi-résolution : 4 fois moins cher et plus doux une fois agrandi
        pm = QPixmap(max(1, int(self.width() * dpr)), max(1, int((ln["h"] + 2 * pad) * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        path = self._pix.get((i, "path"))   # contour du texte : calculé une fois pour les 3 images
        if path is None:
            path = QPainterPath()
            for r, row in enumerate(ln["rows"]):
                path.addText(QPointF(row["x"], pad + r * lay["row_h"] + lay["ascent"]), lay["font"], row["text"])
            self._pix[(i, "path")] = path
        if kind.startswith("glow") and len(kind) > 4:   # halo d'UNE rangée : ne déborde pas sur sa voisine
            r = int(kind[4:])
            row = ln["rows"][r] if r < len(ln["rows"]) else None
            path = QPainterPath()
            if row is not None:
                path.addText(QPointF(row["x"], pad + r * lay["row_h"] + lay["ascent"]), lay["font"], row["text"])
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        if kind == "base":
            p.fillPath(path, QColor(255, 255, 255))
        elif kind == "fill":  # mots chantés : blanc pur, à peine nacré vers le bas
            g = QLinearGradient(0, pad, 0, pad + ln["h"])
            g.setColorAt(0, QColor(255, 255, 255))
            g.setColorAt(1, QColor(236, 240, 255))
            p.fillPath(path, QBrush(g))
        elif kind == "soft":  # ligne éloignée : version floue (réduite puis ré-agrandie en douceur)
            base = self._pm(i, "base")
            small = base.scaled(max(1, base.width() // 5), max(1, base.height() // 5), Qt.IgnoreAspectRatio,
                                Qt.SmoothTransformation)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(QRectF(0, 0, pm.width() / dpr, pm.height() / dpr), small, QRectF(small.rect()))
        else:  # halo TOUJOURS BLANC : passes de la plus large (douce) à la plus fine (intense)
            for w, a in ((26, 20), (14, 46), (6, 100)):
                c = QColor(255, 255, 255)
                c.setAlpha(a)
                pen = QPen(c, w)
                pen.setJoinStyle(Qt.RoundJoin)
                pen.setCapStyle(Qt.RoundCap)
                p.strokePath(path, pen)
        p.end()
        if len(self._pix) > 90:  # on garde seulement les lignes proches
            keep = {k: v for k, v in self._pix.items() if abs(k[0] - i) < 12}
            self._pix = keep
        self._pix[(i, kind)] = pm
        return pm

    def _prepare_ahead(self):
        """Prépare À L'AVANCE les images des lignes qui vont être chantées (une seule par image affichée),
        pour qu'aucun calcul ne tombe pile au changement de ligne."""
        if not self.synced or not self.lines or self._lay is None:
            return
        start = max(0, self.cur)
        for i in range(start, min(len(self.lines), start + 3)):
            nrows = len(self._lay["lines"][i]["rows"]) if i < len(self._lay["lines"]) else 1
            for kind in ("base", "fill") + tuple(f"glow{r}" for r in range(nrows)):
                if (i, kind) not in self._pix:
                    self._pm(i, kind)
                    return
        for i in range(start + 3, min(len(self.lines), start + 10)):  # lignes qui vont entrer à l'écran
            if (i, "base") not in self._pix:
                self._pm(i, "base")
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
        if not self.synced:
            return -40.0
        ln = lay["lines"][max(0, self.cur)]
        return ln["y"] + ln["h"] / 2 - self.height() * 0.38

    def _line_rect(self, i):
        lay = self._layout()
        ln, pad = lay["lines"][i], lay["pad"]
        return QRect(0, int(ln["y"] - self.scroll - pad) - 1, self.width(), int(ln["h"] + 2 * pad) + 3)

    def _motion(self):
        from .fx import STATE
        return STATE["motion"]

    def _animate(self, dt):
        """Mise en avant de la ligne chantée + défilement en vague. Renvoie True si quelque chose bouge encore."""
        if not self._motion() or not self.synced or not self.lines:
            self._emph.clear()
            self._ls.clear()
            return False
        moving = False
        k = 1 - math.exp(-dt * 11.0)
        near = set(range(max(0, self.cur - 2), min(len(self.lines), self.cur + 3))) | set(self._emph)
        for i in near:
            goal = 1.0 if i == self.cur else 0.0
            v = self._emph.get(i, 0.0)
            v += (goal - v) * k
            if abs(goal - v) < 0.004:
                v = goal
            else:
                moving = True
            if v == 0.0:
                self._emph.pop(i, None)
            else:
                self._emph[i] = v
        lay = self._layout()
        H = self.height()
        for i, ln in enumerate(lay["lines"]):
            top = ln["y"] - self.scroll
            if top > H + 200 or top + ln["h"] < -200:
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

    def step(self, playing):
        """Appelé 60 fois / s : avance le défilement et redessine SEULEMENT ce qui a changé."""
        now = time.perf_counter()
        dt = min(0.05, now - self._last)
        self._last = now
        if self._animate(dt):                 # vague / mise en avant en cours : tout l'écran bouge
            self._drawn_cur, self._drawn_t = self.cur, self.t
            diff = (self._manual if self._manual is not None and now < self._manual_until else self._target())
            if abs(diff - self.scroll) > 0.35:
                self.scroll += (diff - self.scroll) * (1 - math.exp(-dt * 9.0))
            return self.update()
        if self._manual is not None and now < self._manual_until:
            target = self._manual
        else:
            self._manual = None
            target = self._target()
        diff = target - self.scroll
        if abs(diff) > 0.35:  # défilement en cours : douce décélération, tout l'écran bouge
            self.scroll += diff * (1 - math.exp(-dt * 9.0))
            self._drawn_cur, self._drawn_t = self.cur, self.t
            return self.update()
        self.scroll = target
        if self.cur != self._drawn_cur:
            self._drawn_cur, self._drawn_t = self.cur, self.t
            return self.update()
        if self.synced and self.cur >= 0 and self.t != self._drawn_t and playing:
            self._drawn_t = self.t
            r = self._line_rect(self.cur)
            self.update(r.adjusted(0, -int(r.height() * 0.06) - 4, 0, int(r.height() * 0.06) + 4))  # (+ marge du zoom)
        self._prepare_ahead()

    # ------------------------------------------------------------------ souris
    def wheelEvent(self, e):
        if not self.lines:
            return
        base = self._manual if self._manual is not None else self.scroll
        total = self._layout()["total"]
        self._manual = max(-self.height() * 0.4, min(total - self.height() * 0.3, base - e.angleDelta().y() * 0.8))
        self._manual_until = time.perf_counter() + (4.0 if self.synced else 1e9)

    def _line_at(self, y):
        lay = self._layout()
        yy = y + self.scroll
        for i, ln in enumerate(lay["lines"]):
            if ln["y"] - 8 <= yy <= ln["y"] + ln["h"] + 8:
                return i
        return -1

    def mouseMoveEvent(self, e):
        i = self._line_at(e.position().y()) if self.synced else -1
        ok = i >= 0 and not self.lines[i].dots
        self.setCursor(Qt.PointingHandCursor if ok else Qt.ArrowCursor)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or not self.synced:
            return
        i = self._line_at(e.position().y())
        if i >= 0 and not self.lines[i].dots:
            self._manual = None
            self.seek_requested.emit(max(0.0, self.lines[i].start))

    def resizeEvent(self, e):
        self._lay = None
        self._pix.clear()
        super().resizeEvent(e)

    # ------------------------------------------------------------------ dessin
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)   # halo (demi-résolution) agrandi en douceur
        clip = e.rect()
        p.setClipRect(clip)
        self.page.paint_bg(p, self)   # le fond de la page (couleurs de la pochette), sous les paroles
        W, H = self.width(), self.height()
        if not self.lines:
            f = QFont(self.page.m.settings["font_family"])
            f.setPixelSize(20)
            f.setWeight(QFont.DemiBold)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255, 175))
            p.drawText(QRectF(40, 0, W - 80, H * 0.8), Qt.AlignCenter | Qt.TextWordWrap, self.message)
            return
        lay = self._layout()
        pad = lay["pad"]
        fade = min(110.0, H * 0.16)
        blur = self._motion() and self.synced and self._manual is None
        for i, ln in enumerate(lay["lines"]):
            top = ln["y"] - self._scroll_of(i)
            if top - pad - 12 > clip.bottom() or top + ln["h"] + pad + 12 < clip.top():
                continue
            mid = top + ln["h"] / 2
            edge = min(1.0, max(0.0, min(mid, H - mid) / fade))  # fondu en haut et en bas
            if edge <= 0.01:
                continue
            line = self.lines[i]
            if not self.synced:
                a = 0.86
            elif i == self.cur:
                self._draw_current(p, i, line, top, edge, lay)
                continue
            elif line.dots:
                a = 0.16
            else:
                dist = abs(i - self.cur) if self.cur >= 0 else i + 1
                a = (0.46 if i < self.cur else 0.34) * max(0.35, 1 - dist * 0.09)
            p.setOpacity(a * edge)
            e = self._emph.get(i, 0.0)
            if e > 0:                                       # ligne qui vient d'être chantée : elle se rétrécit
                p.save()
                self._zoom(p, lay, ln, top, e)
            far = blur and self.cur >= 0 and abs(i - self.cur) >= 2
            pm = self._pm(i, "soft" if far else "base")
            if far:
                p.drawPixmap(QRectF(0, top - pad, pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()),
                             pm, QRectF(pm.rect()))
            else:
                p.drawPixmap(0, int(round(top - pad)), pm)
            if e > 0:
                p.restore()
        p.setOpacity(1.0)

    ZOOM = 0.055

    def _zoom(self, p, lay, ln, top, e):
        """Agrandit la ligne autour de son bord gauche (la ligne chantée « s'avance » vers toi)."""
        s = 1.0 + self.ZOOM * (1 - (1 - e) ** 3)
        ox = ln["rows"][0]["x"] if ln["rows"] else 24
        oy = top + ln["h"] / 2
        p.translate(ox, oy)
        p.scale(s, s)
        p.translate(-ox, -oy)

    def _draw_current(self, p, i, line, top, edge, lay):
        t, words = self.t, line.words
        row_h, pad = lay["row_h"], lay["pad"]
        y0 = int(round(top - pad))
        base, fill = self._pm(i, "base"), self._pm(i, "fill")
        glow_target = QRectF(0, y0, self.width(), lay["lines"][i]["h"] + 2 * pad)   # halo agrandi à sa vraie taille
        motion = self._motion()
        e = self._emph.get(i, 1.0) if motion else 1.0
        p.save()
        if motion:
            self._zoom(p, lay, lay["lines"][i], top, e)
        p.setOpacity((0.40 + 0.12 * e) * edge)
        p.drawPixmap(0, y0, base)
        rows = lay["lines"][i]["rows"]
        outer = p.clipBoundingRect().toAlignedRect()
        breath = (0.86 + 0.14 * math.sin(time.perf_counter() * 2.4)) * (0.35 + 0.65 * e)   # halo qui respire
        for r, row in enumerate(rows):
            reach = None
            for k, px, pw, _txt in row["pieces"]:
                if k >= len(words):
                    continue
                t0, t1, _w = words[k]
                if t >= t1:
                    reach = px + pw
                elif t > t0:
                    reach = px + pw * (t - t0) / max(0.01, t1 - t0)
                    break
                else:
                    break
            if reach is None:
                continue
            full = reach >= row["w"] - 0.5
            x0 = row["x"]
            ry = top + r * row_h
            y_top = ry - (pad if r == 0 else row_h * 0.08)
            y_bot = ry + row_h + (pad if r == len(rows) - 1 else row_h * 0.08)
            right = x0 + row["w"] + 34 if full else x0 + reach
            band = QRectF(x0 - 34, y_top, right - (x0 - 34), y_bot - y_top).toAlignedRect() & outer
            glow = self._pm(i, f"glow{r}")            # halo de CETTE rangée seulement
            glow_source = QRectF(0, 0, glow.width(), glow.height())
            gband = QRectF(x0 - 34, glow_target.top(), right - (x0 - 34),
                           glow_target.height()).toAlignedRect() & outer   # coupé à gauche / droite seulement
            if band.isEmpty():
                continue
            p.setClipRect(gband)
            p.setOpacity(edge * breath)
            p.drawPixmap(glow_target, glow, glow_source)
            p.setClipRect(band)
            if not motion:
                p.setOpacity(edge)
                p.drawPixmap(0, y0, fill)
            else:  # chaque mot chanté se soulève de quelques pixels (petit saut, puis il reste en haut)
                for k, px, pw, _txt in row["pieces"]:
                    if k >= len(words) or px >= reach:
                        break
                    t0, t1, _w = words[k]
                    prog = min(1.0, max(0.0, (t - t0) / max(0.12, min(0.45, t1 - t0))))
                    lift = 2.6 * (1 - (1 - prog) ** 3)
                    wr = QRectF(px + x0 - (34 if k == row["pieces"][0][0] else 0), y_top,
                                min(pw, reach - px) + (34 if k == row["pieces"][0][0] else 0) +
                                (34 if full and k == row["pieces"][-1][0] else 0), y_bot - y_top)
                    wclip = wr.toAlignedRect() & outer
                    if wclip.isEmpty():
                        continue
                    p.setClipRect(wclip)
                    p.setOpacity(edge)
                    p.drawPixmap(QPointF(0, y0 - lift), fill)
                    if prog < 1.0 and t1 - t0 > 0.18:          # mot long en cours : un éclat blanc le traverse
                        p.setClipRect(QRectF(wr.left(), glow_target.top(), wr.width(),
                                             glow_target.height()).toAlignedRect() & outer)
                        p.setOpacity(edge * 0.55 * math.sin(math.pi * prog))
                        p.drawPixmap(QRectF(glow_target).translated(0, -lift), glow, glow_source)
            if not full:  # bord adouci là où la couleur avance (la lueur aussi : pas de coupure nette)
                fx = x0 + reach
                for k, op in enumerate((0.62, 0.42, 0.26, 0.14, 0.06)):
                    strip = QRectF(fx + k * 6, glow_target.top(), 6, glow_target.height()).toAlignedRect() & outer
                    if strip.isEmpty():
                        continue
                    p.setClipRect(strip)
                    p.setOpacity(op * edge * breath)
                    p.drawPixmap(glow_target if not motion else QRectF(glow_target).translated(0, -1.3), glow,
                                 glow_source)
                for k, op in enumerate((0.7, 0.45, 0.25, 0.1)):
                    strip = QRectF(fx + k * 3, y_top, 3, y_bot - y_top).toAlignedRect() & outer
                    if strip.isEmpty():
                        continue
                    p.setClipRect(strip)
                    p.setOpacity(op * edge)
                    p.drawPixmap(QPointF(0, y0 - (1.3 if motion else 0)), fill)
        p.setClipRect(outer)
        p.setOpacity(1.0)
        p.restore()


# =========================================================================== anneau qui réagit à la musique
FPS_BANDS = 30          # images d'analyse par seconde
N_BANDS = 48            # bandes de fréquences (graves → aigus)
N_BARS = 96             # barres autour de la pochette (moitié gauche = miroir de la moitié droite)
SPECTRUM_RATE = 22050


def spectrum_bands(pcm, sr=SPECTRUM_RATE):
    """Son mono int16 → (images, N_BANDS) uint8 : l'énergie de chaque bande, 30 fois par seconde.
    Calculé UNE fois par son (en arrière-plan) ; l'anneau ne fait ensuite que lire ce tableau."""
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
    """Décode le son en mono 22 kHz (léger) puis calcule son spectre dans un thread."""
    ready = Signal(str, object)   # id du titre, tableau (ou None)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dec = None
        self.tid = None
        self.chunks = []

    def load(self, tid, path, duration):
        from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat
        self.stop()
        self.tid = tid
        import os
        if not path or duration > 20 * 60 or not os.path.isfile(str(path)):   # mix > 20 min ou fichier absent
            return self.ready.emit(tid, None)
        self.chunks = []
        dec = QAudioDecoder(self)
        fmt = QAudioFormat()
        fmt.setSampleRate(SPECTRUM_RATE)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.Int16)
        dec.setAudioFormat(fmt)
        dec.setSource(QUrl.fromLocalFile(str(path)))
        dec.bufferReady.connect(lambda: self.chunks.append(bytes(dec.read().constData())))
        dec.finished.connect(lambda: self._done(dec, tid))
        dec.error.connect(lambda _e: self.ready.emit(tid, None) if dec is self.dec else None)
        self.dec = dec
        dec.start()

    def stop(self):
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

    def _done(self, dec, tid):
        if dec is not self.dec:
            return
        data, self.chunks = b"".join(self.chunks), []
        self.stop()

        def work():
            import numpy as np
            try:
                bands = spectrum_bands(np.frombuffer(data, dtype=np.int16))
            except Exception:
                bands = None
            self.ready.emit(tid, bands)

        threading.Thread(target=work, daemon=True).start()


class RingCover(QWidget):
    """La pochette ronde, entourée de barres qui bougent avec la musique (spectre réel du son)."""

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.bands = None
        self.levels = [0.0] * N_BANDS
        self.color = QColor("#7dd3fc")
        self._cover = None
        self._cover_key = None
        self.setAttribute(Qt.WA_OpaquePaintEvent)   # dessine lui-même le fond : redessin léger (60 / s)

    def set_color(self, color):
        self.color = QColor(color)
        self.update()

    def set_bands(self, bands):
        self.bands = bands

    def _radius(self):
        return min(self.width(), self.height()) / 2 - 46

    def _cover_pm(self):
        t = self.page.m.player.current
        d = max(10, int(self._radius() * 2))
        dpr = self.devicePixelRatioF()
        key = (t["id"] if t else None, t.get("cover") if t else None, d, dpr)
        if self._cover is None or self._cover_key != key:
            src = gfx.track_cover(t, int(d * dpr), 0)
            pm = QPixmap(int(d * dpr), int(d * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            clip = QPainterPath()
            clip.addEllipse(QRectF(0, 0, d, d))
            p.setClipPath(clip)
            p.drawPixmap(QRectF(0, 0, d, d), src, QRectF(src.rect()))
            p.end()
            self._cover, self._cover_key = pm, key
        return self._cover

    def step(self, t, playing, dt):
        """Avance l'animation : les barres montent vite et redescendent doucement (comme un vrai vumètre)."""
        target = None
        if self.bands is not None and playing:
            i = int(t * FPS_BANDS)
            if 0 <= i < len(self.bands):
                target = self.bands[i]
        up, down = 1 - math.exp(-dt * 28), 1 - math.exp(-dt * 6)
        changed = False
        for b in range(N_BANDS):
            goal = (target[b] / 255.0) if target is not None else 0.0
            cur = self.levels[b]
            new = cur + (goal - cur) * (up if goal > cur else down)
            if abs(new - cur) > 0.002:
                changed = True
            self.levels[b] = new
        # l'analyse du son est à 30 images / s : redessiner l'anneau 30 fois / s suffit (moitié moins de calcul),
        # les paroles, elles, restent à 60 images / s
        self._odd = not getattr(self, "_odd", False)
        if changed and self._odd:
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        self.page.paint_bg(p, self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        cx, cy, R = self.width() / 2, self.height() / 2, self._radius()
        inner, room = R + 7, 34
        # chaque barre = la même petite image (barre + halo, dessinée une seule fois), tournée et étirée :
        # bien plus rapide que de tracer 96 formes lissées à chaque image
        spr = self._sprite()
        src = QRectF(0, 0, spr.width(), spr.height())
        base = QTransform().translate(cx, cy)
        half = N_BARS // 2
        from .fx import STATE
        motion = STATE["motion"]
        bass = sum(self.levels[:8]) / 8.0
        spin = (time.perf_counter() * 5.0) % 360 if motion else 0.0     # l'anneau tourne tout doucement
        for k in range(N_BARS):
            j = k if k < half else N_BARS - 1 - k          # miroir gauche / droite
            lvl = self.levels[min(N_BANDS - 1, int(j * N_BANDS / half))]
            p.setTransform(QTransform(base).rotate(-90 + spin + (k + 0.5) * 360 / N_BARS))
            if lvl < 0.04:                              # silence : pas de barre (plus d'anneau de points colorés)
                continue
            p.setOpacity(min(1.0, (lvl - 0.04) * 3.0) * (0.45 + 0.55 * lvl))
            p.drawPixmap(QRectF(inner - 4, -6, 3 + lvl * room + 8, 12), spr, src)
        p.resetTransform()
        p.setOpacity(1.0)
        cover = self._cover_pm()
        d = cover.width() / cover.devicePixelRatio()
        x0, y0 = int(round(cx - d / 2)), int(round(cy - d / 2))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawEllipse(QPointF(x0 + d / 2, y0 + d / 2 + 4), d / 2 + 1, d / 2 + 1)   # petite ombre sous la pochette
        pulse = 1.0 + 0.035 * bass if motion else 1.0   # la pochette « bat » avec les basses
        if pulse > 1.001:
            dd = d * pulse
            p.drawPixmap(QRectF(cx - dd / 2, cy - dd / 2, dd, dd), cover, QRectF(cover.rect()))
        else:
            p.drawPixmap(x0, y0, cover)   # taille exacte : aucun redimensionnement à chaque image
            dd = d
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, int(50 + 90 * bass)) if motion else QColor(255, 255, 255, 50), 1.5))
        p.drawEllipse(QPointF(cx, cy), dd / 2, dd / 2)

    def _sprite(self):
        """Une barre horizontale avec son halo, dans la couleur de la pochette (refaite si la couleur change)."""
        dpr = self.devicePixelRatioF()
        key = (self.color.rgb(), dpr)
        if getattr(self, "_spr_key", None) != key:
            w, h = 48, 12
            pm = QPixmap(int(w * dpr), int(h * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.transparent)
            bar = QColor(255, 255, 255)                  # barres blanches : pas de contour de couleur
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            for inset, a in ((0, 0.10), (1.5, 0.16), (3, 0.24)):   # halo doux en 3 couches
                c = QColor(bar)
                c.setAlphaF(a)
                p.setBrush(c)
                p.drawRoundedRect(QRectF(inset, inset, w - 2 * inset, h - 2 * inset), (h - 2 * inset) / 2,
                                  (h - 2 * inset) / 2)
            p.setBrush(bar)
            p.drawRoundedRect(QRectF(4, 4.5, w - 8, 3), 1.5, 1.5)   # la barre nette au centre
            p.end()
            self._spr, self._spr_key = pm, key
        return self._spr


# =========================================================================== couleurs de la pochette
_PAL = {}


def palette_from_cover(track, fallback):
    """4 à 5 couleurs dominantes de la pochette (petit k-moyennes), rendues un peu plus vives et assez sombres
    pour que le texte blanc reste lisible. La première sert de fond."""
    key = (track["id"], track.get("cover")) if track else None
    if key in _PAL:
        return _PAL[key]
    import numpy as np
    cols = []
    if track:
        try:
            pm = gfx.track_cover(track, 48, 0)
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


# =========================================================================== page
def _fmt(ms):
    s = max(0, int(ms // 1000))
    return f"{s // 60}:{s % 60:02d}"


class KaraokePage(QWidget):
    got = Signal(str, object)

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.tid = None
        self.data = {}
        self.offset = 0.0
        self.setFocusPolicy(Qt.StrongFocus)     # pour recevoir Espace pendant le calage des paroles
        self._bg = None
        self._bg_key = None
        self._dirty = True
        self._last_pos = -1
        self._last_wall = time.perf_counter()
        self._clock = 0.0
        self._clock_wall = time.perf_counter()
        self._tick_wall = time.perf_counter()
        self._phase = 0.0            # dérive des couleurs du fond
        self._phase_drawn = 0.0      # phase utilisée pour peindre : ne change qu'avec un redessin COMPLET de la page
        self._bg_drawn = 0.0
        self._seeking = False
        self.color = QColor(main.settings.colors["accent"])
        self.got.connect(self._on_got)
        self.spectrum = SpectrumLoader(self)
        self.spectrum.ready.connect(self._on_spectrum)

        root = QHBoxLayout(self)
        root.setContentsMargins(24, 12, 20, 12)
        root.setSpacing(18)

        # ---- à gauche : pochette ronde + lecteur
        self.left = QWidget()
        self.left.setObjectName("kleft")
        lv = QVBoxLayout(self.left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(4)
        lv.addStretch(1)
        self.ring = RingCover(self)
        lv.addWidget(self.ring, 0, Qt.AlignHCenter)
        lv.addSpacing(6)
        self.title = ElidedLabel("", "ktitle")
        self.title.setAlignment(Qt.AlignCenter)
        self.artist = ArtistLabel("", "kartist")   # clic → page de l'artiste
        self.artist.artist_clicked.connect(main.show_artist)
        self.artist.setAlignment(Qt.AlignCenter)
        self.info = ElidedLabel("", "kinfo")
        self.info.setAlignment(Qt.AlignCenter)
        for w in (self.title, self.artist, self.info):
            lv.addWidget(w)
        lv.addSpacing(10)
        seek = QHBoxLayout()
        seek.setSpacing(8)
        self.t_cur = QLabel("0:00")
        self.t_tot = QLabel("0:00")
        for lb in (self.t_cur, self.t_tot):
            lb.setObjectName("ktime")
        self.seek_sl = ClickSlider()
        self.seek_sl.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.seek_sl.sliderReleased.connect(self._seek_release)
        self.seek_sl.sliderMoved.connect(lambda v: self.t_cur.setText(_fmt(v)))
        seek.addWidget(self.t_cur)
        seek.addWidget(self.seek_sl, 1)
        seek.addWidget(self.t_tot)
        lv.addLayout(seek)
        ctr = QHBoxLayout()
        ctr.setSpacing(14)
        ctr.addStretch()
        self.b_shuffle = self._icon_btn("Aléatoire", lambda: (self.m._toggle_shuffle(), self._sync_buttons()))
        self.b_prev = self._icon_btn("Précédent", self.m.player.prev)
        self.b_play = QPushButton()
        self.b_play.setObjectName("kplay")
        self.b_play.setFixedSize(46, 46)
        self.b_play.setIconSize(QSize(20, 20))
        self.b_play.setCursor(Qt.PointingHandCursor)
        self.b_play.setToolTip("Lecture / Pause")
        self.b_play.clicked.connect(self.m.toggle_play)
        self.b_next = self._icon_btn("Suivant", lambda: self.m.player.next())
        self.b_repeat = self._icon_btn("Répéter", lambda: (self.m._cycle_repeat(), self._sync_buttons()))
        for b in (self.b_shuffle, self.b_prev, self.b_play, self.b_next, self.b_repeat):
            ctr.addWidget(b)
        ctr.addStretch()
        lv.addLayout(ctr)
        vol = QHBoxLayout()
        vol.setSpacing(8)
        vol.addStretch()
        self.vol_icon = QLabel()
        self.vol_icon.setFixedSize(18, 18)
        self.vol_sl = ClickSlider()
        self.vol_sl.setRange(0, 100)
        self.vol_sl.setFixedWidth(170)
        # pas de molette sur le volume : elle le changeait par erreur
        self.vol_sl.valueChanged.connect(lambda v: self.m.vol.setValue(v))
        vol.addWidget(self.vol_icon)
        vol.addWidget(self.vol_sl)
        vol.addStretch()
        lv.addLayout(vol)
        lv.addStretch(1)
        root.addWidget(self.left)

        # ---- à droite : réglages des paroles + paroles
        right = QVBoxLayout()
        right.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(6)
        head.addStretch()
        self.minus = self._small_btn("−", "Paroles en retard : les afficher plus tôt (−0,25 s)", lambda: self._shift(-0.25))
        self.off_lbl = QLabel()
        self.off_lbl.setObjectName("ktime")
        self.off_lbl.setAlignment(Qt.AlignCenter)
        self.off_lbl.setMinimumWidth(58)
        self.off_lbl.setToolTip("Décalage des paroles pour ce son")
        self.plus = self._small_btn("+", "Paroles en avance : les afficher plus tard (+0,25 s)", lambda: self._shift(0.25))
        self.reload = self._small_btn("Autres paroles", "Chercher à nouveau les paroles de ce son",
                                      lambda: self._load(force=True))
        self.tap_btn = self._small_btn("Caler les paroles",
                                       "Ces paroles ne sont pas minutées : le son repart du début et tu appuies sur "
                                       "Espace au début de chaque ligne. Ensuite, le karaoké les suit mot à mot.",
                                       self._tap_button)
        self.tap_btn.hide()
        self.paste_btn = self._small_btn("Ajouter les paroles",
                                         "Aucun service n'a les paroles de ce son : colle-les (depuis n'importe "
                                         "quel site), puis cale-les sur le son", self._paste_lyrics)
        self.paste_btn.hide()
        self._tap = None              # calage en cours : {"texts": [...], "times": [...]}
        for w in (self.minus, self.off_lbl, self.plus):
            head.addWidget(w)
        head.addSpacing(6)
        head.addWidget(self.tap_btn)
        head.addWidget(self.paste_btn)
        head.addWidget(self.reload)
        right.addLayout(head)
        self.view = KaraokeView(self)
        self.view.seek_requested.connect(self._seek)
        right.addWidget(self.view, 1)
        root.addLayout(right, 1)

        self.timer = QTimer(self, interval=15, timeout=self._tick)
        self.timer.setTimerType(Qt.PreciseTimer)   # cadence régulière (le minuteur par défaut est approximatif)
        p = main.player
        p.track_changed.connect(self._on_track)
        p.playing_changed.connect(lambda _on: self._sync_buttons())
        p.position_changed.connect(self._on_position)
        p.duration_changed.connect(self._on_duration)
        main.vol.valueChanged.connect(self._on_main_volume)
        self.apply_theme()

    def _icon_btn(self, tip, slot):
        b = QPushButton()
        b.setObjectName("kicon")
        b.setFixedSize(36, 36)
        b.setIconSize(QSize(20, 20))
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def _small_btn(self, text, tip, slot):
        b = QPushButton(text)
        b.setObjectName("kbtn")
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def apply_theme(self):
        # look fixe, façon Apple Music (texte blanc sur la pochette floutée), quel que soit le thème de 4tafy
        self.setStyleSheet(
            "QLabel#ktitle{color:#ffffff;font-size:17px;font-weight:800;background:transparent}"
            "QLabel#kartist{color:rgba(255,255,255,0.72);font-size:13px;font-weight:600;background:transparent}"
            "QLabel#kinfo{color:rgba(255,255,255,0.45);font-size:11px;background:transparent}"
            "QLabel#ktime{color:rgba(255,255,255,0.6);font-size:11px;background:transparent}"
            "QPushButton#kicon{background:transparent;border:none;border-radius:18px;padding:0}"
            "QPushButton#kicon:hover{background:rgba(255,255,255,0.12)}"
            "QPushButton#kplay{background:#ffffff;border:none;border-radius:23px;padding:0}"
            "QPushButton#kplay:hover{background:rgba(255,255,255,0.88)}"
            "QPushButton#kbtn{background:rgba(255,255,255,0.10);color:#ffffff;border:none;border-radius:8px;"
            "padding:4px 10px;font-weight:600}"
            "QPushButton#kbtn:hover{background:rgba(255,255,255,0.20)}"
            "QSlider::groove:horizontal{height:4px;background:rgba(255,255,255,0.22);border-radius:2px;border:none}"
            "QSlider::sub-page:horizontal{background:rgba(255,255,255,0.92);border-radius:2px}"
            "QSlider::add-page:horizontal{background:transparent}"
            "QSlider::handle:horizontal{background:#ffffff;width:12px;height:12px;margin:-4px 0;border-radius:6px;"
            "border:none}")
        self._update_color()
        self._sync_buttons()
        self._header()

    def _update_color(self):
        self.color = cover_color(self.m.player.current, self.m.settings.colors["accent"])
        self.view.set_color(self.color)
        self.ring.set_color(self.color)
        self._bg = None
        self.update()

    def resizeEvent(self, e):
        W, H = self.width(), self.height()
        lw = int(max(280, min(440, W * 0.40)))
        self.left.setFixedWidth(lw)
        side = int(max(170, min(lw - 10, H - 250)))
        self.ring.setFixedSize(side, side)
        super().resizeEvent(e)

    # ------------------------------------------------------------------ lecteur (panneau de gauche)
    def _sync_buttons(self):
        p = self.m.player
        h = max(0.0, self.color.hsvHueF())
        on = QColor.fromHsvF(h, 0.45, 1.0).name()
        self.b_play.setIcon(gfx.icon("pause" if p.is_playing() else "play", "#111111"))
        self.b_prev.setIcon(gfx.icon("prev", "#ffffff"))
        self.b_next.setIcon(gfx.icon("next", "#ffffff"))
        self.b_shuffle.setIcon(gfx.icon("shuffle", on if p.shuffle else "#cfcfcf"))
        self.b_repeat.setIcon(gfx.icon("repeat_one" if p.repeat == 2 else "repeat", on if p.repeat else "#cfcfcf"))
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
        if self._dirty or (self.m.player.current_id != self.tid):
            self._load()
        self._on_duration(self.m.player.mp.duration())
        self._on_position(self.m.player.mp.position())
        self._sync_buttons()
        self.view._last = self._tick_wall = time.perf_counter()
        self.timer.start()

    def hideEvent(self, e):
        self.timer.stop()
        super().hideEvent(e)

    def _on_track(self, _t):
        if self._tap is not None and (not self.m.player.current or self.m.player.current_id != self.tid):
            self._tap_stop(save=False)
        self._dirty = True
        if self.isVisible():
            self._load()

    def _on_spectrum(self, tid, bands):
        if tid == self.tid:
            self.ring.set_bands(bands)

    # ------------------------------------------------------------------ paroles
    def _load(self, force=False):
        t = self.m.player.current
        self._dirty = False
        self.tid = t["id"] if t else None
        self.offset = 0.0
        self.data = {}
        self._update_color()
        self._header()
        self.ring.set_bands(None)
        if not t:
            self.spectrum.stop()
            self.view.set_lines([], False, "Lance une musique pour chanter avec ses paroles.")
            return
        self.spectrum.load(t["id"], t.get("path"), t.get("duration") or 0)
        self.view.set_lines([], False, "Recherche des paroles…")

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
        if d.get("instrumental"):
            self.view.set_lines([], False, "Morceau instrumental : pas de paroles.")
        elif lines:
            self.view.set_lines(lines, True)
        elif plain:
            self.view.set_lines(plain, False)
        else:
            self.view.set_lines([], False, "Connexion impossible au service de paroles." if "error" in d else
                                "Pas de paroles trouvées pour ce son (LRCLIB, Genius).\nSi le son en a, "
                                "« Ajouter les paroles » : colle-les puis cale-les sur le son.")
        self._clock_reset()
        self._header()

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
        t = self.m.player.current
        self.title.set_full(t["title"] if t else "Rien en lecture")
        self.artist.set_artist(t.get("artist", "") if t else "")
        synced = self.view.synced and self.view.lines
        kind = ""
        if t and self.data:
            kind = ("paroles mot à mot" if any("<" in ln for ln in
                                               (self.data.get("syncedLyrics") or "").splitlines()[:5])
                    else "paroles synchronisées") if synced else ("paroles non synchronisées" if self.view.lines else "")
        self.info.set_full(kind)
        has = bool(synced)
        for w in (self.minus, self.plus, self.off_lbl):
            w.setVisible(has)
        self.reload.setVisible(bool(t) and self._tap is None)
        self.tap_btn.setVisible(self._tap is not None or (bool(t) and bool(self.view.lines) and not synced))
        self.paste_btn.setVisible(self._tap is None and bool(t) and not self.view.lines
                                  and getattr(self, "_got_tid", None) == self.tid      # recherche terminée
                                  and "error" not in self.data and not self.data.get("instrumental"))
        if self._tap is not None:
            k, n = len(self._tap["times"]), len(self._tap["texts"])
            self.info.set_full(f"Calage {k} / {n} : Espace à chaque ligne • Retour arrière : annuler • Échap : arrêter")
        self.off_lbl.setText(f"{self.offset:+.2f} s".replace(".", ",") if self.offset else "0,00 s")
        self.ring.update()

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

    def _tap_button(self):
        if self._tap is None:
            self._tap_start()
        else:
            self._tap_mark()

    def _tap_start(self):
        texts = [ln.text for ln in self.view.lines if ln.text and not ln.dots]
        if not texts or not self.tid:
            return
        self._tap = {"texts": texts, "times": []}
        self.tap_btn.setText("Ligne suivante")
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
        self.view.set_lines(lines, True)
        self._header()

    def _tap_stop(self, save):
        tp, self._tap = self._tap, None
        self.tap_btn.setText("Caler les paroles")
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
        from .fx import STATE
        if STATE["motion"] and playing:   # le fond dérive lentement (redessiné 20 fois / s, l'image est minuscule)
            self._phase += dt
            if now - self._bg_drawn > 0.05:
                self._bg_drawn = now
                self._phase_drawn = round(self._phase, 3)   # toute la page passe à la nouvelle phase ensemble
                self.update()
        self.view.step(playing)
        self.ring.step(t - self.offset, playing, dt)   # l'anneau suit le son, pas le décalage des paroles

    def paintEvent(self, _e):
        p = QPainter(self)
        self.paint_bg(p, self)

    # ------------------------------------------------------------------ fond vivant aux couleurs de la pochette
    def paint_bg(self, p, widget):
        """Peint le fond sous `widget` : de grandes taches des couleurs de la pochette qui se mélangent et
        dérivent lentement (comme Apple Music). L'image est minuscule et étirée en douceur : ne coûte presque rien."""
        img = self._mesh_image()
        off = widget.mapTo(self, QPoint(0, 0)) if widget is not self else QPoint(0, 0)
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(QRectF(-off.x(), -off.y(), self.width(), self.height()), img)
        p.restore()

    def _mesh_colors(self):
        t = self.m.player.current
        key = (t["id"] if t else None, t.get("cover") if t else None, self.color.rgb())
        if getattr(self, "_mc_key", None) != key:
            self._mc, self._mc_key = palette_from_cover(t, self.color), key
        return self._mc

    def _mesh_image(self):
        W, H = max(1, self.width()), max(1, self.height())
        w = 160
        h = max(8, int(w * H / W))
        cols = self._mesh_colors()                 # d'abord : la clé doit suivre la pochette ACTUELLE
        key = (w, h, self._phase_drawn, self._mc_key)
        if getattr(self, "_mesh", None) is not None and self._mesh_key == key:
            return self._mesh
        if getattr(self, "_mesh", None) is not None and self._mesh_key[3] != key[3]:
            self.update()                          # nouvelle pochette : TOUTE la page est redessinée d'un coup
        img = QImage(w, h, QImage.Format_RGB32)
        img.fill(cols[0])
        q = QPainter(img)
        q.setRenderHint(QPainter.Antialiasing)
        ph = self._phase_drawn
        spots = ((0.18, 0.25, 0.85, 1), (0.85, 0.20, 0.80, 2), (0.70, 0.85, 0.90, 3), (0.15, 0.90, 0.75, 4),
                 (0.50, 0.50, 0.60, 1))
        for n, (fx, fy, fr, ci) in enumerate(spots):
            c = QColor(cols[ci % len(cols)])
            x = w * (fx + 0.16 * math.sin(ph * (0.11 + n * 0.023) + n * 1.9))
            y = h * (fy + 0.18 * math.cos(ph * (0.09 + n * 0.031) + n * 0.7))
            g = QRadialGradient(QPointF(x, y), max(w, h) * fr * (0.9 + 0.1 * math.sin(ph * 0.2 + n)))
            c.setAlpha(235)
            g.setColorAt(0, c)
            c.setAlpha(110)
            g.setColorAt(0.5, c)
            c.setAlpha(0)
            g.setColorAt(1, c)
            q.fillRect(0, 0, w, h, g)
        q.fillRect(0, 0, w, h, QColor(0, 0, 0, 46))               # juste assez sombre pour le texte blanc
        shade = QLinearGradient(0, 0, 0, h)
        shade.setColorAt(0, QColor(0, 0, 0, 0))
        shade.setColorAt(1, QColor(0, 0, 0, 70))
        q.fillRect(0, 0, w, h, shade)
        q.end()
        self._mesh, self._mesh_key = img, key
        return img

    def sizeHint(self):
        return QSize(900, 600)
