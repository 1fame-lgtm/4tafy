"""Mode cinéma : le son en cours sur tout l'écran, sans les paroles, dans sept styles faits avec sa pochette.

S'ouvre avec le bouton à côté de « J'aime » ou Ctrl+Maj+C. Les commandes n'apparaissent que si la souris bouge ;
flèches gauche et droite pour changer de style, Échap pour revenir. Le style choisi est gardé.

Les fonds sont calculés sur une petite image, agrandie ensuite : c'est flou ou sombre, et bien plus rapide."""
import math
import random
import threading
import time

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap, QPolygonF, QRadialGradient, QTransform)
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QWidget

from . import graphics as gfx
from .stage_view import motion, soft_shadow

STYLES = [("film", "Film"), ("vinyl", "Vinyle"), ("spectrum", "Spectre"), ("mirror", "Reflet"), ("wall", "Mur"), ("rain", "Pluie"),
          ("kaleido", "Kaléidoscope")]
KEYS = [k for k, _n in STYLES]
DOCK_ROOM = 104            # bas de l'écran gardé libre pour les commandes : jamais de texte dessous
BLACK = 0.35               # ouverture : jusque-là on passe au noir, ensuite l'image apparaît
HIDE = 2600                # ms sans bouger la souris avant de cacher les commandes
INK = QColor(8, 8, 12)


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _white(a):
    return QColor(255, 255, 255, int(a))


def _square(t, size, radius=0):
    """Pochette à la bonne taille, sans passer par le cache commun (ces grandes images le rempliraient)."""
    size = max(8, int(size))
    pm = gfx.load_square(t.get("cover"), size) or \
        gfx.generated_cover(t.get("title", "") + t.get("artist", ""), size)
    return gfx._rounded(pm, radius) if radius else pm


class Cinema(QObject):
    """Ouvre et ferme le mode cinéma."""

    def __init__(self, main):
        super().__init__(main)
        self.m = main
        self.view = None

    def toggle(self):
        if self.view is not None:
            return self.view.leave()
        if not self.m.player.current:
            return self.m.toast("Lance d'abord un son.")
        self.m.set_immersive(False)
        self.m.queue_panel.close_panel()
        self.view = CinemaView(self.m)
        self.view.gone.connect(self._closed)

    def _closed(self):
        self.view = None
        self.m.restyle_shape()


class _Dock(QFrame):
    """Commandes du bas : styles, lecture, fermer. Glisse sous l'écran quand on ne touche plus à rien."""

    def __init__(self, view):
        super().__init__(view)
        self.v = view
        m = view.m
        self.setObjectName("cinedock")
        self.setCursor(Qt.ArrowCursor)
        self.setFixedHeight(56)
        self.setStyleSheet(
            "#cinedock{background:rgba(18,18,24,225);border:none;border-radius:28px}"
            "#cinedock QPushButton{border:none;border-radius:18px;background:transparent;color:rgba(255,255,255,170);"
            "font-size:13px;font-weight:600;min-height:36px;max-height:36px;padding:0 13px}"
            "#cinedock QPushButton:hover{background:rgba(255,255,255,22);color:white}"
            "#cinedock QPushButton:checked{background:rgba(255,255,255,40);color:white}"
            "#cinedock QPushButton[round=\"1\"]{padding:0;min-width:36px;max-width:36px}")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 10, 0)
        lay.setSpacing(2)
        self.styles = {}
        for key, name in STYLES:
            b = self._btn(name, "", lambda _=0, k=key: view.set_style(k))
            b.setCheckable(True)
            self.styles[key] = b
            lay.addWidget(b)
        self.gap = QFrame()
        self.gap.setFixedSize(1, 22)
        self.gap.setStyleSheet("background:rgba(255,255,255,36)")
        lay.addSpacing(8)
        lay.addWidget(self.gap)
        lay.addSpacing(8)
        self.like = self._btn("", "J'aime", m._like_current)
        self.play = self._btn("", "Lecture / Pause (Espace)", m.toggle_play)
        prev = self._btn("", "Précédent (Ctrl+←)", m.player.prev)
        nxt = self._btn("", "Suivant (Ctrl+→)", lambda: m.player.next())
        close = self._btn("", "Quitter le mode cinéma (Échap)", view.leave)
        prev.setIcon(gfx.icon("prev", "#ffffff"))
        nxt.setIcon(gfx.icon("next", "#ffffff"))
        close.setIcon(gfx.icon("close", "#ffffff"))
        for b in (self.like, prev, self.play, nxt):
            lay.addWidget(b)
        lay.addSpacing(8)
        lay.addWidget(close)
        self.sync()

    def _btn(self, text, tip, fn):
        b = QPushButton(text)
        b.setFocusPolicy(Qt.NoFocus)                # les touches restent au mode cinéma
        b.setCursor(Qt.PointingHandCursor)
        if tip:
            b.setToolTip(tip)
        if not text:
            b.setProperty("round", "1")
            b.setIconSize(QSize(18, 18))
        b.clicked.connect(lambda: fn())
        b.clicked.connect(self.sync)
        return b

    def sync(self, *_a):
        t = self.v.m.player.current
        liked = bool(t and t.get("liked"))
        self.like.setIcon(gfx.icon("heart_full" if liked else "heart", "#ffffff"))
        self.play.setIcon(gfx.icon("pause" if self.v.m.player.is_playing() else "play", "#ffffff"))
        for k, b in self.styles.items():
            b.setChecked(k == self.v.style)

    def fit(self, width):
        """Écran étroit : seul le nom du style en cours reste (les flèches changent toujours de style)."""
        for b in self.styles.values():
            b.setVisible(True)
        self.layout().activate()
        if self.sizeHint().width() > width - 40:
            for k, b in self.styles.items():
                b.setVisible(k == self.v.style)
        self.layout().activate()
        self.setFixedWidth(self.sizeHint().width())


