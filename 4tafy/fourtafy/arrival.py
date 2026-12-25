"""Passage de « Qui écoute ? » à 4tafy, sans fermer une fenêtre pour en ouvrir une autre.

Les deux fenêtres ont la même place et la même taille, et la même image par-dessus (Cover) :
1. enter()     : la photo choisie glisse au centre, le reste s'efface ;
2. progress()  : un anneau blanc se remplit autour d'elle pendant que 4tafy se charge et construit sa fenêtre ;
3. hand_over() : 4tafy apparaît derrière cette image, puis ses panneaux arrivent (menu, page, lecteur) pendant que la
                 photo va se poser à sa place, dans la barre de gauche.
"""
import sys
import threading

from PySide6.QtCore import QEasingCurve, QElapsedTimer, QEventLoop, QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QIcon, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from . import profiles

RING = 146                                  # diamètre de l'anneau, au centre
LIBS = ("yt_dlp", "numpy", "scipy.signal")  # longs à charger, sans rien de Qt : dans un fil de fond
MODULES = ("audio_out", "importer", "pages", "karaoke", "studio_page", "plugins_page", "main_window")


def start_size(screen):
    """Taille de la fenêtre à l'ouverture : celle de 4tafy, sans dépasser l'écran."""
    r = screen.availableGeometry() if screen else None
    return (1360, 860) if r is None else (max(1000, min(1360, r.width())), max(660, min(860, r.height())))


def _ease(kind, t):
    return QEasingCurve(kind).valueForProgress(min(1.0, max(0.0, t)))


def _mix(a, b, t):
    return QRectF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t,
                  a.width() + (b.width() - a.width()) * t, a.height() + (b.height() - a.height()) * t)


class Preload:
    """Charge le code de 4tafy pendant qu'on choisit son profil : la fenêtre s'ouvre ensuite bien plus vite."""

    def __init__(self):
        self._thread, self._left = None, list(MODULES)
        self._all = threading.Event()

    def start(self, everything=False):
        """D'abord yt-dlp seul (du Python : l'animation d'ouverture reste fluide). everything : le reste aussi."""
        if everything:
            self._all.set()
        if self._thread is not None:
            return
        self._interval = sys.getswitchinterval()
        sys.setswitchinterval(0.0005)            # l'animation passe avant le chargement
        self._thread = threading.Thread(target=self._libs, daemon=True)
        self._thread.start()

    def _libs(self):
        import importlib
        for name in LIBS:
            if name != LIBS[0]:
                self._all.wait()
            try:
                importlib.import_module(name)
            except Exception:                    # absente ou cassée : 4tafy le dira à sa façon, comme avant
                pass

    def step(self):
        """Avance d'un cran (à appeler dans le fil de l'interface). Renvoie l'avancement, de 0 à 1."""
        self.start(True)
        if self._thread.is_alive():
            return 0.0
        if self._left:
            if len(self._left) == len(MODULES):
                sys.setswitchinterval(self._interval)
            import importlib
            importlib.import_module("." + self._left.pop(0), __package__)
        return 1 - len(self._left) / len(MODULES)


