"""ÉGALISEUR EN DIRECT, intégré au lecteur : bouton à côté du micro des paroles, panneau avec 6 faders verticaux
et des préréglages. Appliqué pendant l'écoute à tout ce que tu écoutes, sans créer de fichier.

Le son passe par la sortie « en direct » des effets intégrés (live_tap) tant que l'égaliseur est activé (même si
un curseur repasse par 0 dB : la sortie ne se coupe pas et ne se relance pas pendant qu'on règle). Il s'applique
après le mode scène, et DANS la sortie d'un effet de la page Effets (karaoké…) si l'un d'eux joue déjà le son.

Propre même sur des sons déjà très forts : un léger préampli automatique quand on booste, puis sur les crêtes
c'est le BOOST qui recule un instant (BoostGuard) au lieu de faire écraser tout le son par le limiteur (pompage,
grésillement). Fondus quand on change de préréglage et quand on active / coupe l'égaliseur."""
import math
import time

import numpy as np
from scipy.ndimage import maximum_filter1d
from PySide6.QtCore import QObject, QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath
from PySide6.QtWidgets import QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from scipy import signal

from . import graphics as gfx
from . import live_tap
from . import studio_dsp as dsp
from .studio_live import Limiter
from .themes import qcolor

RANGE_DB = 12.0
SR = live_tap.SR      # 48 kHz : la fréquence de la chaîne en direct
FADE_S = 0.15          # fondu à l'activation / la désactivation (s)
PRESETS = {
    "Neutre": [0, 0, 0, 0, 0, 0],
    "Bass boost": [7, 5, 1, 0, 0, 1],
    "Graves + aigus (V)": [5, 3, -1, -1, 3, 5],
    "Voix claire": [-2, -1, 0, 3, 4, 2],
    "Rap / trap": [6, 4, 0, 1, 2, 2],
    "Électro / club": [6, 4, 0, -1, 2, 4],
    "Casque doux": [2, 1, 0, -1, -2, -3],
    "Petit haut-parleur": [-4, 2, 2, 2, 1, 0],
}
CUSTOM = "Personnalisé"


def _hz(f):
    return f"{f} Hz" if f < 1000 else f"{f / 1000:g} kHz"


class LiveEQ(QObject):
    """État et traitement de l'égaliseur (un seul pour toute l'appli : main.eq)."""
    changed = Signal()

    def __init__(self, main):
        super().__init__(main)
        self.m = main
        s = main.settings
        old = s.data.get("plugin_params", {}).pop("eq_direct", None)
        if old:   # ancien plugin « Égaliseur en direct » : on reprend ses réglages
            s["eq"] = {"on": bool(old.get("enabled")), "gains": [float(g) for g in old.get("gains", [0] * 6)],
                       "preset": old.get("preset", "Neutre")}
            s.save()
        st = s["eq"]
        self.on = bool(st["on"])
        self.gains = [float(g) for g in st["gains"]]
        self.preset = st["preset"]
        self._sos = dsp.eq_sos_full(self.gains, SR)
        self._pre = 1.0
        self._states = {}            # sortie en direct → _Chain (état des filtres, garde-fou, limiteur, fondu)
        self._fading = False
        self._on_since = 0.0
        self._save_timer = QTimer(self, singleShot=True, interval=400, timeout=self._save)
        self._fade_timer = QTimer(self, singleShot=True, interval=int(FADE_S * 1000) + 250, timeout=self._end_fade)
        live_tap.add_effect(self, 1)   # après le mode scène (ordre 0)
        self._update()

    # ------------------------------------------------------------------ réglages
    def active(self):
        """Activé (ou en train de s'éteindre en fondu) : le son passe par le traitement."""
        return self.on or self._fading

    def set_on(self, on):
        on = bool(on)
        if on == self.on:
            return
        self.on = on
        if on:
            self._on_since = time.monotonic()
        else:                       # on laisse le fondu se faire avant de rendre le son au lecteur
            self._fading = True
            self._fade_timer.start()
        self._update()

    def _end_fade(self):
        self._fading = False
        if not self.on:
            self._states.clear()
        live_tap.route(self.m.player)

    def set_gain(self, i, db):
        self.gains[i] = float(max(-RANGE_DB, min(RANGE_DB, db)))
        self.preset = CUSTOM
        self._update()

    def set_preset(self, name):
        self.gains = [float(g) for g in PRESETS[name]]
        self.preset = name
        self._update()

    def _update(self):
        self._sos = dsp.eq_sos_full(self.gains, SR)
        # préampli automatique : la moitié du plus fort boost (au plus -4 dB), le garde-fou fait le reste
        peak = float(dsp.eq_response(self.gains, np.geomspace(20, 20000, 400)).max())
        self._pre = 10 ** (-min(4.0, max(0.0, peak) / 2) / 20)
        live_tap.route(self.m.player)
        self._save_timer.start()
        self.changed.emit()

    def _save(self):
        self.m.settings["eq"] = {"on": self.on, "gains": self.gains, "preset": self.preset}
        self.m.settings.save()

    # ------------------------------------------------------------------ son
    def process(self, shadow, x):
        st = self._states.get(id(shadow))
        now = time.monotonic()
        if st is None or now - st.last > 0.5:      # nouvelle sortie, ou reprise après une pause : état neuf
            if not self.on:
                return x
            st = self._states[id(shadow)] = _Chain(self._sos, self._pre)
            st.mix = 0.0 if now - self._on_since < 1.0 else 1.0   # fondu seulement si on vient de l'activer
        st.last = now
        return st.run(x, self._sos, self._pre, 1.0 if self.on else 0.0)

    def shutdown(self):
        self._fading = False
        live_tap.remove_effect(self)
        live_tap.route()
        if self._save_timer.isActive():
            self._save()


