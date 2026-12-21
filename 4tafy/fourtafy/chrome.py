"""« Chrome » de fenêtre façon macOS : fenêtre sans bordure, coins arrondis, ombre portée,
boutons rouge / jaune / vert, zones de déplacement et redimensionnement par les bords."""
from pathlib import Path

import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QMovie, QPainter, QPainterPath, QPen, QPixmap, QLinearGradient
from PySide6.QtWidgets import QFrame, QWidget

from . import graphics as gfx

SHADOW = 14  # taille de l'ombre autour de la fenêtre (px)


def _edges_at(widget, pos, margin):
    """Bords de fenêtre sous la souris (zone d'ombre + 4 px à l'intérieur)."""
    grab = margin + 4
    e = Qt.Edge(0)
    if pos.x() <= grab:
        e |= Qt.LeftEdge
    elif pos.x() >= widget.width() - grab:
        e |= Qt.RightEdge
    if pos.y() <= grab:
        e |= Qt.TopEdge
    elif pos.y() >= widget.height() - grab:
        e |= Qt.BottomEdge
    return e


def _v(edges):
    return getattr(edges, "value", edges)


_CURSORS = {
    _v(Qt.LeftEdge): Qt.SizeHorCursor, _v(Qt.RightEdge): Qt.SizeHorCursor,
    _v(Qt.TopEdge): Qt.SizeVerCursor, _v(Qt.BottomEdge): Qt.SizeVerCursor,
    _v(Qt.LeftEdge | Qt.TopEdge): Qt.SizeFDiagCursor, _v(Qt.RightEdge | Qt.BottomEdge): Qt.SizeFDiagCursor,
    _v(Qt.RightEdge | Qt.TopEdge): Qt.SizeBDiagCursor, _v(Qt.LeftEdge | Qt.BottomEdge): Qt.SizeBDiagCursor,
}


