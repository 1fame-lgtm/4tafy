"""Playlists en éventail : au survol d'une carte, les pochettes de ses sons se déplient. Un clic sur l'une d'elles la
lance ; un clic sur le nom ouvre la playlist, comme d'habitude."""
import time

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPixmap, QTransform
from PySide6.QtWidgets import QScrollArea, QWidget

from . import graphics as gfx
from .stage_view import motion, soft_shadow

COVER, WAIT = 124, 380      # taille d'une pochette dépliée, attente avant de s'ouvrir (ms)


class FanHover(QObject):
    """Posé sur une carte de playlist : ouvre l'éventail si la souris s'arrête dessus."""

    def __init__(self, main, card, pid):
        super().__init__(card)
        self.m, self.card, self.pid = main, card, pid
        self.view = None
        self._wait = QTimer(self, singleShot=True, interval=WAIT, timeout=self._open)
        card.installEventFilter(self)

    def eventFilter(self, _o, e):
        k = e.type()
        if k == QEvent.Enter and self.view is None and self.m.settings["anim_fan"] and motion():
            self._wait.start()
        elif k in (QEvent.Leave, QEvent.MouseButtonPress, QEvent.Wheel, QEvent.Hide):
            self._wait.stop()
        return False

    def _open(self):
        if not self.card.isVisible() or not self.card.underMouse():
            return
        seen, tracks = set(), []
        for t in self.m.lib.playlist_tracks(self.pid):
            if t.get("cover") and t["cover"] not in seen:
                seen.add(t["cover"])
                tracks.append(t)
            if len(tracks) == 5:
                break
        area = self.card.parentWidget()
        while area is not None and not isinstance(area, QScrollArea):
            area = area.parentWidget()
        if len(tracks) < 3 or area is None:
            return
        self.view = Fan(self, area.viewport(), tracks)
        self.view.destroyed.connect(self._gone)

    def _gone(self, *_a):
        self.view = None


