"""EFFETS VISUELS de 4tafy (Personnaliser > Effets visuels, chacun désactivable) :

- quadrillage en fond de la zone de contenu, avec une lumière qui suit la souris et allume les lignes à la couleur
  d'accent (repris de l'accueil de Xenora) ;
- cartes et tuiles : lueur qui suit la souris, contour qui s'illumine près du curseur, pochette qui zoome un peu,
  onde au clic ;
- apparition des cartes de l'accueil l'une après l'autre ;
- lueur douce autour des boutons lecture.

Tout est léger : un seul minuteur (60 images/s au plus, seulement quand la souris bouge ou qu'un fondu est en
cours), et seule la petite zone autour du curseur est redessinée."""
import math
import time

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPointF, QRect, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QCursor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, \
    QRadialGradient, QTransform
from PySide6.QtWidgets import QAbstractScrollArea, QApplication, QGraphicsDropShadowEffect, QWidget

STEP = 56            # pas du quadrillage (px)
SPOT = 230           # rayon de la lumière sous la souris (px)

# réglages et couleurs courants (posés par MainWindow.apply_theme → configure)
STATE = {"grid": True, "hover": True, "motion": True, "glass": False, "glow": QColor("#1ed760"),
         "accent": QColor("#1ed760"), "text": QColor("#ffffff"), "radius": 12,
         "vinyl": True, "wave": True, "tilt": True}


def configure(settings):
    c = settings.colors
    STATE.update(grid=bool(settings["fx_grid"]), hover=bool(settings["fx_hover"]),
                 motion=bool(settings["fx_motion"]), accent=QColor(c["accent"]), text=QColor(c["text"]))
    STATE.update({k: bool(settings["anim_" + k]) for k in ("vinyl", "wave", "tilt")})
    from . import glass
    STATE["glass"] = glass.is_on(settings)
    # verre liquide : les lueurs au survol sont blanches (reflets sur le verre) au lieu de la couleur d'accent
    STATE["glow"] = QColor("#ffffff") if STATE["glass"] else QColor(c["accent"])
    try:
        STATE["radius"] = min(int(settings["radius"]) + 2, 16)
    except (KeyError, TypeError, ValueError):
        STATE["radius"] = 12


def _rgba(c, a):
    c = QColor(c)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