class WindowBackground(QWidget):
    """Widget central : dessine l'ombre, le fond arrondi et le fond d'écran perso."""

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.margin = SHADOW
        self.maximized = False
        self._key = None
        self._src = None
        self._movie = None
        self._video = None        # fond vidéo : lecteur muet en boucle + image courante
        self._vsink = None
        self._frame = None        # image animée courante (GIF ou vidéo), déjà à la taille de la fenêtre
        self._last_frame = 0.0
        self._paused = False
        self._scaled = None
        self._scaled_size = QSize()
        self.setMouseTracking(True)
        self.pulse = 0.0          # 0-1 : énergie du son en cours (fond qui respire avec la musique)
        self.pulse_phase = 0.0    # dérive lente des lueurs
        self.pulse_color = None
        self.capsule = None         # barre de lecture (thème Liquid Glass : capsule flottante, ombre peinte ici)

    # -- géométrie
    def set_maximized(self, maxi):
        self.maximized = maxi
        self.margin = 0 if maxi or not self.settings["window_shadow"] else SHADOW
        if self.layout():
            self.layout().setContentsMargins(self.margin, self.margin, self.margin, self.margin)
        self._scaled = None
        if getattr(self, "_frame", None) is not None and getattr(self, "_src_img", None) is not None:
            self._on_frame(self._src_img, force=True)
        self.update()

    def body_rect(self):
        m = self.margin
        return QRectF(m, m, self.width() - 2 * m, self.height() - 2 * m)

    def radius(self):
        return 0 if self.maximized else self.settings["radius"]

    # -- fond d'écran
    def reload(self):
        s = self.settings
        key = (s["wallpaper"], s["wallpaper_blur"])
        if key != self._key:
            self._key = key
            self._src = None
            self._scaled = None
            self._stop_anim()
            path = s["wallpaper"]
            from .config import VIDEO_WALL_EXT
            if path and Path(path).exists():
                if path.lower().endswith(VIDEO_WALL_EXT):
                    self._start_video(path)
                elif path.lower().endswith(".gif"):
                    self._movie = QMovie(path)
                    self._movie.setCacheMode(QMovie.CacheAll)
                    self._movie.frameChanged.connect(lambda _n: self._on_frame(self._movie.currentImage()))
                    self._movie.start()
                    if self._paused:
                        self._movie.setPaused(True)
                else:
                    pm = QPixmap(path)
                    if not pm.isNull():
                        if max(pm.width(), pm.height()) > 2200:
                            pm = pm.scaled(2200, 2200, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                        self._src = gfx.blurred(pm, s["wallpaper_blur"])
        self.set_maximized(self.maximized)

    # -- fond animé (GIF, vidéo)
    FPS = 20                  # au plus 20 images/s : redessiner toute la fenêtre coûte ~12 ms

    def _start_video(self, path):
        from PySide6.QtMultimedia import QMediaPlayer, QVideoSink
        self._video = QMediaPlayer(self)          # sans sortie audio : la vidéo est muette
        self._vsink = QVideoSink(self)
        self._video.setVideoOutput(self._vsink)
        self._vsink.videoFrameChanged.connect(lambda f: self._on_frame(f.toImage() if f.isValid() else None))
        self._video.setLoops(QMediaPlayer.Infinite)
        self._video.setSource(QUrl.fromLocalFile(str(path)))
        if not self._paused:
            self._video.play()

    def _stop_anim(self):
        if self._movie:
            self._movie.stop()
            self._movie.deleteLater()
            self._movie = None
        if self._video:
            self._video.stop()
            self._video.setVideoOutput(None)
            self._video.deleteLater()
            self._vsink.deleteLater()
            self._video = self._vsink = None
        self._frame = None

    def set_paused(self, paused):
        """Fenêtre réduite ou cachée : l'animation du fond s'arrête (aucun calcul pour rien)."""
        if paused == self._paused:
            return
        self._paused = paused
        if self._movie:
            self._movie.setPaused(paused)
        if self._video:
            self._video.pause() if paused else self._video.play()

    def _on_frame(self, img, force=False):
        if img is None or img.isNull() or (self._paused and not force):
            return
        now = time.perf_counter()
        if not force and self._frame is not None and now - self._last_frame < 1.0 / self.FPS:
            return
        self._last_frame = now
        self._src_img = img
        body = self.body_rect()
        dpr = self.devicePixelRatioF()
        r = self._cover_rect(img.size(), body)
        img = img.scaled(max(1, int(r.width() * dpr)), max(1, int(r.height() * dpr)),
                         Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        img.setDevicePixelRatio(dpr)
        self._frame = (img, QPointF(r.x(), r.y()))
        self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._frame is not None and getattr(self, "_src_img", None) is not None:
            self._on_frame(self._src_img, force=True)      # l'image animée suit la nouvelle taille

    def hideEvent(self, e):
        super().hideEvent(e)
        if not e.spontaneous():
            self.set_paused(True)          # fenêtre cachée (icône près de l'horloge) : plus d'animation

    def showEvent(self, e):
        super().showEvent(e)
        if not e.spontaneous() and not self.window().isMinimized():
            self.set_paused(False)

    def current_frame(self):
        """Image du fond animé (pour l'aperçu des Paramètres), ou None."""
        return QPixmap.fromImage(self._frame[0]) if self._frame else None

    def _cover_rect(self, size, area):
        scale = max(area.width() / max(1, size.width()), area.height() / max(1, size.height()))
        sw, sh = size.width() * scale, size.height() * scale
        return QRectF(area.x() + (area.width() - sw) / 2, area.y() + (area.height() - sh) / 2, sw, sh)

    def paintEvent(self, _):
        c = self.settings.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        body = self.body_rect()
        rad = self.radius()

        # ombre portée douce (anneaux de plus en plus transparents)
        m = self.margin
        if m:
            p.setPen(Qt.NoPen)
            for i in range(m, 0, -1):
                a = int(70 * (1 - i / m) ** 2.2) + 1
                p.setBrush(QColor(0, 0, 0, a))
                p.drawRoundedRect(body.adjusted(-i, -i + 3, i, i + 3), rad + i, rad + i)

        path = QPainterPath()
        path.addRoundedRect(body, rad, rad)
        p.setClipPath(path)
        p.fillRect(body, QColor(c["bg"]))
        pm = None
        if self._movie or self._video:
            if self._frame is not None:
                p.drawImage(self._frame[1], self._frame[0])
                pm = self._frame[0]
        elif self._src is not None:
            r = self._cover_rect(self._src.size(), body)
            if self._scaled is None or self._scaled_size != self.size():
                self._scaled = self._src.scaled(int(r.width()) + 1, int(r.height()) + 1,
                                                Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                self._scaled_size = self.size()
            p.drawPixmap(int(r.x()), int(r.y()), self._scaled)
            pm = self._src
        if pm is not None:
            dim = QColor(c["bg"])
            dim.setAlpha(int(255 * self.settings["wallpaper_dim"] / 100))
            p.fillRect(body, dim)
        elif self.settings["accent_glow"]:
            g = QLinearGradient(0, body.top(), 0, body.top() + body.height() * 0.55)
            a = QColor(c["accent"])
            a.setAlpha(45)
            g.setColorAt(0, a)
            a.setAlpha(0)
            g.setColorAt(1, a)
            p.fillRect(body, g)
        if self.pulse_color is not None and self.pulse > 0.01:
            self._paint_pulse(p, body)
        cap = self.capsule
        if cap is not None and cap.isVisible() and getattr(cap, "floating", False):   # ombre douce sous la capsule
            from . import glass
            tl = cap.mapTo(self, cap.rect().topLeft())
            r = QRectF(tl.x(), tl.y(), cap.width(), cap.height())
            p.setPen(Qt.NoPen)
            for i in range(14, 0, -2):
                p.setBrush(QColor(0, 0, 0, int(34 * (1 - i / 14) ** 1.7) + 2))
                p.drawRoundedRect(r.adjusted(-i * 0.6, -i * 0.3 + 4, i * 0.6, i * 0.6 + 6),
                                  glass.CAPSULE_R + i * 0.5, glass.CAPSULE_R + i * 0.5)
        p.end()

    def _paint_pulse(self, p, body):
        """Deux grandes lueurs douces qui gonflent avec la musique et dérivent lentement."""
        import math
        from PySide6.QtGui import QRadialGradient
        k = self.pulse
        ph = self.pulse_phase
        p.save()
        p.setCompositionMode(QPainter.CompositionMode_Screen)    # éclaire le fond au lieu de le griser
        for i, (cx, cy, r) in enumerate(((0.78, 0.12, 0.62), (0.18, 0.55, 0.5))):
            x = body.left() + body.width() * (cx + 0.05 * math.sin(ph * (0.7 + i * 0.4) + i * 2.1))
            y = body.top() + body.height() * (cy + 0.06 * math.cos(ph * (0.5 + i * 0.3) + i))
            rad = max(body.width(), body.height()) * r * (0.85 + 0.25 * k)
            g = QRadialGradient(QPointF(x, y), rad)
            c = QColor(self.pulse_color)
            c.setAlphaF(min(0.34, (0.06 + 0.28 * k) * (1.0 if i == 0 else 0.7)))
            g.setColorAt(0, c)
            c.setAlphaF(c.alphaF() * 0.35)
            g.setColorAt(0.5, c)
            c.setAlphaF(0)
            g.setColorAt(1, c)
            p.fillRect(body, g)
        p.restore()

    # -- redimensionnement par les bords
    def mouseMoveEvent(self, e):
        if self.maximized:
            self.unsetCursor()
            return
        edges = _edges_at(self, e.position().toPoint(), self.margin)
        cur = _CURSORS.get(_v(edges))
        if cur is None:
            self.unsetCursor()
        else:
            self.setCursor(cur)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and not self.maximized:
            edges = _edges_at(self, e.position().toPoint(), self.margin)
            if _v(edges):
                self.window().windowHandle().startSystemResize(edges)
                return
        super().mousePressEvent(e)


class WindowOutline(QWidget):
    """Fin liseré clair autour de la fenêtre, dessiné par-dessus tout (comme sur macOS)."""

    def __init__(self, bg):
        super().__init__(bg)
        self.bg = bg
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, _):
        if self.bg.maximized:
            return
        from .themes import style_of
        mode = style_of(self.bg.settings)["window_outline"]  # le thème peut changer le liseré de la fenêtre
        if mode == "none":
            return
        c = self.bg.settings.colors
        pen = {"accent": QPen(QColor(c["accent"]), 1.5), "bold": QPen(QColor(c["text"]), 2.5)}.get(
            mode, QPen(QColor(255, 255, 255, 30), 1))
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.bg.body_rect().adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, self.bg.radius(), self.bg.radius())
        p.end()


class DragArea(QWidget):
    """Zone vide qui sert de barre de titre : glisser = déplacer, double-clic = agrandir."""

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.window().windowHandle().startSystemMove()
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        w = self.window()
        w.showNormal() if w.isMaximized() else w.showMaximized()


class TrafficLights(QWidget):
    """Les trois boutons ronds de macOS : fermer, réduire, agrandir."""
    COLORS = ("#ff5f57", "#febc2e", "#28c840")
    D = 12
    GAP = 8

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(3 * self.D + 2 * self.GAP + 4, self.D + 8)
        self.setMouseTracking(True)
        self.setCursor(Qt.ArrowCursor)
        self._hover = False
        self._pressed = -1

    def _circle(self, i):
        return QRectF(2 + i * (self.D + self.GAP), 4, self.D, self.D)

    def _index(self, pos):
        for i in range(3):
            if self._circle(i).adjusted(-3, -3, 3, 3).contains(QPointF(pos)):
                return i
        return -1

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        self._pressed = self._index(e.position().toPoint())

    def mouseReleaseEvent(self, e):
        i = self._index(e.position().toPoint())
        if i == self._pressed and i >= 0:
            w = self.window()
            if i == 0:
                w.close()
            elif i == 1:
                w.showMinimized()
            else:
                w.showNormal() if w.isMaximized() else w.showMaximized()
        self._pressed = -1

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        active = self.window().isActiveWindow() or self._hover
        for i, col in enumerate(self.COLORS):
            r = self._circle(i)
            base = QColor(col) if active else QColor(128, 128, 128, 110)
            p.setPen(QPen(base.darker(125), 0.8))
            p.setBrush(base)
            p.drawEllipse(r)
            if self._hover:
                p.setPen(QPen(QColor(0, 0, 0, 150), 1.3, Qt.SolidLine, Qt.RoundCap))
                cx, cy = r.center().x(), r.center().y()
                k = 2.6
                if i == 0:
                    p.drawLine(QPointF(cx - k, cy - k), QPointF(cx + k, cy + k))
                    p.drawLine(QPointF(cx + k, cy - k), QPointF(cx - k, cy + k))
                elif i == 1:
                    p.drawLine(QPointF(cx - k - 0.6, cy), QPointF(cx + k + 0.6, cy))
                else:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(0, 0, 0, 150))
                    path = QPainterPath()
                    path.moveTo(cx - 3, cy + 1.2); path.lineTo(cx - 3, cy - 3); path.lineTo(cx + 1.2, cy - 3)
                    path.closeSubpath()
                    path.moveTo(cx + 3, cy - 1.2); path.lineTo(cx + 3, cy + 3); path.lineTo(cx - 1.2, cy + 3)
                    path.closeSubpath()
                    p.drawPath(path)
        p.end()