class BoostGuard:
    """Garde-fou du boost : sort x + g·d (d = ce que l'égaliseur ajoute), avec g ≤ 1 juste assez petit pour que le
    son reste sous le plafond. Le recul commence un peu AVANT la crête (anticipation) et revient en douceur : on
    entend un boost un peu moins fort sur les coups les plus forts, jamais le son entier écrasé ni grésillant.
    Retard introduit : 2 × LOOK échantillons."""
    LOOK = 64

    def __init__(self, ceiling=0.97, release_ms=250):
        L = self.LOOK
        self.c = ceiling
        self.a = math.exp(-1 / (SR * release_ms / 1000))
        self.r_hist = np.zeros(3 * L)
        self.x_hist = np.zeros((2 * L, 2), np.float32)
        self.d_hist = np.zeros((2 * L, 2), np.float32)
        self.zi = np.zeros(1)
        self.cut = 0                    # nombre de blocs où le boost a dû reculer (mesure)

    def process(self, x, d):
        L, n = self.LOOK, len(x)
        y = x + d
        with np.errstate(divide="ignore", invalid="ignore"):
            g = (np.sign(y) * self.c - x) / d          # g tel que |x + g·d| = plafond
        g = np.where(np.abs(y) > self.c, np.clip(np.nan_to_num(g, nan=0.0), 0.0, 1.0), 1.0).min(axis=1)
        R = np.concatenate([self.r_hist, 1.0 - g])     # recul nécessaire (0 = boost entier)
        rmax = maximum_filter1d(R, size=2 * L + 1, origin=-L)[: len(R) - 2 * L]
        c = np.concatenate([[0.0], np.cumsum(rmax)])
        need = (c[L + 1: L + 1 + n] - c[1: 1 + n]) / L
        rel, self.zi = signal.lfilter([1 - self.a], [1, -self.a], need, zi=self.zi)
        r = np.maximum(need, rel)
        X = np.concatenate([self.x_hist, x])
        D = np.concatenate([self.d_hist, d])
        out = X[:n] + D[:n] * (1.0 - r)[:, None]
        self.r_hist, self.x_hist, self.d_hist = R[-3 * L:], X[-2 * L:], D[-2 * L:]
        if r.max() > 0.1:
            self.cut += 1
        return out.astype(np.float32)


