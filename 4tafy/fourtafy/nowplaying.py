"""Son en cours : couleur tirée de la pochette, forme d'onde dans la barre de progression, mini-lecteur.

- cover_tint()  : couleur vive dominante de la pochette, ajustée pour rester lisible sur le thème ;
- TintBar       : la barre du bas, teintée en douceur de cette couleur (fondu de 0,6 s à chaque son) ;
- WaveLoader    : calcule la forme d'onde d'un son en arrière-plan (décodage léger, mono 8 kHz), gardée en cache ;
- WaveSeek      : barre de progression fine, qui se transforme en forme d'onde au survol de la souris ;
- MiniPlayer    : petite fenêtre toujours au premier plan (pochette, titre, boutons, forme d'onde).
"""
import math
import time

import numpy as np
from PySide6.QtCore import (QPointF, QEasingCurve, QObject, QPoint, QRectF, QSize, Qt, QTimer, QUrl,
                            QVariantAnimation, Signal)
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .audio_out import read_pcm
from . import graphics as gfx
from .config import DATA_DIR
from .widgets import ClickSlider, fmt_time

WAVE_DIR = DATA_DIR / "waves"
WAVE_POINTS = 600
WAVE_SR = 8000


# =========================================================================== couleur de la pochette
def cover_tint(track, colors):
    """Couleur vive dominante de la pochette (None si la pochette est grise / absente)."""
    if not track:
        return None
    return pixmap_tint(gfx.track_cover(track, 24, 0), colors)


def pixmap_tint(pixmap, colors, value=None):
    """Couleur vive dominante d'une image (None si elle est grise)."""
    if pixmap is None or pixmap.isNull():
        return None
    img = pixmap.toImage().scaled(24, 24, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    bins = np.zeros(36)
    hues = [[] for _ in range(36)]
    for y in range(img.height()):
        for x in range(img.width()):
            h, s, v, _a = QColor(img.pixel(x, y)).getHsvF()
            if h < 0 or s < 0.28 or v < 0.22:
                continue
            k = min(35, int(h * 36))
            w = s * v
            bins[k] += w
            hues[k].append(h)
    if bins.sum() < 0.6:          # pochette presque grise : on garde la couleur du thème
        return None
    k = int(np.argmax(np.convolve(np.r_[bins[-1], bins, bins[0]], [1, 2, 1], "valid")))
    h = float(np.mean(hues[k])) if hues[k] else k / 36
    dark = QColor(colors["panel"]).lightnessF() < 0.5
    return QColor.fromHsvF(h, 0.62, value if value is not None else (0.92 if dark else 0.62))


class _Tinted:
    """Couleur qui glisse doucement vers la nouvelle (fondu 0,6 s)."""

    def _init_tint(self):
        self.tint = None
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(600)
        self._anim.setEasingCurve(QEasingCurve.InOutQuad)
        self._anim.valueChanged.connect(self._tint_step)

    def set_tint(self, color, animate=True):
        if color is None:
            color = QColor(0, 0, 0, 0)
        if self.tint is None or not animate or not self.isVisible():
            self._anim.stop()
            self.tint = QColor(color)
            self.update()
            return
        self._anim.stop()
        self._anim.setStartValue(QColor(self.tint))
        self._anim.setEndValue(QColor(color))
        self._anim.start()

    def _tint_step(self, c):
        self.tint = QColor(c)
        self.update()


class TintBar(QFrame, _Tinted):
    """Barre du bas : fond du thème + léger dégradé à la couleur de la pochette."""

    def __init__(self):
        super().__init__()
        self._init_tint()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.tint is None or self.tint.alpha() == 0 or getattr(self, "floating", False):
            return                                   # capsule (Liquid Glass) : gris neutre, comme le modèle
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, self.width(), 0)
        for pos, a in ((0, 0.26), (0.45, 0.07), (1, 0.14)):
            c = QColor(self.tint)
            c.setAlphaF(a * self.tint.alphaF())
            g.setColorAt(pos, c)
        # même forme que la barre : coins du bas arrondis comme la fenêtre (sinon le dégradé déborde)
        bg = getattr(self.window(), "bg", None)
        R = float(bg.radius()) if bg is not None else 0.0
        w, h = float(self.width()), float(self.height())
        path = QPainterPath()
        if getattr(self, "floating", False):       # capsule (thème Liquid Glass) : le dégradé reste dedans
            from .glass import CAPSULE_R
            path.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), CAPSULE_R, CAPSULE_R)
        else:
            path.addRoundedRect(QRectF(0, -R - 1, w, h + R + 1), R, R)     # seuls les coins du bas restent visibles
        p.setClipRect(self.rect())
        p.fillPath(path, g)
        p.end()