class ContentFrame(QFrame):
    """Zone de contenu ; peut afficher un dégradé de la couleur de la pochette en haut."""

    def __init__(self, bg, parent=None):
        super().__init__(parent)
        self.bg = bg
        self.tint = None
        from PySide6.QtCore import QEasingCurve, QVariantAnimation
        self._from = self._to = None
        self._k = 1.0
        self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=450)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._step)
        from .fx import GridSpotlight
        self.grid = GridSpotlight(self)       # quadrillage + lumière qui suit la souris

    def set_tint(self, color):
        """Glisse en douceur vers la nouvelle couleur (ou s'efface si None)."""
        cur = self._current()
        self._from = cur
        self._to = QColor(color) if color is not None else None
        if not self.isVisible():
            self._k = 1.0
            self.tint = self._to
            self.update()
            return
        self._anim.stop()
        self._anim.start()

    def _current(self):
        if self._from is None and self._to is None:
            return None
        a = self._from or QColor(self._to.red(), self._to.green(), self._to.blue(), 0)
        b = self._to or QColor(a.red(), a.green(), a.blue(), 0)
        k = self._k
        return QColor(int(a.red() + (b.red() - a.red()) * k), int(a.green() + (b.green() - a.green()) * k),
                      int(a.blue() + (b.blue() - a.blue()) * k), int(a.alpha() + (b.alpha() - a.alpha()) * k))

    def _step(self, k):
        self._k = float(k)
        self.tint = self._current()
        self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        R = self.bg.radius()
        path = QPainterPath()
        path.addRoundedRect(QRectF(-R, 0, self.width() + R, self.height() + R), R, R)
        p.setClipPath(path)
        self.grid.paint(p)
        if self.tint is None:
            p.end()
            return
        h = 460
        g = QLinearGradient(0, 0, 0, h)
        c = QColor(self.tint)
        base = c.alphaF()
        c.setAlphaF(0.62 * base)
        g.setColorAt(0, c)
        c.setAlphaF(0.30 * base)
        g.setColorAt(0.45, c)
        c.setAlphaF(0)
        g.setColorAt(1, c)
        p.fillRect(0, 0, self.width(), h, g)
        p.end()


class CapsuleWrap(QWidget):
    """Emplacement de la barre de lecture dans la fenêtre. Thème Liquid Glass : la barre en sort et devient une
    capsule qui FLOTTE par-dessus le bas de la fenêtre (voir MainWindow._sync_capsule) ; l'emplacement se replie."""

    def __init__(self, bar):
        super().__init__()
        from PySide6.QtWidgets import QHBoxLayout
        self.bar = bar
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(bar)
        bar.floating = False

    def set_floating(self, on, host):
        from . import glass
        on = bool(on)
        if on == self.bar.floating:
            return
        self.bar.floating = on
        self.bar.setFixedHeight(glass.CAPSULE_H if on else 84)
        inner = self.bar.layout()
        if inner is not None:
            inner.setContentsMargins(*((18, 2, 18, 2) if on else (16, 8, 20, 8)))
        if on:
            self.layout().removeWidget(self.bar)
            self.bar.setParent(host)
            self.setFixedHeight(0)
        else:
            self.bar.setParent(self)
            self.layout().addWidget(self.bar)
            self.setMinimumHeight(0)
            self.setMaximumHeight(16777215)
        self.bar.show()
