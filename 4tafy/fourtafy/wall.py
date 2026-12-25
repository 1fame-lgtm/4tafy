"""Mur de pochettes de la bibliothèque : toute la musique d'un coup d'œil.

- « Couleur » : rangé par couleur de pochette, de gauche à droite (les pochettes grises à droite) ;
- « Écoutes » : les plus écoutés d'abord ; « Récents » : les derniers ajoutés d'abord ;
- plus un son est écouté, plus sa pochette est grande ;
- au survol la pochette s'agrandit et montre titre, artiste et écoutes ; un clic lance le son.

Tout est dessiné dans une seule zone, et seulement la partie visible : fluide même avec des milliers de sons. Les
images et leurs couleurs sont lues dans un fil de fond (couleurs gardées dans covers_colors.json)."""
import json
import math
import os
import threading
import time
import zlib
from collections import deque

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QImageReader, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap)
from PySide6.QtWidgets import QAbstractScrollArea, QFrame, QWidget

from . import config
from . import graphics as gfx
from .i18n import tr

GAP = 6
RADIUS = 8


def _ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def _motion():
    from .fx import STATE
    return bool(STATE.get("motion", True))


def _read(path, side):
    """Image carrée lue directement à la bonne taille (bien plus rapide qu'une lecture complète)."""
    r = QImageReader(path)
    r.setAutoTransform(True)
    s = r.size()
    if s.isValid() and min(s.width(), s.height()) > side:
        k = side / min(s.width(), s.height())
        r.setScaledSize(QSize(max(side, round(s.width() * k)), max(side, round(s.height() * k))))
    img = r.read()
    if img.isNull():
        return None
    a = min(img.width(), img.height())
    img = img.copy((img.width() - a) // 2, (img.height() - a) // 2, a, a)
    if a != side:
        img = img.scaled(side, side, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return img


def image_color(img):
    """(teinte 0..1 ou -1 si l'image est grise, luminosité 0..1) de la couleur qui domine."""
    img = img.scaled(24, 24, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    bins = [[0.0, 0.0, 0.0] for _ in range(24)]
    light = 0.0
    for y in range(24):
        for x in range(24):
            c = QColor(img.pixel(x, y))
            h, s, v = c.hsvHueF(), c.hsvSaturationF(), c.valueF()
            light += c.lightnessF()
            if h < 0 or s < 0.18 or v < 0.14:
                continue
            w, b = s * v, bins[int(h * 24) % 24]
            b[0] += w
            b[1] += h * w
            b[2] += v * w
    best = max(bins, key=lambda b: b[0])
    light /= 576
    if sum(b[0] for b in bins) < 22 or best[0] <= 0:
        return -1.0, light
    return best[1] / best[0], light


# =========================================================================== lecture en arrière-plan
class _Loader:
    """Un fil : d'abord les pochettes visibles, ensuite les couleurs qui manquent."""

    def __init__(self, done):
        self.done = done                              # appelé dans le fil : (sorte, clé, résultat)
        self.urgent, self.later = deque(), deque()
        self.lock = threading.Condition()
        self.thread, self.stopped = None, False

    def ask(self, urgent=(), later=None):
        with self.lock:
            self.urgent = deque(urgent)               # on oublie ce qui n'est plus à l'écran
            if later is not None:
                self.later = deque(later)
            if self.thread is None:
                self.thread = threading.Thread(target=self._run, daemon=True)
                self.thread.start()
            self.lock.notify()

    def _run(self):
        while not self.stopped:
            with self.lock:
                while not self.urgent and not self.later:
                    self.lock.wait()
                job = self.urgent.popleft() if self.urgent else self.later.popleft()
            kind, key, path, side = job
            try:
                img = _read(path, side)
                out = img if kind == "img" or img is None else image_color(img)
            except Exception:
                out = None
            try:
                self.done(kind, key, out)
            except RuntimeError:                      # 4tafy se ferme
                return


# =========================================================================== segments
class Segments(QWidget):
    """Choix dans une rangée : la pastille glisse sous le choix."""
    changed = Signal(str)

    def __init__(self, items, colors_fn, parent=None):
        super().__init__(parent)
        self.items = [(k, tr(t)) for k, t in items]
        self.colors = colors_fn
        self.key = self.items[0][0]
        self._x = None
        self._hover = -1
        self._timer = QTimer(self, interval=16, timeout=self._step)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.TabFocus)
        self.refit()

    def _font(self):
        f = QFont(self.font())
        f.setWeight(QFont.DemiBold)
        return f

    def refit(self):
        fm = QFontMetricsF(self._font())
        self._w = [math.ceil(fm.horizontalAdvance(t)) + 26 for _k, t in self.items]
        self.setFixedSize(int(sum(self._w)) + 6, max(32, math.ceil(fm.height()) + 14))

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.FontChange, QEvent.StyleChange):
            self.refit()

    def _rect(self, i):
        return QRectF(3 + sum(self._w[:i]), 3, self._w[i], self.height() - 6)

    def _index(self):
        return next(i for i, (k, _t) in enumerate(self.items) if k == self.key)

    def set_key(self, key):
        if key != self.key and any(k == key for k, _t in self.items):
            old = self._rect(self._index())
            self.key = key
            if self.isVisible() and _motion():
                self._from, self._t0 = self._x or old, time.perf_counter()
                self._timer.start()
        self.update()

    def _step(self):
        k = _ease((time.perf_counter() - self._t0) / 0.24)
        b = self._rect(self._index())
        self._x = QRectF(self._from.x() + (b.x() - self._from.x()) * k, b.y(),
                         self._from.width() + (b.width() - self._from.width()) * k, b.height())
        if k >= 1:
            self._timer.stop()
            self._x = None
        self.update()

    def _at(self, x):
        return next((i for i in range(len(self.items)) if self._rect(i).left() <= x < self._rect(i).right()), -1)

    def mouseMoveEvent(self, e):
        i = self._at(e.position().x())
        if i != self._hover:
            self._hover = i
            self.update()

    def leaveEvent(self, _e):
        self._hover = -1
        self.update()

    def _pick(self, i):
        if 0 <= i < len(self.items) and self.items[i][0] != self.key:
            self.set_key(self.items[i][0])
            self.changed.emit(self.key)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._pick(self._at(e.position().x()))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Left, Qt.Key_Right):
            return self._pick(self._index() + (1 if e.key() == Qt.Key_Right else -1))
        super().keyPressEvent(e)

    def paintEvent(self, _e):
        c = self.colors()
        text = QColor(c["text"])
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        soft = QColor(text)
        soft.setAlphaF(0.07)
        p.setBrush(soft)
        p.drawRoundedRect(QRectF(self.rect()), 10, 10)
        soft.setAlphaF(0.17)
        p.setBrush(soft)
        p.drawRoundedRect(self._x or self._rect(self._index()), 7.5, 7.5)
        p.setFont(self._font())
        for i, (k, t) in enumerate(self.items):
            col = QColor(text)
            col.setAlphaF(1.0 if k == self.key else 0.82 if i == self._hover else 0.58)
            p.setPen(col)
            p.drawText(self._rect(i), Qt.AlignCenter, t)
        if self.hasFocus() and self.focusPolicy() == Qt.TabFocus:
            soft.setAlphaF(0.35)
            p.setPen(QPen(soft, 1.2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0.8, 0.8, -0.8, -0.8), 9.5, 9.5)
        p.end()