class CinemaView(QWidget):
    gone = Signal()
    _wall_got = Signal(object)

    def __init__(self, main):
        super().__init__(main.bg)
        from .karaoke import N_BANDS, SpectrumLoader
        self.m = main
        self.closing = False
        self._full = False                          # c'est nous qui avons mis la fenêtre en plein écran
        self._was_max = main.isMaximized()
        self._k = 0.0
        s = main.settings["cinema_style"]
        self.style = s if s in KEYS else KEYS[0]
        self.track = None
        self._res, self._cols, self._bg = {}, None, None
        self._bg_at = 0.0
        self._old, self._txt_old, self._mix = None, None, 1.0
        self._phase, self._speed, self._idle_at = 0.0, 0.0, 0.0
        self._cost = 0.008
        self._bands, self._levels, self._bass = None, [0.0] * N_BANDS, 0.0
        self._pos_ms, self._pos_wall = 0, time.perf_counter()
        self._wall, self._wall_k, self._wall_ids = [], 0.0, 0
        self._grain = None
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self._loader = SpectrumLoader(self)
        self._loader.ready.connect(self._on_bands)
        self._wall_got.connect(self._on_wall)
        self.dock = _Dock(self)
        self._dock_y, self._dock_goal = 0.0, 0.0    # 0 = caché sous l'écran, 1 = en place
        self._hide = QTimer(self, singleShot=True, interval=HIDE, timeout=self._sleep)
        self._mouse = None
        p = main.player
        p.track_changed.connect(self._track)
        p.playing_changed.connect(self.dock.sync)
        main.bg.installEventFilter(self)
        main.installEventFilter(self)
        self._place()
        self._track(p.current)
        self.show()
        self.raise_()
        self.setFocus()
        self._last = time.perf_counter()
        self._timer = QTimer(self, interval=16, timeout=self._tick)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.start()
        self._wake()

    # ------------------------------------------------------------------ fenêtre
    def eventFilter(self, obj, e):
        if obj is self.m.bg and e.type() == QEvent.Resize:
            self._place()
        elif obj is self.m and e.type() == QEvent.WindowStateChange and self._full and not self.closing and \
                not self.m.isFullScreen() and not self.m.isMinimized():
            self._full = False                      # sorti du plein écran par Windows
            self.leave()
        return False

    def _area(self):
        """Toute la fenêtre, sans la marge de son ombre (il n'y en a pas en plein écran)."""
        mg = 0 if self.m._filled() else self.m.bg.margin
        return self.m.bg.rect().adjusted(mg, mg, -mg, -mg)

    def _place(self):
        self.setGeometry(self._area())
        self.raise_()                               # au-dessus du liseré de la fenêtre
        self._res, self._bg, self._old, self._grain = {}, None, None, None
        self.dock.fit(self.width())
        self._place_dock()

    def _place_dock(self):
        d = self.dock
        y = self.height() + 8 - (56 + 8 + 22) * _smooth(self._dock_y)
        d.move((self.width() - d.width()) // 2, int(y))

    def _fullscreen(self, on):
        if on and not self.m.isFullScreen():
            self._full = True
            self.m.showFullScreen()
        elif not on and self._full:
            self._full = False
            if self.m.isFullScreen():
                self.m.showMaximized() if self._was_max else self.m.showNormal()

    def leave(self):
        if self.closing:
            return
        self.closing = True
        self._dock_goal = 0.0
        self._hide.stop()
        self.unsetCursor()

    def _end(self):
        self._timer.stop()
        self._loader.stop()
        self.m.bg.removeEventFilter(self)
        self.m.removeEventFilter(self)
        self.hide()
        self.m.activateWindow()
        self.m.setFocus()
        self.gone.emit()
        self.deleteLater()

    # ------------------------------------------------------------------ souris et clavier
    def _wake(self):
        if self.closing:
            return
        self._dock_goal = 1.0
        self.unsetCursor()
        self._hide.start()

    def _sleep(self):
        if self.dock.underMouse() and self.dock.isVisible():
            return self._hide.start()
        self._dock_goal = 0.0
        self.setCursor(Qt.BlankCursor)

    def mouseMoveEvent(self, e):
        pos = e.globalPosition().toPoint()
        if self._mouse is None or (pos - self._mouse).manhattanLength() > 3:
            self._mouse = QPoint(pos)
            self._wake()

    def mousePressEvent(self, _e):
        self._wake()

    def mouseDoubleClickEvent(self, _e):
        self.leave()

    def wheelEvent(self, e):
        e.accept()                                  # rien ne bouge derrière

    def event(self, e):
        if e.type() == QEvent.ShortcutOverride:
            ctrl = e.modifiers() & Qt.ControlModifier
            keep = e.key() in (Qt.Key_Space, Qt.Key_MediaPlay, Qt.Key_MediaTogglePlayPause, Qt.Key_MediaPause,
                               Qt.Key_MediaNext, Qt.Key_MediaPrevious) or \
                ctrl and e.key() in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_L, Qt.Key_S)
            if not keep:                            # Ctrl+F, Ctrl+K… ouvriraient quelque chose derrière l'image
                e.accept()
                return True
        return super().event(e)

    def keyPressEvent(self, e):
        k = e.key()
        cinema = k == Qt.Key_C and e.modifiers() & Qt.ControlModifier and e.modifiers() & Qt.ShiftModifier
        if k in (Qt.Key_Escape, Qt.Key_F11) or cinema:
            self.leave()
        elif k in (Qt.Key_Left, Qt.Key_Right):
            i = KEYS.index(self.style) + (1 if k == Qt.Key_Right else -1)
            self.set_style(KEYS[i % len(KEYS)])
            self._wake()

    # ------------------------------------------------------------------ contenu
    def _change(self):
        """Avant un changement de style ou de son : l'image actuelle est gardée, elle s'effacera sur la nouvelle."""
        if self.track is None or not motion() or self.closing or self._k <= BLACK:
            self._old, self._mix = None, 1.0
            return
        pm = QPixmap(self.size())
        pm.fill(INK)
        p = QPainter(pm)
        self._scene(p)
        p.end()
        self._old, self._txt_old, self._mix = pm, (self.style, self.track), 0.0

    def set_style(self, key):
        if key != self.style and not self.closing:
            self._change()
            self.style = key
            self._res, self._bg = {}, None
            self.m.settings["cinema_style"] = key
            self.m.settings.save()
            self.dock.fit(self.width())
            self._place_dock()
            self.update()
        self.dock.sync()

    def _track(self, t):
        if not t:
            return self.leave()
        if self.track is not None and t["id"] == self.track["id"]:
            return self.dock.sync()
        self._change()
        from .karaoke import cover_color, palette_from_cover
        self.track = dict(t)
        self._cols = palette_from_cover(t, cover_color(t, self.m.settings.colors["accent"]))
        self._res, self._bg, self._bands = {}, None, None
        self._loader.load(t["id"], t.get("path"), t.get("duration") or 0, self.m.player.next_track())
        self.dock.sync()
        self.update()

    def _on_bands(self, tid, bands):
        if self.track and tid == self.track["id"]:
            self._bands = bands

    def _load_wall(self, size):
        """Les pochettes du mur, lues en arrière-plan : le mur apparaît quand elles sont prêtes."""
        paths = list({t["cover"] for t in self.m.lib.all_tracks() if t.get("cover")})
        random.shuffle(paths)
        self._wall_ids += 1
        run = self._wall_ids

        def work():
            out = []
            for path in paths[:120]:
                img = QImage(str(path))
                if not img.isNull():
                    s = min(img.width(), img.height())
                    img = img.copy((img.width() - s) // 2, (img.height() - s) // 2, s, s)
                    out.append(img.scaled(size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
                if len(out) >= 48:
                    break
            try:
                self._wall_got.emit((run, out))
            except RuntimeError:                    # mode fermé entre-temps
                pass
        threading.Thread(target=work, daemon=True).start()

    def _on_wall(self, got):
        if got[0] == self._wall_ids:
            self._wall, self._wall_k = got[1], 0.0 if motion() else 1.0
            self._res.pop("strips", None)

    # ------------------------------------------------------------------ vie
    def _now(self):
        """Position du son en secondes : le lecteur ne la donne que par à-coups, l'horloge comble les trous."""
        ms, wall = self.m.player.mp.position(), time.perf_counter()
        if ms != self._pos_ms:
            self._pos_ms, self._pos_wall = ms, wall
        return (ms + min(400.0, (wall - self._pos_wall) * 1000)) / 1000

    def _listen(self, dt, playing):
        row = None
        if self._bands is not None and playing:
            i = int(self._now() * 30)
            if 0 <= i < len(self._bands):
                row = self._bands[i]
        up, down = 1 - math.exp(-dt * 26), 1 - math.exp(-dt * 7)
        for b, old in enumerate(self._levels):
            goal = row[b] / 255.0 if row is not None else 0.0
            self._levels[b] = old + (goal - old) * (up if goal > old else down)
        self._bass = sum(self._levels[:8]) / 8

    def _tick(self):
        now = time.perf_counter()
        dt, self._last = min(0.1, now - self._last), now
        if self.m.isMinimized() and not self.closing:
            return
        if self.geometry() != self._area():         # Windows annonce parfois le plein écran après la nouvelle taille
            self._place()
        live, playing = motion(), self.m.player.is_playing()
        old_k = self._k
        if self.closing:
            self._k = max(0.0, self._k - dt / 0.5) if live else 0.0
            if self._k <= BLACK:
                self._fullscreen(False)             # la fenêtre reprend sa taille pendant le noir
            if self._k <= 0:
                return self._end()
        elif self._k < 1:
            self._k = min(1.0, self._k + dt / 0.95) if live else 1.0
            if self._k >= BLACK > old_k:
                self._fullscreen(True)
            if self._k >= 1:
                self.setAttribute(Qt.WA_OpaquePaintEvent)   # Qt ne redessine plus l'interface cachée derrière
        busy = self._k != old_k or self._mix < 1
        if self._mix < 1:
            self._mix = min(1.0, self._mix + dt / 0.75)
            if self._mix >= 1:
                self._old = self._txt_old = None
        if self._dock_y != self._dock_goal:
            step = dt / 0.28 if live else 1.0
            self._dock_y = min(self._dock_goal, self._dock_y + step) if self._dock_goal > self._dock_y else \
                max(self._dock_goal, self._dock_y - step)
            self._place_dock()
        if live:
            self._speed += ((1.0 if playing else 0.0) - self._speed) * (1 - math.exp(-dt * 2.5))   # le disque ralentit
            self._phase += dt * self._speed
            self._listen(dt, playing)
            if self._wall_k < 1 and self._wall:
                self._wall_k, busy = min(1.0, self._wall_k + dt / 0.9), True
        if busy or live and (self._speed > 0.01 or self._bass > 0.005) or now - self._idle_at > 0.5:
            self._idle_at = now
            self.update()
        # un très grand écran demande plus de calcul : moins d'images par seconde, mais l'interface reste vive
        self._timer.setInterval(int(min(50, max(16, self._cost * 1500))))

    # ------------------------------------------------------------------ dessin
    def paintEvent(self, _e):
        t0 = time.perf_counter()
        p = QPainter(self)
        if self._k < BLACK:                         # la lumière baisse
            p.fillRect(self.rect(), QColor(0, 0, 0, int(255 * _smooth(self._k / BLACK))))
            return
        self._scene(p)
        if self._old is not None and self._mix < 1:
            p.setOpacity(1 - _smooth(self._mix))
            p.drawPixmap(0, 0, self._old)
            p.setOpacity(1)
        # les textes ne se croisent jamais : l'ancien s'efface, puis le nouveau arrive
        if self._txt_old is not None and self._mix < 0.5:
            self._texts(p, *self._txt_old, 1 - self._mix * 2)
        else:
            self._texts(p, self.style, self.track, 1.0 if self._txt_old is None else self._mix * 2 - 1)
        self._progress(p)
        dark = 1 - _smooth((self._k - BLACK) / (1 - BLACK))
        if dark > 0:
            p.fillRect(self.rect(), QColor(0, 0, 0, int(255 * dark)))
        p.end()
        self._cost += (time.perf_counter() - t0 - self._cost) * 0.15

    def _scene(self, p):
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        getattr(self, "_draw_" + self.style)(p, self.width(), self.height())
        p.resetTransform()
        p.setOpacity(1)

    def _get(self, key, make):
        if key not in self._res:
            self._res[key] = make()
        return self._res[key]

    def _small(self, paint):
        """Fait un fond sur une image deux fois plus petite, puis l'agrandit."""
        W, H = self.width(), self.height()
        f = max(0.3, min(0.5, 960 / max(1, W)))
        img = self._get("small", lambda: QImage(max(2, int(W * f)), max(2, int(H * f)), QImage.Format_RGB32))
        q = QPainter(img)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        q.scale(img.width() / W, img.height() / H)
        paint(q, W, H)
        q.end()
        return img

    def _mesh(self, W, H):
        """Couleurs de la pochette qui dérivent lentement (dix fois par seconde suffisent)."""
        now = time.perf_counter()
        if self._bg is None or now - self._bg_at > 0.1 and self._speed > 0.01 and motion():
            from .karaoke import mesh_image
            self._bg_at = now
            self._bg = QPixmap.fromImage(mesh_image(self._cols, W, H, self._phase).scaled(
                W, H, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
        return self._bg

    def _center(self, style):
        """(côté, x, y) de la pochette et ligne du titre, pour les styles centrés : tout tient au-dessus des commandes."""
        W, H = self.width(), self.height()
        tp, ap = self._sizes()
        top, room = H * 0.055, H - DOCK_ROOM - H * 0.055
        gap = {"mirror": 0.27}.get(style, 0.10)     # place sous la pochette (reflet, ombre), en part de son côté
        side = min((room - tp * 1.25 - ap * 1.7) / (1 + gap), W * 0.42)
        y = top + (room - side * (1 + gap) - tp * 1.25 - ap * 1.7) / 2
        base = y + side * (1 + gap) + tp
        k = {"kaleido": 0.72, "wall": 0.88}.get(style, 1.0)
        if k != 1:                                  # pochette plus petite, toujours centrée au même endroit
            y += side * (1 - k) / 2
            side *= k
        return side, (W - side) / 2, y, base

    def _sizes(self):
        H = self.height()
        return max(26, min(64, int(H * 0.058))), max(15, min(30, int(H * 0.029)))

    def _cover(self, p, x, y, side, radius=14, beat=0.018):
        dpr, n = self.devicePixelRatioF(), int(side)
        pm = self._get("cover", lambda: _square(self.track, n * dpr, int(radius * dpr)))
        sh, pad = self._get("shadow", lambda: soft_shadow(n, radius, 40, 22, 170))
        z = 1 + beat * self._bass
        r = QRectF(x + side * (1 - z) / 2, y + side * (1 - z) / 2, side * z, side * z)
        p.drawPixmap(r.adjusted(-pad, -pad, pad, pad + 22), sh, QRectF(sh.rect()))
        p.drawPixmap(r, pm, QRectF(pm.rect()))

    def _vignette(self, q, W, H, edge=190, mid=0, reach=0.72):
        g = QRadialGradient(QPointF(W / 2, H / 2), math.hypot(W, H) * reach)
        g.setColorAt(0, QColor(8, 8, 12, mid))
        g.setColorAt(0.45, QColor(8, 8, 12, mid))
        g.setColorAt(1, QColor(8, 8, 12, edge))
        q.fillRect(QRectF(0, 0, W, H), g)

    # -- Film : la pochette en très grand, qui avance lentement entre deux bandes noires, avec le grain de la pellicule
    def _bar(self):
        return max(DOCK_ROOM - 8, int(self.height() * 0.115))

    def _draw_film(self, p, W, H):
        big = self._get("big", lambda: gfx.blurred(_square(self.track, 640), 5))
        ph, bar = self._phase, self._bar()

        def back(q, W, H):
            z = 1.22 + 0.13 * math.sin(ph * 0.07) + 0.012 * self._bass
            sw = big.width() / z
            sh = min(big.height(), sw * H / W)
            x = (big.width() - sw) * (0.5 + 0.42 * math.sin(ph * 0.053 + 1))
            y = (big.height() - sh) * (0.5 + 0.34 * math.sin(ph * 0.041))
            q.drawPixmap(QRectF(0, 0, W, H), big, QRectF(x, y, sw, sh))
            q.setCompositionMode(QPainter.CompositionMode_Screen)      # fuite de lumière
            c = QColor(self._cols[1 % len(self._cols)]).lighter(150)
            g = QRadialGradient(QPointF(W * (0.82 + 0.16 * math.sin(ph * 0.13)), H * 0.1), W * 0.55)
            for at, a in ((0, 110 + 60 * self._bass), (0.5, 38), (1, 0)):
                c.setAlpha(int(a))
                g.setColorAt(at, c)
            q.fillRect(QRectF(0, 0, W, H), g)
            q.setCompositionMode(QPainter.CompositionMode_SourceOver)
            self._vignette(q, W, H, 170, 34)
            g = QLinearGradient(0, H * 0.35, 0, H)                     # le bas plus sombre : le titre se lit toujours
            g.setColorAt(0, QColor(8, 8, 12, 0))
            g.setColorAt(1, QColor(8, 8, 12, 215))
            q.fillRect(QRectF(0, 0, W, H), g)
        p.drawImage(QRectF(0, 0, W, H), self._small(back))
        if self._grain is None:
            import numpy as np
            a = np.random.default_rng(4).integers(0, 20, (256, 256), np.uint8)
            px = np.stack([a, a, a, a], -1).copy()                     # blanc plus ou moins transparent (prémultiplié)
            self._grain = QPixmap.fromImage(QImage(px.data, 256, 256, 1024, QImage.Format_ARGB32_Premultiplied).copy())
        step = int(ph * 14)
        p.drawTiledPixmap(QRectF(0, bar, W, H - 2 * bar), self._grain, QPointF(step * 97 % 256, step * 61 % 256))
        k = _smooth((self._k - BLACK) / (1 - BLACK))
        p.fillRect(QRectF(0, 0, W, bar * k), Qt.black)
        p.fillRect(QRectF(0, H - bar * k, W, bar * k + 1), Qt.black)
        side = self._film_side()
        self._cover(p, W * 0.06, H - bar - H * 0.05 - side, side, 10, 0.01)

    def _film_side(self):
        return int(min(self.height() * 0.26, self.width() * 0.2))

    # -- Vinyle : un disque géant qui sort du bord droit et tourne avec la musique
    def _disc(self):
        W, H = self.width(), self.height()
        d = min(H * 1.3, W * 0.98)
        return d, W * 0.87, H * 0.5

    def _draw_vinyl(self, p, W, H):
        p.drawPixmap(0, 0, self._mesh(W, H))
        d, cx, cy = self._disc()
        n = int(d)

        def make():
            from .stage_view import vinyl_pixmap
            pm = vinyl_pixmap(self.track, n, 1.0)
            q = QPainter(pm)                                           # étiquette plus grande et nette
            q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            lab = int(n * 0.235)
            q.drawPixmap(QRectF(n / 2 - lab, n / 2 - lab, lab * 2, lab * 2), _square(self.track, lab * 2, lab),
                         QRectF(0, 0, lab * 2, lab * 2))
            q.setBrush(INK)
            q.setPen(QPen(QColor(0, 0, 0, 120), 3))
            q.drawEllipse(QPointF(n / 2, n / 2), n * 0.012, n * 0.012)
            q.end()
            return pm
        pm = self._get("disc", make)
        g = QRadialGradient(QPointF(cx, cy + 14), d * 0.56)            # ombre du disque
        g.setColorAt(0.86, QColor(0, 0, 0, 150))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy + 14), d * 0.56, d * 0.56)
        p.save()
        p.translate(cx, cy)
        p.rotate(self._phase * 66 % 360)                               # plus lent qu'un vrai 33 tours : plus doux en grand
        p.drawPixmap(QPointF(-n / 2, -n / 2), pm)
        p.restore()
        shine = self._get("shine", lambda: self._shine(n))             # reflets : eux ne tournent pas
        p.setOpacity(0.75 + 0.25 * self._bass)
        p.drawPixmap(QRectF(cx - n / 2, cy - n / 2, n, n), shine, QRectF(shine.rect()))
        p.setOpacity(1)

    @staticmethod
    def _shine(n):
        from PySide6.QtGui import QConicalGradient
        m = max(2, n // 2)
        pm = QPixmap(m, m)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.Antialiasing)
        g = QConicalGradient(QPointF(m / 2, m / 2), 20)
        for mid in (0.30, 0.80):
            for at, a in ((-0.09, 0), (0, 46), (0.09, 0)):
                g.setColorAt(mid + at, _white(a))
        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        path.addEllipse(QPointF(m / 2, m / 2), m / 2 - 1, m / 2 - 1)
        path.addEllipse(QPointF(m / 2, m / 2), m * 0.238, m * 0.238)
        q.fillPath(path, g)
        q.end()
        return pm

    # -- Spectre : le vrai spectre du son part de la pochette vers les deux bords de l'écran
    def _draw_spectrum(self, p, W, H):
        p.drawPixmap(0, 0, self._mesh(W, H))
        side, x, y, _b = self._center("spectrum")
        mid, pitch = y + side / 2, max(9.0, W / 150)
        bw, room = pitch * 0.46, x - 34
        n = max(4, int(room / pitch))
        p.setPen(Qt.NoPen)
        p.setBrush(Qt.white)
        last = len(self._levels) - 1
        for i in range(n):
            u = i / max(1, n - 1)
            f = u * last * 0.94
            a = int(f)
            lv = self._levels[a] * (1 - f + a) + self._levels[min(last, a + 1)] * (f - a)
            h = bw + lv * side * 0.86 * (1 - 0.45 * u)
            p.setOpacity((0.30 + 0.62 * lv) * (1 - 0.72 * u))
            off = 26 + i * pitch
            for bx in (x - off - bw, x + side + off):
                p.drawRoundedRect(QRectF(bx, mid - h / 2, bw, h), bw / 2, bw / 2)
        p.setOpacity(1)
        self._cover(p, x, y, side, 16, 0.03)

    # -- Reflet : la pochette tourne doucement au-dessus d'un sol brillant, sous des projecteurs
    def _draw_mirror(self, p, W, H):
        side, x, y, _b = self._center("mirror")
        n, floor = int(side), y + side + 5
        a, b = QColor(self._cols[1 % len(self._cols)]), QColor(self._cols[2 % len(self._cols)])

        def back(q, W, H):
            g = QLinearGradient(0, 0, 0, H)
            top = QColor(self._cols[0]).darker(250)
            g.setColorAt(0, QColor(7, 7, 11))
            g.setColorAt(floor / H, top)
            g.setColorAt(min(1, floor / H + 0.004), QColor(self._cols[0]).darker(330))
            g.setColorAt(1, QColor(5, 5, 8))
            q.fillRect(QRectF(0, 0, W, H), g)
            q.setPen(Qt.NoPen)
            q.setRenderHint(QPainter.Antialiasing)
            q.setCompositionMode(QPainter.CompositionMode_Screen)
            for i, fx in enumerate((0.08, 0.30, 0.70, 0.92)):          # faisceaux
                sway = math.sin(self._phase * (0.32 + 0.05 * i) + i * 1.7) * W * 0.09
                foot, half = W * (0.5 + (fx - 0.5) * 0.55) + sway, W * 0.085
                c = QColor(a if i % 2 else b).lighter(135)
                g = QLinearGradient(W * fx, 0, foot, floor)
                for at, al in ((0, 135 + 90 * self._bass), (0.6, 45 + 40 * self._bass), (1, 0)):
                    c.setAlpha(int(min(255, al)))
                    g.setColorAt(at, c)
                q.setBrush(g)
                q.drawPolygon(QPolygonF([QPointF(W * fx - 7, -4), QPointF(W * fx + 7, -4), QPointF(foot + half, floor),
                                         QPointF(foot - half, floor)]))
            g = QRadialGradient(QPointF(0, 0), 1)                      # flaque de lumière au sol
            for at, al in ((0, 120 + 80 * self._bass), (0.5, 40), (1, 0)):
                c = QColor(a).lighter(120)
                c.setAlpha(int(al))
                g.setColorAt(at, c)
            q.translate(W / 2, floor + H * 0.05)
            q.scale(W * 0.42, H * 0.16)
            q.setBrush(g)
            q.drawEllipse(QPointF(0, 0), 1, 1)
        p.drawImage(QRectF(0, 0, W, H), self._small(back))
        dpr = self.devicePixelRatioF()
        pm = self._get("cover", lambda: _square(self.track, n * dpr, int(10 * dpr)))

        def flip():
            img = pm.toImage().mirrored(False, True).convertToFormat(QImage.Format_ARGB32_Premultiplied)
            q = QPainter(img)
            q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            g = QLinearGradient(0, 0, 0, img.height() * 0.21)
            g.setColorAt(0, _white(105))
            g.setColorAt(1, _white(0))
            q.fillRect(img.rect(), g)
            q.end()
            return QPixmap.fromImage(img.copy(0, 0, img.width(), max(1, int(img.height() * 0.21))))
        refl = self._get("flip", flip)
        turn = QTransform()
        turn.translate(W / 2, floor)
        turn.rotate(26 * math.sin(self._phase * 0.45), Qt.YAxis)
        p.setTransform(turn, True)
        p.drawPixmap(QRectF(-side / 2, 5, side, side * 0.21), refl, QRectF(refl.rect()))
        p.drawPixmap(QRectF(-side / 2, -side - 5, side, side), pm, QRectF(pm.rect()))

    # -- Mur : les pochettes de la bibliothèque défilent en biais derrière celle du son
    def _draw_wall(self, p, W, H):
        side, x, y, _b = self._center("wall")
        tile = max(90, int(H * 0.29))
        gap, per = int(tile * 0.07), 7
        px = max(24, int(tile * 0.55))
        diag = math.hypot(W, H)
        cols = int(diag / (tile + gap)) + 2
        if not self._res.get("asked"):
            self._res["asked"] = True
            if not self._wall:
                self._load_wall(px)

        def strips():
            pics, out = self._wall, []
            rnd = random.Random(7)
            f = px / tile
            for c in range(cols):
                img = QPixmap(px + 4, int((tile + gap) * per * f))     # bord vide : contours lisses une fois penché
                img.fill(Qt.transparent)
                q = QPainter(img)
                q.setRenderHint(QPainter.Antialiasing)
                for r in range(per):
                    i = (c * per + r) % len(pics) if len(pics) >= per else rnd.randrange(len(pics))
                    b = QBrush(pics[i])
                    top = r * (tile + gap) * f
                    b.setTransform(QTransform.fromTranslate(2, top).scale(px / pics[i].width(), px / pics[i].width()))
                    q.setBrush(b)
                    q.setPen(Qt.NoPen)
                    q.drawRoundedRect(QRectF(2, top + 1, px, px - 2), px * 0.06, px * 0.06)
                q.end()
                out.append(img)
            return out

        def back(q, W, H):
            q.fillRect(QRectF(0, 0, W, H), QColor(self._cols[0]).darker(260))
            if self._wall:
                q.save()
                q.setOpacity(_smooth(self._wall_k))
                q.translate(W / 2, H / 2)
                q.rotate(-14)
                z = 1.04 + 0.012 * self._bass
                q.scale(z, z)
                loop = (tile + gap) * per
                for c, st in enumerate(self._get("strips", strips)):
                    left = (c - cols / 2) * (tile + gap)
                    off = (self._phase * (13 + 5 * (c % 3)) + c * tile * 0.61) % loop
                    top = -diag / 2 - (off if c % 2 else loop - off)
                    while top < diag / 2:
                        q.drawPixmap(QRectF(left - 2 * tile / px, top, tile * (1 + 4 / px), loop), st, QRectF(st.rect()))
                        top += loop
                q.restore()
            self._vignette(q, W, H, 235, 118, 0.62)
            g = QLinearGradient(0, H * 0.55, 0, H)
            g.setColorAt(0, QColor(8, 8, 12, 0))
            g.setColorAt(0.55, QColor(8, 8, 12, 205))
            g.setColorAt(1, QColor(8, 8, 12, 240))
            q.fillRect(QRectF(0, 0, W, H), g)
        p.drawImage(QRectF(0, 0, W, H), self._small(back))
        self._cover(p, x, y, side, 14, 0.02)

    # -- Pluie : la pochette derrière une vitre mouillée, des gouttes qui glissent et laissent une trace nette
    def _rain_back(self, W, H, soft, light):
        """La pochette floue sur tout l'écran ; `soft` : taille de l'image floue (petite = très flou)."""
        src = _square(self.track, 320).toImage().scaled(soft, soft, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        side = max(W, H)
        img = QPixmap(W, H)
        q = QPainter(img)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        big = src.scaled(soft * 5, soft * 5, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)   # deux fois : sans carrés
        q.drawImage(QRectF((W - side) / 2, (H - side) / 2, side, side), big)
        q.setPen(Qt.NoPen)
        rnd = random.Random(11)
        for i in range(16):                                            # lumières de la ville, floues
            c = QColor(self._cols[i % len(self._cols)]).lighter(170)
            r, x, y = H * rnd.uniform(0.03, 0.085), W * rnd.random(), H * rnd.uniform(0.35, 1)
            g = QRadialGradient(QPointF(x, y), r)
            for at, a in ((0, 70), (0.75, 52), (1, 0)):
                c.setAlpha(int(a * light))
                g.setColorAt(at, c)
            q.setBrush(g)
            q.drawEllipse(QPointF(x, y), r, r)
        q.fillRect(0, 0, W, H, QColor(8, 8, 16, 70) if light < 1 else _white(44))   # la trace d'une goutte est plus claire
        q.end()
        return img

    def _rain_drop(self, r):
        """Une goutte : elle montre la scène à l'envers, sombre en haut, avec un petit reflet."""
        n = int(r * 2) + 4
        pm = QPixmap(n, n)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addEllipse(QPointF(n / 2, n / 2), r, r)
        q.setClipPath(path)
        q.drawImage(QRectF(0, 0, n, n), self._get("lens", lambda: _square(self.track, 64).toImage().mirrored(True, True)))
        g = QLinearGradient(0, 0, 0, n)
        for at, c in ((0, QColor(0, 0, 10, 190)), (0.5, QColor(0, 0, 10, 60)), (1, _white(95))):
            g.setColorAt(at, c)
        q.fillRect(0, 0, n, n, g)
        q.setClipping(False)
        q.setPen(Qt.NoPen)
        q.setBrush(_white(210))
        q.drawEllipse(QPointF(n / 2 - r * 0.32, n / 2 - r * 0.42), r * 0.17, r * 0.13)
        q.end()
        return pm

    def _rain_glass(self, W, H):
        """Les gouttes posées sur la vitre (une seule image)."""
        pm = QPixmap(W, H)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        rnd, k = random.Random(5), max(0.9, H / 1080)
        drops = {r: self._rain_drop(max(1.5, r * k)) for r in (2, 3, 4, 6, 8, 11)}
        for r, count in ((2, 420), (3, 230), (4, 110), (6, 60), (8, 34), (11, 14)):
            for _i in range(int(count * 1.35 * W * H / (1920 * 1080) / (k * k))):
                d = drops[r]
                z = rnd.uniform(0.8, 1.2)
                q.drawPixmap(QRectF(rnd.uniform(-10, W), rnd.uniform(-10, H), d.width() * z,
                                    d.height() * z * rnd.uniform(1, 1.25)), d, QRectF(d.rect()))
        q.end()
        return pm

    def _draw_rain(self, p, W, H):
        side, x, y, _b = self._center("rain")
        p.drawPixmap(0, 0, self._get("rback", lambda: self._rain_back(W, H, 14, 0.7)))
        p.drawPixmap(0, 0, self._get("rglass", lambda: self._rain_glass(W, H)))
        clear, k = self._get("rclear", lambda: self._rain_back(W, H, 44, 1.0)), max(0.9, H / 1080)
        heads = self._get("rheads", lambda: {r: self._rain_drop(r * k) for r in (9, 12, 15)})
        rnd = random

        def fall(start):
            return {"x": rnd.uniform(0.01, 0.99) * W, "y": rnd.uniform(-0.2, 1.1) * H if start else -30 * k,
                    "r": rnd.choice((9, 12, 15)), "v": rnd.uniform(60, 190) * k, "go": 1.0, "stop": rnd.uniform(0, 3),
                    "len": rnd.uniform(0.22, 0.6) * H, "s": rnd.uniform(0, 6)}
        run = self._get("rain", lambda: {"at": self._phase, "all": [fall(True) for _i in range(max(8, int(W / 95)))]})
        dt, run["at"] = max(0.0, min(0.1, self._phase - run["at"])), self._phase
        p.setPen(Qt.NoPen)
        for d in run["all"]:
            d["stop"] -= dt
            if d["stop"] <= 0:                                         # elle s'accroche, puis repart d'un coup
                d["go"] = 0.12 if d["go"] > 0.5 else rnd.uniform(0.8, 1.6)
                d["stop"] = rnd.uniform(0.3, 1.4) if d["go"] < 0.5 else rnd.uniform(0.8, 3)
            d["y"] += dt * d["v"] * d["go"] * (1 + 1.6 * self._bass)
            if d["y"] - d["len"] > H:
                d.update(fall(False))
            hy, r, n = d["y"], d["r"] * k, 14
            left, right = [], []
            for i in range(n + 1):                                     # trace : fine en haut, large près de la goutte
                f = i / n
                yy = hy - d["len"] * (1 - f)
                xx = d["x"] + 5 * k * math.sin(yy / (70 * k) + d["s"])
                w = r * 0.82 * f ** 0.6 * (0.86 + 0.14 * math.sin(yy / (23 * k) + d["s"] * 3))
                left.append(QPointF(xx - w, yy))
                right.append(QPointF(xx + w, yy))
            p.setBrush(QBrush(clear))
            p.setOpacity(0.55)
            p.drawPolygon(QPolygonF(left + right[::-1]))
            p.setOpacity(1)
            hx, pm = d["x"] + 5 * k * math.sin(hy / (70 * k) + d["s"]), heads[d["r"]]
            p.drawPixmap(QRectF(hx - r * 1.05, hy - r * 1.3, r * 2.1, r * 2.7), pm, QRectF(pm.rect()))
        shade = self._get("rshade", lambda: self._rain_shade(W, H))
        p.drawPixmap(0, 0, shade)
        self._cover(p, x, y, side, 14, 0.02)

    def _rain_shade(self, W, H):
        pm = QPixmap(W, H)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        self._vignette(q, W, H, 130, 0)
        g = QLinearGradient(0, H * 0.5, 0, H)                          # bas plus sombre : le titre se lit toujours
        g.setColorAt(0, QColor(8, 8, 12, 0))
        g.setColorAt(0.45, QColor(8, 8, 12, 90))
        g.setColorAt(1, QColor(8, 8, 12, 165))
        q.fillRect(0, 0, W, H, g)
        q.end()
        return pm

    # -- Kaléidoscope : la pochette se répète en miroir et tourne sur elle-même
    def _draw_kaleido(self, p, W, H):
        side, x, y, _b = self._center("kaleido")

        def make():                                                    # quatre fois l'image en miroir : aucune couture
            s = _square(self.track, 300).toImage()
            img = QImage(600, 600, QImage.Format_RGB32)
            q = QPainter(img)
            for i in range(4):
                q.drawImage((i % 2) * 300, (i // 2) * 300, s.mirrored(bool(i % 2), i > 1))
            q.end()
            return img
        tex, ph = self._get("tex", make), self._phase

        def back(q, W, H):
            q.fillRect(QRectF(0, 0, W, H), INK)
            q.save()
            q.setPen(Qt.NoPen)
            q.translate(W / 2, y + side / 2)
            q.rotate(ph * 2.2)
            far = math.hypot(W, H)
            half = math.radians(15.4)                                  # un peu plus large que 15° : pas de trait entre deux parts
            wedge = QPolygonF([QPointF(0, 0), QPointF(far * math.cos(half), far * math.sin(half)),
                               QPointF(far * math.cos(half), -far * math.sin(half))])
            tr = QTransform()
            tr.translate(120 * math.sin(ph * 0.11), 90 * math.cos(ph * 0.083))
            tr.rotate(ph * 4)
            z = (H / 620) * (1.15 + 0.22 * math.sin(ph * 0.09) + 0.05 * self._bass)
            tr.scale(z, z)
            brush = QBrush(tex)
            brush.setTransform(tr)
            q.setBrush(brush)
            for i in range(12):
                q.save()
                q.rotate(i * 30)
                if i % 2:
                    q.scale(1, -1)
                q.drawPolygon(wedge)
                q.restore()
            q.restore()
            self._vignette(q, W, H, 215, 60, 0.62)
            g = QLinearGradient(0, H * 0.52, 0, H)
            g.setColorAt(0, QColor(8, 8, 12, 0))
            g.setColorAt(0.5, QColor(8, 8, 12, 200))
            g.setColorAt(1, QColor(8, 8, 12, 235))
            q.fillRect(QRectF(0, 0, W, H), g)
        p.drawImage(QRectF(0, 0, W, H), self._small(back))
        self._cover(p, x, y, side, 14, 0.035)

    # ------------------------------------------------------------------ textes
    def _font(self, px, weight):
        f = QFont(self.font())
        f.setPixelSize(int(px))
        f.setWeight(weight)
        return f

    def _split(self, text, px, width, lines):
        """Titre sur `lines` lignes au plus : il rapetisse un peu avant d'être coupé par « … »."""
        low = px * 0.62
        while True:
            f = self._font(px, QFont.ExtraBold)
            fm = QFontMetricsF(f)
            rows, cur = [], ""
            for w in text.split():
                if cur and fm.horizontalAdvance(cur + " " + w) > width:
                    rows.append(cur)
                    cur = w
                else:
                    cur = (cur + " " + w).strip()
            rows.append(cur)
            if len(rows) <= lines and all(fm.horizontalAdvance(r) <= width for r in rows):
                break
            if px <= low:
                rows = rows[:lines - 1] + [" ".join(rows[lines - 1:])]
                rows = [fm.elidedText(r, Qt.ElideRight, width) for r in rows]
                break
            px -= 2
        return f, fm, rows

    def _texts(self, p, style, t, alpha):
        if alpha <= 0 or not t:
            return
        W, H = self.width(), self.height()
        tp, ap = self._sizes()
        title, artist = t.get("title") or "", t.get("artist") or ""
        p.setOpacity(alpha)
        fa = self._font(ap, QFont.Medium)
        ma = QFontMetricsF(fa)
        if style in ("film", "vinyl"):
            if style == "film":
                side = self._film_side()
                x = W * 0.06 + side + max(24, W * 0.025)
                width, cy = W * 0.94 - x, H - self._bar() - H * 0.05 - side / 2
                f, fm, rows = self._split(title, tp * 1.35, width, 2)
            else:
                d, cx, _cy = self._disc()
                x = W * 0.07
                width, cy = cx - d / 2 - x - W * 0.035, H * 0.47
                f, fm, rows = self._split(title, tp * 1.7, width, 3)
            lh = fm.height() * 0.98
            y = cy - (lh * len(rows) + ma.height() * 1.25) / 2 + fm.ascent()
            p.setPen(Qt.white)
            p.setFont(f)
            for r in rows:
                p.drawText(QPointF(x, y), r)
                y += lh
            p.setFont(fa)
            p.setPen(_white(190))
            p.drawText(QPointF(x, y - fm.ascent() + ma.height() * 0.25 + ma.ascent()),
                       ma.elidedText(artist, Qt.ElideRight, width))
        else:
            base = self._center(style)[3]
            f, fm, rows = self._split(title, tp, W * 0.84, 1)
            p.setPen(Qt.white)
            p.setFont(f)
            p.drawText(QPointF((W - fm.horizontalAdvance(rows[0])) / 2, base), rows[0])
            a = ma.elidedText(artist, Qt.ElideRight, W * 0.7)
            p.setFont(fa)
            p.setPen(_white(190))
            p.drawText(QPointF((W - ma.horizontalAdvance(a)) / 2, base + ap * 1.55), a)
        p.setOpacity(1)

    def _progress(self, p):
        W, H = self.width(), self.height()
        dur = self.m.player.mp.duration() or ((self.track or {}).get("duration") or 0) * 1000
        if dur > 0:
            p.fillRect(QRectF(0, H - 2, W, 2), _white(38))
            p.fillRect(QRectF(0, H - 2, W * min(1.0, self.m.player.mp.position() / dur), 2), _white(215))
