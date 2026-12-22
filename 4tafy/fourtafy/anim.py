"""Petites animations de 4tafy (courtes, 0,12 à 0,3 s, et légères : rien qui redessine toute la fenêtre).

- pop(btn)          : l'icône d'un bouton grossit puis revient (j'aime, aléatoire, lecture…)
- spin(btn, ...)    : l'icône tourne d'un quart de tour (rouage)
- slide_in(w)       : un widget posé à la main glisse de quelques pixels en apparaissant
- fade_in(w)        : un petit widget apparaît en fondu (l'effet est retiré à la fin)
- MenuFader         : tous les menus et infobulles s'ouvrent en fondu
"""
from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPoint, QPropertyAnimation, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QIcon, QPixmap, QTransform
from PySide6.QtWidgets import QGraphicsOpacityEffect, QMenu


def _motion():
    """Réglage « Animations » (Personnaliser) : coupé, on ne garde que les fondus très courts."""
    try:
        from .fx import STATE
        return bool(STATE.get("motion", True))
    except Exception:
        return True


def _keep(owner, name, anim):
    """Garde l'animation en vie (et remplace la précédente du même nom)."""
    old = getattr(owner, name, None)
    if old is not None:
        old.stop()
    setattr(owner, name, anim)
    return anim


def pop(btn, peak=1.32, ms=280):
    """L'icône grossit puis revient à sa taille (petit « boing »)."""
    if not btn.isVisible():
        return
    base = getattr(btn, "_pop_base", None) or btn.iconSize()
    btn._pop_base = QSize(base)
    a = _keep(btn, "_pop_anim", QVariantAnimation(btn, startValue=0.0, endValue=1.0, duration=ms))

    def step(t):
        t = float(t)
        k = 1 + (peak - 1) * (4 * t * (1 - t))          # monte puis redescend
        btn.setIconSize(QSize(round(base.width() * k), round(base.height() * k)))

    a.valueChanged.connect(step)
    a.finished.connect(lambda: btn.setIconSize(base))
    a.setEasingCurve(QEasingCurve.OutCubic)
    a.start()


def spin(btn, pixmap, degrees=90, ms=320):
    """L'icône tourne (ex. le rouage quand on ouvre son menu)."""
    if not btn.isVisible() or pixmap is None or pixmap.isNull():
        return
    a = _keep(btn, "_spin_anim", QVariantAnimation(btn, startValue=0.0, endValue=float(degrees), duration=ms))
    a.setEasingCurve(QEasingCurve.OutCubic)

    def step(d):
        img = pixmap.transformed(QTransform().rotate(float(d)), Qt.SmoothTransformation)
        dx, dy = (img.width() - pixmap.width()) // 2, (img.height() - pixmap.height()) // 2
        out = QPixmap(pixmap.size())
        out.setDevicePixelRatio(pixmap.devicePixelRatio())
        out.fill(Qt.transparent)
        from PySide6.QtGui import QPainter
        p = QPainter(out)
        p.drawPixmap(-dx / pixmap.devicePixelRatio(), -dy / pixmap.devicePixelRatio(), img)
        p.end()
        btn.setIcon(QIcon(out))

    a.valueChanged.connect(step)
    a.start()


def slide_in(w, dx=0, dy=8, ms=180):
    """Le widget (placé à la main, pas dans un layout) arrive en glissant de quelques pixels."""
    end = w.pos()
    a = _keep(w, "_slide_anim", QPropertyAnimation(w, b"pos", w))
    a.setDuration(ms)
    a.setStartValue(end + QPoint(dx, dy))
    a.setEndValue(end)
    a.setEasingCurve(QEasingCurve.OutCubic)
    a.start()


def fade_in(w, ms=220, start=0.0):
    """Fondu d'apparition ; l'effet est retiré à la fin (aucun coût ensuite)."""
    if not w.isVisible():
        return
    fx = QGraphicsOpacityEffect(w)
    fx.setOpacity(start)
    w.setGraphicsEffect(fx)
    a = _keep(w, "_fade_anim_in", QPropertyAnimation(fx, b"opacity", w))
    a.setDuration(ms)
    a.setStartValue(start)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve.OutCubic)
    a.finished.connect(lambda: w.setGraphicsEffect(None))
    a.start()


class MenuFader(QObject):
    """Filtre global : chaque menu s'ouvre en fondu rapide (0,12 s)."""

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Show and isinstance(obj, QMenu):
            obj.setWindowOpacity(0.0)
            a = _keep(obj, "_menu_fade", QPropertyAnimation(obj, b"windowOpacity", obj))
            a.setDuration(140)
            a.setStartValue(0.0)
            a.setEndValue(1.0)
            a.setEasingCurve(QEasingCurve.OutCubic)
            a.start()
            if _motion():                                # et descend de 6 px (une fois placé par Qt)
                end = obj.pos()
                m = _keep(obj, "_menu_slide", QPropertyAnimation(obj, b"pos", obj))
                m.setDuration(160)
                m.setStartValue(end - QPoint(0, 6))
                m.setEndValue(end)
                m.setEasingCurve(QEasingCurve.OutCubic)
                m.start()
        return False


def crossfade_pixmap(lbl, pixmap, ms=260):
    """Change l'image d'un QLabel en fondu : l'ancienne image s'efface par-dessus la nouvelle."""
    old = lbl.pixmap()
    lbl.setPixmap(pixmap)
    if not _motion() or not lbl.isVisible() or old is None or old.isNull():
        return
    from PySide6.QtWidgets import QLabel
    import shiboken6
    prev = getattr(lbl, "_xfade_lbl", None)
    if prev is not None and shiboken6.isValid(prev):   # (déjà détruite par Qt si le fondu précédent est fini)
        prev.hide()
        prev.deleteLater()
    top = QLabel(lbl)
    top.setAttribute(Qt.WA_TransparentForMouseEvents)
    top.setPixmap(old)
    top.setGeometry(lbl.rect())
    top.setAlignment(lbl.alignment())
    fx = QGraphicsOpacityEffect(top)
    top.setGraphicsEffect(fx)
    top.show()
    lbl._xfade_lbl = top
    a = QPropertyAnimation(fx, b"opacity", top)
    a.setDuration(ms)
    a.setStartValue(1.0)
    a.setEndValue(0.0)
    a.setEasingCurve(QEasingCurve.InOutQuad)
    a.finished.connect(top.deleteLater)
    a.start()


def fade_out(w, ms=200, then=None):
    """Fondu de disparition puis hide() (l'effet est retiré ensuite)."""
    if not w.isVisible():
        return
    fx = QGraphicsOpacityEffect(w)
    w.setGraphicsEffect(fx)
    a = _keep(w, "_fade_anim_out", QPropertyAnimation(fx, b"opacity", w))
    a.setDuration(ms)
    a.setStartValue(1.0)
    a.setEndValue(0.0)
    a.setEasingCurve(QEasingCurve.InCubic)

    def done():
        w.hide()
        w.setGraphicsEffect(None)
        if then:
            then()

    a.finished.connect(done)
    a.start()