# =========================================================================== quadrillage + lumière
class GridSpotlight(QObject):
    """Dessine le quadrillage dans un widget (la zone de contenu) et la lumière qui suit la souris.
    Le widget appelle paint(p) dans son paintEvent."""

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.top = 0                # rien au-dessus (barre du haut de la zone de contenu)
        self.pos = None             # position lissée de la lumière (coordonnées du widget)
        self.k = 0.0                # intensité (fondu d'entrée / de sortie)
        self._last_rect = QRect()
        self._static = None         # quadrillage fixe, gardé tant que la taille / les couleurs ne changent pas
        self._static_key = None
        self._timer = QTimer(self, interval=16, timeout=self._tick)
        self._timer.start()

    # -- suivi de la souris
    def _target(self):
        h = self.host
        w = h.window()
        if not STATE["grid"] or not h.isVisible() or not w.isActiveWindow() or w.isMinimized():
            return None
        local = h.mapFromGlobal(QCursor.pos())
        if not h.rect().contains(local):
            return None
        # la souris est sur un menu, une fenêtre de dialogue… : pas de lumière
        under = QApplication.widgetAt(QCursor.pos())
        if under is None or under.window() is not w:
            return None
        return QPointF(local)

    def _tick(self):
        tgt = self._target()
        want = 1.0 if tgt is not None else 0.0
        moved = False
        if tgt is not None:
            if self.pos is None or self.k < 0.02:
                self.pos = QPointF(tgt)
                moved = True
            else:
                d = tgt - self.pos
                if abs(d.x()) + abs(d.y()) > 0.5:
                    self.pos += d * 0.32           # la lumière rattrape la souris en douceur
                    moved = True
        if abs(want - self.k) > 0.01:
            self.k += (want - self.k) * (0.18 if want else 0.12)
            moved = True
        elif self.k != want:
            self.k = want
            moved = True
        if not moved or self.pos is None:
            self._timer.setInterval(16 if tgt is not None else 60)   # au repos : on regarde moins souvent
            return
        self._timer.setInterval(16)
        R = SPOT + 2
        r = QRect(int(self.pos.x() - R), int(self.pos.y() - R), 2 * R, 2 * R)
        self.host.update(r.united(self._last_rect))
        self._last_rect = r if self.k > 0.005 else QRect()

    # -- dessin
    def _static_grid(self):
        h = self.host
        key = (h.width(), h.height(), STATE["text"].rgba())
        if self._static is not None and self._static_key == key:
            return self._static
        dpr = h.devicePixelRatioF()
        img = QImage(int(h.width() * dpr) + 1, int(h.height() * dpr) + 1, QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setPen(QPen(_rgba(STATE["text"], 0.055), 1))
        for x in range(STEP, h.width(), STEP):
            p.drawLine(x, 0, x, h.height())
        for y in range(STEP, h.height(), STEP):
            p.drawLine(0, y, h.width(), y)
        # fondu vers le bas : bien visible en haut, presque effacé en bas
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        g = QLinearGradient(0, 0, 0, h.height())
        g.setColorAt(0, QColor(0, 0, 0, 255))
        g.setColorAt(0.55, QColor(0, 0, 0, 150))
        g.setColorAt(1, QColor(0, 0, 0, 40))
        p.fillRect(0, 0, h.width(), h.height(), g)
        p.end()
        self._static, self._static_key = img, key
        return img

    def paint(self, p):
        if not STATE["grid"]:
            return
        if STATE.get("glass"):                  # verre liquide : pas de quadrillage, un reflet suit la souris
            if self.pos is not None and self.k > 0.005:
                g = QRadialGradient(self.pos, SPOT)     # (dans la zone que _tick fait redessiner)
                g.setColorAt(0, _rgba("#ffffff", 0.10 * self.k))
                g.setColorAt(0.5, _rgba("#ffffff", 0.035 * self.k))
                g.setColorAt(1, _rgba("#ffffff", 0))
                p.save()
                p.setClipRect(QRect(0, self.top, self.host.width(), self.host.height() - self.top), Qt.IntersectClip)
                p.fillRect(QRectF(self.pos.x() - SPOT, self.pos.y() - SPOT, SPOT * 2, SPOT * 2), g)
                p.restore()
            return
        p.save()
        p.setClipRect(QRect(0, self.top, self.host.width(), self.host.height() - self.top), Qt.IntersectClip)
        p.drawImage(0, 0, self._static_grid())
        if self.pos is not None and self.k > 0.005:
            self._paint_spot(p)
        p.restore()

    def _cached(self, dpr):
        """Images toutes prêtes (refaites seulement si l'accent ou l'écran change) : lignes à l'accent, halo, masque."""
        key = (STATE["accent"].rgba(), dpr)
        if getattr(self, "_cache_key", None) == key:
            return self._cache
        R, acc = SPOT, STATE["accent"]

        def blank(w, h):
            im = QImage(int(w * dpr) + 1, int(h * dpr) + 1, QImage.Format_ARGB32_Premultiplied)
            im.setDevicePixelRatio(dpr)
            im.fill(Qt.transparent)
            return im
        side = 2 * R + STEP
        tile = blank(side, side)
        q = QPainter(tile)
        q.setPen(QPen(_rgba(acc, 0.62), 1))
        for v in range(0, side + 1, STEP):
            q.drawLine(QPointF(v + 0.5, 0), QPointF(v + 0.5, side))
            q.drawLine(QPointF(0, v + 0.5), QPointF(side, v + 0.5))
        q.end()
        halo = blank(2 * R, 2 * R)
        q = QPainter(halo)
        g = QRadialGradient(QPointF(R, R), R)
        g.setColorAt(0, _rgba(acc, 0.13))
        g.setColorAt(0.6, _rgba(acc, 0.04))
        g.setColorAt(1, _rgba(acc, 0))
        q.fillRect(0, 0, 2 * R, 2 * R, g)
        q.end()
        mask = blank(2 * R, 2 * R)
        q = QPainter(mask)
        m = QRadialGradient(QPointF(R, R), R)
        m.setColorAt(0, QColor(0, 0, 0, 255))
        m.setColorAt(0.45, QColor(0, 0, 0, 130))
        m.setColorAt(1, QColor(0, 0, 0, 0))
        q.fillRect(0, 0, 2 * R, 2 * R, m)
        q.end()
        self._cache, self._cache_key = (tile, halo, mask), key
        return self._cache

    def _paint_spot(self, p):
        R = SPOT
        cx, cy = self.pos.x(), self.pos.y()
        dpr = self.host.devicePixelRatioF()
        tile, halo, mask = self._cached(dpr)
        ox, oy = cx - R, cy - R                 # coin de la lumière dans le widget
        img = QImage(int(2 * R * dpr) + 1, int(2 * R * dpr) + 1, QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.transparent)
        q = QPainter(img)
        q.setRenderHint(QPainter.Antialiasing)
        # lignes alignées sur le quadrillage fixe : décalage modulo le pas
        q.drawImage(QPointF((-ox) % STEP - STEP, (-oy) % STEP - STEP), tile)
        q.drawImage(0, 0, halo)
        q.setPen(Qt.NoPen)                      # petits points lumineux aux croisements les plus proches
        acc = STATE["accent"]
        x0 = math.floor(cx / STEP) * STEP
        y0 = math.floor(cy / STEP) * STEP
        for gx in (x0 - STEP, x0, x0 + STEP, x0 + 2 * STEP):
            for gy in (y0 - STEP, y0, y0 + STEP, y0 + 2 * STEP):
                d = math.hypot(gx - cx, gy - cy)
                if d < R * 0.7:
                    q.setBrush(_rgba(acc, 0.9 * (1 - d / (R * 0.7))))
                    q.drawEllipse(QPointF(gx - ox + 0.5, gy - oy + 0.5), 1.8, 1.8)
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)   # rond, fondu sur les bords
        q.drawImage(0, 0, mask)
        q.end()
        p.setOpacity(self.k)
        p.drawImage(QPointF(ox, oy), img)
        p.setOpacity(1.0)


