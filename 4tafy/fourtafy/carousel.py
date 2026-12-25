"""File d'attente en carrousel : la pochette en cours au centre, les autres rangées en perspective.

Clic sur une pochette de côté : ce son se lance. Clic au centre : lecture / pause. On peut aussi glisser, ou utiliser
les flèches du clavier puis Entrée. Rien ne bouge (et rien n'est redessiné) quand on n'y touche pas."""
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import graphics as gfx
from .i18n import tr
from .stage_view import motion, soft_shadow

SIDE = 5                   # pochettes visibles de chaque côté


class QueueCarousel(QWidget):
    def __init__(self, main):
        super().__init__()
        self.m = main
        self.at = 0.0                  # place au centre (glisse vers self.goal)
        self.goal = 0
        self._from, self._t0 = 0.0, 0.0
        self._pix, self._shadow, self._hits = {}, None, []
        self._press = self._hover = None
        self._moved = False
        self._size = 0
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(tr("File d'attente"))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.set_cover(176)
        self._timer = QTimer(self, interval=16, timeout=self._step)

    def set_cover(self, size):
        if size != self._size:
            self._size = size
            self._pix.clear()
            self._shadow = None
            self.setFixedHeight(size + 86)
            self.update()

    # ------------------------------------------------------------------ position
    def refresh(self, jump=False):
        """Après un changement de son ou de file : la pochette en cours revient au centre."""
        self.go(max(0, self.m.player.index), jump)

    def go(self, i, jump=False):
        n = len(self.m.player.queue)
        self.goal = max(0, min(n - 1, i)) if n else 0
        if jump or not self.isVisible() or not motion():
            self._timer.stop()
            self.at = float(self.goal)
        elif abs(self.at - self.goal) > 0.001:
            if abs(self.at - self.goal) > SIDE + 1:        # très loin : on part de tout près
                self.at = self.goal - (SIDE if self.goal > self.at else -SIDE)
            self._from, self._t0 = self.at, time.perf_counter()
            self._timer.start()
        self.update()

    def _step(self):
        k = min(1.0, (time.perf_counter() - self._t0) / 0.45)
        self.at = self._from + (self.goal - self._from) * (1 - (1 - k) ** 3)
        if k >= 1:
            self._timer.stop()
        self.update()

    def hideEvent(self, e):
        self._timer.stop()
        self.at = float(self.goal)
        super().hideEvent(e)

    # ------------------------------------------------------------------ dessin
    def _pm(self, t):
        got = self._pix.get(t["id"])
        if got is None:
            dpr = self.devicePixelRatioF()
            got = QPixmap(gfx.track_cover(t, int(self._size * dpr), int(12 * dpr)))
            got.setDevicePixelRatio(dpr)
            if len(self._pix) > 60:
                self._pix.clear()
            self._pix[t["id"]] = got
        return got

    def _place(self, d):
        """Transformation d'une pochette à `d` places du centre."""
        near = max(-1.0, min(1.0, d))
        s = self._size
        x = self.width() / 2 + near * s * 0.80 + (d - near) * s * 0.40
        tf = QTransform()
        tf.translate(x, 22 + s / 2)
        k = 1 - 0.17 * abs(near)
        tf.scale(k, k)
        tf.rotate(-46 * near, Qt.YAxis, 620)
        return tf

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        pl, c, s = self.m.player, self.m.settings.colors, self._size
        if self._shadow is None:
            self._shadow = soft_shadow(s, 12, 20, 10, 120)
        shadow, pad = self._shadow
        self._hits = []
        mid = round(self.at)
        side = min(SIDE, max(1.0, (self.width() / 2 - s * 1.12) / (s * 0.40) + 1))     # selon la largeur
        order = sorted((i for i in range(mid - SIDE, mid + SIDE + 1) if 0 <= i < len(pl.queue)),
                       key=lambda i: -abs(i - self.at))
        box = QRectF(-s / 2, -s / 2, s, s)
        veil = QColor(c["bg"])
        for i in order:
            t = self.m.lib.get(pl.queue[i])
            if not t:
                continue
            d = i - self.at
            tf = self._place(d)
            edge = max(0.0, min(1.0, side + 0.5 - abs(d)))     # les dernières s'effacent
            p.save()
            p.setTransform(tf, True)
            p.setOpacity(edge * max(0.0, 1 - abs(d) * 0.22))
            p.drawPixmap(QRectF(-s / 2 - pad, -s / 2 - pad, s + 2 * pad, s + 2 * pad + 12), shadow, QRectF(shadow.rect()))
            p.setOpacity(edge)
            pm = self._pm(t)
            p.drawPixmap(box, pm, QRectF(pm.rect()))
            dim = min(0.62, abs(d) * 0.26) - (0.12 if i == self._hover and abs(d) > 0.5 else 0)
            if dim > 0.01:
                veil.setAlphaF(dim)
                p.setPen(Qt.NoPen)
                p.setBrush(veil)
                p.drawRoundedRect(box, 12, 12)
            p.restore()
            self._hits.append((i, tf.mapRect(box)))
        t = self.m.lib.get(pl.queue[mid]) if 0 <= mid < len(pl.queue) else None
        if t:
            w = min(self.width() - 40, 520)
            x = (self.width() - w) / 2
            p.setOpacity(max(0.0, 1 - abs(self.at - mid) * 2))
            f = QFont(self.font())
            f.setPointSizeF(f.pointSizeF() + 4)
            f.setWeight(QFont.Bold)
            for font, text, color, y, h in ((f, t.get("title") or "", c["text"], s + 34, 26),
                                            (self.font(), t.get("artist") or tr("Artiste inconnu"), c["subtext"],
                                             s + 60, 20)):
                p.setFont(font)
                p.setPen(QColor(color))
                p.drawText(QRectF(x, y, w, h), Qt.AlignCenter, QFontMetricsF(font).elidedText(text, Qt.ElideRight, w))
        p.end()

    # ------------------------------------------------------------------ souris et clavier
    def _index_at(self, pos):
        return next((i for i, r in reversed(self._hits) if r.contains(QPointF(pos))), None)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press, self._moved = (e.position().x(), self.at), False
            self._timer.stop()

    def mouseMoveEvent(self, e):
        if self._press is not None:
            dx = e.position().x() - self._press[0]
            if self._moved or abs(dx) > 6:
                self._moved = True
                self.at = max(0.0, min(len(self.m.player.queue) - 1.0, self._press[1] - dx / (self._size * 0.6)))
                self.update()
            return
        h = self._index_at(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.PointingHandCursor if h is not None else Qt.ArrowCursor)
            t = self.m.lib.get(self.m.player.queue[h]) if h is not None and h < len(self.m.player.queue) else None
            self.setToolTip(f"{t['title']} • {t['artist']}" if t else "")
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.RightButton:
            i = self._index_at(e.position())
            if i is not None:
                self.m.track_menu([self.m.player.queue[i]], e.globalPosition().toPoint(), queue_positions=[i])
            return
        if e.button() != Qt.LeftButton or self._press is None:
            return
        self._press = None
        if self._moved:
            return self.go(round(self.at))            # on laisse la pochette choisie au centre, sans la lancer
        self._play(self._index_at(e.position()))

    def _play(self, i):
        pl = self.m.player
        if i is None:
            return
        if i == pl.index:
            self.go(i)
            self.m.toggle_play()
        else:
            pl.jump_to(i)

    def leaveEvent(self, e):
        self._hover = None
        self.update()
        super().leaveEvent(e)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Left, Qt.Key_Right) and not e.modifiers():
            self.go(self.goal + (1 if e.key() == Qt.Key_Right else -1))
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._play(self.goal)
        else:
            super().keyPressEvent(e)