# =========================================================================== forme d'onde
class WaveLoader(QObject):
    """Forme d'onde d'un son : en cache (disque + mémoire), sinon calculée en arrière-plan."""
    ready = Signal(str, object)     # (id du son, tableau de WAVE_POINTS valeurs entre 0 et 1)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.mem = {}
        self.dec = None
        self.tid = None
        self.chunks = []

    def request(self, track):
        if not track:
            return
        tid = track["id"]
        if tid in self.mem:
            self.ready.emit(tid, self.mem[tid])
            return
        f = WAVE_DIR / f"{tid}.npy"
        if f.exists():
            try:
                w = np.load(f).astype(np.float32) / 255
                self.mem[tid] = w
                self.ready.emit(tid, w)
                return
            except (OSError, ValueError):
                pass
        import os
        if not track.get("path") or not os.path.isfile(str(track["path"])):
            return               # fichier absent : le décodeur FFmpeg de Qt planterait l'app
        self._stop()
        self.tid, self.chunks = tid, []
        dec = self.dec = QAudioDecoder(self)
        fmt = QAudioFormat()
        fmt.setSampleRate(WAVE_SR)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.Float)
        dec.setAudioFormat(fmt)
        dec.setSource(QUrl.fromLocalFile(str(track["path"])))
        dec.bufferReady.connect(lambda: dec is self.dec and self.chunks.append(read_pcm(dec)))
        dec.finished.connect(lambda: self._done(dec))
        dec.error.connect(lambda _e: dec is self.dec and self._stop())
        dec.start()

    def prefetch(self, track):
        """Prépare la forme d'onde d'un son (le suivant) si rien d'autre n'est en cours."""
        if track and self.dec is None and track["id"] not in self.mem and not (WAVE_DIR / f"{track['id']}.npy").exists():
            self.request(track)

    def _stop(self):
        dec, self.dec = self.dec, None
        if dec is not None:
            for sig in (dec.bufferReady, dec.finished, dec.error):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
            dec.stop()
            dec.setSource(QUrl())        # libère le fichier (Windows)
            dec.deleteLater()

    def _done(self, dec):
        if dec is not self.dec:
            return
        x = np.abs(np.frombuffer(b"".join(self.chunks), dtype=np.float32))
        tid, self.chunks = self.tid, []
        self._stop()
        if x.size < WAVE_SR:
            return
        n = x.size // WAVE_POINTS * WAVE_POINTS
        blocks = x[:n].reshape(WAVE_POINTS, -1)
        w = np.sqrt(np.mean(blocks ** 2, axis=1)) * 0.6 + blocks.max(axis=1) * 0.4   # niveau + crêtes
        w = (w / max(1e-6, np.percentile(w, 98))).clip(0, 1) ** 0.8
        self.mem[tid] = w.astype(np.float32)
        try:
            WAVE_DIR.mkdir(parents=True, exist_ok=True)
            np.save(WAVE_DIR / f"{tid}.npy", (w * 255).astype(np.uint8))
        except OSError:
            pass
        self.ready.emit(tid, self.mem[tid])