# =========================================================================== cartes et tuiles
class HoverGlow:
    """À mélanger dans un QFrame cliquable (Clickable) : lueur qui suit la souris, contour lumineux, onde au clic.
    Le widget appelle _glow_init() puis _glow_paint(p) après le dessin de son fond."""

    def _glow_init(self):
        self.setMouseTracking(True)
        self._g_k = 0.0
        self._g_pos = None
        self._g_ripples = []        # [(position, début)]
        self._g_anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=200)
        self._g_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._g_anim.valueChanged.connect(self._glow_step)
        self._g_ripple_timer = QTimer(self, interval=16, timeout=self._ripple_tick)

    def _glow_step(self, v):
        self._g_k = float(v)
        self.glow_changed(self._g_k)
        self.update()

    def glow_changed(self, k):
        """Surchargé par les cartes (zoom de la pochette)."""

    def _glow_to(self, end):
        self._g_anim.stop()
        self._g_anim.setStartValue(self._g_k)
        self._g_anim.setEndValue(end)
        self._g_anim.setDuration(200 if end else 260)
        self._g_anim.start()

    def _glow_enter(self, pos=None):
        if STATE["hover"]:
            if pos is not None:
                self._g_pos = QPointF(pos)
            self._glow_to(1.0)

    def _glow_leave(self):
        self._glow_to(0.0)

    def _glow_move(self, pos):
        if STATE["hover"]:
            self._g_pos = QPointF(pos)
            self.update()

    def _glow_press(self, pos):
        if STATE["hover"]:
            self._g_ripples.append((QPointF(pos), time.monotonic()))
            self._g_ripple_timer.start()

    def _ripple_tick(self):
        now = time.monotonic()
        self._g_ripples = [(p, t) for p, t in self._g_ripples if now - t < 0.45]
        if not self._g_ripples:
            self._g_ripple_timer.stop()
        self.update()

    def _glow_paint(self, p):
        k = self._g_k
        if k <= 0.003 and not self._g_ripples:
            return
        acc = STATE.get("glow", STATE["accent"])
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        rad = STATE["radius"]
        path = QPainterPath()
        path.addRoundedRect(r, rad, rad)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setClipPath(path)
        pos = self._g_pos or QPointF(self.width() / 2, self.height() / 3)
        big = max(self.width(), self.height()) * 0.95
        if k > 0.003:
            g = QRadialGradient(pos, big)
            g.setColorAt(0, _rgba(acc, 0.22 * k))
            g.setColorAt(0.5, _rgba(acc, 0.07 * k))
            g.setColorAt(1, _rgba(acc, 0))
            p.fillRect(r, g)
        now = time.monotonic()
        for rp, t0 in self._g_ripples:           # onde au clic
            e = min(1.0, (now - t0) / 0.45)
            ee = 1 - (1 - e) ** 3
            reach = math.hypot(max(rp.x(), self.width() - rp.x()), max(rp.y(), self.height() - rp.y()))
            p.setPen(Qt.NoPen)
            p.setBrush(_rgba(acc, 0.26 * (1 - e)))
            p.drawEllipse(rp, reach * ee, reach * ee)
        p.setClipping(False)
        if k > 0.003:                             # contour : plus brillant près du curseur
            bg = QRadialGradient(pos, big * 0.9)
            bg.setColorAt(0, _rgba(acc, 0.95 * k))
            bg.setColorAt(0.55, _rgba(acc, 0.30 * k))
            bg.setColorAt(1, _rgba(acc, 0.10 * k))
            pen = QPen(bg, 1.2)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        p.restore()


