"""MODE SCÈNE, intégré au lecteur : écoute tes sons comme en concert, depuis la place que tu choisis dans la salle
(bouton à côté de l'égaliseur). Appliqué en direct, sans créer de fichier. Remplace « Spatialisation 3D / Concert ».

Ce n'est pas une simple réverbe : la sono gauche et la sono droite de la scène sont deux sources placées dans le
lieu. Selon ta place, chacune t'arrive avec son retard, son volume et ses aigus atténués par la distance, et chaque
oreille l'entend un peu différemment (écart de temps et ombre de la tête : fait pour le casque). Le lieu répond
ensuite (réverbe calculée pour sa taille) et, dans les grands lieux, l'écho des tribunes revient.
Plus tu t'éloignes de la scène, plus la salle s'entend par rapport à la sono — comme en vrai."""
import math
import time
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QWidget
from scipy import signal

from . import graphics as gfx
from . import live_tap
from .i18n import tr
from .live_eq import PopupPanel
from .studio_dsp import biquad
from .studio_live import Limiter
from .themes import qcolor

SR = live_tap.SR      # 48 kHz : la fréquence de la chaîne en direct
C = 343.0            # vitesse du son (m/s)
HEAD = 0.0875        # rayon de la tête (m)
BLOCK = 1024         # traitement par blocs fixes : 23 ms de latence, rien de plus
RING = 1 << 16       # lignes à retard : 1,48 s (écho des tribunes compris)
STEREO = 0.7         # une sono de concert est presque mono : on garde 70 % de la stéréo du morceau
FADE_S = 0.15        # fondu à l'activation / la désactivation
DEFAULT_POS = (0.0, 0.3)
GAIN = 0.8           # volume de sortie (réglé pour sonner aussi fort que l'original, basses de la sono comprises)


@dataclass(frozen=True)
class Venue:
    w: float      # largeur de la fosse (m)
    d: float      # profondeur de la fosse (m)
    pa: float     # position des sonos gauche / droite (m de chaque côté du centre)
    front: float  # distance du premier rang à la scène (m)
    rt: float     # durée de la réverbe (s, jusqu'à -60 dB)
    damp: float   # coupure des aigus de la salle (Hz)
    rc: float     # distance critique : au-delà, la salle s'entend plus que la sono (m)
    pre: float    # retard des premières réflexions vu du premier rang (ms)
    er: float     # part des premières réflexions (murs proches) dans la réverbe
    echo: float   # écho des tribunes / du fond (0 = aucun)
    bass: float   # basses de la sono (dB)
    outdoor: bool = False


VENUES = {
    "Petite salle / bar":    Venue(10, 14, 3.0, 1.5, 0.8, 6500, 3.0, 5, 0.35, 0.00, 3.0),
    "Club":                  Venue(16, 22, 5.0, 2.0, 1.1, 7000, 6.0, 8, 0.30, 0.00, 6.0),
    "Salle de concert":      Venue(26, 36, 8.0, 2.5, 1.9, 6000, 9.0, 16, 0.25, 0.10, 4.0),
    "Arena":                 Venue(50, 70, 13.0, 3.0, 2.7, 4800, 15.0, 28, 0.18, 0.16, 5.0),
    "Stade":                 Venue(90, 130, 18.0, 4.0, 3.6, 3800, 25.0, 45, 0.15, 0.30, 5.0),
    "Festival en plein air": Venue(70, 110, 16.0, 4.0, 0.9, 5000, 40.0, 12, 0.40, 0.14, 6.0, True),
}
DEFAULT_VENUE = "Salle de concert"
# lieux de l'ancien effet « Spatialisation 3D / Concert » → lieux du mode scène
_OLD_PLACES = {"Salle de concert": "Salle de concert", "Stade": "Stade", "Club": "Club",
               "Petite salle / bar": "Petite salle / bar", "Cathédrale": "Arena",
               "Casque 3D (sans salle)": "Petite salle / bar"}


# =========================================================================== géométrie
@dataclass(frozen=True)
class Paths:
    """Ce que ta place donne pour un bloc : retards en échantillons, gains déjà normalisés."""
    taps: tuple   # par (sono, oreille) : (retard, gain plein, gain « air », gain « ombre de la tête »)
    rev: tuple    # (retard, gain) à l'entrée de la réverbe
    echo: tuple   # (retard oreille gauche, retard oreille droite, gain)


