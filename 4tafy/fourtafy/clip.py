"""« Créer un clip » : une vidéo verticale (1080 × 1920) d'un passage d'un son, pour TikTok, Reels ou les stories.

- ClipScene dessine une image du clip à un instant donné : l'aperçu et la vidéo passent par le même dessin ;
- Exporter encode les images et le passage du son (MP4, H.264 + AAC) avec Qt, sans aucun outil à installer ;
- ClipPage : choix du passage sur la forme d'onde, de la durée, du style et de ce qui s'affiche."""
import math
import os
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPen,
                           QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from . import graphics as gfx, success
from .audio_out import read_pcm
from .i18n import tr

W, H, FPS, RATE = 1080, 1920, 30, 48000
STYLES = [("lyrics", "Paroles"), ("cover", "Pochette"), ("vinyl", "Vinyle")]
FADE = 0.35                # secondes de fondu au début et à la fin (image et son)
SPIN = 60                  # degrés par seconde


def _ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class ClipScene:
    """Tout ce qu'il faut pour dessiner le clip d'un son ; les images lourdes sont faites une seule fois."""

    def __init__(self, track, accent):
        from .karaoke import cover_color, palette_from_cover
        self.t = track
        self.cols = palette_from_cover(track, cover_color(track, accent))
        self.lines, self.wave = [], None
        self.start, self.dur = 0.0, 15.0
        self.words = self.title = self.logo = True
        self._c = {}

    def _get(self, key, make):
        if key not in self._c:
            self._c[key] = make()
        return self._c[key]

    def set_lines(self, lines):
        self.lines = [ln for ln in lines if ln.text.strip() and not ln.dots]
        self._c = {k: v for k, v in self._c.items() if not (isinstance(k, tuple) and k[0] == "line")}

    def _font(self, px, weight):
        f = QFont("Inter")
        f.setPixelSize(int(px))
        f.setWeight(weight)
        f.setHintingPreference(QFont.PreferNoHinting)       # même dessin dans le petit aperçu et dans la vidéo
        return f

    def _rows(self, text, px, width, lines=3, weight=QFont.ExtraBold):
        """Texte sur `lines` lignes au plus ; il rapetisse avant d'être coupé."""
        low = px * 0.6
        while True:
            f = self._font(px, weight)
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
                return f, fm, rows
            if px <= low:
                rows = rows[:lines - 1] + [" ".join(rows[lines - 1:])]
                return f, fm, [fm.elidedText(r, Qt.ElideRight, width) for r in rows]
            px -= 3

    def _cover(self, n, radius=0):
        def make():
            pm = gfx.load_square(self.t.get("cover"), n) or \
                gfx.generated_cover(self.t.get("title", "") + self.t.get("artist", ""), n)
            return gfx._rounded(pm, radius) if radius else pm
        return self._get(("cover", n, radius), make)

    def _line(self, i, size, lines, center):
        """Une phrase déjà dessinée : (netteté, lueur blanche, hauteur). Marge de 40 autour, pour la lueur."""
        def make():
            f, fm, rows = self._rows(self.lines[i].text, size, W - 190, lines)
            lh = fm.height() * 1.02
            pm = QPixmap(W, int(lh * len(rows)) + 80)
            pm.fill(Qt.transparent)
            q = QPainter(pm)
            q.setRenderHint(QPainter.TextAntialiasing)
            q.setFont(f)
            q.setPen(Qt.white)
            y = 40 + fm.ascent()
            for r in rows:
                q.drawText(QPointF((W - fm.horizontalAdvance(r)) / 2 if center else 95, y), r)
                y += lh
            q.end()
            small = pm.scaled(pm.width() // 4, pm.height() // 4, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            return pm, gfx.blurred(small, 7), lh * len(rows)
        return self._get(("line", i, size, center), make)

    def _now(self, t):
        """→ (rang de la phrase chantée, secondes depuis son début) ; -1 avant la première."""
        i = -1
        for k, ln in enumerate(self.lines):
            if ln.start <= t + 0.08:
                i = k
        return i, t - self.lines[i].start if i >= 0 else 0.0

    # ------------------------------------------------------------------ dessin
    def paint(self, p, style, t):
        """Dessine l'image à `t` secondes du début du clip, dans un repère de 1080 × 1920."""
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        {"lyrics": self._lyrics, "cover": self._sleeve, "vinyl": self._vinyl}[style](p, t)
        if self.logo:
            y = 1735
            fm = QFontMetricsF(self._font(34, QFont.Bold))
            x = (W - 46 - 14 - fm.horizontalAdvance("4tafy")) / 2
            p.drawPixmap(QRectF(x, y, 46, 46), self._get("logo", self._logo), QRectF(0, 0, 92, 92))
            p.setFont(self._font(34, QFont.Bold))
            p.setPen(QColor(255, 255, 255, 235))
            p.drawText(QPointF(x + 60, y + 35), "4tafy")
        k = min(_ease(t / FADE), _ease((self.dur - t) / FADE))
        if k < 1:
            p.fillRect(QRectF(0, 0, W, H), QColor(0, 0, 0, int(255 * (1 - k))))

    @staticmethod
    def _logo():
        pm = QPixmap(92, 92)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.Antialiasing)
        gfx.draw_brand_icon(q, 92)
        q.end()
        return pm

    def _mesh(self, p, t):
        from .karaoke import mesh_image
        p.drawImage(QRectF(0, 0, W, H), mesh_image(self.cols, W, H, 20 + t * 2.2))

    def _names(self, p, x, y, width, size, center=False):
        """Titre et artiste ; renvoie le bas du texte."""
        f, fm, rows = self._rows(self.t.get("title") or "", size, width, 2)
        for r in rows:
            p.setFont(f)
            p.setPen(Qt.white)
            p.drawText(QPointF(x + (width - fm.horizontalAdvance(r)) / 2 if center else x, y + fm.ascent()), r)
            y += fm.height()
        f = self._font(size * 0.56, QFont.Medium)
        fm = QFontMetricsF(f)
        a = fm.elidedText(self.t.get("artist") or "", Qt.ElideRight, width)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 185))
        p.drawText(QPointF(x + (width - fm.horizontalAdvance(a)) / 2 if center else x, y + 8 + fm.ascent()), a)
        return y + 8 + fm.height()

    def _one_line(self, p, t, x, y, room):
        """La phrase chantée, sous le titre (styles Pochette et Vinyle)."""
        i, since = self._now(self.start + t)
        if i < 0 or not self.words or self.start + t > self.lines[i].end + 2.5:
            return
        pm, glow, h = self._line(i, 50, 2, False)
        x -= 95                                            # la phrase est dessinée avec 95 de marge
        k = _ease(since / 0.25)
        y += (room - h) / 2 + 14 * (1 - k)
        p.setOpacity(0.55 * k)
        p.drawPixmap(QRectF(x, y - 40, pm.width(), pm.height()), glow, QRectF(glow.rect()))
        p.setOpacity(k)
        p.drawPixmap(QPointF(x, y - 40), pm)
        p.setOpacity(1)

    def _lyrics(self, p, t):
        self._mesh(p, t)
        top = 250
        if self.title:                                         # petite étiquette en haut : pochette, titre, artiste
            p.drawPixmap(QRectF(95, top, 116, 116), self._cover(232, 28), QRectF(0, 0, 232, 232))
            f = self._font(40, QFont.Bold)
            p.setFont(f)
            p.setPen(Qt.white)
            p.drawText(QPointF(238, top + 51), QFontMetricsF(f).elidedText(self.t.get("title") or "", Qt.ElideRight, W - 330))
            f = self._font(32, QFont.Medium)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255, 180))
            p.drawText(QPointF(238, top + 97), QFontMetricsF(f).elidedText(self.t.get("artist") or "", Qt.ElideRight, W - 330))
        now = self.start + t
        i, since = self._now(now)
        gap, mid = 54, 920
        # les phrases glissent d'un cran quand on change de ligne : celle qu'on chante reste au milieu
        k = _ease(since / 0.42) if i >= 0 else 1.0
        cur = max(0, i)
        if not self.lines:
            return
        prev_h = self._line(cur - 1, 88, 3, False)[2] if cur > 0 else 0
        hcur = self._line(cur, 88, 3, False)[2]
        y0 = mid - hcur / 2
        if cur > 0:
            y0 += (1 - k) * (prev_h / 2 + gap + hcur / 2)
        ys, y = {cur: y0}, y0
        for j in range(cur - 1, max(-1, cur - 4), -1):
            y -= self._line(j, 88, 3, False)[2] + gap
            ys[j] = y
        y = y0 + hcur + gap
        for j in range(cur + 1, min(len(self.lines), cur + 4)):
            ys[j] = y
            y += self._line(j, 88, 3, False)[2] + gap
        for j, y in ys.items():
            pm, glow, h = self._line(j, 88, 3, False)
            edge = min(_ease((y - 400) / 130), _ease((1660 - y - h) / 130))      # rien sous l'étiquette ni sur le logo
            on = (k if j == cur else 1 - k if j == cur - 1 else 0.0) if i >= 0 else 0.0
            a = edge * (0.30 + 0.70 * on)
            if a <= 0.01:
                continue
            p.setOpacity(edge * on * 0.85)
            if on > 0.02:
                p.drawPixmap(QRectF(0, y - 40, pm.width(), pm.height()), glow, QRectF(glow.rect()))
            p.setOpacity(a)
            p.drawPixmap(QPointF(0, y - 40), pm)
        p.setOpacity(1)

    def _back(self):
        """La pochette très floue, en vertical."""
        s = gfx.blurred(self._cover(320).scaled(96, 96, Qt.IgnoreAspectRatio, Qt.SmoothTransformation), 11) \
            .copy(8, 8, 80, 80).scaled(320, 320, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        pm = QPixmap(W, H)
        q = QPainter(pm)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        q.drawPixmap(QRectF((W - H) / 2, 0, H, H), s, QRectF(s.rect()))
        g = QLinearGradient(0, 0, 0, H)
        for at, a in ((0, 70), (0.45, 55), (1, 165)):
            g.setColorAt(at, QColor(8, 8, 12, a))
        q.fillRect(0, 0, W, H, g)
        q.end()
        return pm

    def _bars(self, p, x, y, width, h, t):
        """Forme d'onde du passage ; la partie déjà jouée est blanche."""
        n = 38
        lv = self._get(("bars", round(self.start, 2), self.dur, self.wave is None), lambda: self._levels(n))
        step = width / n
        p.setPen(Qt.NoPen)
        for i, v in enumerate(lv):
            on = min(1.0, max(0.0, t / self.dur * n - i))
            p.setBrush(QColor(255, 255, 255, int(80 + 175 * on)))
            bh = max(9.0, h * v)
            p.drawRoundedRect(QRectF(x + i * step, y - bh / 2, step * 0.52, bh), step * 0.26, step * 0.26)

    def _levels(self, n):
        if self.wave is None or not len(self.wave):
            return [0.35 + 0.3 * abs(math.sin(i * 1.7)) for i in range(n)]
        total = self.t.get("duration") or 1
        a, m = self.start / total * len(self.wave), self.dur / total * len(self.wave)
        out = []
        for i in range(n):
            x = min(len(self.wave) - 1, a + m * (i + 0.5) / n)
            k = int(x)
            nxt = self.wave[min(len(self.wave) - 1, k + 1)]
            out.append(float(self.wave[k]) * (1 - x + k) + float(nxt) * (x - k))
        top = max(out) or 1
        return [v / top for v in out]

    def _sleeve(self, p, t):
        p.drawPixmap(0, 0, self._get("back", self._back))
        side, y = 800, 330 if self.title or self.words else 470
        x = (W - side) / 2
        from .stage_view import soft_shadow
        sh, pad = self._get("shadow", lambda: soft_shadow(side, 40, 60, 34, 170))
        z = 1 + 0.02 * math.sin(math.pi * min(1.0, max(0.0, t / self.dur)))
        r = QRectF(W / 2 - side * z / 2, y + side / 2 - side * z / 2, side * z, side * z)
        p.drawPixmap(r.adjusted(-pad, -pad, pad, pad + 34), sh, QRectF(sh.rect()))
        pm = self._cover(960, 48)
        p.drawPixmap(r, pm, QRectF(pm.rect()))
        y += side + 70
        if self.title:
            y = self._names(p, x, y, side, 66)
        self._bars(p, x, y + 85, side, 84, t)
        self._one_line(p, t, x, y + 150, 1700 - y - 150)

    def _vinyl(self, p, t):
        p.drawPixmap(0, 0, self._get("back", self._back))
        d, cx, cy = 1200, 320, 740
        g = QRadialGradient(QPointF(cx, cy + 24), d * 0.55)
        g.setColorAt(0.86, QColor(0, 0, 0, 150))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy + 24), d * 0.55, d * 0.55)

        def make():
            from .stage_view import vinyl_pixmap
            pm = vinyl_pixmap(self.t, d, 1.0)
            q = QPainter(pm)
            q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            lab = int(d * 0.23)
            q.drawPixmap(QPointF(d / 2 - lab, d / 2 - lab), self._cover(lab * 2, lab))
            q.setBrush(QColor(10, 10, 14))
            q.setPen(QPen(QColor(0, 0, 0, 120), 3))
            q.drawEllipse(QPointF(d / 2, d / 2), 14, 14)
            q.end()
            return pm
        p.save()
        p.translate(cx, cy)
        p.rotate((t * SPIN) % 360)
        p.drawPixmap(QPointF(-d / 2, -d / 2), self._get("disc", make))
        p.restore()
        from .cinema import CinemaView
        shine = self._get("shine", lambda: CinemaView._shine(d))
        p.drawPixmap(QRectF(cx - d / 2, cy - d / 2, d, d), shine, QRectF(shine.rect()))
        y = 1450
        if self.words and self.lines:
            y = 1405
        if self.title:
            y = self._names(p, 95, y, W - 190, 74)
        self._one_line(p, t, 95, y + 6, 1712 - y)