class _Chain:
    """Le traitement d'UNE sortie en direct : filtres (avec fondu quand le réglage change), préampli, garde-fou,
    limiteur, et fondu marche / arrêt."""

    def __init__(self, sos, pre):
        self.sos = sos
        self.pre = pre
        self.zi = np.zeros((len(dsp.EQ_BANDS), 2, 2))
        self.guard = BoostGuard()
        self.limiter = Limiter()
        self.mix = 1.0
        self.last = time.monotonic()

    def run(self, x, sos, pre, goal):
        n = len(x)
        if sos is not self.sos:                        # nouveau réglage : on passe de l'ancien au nouveau en douceur
            y_old, _z = signal.sosfilt(self.sos, x, axis=0, zi=self.zi)
            y, self.zi = signal.sosfilt(sos, x, axis=0, zi=self.zi.copy())
            r = np.linspace(0, 1, n)[:, None]
            y = y_old * (1 - r) + y * r
            self.sos = sos
        else:
            y, self.zi = signal.sosfilt(sos, x, axis=0, zi=self.zi)
        g = np.linspace(self.pre, pre, n)[:, None] if pre != self.pre else pre
        self.pre = pre
        # marche / arrêt en fondu : d = ce que l'égaliseur ajoute, dosé de 0 (son d'origine) à 1
        if goal != self.mix or self.mix != 1.0:
            step = n / (FADE_S * SR)
            new = min(1.0, self.mix + step) if goal > self.mix else max(0.0, self.mix - step)
            m = np.linspace(self.mix, new, n)[:, None]
            self.mix = new
        else:
            m = 1.0
        # base = le son d'origine passé par le préampli (il a de la marge) ; d = ce que l'égaliseur ajoute.
        # m (fondu marche / arrêt) dose les deux : m = 0 → son d'origine intact, m = 1 → égaliseur entier
        base = x * (1 + m * (g - 1))
        d = (y - x) * (g * m)
        out = self.guard.process(base.astype(np.float32), d.astype(np.float32))
        return self.limiter.process(out)


# =========================================================================== interface
class Fader(QWidget):
    """Fader vertical façon console : remplissage depuis 0 dB, valeur au-dessus, fréquence en dessous.
    Glisser pour régler, double-clic = 0 dB. La molette ne fait rien (pas de réglage par erreur)."""
    changed = Signal(float)
    TOP, BOTTOM = 26, 34

    def __init__(self, freq, name, colors):
        super().__init__()
        self.freq, self.colors = freq, colors
        self.value = 0.0
        self.setFixedSize(48, 200)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{name} ({_hz(freq)})")

    def set_value(self, v):
        self.value = float(v)
        self.update()

    def _y(self, v):
        top, bottom = self.TOP + 8, self.height() - self.BOTTOM - 8
        return bottom - (v + RANGE_DB) / (2 * RANGE_DB) * (bottom - top)

    def _from_y(self, y):
        top, bottom = self.TOP + 8, self.height() - self.BOTTOM - 8
        v = (bottom - y) / (bottom - top) * 2 * RANGE_DB - RANGE_DB
        return round(max(-RANGE_DB, min(RANGE_DB, v)) * 2) / 2   # pas de 0,5 dB

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag(e.position().y())

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._drag(e.position().y())

    def mouseDoubleClickEvent(self, e):
        self._set(0.0)

    def wheelEvent(self, e):
        e.ignore()

    def _drag(self, y):
        self._set(self._from_y(y))

    def _set(self, v):
        if v != self.value:
            self.value = v
            self.update()
            self.changed.emit(v)

    def paintEvent(self, e):
        c = self.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx = self.width() / 2
        top, bottom = self._y(RANGE_DB), self._y(-RANGE_DB)
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor(c["text"], 0.14))
        p.drawRoundedRect(QRectF(cx - 2, top, 4, bottom - top), 2, 2)
        zero, knob = self._y(0), self._y(self.value)
        p.setBrush(qcolor(c["text"], 0.35))
        p.drawRect(QRectF(cx - 7, zero - 0.5, 14, 1))
        p.setBrush(QColor(c["accent"]))
        p.drawRoundedRect(QRectF(cx - 2, min(zero, knob), 4, abs(knob - zero)), 2, 2)
        p.setBrush(QColor("#ffffff"))
        p.setPen(qcolor("#000000", 0.25))
        p.drawEllipse(QPointF(cx, knob), 7, 7)
        f = p.font()
        f.setPointSizeF(max(7.0, f.pointSizeF() - 1))
        p.setFont(f)
        p.setPen(QColor(c["text"] if abs(self.value) >= 0.05 else c["subtext"]))
        text = f"{self.value:+.1f}" if abs(self.value) >= 0.05 else "0"
        p.drawText(QRectF(0, 0, self.width(), self.TOP), Qt.AlignCenter, text)
        p.setPen(QColor(c["subtext"]))
        label = f"{self.freq}" if self.freq < 1000 else f"{self.freq / 1000:g}k"
        p.drawText(QRectF(0, self.height() - self.BOTTOM, self.width(), self.BOTTOM), Qt.AlignCenter, label)
        p.end()


