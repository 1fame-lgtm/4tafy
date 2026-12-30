"""Mode ambiance : après deux minutes sans toucher la souris ni le clavier pendant qu'un son joue, 4tafy s'efface.
Il ne reste que la pochette, les paroles et l'heure, sur les couleurs du son. Le moindre geste ramène l'interface.

S'ouvre aussi à la main : Ctrl+Maj+A, ou Paramètres → Lecture. Se coupe au même endroit."""
import threading
import time

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QTime, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from . import graphics as gfx
from .stage_view import LyricRoll, cached_lines, motion, soft_shadow

IDLE = 120_000                 # ms sans rien toucher
AWAY = 6                       # pixels : un bureau qui tremble ne compte pas comme un geste
WAKE = (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.KeyPress, QEvent.ShortcutOverride, QEvent.Wheel,
        QEvent.TouchBegin)
KEEP = (Qt.Key_Space, Qt.Key_MediaPlay, Qt.Key_MediaTogglePlayPause, Qt.Key_MediaPause, Qt.Key_MediaNext,
        Qt.Key_MediaPrevious, Qt.Key_VolumeUp, Qt.Key_VolumeDown, Qt.Key_VolumeMute)   # marchent sans quitter le mode


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class Watcher(QObject):
    """Compte le temps sans geste dans 4tafy, et ouvre le mode ambiance quand il le faut."""

    def __init__(self, main):
        super().__init__(main)
        self.m = main
        self.view = None
        self._pos = QCursor.pos()
        self._idle = QTimer(self, singleShot=True, interval=IDLE, timeout=self._due)
        main.player.playing_changed.connect(lambda _on: self._arm())
        QApplication.instance().installEventFilter(self)
        self._arm()

    def _arm(self):
        """Le compte (re)part de zéro ; rien ne tourne si c'est coupé ou si aucun son ne joue."""
        if self.m.settings["ambient"] and self.m.player.is_playing():
            self._idle.start()
        else:
            self._idle.stop()

    def restart(self):
        self._arm()

    def eventFilter(self, _obj, e):
        k = e.type()
        if k == QEvent.MouseMove:
            pos = e.globalPosition().toPoint()
            if (pos - self._pos).manhattanLength() < AWAY:
                return False                      # Qt redit parfois la même position sans que la souris bouge
            self._pos = pos
        elif k not in WAKE:
            return False
        if self.view is not None and not self.view.closing:
            if k == QEvent.MouseMove and time.perf_counter() - self.view.born < 0.8:
                return False                      # ouvert à la main : on laisse le temps de lâcher la souris
            if k in (QEvent.KeyPress, QEvent.ShortcutOverride) and e.key() in KEEP:
                return False
            if k == QEvent.ShortcutOverride:      # Échap, Ctrl+F… : la touche revient ici, sans faire son action
                e.accept()
                return True
            self.view.leave()
            self._arm()
            return k != QEvent.MouseMove          # ce clic ou cette touche sert seulement à revenir
        if self._idle.isActive():
            self._idle.start()
        return False

    def _due(self):
        m = self.m
        if not m.isVisible() or m.isMinimized() or m.immersive or m.cinema.view or QApplication.activeModalWidget() or \
                QApplication.activePopupWidget() or not m.player.is_playing():
            return self._arm()
        self.open()

    def open(self):
        if self.view is not None or self.m.cinema.view is not None or not self.m.player.current:
            return
        self._idle.stop()
        self._pos = QCursor.pos()
        self.m.queue_panel.close_panel()
        self.view = AmbientView(self.m)
        self.view.gone.connect(self._closed)

    def _closed(self):
        self.view = None
        self._arm()


