"""Écrans des profils d'écoute : « Qui écoute ? » (au démarrage), fiche d'un profil (nom, photo, options) et menu
du rond de profil (barre d'icônes de gauche)."""
import math
import time

from PySide6.QtCore import QEasingCurve, QEvent, QEventLoop, QPoint, QPointF, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import (QDialog, QFileDialog, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from . import profiles
from .config import DEFAULT_SETTINGS
from .i18n import tr


def _colors(colors=None):
    c = dict(DEFAULT_SETTINGS["colors"])
    c.update(colors or {})
    try:                                   # police du thème du profil en cours
        from .config import Settings
        c.setdefault("_font", Settings()["font_family"] or "Inter")
    except Exception:
        c.setdefault("_font", "Inter")
    return c


def _qss(c):
    ov = "255,255,255" if QColor(c["bg"]).lightness() < 140 else "0,0,0"     # thème clair : voiles sombres
    return (f"""
QWidget {{ font-family: "{c.get('_font', 'Inter')}", "Segoe UI", "Helvetica Neue", sans-serif; }}
QLabel {{ color: {c['text']}; background: transparent; }}
QLabel#ptitle {{ font-size: 30px; font-weight: 800; }}
QLabel#psub {{ color: {c['subtext']}; font-size: 13px; }}
QLabel#plabel {{ color: {c['subtext']}; font-size: 12px; font-weight: 600; }}
QLabel#popt {{ font-size: 13px; }}
QLabel#popthint {{ color: {c['subtext']}; font-size: 12px; }}
QLabel#ph2 {{ font-size: 19px; font-weight: 700; }}
QLineEdit {{ background: rgba(0,0,0,0.25); color: {c['text']}; border: 1px solid rgba(255,255,255,0.14);
             border-radius: 10px; padding: 9px 12px; font-size: 14px; selection-background-color: {c['accent']}; }}
QLineEdit:focus {{ border: 1px solid rgba(255,255,255,0.32); }}
QPushButton {{ background: rgba(255,255,255,0.08); color: {c['text']}; border: none; border-radius: 10px;
               padding: 8px 16px; font-weight: 600; font-size: 13px; }}
QPushButton:hover {{ background: rgba(255,255,255,0.14); }}
QPushButton#ghost {{ background: transparent; color: {c['subtext']}; }}
QPushButton#ghost:hover {{ color: {c['text']}; }}
QPushButton#ok {{ background: {c['text']}; color: {c['bg']}; }}
QPushButton#ok:hover {{ background: #ffffff; }}
QPushButton#danger {{ background: transparent; color: #ff6b6b; padding-left: 0; }}
QPushButton#danger:hover {{ color: #ff8a8a; }}
QPushButton#pill {{ background: transparent; border: 1px solid rgba(255,255,255,0.22); border-radius: 15px;
                    padding: 6px 20px; min-height: 18px; color: {c['text']}; }}
QPushButton#pill:hover {{ border-color: rgba(255,255,255,0.45); }}
""").replace("255,255,255", ov)


class _Backdrop(QWidget):
    """Fond sombre avec deux lueurs (rouge et violette), coins arrondis : comme la maquette."""

    def __init__(self, c, radius=14, card=False):
        super().__init__()
        self.c, self.radius, self.card = c, radius, card
        self.margin = 0                 # ombre autour de la fenêtre (comme celle de 4tafy)

    def body(self):
        m = self.margin
        return QRectF(self.rect()).adjusted(m, m, -m, -m)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r, m = self.body(), self.margin
        p.setPen(Qt.NoPen)
        for i in range(m, 0, -1):       # la même ombre que chrome.WindowBackground
            p.setBrush(QColor(0, 0, 0, int(70 * (1 - i / m) ** 2.2) + 1))
            p.drawRoundedRect(r.adjusted(-i, -i + 3, i, i + 3), self.radius + i, self.radius + i)
        path = QPainterPath()
        path.addRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), self.radius, self.radius)
        base = QColor(self.c["bg"])
        dark = base.lightness() < 140
        p.fillPath(path, base if self.card else base.darker(140 if dark else 103))
        if not self.card:
            for cx, cy, col, a in ((0.3, 0.3, self.c["accent"], 70), (0.78, 0.75, "#7b2ff7", 55)):
                g = QRadialGradient(QPointF(r.x() + r.width() * cx, r.y() + r.height() * cy), r.width() * 0.42)
                k = QColor(col)
                k.setAlpha(a if dark else a // 3)            # thème clair : lueurs plus légères
                g.setColorAt(0, k)
                g.setColorAt(1, QColor(0, 0, 0, 0))
                p.fillPath(path, g)
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.end()


class _Bars(QWidget):
    """Les cinq barres du logo, qui bougent comme si un son passait."""
    BARS = ((69, 382, 131), (169, 277, 236), (269, 171, 342), (369, 68, 570), (469, 382, 131))    # x, y, hauteur (sur 82)

    def __init__(self, color, parent):
        super().__init__(parent)
        self.color = QColor(color)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._t0 = time.monotonic()
        self._timer = QTimer(self, interval=33)
        self._timer.timeout.connect(self.update)

    def showEvent(self, e):
        self._timer.start()

    def hideEvent(self, e):
        self._timer.stop()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k = self.height() / 640
        p.translate((self.width() - 500 * k) / 2, (self.height() - 586 * k) / 2)
        p.scale(k, k)
        p.setPen(Qt.NoPen)
        p.setBrush(self.color)
        t = time.monotonic() - self._t0
        for i, (x, y, h) in enumerate(self.BARS):
            f = 0.76 + 0.17 * math.sin(t * 6.3 + i * 1.9) + 0.11 * math.sin(t * 10.1 + i * 2.7)
            hh = max(82.0, h * f)
            p.drawRoundedRect(QRectF(x - 60, y - 60 + (h - hh) / 2, 82, hh), 41, 41)
        p.end()


class ProfileTile(QWidget):
    """Une photo ronde + le nom + une ligne grise. Survol : anneau blanc et léger grossissement."""
    clicked = Signal()

    def __init__(self, profile, sub="", add=False, c=None, size=116):
        super().__init__()
        self.p, self.sub, self.add, self.c, self.size_ = profile, sub, add, c, size
        self.edit = False
        self.seen = 1.0            # entrée en scène : 0 (invisible, plus bas) → 1
        self._h = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(size + 24, size + 64)
        self._a = QVariantAnimation(self, duration=160, easingCurve=QEasingCurve.OutCubic)
        self._a.valueChanged.connect(lambda v: (setattr(self, "_h", float(v)), self.update()))
        self.setAccessibleName(tr("Ajouter un profil") if add else profile.get("name", ""))

    def _hover(self, on):
        self._a.stop()
        self._a.setStartValue(self._h)
        self._a.setEndValue(1.0 if on else 0.0)
        self._a.start()

    def enterEvent(self, e):
        self._hover(True)

    def leaveEvent(self, e):
        self._hover(False)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.seen < 1:
            p.setOpacity(max(0.0, self.seen))
            p.translate(0, 26 * (1 - self.seen))
        s = self.size_ * (1 + 0.04 * self._h)
        x = (self.width() - s) / 2
        y = 12 + (self.size_ - s) / 2
        r = QRectF(x, y, s, s)
        if self.add:
            edge = QColor(self.c["text"])
            edge.setAlpha(70 + int(80 * self._h))
            p.setPen(QPen(edge, 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(r.adjusted(1, 1, -1, -1))
            p.setPen(QPen(QColor(self.c["subtext"]), 2, Qt.SolidLine, Qt.RoundCap))
            cx, cy, k = r.center().x(), r.center().y(), s * 0.14
            p.drawLine(QPointF(cx - k, cy), QPointF(cx + k, cy))
            p.drawLine(QPointF(cx, cy - k), QPointF(cx, cy + k))
        else:
            pm = profiles.avatar(self.p, s, self.devicePixelRatioF())
            p.drawPixmap(r.topLeft(), pm)
            if self._h > 0:
                edge = QColor(self.c["text"])
                edge.setAlpha(int(255 * self._h))
                p.setPen(QPen(edge, 3))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(r.adjusted(-2, -2, 2, 2))
            if self.edit:                                  # mode « Gérer » : petit crayon
                b = QRectF(r.right() - 34, r.bottom() - 34, 32, 32)
                p.setPen(QPen(QColor(self.c["bg"]), 3))
                p.setBrush(QColor("#2c2c31"))
                p.drawEllipse(b)
                p.setPen(QPen(QColor("#ffffff"), 1.8, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(b.left() + 11, b.bottom() - 11), QPointF(b.right() - 11, b.top() + 11))
                p.drawLine(QPointF(b.left() + 10, b.bottom() - 10), QPointF(b.left() + 13, b.bottom() - 10))
        name = tr("Ajouter") if self.add else self.p.get("name", "")
        f = p.font()
        f.setPixelSize(15)
        f.setWeight(f.Weight.DemiBold)
        p.setFont(f)
        p.setPen(QColor(self.c["text"]))
        top = 12 + self.size_ + 12
        p.drawText(QRectF(0, top, self.width(), 20), Qt.AlignHCenter | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(name, Qt.ElideRight, self.width() - 4))
        if self.sub:
            f.setPixelSize(12)
            f.setWeight(f.Weight.Normal)
            p.setFont(f)
            p.setPen(QColor(self.c["subtext"]))
            p.drawText(QRectF(0, top + 20, self.width(), 18), Qt.AlignHCenter | Qt.AlignVCenter, self.sub)
        p.end()


def _likes_text(pid):
    n = profiles.liked_count(pid)
    return tr("1 titre liké") if n == 1 else tr("{n} titres likés").format(n=n)


class WhoIsListening(QDialog):
    """« Qui écoute ? » : le logo bat au milieu, monte, puis les profils apparaissent ; un clic ouvre 4tafy avec ce
    profil, dans la même fenêtre (arrival.py)."""
    ready = Signal()                # profil choisi et code chargé : 4tafy peut construire sa fenêtre

    def __init__(self, colors=None, parent=None):
        super().__init__(parent)
        self.c = _colors(colors)
        self.choice = None
        self.setWindowTitle("4tafy")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        from . import arrival
        self.resize(*arrival.start_size(self.screen()))      # même taille que 4tafy : la fenêtre ne saute pas
        self.setMinimumSize(1000, 660)
        self.preload, self.cover = arrival.Preload(), None
        self.setStyleSheet(_qss(self.c))
        bg = _Backdrop(self.c)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(bg)
        v = self._v = QVBoxLayout(bg)
        top = QHBoxLayout()
        from .chrome import DragArea, TrafficLights
        self.lights = TrafficLights()
        top.addWidget(self.lights)
        drag = DragArea()
        drag.setFixedHeight(26)
        top.addWidget(drag, 1)
        logo = self.logo = QLabel()
        from . import graphics as gfx
        logo.setPixmap(gfx.wordmark_pixmap(22, self.c["text"], self.c["accent"], self.devicePixelRatioF()))
        top.addWidget(logo)
        v.addLayout(top)
        v.addStretch(2)
        self.slot = QWidget()                   # place du logo animé, au-dessus du titre
        self.slot.setFixedHeight(64)
        v.addWidget(self.slot)
        v.addSpacing(12)
        t = QLabel(tr("Qui écoute ?"))
        t.setObjectName("ptitle")
        t.setAlignment(Qt.AlignCenter)
        v.addWidget(t)
        s = QLabel(tr("Chaque profil a ses titres likés, ses playlists, son historique et son bilan."))
        s.setObjectName("psub")
        s.setAlignment(Qt.AlignCenter)
        s.setWordWrap(True)
        v.addWidget(s)
        v.addSpacing(34)
        self.row = QHBoxLayout()
        self.row.setSpacing(22)
        v.addLayout(self.row)
        v.addSpacing(34)
        self.manage_btn = QPushButton(tr("Gérer les profils"))
        self.manage_btn.setObjectName("pill")
        self.manage_btn.setCursor(Qt.PointingHandCursor)
        self.manage_btn.clicked.connect(self._toggle_manage)
        mb = QHBoxLayout()
        mb.addStretch()
        mb.addWidget(self.manage_btn)
        mb.addStretch()
        v.addLayout(mb)
        v.addStretch(3)
        self.manage = False
        self.texts = (t, s, self.manage_btn)
        self.bg, self.bars = bg, _Bars(self.c["accent"], bg)
        self._frame()
        self._t = 1.0
        self._intro = QVariantAnimation(self, duration=1700, startValue=0.0, endValue=1.0)
        self._intro.valueChanged.connect(self._step)
        self._intro.finished.connect(lambda: self.preload.start(True))     # 4tafy se charge pendant qu'on choisit
        self._fill()

    # ------------------------------------------------------------------ animation d'ouverture
    def showEvent(self, e):
        super().showEvent(e)
        if self._intro.state() == QVariantAnimation.Stopped and not getattr(self, "_shown", False):
            self._shown = True
            from .config import Settings
            if Settings()["fx_motion"]:         # réglage « animations » coupé : l'écran s'affiche directement
                self._step(0.0)
                self._intro.start()
                self.preload.start()
            else:
                self._step(1.0)
                self.preload.start(True)

    def _frame(self):
        """Ombre et coins de la fenêtre, comme 4tafy (aucun des deux en plein écran)."""
        from .chrome import SHADOW
        from .config import Settings
        s, full = Settings(), self.isMaximized()
        m = self.bg.margin = 0 if full or not s["window_shadow"] else SHADOW
        self.bg.radius = 0 if full else s["radius"]
        self._v.setContentsMargins(18 + m, 16 + m, 22 + m, 30 + m)
        self.bg.update()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.WindowStateChange and hasattr(self, "bg"):
            self._frame()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, lambda: self._step(self._t))      # une fois les places recalculées

    def _step(self, t):
        """0 → 0,45 : le logo bat, seul, en grand au milieu ; ensuite il monte et le reste apparaît, un par un
        (le titre seulement une fois le logo passé : jamais l'un sur l'autre)."""
        self._t = t = float(t)
        out = QEasingCurve(QEasingCurve.OutCubic).valueForProgress
        go = QEasingCurve(QEasingCurve.InOutCubic).valueForProgress(min(1.0, max(0.0, (t - 0.42) / 0.33)))
        end = self.slot.geometry()
        h = 64 + 86 * (1 - go)
        cx = end.center().x()
        cy = self.bg.height() / 2 + (end.center().y() - self.bg.height() / 2) * go
        self.bars.setGeometry(round(cx - h / 2), round(cy - h / 2), round(h), round(h))
        for i, w in enumerate(self.texts):
            self._fade(w, out(min(1.0, max(0.0, (t - (0.82 if w is self.manage_btn else 0.67 + 0.03 * i)) / 0.18))))
        for i, w in enumerate(self.tiles + ([self.add_tile] if self.add_tile else [])):
            w.seen = out(min(1.0, max(0.0, (t - 0.64 - 0.035 * min(i, 5)) / 0.18)))
            w.update()

    @staticmethod
    def _fade(w, v):
        if v >= 1:
            w.setGraphicsEffect(None)
            return
        if w.graphicsEffect() is None:
            w.setGraphicsEffect(QGraphicsOpacityEffect(w))
        w.graphicsEffect().setOpacity(v)

    def mousePressEvent(self, e):
        self._skip()
        super().mousePressEvent(e)

    def _skip(self):
        """Un clic pendant l'animation la termine tout de suite."""
        if self._intro.state() == QVariantAnimation.Running:
            self._intro.stop()
            self._step(1.0)
            self.preload.start(True)

    def _fill(self):
        while self.row.count():
            it = self.row.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.row.addStretch()
        self.tiles, self.add_tile = [], None
        for p in profiles.load()["profiles"][:8]:
            tile = ProfileTile(p, _likes_text(p["id"]), c=self.c)
            tile.edit = self.manage
            tile.clicked.connect(lambda pid=p["id"]: self._pick(pid))
            self.row.addWidget(tile)
            self.tiles.append(tile)
        if len(profiles.load()["profiles"]) < 8:
            add = ProfileTile({}, " ", add=True, c=self.c)
            add.clicked.connect(self._add)
            self.row.addWidget(add)
            self.add_tile = add
        self.row.addStretch()

    def _toggle_manage(self):
        self.manage = not self.manage
        self.manage_btn.setText(tr("Terminé") if self.manage else tr("Gérer les profils"))
        for t in self.tiles:
            t.edit = self.manage
            t.update()

    def _pick(self, pid):
        if self.manage:
            ProfileDialog(pid, self.c, self, can_delete=pid != profiles.MAIN).exec()
            self._fill()
            return
        if self.choice is not None:
            return
        self._skip()
        self.choice = pid
        tile = next((t for t in self.tiles if t.p.get("id") == pid), None)
        self._go(tile)

    def _go(self, tile):
        """La photo choisie passe au centre et le reste s'efface ; 4tafy finit de se charger pendant ce temps."""
        from . import arrival
        from .config import Settings
        start, full = None, None
        if tile is not None:
            k = tile.size_
            o = tile.mapTo(self, QPoint((tile.width() - k) // 2, 12))
            start = QRectF(o.x(), o.y(), k, k)
            tile.seen = 0.0
            full = self.grab()
        for w in (*self.texts, *self.tiles, self.add_tile, self.bars):
            if w is not None:
                w.setGraphicsEffect(None)
                w.setVisible(False)
        self.lights.lit = True
        top = self.grab()
        self.lights.hide()
        self.logo.hide()
        base = self.grab()
        self.cover = c = arrival.Cover(self, profiles.get(self.choice) or {"id": self.choice}, base, self.bg.body(),
                                       self.bg.radius, self.c)
        c.full, c.start, c.top = full, start, top
        self.bg.hide()
        c.show()
        self.preload.start()
        c.enter(480 if Settings()["fx_motion"] else 1, lambda: arrival.load(c, self.preload, self.ready.emit))

    def _add(self):
        d = ProfileDialog(None, self.c, self)
        if d.exec() and d.pid:
            self._fill()

    @staticmethod
    def choose(colors=None, pid=None):
        """Attend le choix et rend l'écran, ENCORE OUVERT (4tafy prend sa place : arrival.hand_over), ou None s'il a été
        fermé. pid : profil déjà connu (on vient d'en changer), sa photo apparaît directement."""
        d = WhoIsListening(colors)
        scr = d.screen().availableGeometry() if d.screen() else None
        if scr is not None:
            d.move(scr.center() - d.rect().center())
        if pid is not None:
            d.choice, d._shown = pid, True
            d._go(None)
        loop, ok = QEventLoop(), []
        d.ready.connect(lambda: (ok.append(1), loop.quit()))
        d.finished.connect(lambda _r: loop.quit())
        d.show()
        loop.exec()
        return d if ok else None


class ProfileDialog(QDialog):
    """Fiche d'un profil : photo, nom, options communes. pid=None : nouveau profil."""

    def __init__(self, pid, colors=None, parent=None, can_delete=False):
        super().__init__(parent)
        self.c = _colors(colors)
        self.pid = pid
        self.p = dict(profiles.get(pid) or {"id": "new", "name": "", "photo": ""}) if pid else \
            {"id": "new", "name": "", "photo": ""}
        self._photo_src, self._clear_photo, self._confirm = None, False, False
        self.setWindowTitle(tr("Modifier le profil") if pid else tr("Nouveau profil"))
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(_qss(self.c))
        self.setFixedWidth(540)
        card = _Backdrop(self.c, 20, card=True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(card)
        v = QVBoxLayout(card)
        v.setContentsMargins(28, 26, 28, 24)
        v.setSpacing(0)
        h = QLabel(self.windowTitle())
        h.setObjectName("ph2")
        v.addWidget(h)
        v.addSpacing(20)
        top = QHBoxLayout()
        top.setSpacing(22)
        self.pic = QLabel()
        self.pic.setFixedSize(108, 108)
        self.pic.setCursor(Qt.PointingHandCursor)
        self.pic.mousePressEvent = lambda e: self._choose_photo()
        top.addWidget(self.pic)
        btns = QVBoxLayout()
        btns.setSpacing(8)
        btns.addStretch()
        b = QPushButton(tr("Choisir une photo…"))
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(self._choose_photo)
        btns.addWidget(b)
        self.initial_btn = QPushButton(tr("Utiliser l'initiale"))
        self.initial_btn.setObjectName("ghost")
        self.initial_btn.setCursor(Qt.PointingHandCursor)
        self.initial_btn.clicked.connect(self._use_initial)
        btns.addWidget(self.initial_btn)
        btns.addStretch()
        top.addLayout(btns)
        top.addStretch()
        v.addLayout(top)
        v.addSpacing(22)
        lab = QLabel(tr("Nom du profil"))
        lab.setObjectName("plabel")
        v.addWidget(lab)
        v.addSpacing(6)
        self.name = QLineEdit(self.p.get("name", ""))
        self.name.setMaxLength(24)
        self.name.setPlaceholderText(tr("Ton prénom"))
        self.name.textChanged.connect(lambda _t: self._refresh_pic())
        self.name.returnPressed.connect(self._save)
        v.addWidget(self.name)
        v.addSpacing(16)
        from .widgets import Switch
        opts = profiles.load()
        self.sw_shared = Switch(lambda: self.c)
        self.sw_shared.setChecked(opts["shared"])
        self.sw_ask = Switch(lambda: self.c)
        self.sw_ask.setChecked(opts["ask"])
        for sw, title, hint in ((self.sw_shared, tr("Bibliothèque partagée"),
                                 tr("Les sons importés sont visibles par tous les profils")),
                                (self.sw_ask, tr("Demander qui écoute au démarrage"),
                                 tr("Sinon, 4tafy rouvre le dernier profil utilisé"))):
            line = QWidget()
            line.setStyleSheet("QWidget#optline { border-top: 1px solid rgba(255,255,255,0.07); }")
            line.setObjectName("optline")
            hl = QHBoxLayout(line)
            hl.setContentsMargins(0, 10, 0, 10)
            tv = QVBoxLayout()
            tv.setSpacing(1)
            a = QLabel(title)
            a.setObjectName("popt")
            bb = QLabel(hint)
            bb.setObjectName("popthint")
            bb.setWordWrap(True)
            tv.addWidget(a)
            tv.addWidget(bb)
            hl.addLayout(tv, 1)
            hl.addWidget(sw, 0, Qt.AlignVCenter)
            v.addWidget(line)
        v.addSpacing(16)
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.del_btn = QPushButton(tr("Supprimer le profil"))
        self.del_btn.setObjectName("danger")
        self.del_btn.setCursor(Qt.PointingHandCursor)
        self.del_btn.clicked.connect(self._delete)
        self.del_btn.setVisible(bool(pid) and can_delete)
        self.del_btn.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        foot.addWidget(self.del_btn)
        foot.addStretch()
        cancel = QPushButton(tr("Annuler"))
        cancel.setObjectName("ghost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        foot.addWidget(cancel)
        ok = QPushButton(tr("Enregistrer") if pid else tr("Créer le profil"))
        ok.setObjectName("ok")
        ok.setCursor(Qt.PointingHandCursor)
        ok.setDefault(True)
        ok.clicked.connect(self._save)
        foot.addWidget(ok)
        v.addLayout(foot)
        self._refresh_pic()
        self.name.setFocus()

    def _refresh_pic(self):
        p = dict(self.p, name=self.name.text() or self.p.get("name") or "?")
        if self._clear_photo:
            p["photo"] = ""
        dpr = self.devicePixelRatioF()
        if self._photo_src:
            from PySide6.QtGui import QPixmap
            from . import graphics as gfx   # noqa: F401
            src = QPixmap(self._photo_src)
            pm = QPixmap(round(108 * dpr), round(108 * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.transparent)
            qp = QPainter(pm)
            qp.setRenderHint(QPainter.Antialiasing)
            qp.setRenderHint(QPainter.SmoothPixmapTransform)
            path = QPainterPath()
            path.addEllipse(QRectF(0, 0, 108, 108))
            qp.setClipPath(path)
            side = min(src.width(), src.height())
            qp.drawPixmap(QRectF(0, 0, 108, 108), src,
                          QRectF((src.width() - side) / 2, (src.height() - side) / 2, side, side))
            qp.end()
        else:
            pm = profiles.avatar(p, 108, dpr)
        self.pic.setPixmap(pm)
        self.initial_btn.setVisible(bool(self._photo_src or (p.get("photo") and profiles.photo_file(p))))

    def _choose_photo(self):
        from pathlib import Path
        f, _ = QFileDialog.getOpenFileName(self, tr("Choisir une photo"), str(Path.home() / "Pictures"),
                                           tr("Images") + " (*.png *.jpg *.jpeg *.webp *.bmp *.gif)")
        if f:
            from PySide6.QtGui import QImage
            if QImage(f).isNull():
                return
            self._photo_src, self._clear_photo = f, False
            self._refresh_pic()

    def _use_initial(self):
        self._photo_src, self._clear_photo = None, True
        self._refresh_pic()

    def _delete(self):
        if not self._confirm:                 # deux clics : ses likes, playlists et son bilan partent pour de bon
            self._confirm = True
            self.del_btn.setText(tr("Confirmer : ses likes et playlists seront effacés"))
            return
        profiles.remove(self.pid)
        self.pid = None
        self.done(2)

    def _save(self):
        name = self.name.text().strip()
        if not name:
            self.name.setFocus()
            self.name.setPlaceholderText(tr("Écris un nom"))
            return
        if self.pid is None:
            self.pid = profiles.create(name)
        else:
            profiles.update(self.pid, name=name)
        if self._photo_src:
            profiles.set_photo(self.pid, self._photo_src)
        elif self._clear_photo:
            profiles.clear_photo(self.pid)
        profiles.set_options(shared=self.sw_shared.isChecked(), ask=self.sw_ask.isChecked())
        self.accept()

    def showEvent(self, e):
        super().showEvent(e)
        par = self.parentWidget()
        if par is not None:
            self.adjustSize()
            g = par.window().geometry()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)
