"""Pastille en haut de l'écran quand 4tafy est réduit : le son en cours d'un coup d'œil.

Petite par défaut (pochette, titre, barres qui bougent) ; elle s'ouvre au survol et à chaque nouveau son (précédent,
lecture, suivant, j'aime). Un clic rouvre 4tafy. Elle s'efface devant un jeu ou une vidéo en plein écran, en pause au
bout de quelques secondes, et si le mini-lecteur est ouvert. Clic droit : ne plus l'afficher."""
import math
import sys
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QPainter, QPainterPath, QPixmap, QRegion
from PySide6.QtWidgets import QWidget

from . import graphics as gfx
from .i18n import tr
from .stage_view import motion

W, H = 392, 104                     # ouverte
SW, SH = 214, 36                    # petite
MARGIN = 10                         # place pour l'ombre


def screen_busy():
    """Un jeu, une vidéo ou une présentation occupe tout l'écran (Windows)."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        s = ctypes.c_int(0)
        ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(s))
        return s.value in (2, 3, 4)
    except Exception:
        return False


def _mix(a, b, k):
    return a + (b - a) * k


class Pill(QWidget):
    def __init__(self, main):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.m = main
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle(tr("4tafy : son en cours"))
        self.setFixedSize(W + 2 * MARGIN, H + 2 * MARGIN)
        self.setMouseTracking(True)
        self.k = self._from = self._goal = 0.0        # 0 = petite, 1 = ouverte
        self._t0 = 0.0
        self._over = False
        self._over_btn = None
        self._until = 0.0                             # ouverte toute seule jusqu'à ce moment (nouveau son)
        self._paused_at = None
        self._closed = False                          # fermée à la main : revient à la prochaine réduction
        self._cov = (None, None)
        self._pos = 0
        self._timer = QTimer(self, interval=33, timeout=self._tick)
        self._watch = QTimer(self, interval=1200, timeout=self.sync)
        p = main.player
        p.track_changed.connect(self._on_track)
        p.playing_changed.connect(lambda _on: QTimer.singleShot(0, self.sync))
        p.position_changed.connect(self._on_pos)

    # ------------------------------------------------------------------ visible ou non
    def away(self):
        """4tafy est réduit, ou fermé près de l'horloge."""
        return self.m.isMinimized() or not self.m.isVisible()

    def arm(self):
        """4tafy vient d'être réduit, caché ou rouvert."""
        self._closed = False
        self._paused_at = None if self.m.player.is_playing() else 0.0
        self.sync()

    def sync(self):
        m = self.m
        playing = m.player.is_playing()
        if playing:
            self._paused_at = None
        elif self._paused_at is None:
            self._paused_at = time.monotonic()
        rest = not playing and time.monotonic() - (self._paused_at or 0.0) > 8
        want = bool(m.settings["pill"]) and self.away() and bool(m.player.current) and not self._closed and \
            not (rest and not self._over) and not m.mini.isVisible()
        if want or (self.away() and m.settings["pill"] and m.player.current and not self._closed):
            if not self._watch.isActive():
                self._watch.start()                   # plein écran, pause : revérifié de temps en temps
        else:
            self._watch.stop()
        if want and screen_busy():
            want = False
        if want and not self.isVisible():
            geo = (m.screen() or QGuiApplication.primaryScreen()).availableGeometry()
            self.move(geo.center().x() - self.width() // 2, geo.top())
            self.k = self._goal = 0.0
            self._mask()
            self.show()
        elif not want and self.isVisible():
            self._timer.stop()
            self.hide()
        if self.isVisible():
            self._run()
            self.update()

    def _on_track(self, t):
        if t and self.isVisible():
            self._until = time.monotonic() + 3.2      # nouveau son : elle s'ouvre un instant
            self._open(True)
            QTimer.singleShot(3300, self._settle)
        QTimer.singleShot(0, self.sync)

    def _on_pos(self, ms):
        self._pos = ms

    def _settle(self):
        if not self._over and time.monotonic() >= self._until:
            self._open(False)

    # ------------------------------------------------------------------ animation
    def _open(self, on):
        goal = 1.0 if on else 0.0
        if goal == self._goal:
            return
        self._goal, self._from, self._t0 = goal, self.k, time.perf_counter()
        if not motion():
            self.k = goal
        self._run()
        self.update()

    def _run(self):
        if self.isVisible() and (self.k != self._goal or self.m.player.is_playing()):
            self._timer.setInterval(16 if self.k != self._goal else 66)
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()

    def _tick(self):
        if self.k != self._goal:
            a = min(1.0, (time.perf_counter() - self._t0) / 0.30)
            self.k = self._goal if a >= 1 else self._from + (self._goal - self._from) * (1 - (1 - a) ** 3)
            self._mask()
        self._run()
        self.update()

    def _mask(self):
        if sys.platform != "win32":                   # Windows laisse déjà passer les clics à travers le vide
            self.setMask(QRegion(self._box().adjusted(-4, -4, 4, 8).toAlignedRect()))

    # ------------------------------------------------------------------ dessin
    def _box(self):
        w, h = _mix(SW, W, self.k), _mix(SH, H, self.k)
        return QRectF((self.width() - w) / 2, MARGIN - 4, w, h)

    def _buttons(self):
        """Centres des boutons (ouverte) : j'aime, précédent, lecture, suivant ; et la croix."""
        b = self._box()
        y = b.y() + 66
        x = b.x() + 104
        return {"like": (QPointF(x + 12, y), 14), "prev": (QPointF(x + 84, y), 14), "play": (QPointF(x + 122, y), 16),
                "next": (QPointF(x + 160, y), 14), "close": (QPointF(b.right() - 20, b.y() + 20), 11)}

    def _cover(self, t):
        if self._cov[0] != t["id"]:
            dpr = self.devicePixelRatioF()
            pm = QPixmap(gfx.track_cover(t, int(76 * dpr), int(14 * dpr)))
            self._cov = (t["id"], pm)
        return self._cov[1]

    def _text(self, p, r, text, px, weight, color):
        f = QFont(self.font())
        f.setPixelSize(px)
        f.setWeight(weight)
        p.setFont(f)
        p.setPen(color)
        p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, QFontMetricsF(f).elidedText(text, Qt.ElideRight, r.width()))

    def paintEvent(self, _e):
        t = self.m.player.current
        if not t:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        k, b, playing = self.k, self._box(), self.m.player.is_playing()
        p.setPen(Qt.NoPen)
        for i in range(5):                            # ombre légère
            p.setBrush(QColor(0, 0, 0, 13))
            p.drawRoundedRect(b.adjusted(-i, -i + 2, i, i + 2), _mix(18, 26, k) + i, _mix(18, 26, k) + i)
        path = QPainterPath()
        path.addRoundedRect(b, _mix(18, 26, k), _mix(18, 26, k))
        p.fillPath(path, QColor(16, 16, 18, 250))
        side = _mix(26, 76, k)
        cx, cy = _mix(5, 14, k), _mix(5, 14, k)
        cov = QRectF(b.x() + cx, b.y() + cy, side, side)
        clip = QPainterPath()
        clip.addRoundedRect(cov, _mix(13, 14, k), _mix(13, 14, k))
        p.save()
        p.setClipPath(clip)
        pm = self._cover(t)
        p.drawPixmap(cov, pm, QRectF(pm.rect()))
        p.restore()
        tint = self.m.mini.tint
        tint = QColor(tint) if tint is not None and tint.alpha() else QColor("#ffffff")
        a = max(0.0, 1 - k * 2.4)
        if a > 0:                                     # petite : titre et barres
            p.setOpacity(a)
            self._text(p, QRectF(b.x() + 40, b.y(), b.width() - 84, b.height()), t["title"], 12, QFont.DemiBold,
                       QColor("#ffffff"))
            self._bars(p, b.right() - 27, b.center().y(), tint, playing)
        a = max(0.0, (k - 0.45) / 0.55)
        if a > 0:
            p.setOpacity(a)
            x, w = b.x() + 104, b.width() - 104 - 40
            self._text(p, QRectF(x, b.y() + 11, w, 19), t["title"], 14, QFont.Bold, QColor("#ffffff"))
            self._text(p, QRectF(x, b.y() + 29, w, 17), t["artist"] or tr("Artiste inconnu"), 12, QFont.Normal,
                       QColor(255, 255, 255, 160))
            liked = bool(t.get("liked"))
            for name, (c, r) in self._buttons().items():
                if name == "play":
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor("#ffffff"))
                    p.drawEllipse(c, r, r)
                elif name == self._over_btn:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(255, 255, 255, 30))
                    p.drawEllipse(c, r, r)
                icon = {"like": "heart_full" if liked else "heart", "play": "pause" if playing else "play"}.get(name, name)
                color = "#111111" if name == "play" else (tint.name() if name == "like" and liked else "#ffffff")
                s = {"close": 10}.get(name, 15)
                gfx.icon(icon, color).paint(p, QRectF(c.x() - s / 2, c.y() - s / 2, s, s).toRect())
            total = max(1.0, (t.get("duration") or 1) * 1000)
            line = QRectF(x, b.bottom() - 13, b.width() - 104 - 20, 3)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 40))
            p.drawRoundedRect(line, 1.5, 1.5)
            p.setBrush(tint)
            p.drawRoundedRect(QRectF(line.x(), line.y(), line.width() * min(1.0, self._pos / total), 3), 1.5, 1.5)
        p.end()

    def _bars(self, p, x, y, color, playing):
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        now = time.perf_counter()
        for i in range(4):
            h = 4 + (9 * abs(math.sin(now * (3.1 + i * 0.7) + i * 1.4)) if playing and motion() else 3 if playing else 0)
            p.drawRoundedRect(QRectF(x + i * 4.5, y - h / 2, 2.6, h), 1.3, 1.3)

    # ------------------------------------------------------------------ souris
    def _button_at(self, pos):
        if self.k < 0.7:
            return None
        return next((n for n, (c, r) in self._buttons().items()
                     if (pos.x() - c.x()) ** 2 + (pos.y() - c.y()) ** 2 <= (r + 3) ** 2), None)

    def mouseMoveEvent(self, e):
        inside = self._box().contains(e.position())
        self._over = inside
        self._open(inside or time.monotonic() < self._until)
        b = self._button_at(e.position())
        if b != self._over_btn:
            self._over_btn = b
            self.update()
        self.setCursor(Qt.PointingHandCursor if inside else Qt.ArrowCursor)

    def leaveEvent(self, e):
        self._over, self._over_btn = False, None
        QTimer.singleShot(250, self._settle)
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if not self._box().contains(e.position()):
            return
        m = self.m
        if e.button() == Qt.RightButton:
            menu = m._new_menu()
            menu.addAction("Ouvrir 4tafy", self._restore)
            menu.addAction("Ne plus afficher cette pastille", self.turn_off)
            return menu.exec(e.globalPosition().toPoint())
        if e.button() != Qt.LeftButton:
            return
        b = self._button_at(e.position())
        if b == "close":
            self._closed = True
            self.sync()
        elif b == "like":
            m._like_current()
        elif b == "prev":
            m.player.prev()
        elif b == "next":
            m.player.next()
        elif b == "play":
            m.toggle_play()
        else:
            self._restore()
        self.update()

    def _restore(self):
        self.m.show_main()
        self.sync()

    def turn_off(self):
        """Clic droit : coupée pour de bon (à rallumer dans Paramètres)."""
        self.m.settings["pill"] = False
        self.m.settings.save()
        self.sync()