class WaveSeek(ClickSlider, _Tinted):
    """Barre de progression : une barre fine comme avant ; au survol de la souris, elle « pousse » en forme d'onde
    du son (partie écoutée à la couleur de la pochette), puis redevient une barre quand la souris s'en va."""
    BAR, GAP = 2, 1

    def __init__(self, colors_fn, height=26):
        super().__init__()
        self.colors = colors_fn
        self.wave = None
        self._hover = None
        self.setFixedHeight(height)
        self.setMouseTracking(True)
        self._init_tint()
        self._show = 0.0                        # 0 = barre fine, 1 = forme d'onde
        self._morph = QVariantAnimation(self)
        self._morph.setDuration(220)
        self._morph.setEasingCurve(QEasingCurve.OutCubic)
        self._morph.valueChanged.connect(self._set_show)
        self.sliderReleased.connect(lambda: None if self.underMouse() else self._go(0.0))
        self._live, self._amp, self._phase, self._last = False, 0.0, 0.0, 0.0      # onde : lecture, hauteur, avance
        self._flow = QTimer(self, interval=33, timeout=self._flow_tick)
        self.info = None          # fonction(fraction 0-1) → (temps, ligne de paroles) pour la bulle au survol
        self._bubble = None

    def set_wave(self, w):
        self.wave = w
        self.update()

    def _set_show(self, v):
        self._show = float(v)
        self.update()

    # ------------------------------------------------------------------ onde liquide
    def set_live(self, on):
        """Un son joue : la partie écoutée ondule ; en pause, elle s'aplatit."""
        self._live = bool(on)
        self.sync_flow()

    def _wavy(self):
        from .fx import STATE
        return STATE.get("wave", True) and STATE["motion"]

    def sync_flow(self):
        if self.isVisible() and (self._amp > 0 or (self._live and self._wavy())):
            if not self._flow.isActive():
                self._last = time.perf_counter()
                self._flow.start()
        else:
            self._flow.stop()

    def _flow_tick(self):
        now = time.perf_counter()
        dt = min(0.1, now - self._last)
        self._last = now
        if self.window().isMinimized():
            return
        goal = 1.0 if self._live and self._wavy() else 0.0
        self._amp += (goal - self._amp) * min(1.0, dt * 6)
        if abs(goal - self._amp) < 0.01:
            self._amp = goal
        self._phase += dt * 3.4
        if self._show < 1.0 or self.wave is None:
            self.update()
        if goal == self._amp == 0.0:
            self._flow.stop()

    def showEvent(self, e):
        super().showEvent(e)
        self.sync_flow()

    def hideEvent(self, e):
        self._flow.stop()
        super().hideEvent(e)

    def _wave_path(self, px, h):
        """Trait de la partie écoutée : une vague douce, plate aux deux bouts pour rejoindre la barre."""
        path = QPainterPath(QPointF(2, h / 2))
        top = min(4.0, h / 2 - 3.5) * self._amp
        x = 2.0
        while x < px:
            x = min(px, x + 2.0)
            ends = min(1.0, (x - 2) / 26, (px - x) / 26)
            ends = ends * ends * (3 - 2 * ends)
            path.lineTo(x, h / 2 + top * ends * math.sin(x * 0.19 - self._phase))
        return path

    def _go(self, target):
        self._morph.stop()
        self._morph.setStartValue(self._show)
        self._morph.setEndValue(float(target))
        self._morph.start()

    def enterEvent(self, e):
        self._go(1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = None
        if self._bubble is not None:
            self._bubble.hide()
        if not self.isSliderDown():
            self._go(0.0)
        self.update()
        super().leaveEvent(e)

    def mouseMoveEvent(self, e):
        self._hover = e.position().x()
        self._show_bubble(self._hover)
        self.update()
        super().mouseMoveEvent(e)

    def _show_bubble(self, x):
        """Bulle au-dessus de la souris : le moment visé et, si les paroles sont là, la phrase chantée."""
        if self.info is None or self.maximum() <= self.minimum():
            return
        frac = max(0.0, min(1.0, x / max(1, self.width())))
        when, line = self.info(frac)
        if not when:
            return
        top = self.window()
        if self._bubble is None or self._bubble.parent() is not top:
            self._bubble = QLabel(top)
            self._bubble.setObjectName("wavebubble")
            self._bubble.setAttribute(Qt.WA_TransparentForMouseEvents)
            self._bubble.setTextFormat(Qt.RichText)
        c = self.colors()
        from html import escape
        txt = f"<b>{when}</b>"
        if line:
            fm = self._bubble.fontMetrics()
            txt += f"<br><span style='color:{c['subtext']}'>{escape(fm.elidedText(line, Qt.ElideRight, 300))}</span>"
        self._bubble.setText(txt)
        self._bubble.setStyleSheet(f"QLabel#wavebubble {{ background: {c['panel']}; color: {c['text']}; "
                                   f"border: 1px solid rgba(255,255,255,0.10); border-radius: 8px; padding: 5px 9px; }}")
        self._bubble.adjustSize()
        p = self.mapTo(top, QPoint(int(x), 0))
        bx = max(8, min(top.width() - self._bubble.width() - 8, p.x() - self._bubble.width() // 2))
        self._bubble.move(bx, p.y() - self._bubble.height() - 8)
        self._bubble.show()
        self._bubble.raise_()

    def paintEvent(self, _e):
        c = self.colors()
        acc = QColor(self.tint) if self.tint is not None and self.tint.alpha() else QColor(c["accent"])
        w, h = self.width(), self.height()
        span = self.maximum() - self.minimum()
        frac = (self.value() - self.minimum()) / span if span > 0 else 0.0
        px = frac * w
        k = self._show if self.wave is not None else 0.0
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        if k < 1.0:                              # la barre fine d'avant (en fondu pendant la transformation)
            p.setOpacity(1.0 - k)
            rest = QColor(c["text"])
            rest.setAlphaF(0.16)
            p.setBrush(rest)
            liquid = self._amp > 0.01 and px > 8
            p.drawRoundedRect(QRectF(px if liquid else 0, h / 2 - 2, w - (px if liquid else 0), 4), 2, 2)
            from .fx import STATE
            if STATE["hover"] and px > 2:
                # partie écoutée en dégradé (plus claire vers la tête de lecture) + petit point lumineux au bout
                from PySide6.QtGui import QLinearGradient, QRadialGradient
                g = QLinearGradient(0, 0, px, 0)
                dim = QColor(acc)
                dim.setAlphaF(0.55)
                g.setColorAt(0, dim)
                g.setColorAt(1, acc.lighter(125))
                if liquid:
                    p.setBrush(Qt.NoBrush)
                    p.setPen(QPen(g, 3.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                    p.drawPath(self._wave_path(px, h))
                    p.setPen(Qt.NoPen)
                else:
                    p.setBrush(g)
                    p.drawRoundedRect(QRectF(0, h / 2 - 2, px, 4), 2, 2)
                glow = QRadialGradient(QPointF(px, h / 2), 9)
                c0 = QColor(acc.lighter(140))
                c0.setAlphaF(0.75)
                glow.setColorAt(0, c0)
                c0.setAlphaF(0)
                glow.setColorAt(1, c0)
                p.setBrush(glow)
                p.drawEllipse(QPointF(px, h / 2), 9, 9)
            else:
                if liquid:
                    p.setBrush(Qt.NoBrush)
                    p.setPen(QPen(acc, 3.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                    p.drawPath(self._wave_path(px, h))
                    p.setPen(Qt.NoPen)
                else:
                    p.setBrush(acc)
                    p.drawRoundedRect(QRectF(0, h / 2 - 2, px, 4), 2, 2)
            if self.wave is None and (self._hover is not None or self.isSliderDown()):   # poignée au survol
                p.setBrush(QColor("#ffffff"))
                p.drawEllipse(QRectF(max(0.0, min(w - 12.0, px - 6)), h / 2 - 6, 12, 12))
        if k > 0.0:                              # la forme d'onde, qui pousse depuis la barre
            p.setOpacity(k)
            rest = QColor(c["text"])
            rest.setAlphaF(0.22)
            hover = QColor(c["text"])
            hover.setAlphaF(0.42)
            step = self.BAR + self.GAP
            n = max(1, w // step)
            edges = np.linspace(0, len(self.wave), n + 1).astype(int)[:-1]
            hi = np.maximum.reduceat(self.wave, np.minimum(edges, len(self.wave) - 1))   # crête de chaque barre
            x0 = (w - n * step) / 2
            for i in range(n):
                x = x0 + i * step
                bh = 4 + (max(2.0, float(hi[i]) * (h - 2)) - 4) * k
                if x + self.BAR <= px:
                    p.setBrush(acc)
                elif self._hover is not None and x <= self._hover:
                    p.setBrush(hover)
                else:
                    p.setBrush(rest)
                p.drawRoundedRect(QRectF(x, (h - bh) / 2, self.BAR, bh), 1, 1)
            p.setBrush(QColor(c["text"]))        # repère de position
            p.drawRoundedRect(QRectF(max(0.0, min(w - 2.0, px - 1)), 1, 2, h - 2), 1, 1)
        p.end()


# =========================================================================== mini-lecteur
class MiniPlayer(QWidget, _Tinted):
    """Petite fenêtre toujours au premier plan : pochette, titre, boutons, forme d'onde cliquable."""
    expand_requested = Signal()

    def __init__(self, main):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.m = main
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("4tafy — mini-lecteur")
        self.setFixedSize(380, 118)
        self._drag = None
        self._init_tint()
        self._anim.finished.connect(self.refresh)     # bouton lecture à la nouvelle couleur
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 12)
        lay.setSpacing(12)
        self.cover = QLabel()
        self.cover.setFixedSize(76, 76)
        lay.addWidget(self.cover, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(4)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.title = QLabel()
        self.artist = QLabel()
        names.addWidget(self.title)
        names.addWidget(self.artist)
        top.addLayout(names, 1)
        self.b_expand = self._btn("expand", self.expand_requested.emit, 26, 14, "Revenir à 4tafy")
        top.addWidget(self.b_expand, 0, Qt.AlignTop)
        col.addLayout(top)
        btns = QHBoxLayout()
        btns.setSpacing(6)
        self.b_like = self._btn("heart", main._like_current, 28, 16, "J'aime")
        self.b_prev = self._btn("prev", main.player.prev, 28, 16, "Précédent")
        self.b_play = self._btn("play", main.toggle_play, 32, 16, "Lecture / Pause")
        self.b_next = self._btn("next", lambda: main.player.next(), 28, 16, "Suivant")
        self.time = QLabel("")
        btns.addWidget(self.b_like)
        btns.addStretch()
        for b in (self.b_prev, self.b_play, self.b_next):
            btns.addWidget(b)
        btns.addStretch()
        btns.addWidget(self.time)
        col.addLayout(btns)
        self.seek = WaveSeek(lambda: self.m.settings.colors, height=18)
        self.seek.sliderReleased.connect(lambda: main.player.seek(self.seek.value()))
        col.addWidget(self.seek)
        lay.addLayout(col, 1)
        p = main.player
        p.track_changed.connect(lambda _t: self.refresh())
        p.playing_changed.connect(lambda _x: self.refresh())
        p.position_changed.connect(self._pos)
        pos = main.settings.data.get("mini_pos")
        geo = main.screen().availableGeometry()
        if pos and geo.adjusted(-200, -50, 200, 50).contains(QPoint(*pos)):
            self.move(QPoint(*pos))
        else:
            self.move(geo.right() - self.width() - 24, geo.bottom() - self.height() - 24)

    def _btn(self, icon, fn, size, isize, tip):
        b = QPushButton()
        b.setFixedSize(size, size)
        b.setIconSize(QSize(isize, isize))
        b.setCursor(Qt.PointingHandCursor)
        b.setToolTip(tip)
        b.setProperty("icon_name", icon)
        b.clicked.connect(fn)
        b.clicked.connect(lambda: QTimer.singleShot(0, self.refresh))
        return b

    def refresh(self):
        c = self.m.settings.colors
        t = self.m.player.current
        self.cover.setPixmap(gfx.track_cover(t, 76, 10))
        fm = self.title.fontMetrics()
        self.title.setText(fm.elidedText(t["title"] if t else "Rien en lecture", Qt.ElideRight, 210))
        self.artist.setText(fm.elidedText((t["artist"] or "Artiste inconnu") if t else "4tafy", Qt.ElideRight, 210))
        self.title.setStyleSheet(f"color:{c['text']};font-weight:600;background:transparent")
        self.artist.setStyleSheet(f"color:{c['subtext']};font-size:12px;background:transparent")
        self.time.setStyleSheet(f"color:{c['subtext']};font-size:11px;background:transparent")
        hover = QColor(c["text"])
        hover.setAlphaF(0.1)
        style = (f"QPushButton{{border:none;border-radius:{14}px;background:transparent}}"
                 f"QPushButton:hover{{background:{hover.name(QColor.HexArgb)}}}")
        acc = self.tint.name() if self.tint is not None and self.tint.alpha() else c["accent"]
        for b in (self.b_prev, self.b_next, self.b_like, self.b_expand):
            b.setStyleSheet(style)
        self.b_play.setStyleSheet(f"QPushButton{{border:none;border-radius:16px;background:{acc}}}")
        self.b_prev.setIcon(gfx.icon("prev", c["text"]))
        self.b_next.setIcon(gfx.icon("next", c["text"]))
        self.b_expand.setIcon(gfx.icon("expand", c["subtext"]))
        from .themes import on_color
        self.b_play.setIcon(gfx.icon("pause" if self.m.player.is_playing() else "play", on_color(acc)))
        liked = bool(t and t.get("liked"))
        self.b_like.setIcon(gfx.icon("heart_full" if liked else "heart", acc if liked else c["subtext"]))
        self.update()

    def set_tint(self, color, animate=True):
        super().set_tint(color, animate)
        self.seek.set_tint(color, animate)
        if not animate or not self.isVisible():
            self.refresh()

    def _pos(self, ms):
        if not self.isVisible():
            return
        d = self.m.player.mp.duration()
        self.seek.setRange(0, max(1, d))
        if not self.seek.isSliderDown():
            self.seek.setValue(ms)
        self.time.setText(f"{fmt_time(ms / 1000)} / {fmt_time(d / 1000)}" if d > 0 else "")

    def paintEvent(self, _e):
        c = self.m.settings.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 18, 18)
        bg = QColor(c["panel"])
        bg.setAlpha(250)
        p.fillPath(path, bg)
        if self.tint is not None and self.tint.alpha():
            g = QLinearGradient(0, 0, self.width(), self.height())
            for pos, a in ((0, 0.32), (1, 0.06)):
                t = QColor(self.tint)
                t.setAlphaF(a * self.tint.alphaF())
                g.setColorAt(pos, t)
            p.fillPath(path, g)
        line = QColor(c["text"])
        line.setAlphaF(0.12)
        p.setPen(line)
        p.drawPath(path)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.m.settings.data["mini_pos"] = [self.x(), self.y()]

    def mouseDoubleClickEvent(self, e):
        self.expand_requested.emit()


# =========================================================================== vitesse
class SpeedButton(QPushButton):
    """« 1× » dans la barre du bas : clic = 1× → 1,25× → 0,8× → 1× ; clic droit = toutes les vitesses.
    Allumé à la couleur d'accent quand la vitesse n'est pas 1×."""
    CYCLE = (1.0, 1.25, 0.8)
    CHOICES = (0.75, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5)

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.setObjectName("speedbtn")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(26)
        self.setFixedWidth(54)              # « 1,25× » tient sans être coupé
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda _p: self._menu())
        self.clicked.connect(self._cycle)
        self.apply(main.settings["speed"], save=False)

    @staticmethod
    def label(r):
        from . import i18n
        txt = f"{r:.2f}".rstrip("0").rstrip(".") + "×"
        return txt if i18n.LANG == "en" else txt.replace(".", ",")

    def _cycle(self):
        r = self.m.player.rate
        nxt = self.CYCLE[(self.CYCLE.index(r) + 1) % len(self.CYCLE)] if r in self.CYCLE else 1.0
        self.apply(nxt)

    def _menu(self):
        from .i18n import tr
        menu = self.m._new_menu()
        for r in self.CHOICES:
            a = menu.addAction(self.label(r), lambda r=r: self.apply(r))
            a.setCheckable(True)
            a.setChecked(abs(r - self.m.player.rate) < 1e-6)
        menu.addSeparator()
        keep = menu.addAction(tr("Garder la tonalité"))
        keep.setCheckable(True)
        keep.setChecked(self.m.settings["speed_keep_pitch"])
        keep.toggled.connect(lambda v: (self.m.settings.__setitem__("speed_keep_pitch", v), self.m.settings.save(),
                                        self.apply(self.m.player.rate)))
        menu.exec(self.mapToGlobal(QPoint(0, -menu.sizeHint().height() - 6)))

    def apply(self, r, save=True):
        if save and abs(r - self.m.player.rate) > 1e-6:
            self._bump()
        self.m.player.set_rate(r, self.m.settings["speed_keep_pitch"])
        if save:
            self.m.settings["speed"] = self.m.player.rate
            self.m.settings.save()
        self.restyle()
        if hasattr(self.m, "discord"):
            self.m.discord.push()

    def _bump(self):
        """Petit rebond du texte quand la vitesse change."""
        a = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=240)
        f0 = self.font()
        base = f0.pointSizeF() if f0.pointSizeF() > 0 else 9.0

        def step(t):
            f = self.font()
            f.setPointSizeF(base * (1 + 0.22 * 4 * float(t) * (1 - float(t))))
            self.setFont(f)

        a.valueChanged.connect(step)
        a.finished.connect(lambda: (f0.setPointSizeF(base), self.setFont(f0)))
        self._bump_anim = a
        a.start()

    def restyle(self):
        from .i18n import tr
        r = self.m.player.rate
        c = self.m.settings.colors
        on = abs(r - 1.0) > 1e-6
        col = QColor(self.m.bar_accent()) if on and hasattr(self.m, "bar_accent") else QColor(c["subtext"])
        bg = QColor(col)
        bg.setAlphaF(0.16 if on else 0.0)
        self.setText(self.label(r))
        self.setToolTip(tr("Vitesse de lecture (clic droit : plus de choix)"))
        self.setStyleSheet(f"QPushButton#speedbtn {{ color: {col.name()}; background: {bg.name(QColor.HexArgb)}; "
                           f"border: none; border-radius: 13px; padding: 0 2px; font-weight: 600; }}"
                           f"QPushButton#speedbtn:hover {{ background: rgba(255,255,255,0.10); }}")


# =========================================================================== fond qui bouge avec la musique
class MusicPulse(QObject):
    """Fait « respirer » le fond de la fenêtre au rythme du son en cours, d'après sa forme d'onde
    (aucune analyse en direct). 10 images/s, seulement pendant la lecture et fenêtre visible."""

    def __init__(self, main):
        super().__init__(main)
        self.m = main
        self.timer = QTimer(self, interval=100, timeout=self._tick)
        self._last = -1.0
        self._ticks = 0
        main.player.playing_changed.connect(lambda _p: self.update_state())
        self.update_state()

    def update_state(self):
        m = self.m
        on = bool(m.settings["music_background"]) and m.player.is_playing()
        if on and not self.timer.isActive():
            self.timer.start()
        elif not on and self.timer.isActive():
            self.timer.stop()
            self._fade_out()

    def _fade_out(self):
        bg = self.m.bg
        if bg.pulse > 0.01:
            bg.pulse = 0.0
            bg.update()

    def _tick(self):
        m = self.m
        if not m.isVisible() or m.isMinimized():
            return
        wave = m.seek.wave
        dur = m.player.mp.duration()
        if wave is None or dur <= 0:
            return self._fade_out()
        pos = m.player.mp.position() / dur
        i = int(pos * len(wave))
        target = float(np.mean(wave[max(0, i - 1):i + 2])) if 0 <= i < len(wave) else 0.0
        target = max(0.0, (target - 0.25) / 0.75) ** 1.3          # silence → rien, drop → fort
        bg = m.bg
        bg.pulse += (target - bg.pulse) * 0.35
        bg.pulse_phase += 0.05
        bg.pulse_color = QColor(m.bar_accent())
        self._ticks += 1
        if abs(bg.pulse - self._last) > 0.015 or self._ticks % 5 == 0:   # rien ne bouge : pas de dessin
            self._last = bg.pulse
            bg.update()