# =========================================================================== son et encodage
class Sound(QObject):
    """Décode le son en 48 kHz stéréo, jusqu'à la fin du passage demandé."""
    ready = Signal(object)              # tableau (échantillons, 2) du passage, ou None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dec = None

    def load(self, path, start, dur):
        from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat
        self.stop()
        if not path or not os.path.isfile(str(path)):
            return self.ready.emit(None)
        self._a, self._n = int(start * RATE) * 4, int(dur * RATE) * 4
        self._at, self._chunks = 0, []
        dec = self.dec = QAudioDecoder(self)
        fmt = QAudioFormat()
        fmt.setSampleRate(RATE)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Int16)
        dec.setAudioFormat(fmt)
        dec.setSource(QUrl.fromLocalFile(str(path)))
        dec.bufferReady.connect(lambda: self._chunk(dec))
        dec.finished.connect(lambda: self._done(dec))
        dec.error.connect(lambda _e: (self.stop(), self.ready.emit(None)) if dec is self.dec else None)
        dec.start()

    def part(self):
        """Avancement 0..1 (tout ce qui précède le passage doit être décodé aussi)."""
        return min(1.0, self._at / max(1, self._a + self._n)) if self.dec else 1.0

    def _chunk(self, dec):
        while dec is self.dec and dec.bufferAvailable():
            data = read_pcm(dec)
            if not data:
                break
            lo, hi = max(0, self._a - self._at), self._a + self._n - self._at
            if hi > 0 and lo < len(data):
                self._chunks.append(data[lo:hi])
            self._at += len(data)
            if self._at >= self._a + self._n:
                self._done(dec)

    def _done(self, dec):
        if dec is not self.dec:
            return
        import numpy as np
        raw = b"".join(self._chunks)
        self.stop()
        pcm = np.frombuffer(raw[:len(raw) // 4 * 4], np.int16).reshape(-1, 2)
        want = self._n // 4
        if len(pcm) < want:                              # passage tout à la fin : on complète par du silence
            pcm = np.concatenate([pcm, np.zeros((want - len(pcm), 2), np.int16)])
        k = np.ones(want, np.float32)
        f = int(FADE * RATE)
        k[:f], k[-f:] = np.linspace(0, 1, f), np.linspace(1, 0, f)
        self.ready.emit((pcm * k[:, None]).astype(np.int16))

    def stop(self):
        dec, self.dec = self.dec, None
        if dec is not None:
            for sig in (dec.bufferReady, dec.finished, dec.error):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
            dec.stop()
            dec.setSource(QUrl())
            dec.deleteLater()


def video_format():
    """Le meilleur format que cet ordinateur sait écrire → (QMediaFormat, extension) ou None.
    H.264 + AAC en MP4 passe partout ; sans lui (certains Linux), on prend ce qui reste."""
    from PySide6.QtMultimedia import QMediaFormat as F
    probe = F()
    vids, auds = probe.supportedVideoCodecs(F.Encode), probe.supportedAudioCodecs(F.Encode)
    for box, ext, vs, as_ in ((F.MPEG4, "mp4", (F.VideoCodec.H264, F.VideoCodec.H265, F.VideoCodec.MPEG4),
                               (F.AudioCodec.AAC, F.AudioCodec.MP3)),
                              (F.WebM, "webm", (F.VideoCodec.VP9, F.VideoCodec.VP8), (F.AudioCodec.Opus, F.AudioCodec.Vorbis))):
        if box not in probe.supportedFileFormats(F.Encode):
            continue
        for v in vs:
            for a in as_:
                if v in vids and a in auds:
                    f = F(box)
                    f.setVideoCodec(v)
                    f.setAudioCodec(a)
                    if f.isSupported(F.Encode):
                        return f, ext
    return None


class Exporter(QObject):
    """Encode le clip sans bloquer la fenêtre : une image par passage dans la boucle de Qt."""
    progress = Signal(float)
    done = Signal(str)                  # "" = réussi, sinon l'erreur

    def __init__(self, parent=None):
        super().__init__(parent)
        self.on = False
        self.sound = Sound(self)
        self.sound.ready.connect(self._go)
        self._t = QTimer(self, interval=200, timeout=lambda: self.on and self._pcm is None and
                         self.progress.emit(0.25 * self.sound.part()))
        self._pcm = None

    def start(self, scene, style, path):
        self.scene, self.style, self.path = scene, style, str(path)
        self.on, self._pcm, self._err = True, None, ""
        self._frames, self._i, self._a = int(scene.dur * FPS), 0, 0
        self._pending = self._apending = None
        self._t.start()
        self.sound.load(scene.t.get("path"), scene.start, scene.dur)

    def cancel(self):
        if self.on:
            self._stop("annulé", clean=True)

    def _go(self, pcm):
        if not self.on:
            return
        if pcm is None:
            return self._stop(tr("Ce son n'est plus sur le disque."))
        from PySide6.QtCore import QSize
        from PySide6.QtMultimedia import (QAudioBufferInput, QAudioFormat, QMediaCaptureSession, QMediaRecorder,
                                          QVideoFrameFormat, QVideoFrameInput)
        self._t.stop()
        fmt = video_format()
        if fmt is None:
            return self._stop(tr("Cet ordinateur ne sait pas créer de vidéo (codec H.264 absent)."))
        self._pcm = pcm
        af = self._af = QAudioFormat()
        af.setSampleRate(RATE)
        af.setChannelCount(2)
        af.setSampleFormat(QAudioFormat.Int16)
        vf = QVideoFrameFormat(QSize(W, H), QVideoFrameFormat.Format_BGRX8888)
        vf.setStreamFrameRate(FPS)
        self.vin, self.ain = QVideoFrameInput(vf, self), QAudioBufferInput(af, self)
        self.ses, self.rec = QMediaCaptureSession(self), QMediaRecorder(self)
        self.ses.setVideoFrameInput(self.vin)
        self.ses.setAudioBufferInput(self.ain)
        self.ses.setRecorder(self.rec)
        r = self.rec
        r.setMediaFormat(fmt[0])
        r.setVideoResolution(W, H)
        r.setVideoFrameRate(FPS)
        r.setEncodingMode(QMediaRecorder.AverageBitRateEncoding)
        r.setVideoBitRate(9_000_000)
        r.setAudioBitRate(192_000)
        r.setAudioSampleRate(RATE)
        r.setAudioChannelCount(2)
        r.setAutoStop(True)
        r.setOutputLocation(QUrl.fromLocalFile(self.path))
        r.errorOccurred.connect(lambda _e, msg: self._stop(msg or "enregistrement impossible"))
        r.recorderStateChanged.connect(self._state)
        self.vin.readyToSendVideoFrame.connect(self._video)
        self.ain.readyToSendAudioBuffer.connect(self._audio)
        r.record()

    def _image(self, i):
        img = QImage(W, H, QImage.Format_RGB32)
        p = QPainter(img)
        self.scene.paint(p, self.style, i / FPS)
        p.end()
        return img

    def _video(self):
        from PySide6.QtMultimedia import QVideoFrame
        if not self.on or self._i > self._frames:
            return
        if self._pending is None:
            if self._i == self._frames:
                self._i += 1
                self.vin.sendVideoFrame(QVideoFrame())          # image vide = c'est fini
                return
            f = QVideoFrame(self._image(self._i))
            f.setStartTime(int(self._i * 1_000_000 / FPS))
            f.setEndTime(int((self._i + 1) * 1_000_000 / FPS))
            self._pending = f
        if self.vin.sendVideoFrame(self._pending):
            self._pending = None
            self._i += 1
            self.progress.emit(0.25 + 0.74 * self._i / self._frames)

    def _audio(self):
        from PySide6.QtMultimedia import QAudioBuffer
        while self.on and self._a <= len(self._pcm):
            if self._apending is None:
                if self._a >= len(self._pcm):
                    self._a = len(self._pcm) + 1
                    self.ain.sendAudioBuffer(QAudioBuffer())
                    return
                part = self._pcm[self._a:self._a + 4800]
                self._apending = QAudioBuffer(part.tobytes(), self._af, int(self._a * 1_000_000 / RATE)), len(part)
            if not self.ain.sendAudioBuffer(self._apending[0]):
                return
            self._a += self._apending[1]
            self._apending = None

    def _state(self, st):
        from PySide6.QtMultimedia import QMediaRecorder
        if st == QMediaRecorder.StoppedState and self.on:
            self._stop("" if self._i > self._frames else self._err or "enregistrement interrompu")

    def _stop(self, err, clean=False):
        if not self.on:
            return
        self.on = False
        self._t.stop()
        self.sound.stop()
        self._pcm = self._pending = self._apending = None
        for name in ("rec", "vin", "ain", "ses"):
            o = getattr(self, name, None)
            if o is not None:
                if name == "rec":
                    o.stop()
                o.deleteLater()
                setattr(self, name, None)
        if err:
            path = self.path

            def drop():                                    # une vidéo inachevée ne sert à rien
                for _k in range(20):
                    try:
                        os.path.exists(path) and os.remove(path)
                        return
                    except OSError:
                        time.sleep(0.2)
            threading.Thread(target=drop, daemon=True).start()
        self.done.emit("annulé" if clean else err)


# =========================================================================== page
class _Previews(QWidget):
    """Les trois styles côte à côte ; celui qui est choisi est entouré et animé."""
    picked = Signal(str)

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setMouseTracking(True)
        self.setMinimumSize(300, 220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._still = {}

    def clear(self):
        self._still = {}
        self.update()

    def rects(self):
        gap, n = 22, len(STYLES)
        h = min(self.height() - 34.0, (self.width() - gap * (n - 1) - 8) / n * H / W)
        if h < (self.height() - 34) * 0.72:                # étroit : le style choisi en grand, les deux autres à côté
            big = min(self.height() - 34.0, (self.width() - gap - 16 + 32 * W / H) / 1.5 * H / W)
            low = big / 2 - 16
            x, y = (self.width() - (big * 1.5 - 16) * W / H - gap) / 2, max(4.0, (self.height() - 30 - big) / 2)
            out, side = {}, 0
            for k, _n in STYLES:
                if k == self.page.style:
                    out[k] = QRectF(x, y, big * W / H, big)
                else:
                    out[k] = QRectF(x + big * W / H + gap, y + side * (low + 32), low * W / H, low)
                    side += 1
            return out
        w = h * W / H
        x = (self.width() - w * n - gap * (n - 1)) / 2
        y = max(4.0, (self.height() - 30 - h) / 2)
        return {k: QRectF(x + i * (w + gap), y, w, h) for i, (k, _n) in enumerate(STYLES)}

    def _at(self, pos):
        return next((k for k, r in self.rects().items() if r.contains(pos)), None)

    def mouseMoveEvent(self, e):
        self.setCursor(Qt.PointingHandCursor if self._at(e.position()) else Qt.ArrowCursor)

    def mousePressEvent(self, e):
        k = self._at(e.position())
        if k and e.button() == Qt.LeftButton:
            self.picked.emit(k)

    def _shot(self, key, r, t):
        dpr = self.devicePixelRatioF()
        img = QImage(max(1, int(r.width() * dpr)), max(1, int(r.height() * dpr)), QImage.Format_ARGB32_Premultiplied)
        p = QPainter(img)
        p.scale(img.width() / W, img.height() / H)
        self.page.scene.paint(p, key, t)
        p.end()
        pm = gfx._rounded(QPixmap.fromImage(img), int(r.width() * 0.07 * dpr))
        return pm

    def resizeEvent(self, _e):
        self._still = {}

    def paintEvent(self, _e):
        pg, c = self.page, self.page.m.settings.colors
        if pg.scene is None:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        for (key, name), r in zip(STYLES, self.rects().values()):
            on = key == pg.style
            if on and pg.playing():
                pm = self._shot(key, r, pg.clock())
            else:                                          # image arrêtée, refaite seulement si quelque chose change
                if key not in self._still:
                    self._still[key] = self._shot(key, r, pg.scene.dur * 0.45)
                pm = self._still[key]
            p.setOpacity(1 if on else 0.62)
            p.drawPixmap(r, pm, QRectF(pm.rect()))
            p.setOpacity(1)
            if on:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(c["text"]), 2.5))
                p.drawRoundedRect(r.adjusted(-3.5, -3.5, 3.5, 3.5), r.width() * 0.07 + 3.5, r.width() * 0.07 + 3.5)
            p.setPen(QColor(c["text"] if on else c["subtext"]))
            f = QFont(self.font())
            f.setPixelSize(13)
            f.setWeight(QFont.DemiBold if on else QFont.Medium)
            p.setFont(f)
            p.drawText(QRectF(r.x(), r.bottom() + 9, r.width(), 20), Qt.AlignCenter, tr(name))


class _Wave(QWidget):
    """Forme d'onde du son entier ; le passage choisi est clair et se fait glisser."""
    moved = Signal(float)
    released = Signal()

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setFixedHeight(52)
        self.setMinimumWidth(180)
        self.setCursor(Qt.SizeHorCursor)
        self._grab = None

    def _x(self, s):
        return s / max(1.0, self.page.total) * self.width()

    def mousePressEvent(self, e):
        if self.page.scene is None or e.button() != Qt.LeftButton:
            return
        s = e.position().x() / max(1, self.width()) * self.page.total
        a, d = self.page.scene.start, self.page.scene.dur
        self._grab = s - a if a <= s <= a + d else d / 2
        self.moved.emit(s - self._grab)

    def mouseMoveEvent(self, e):
        if self._grab is not None:
            self.moved.emit(e.position().x() / max(1, self.width()) * self.page.total - self._grab)

    def mouseReleaseEvent(self, _e):
        if self._grab is not None:
            self._grab = None
            self.released.emit()

    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, _e):
        pg = self.page
        if pg.scene is None:
            return
        text = QColor(pg.m.settings.colors["text"])
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        a, b = self._x(pg.scene.start), self._x(pg.scene.start + pg.scene.dur)
        n, wave, mid = max(20, self.width() // 6), pg.scene.wave, self.height() / 2
        step = self.width() / n
        p.setPen(Qt.NoPen)
        for i in range(n):
            x = i * step
            v = float(wave[min(len(wave) - 1, int((i + 0.5) / n * len(wave)))]) if wave is not None and len(wave) else 0.12
            col = QColor(text)
            col.setAlpha(255 if a <= x + step * 0.25 <= b else 80)
            p.setBrush(col)
            h = max(3.0, v * (self.height() - 12))
            p.drawRoundedRect(QRectF(x, mid - h / 2, step * 0.5, h), step * 0.25, step * 0.25)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(text, 2))
        p.drawRoundedRect(QRectF(a - 3, 2, b - a + 4, self.height() - 4), 7, 7)
        if pg.playing():
            x = a + (b - a) * pg.clock() / pg.scene.dur
            p.drawLine(QPointF(x, 6), QPointF(x, self.height() - 6))