def spot(v, u, depth):
    """Ta place en mètres : (x, y), x < 0 à gauche, y = distance à la scène."""
    return u * v.w / 2, v.front + depth * (v.d - v.front)


def paths(v, u, depth):
    x, y = spot(v, u, depth)
    raw = []
    dists = []
    for xs in (-v.pa, v.pa):
        r = math.hypot(x - xs, y)
        dists.append(r)
        th = max(-1.0, min(1.0, math.atan2(xs - x, y)))      # > 0 : la sono est à ta droite (±57° au plus)
        itd = HEAD / C * (abs(th) + math.sin(abs(th)))         # écart de temps entre les oreilles (Woodworth)
        shade = min(1.0, abs(math.sin(th)) * 1.6)              # ombre de la tête sur l'oreille opposée
        air = min(0.9, r / 60)                                 # aigus absorbés par l'air
        for ear in (0, 1):                                     # 0 : oreille gauche
            near = abs(th) < 1e-3 or (th > 0) == (ear == 1)
            k = 1.0 if near else 1 - 0.25 * shade
            sh = 0.0 if near else 0.8 * shade
            g = k / r
            raw.append([r / C + (0 if near else itd), g * (1 - sh) * (1 - air), g * (1 - sh) * air, g * sh])
    t0 = min(p[0] for p in raw)
    r_min = min(dists)
    gw = 1 / v.rc
    pre = v.pre * (1 - 0.75 * depth) / 1000
    ge, te = 0.0, 0.0
    if v.echo > 0:
        back = v.d + 6                                         # tribunes / fond, derrière la fosse
        te = min(1.1, max(0.05, (2 * back - y - r_min) / C))   # aller jusqu'au fond et retour
        ge = v.echo / max(r_min, v.rc)
    # même volume quelle que soit la place (la salle remplace la sono quand on recule) : à chaque oreille, les deux
    # sonos s'additionnent en phase dans le grave
    e_direct = sum(sum(sum(raw[2 * s + ear][1:]) for s in (0, 1)) ** 2 for ear in (0, 1)) / 2
    norm = GAIN / math.sqrt(e_direct + gw ** 2 + ge ** 2) * 10 ** (-1.5 * depth / 20)   # un peu moins fort au fond
    lim = RING - BLOCK - 2
    taps = tuple((min(lim, int(round((p[0] - t0) * SR))), p[1] * norm, p[2] * norm, p[3] * norm) for p in raw)
    rev = (min(lim, int(pre * SR)), gw * norm)
    echo = (min(lim, int(te * SR)), min(lim, int((te + 0.013) * SR)), ge * norm)
    return Paths(taps, rev, echo)


def describe(v, u, depth):
    x, y = spot(v, u, depth)
    if abs(x) < max(1.0, v.w * 0.08):
        side = "au centre"
    else:
        side = ("un peu à " if abs(x) < v.w * 0.25 else "à ") + ("gauche" if x < 0 else "droite")
    if depth < 0.04:
        return f"Au premier rang, {side}"
    return f"À {round(y)} m de la scène, {side}"


# =========================================================================== réverbe du lieu
def make_ir(v, seed=7):
    """Réponse du lieu (stéréo, gauche et droite décorrélées) : premières réflexions puis queue diffuse dont les
    aigus s'éteignent plus vite que les graves."""
    n = int(SR * min(4.5, v.rt * 1.15))
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    bands = [(signal.butter(2, 500, fs=SR, output="sos"), 1.25),
             (signal.butter(2, [500, 4000], "bandpass", fs=SR, output="sos"), 1.0),
             (signal.butter(2, 4000, "high", fs=SR, output="sos"), 0.5)]
    damp = signal.butter(2, v.damp, fs=SR, output="sos")
    # pas de réverbe dans l'extrême grave : la basse reste nette et au centre (comme la sono la donne)
    low_cut = signal.butter(2, 160, "high", fs=SR, output="sos")
    span = min(0.16, 0.012 + v.w / C * 0.6)        # premières réflexions plus étalées dans un grand lieu
    ir = np.zeros((n, 2), np.float32)
    for ch in range(2):
        noise = rng.normal(0, 1, n)
        late = sum(signal.sosfilt(sos, noise) * np.exp(-6.9 * t / (v.rt * k)) for sos, k in bands)
        late *= np.clip(t / span, 0, 1) ** 1.5      # la queue se construit après les premières réflexions
        early = np.zeros(n)
        for _ in range(24):
            ti = rng.uniform(0.003, span)
            early[int(ti * SR)] += rng.uniform(0.4, 1.0) * (1.15 - ti / span * 0.7) * rng.choice((-1, 1))
        if v.outdoor:                                # en plein air : le sol et la scène, presque rien d'autre
            early[int(0.006 * SR)] += 1.2
        late /= np.sqrt(np.sum(late ** 2)) + 1e-12
        early /= np.sqrt(np.sum(early ** 2)) + 1e-12
        x = signal.sosfilt(low_cut, signal.sosfilt(damp, np.sqrt(1 - v.er) * late + np.sqrt(v.er) * early))
        ir[:, ch] = x / (np.sqrt(np.sum(x ** 2)) + 1e-12)
    return ir