class PopupPanel(QFrame):
    """Panneau flottant au-dessus d'un bouton du lecteur (égaliseur, mode scène) : titre + case « Activé ».
    Se ferme en cliquant ailleurs (ou Échap)."""

    def __init__(self, main, title, on, on_toggled):
        super().__init__(main, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.m = main
        c = main.settings.colors
        self.colors = c
        self.setStyleSheet(f"QLabel{{background:transparent;color:{c['text']}}}"
                           f"QLabel#eqtitle{{font-size:14pt;font-weight:700}}"
                           f"QLabel#eqnote{{color:{c['subtext']};font-size:8pt}}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 14)
        lay.setSpacing(10)
        head = QHBoxLayout()
        label = QLabel(title)
        label.setObjectName("eqtitle")
        head.addWidget(label)
        head.addStretch()
        self.switch = QCheckBox("Activé")
        self.switch.setCursor(Qt.PointingHandCursor)
        self.switch.setChecked(on)
        self.switch.toggled.connect(on_toggled)
        head.addWidget(self.switch)
        lay.addLayout(head)
        self.lay = lay

    def show_above(self, button):
        """Au-dessus du bouton, aligné sur son bord droit, sans sortir de l'écran."""
        self.adjustSize()
        anchor = button.mapToGlobal(QPoint(button.width(), -8))
        screen = (QGuiApplication.screenAt(anchor) or QGuiApplication.primaryScreen()).availableGeometry()
        x = max(screen.left() + 8, min(anchor.x() - self.width() + 40, screen.right() - self.width() - 8))
        y = max(screen.top() + 8, anchor.y() - self.height())
        self.move(x, y)
        self.show()

    def paintEvent(self, e):
        c = self.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
        p.fillPath(path, QColor(c["panel"]))
        p.fillPath(path, qcolor(c["text"], 0.03))
        p.setPen(qcolor(c["text"], 0.10))
        p.drawPath(path)
        p.end()


class EqPopup(PopupPanel):
    def __init__(self, main):
        super().__init__(main, "Égaliseur", main.eq.on, main.eq.set_on)
        self.eq = main.eq
        c = self.colors
        lay = self.lay

        row = QHBoxLayout()
        row.setSpacing(8)
        self.preset = QComboBox()
        self.preset.addItems(list(PRESETS) + [CUSTOM])
        self.preset.setCurrentText(self.eq.preset)
        self.preset.textActivated.connect(self._preset)
        row.addWidget(self.preset, 1)
        reset = QPushButton("Remettre à zéro")
        reset.setObjectName("ghost")
        reset.setCursor(Qt.PointingHandCursor)
        reset.clicked.connect(lambda: self._preset("Neutre"))
        row.addWidget(reset)
        lay.addLayout(row)

        faders = QHBoxLayout()
        faders.setSpacing(4)
        self.faders = []
        for i, (f, name, *_r) in enumerate(dsp.EQ_BANDS):
            fd = Fader(f, name, c)
            fd.set_value(self.eq.gains[i])
            fd.changed.connect(lambda v, i=i: self._gain(i, v))
            self.faders.append(fd)
            faders.addWidget(fd)
        lay.addLayout(faders)
        note = QLabel("En direct sur tout ce que tu écoutes, sans créer de fichier.\nDouble-clic sur un curseur = 0 dB.")
        note.setObjectName("eqnote")
        note.setWordWrap(True)
        lay.addWidget(note)

    def _gain(self, i, v):
        self.eq.set_gain(i, v)
        self.preset.setCurrentText(CUSTOM)
        if not self.eq.on:
            self.switch.setChecked(True)   # toucher un curseur active l'égaliseur

    def _preset(self, name):
        if name not in PRESETS:
            return
        self.eq.set_preset(name)
        self.preset.setCurrentText(name)
        for fd, g in zip(self.faders, self.eq.gains):
            fd.set_value(g)
        if not self.eq.on and name != "Neutre":
            self.switch.setChecked(True)


class EqButton(QPushButton):
    """Bouton de la barre de lecture (à côté du micro des paroles) ; en couleur quand l'égaliseur agit."""

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.setObjectName("icon")
        self.setCursor(Qt.PointingHandCursor)
        self.setIconSize(QSize(20, 20))
        self.clicked.connect(lambda: EqPopup(main).show_above(self))
        main.eq.changed.connect(self.sync)
        self.sync()

    def sync(self):
        c = self.m.settings.colors
        on = self.m.eq.on
        self.setIcon(gfx.icon("eq", c["accent"] if on else c["subtext"]))
        self.setToolTip("Égaliseur (activé)" if on else "Égaliseur")