class ClipPage(QWidget):
    _lyr = Signal(str, object)

    def __init__(self, main):
        super().__init__()
        from .nowplaying import WaveLoader
        self.m, self.scene, self.total = main, None, 1.0
        self.style, self.mp, self._file = "lyrics", None, ""
        self._t0, self._wait, self._touched = None, False, False
        self.exp = Exporter(self)
        self.exp.progress.connect(self._progress)
        self.exp.done.connect(self._done)
        self.waves = WaveLoader(self)
        self.waves.ready.connect(self._on_wave)
        self._lyr.connect(self._on_lyrics)
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 4, 28, 18)
        root.setSpacing(14)
        top = QHBoxLayout()
        top.setSpacing(26)
        box = QWidget()
        box.setFixedWidth(250)
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)

        def lab(text, name="sub", wrap=True):
            w = QLabel(text)
            w.setObjectName(name)
            w.setWordWrap(wrap)
            return w
        v.addWidget(lab("Créer un clip", "h1"))
        v.addWidget(lab("Choisis un passage et un style : la vidéo est prête pour TikTok, Reels et les stories."))
        v.addSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(12)
        self.cover = QLabel()
        self.cover.setFixedSize(52, 52)
        row.addWidget(self.cover)
        names = QVBoxLayout()
        names.setSpacing(1)
        from .widgets import ElidedLabel
        self.t_title, self.t_artist = ElidedLabel(), ElidedLabel()
        self.t_title.setObjectName("rowtitle")
        self.t_artist.setObjectName("small")
        names.addStretch()
        names.addWidget(self.t_title)
        names.addWidget(self.t_artist)
        names.addStretch()
        row.addLayout(names, 1)
        v.addLayout(row)
        v.addSpacing(10)
        v.addWidget(lab("Durée", "small"))
        row = QHBoxLayout()
        row.setSpacing(6)
        self.durs = QButtonGroup(self)
        for n in (10, 15, 30):
            b = self._chip(f"{n} s", n == 15)
            self.durs.addButton(b, n)
            row.addWidget(b)
        row.addStretch()
        self.durs.idClicked.connect(self._duration)
        v.addLayout(row)
        v.addSpacing(6)
        v.addWidget(lab("Afficher", "small"))
        row = QHBoxLayout()
        row.setSpacing(6)
        self.opts = {}
        for key, name in (("words", "Paroles"), ("title", "Titre"), ("logo", "Logo")):
            b = self._chip(name, True)
            b.toggled.connect(self._options)
            self.opts[key] = b
            row.addWidget(b)
        row.addStretch()
        v.addLayout(row)
        v.addSpacing(4)
        self.note = lab("", "small")
        v.addWidget(self.note)
        v.addStretch()
        top.addWidget(box)
        self.prev = _Previews(self)
        self.prev.picked.connect(self.set_style)
        top.addWidget(self.prev, 1)
        root.addLayout(top, 1)
        bar = QFrame()
        bar.setObjectName("card")
        h = QHBoxLayout(bar)
        h.setContentsMargins(14, 8, 14, 8)
        h.setSpacing(12)
        self.play = QPushButton()
        self.play.setObjectName("icon")
        self.play.setFixedSize(36, 36)
        self.play.setCursor(Qt.PointingHandCursor)
        self.play.setToolTip("Écouter le passage")
        self.play.clicked.connect(self.toggle)
        h.addWidget(self.play)
        self.time = lab("0:00", "small", False)
        self.time.setFixedWidth(38)
        h.addWidget(self.time)
        self.wave = _Wave(self)
        self.wave.moved.connect(self._move)
        self.wave.released.connect(self._released)
        h.addWidget(self.wave, 1)
        self.save = QPushButton("Enregistrer la vidéo")
        self.save.setObjectName("accent")
        self.save.setCursor(Qt.PointingHandCursor)
        self.save.clicked.connect(self._save)
        h.addWidget(self.save)
        root.addWidget(bar)
        self.timer = QTimer(self, interval=33, timeout=self._tick)
        self._redo = QTimer(self, singleShot=True, interval=120, timeout=self.prev.clear)
        main.player.playing_changed.connect(lambda on: self.pause() if on else None)

    @staticmethod
    def _chip(text, on):
        b = QPushButton(text)
        b.setObjectName("chip")
        b.setCheckable(True)
        b.setChecked(on)
        b.setCursor(Qt.PointingHandCursor)
        return b

    # ------------------------------------------------------------------ contenu
    def open(self, track):
        if self.exp.on:                                      # une vidéo est en train de se faire : on ne la coupe pas
            return
        self.pause()
        self._file = ""
        t = self.track = dict(track)
        self.scene = ClipScene(t, self.m.settings.colors["accent"])
        self.total = float(t.get("duration") or 0) or 1.0
        self.cover.setPixmap(gfx.track_cover(t, 52, 8))
        self.t_title.set_full(t.get("title") or "")
        self.t_artist.set_full(t.get("artist") or "")
        for n in (15, 30):
            self.durs.button(n).setEnabled(self.total >= n)
        d = min(self.durs.checkedId(), 10 if self.total < 15 else 15 if self.total < 30 else 30)
        self.durs.button(d).setChecked(True)
        self.scene.dur = float(min(d, self.total))
        here = self.m.player.mp.position() / 1000 if self.m.player.current_id == t["id"] else 0
        self._start(here if here > 5 else self.total * 0.3)
        self._options()
        self.note.setText("Recherche des paroles…")
        self.save.setText(tr("Enregistrer la vidéo"))
        self.waves.request(t)

        def work():
            from . import lyrics as L
            try:
                d = L.load(t, lib=self.m.lib)
                name = (t.get("query") or {}).get("title") or t.get("title", "")
                lines = L.parse(d.get("syncedLyrics"), t.get("duration") or 0, d.get("duration") or 0, name,
                                rescale=bool(d.get("_rescale"))) if d.get("syncedLyrics") else []
                off = float(d.get("_offset", 0.0))
                for ln in lines:
                    ln.start, ln.end = ln.start - off, ln.end - off
            except Exception:                                # noqa: BLE001 - sans connexion : pas de paroles
                lines = []
            try:
                self._lyr.emit(t["id"], lines)
            except RuntimeError:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _on_lyrics(self, tid, lines):
        if self.scene is None or tid != self.scene.t["id"] or self.exp.on:
            return
        self.scene.set_lines(lines)
        self.note.setText("" if self.scene.lines else tr("Pas de paroles minutées pour ce son."))
        if not self.scene.lines and self.style == "lyrics":
            self.set_style("cover")
        elif self.scene.lines and not self._touched:         # commence pile au début d'une phrase
            near = min(self.scene.lines, key=lambda ln: abs(ln.start - 0.5 - self.scene.start))
            self._start(near.start - 0.5)
        self.prev.clear()

    def _on_wave(self, tid, wave):
        if self.scene is not None and tid == self.scene.t["id"]:
            self.scene.wave = wave
            self.wave.update()
            self.prev.clear()

    def _changed(self):
        """Le clip n'est plus celui qui vient d'être enregistré : le bouton propose de nouveau l'enregistrement."""
        if self._file:
            self._file = ""
            self.save.setText(tr("Enregistrer la vidéo"))

    def _start(self, s):
        self._touched = False
        self._changed()
        self.scene.start = max(0.0, min(self.total - self.scene.dur, s))
        self.time.setText(f"{int(self.scene.start) // 60}:{int(self.scene.start) % 60:02d}")
        self.wave.update()

    def _move(self, s):
        if self.exp.on:
            return
        self._start(s)
        self._touched = True
        self._redo.start()

    def _released(self):
        if self.playing():
            self._play_from_start()

    def _duration(self, n):
        if self.scene is None or self.exp.on:
            return
        self.scene.dur = float(min(n, self.total))
        t = self._touched
        self._start(self.scene.start)
        self._touched = t
        self.prev.clear()
        self._released()

    def _options(self, *_a):
        if self.scene is None:
            return
        for k, b in self.opts.items():
            setattr(self.scene, k, b.isChecked())
        self._changed()
        self.prev.clear()

    def set_style(self, key):
        if not self.exp.on:
            self.style = key
            self._changed()
            self.prev.clear()

    # ------------------------------------------------------------------ écoute du passage
    def playing(self):
        return self._t0 is not None

    def clock(self):
        if self._t0 is None:
            return 0.0
        return min(self.scene.dur, max(0.0, time.monotonic() - self._t0))

    def toggle(self):
        if self.playing():
            return self.pause()
        if self.scene is None or not os.path.isfile(str(self.scene.t.get("path") or "")):
            return self.m.toast("Ce son n'est plus sur le disque.")
        if self.m.player.is_playing():
            self.m.toggle_play()
        if self.mp is None:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
            from . import audio_out
            self.mp, self.out = QMediaPlayer(self), QAudioOutput(self)
            audio_out.bind(self.out)
            self.mp.setAudioOutput(self.out)
            self.mp.mediaStatusChanged.connect(self._loaded)
        self._wait = True
        self.mp.setSource(QUrl.fromLocalFile(str(self.scene.t["path"])))
        self._icons(True)
        self._play_from_start()

    def _loaded(self, st):
        from PySide6.QtMultimedia import QMediaPlayer
        if st in (QMediaPlayer.LoadedMedia, QMediaPlayer.BufferedMedia) and self._wait:
            self._wait = False
            self._play_from_start()

    def _play_from_start(self):
        self._t0 = time.monotonic()
        self.out.setVolume(self.m.player.effective_volume())
        self.mp.setPosition(int(self.scene.start * 1000))
        self.mp.play()
        self.timer.start()

    def _tick(self):
        if self._t0 is None:
            return
        pos = self.mp.position() / 1000 - self.scene.start    # l'image suit le son
        if not self._wait and pos > 0.2 and abs(pos - self.clock()) > 0.12:
            self._t0 = time.monotonic() - pos
        if self.clock() >= self.scene.dur:
            self._play_from_start()                            # en boucle, comme sur TikTok
        self.prev.update()
        self.wave.update()

    def pause(self):
        if self._t0 is None:
            return
        self._t0 = None
        self.timer.stop()
        self.mp.stop()
        self.mp.setSource(QUrl())                              # rend le fichier
        self._icons(False)
        self.prev.update()
        self.wave.update()

    def _icons(self, on):
        self.play.setIcon(gfx.icon("pause" if on else "play", self.m.settings.colors["text"]))

    # ------------------------------------------------------------------ enregistrement
    def _save(self):
        if self.exp.on:
            return self.exp.cancel()
        if self._file:                                         # la vidéo vient d'être faite : ouvrir son dossier
            return QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self._file).parent)))
        if self.scene is None:
            return
        fmt = video_format()
        if fmt is None:
            return self.m.toast("Cet ordinateur ne sait pas créer de vidéo (codec H.264 absent).")
        self.pause()
        folder = Path.home() / "Videos"
        name = "".join(ch for ch in f"{self.scene.t.get('title') or 'clip'} - 4tafy" if ch not in '\\/:*?"<>|').strip(". ")
        default = (folder if folder.exists() else Path.home()) / f"{name}.{fmt[1]}"
        path, _f = QFileDialog.getSaveFileName(self, tr("Enregistrer la vidéo"), str(default), f"{tr('Vidéo')} (*.{fmt[1]})")
        if path:
            self.export(path if path.lower().endswith("." + fmt[1]) else f"{path}.{fmt[1]}")

    def export(self, path):
        self._target = str(path)
        self._lock(True)
        self.exp.start(self.scene, self.style, path)

    def _lock(self, on):
        for b in (*self.durs.buttons(), *self.opts.values(), self.play, self.wave):
            b.setEnabled(not on)
        if not on:
            for n in (15, 30):
                self.durs.button(n).setEnabled(self.total >= n)

    def _progress(self, k):
        self.save.setText(tr("Annuler") + f"  ({int(k * 100)} %)")

    def _done(self, err):
        self._lock(False)
        self.save.setText(tr("Enregistrer la vidéo"))
        if err == "annulé":
            return self.m.toast("Vidéo annulée")
        if err:
            return self.m.toast(tr("Vidéo impossible :") + " " + err)
        success.record("clip", 1, add=True)
        self._file = self._target
        self.save.setText(tr("Ouvrir le dossier"))
        self.m.toast("Vidéo enregistrée")

    def apply_theme(self):
        self._icons(self.playing())
        self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self._icons(self.playing())

    def hideEvent(self, e):
        super().hideEvent(e)
        if not self.isVisible():
            self.pause()