def ir_spectra(ir):
    """Spectres des morceaux de la réponse (convolution par partitions uniformes, recouvrement-sauvegarde)."""
    parts = -(-len(ir) // BLOCK)
    pad = np.zeros((parts * BLOCK, 2), np.float32)
    pad[:len(ir)] = ir
    frames = np.concatenate([pad.reshape(parts, BLOCK, 2), np.zeros((parts, BLOCK, 2), np.float32)], axis=1)
    return np.fft.rfft(frames, axis=1).astype(np.complex64)


class Convolver:
    """Convolution longue en flux, par blocs fixes, sans latence en plus du bloc."""

    def __init__(self, spec):
        self.spec = spec
        self.fdl = np.zeros_like(spec)       # spectres des derniers blocs d'entrée (file circulaire)
        self.k = 0
        self.prev = np.zeros((BLOCK, 2), np.float32)

    def process(self, x):
        parts = len(self.spec)
        self.k = (self.k + 1) % parts
        self.fdl[self.k] = np.fft.rfft(np.concatenate([self.prev, x]), axis=0)
        self.prev = x
        k, h = self.k, self.spec
        y = np.einsum("pfc,pfc->fc", self.fdl[k::-1], h[:k + 1])   # morceau p de la réponse × bloc d'il y a p blocs
        if k + 1 < parts:
            y += np.einsum("pfc,pfc->fc", self.fdl[:k:-1], h[k + 1:])
        return np.fft.irfft(y, axis=0)[BLOCK:].astype(np.float32)


# =========================================================================== moteur (une sortie en direct)
class Ring:
    """Ligne à retard circulaire (mono)."""

    def __init__(self):
        self.buf = np.zeros(RING, np.float32)
        self.w = 0
        self.idx = np.arange(BLOCK)

    def write(self, x):
        self.buf[(self.w + self.idx) & (RING - 1)] = x
        self.w += BLOCK

    def read(self, delay):
        """Le dernier bloc, retardé de `delay` échantillons."""
        return self.buf[(self.w - BLOCK - delay + self.idx) & (RING - 1)]


class Engine:
    def __init__(self, stage):
        self.stage = stage
        self.fin = np.zeros((0, 2), np.float32)
        self.fout = np.zeros((BLOCK, 2), np.float32)
        self.full = [Ring(), Ring()]      # sono gauche / droite
        self.air = [Ring(), Ring()]       # … aigus atténués (distance)
        self.shade = [Ring(), Ring()]     # … très atténués (ombre de la tête)
        self.f_air = signal.butter(1, 3500, fs=SR, output="sos")
        self.f_shade = signal.butter(1, 700, fs=SR, output="sos")
        self.z_air = np.zeros((1, 2, 2))
        self.z_shade = np.zeros((1, 2, 2))
        self.z_pa = np.zeros((2, 2, 2))
        self.pa = stage.pa_sos
        self.conv = Convolver(stage.spec)
        self.old = None                    # [convolution du lieu précédent, blocs restants] : elle finit de sonner
        self.cur = stage.paths
        self.mix = 0.0
        self.limiter = Limiter()
        self.last = time.monotonic()

    def run(self, x):
        """Blocs de taille quelconque → blocs fixes (file d'entrée / de sortie, un bloc de retard)."""
        self.fin = np.concatenate([self.fin, x]) if len(self.fin) else x
        outs = [self.fout]
        while len(self.fin) >= BLOCK:
            blk, self.fin = self.fin[:BLOCK], self.fin[BLOCK:]
            outs.append(self._block(blk))
        buf = np.concatenate(outs)
        self.fout = buf[len(x):]
        return buf[:len(x)]

    def _taps(self, p):
        out = np.zeros((BLOCK, 2), np.float32)
        for s in (0, 1):
            for ear in (0, 1):
                d, g_full, g_air, g_shade = p.taps[2 * s + ear]
                y = g_full * self.full[s].read(d) + g_air * self.air[s].read(d)
                if g_shade:
                    y = y + g_shade * self.shade[s].read(d)
                out[:, ear] += y
        dr, gw = p.rev
        a, b = self.full[0].read(dr), self.full[1].read(dr)
        rin = np.stack([0.6 * a + 0.4 * b, 0.4 * a + 0.6 * b], axis=1) * gw
        dl, dd, ge = p.echo
        if ge:
            out[:, 0] += ge * 0.5 * (self.air[0].read(dl) + self.shade[1].read(dl))
            out[:, 1] += ge * 0.5 * (self.air[1].read(dd) + self.shade[0].read(dd))
        return out, rin

    def _block(self, x):
        st = self.stage
        if self.pa is not st.pa_sos:       # autre lieu : autres basses de sono
            self.pa = st.pa_sos
        m = (x[:, 0] + x[:, 1]) * 0.5
        sd = (x[:, 0] - x[:, 1]) * (0.5 * STEREO)
        src, self.z_pa = signal.sosfilt(self.pa, np.stack([m + sd, m - sd], axis=1), axis=0, zi=self.z_pa)
        a, self.z_air = signal.sosfilt(self.f_air, src, axis=0, zi=self.z_air)
        sh, self.z_shade = signal.sosfilt(self.f_shade, src, axis=0, zi=self.z_shade)
        for s in (0, 1):
            self.full[s].write(src[:, s])
            self.air[s].write(a[:, s])
            self.shade[s].write(sh[:, s])
        target = st.paths
        out, rin = self._taps(self.cur)
        if target is not self.cur:          # changement de place : fondu sur un bloc, sans clic
            out2, rin2 = self._taps(target)
            r = np.linspace(0, 1, BLOCK, dtype=np.float32)[:, None]
            out, rin = out * (1 - r) + out2 * r, rin * (1 - r) + rin2 * r
            self.cur = target
        if self.conv.spec is not st.spec:   # changement de lieu : l'ancien finit de résonner
            self.old = [self.conv, len(self.conv.spec) + 1]
            self.conv = Convolver(st.spec)
            r = np.linspace(0, 1, BLOCK, dtype=np.float32)[:, None]
            rev = self.conv.process(rin * r) + self.old[0].process(rin * (1 - r))
            self.old[1] -= 1
        else:
            rev = self.conv.process(rin)
            if self.old is not None:
                rev += self.old[0].process(np.zeros_like(rin))
                self.old[1] -= 1
                if self.old[1] <= 0:
                    self.old = None
        wet = self.limiter.process((out + rev).astype(np.float32))
        goal = 1.0 if st.on else 0.0
        if self.mix == goal == 1.0:
            return wet
        step = BLOCK / (FADE_S * SR)
        new = min(1.0, self.mix + step) if goal > self.mix else max(0.0, self.mix - step)
        r = np.linspace(self.mix, new, BLOCK, dtype=np.float32)[:, None]
        self.mix = new
        return wet * r + x * (1 - r)


class LiveStage(QObject):
    """État du mode scène (un seul pour toute l'appli : main.stage) et traitement de chaque sortie en direct."""
    changed = Signal()

    def __init__(self, main):
        super().__init__(main)
        self.m = main
        s = main.settings
        old = s.data.get("plugin_params", {}).pop("concert_3d", None)
        if old:   # ancien effet « Spatialisation 3D / Concert » : on reprend son lieu, sa distance et son état
            s["stage"] = {"on": bool(old.get("enabled")),
                          "venue": _OLD_PLACES.get(old.get("place"), DEFAULT_VENUE),
                          "pos": [0.0, max(0.0, min(1.0, float(old.get("dist", 30)) / 100))]}
            s.save()
        st = s["stage"]
        self.on = bool(st.get("on"))
        self.venue = st.get("venue") if st.get("venue") in VENUES else DEFAULT_VENUE
        pos = st.get("pos") or DEFAULT_POS
        self.pos = (max(-1.0, min(1.0, float(pos[0]))), max(0.0, min(1.0, float(pos[1]))))
        self._specs = {}
        self._engines = {}
        self._fading = False
        self._on_since = 0.0
        self._apply_venue()
        self._save_timer = QTimer(self, singleShot=True, interval=400, timeout=self._save)
        self._fade_timer = QTimer(self, singleShot=True, interval=int(FADE_S * 1000) + 250, timeout=self._end_fade)
        live_tap.add_effect(self, 0)   # avant l'égaliseur : la salle, puis ton réglage de son
        live_tap.route(main.player)

    # ------------------------------------------------------------------ réglages
    def active(self):
        return self.on or self._fading

    def set_on(self, on):
        on = bool(on)
        if on == self.on:
            return
        self.on = on
        if on:
            self._on_since = time.monotonic()
        else:        # on laisse le temps au fondu avant de rendre le son au lecteur
            self._fading = True
            self._fade_timer.start()
        live_tap.route(self.m.player)
        self._changed()

    def set_venue(self, name):
        if name in VENUES and name != self.venue:
            self.venue = name
            self._apply_venue()
            self._changed()

    def set_pos(self, u, depth):
        self.pos = (max(-1.0, min(1.0, u)), max(0.0, min(1.0, depth)))
        self.paths = paths(VENUES[self.venue], *self.pos)
        self._changed()

    def _apply_venue(self):
        v = VENUES[self.venue]
        if self.venue not in self._specs:
            self._specs[self.venue] = ir_spectra(make_ir(v))
        self.spec = self._specs[self.venue]
        self.pa_sos = np.array([biquad("lowshelf", 90, v.bass, 0.7, SR), biquad("peak", 3000, -1.5, 0.9, SR)])
        self.paths = paths(v, *self.pos)

    def _end_fade(self):
        self._fading = False
        if not self.on:
            self._engines.clear()
        live_tap.route(self.m.player)

    def _changed(self):
        self._save_timer.start()
        self.changed.emit()

    def _save(self):
        self.m.settings["stage"] = {"on": self.on, "venue": self.venue, "pos": [round(self.pos[0], 3),
                                                                              round(self.pos[1], 3)]}
        self.m.settings.save()

    def describe(self):
        return describe(VENUES[self.venue], *self.pos)

    # ------------------------------------------------------------------ son
    def process(self, shadow, x):
        eng = self._engines.get(id(shadow))
        now = time.monotonic()
        if eng is None or now - eng.last > 0.5:   # nouvelle sortie, ou reprise après une pause : état neuf
            if not self.on:
                return x
            eng = self._engines[id(shadow)] = Engine(self)
            eng.mix = 0.0 if now - self._on_since < 1.0 else 1.0   # fondu seulement si on vient de l'activer
        eng.last = now
        return eng.run(x)

    def shutdown(self):
        live_tap.remove_effect(self)
        live_tap.route()
        if self._save_timer.isActive():
            self._save()


# =========================================================================== interface
class StageMap(QWidget):
    """Plan du lieu vu de dessus : la scène, ses deux sonos, le public ; le point = ta place.
    Clic ou glisser pour changer de place, double-clic = place par défaut. La molette ne fait rien."""
    moved = Signal(float, float)

    def __init__(self, stage, colors):
        super().__init__()
        self.stage, self.colors = stage, colors
        self.setFixedSize(340, 230)
        self.setCursor(Qt.PointingHandCursor)

    # zones du plan
    def _floor(self):
        return QRectF(self.rect()).adjusted(1, 1, -1, -1)

    def _half(self):
        return self._floor().width() / 2 - 18

    def _rows(self):
        f = self._floor()
        return f.top() + 56, f.bottom() - 16    # premier rang, fond

    def _to_px(self, u, depth):
        f = self._floor()
        top, bottom = self._rows()
        return QPointF(f.center().x() + u * self._half(), top + depth * (bottom - top))

    def _from_px(self, pt):
        f = self._floor()
        top, bottom = self._rows()
        u = (pt.x() - f.center().x()) / self._half()
        depth = (pt.y() - top) / (bottom - top)
        return max(-1.0, min(1.0, u)), max(0.0, min(1.0, depth))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.moved.emit(*self._from_px(e.position()))

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self.moved.emit(*self._from_px(e.position()))

    def mouseDoubleClickEvent(self, e):
        self.moved.emit(*DEFAULT_POS)

    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, e):
        c = self.colors
        v = VENUES[self.stage.venue]
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f = self._floor()
        p.setPen(Qt.NoPen if v.outdoor else QPen(qcolor(c["text"], 0.10), 1))
        p.setBrush(qcolor(c["text"], 0.045))
        p.drawRoundedRect(f, 12, 12)
        # la scène et ses deux sonos (écartées selon le lieu)
        pa = v.pa / (v.w / 2) * self._half()
        cx = f.center().x()
        stage = QRectF(cx - pa - 16, f.top() + 10, 2 * pa + 32, 30)
        p.setBrush(qcolor(c["text"], 0.10))
        p.drawRoundedRect(stage, 8, 8)
        font = p.font()
        font.setPointSizeF(max(7.0, font.pointSizeF() - 1))
        p.setFont(font)
        p.setPen(QColor(c["subtext"]))
        label = QFontMetrics(font).elidedText(tr("Scène"), Qt.ElideRight, int(stage.width() - 40))
        p.drawText(stage, Qt.AlignCenter, label)
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor(c["text"], 0.45))
        speakers = [QPointF(cx - pa, stage.bottom() - 2), QPointF(cx + pa, stage.bottom() - 2)]
        for sp in speakers:
            p.drawRoundedRect(QRectF(sp.x() - 5, stage.top() + 4, 10, stage.height() - 6), 2.5, 2.5)
        # le public
        me = self._to_px(*self.stage.pos)
        top, bottom = self._rows()
        p.setBrush(qcolor(c["text"], 0.11))
        y = top
        row = 0
        while y <= bottom + 0.5:
            x = f.left() + 18 + (6.5 if row % 2 else 0)
            while x <= f.right() - 18:
                if (x - me.x()) ** 2 + (y - me.y()) ** 2 > 18 ** 2:
                    p.drawEllipse(QPointF(x, y), 1.7, 1.7)
                x += 13
            y += 12
            row += 1
        # le son des deux sonos jusqu'à toi
        accent = QColor(c["accent"])
        p.setPen(QPen(qcolor(c["accent"], 0.45 if self.stage.on else 0.22), 1.2))
        for sp in speakers:
            p.drawLine(sp, me)
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor(c["accent"], 0.20 if self.stage.on else 0.10))
        p.drawEllipse(me, 13, 13)
        p.setBrush(accent if self.stage.on else qcolor(c["text"], 0.55))
        p.setPen(QPen(QColor("#ffffff"), 1.5))
        p.drawEllipse(me, 6, 6)
        p.end()