class CoverView(QWidget):
    """Pochette qui réagit au survol. Dans une carte (pad > 0) elle s'incline sous la souris avec un reflet ; ailleurs,
    ou si « Cartes en relief » est coupé, elle zoome un peu dans son cadre arrondi."""

    def __init__(self, pixmap, size, radius=10, parent=None, pad=0):
        super().__init__(parent)
        self.setFixedSize(size + 2 * pad, size + 2 * pad)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._pm = pixmap
        self._radius, self._pad = radius, pad
        self._z = 0.0
        self._at = (0.0, 0.0)              # souris sur la pochette, de -1 à 1

    def setPixmap(self, pm):
        self._pm = pm
        self.update()

    def pixmap(self):
        return self._pm

    def set_zoom(self, k):
        z = k if STATE["motion"] else 0.0
        if abs(z - self._z) > 0.001:
            self._z = z
            self.update()

    def set_mouse(self, pos):
        """Position de la souris (dans la carte) : l'inclinaison la suit."""
        if self._pad and STATE["tilt"] and STATE["motion"]:
            c = self.geometry().center()
            h = self.width() / 2
            self._at = (max(-1.0, min(1.0, (pos.x() - c.x()) / h)), max(-1.0, min(1.0, (pos.y() - c.y()) / h)))
            self.update()

    def paintEvent(self, _):
        if self._pm is None or self._pm.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        g, z = self._pad, self._z
        w, h = self.width() - 2 * g, self.height() - 2 * g
        r = QRectF(-w / 2, -h / 2, w, h)
        p.translate(self.width() / 2, self.height() / 2)
        path = QPainterPath()
        path.addRoundedRect(r, self._radius, self._radius)
        if g and z > 0.001 and STATE["tilt"]:
            x, y = self._at
            p.setPen(Qt.NoPen)
            for i in range(1, g):                       # ombre, du côté opposé à la souris
                p.setBrush(QColor(0, 0, 0, int(15 * z)))
                p.drawRoundedRect(r.adjusted(-i, -i, i, i).translated(-1.5 * x * z, 1.5 * z), self._radius + i,
                                  self._radius + i)
            tf = QTransform()
            tf.rotate(11 * x * z, Qt.YAxis, 460)
            tf.rotate(-11 * y * z, Qt.XAxis, 460)
            tf.scale(1 + 0.02 * z, 1 + 0.02 * z)
            p.setTransform(tf, True)
            p.drawPixmap(r, self._pm, QRectF(self._pm.rect()))
            shine = QRadialGradient(QPointF(x * w / 2, y * h / 2), w * 0.75)
            shine.setColorAt(0, QColor(255, 255, 255, int(58 * z)))
            shine.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillPath(path, shine)
            p.end()
            return
        if z > 0.001:
            p.setClipPath(path)
            p.scale(1 + 0.06 * z, 1 + 0.06 * z)
        p.drawPixmap(r, self._pm, QRectF(self._pm.rect()))
        p.end()


# =========================================================================== petits plus
def glow_button(btn, strength=1.0):
    """Lueur douce de la couleur d'accent autour d'un bouton (lecture)."""
    if not STATE["hover"]:
        btn.setGraphicsEffect(None)
        return
    fx = btn.graphicsEffect()
    if not isinstance(fx, QGraphicsDropShadowEffect):
        fx = QGraphicsDropShadowEffect(btn)
        btn.setGraphicsEffect(fx)
    fx.setOffset(0, 0)
    fx.setBlurRadius(int(26 * strength))
    fx.setColor(_rgba(STATE["accent"], 0.55))


HOLD = False        # pendant l'arrivée depuis « Qui écoute ? » (arrival.py) : la page est déjà complète