class Fan(QWidget):
    def __init__(self, owner, parent, tracks):
        super().__init__(parent)
        self.owner, self.tracks = owner, tracks
        self.k, self._goal, self._from, self._t0 = 0.0, 1.0, 0.0, time.perf_counter()
        self.hover, self.lift = None, [0.0] * len(tracks)
        cov = owner.card.cover
        n = len(tracks)
        self.step = min(50, (parent.width() - COVER - 60) / max(1, n - 1))     # fenêtre étroite : plus serré
        w, h = int(self.step * (n - 1) + COVER + 70), COVER + 74
        c = cov.mapTo(parent, QPoint(cov.width() // 2, cov.height() // 2))
        x = max(2, min(parent.width() - w - 2, c.x() - w // 2))
        self.start = QPointF(c.x() - x, h / 2)
        self.setGeometry(x, c.y() - h // 2 - 9, w, h)
        dpr = self.devicePixelRatioF()
        self.pms = []
        for t in tracks:
            pm = QPixmap(gfx.track_cover(t, int(COVER * dpr), int(10 * dpr)))
            pm.setDevicePixelRatio(dpr)
            self.pms.append(pm)
        self.shadow = soft_shadow(COVER, 10, 14, 6, 150)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self._timer = QTimer(self, interval=16, timeout=self._tick)
        self._timer.start()
        self.show()
        self.raise_()

    def close_fan(self):
        if self._goal:
            self._goal, self._from, self._t0 = 0.0, self.k, time.perf_counter()
            self.setAttribute(Qt.WA_TransparentForMouseEvents)
            self._timer.start()

    def _tick(self):
        a = min(1.0, (time.perf_counter() - self._t0) / (0.34 if self._goal else 0.18))
        self.k = self._from + (self._goal - self._from) * (1 - (1 - a) ** 3)
        for i in range(len(self.lift)):
            self.lift[i] += ((1.0 if i == self.hover else 0.0) - self.lift[i]) * 0.28
        if a >= 1 and not self._goal:
            self._timer.stop()
            self.deleteLater()
            return
        if self._goal and not self._inside(QCursor.pos()):
            self.close_fan()
        self.update()

    def _inside(self, gp):
        """La souris est sur l'éventail, ou sur le reste de la carte (son nom ouvre la playlist)."""
        try:
            card = self.owner.card
            return self.rect().adjusted(6, 6, -6, -6).contains(self.mapFromGlobal(gp)) or \
                card.rect().contains(card.mapFromGlobal(gp))
        except RuntimeError:                       # l'accueil vient d'être reconstruit
            return False

    def _tf(self, i):
        d = i - (len(self.tracks) - 1) / 2
        k, up = self.k, self.lift[i]
        tf = QTransform()
        x = self.start.x() + (self.width() / 2 + d * self.step - self.start.x()) * k
        tf.translate(x, self.height() / 2 + 3 * d * d * k - 12 * up * k)
        tf.rotate(9 * d * k * (1 - 0.5 * up))
        z = 1 + 0.05 * up
        tf.scale(z, z)
        return tf

    def _order(self):
        o = list(range(len(self.tracks)))
        if self.hover is not None:                 # la pochette survolée passe devant
            o.remove(self.hover)
            o.append(self.hover)
        return o

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        sh, pad = self.shadow
        box = QRectF(-COVER / 2, -COVER / 2, COVER, COVER)
        for i in self._order():
            p.save()
            p.setTransform(self._tf(i), True)
            p.setOpacity(min(1.0, self.k * 2.2))
            p.drawPixmap(QRectF(box.x() - pad, box.y() - pad, COVER + 2 * pad, COVER + 2 * pad + 6), sh, QRectF(sh.rect()))
            p.drawPixmap(box, self.pms[i], QRectF(self.pms[i].rect()))
            up = self.lift[i]
            if up > 0.05:                          # titre et artiste, dans le bas de la pochette
                p.setOpacity(up)
                path = QPainterPath()
                path.addRoundedRect(box, 10, 10)
                g = QLinearGradient(0, -6, 0, COVER / 2)
                g.setColorAt(0, QColor(0, 0, 0, 0))
                g.setColorAt(1, QColor(0, 0, 0, 215))
                p.fillPath(path, g)
                f = QFont(self.font())
                for text, weight, px, y in ((self.tracks[i]["title"], QFont.Bold, 13, COVER / 2 - 40),
                                            (self.tracks[i]["artist"], QFont.Normal, 11, COVER / 2 - 23)):
                    f.setPixelSize(px)
                    f.setWeight(weight)
                    p.setFont(f)
                    p.setPen(QColor(255, 255, 255, 255 if px == 13 else 190))
                    p.drawText(QRectF(-COVER / 2 + 9, y, COVER - 18, 17), Qt.AlignLeft | Qt.AlignVCenter,
                               QFontMetricsF(f).elidedText(text or "", Qt.ElideRight, COVER - 18))
            p.restore()
        p.end()

    def _at(self, pos):
        box = QRectF(-COVER / 2, -COVER / 2, COVER, COVER)
        for i in reversed(self._order()):
            inv, ok = self._tf(i).inverted()
            if ok and box.contains(inv.map(QPointF(pos))):
                return i
        return None

    def mouseMoveEvent(self, e):
        self.hover = self._at(e.position())

    def leaveEvent(self, e):
        self.hover = None
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        m, pid = self.owner.m, self.owner.pid
        if e.button() == Qt.RightButton:
            self.close_fan()
            return m.playlist_menu(pid, e.globalPosition().toPoint())
        i = self._at(e.position())
        if e.button() != Qt.LeftButton:
            return
        self.close_fan()
        if i is None:                              # à côté des pochettes : comme un clic sur la carte
            return m.open_playlist(pid)
        ids = [t["id"] for t in m.lib.playlist_tracks(pid)]
        m.player.play_list(ids, ids.index(self.tracks[i]["id"]), pid)

    def wheelEvent(self, e):
        self.close_fan()
        e.ignore()                                 # la page défile normalement