class AmbientView(QWidget):
    gone = Signal()
    _got = Signal(str)

    def __init__(self, main):
        super().__init__(main.bg)
        self.m = main
        self.born = time.perf_counter()
        self.closing = False
        self._k, self._goal = 0.0 if motion() else 1.0, 1.0
        self._cols = self._cols_from = None
        self._mix, self._mix_t0, self._phase = 1.0, 0.0, 0.0
        self._cover = self._cover_old = self._shadow = None
        self._bg, self._bg_at, self._key = None, 0.0, None
        self.roll = LyricRoll(2, 34, 0.68, self, wrap=True)
        self.setCursor(Qt.BlankCursor)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self._last = time.perf_counter()
        self._timer = QTimer(self, interval=33, timeout=self._tick)
        p = main.player
        p.track_changed.connect(self._track)
        p.position_changed.connect(self._pos)
        self._got.connect(self._lines_ready)
        main.bg.installEventFilter(self)
        self._place()
        self._track(p.current)
        self.show()
        self.raise_()
        main.outline.raise_()
        self._timer.start()

    # ------------------------------------------------------------------ place
    def eventFilter(self, obj, e):
        if e.type() == QEvent.Resize and obj is self.m.bg:
            self._place()
        return False

    def _place(self):
        mg = self.m.bg.margin
        self.setGeometry(self.m.bg.rect().adjusted(mg, mg, -mg, -mg))
        W, H = self.width(), self.height()
        self.side = int(min(H * 0.54, W * 0.31))
        self.left = int(W * 0.076)
        self.top = int((H - self.side) / 2 - H * 0.045)
        x = self.left + self.side + int(W * 0.066)
        self.roll.set_px(max(20, min(46, int(min(W * 0.027, H * 0.052)))))
        self.roll.setFixedWidth(max(100, W - x - int(W * 0.04)))
        self.roll.move(x, self.top + (self.side - self.roll.height()) // 2)
        self._shadow = None
        self._load_cover()
        self._bg = None

    # ------------------------------------------------------------------ contenu
    def _load_cover(self):
        t = self.m.player.current
        if t:
            dpr = self.devicePixelRatioF()
            pm = QPixmap(gfx.track_cover(t, int(self.side * dpr), int(18 * dpr)))
            pm.setDevicePixelRatio(dpr)
            self._cover = pm

    def _track(self, t):
        if not t:
            return self.leave()
        from .karaoke import cover_color, palette_from_cover
        cols = palette_from_cover(t, cover_color(t, self.m.settings.colors["accent"]))
        if self._cols is not None and motion():
            self._cols_from, self._cover_old, self._mix = self._cols, self._cover, 0.0
            self._mix_t0 = time.perf_counter()
        self._cols = cols
        self._load_cover()
        lines = cached_lines(t)
        self.roll.set_lines(lines)
        self.roll.set_time(self.m.player.mp.position() / 1000, jump=True)
        if not lines:                              # pas encore sur l'ordinateur : cherchées en arrière-plan
            tid = t["id"]

            def work(track=dict(t)):
                try:
                    from . import lyrics as L
                    L.load(track, False, lib=self.m.lib)
                    self._got.emit(tid)
                except Exception:
                    pass
            threading.Thread(target=work, daemon=True).start()
        self._bg = None
        self.update()

    def _lines_ready(self, tid):
        t = self.m.player.current
        if t and t["id"] == tid and not self.closing:
            self.roll.set_lines(cached_lines(t))
            self.roll.set_time(self.m.player.mp.position() / 1000, jump=True)
            self.update()

    def _pos(self, ms):
        self.roll.set_time(ms / 1000)

    # ------------------------------------------------------------------ vie
    def leave(self):
        if self.closing:
            return
        self.closing, self._goal = True, 0.0
        self.unsetCursor()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        if not motion():
            self._k = 0.0
        self._last = time.perf_counter()
        self._timer.setInterval(16)

    def _tick(self):
        now = time.perf_counter()
        dt, self._last = min(0.1, now - self._last), now
        old = self._k
        if self._k != self._goal:
            step = dt / (0.28 if self.closing else 1.1)
            self._k = min(self._goal, self._k + step) if self._goal > self._k else max(self._goal, self._k - step)
        if self.closing and self._k <= 0:
            self._timer.stop()
            self.m.bg.removeEventFilter(self)
            self.hide()
            self.gone.emit()
            self.deleteLater()
            return
        if self._mix < 1:
            self._mix = min(1.0, (now - self._mix_t0) / 0.9)
        if motion() and self.m.player.is_playing():
            self._phase += dt
        clock = QTime.currentTime().toString("HH:mm")
        if old != self._k or self._mix < 1 or now - self._bg_at > (0.1 if self.m.player.is_playing() and motion() else 1.0) or clock != self._key:
            self._key = clock
            self._fresh = True
            self.update()

    _fresh = True

    def _back(self):
        """Fond aux couleurs du son : recalculé dix fois par seconde au plus, puis simplement recopié."""
        if self._bg is None or self._fresh:
            from .karaoke import blend_colors, mesh_image
            cols = blend_colors(self._cols_from, self._cols, self._mix)
            self._bg = mesh_image(cols, self.width(), self.height(), self._phase)
            self._bg_at, self._fresh = time.perf_counter(), False
        return self._bg

    def paintEvent(self, _e):
        if not self._cols:
            return
        # d'abord le fond recouvre l'interface, ensuite la pochette et les textes arrivent : jamais deux textes mêlés
        kb, k = _smooth(self._k / 0.5), _smooth((self._k - 0.45) / 0.55)
        W, H = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        if not self.m._filled():                   # coins ronds de la fenêtre
            path, rad = QPainterPath(), self.m.settings["radius"]
            path.addRoundedRect(QRectF(self.rect()), rad, rad)
            p.setClipPath(path)
        p.setOpacity(kb)
        p.drawImage(QRectF(self.rect()), self._back())
        p.fillRect(self.rect(), QColor(8, 8, 12, 60))
        p.setOpacity(k)
        # tout arrive en douceur : la pochette grandit un peu, le texte monte
        z = 0.95 + 0.05 * k
        c = QPointF(self.left + self.side / 2, self.top + self.side / 2)
        r = QRectF(c.x() - self.side * z / 2, c.y() - self.side * z / 2, self.side * z, self.side * z)
        if self._shadow is None:
            self._shadow = soft_shadow(self.side, 18, 38, 20)
        pm, pad = self._shadow
        p.drawPixmap(r.adjusted(-pad, -pad, pad, pad + 20), pm, QRectF(pm.rect()))
        if self._mix < 1 and self._cover_old is not None:
            p.drawPixmap(r, self._cover_old, QRectF(self._cover_old.rect()))
            p.setOpacity(k * self._mix)
        if self._cover is not None:
            p.drawPixmap(r, self._cover, QRectF(self._cover.rect()))
        p.setOpacity(k)
        self._texts(p, W, H, 14 * (1 - k))
        p.end()
        fade = k                                   # les paroles suivent le fondu
        if self.roll.alpha != fade:
            self.roll.alpha = fade
            self.roll.update()

    def _texts(self, p, W, H, dy):
        t = self.m.player.current
        if not t:
            return
        white, soft = QColor("#ffffff"), QColor(255, 255, 255, 175)
        clock = QTime.currentTime().toString("HH:mm")
        f = QFont(self.font())
        f.setPixelSize(max(34, int(H * 0.085)))
        f.setWeight(QFont.Normal)
        fm = QFontMetricsF(f)
        cw = fm.horizontalAdvance(clock)
        right, base = W - self.left, H - max(34, H * 0.075) + dy
        p.setFont(f)
        p.setPen(white)
        p.drawText(QPointF(right - cw, base), clock)
        title, artist = t.get("title") or "", t.get("artist") or ""
        if self.roll.lines:                        # titre et artiste sur une ligne, sous la pochette
            f1, f2 = QFont(self.font()), QFont(self.font())
            f1.setPixelSize(max(19, int(H * 0.034)))
            f1.setWeight(QFont.Bold)
            f2.setPixelSize(max(15, int(H * 0.025)))
            m1, m2 = QFontMetricsF(f1), QFontMetricsF(f2)
            room = right - cw - 40 - self.left
            a = m2.elidedText(artist, Qt.ElideRight, room * 0.4)
            s = m1.elidedText(title, Qt.ElideRight, room - (m2.horizontalAdvance(a) + 14 if a else 0))
            p.setFont(f1)
            p.drawText(QPointF(self.left, base), s)
            p.setFont(f2)
            p.setPen(soft)
            p.drawText(QPointF(self.left + m1.horizontalAdvance(s) + 14, base), a)
        else:                                      # pas de paroles : titre et artiste en grand, à côté
            x = self.roll.x()
            f1, f2 = QFont(self.font()), QFont(self.font())
            f1.setPixelSize(max(28, int(H * 0.075)))
            f1.setWeight(QFont.ExtraBold)
            f2.setPixelSize(max(17, int(H * 0.034)))
            m1, m2 = QFontMetricsF(f1), QFontMetricsF(f2)
            y = self.top + self.side / 2 + dy
            p.setFont(f1)
            p.drawText(QPointF(x, y), m1.elidedText(title, Qt.ElideRight, self.roll.width()))
            p.setFont(f2)
            p.setPen(soft)
            p.drawText(QPointF(x, y + m2.height() + 10), m2.elidedText(artist, Qt.ElideRight, self.roll.width()))
        # avancée du son : un trait fin tout en bas
        dur = self.m.player.mp.duration() or (t.get("duration") or 0) * 1000
        if dur > 0:
            p.setPen(Qt.NoPen)
            p.fillRect(QRectF(0, H - 2, W, 2), QColor(255, 255, 255, 38))
            p.fillRect(QRectF(0, H - 2, W * min(1.0, self.m.player.mp.position() / dur), 2), QColor(255, 255, 255, 215))