class StagePopup(PopupPanel):
    def __init__(self, main):
        super().__init__(main, "Mode scène", main.stage.on, self._toggle)
        self.stage = main.stage
        st = self.stage
        lay = self.lay
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("Lieu"))
        self.venue = QComboBox()
        self.venue.addItems(list(VENUES))
        self.venue.setCurrentText(st.venue)
        self.venue.textActivated.connect(self._venue)
        row.addWidget(self.venue, 1)
        lay.addLayout(row)
        self.map = StageMap(st, self.colors)
        self.map.moved.connect(self._moved)
        lay.addWidget(self.map, 0, Qt.AlignHCenter)
        self.where = QLabel(st.describe())
        self.where.setWordWrap(True)
        lay.addWidget(self.where)
        note = QLabel("Clique ou glisse le point pour choisir ta place. Plus tu recules, plus la salle "
                      "s'entend. Fait pour le casque.")
        note.setObjectName("eqnote")
        note.setWordWrap(True)
        note.setFixedWidth(self.map.width())
        lay.addWidget(note)

    def _toggle(self, on):
        self.stage.set_on(on)
        self.map.update()

    def _activate(self):
        if not self.stage.on:
            self.switch.setChecked(True)   # choisir une place ou un lieu active le mode scène

    def _venue(self, name):
        self.stage.set_venue(name)
        self._refresh()
        self._activate()

    def _moved(self, u, depth):
        self.stage.set_pos(u, depth)
        self._refresh()
        self._activate()

    def _refresh(self):
        self.where.setText(self.stage.describe())
        self.map.update()


class StageButton(QPushButton):
    """Bouton de la barre de lecture (à gauche de l'égaliseur) ; en couleur quand le mode scène est activé."""

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.setObjectName("icon")
        self.setCursor(Qt.PointingHandCursor)
        self.setIconSize(QSize(20, 20))
        self.clicked.connect(lambda: StagePopup(main).show_above(self))
        main.stage.changed.connect(self.sync)
        self.sync()

    def sync(self):
        c = self.m.settings.colors
        on = self.m.stage.on
        self.setIcon(gfx.icon("stage", c["accent"] if on else c["subtext"]))
        self.setToolTip("Mode scène (activé)" if on else "Mode scène")