# =========================================================================== mur
class CoverWall(QAbstractScrollArea):
    _loaded = Signal(str, object, object)

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.order = "color"
        self.tracks, self.ids = [], []
        self.spot, self.old = {}, {}                  # son → place (colonne, ligne, côté) puis rectangle
        self._k, self._t0 = 1.0, 0.0
        self._col = {}                                # pochette → (teinte, luminosité)
        self._file = config.DATA_DIR / "covers_colors.json"
        self._saved = False
        try:
            self._col = {k: tuple(v) for k, v in json.loads(self._file.read_text(encoding="utf-8")).items()}
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        self._pm, self._born = {}, {}
        self._asked = set()
        self._hover, self._hk = None, {}              # son survolé, avancée du survol par son
        self._width_key = None
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet("QAbstractScrollArea { background: transparent; }")
        self.viewport().setAutoFillBackground(False)
        self.viewport().setMouseTracking(True)
        self.verticalScrollBar().setSingleStep(28)
        self.loader = _Loader(self._loaded.emit)
        self._loaded.connect(self._on_loaded)
        self._timer = QTimer(self, interval=16, timeout=self._step)
        self._last = time.perf_counter()
        self._eq = QTimer(self, interval=90, timeout=self._eq_tick)
        self._recolor = QTimer(self, singleShot=True, interval=700, timeout=self._colors_done)

    # ------------------------------------------------------------------ données
    def set_tracks(self, tracks, order):
        moved = order != self.order
        self.order = order
        self.tracks = tracks
        self.by_id = {t["id"]: t for t in tracks}
        self._relayout(animate=self.isVisible() and bool(self.spot), top=moved)
        self._ask_colors()

    @staticmethod
    def _key(t):
        return t.get("cover") or ""

    def _hue(self, t):
        path = self._key(t)
        got = self._col.get(path) if path else None
        if got is None and not self._has_cover(t):    # pochette dessinée par 4tafy : couleur connue
            c = gfx._seed_colors(t.get("title", "") + t.get("artist", ""))[0]
            got = (max(0.0, c.hsvHueF()), c.lightnessF())
        return got

    def _has_cover(self, t):
        path = self._key(t)
        if not path:
            return False
        ok = self._exists.get(path)
        if ok is None:
            ok = self._exists[path] = os.path.exists(path)
        return ok

    _exists = {}

    def _ask_colors(self):
        todo = [("col", self._key(t), self._key(t), 32) for t in self.tracks
                if self._key(t) not in self._col and self._has_cover(t)]
        if todo:
            self.loader.ask(self._visible_jobs(), todo)

    def _colors_done(self):
        """Des couleurs viennent d'arriver : on les garde et le mur se range (en glissant)."""
        try:
            tmp = self._file.with_suffix(".tmp")
            tmp.write_text(json.dumps({k: (round(h, 3), round(v, 3)) for k, (h, v) in self._col.items()},
                                      ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self._file)
        except OSError:
            pass
        if self.order == "color":
            self._relayout(animate=self.isVisible())

    def _sorted(self):
        if self.order == "plays":
            return sorted(self.tracks, key=lambda t: -(t.get("plays") or 0))
        if self.order == "recent":
            return list(self.tracks)

        def rank(t):
            h = self._hue(t)
            if h is None:
                return 2, 0.0
            return (1, -h[1]) if h[0] < 0 else (0, (h[0] + 0.04) % 1.0)   # rouge à gauche, gris à droite
        return sorted(self.tracks, key=rank)

    # ------------------------------------------------------------------ rangement
    def _grid(self):
        """(nombre de colonnes, côté d'une case) : de grandes cases pour une petite bibliothèque."""
        w = max(200, self.viewport().width() - 10)    # 10 px : la barre de défilement ne touche pas les pochettes
        n = len(self.tracks)
        aim = 124 if n <= 30 else 104 if n <= 120 else 84
        cols = max(4, round((w + GAP) / (aim + GAP)))
        return cols, (w + GAP) / cols - GAP

    def _sizes(self, cols):
        """Plus un son est écouté, plus sa pochette prend de cases (3, 2 ou 1 de côté)."""
        played = sorted((t for t in self.tracks if (t.get("plays") or 0) >= 3), key=lambda t: -t["plays"])
        n = len(self.tracks)
        big = min(max(1, n // 90), 6) if n >= 8 and cols >= 6 else 0
        mid = max(2, n // 12) if n >= 6 else 0
        out = {}
        for i, t in enumerate(played):
            if i < big and t["plays"] >= 5:
                out[t["id"]] = 3
            elif i < big + mid:
                out[t["id"]] = 2
            else:
                break
        return out

    def _relayout(self, animate=False, top=False):
        cols, u = self._grid()
        self._u, self._cols = u, cols
        tracks = self._sorted()
        size = self._sizes(cols)
        full = []                                     # lignes : ensemble des colonnes prises, sous forme de bits

        def free(x, y, s):
            bits = ((1 << s) - 1) << x
            return all(not (full[r] & bits) for r in range(y, min(y + s, len(full))))

        def take(x, y, s):
            while len(full) < y + s:
                full.append(0)
            for r in range(y, y + s):
                full[r] |= ((1 << s) - 1) << x
        spot = {}
        n = max(1, len(tracks))
        if self.order == "color":
            # chaque son vise la colonne de sa couleur ; les grands d'abord, répartis sur la hauteur
            area = sum(size.get(t["id"], 1) ** 2 for t in tracks)
            rows = max(1, math.ceil(area / cols))
            place = {t["id"]: i / n for i, t in enumerate(tracks)}
            seed = {t["id"]: zlib.crc32(t["id"].encode()) for t in tracks}
            todo = sorted(tracks, key=lambda t: (-size.get(t["id"], 1), seed[t["id"]]))
            wide = [t for t in todo if size.get(t["id"], 1) > 1]
            for k, t in enumerate(wide):
                s = size[t["id"]]
                want_y = 0 if k == 0 else (seed[t["id"]] % 1000) / 1000 * max(0, rows - s)
                want_x = place[t["id"]] * cols - s / 2
                best = min(((abs(x - want_x) * 1.0 + abs(y - want_y) * 0.9, y, x) for y in range(0, rows + 3)
                            for x in range(cols - s + 1) if free(x, y, s)), default=(0, len(full), 0))
                take(best[2], best[1], s)
                spot[t["id"]] = (best[2], best[1], s)
            ones = [t for t in tracks if size.get(t["id"], 1) == 1]
            # petites cases : chaque colonne reçoit, de gauche à droite, autant de sons qu'elle a de cases libres
            left = len(ones)
            holes = [[y for y in range(max(rows, len(full))) if not (y < len(full) and full[y] >> x & 1)]
                     for x in range(cols)]
            total = sum(len(h) for h in holes)
            if total > left:                          # on vide le bas du mur, ligne par ligne
                cells = sorted(((y, x) for x, h in enumerate(holes) for y in h))[:left]
                holes = [sorted(y for y, xx in cells if xx == x) for x in range(cols)]
            it = iter(ones)
            for x, h in enumerate(holes):
                part = [t for _y, t in zip(h, it)] if h else []
                part.sort(key=lambda t: seed[t["id"]])
                for y, t in zip(h, part):
                    spot[t["id"]] = (x, y, 1)
                    take(x, y, 1)
            for t in it:                              # au cas où : le reste à la suite
                y = 0
                while True:
                    x = next((x for x in range(cols) if free(x, y, 1)), None)
                    if x is not None:
                        break
                    y += 1
                take(x, y, 1)
                spot[t["id"]] = (x, y, 1)
        else:
            start = 0
            for t in tracks:                          # à la suite : première place libre
                s = size.get(t["id"], 1)
                y = start
                while True:
                    x = next((x for x in range(cols - s + 1) if free(x, y, s)), None)
                    if x is not None:
                        break
                    y += 1
                take(x, y, s)
                spot[t["id"]] = (x, y, s)
                while start < len(full) and full[start] == (1 << cols) - 1:
                    start += 1
        now = {i: QRectF(x * (u + GAP), y * (u + GAP), s * (u + GAP) - GAP, s * (u + GAP) - GAP)
               for i, (x, y, s) in spot.items()}
        sb = self.verticalScrollBar()
        if animate and _motion() and self.spot:
            shift = sb.value() if top else 0          # retour en haut : les places d'avant suivent l'écran
            old = {i: self._rect(i).translated(0, -shift) for i in self.spot}
            self.old, self._k, self._t0 = old, 0.0, time.perf_counter()
            self._go()
        else:
            self.old, self._k = {}, 1.0
        self.spot = now
        # ordre de lecture : celui du mur (par couleur : de gauche à droite)
        self.ids = [t["id"] for t in tracks]
        self._rows = max((y + s for _x, y, s in spot.values()), default=0)
        self._sb()
        if top:
            sb.setValue(0)
        self._hover = None
        self._need()
        self.viewport().update()

    def _sb(self):
        h = int(self._rows * (self._u + GAP) - GAP + 12) if self.spot else 0
        sb = self.verticalScrollBar()
        sb.setPageStep(self.viewport().height())
        sb.setRange(0, max(0, h - self.viewport().height()))

    def _rect(self, i):
        b = self.spot[i]
        a = self.old.get(i) if self._k < 1 else None
        if a is None:
            return b
        k = _ease(self._k)
        return QRectF(a.x() + (b.x() - a.x()) * k, a.y() + (b.y() - a.y()) * k,
                      a.width() + (b.width() - a.width()) * k, a.height() + (b.height() - a.height()) * k)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        key = self.viewport().width()
        if key != self._width_key:
            self._width_key = key
            if self.tracks:
                self._relayout()
        elif self.spot:
            self._sb()
            self._need()

    # ------------------------------------------------------------------ images
    def _visible(self, more=0):
        y0 = self.verticalScrollBar().value() - more
        y1 = y0 + self.viewport().height() + 2 * more
        return [i for i, r in self.spot.items() if r.bottom() >= y0 and r.top() <= y1]

    def _side(self, i):
        return max(16, int(math.ceil(self.spot[i].width() * self.devicePixelRatioF())))

    def _visible_jobs(self):
        jobs = []
        for i in self._visible(300):
            t = self.by_id[i]
            key = (self._key(t), self._side(i))
            if key not in self._pm and self._has_cover(t):
                jobs.append(("img", key, key[0], key[1]))
        return jobs

    def _need(self):
        if self.spot and self.isVisible():
            jobs = self._visible_jobs()
            if jobs:
                self.loader.ask(jobs)

    def _on_loaded(self, kind, key, out):
        if kind == "col":
            self._col[key] = out if out is not None else (-1.0, 0.2)
            self._recolor.start()
            return
        if out is None:
            self._exists[key[0]] = False              # illisible : pochette dessinée par 4tafy
        else:
            if len(self._pm) > 900:
                self._pm.clear()
            self._pm[key] = QPixmap.fromImage(out)
            self._born[key] = time.perf_counter()
            self._go()
        self.viewport().update()

    def _pixmap(self, i):
        t = self.by_id[i]
        if self._has_cover(t):
            return self._pm.get((self._key(t), self._side(i))), (self._key(t), self._side(i))
        key = ("", i, self._side(i))
        pm = self._pm.get(key)
        if pm is None:
            pm = self._pm[key] = gfx.generated_cover(t.get("title", "") + t.get("artist", ""), self._side(i))
        return pm, key

    # ------------------------------------------------------------------ animations
    def _go(self):
        if not self._timer.isActive():
            self._last = time.perf_counter()
            self._timer.start()

    def _step(self):
        now = time.perf_counter()
        dt, self._last = min(0.05, now - self._last), now
        busy = False
        if self._k < 1:
            self._k = min(1.0, (now - self._t0) / 0.65)
            busy = self._k < 1
            if not busy:
                self.old = {}
        step = dt / 0.16 if _motion() else 1.0
        for i in list(self._hk):
            goal = 1.0 if i == self._hover else 0.0
            v = self._hk[i]
            v = min(goal, v + step) if v < goal else max(goal, v - step)
            if v <= 0 and i != self._hover:
                del self._hk[i]
            else:
                self._hk[i] = v
            busy = busy or v != goal
        for key, t0 in list(self._born.items()):
            if now - t0 > 0.25:
                del self._born[key]
            else:
                busy = True
        if not busy:
            self._timer.stop()
        self.viewport().update()

    def _eq_tick(self):
        i = self.m.player.current_id
        if i in self.spot and self.m.player.is_playing():
            self.viewport().update(self._rect(i).translated(0, -self.verticalScrollBar().value()).toAlignedRect()
                                   .adjusted(-3, -3, 3, 3))

    def showEvent(self, e):
        super().showEvent(e)
        self._eq.start()
        self._need()
        self._ask_colors()

    def hideEvent(self, e):
        self._eq.stop()
        self._timer.stop()
        self._k, self.old, self._hover, self._hk = 1.0, {}, None, {}
        super().hideEvent(e)

    # ------------------------------------------------------------------ dessin
    def _big(self, i, k):
        """Rectangle à l'écran, agrandi au survol (au moins 168 px de côté) sans jamais sortir du mur."""
        r = self._rect(i).translated(0, -self.verticalScrollBar().value())
        if k <= 0:
            return r
        full = max(r.width() * 1.06, min(168.0, self.viewport().width() * 0.4))
        side = r.width() + (full - r.width()) * _ease(k)
        c = r.center()
        x = min(max(1.0, c.x() - side / 2), self.viewport().width() - 9 - side)
        y = c.y() - side / 2                          # à moitié sortie de l'écran : elle rentre en entier
        y += (min(max(1.0, y), max(1.0, self.viewport().height() - 1 - side)) - y) * _ease(k)
        return QRectF(x, y, side, side)

    def _play_rect(self, r):
        s = 34.0
        return QRectF(r.right() - s - 11, r.bottom() - s - 11, s, s)

    def _tile(self, p, i, r, hk=0.0, op=1.0):
        pm, key = self._pixmap(i)
        path = QPainterPath()
        rad = RADIUS + 3 * hk if r.width() < 170 else RADIUS + 3
        path.addRoundedRect(r, rad, rad)
        born = self._born.get(key)
        a = 1.0 if born is None else min(1.0, (time.perf_counter() - born) / 0.25)
        if pm is None or a < 1:                       # pas encore lue : une case de sa couleur
            h = self._hue(self.by_id[i])
            c = QColor(self.m.settings.colors["card"]) if h is None or h[0] < 0 else QColor.fromHsvF(h[0], 0.45, 0.42)
            p.fillPath(path, c)
        if pm is not None:
            p.save()
            p.setClipPath(path)
            p.setOpacity(a * op)
            p.drawPixmap(r, pm, QRectF(pm.rect()))
            p.restore()
        return path

    def paintEvent(self, _e):
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        clip = QRectF(self.viewport().rect())
        dy = -self.verticalScrollBar().value()
        cur = self.m.player.current_id
        if not self.spot:                             # filtre sans résultat
            c = QColor(self.m.settings.colors["subtext"])
            p.setPen(c)
            p.drawText(clip, Qt.AlignCenter, tr("Aucun son ne correspond."))
        if self._k < 1:
            self._moving(p, dy, clip.height())
        else:
            for i in self.spot:
                r = self.spot[i].translated(0, dy)
                if i in self._hk or r.bottom() < 0 or r.top() > clip.height():
                    continue
                self._tile(p, i, r)
                if i == cur:
                    self._mark(p, r)
        for i in sorted(self._hk, key=lambda i: self._hk[i]):   # la pochette survolée passe devant
            if i in self.spot:
                self._hovered(p, i, self._hk[i], i == cur)
        p.end()

    def _moving(self, p, dy, height):
        """Le mur se range : ce qui reste à l'écran glisse, le reste s'efface ou apparaît sur place."""
        def seen(r):
            return r is not None and r.bottom() + dy >= 0 and r.top() + dy <= height
        stay, come = [], []
        out, into = max(0.0, 1 - self._k * 3), _ease((self._k - 0.3) / 0.7)
        for i, new in self.spot.items():
            old = self.old.get(i)
            a, b = seen(old), seen(new)
            if a and b:
                stay.append(i)
            elif b:
                come.append((i, new))
            elif a and out > 0:
                p.setOpacity(out)
                self._tile(p, i, old.translated(0, dy), op=out)
        for i, new in come:
            if into > 0:
                g = new.width() * 0.12 * (1 - into)
                p.setOpacity(into)
                self._tile(p, i, new.translated(0, dy).adjusted(g, g, -g, -g), op=into)
        p.setOpacity(1.0)
        for i in stay:
            self._tile(p, i, self._rect(i).translated(0, dy))

    def _mark(self, p, r):
        """Son en cours : petit égaliseur sur fond sombre, en bas à gauche."""
        b = QRectF(r.left() + 7, r.bottom() - 31, 24, 24)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 150))
        p.drawRoundedRect(b, 7, 7)
        gfx.equalizer_bars(p, b, "#ffffff", time.perf_counter() * 5 if self.m.player.is_playing() else 0.6)

    def _hovered(self, p, i, k, cur):
        t = self.by_id[i]
        r = self._big(i, k)
        e = _ease(k)
        p.setPen(Qt.NoPen)
        for s in range(5, 0, -1):                     # ombre douce autour
            p.setBrush(QColor(0, 0, 0, int(20 * e)))
            p.drawRoundedRect(r.adjusted(-2 * s, -2 * s + 4, 2 * s, 2 * s + 4), 11 + 2 * s, 11 + 2 * s)
        path = self._tile(p, i, r, e)
        p.save()
        p.setOpacity(e)
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0.35, QColor(0, 0, 0, 0))
        g.setColorAt(1, QColor(0, 0, 0, 205))
        p.fillPath(path, g)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        b = self._play_rect(r)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(b)
        on = cur and self.m.player.is_playing()
        gfx.icon("pause" if on else "play", "#111111").paint(p, b.adjusted(9, 9, -9, -9).toRect())
        # titre et artiste : coupés par « … » avant le bouton
        room = b.left() - r.left() - 12 - 8
        f = QFont(self.font())
        f.setWeight(QFont.Bold)
        fm = QFontMetricsF(f)
        g2 = QFont(self.font())
        g2.setPointSizeF(max(7.0, g2.pointSizeF() - 1))
        fm2 = QFontMetricsF(g2)
        n = int(t.get("plays") or 0)
        sub = tr(f"{n} écoute{'s' * (n > 1)}") if n else ""
        lines = [(f, fm, t.get("title") or "", 255), (g2, fm2, t.get("artist") or tr("Artiste inconnu"), 205)]
        if sub:
            lines.append((g2, fm2, sub, 205))
        y = r.bottom() - 12
        for font, m, text, alpha in reversed(lines):
            p.setFont(font)
            p.setPen(QColor(255, 255, 255, alpha))
            p.drawText(QPointF(r.left() + 12, y - m.descent()), m.elidedText(text, Qt.ElideRight, room))
            y -= m.height()
        p.restore()

    # ------------------------------------------------------------------ souris
    def _hit(self, pos):
        if self._hover in self.spot and self._big(self._hover, self._hk.get(self._hover, 0)).contains(pos):
            return self._hover                        # la pochette agrandie garde la souris
        q = QPointF(pos.x(), pos.y() + self.verticalScrollBar().value())
        return next((i for i, r in self.spot.items() if r.contains(q)), None)

    def _set_hover(self, i):
        if i != self._hover:
            self._hover = i
            if i is not None:
                self._hk.setdefault(i, 0.0)
            self.viewport().setCursor(Qt.PointingHandCursor if i is not None else Qt.ArrowCursor)
            self._go()

    def viewportEvent(self, e):
        k = e.type()
        if k == QEvent.MouseMove:
            self._set_hover(self._hit(e.position()) if self._k >= 1 else None)
        elif k == QEvent.Leave:
            self._set_hover(None)
        elif k == QEvent.MouseButtonRelease and self.viewport().rect().contains(e.position().toPoint()):
            i = self._hit(e.position())
            if i is not None and e.button() == Qt.LeftButton and i == getattr(self, "_down", None):
                if i == self.m.player.current_id:
                    self.m.toggle_play()
                else:
                    self.m.play_ids(self.ids, self.ids.index(i))
                self.viewport().update()
            elif i is not None and e.button() == Qt.RightButton:
                self.m.track_menu([i], e.globalPosition().toPoint())
        elif k == QEvent.MouseButtonPress:
            self._down = self._hit(e.position())
        return super().viewportEvent(e)

    def scrollContentsBy(self, _dx, _dy):
        self._need()
        pos = self.viewport().mapFromGlobal(self.cursor().pos())
        self._hover, old = None, self._hover
        inside = self.viewport().rect().contains(pos) and self.viewport().underMouse()
        i = self._hit(QPointF(pos)) if inside and self._k >= 1 else None
        self._hover = old
        self._set_hover(i)
        self.viewport().update()