def stagger(widgets, step_ms=22, limit=40):
    """Les widgets apparaissent l'un après l'autre, en fondu (invisibles dès maintenant, puis chacun son tour)."""
    if not STATE["motion"] or HOLD:
        return
    from PySide6.QtCore import QPropertyAnimation
    from PySide6.QtWidgets import QGraphicsOpacityEffect
    for i, w in enumerate(widgets[:limit]):
        fx = QGraphicsOpacityEffect(w)
        fx.setOpacity(0.0)
        w.setGraphicsEffect(fx)
        a = QPropertyAnimation(fx, b"opacity", w)
        a.setDuration(320)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.finished.connect(lambda w=w: _drop_effect(w))
        w._stagger_anim = a
        QTimer.singleShot(i * step_ms, a.start)


def _drop_effect(w):
    try:
        w.setGraphicsEffect(None)       # plus aucun coût une fois apparu
    except RuntimeError:                # widget détruit entre-temps (page reconstruite)
        pass


# =========================================================================== menu de gauche
class NavIndicator(QWidget):
    """Petite barre d'accent lumineuse à gauche de l'onglet choisi ; elle glisse d'un onglet à l'autre.
    (Seulement avec le style de menu « doux » : les styles « pastille » et « barre » ont déjà leur repère.)"""
    W, H = 3, 18

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.resize(self.W + 12, self.H + 12)          # place pour la lueur
        self._btn = None
        from PySide6.QtCore import QPropertyAnimation
        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(280)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        parent.installEventFilter(self)
        self.hide()

    def _spot(self, btn):
        from PySide6.QtCore import QPoint
        p = btn.mapTo(self.parentWidget(), QPoint(0, 0))
        return QPoint(p.x() - 7 - 6, p.y() + (btn.height() - self.H) // 2 - 6)   # dans la marge, à gauche de l'onglet

    def follow(self, btn, enabled=True):
        """Glisse jusqu'à l'onglet btn (None : disparaît)."""
        if btn is None or not enabled or not btn.isVisible():
            self._btn = None
            self.hide()
            return
        first = self._btn is None or not self.isVisible()
        self._btn = btn
        end = self._spot(btn)
        self._anim.stop()
        if first or not STATE["motion"]:
            self.move(end)
        else:
            self._anim.setStartValue(self.pos())
            self._anim.setEndValue(end)
            self._anim.start()
        self.show()
        self.raise_()

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if e.type() in (QEvent.Resize, QEvent.LayoutRequest) and self._btn is not None:
            QTimer.singleShot(0, self._snap)
        return False

    def _snap(self):
        if self._btn is not None and self._anim.state() != self._anim.State.Running:
            try:
                self.move(self._spot(self._btn))
            except RuntimeError:
                self._btn = None

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        acc = STATE["accent"]
        g = QRadialGradient(QPointF(self.width() / 2, self.height() / 2), self.height() / 2)
        g.setColorAt(0, _rgba(acc, 0.55))
        g.setColorAt(1, _rgba(acc, 0))
        p.fillRect(self.rect(), g)
        p.setPen(Qt.NoPen)
        p.setBrush(acc)
        p.drawRoundedRect(QRectF(6, 6, self.W, self.H), 1.5, 1.5)
        p.end()


def breathe(btn, on):
    """Le bouton lecture « respire » doucement pendant la lecture (sa lueur grandit et diminue)."""
    fx = btn.graphicsEffect()
    anim = getattr(btn, "_breath", None)
    if not on or not STATE["hover"] or not STATE["motion"] or not isinstance(fx, QGraphicsDropShadowEffect):
        if anim is not None:
            anim.stop()
        if isinstance(fx, QGraphicsDropShadowEffect):
            fx.setBlurRadius(int(26 * 0.9))
            fx.setColor(_rgba(STATE["accent"], 0.55))
        return
    if anim is None:
        anim = QVariantAnimation(btn, startValue=0.0, endValue=1.0, duration=2600)
        anim.setLoopCount(-1)

        def step(v, b=btn):
            e = b.graphicsEffect()
            if isinstance(e, QGraphicsDropShadowEffect):
                k = 0.5 - 0.5 * math.cos(2 * math.pi * float(v))      # 0 → 1 → 0, en douceur
                e.setBlurRadius(20 + 16 * k)
                e.setColor(_rgba(STATE["accent"], 0.40 + 0.30 * k))
        anim.valueChanged.connect(step)
        btn._breath = anim
    if anim.state() != anim.State.Running:
        anim.start()


# =========================================================================== défilement doux à la molette
class SmoothWheel(QObject):
    """La molette fait glisser les pages et les listes en douceur (au lieu de sauter d'un coup) : chaque cran
    ajoute la même distance qu'avant à une cible, et la barre y glisse avec un ralenti (OutCubic, 300 ms).
    Les pavés tactiles (défilement au pixel près) gardent leur comportement natif, déjà fluide."""
    DURATION = 300

    def eventFilter(self, obj, e):
        if e.type() != QEvent.Wheel or not STATE["motion"]:
            return False
        area = obj.parentWidget() if obj is not None else None
        if not isinstance(area, QAbstractScrollArea) or area.viewport() is not obj:
            return False
        if e.modifiers() != Qt.NoModifier or not e.pixelDelta().isNull() or e.angleDelta().y() == 0:
            return False
        bar = area.verticalScrollBar()
        if bar is None or bar.maximum() <= bar.minimum() or not bar.isEnabled():
            return False
        return smooth_scroll(bar, e.angleDelta().y() / 120.0)


def smooth_scroll(bar, notches):
    """Fait glisser `bar` de `notches` crans de molette (positif = vers le haut). Renvoie True si géré."""
    from PySide6.QtWidgets import QApplication
    step = bar.singleStep() * QApplication.wheelScrollLines()
    step = max(step, 1)
    anim = getattr(bar, "_smooth", None)
    if anim is None:
        anim = QVariantAnimation(bar, duration=SmoothWheel.DURATION)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.valueChanged.connect(lambda v, b=bar: b.setValue(int(round(float(v)))))
        bar.sliderPressed.connect(anim.stop)              # on attrape la barre : l'animation s'arrête
        bar._smooth = anim
        bar._smooth_target = bar.value()
    running = anim.state() == anim.State.Running
    base = bar._smooth_target if running else bar.value()
    target = max(bar.minimum(), min(bar.maximum(), base - notches * step))
    if target == bar.value() and not running:
        return True                                       # déjà en butée : rien à faire, mais on mange l'évènement
    bar._smooth_target = target
    anim.stop()
    anim.setStartValue(float(bar.value()))
    anim.setEndValue(float(target))
    anim.start()
    return True


# =========================================================================== lignes qui apparaissent en glissant
class RowReveal(QObject):
    """Quand on fait défiler une liste de sons, chaque ligne qui entre à l'écran apparaît en fondu et glisse de
    quelques pixels depuis le bord par lequel elle arrive. Le délégué lit `progress(row)` en peignant."""
    DURATION = 0.26
    SHIFT = 10

    def __init__(self, view):
        super().__init__(view)
        self.v = view
        self._born = {}             # ligne -> (instant d'entrée, sens : +1 vient du bas, -1 du haut)
        self._range = None
        self._timer = QTimer(self, interval=16)
        self._timer.timeout.connect(self._tick)
        view.verticalScrollBar().valueChanged.connect(self._scrolled)

    def reset(self):
        self._born.clear()
        self._range = None

    def _visible(self):
        v = self.v
        top = v.rowAt(0)
        bot = v.rowAt(v.viewport().height() - 1)
        if top < 0:
            return None
        return top, (bot if bot >= 0 else v.rowCount() - 1)

    def _scrolled(self, _v):
        new = self._visible()
        old = self._range
        self._range = new
        if not (STATE["motion"] and new and old) or new == old:
            return
        now = time.monotonic()
        down = new[0] > old[0] or new[1] > old[1]
        for r in range(new[0], new[1] + 1):
            if r < old[0] or r > old[1]:
                self._born[r] = (now, 1 if down else -1)
        if self._born and not self._timer.isActive():
            self._timer.start()

    def _tick(self):
        now = time.monotonic()
        for r in [r for r, (t0, _d) in self._born.items() if now - t0 >= self.DURATION]:
            del self._born[r]
        self.v.viewport().update()
        if not self._born:
            self._timer.stop()

    def progress(self, row):
        """(opacité, décalage vertical en px) pour peindre la ligne ; (1, 0) si elle ne bouge pas."""
        b = self._born.get(row)
        if b is None:
            return 1.0, 0.0
        k = min(1.0, (time.monotonic() - b[0]) / self.DURATION)
        e = 1 - (1 - k) ** 3                              # ralenti à l'arrivée
        return 0.25 + 0.75 * e, (1 - e) * self.SHIFT * b[1]