class Cover(QWidget):
    """L'image posée sur toute la fenêtre pendant le passage."""

    def __init__(self, parent, profile, base, body, radius, colors):
        super().__init__(parent)
        self.setAttribute(Qt.WA_OpaquePaintEvent)        # rien n'est redessiné dessous : l'animation reste fluide
        self.p, self.base, self.body, self.radius = profile, base, body, radius
        self.colors, self.text = colors, QColor(colors["text"])
        self.face = QFont()                     # la même police dans les deux fenêtres
        self.face.setFamilies([colors.get("_font", "Inter"), "Segoe UI", "Helvetica Neue", "Arial"])
        self.face.setWeight(QFont.DemiBold)
        self.full, self.start = None, None      # écran de choix à effacer, place de la photo choisie
        self.top = None                         # la même image avec les boutons de la fenêtre et le logo
        self.t_in, self.t_out = 0.0, 0.0
        self.value = 0.0                        # avancement affiché par l'anneau
        self.scene, self.parts, self.end = None, [], None
        self.done = None
        self._photo = profiles.avatar(profile, 256, 1.0)
        self.setGeometry(parent.rect())

    def twin(self, parent):
        """La même image, au même instant, pour l'autre fenêtre."""
        c = Cover(parent, self.p, self.base, self.body, self.radius, self.colors)
        c.t_in, c.value, c.top = 1.0, self.value, self.top
        return c

    # ------------------------------------------------------------------ étapes
    def enter(self, ms, then):
        self._run("t_in", ms, then)

    def progress(self, v):
        """Pendant la construction de la fenêtre, le fil est occupé : on redessine tout de suite."""
        self.value = max(self.value, min(1.0, v))
        self.repaint()

    def built(self, k):
        """Avancement de la construction de la fenêtre (MainWindow.on_step) : le chargement a déjà rempli 40 %."""
        self.progress(0.4 + 0.6 * k)

    def leave(self, ms, then):
        self.done = then
        self._run("t_out", ms, self._finish)

    def _finish(self):
        done, self.done = self.done, None
        if done:
            done()

    def _run(self, name, ms, then):
        a = self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=max(1, ms))
        a.valueChanged.connect(lambda v: (setattr(self, name, float(v)), self.update()))
        a.finished.connect(then)
        a.start()

    def mousePressEvent(self, e):
        if self.t_out > 0 and self.done:         # un clic : on n'attend pas la fin
            self._anim.stop()
            self._finish()

    # ------------------------------------------------------------------ dessin
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setCompositionMode(QPainter.CompositionMode_Source)      # l'ombre de la fenêtre garde sa transparence
        p.drawPixmap(0, 0, self.base)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        clip = QPainterPath()
        clip.addRoundedRect(self.body, self.radius, self.radius)
        p.setClipPath(clip)
        if self.top is not None and self.t_out < 0.12:       # partis avant que le menu n'arrive par-dessus
            p.setOpacity(1 - self.t_out / 0.12)
            p.drawPixmap(0, 0, self.top)
        if self.full is not None and self.t_in < 1:
            p.setOpacity(1 - _ease(QEasingCurve.OutCubic, self.t_in * 1.6))
            p.drawPixmap(0, 0, self.full)
        t = self.t_out
        if self.scene is not None and t > 0:
            dpr = self.scene.devicePixelRatio()
            for rect, dx, dy, at in self.parts:
                k = _ease(QEasingCurve.OutCubic, (t - at) / 0.62)
                if k <= 0:
                    continue
                p.setOpacity(min(1.0, k * 1.15))
                src = QRectF(rect.x() * dpr, rect.y() * dpr, rect.width() * dpr, rect.height() * dpr)
                p.drawPixmap(rect.translated(dx * (1 - k), dy * (1 - k)), self.scene, src)
            if t > 0.78:
                p.setOpacity((t - 0.78) / 0.22)
                p.drawPixmap(0, 0, self.scene)
        p.setOpacity(1.0)
        self._photo_at(p)
        p.end()

    def _photo_at(self, p):
        c = QPointF(self.body.center().x(), self.body.center().y() - 14)
        mid = QRectF(c.x() - RING / 2, c.y() - RING / 2, RING, RING)
        go = _ease(QEasingCurve.InOutCubic, self.t_in)
        seen = 1.0
        if self.start is None:                   # changement de profil : la photo naît au centre
            r = _mix(mid.adjusted(16, 16, -16, -16), mid, _ease(QEasingCurve.OutCubic, self.t_in))
            seen = _ease(QEasingCurve.OutCubic, self.t_in * 1.5)
        else:
            r = _mix(self.start.adjusted(-7, -7, 7, 7), mid, go)
        out = 0.0
        if self.t_out > 0 and self.end is not None:
            out = _ease(QEasingCurve.InOutCubic, (self.t_out - 0.04) / 0.80)
            r = _mix(mid, self.end, out)
            r.translate(0, 46 * 4 * out * (1 - out))     # légère courbe
        gap = 7 + (3 - 7) * out
        pen = 3 + (2 - 3) * out
        p.setOpacity(seen)
        photo = r.adjusted(gap, gap, -gap, -gap)
        p.drawPixmap(photo, self._photo, QRectF(self._photo.rect()))
        ring = r.adjusted(pen / 2, pen / 2, -pen / 2, -pen / 2)
        k = seen * go
        p.setBrush(Qt.NoBrush)
        col = QColor(self.text)
        col.setAlphaF(0.14 * k)
        p.setPen(QPen(col, pen))
        p.drawEllipse(ring)
        col.setAlphaF(k)
        p.setPen(QPen(col, pen, Qt.SolidLine, Qt.RoundCap))
        if self.value > 0:
            p.drawArc(ring, 90 * 16, -round(360 * 16 * self.value))
        name = 1 - _ease(QEasingCurve.OutCubic, self.t_out * 3.5)
        if name > 0:
            f = QFont(self.face)
            f.setPixelSize(round(15 + 5 * go))
            p.setFont(f)
            p.setOpacity(seen * name)
            p.setPen(self.text)
            w = min(440.0, self.body.width() - 40)
            txt = QFontMetricsF(f).elidedText(self.p.get("name", ""), Qt.ElideRight, w)
            p.drawText(QRectF(r.center().x() - w / 2, r.bottom() + 5 + 13 * go, w, 28), Qt.AlignCenter, txt)
        p.setOpacity(1.0)


def load(cover, preload, then):
    """Finit le chargement sans bloquer l'animation : l'anneau avance doucement, puis then()."""
    clock = QElapsedTimer()
    clock.start()
    timer = QTimer(cover, interval=16)

    def tick():
        try:
            k = preload.step()
        except Exception:                        # l'erreur sortira au vrai chargement, avec son message habituel
            k = 1.0
        s = clock.elapsed() / 1000
        cover.value = max(cover.value, 0.30 * (1 - 1 / (1 + 1.4 * s)), 0.40 * k)
        cover.update()
        if k >= 1:
            timer.stop()
            then()
    timer.timeout.connect(tick)
    timer.start()


def _parts(win, body):
    """Les morceaux de la fenêtre qui arrivent chacun de leur côté : (zone, décalage x, décalage y, départ)."""
    def zone(w):
        return QRectF(QPointF(w.mapTo(win.bg, w.rect().topLeft())), w.size()).intersected(body)
    parts = [(zone(win._side), -46, 0, 0.12), (zone(win.main_panel), 0, 30, 0.18)]
    if not getattr(win.bar, "floating", False):          # Liquid Glass : le lecteur flotte sur la page, il vient avec
        parts.append((zone(win.bar_wrap), 0, 54, 0.26))
    return parts


def hand_over(who, win):
    """Remplace l'écran « Qui écoute ? » par la fenêtre de 4tafy, au même endroit."""
    from . import fx
    motion = bool(win.settings["fx_motion"])
    cover = None
    try:
        who.cover.progress(1.0)
        full = who.isMaximized()
        if not full:
            win.setGeometry(who.geometry())
        cover = who.cover.twin(win)
        win._arrival = cover
        cover.show()
        cover.raise_()
        win.showMaximized() if full else win.show()
        cover.setGeometry(win.rect())
        loop = QEventLoop()                      # ce que 4tafy fait juste après s'être affiché (reprise du son…)
        QTimer.singleShot(140, loop.quit)
        loop.exec()
        same = win.size() == who.size() == cover.base.deviceIndependentSize().toSize()
        who.close()
        who.deleteLater()
        win.raise_()
        win.activateWindow()
        if motion and same:
            icon = win.profile_btn.icon()
            win.profile_btn.setIcon(QIcon())     # sa photo est en route : pas deux fois à l'écran
            cover.scene = win.bg.grab()
            win.profile_btn.setIcon(icon)
            b = win.profile_btn
            c = QPointF(b.mapTo(win, b.rect().topLeft())) + QPointF(b.width() / 2, b.height() / 2)
            s = b.iconSize().width()
            cover.end = QRectF(c.x() - s / 2, c.y() - s / 2, s, s)
            cover.parts = _parts(win, cover.body)
            cover.leave(900, lambda: _gone(win))
        else:
            _gone(win)
    except Exception:                            # jamais une animation ne doit empêcher 4tafy de s'ouvrir
        import traceback
        traceback.print_exc()
        _gone(win)
        win.show()
        who.close()
    finally:
        fx.HOLD = False


def _gone(win):
    c = getattr(win, "_arrival", None)
    win._arrival = None
    if c is not None:
        c.hide()
        c.base = c.top = c.full = c.scene = None        # images de toute la fenêtre : plus la peine de les garder
        c.deleteLater()
