"""Haut de l'Accueil : le son en cours en grand, sur un bandeau aux couleurs de sa pochette.

- à gauche la pochette (clic : paroles en karaoké), au milieu le titre et trois lignes de paroles qui défilent ;
- à droite « À suivre » : les quatre prochains sons, un clic les lance (caché si la fenêtre est étroite) ;
- en pause ou au démarrage : un bouton « Reprendre », au moment où le son s'était arrêté.

LyricRoll (les lignes qui défilent) sert aussi au mode ambiance (ambient.py)."""
import json
import math
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (QColor, QConicalGradient, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap)
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from . import graphics as gfx
from .fx import CoverView
from .i18n import tr
from .widgets import ArtistLabel, Clickable, ElidedLabel, fmt_time


def motion():
    from .fx import STATE
    return bool(STATE.get("motion", True))


def cached_lines(t):
    """Paroles minutées déjà sur l'ordinateur : [(début en secondes, texte)], ou [] s'il n'y en a pas."""
    try:
        from . import lyrics as L
        f = L.CACHE_DIR / f"{t['id']}.json"
        if not f.exists():
            return []
        d = json.loads(f.read_text(encoding="utf-8"))
        title = (t.get("query") or {}).get("title") or t.get("title", "")
        off = float(d.get("_offset", 0.0))
        lines = L.parse(d.get("syncedLyrics"), t.get("duration") or 0, d.get("duration") or 0, title,
                        rescale=bool(d.get("_rescale")))
        return [(ln.start - off, ln.text) for ln in lines if ln.text.strip() and not ln.dots]
    except Exception:
        return []


def soft_shadow(size, radius, blur, dy, alpha=150):
    """Ombre douce d'un carré arrondi, calculée une fois (un effet Qt serait recalculé à chaque image).
    Renvoie (image, décalage à gauche et en haut)."""
    pad = blur * 2
    k = 4                                              # petite image agrandie : c'est flou, personne ne le voit
    w, h = (size + 2 * pad) // k, (size + 2 * pad + dy) // k
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, alpha))
    p.drawRoundedRect(QRectF(pad / k, (pad + dy) / k, size / k, size / k), radius / k, radius / k)
    p.end()
    return gfx.blurred(pm, blur / k), pad


def vinyl_pixmap(track, size, dpr):
    """Le disque : sillons, et la pochette au milieu en étiquette."""
    n = int(size * dpr)
    pm = QPixmap(n, n)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    c, r = QPointF(n / 2, n / 2), n / 2 - 1
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#111113"))
    p.drawEllipse(c, r, r)
    p.setBrush(Qt.NoBrush)
    i, q = 0, r * 0.97
    while q > r * 0.42:                                  # sillons, avec trois plages un peu plus larges
        wide = i % 9 == 8
        p.setPen(QPen(QColor(255, 255, 255, 10 if wide else 20 + 8 * (i % 3)), dpr * (1.6 if wide else 0.7)))
        p.drawEllipse(c, q, q)
        q -= dpr * (4.2 if wide else 2.3)
        i += 1
    lab = r * 0.37
    cov = gfx.track_cover(track, int(lab * 2), int(lab))
    p.drawPixmap(QRectF(c.x() - lab, c.y() - lab, lab * 2, lab * 2), cov, QRectF(cov.rect()))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#111113"))
    p.drawEllipse(c, r * 0.035, r * 0.035)
    p.end()
    return pm


# =========================================================================== lignes de paroles qui défilent
class LyricRoll(QWidget):
    """La ligne chantée en grand avec sa lueur blanche, ses voisines plus petites et plus pâles. Au changement de
    ligne, tout glisse d'un cran. Une ligne trop longue rétrécit un peu, puis se termine par « … » ; avec wrap, elle
    passe sur deux lignes."""

    def __init__(self, around=1, px=24, small=0.76, parent=None, wrap=False):
        super().__init__(parent)
        self.around, self.px, self.small, self.wrap = around, px, small, wrap
        self._mid = None                               # hauteur du centre de chaque ligne
        self.lines, self.cur, self._s = [], -1, 0.0
        self._from, self._t0 = 0.0, 0.0
        self._pix, self.alpha = {}, 1.0                # alpha : le mode ambiance arrive en fondu
        self._timer = QTimer(self, interval=16, timeout=self._step)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._fit()

    def _fit(self):
        self.gap = self.px * 1.62
        self._mid = None
        self.setFixedHeight(int(self.gap * (2 * self.around + (2 if self.wrap else 1)) + self.px * 0.5))

    def set_px(self, px):
        if px != self.px:
            self.px = px
            self._pix.clear()
            self._fit()
            self.update()

    def set_lines(self, lines):
        self.lines, self.cur, self._s = list(lines), -1, -1.0
        self._pix.clear()
        self._mid = None
        self._timer.stop()
        self.update()

    def set_time(self, sec, jump=False):
        i = -1
        for k, (a, _txt) in enumerate(self.lines):
            if a > sec:
                break
            i = k
        if i == self.cur:
            return
        far = abs(i - self._s) > 1.5
        self.cur = i
        if jump or far or not motion() or not self.isVisible():
            self._timer.stop()
            self._s = float(i)
            self.update()
            return
        self._from, self._t0 = self._s, time.perf_counter()
        self._timer.start()

    def _step(self):
        k = min(1.0, (time.perf_counter() - self._t0) / 0.42)
        self._s = self._from + (self.cur - self._from) * (1 - (1 - k) ** 3)
        if k >= 1:
            self._timer.stop()
        self.update()

    def hideEvent(self, e):
        self._timer.stop()
        self._s = float(self.cur)
        super().hideEvent(e)

    def resizeEvent(self, e):
        if e.size().width() != e.oldSize().width():
            self._pix.clear()
            self._mid = None
        super().resizeEvent(e)

    def _font(self, px):
        f = QFont(self.font())
        f.setPixelSize(int(px))
        f.setWeight(QFont.Bold)
        return f

    def _rows(self, i):
        """(police, texte découpé) : une rangée, ou deux avec wrap si la ligne est trop longue."""
        room = max(60.0, self.width() - self.px * 1.2)
        text = self.lines[i][1]
        f = self._font(self.px)
        w = QFontMetricsF(f).horizontalAdvance(text)
        if w <= room:
            return f, [text]
        if not self.wrap or " " not in text:
            f = self._font(max(self.px * 0.66, self.px * room / w))
            return f, [QFontMetricsF(f).elidedText(text, Qt.ElideRight, room)]
        f = self._font(max(self.px * 0.66, min(self.px, self.px * room * 1.8 / w)))
        fm, words = QFontMetricsF(f), text.split(" ")
        # deux rangées de longueurs proches (jamais un mot tout seul en dessous)
        cut = min(range(1, len(words)), key=lambda n: max(fm.horizontalAdvance(" ".join(words[:n])),
                                                          fm.horizontalAdvance(" ".join(words[n:]))))
        return f, [fm.elidedText(" ".join(x), Qt.ElideRight, room) for x in (words[:cut], words[cut:])]

    def _y(self, s):
        """Hauteur (dans le défilement) du point `s`, entre deux lignes : une ligne double prend plus de place."""
        if self._mid is None:
            y, self._mid, last = 0.0, [], 1
            for i in range(len(self.lines)):
                n = len(self._rows(i)[1]) if self.wrap else 1
                y += self.gap * (1 + 0.36 * (n - 1) + 0.36 * (last - 1))
                last = n
                self._mid.append(y)
        m = self._mid
        if s < 0:
            return m[0] + s * self.gap
        a = min(int(s), len(m) - 1)
        b = min(a + 1, len(m) - 1)
        return m[a] + (m[b] - m[a]) * (s - a)

    def _pm(self, i, glow):
        """Image d'une ligne à sa grande taille (avec ou sans la lueur)."""
        got = self._pix.get((i, glow))
        if got is not None:
            return got
        dpr = self.devicePixelRatioF()
        f, rows = self._rows(i)
        fm = QFontMetricsF(f)
        pad = self.px * 0.6
        W = int((max(fm.horizontalAdvance(x) for x in rows) + 2 * pad) * dpr) + 2
        H = int((fm.height() * len(rows) + 2 * pad) * dpr) + 2
        img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        for n, x in enumerate(rows):
            p.drawText(QPointF(pad, pad + fm.ascent() + n * fm.height()), x)
        p.end()
        if glow:                                       # lueur des paroles : toujours blanche
            import numpy as np
            from .karaoke import _gauss
            a = np.frombuffer(img.constBits(), np.uint8).reshape(H, img.bytesPerLine())[:, 3:W * 4:4] / 255.0
            b = np.clip(_gauss(a.astype(np.float32), self.px * 0.22 * dpr) * 0.85, 0, 1)
            v = (b * 255).astype(np.uint8)
            halo = np.repeat(v[:, :, None], 4, axis=2).copy()
            src = QImage(halo.data, W, H, W * 4, QImage.Format_ARGB32_Premultiplied).copy()
            src.setDevicePixelRatio(dpr)
            p = QPainter(src)
            p.drawImage(QPointF(0, 0), img)
            p.end()
            img = src
        pm = QPixmap.fromImage(img)
        pm.setDevicePixelRatio(dpr)
        if len(self._pix) > 40:
            self._pix.clear()
        self._pix[(i, glow)] = pm
        return pm

    def paintEvent(self, _e):
        if not self.lines or self.alpha <= 0:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        mid = self.height() / 2
        pad = self.px * 0.6
        first, here = int(math.floor(self._s)) - self.around, self._y(self._s)
        for i in range(first, first + 2 * self.around + 3):
            if not 0 <= i < len(self.lines):
                continue
            d = i - self._s
            far = abs(d)
            if far > self.around + 0.95:
                continue
            near = max(0.0, 1.0 - far)                 # 1 : ligne chantée
            op = 0.30 + 0.70 * near if far <= 1 else 0.30 - 0.12 * (far - 1)
            if far > self.around:
                op *= max(0.0, 1.0 - (far - self.around))
            scale = self.small + (1 - self.small) * near
            pm = self._pm(i, False)
            w, h = pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()
            r = QRectF(-pad * scale, mid + self._y(i) - here - h * scale / 2, w * scale, h * scale)
            src = QRectF(pm.rect())
            p.setOpacity(op * self.alpha)
            p.drawPixmap(r, pm, src)
            if near > 0.02:
                p.setOpacity(near * self.alpha)
                p.drawPixmap(r, self._pm(i, True), src)
        p.end()


# =========================================================================== « À suivre »
class _Next(Clickable):
    def __init__(self, stage):
        super().__init__("stagenext")
        self.stage, self.pos, self.tid = stage, -1, None
        h = QHBoxLayout(self)
        h.setContentsMargins(8, 5, 10, 5)
        h.setSpacing(11)
        self.cov = CoverView(None, 36, 6)
        h.addWidget(self.cov)
        v = QVBoxLayout()
        v.setSpacing(0)
        self.t, self.a = ElidedLabel("", "stagenexttitle"), ElidedLabel("", "stagenextsub")
        v.addWidget(self.t)
        v.addWidget(self.a)
        h.addLayout(v, 1)
        self.d = QLabel("")
        self.d.setObjectName("stagenextsub")
        h.addWidget(self.d)
        self.clicked.connect(lambda: stage.m.player.jump_to(self.pos))
        self.right_clicked.connect(lambda gp: self.tid and stage.m.track_menu([self.tid], gp))

    def glow_changed(self, k):
        self.cov.set_zoom(k)

    def set_track(self, t, pos):
        self.pos, self.tid = pos, t["id"]
        self.cov.setPixmap(gfx.track_cover(t, 36, 6))
        self.t.set_full(t.get("title") or "")
        self.a.set_full(t.get("artist") or "Artiste inconnu")
        self.d.setText(fmt_time(t.get("duration") or 0))


# =========================================================================== bandeau
class NowStage(QWidget):
    COVER = 220
    PAD = 24

    def __init__(self, main):
        super().__init__()
        self.m = main
        self._lines = []
        self._cols = self._cols_from = None
        self._mix, self._mix_t0 = 1.0, 0.0
        self._phase, self._shadow, self._mesh = 0.0, {}, (None, None)
        self._disc, self._turn, self._out = None, 0.0, 0.0      # vinyle : image, angle, sorti (0 à 1)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(self.COVER + 2 * self.PAD)
        h = QHBoxLayout(self)
        h.setContentsMargins(self.PAD, self.PAD, self.PAD, self.PAD)
        h.setSpacing(30)
        self.cover = QLabel()
        self.cover.setFixedSize(self.COVER, self.COVER)
        self.cover.setCursor(Qt.PointingHandCursor)
        self.cover.setToolTip(tr("Paroles en karaoké"))
        self.cover.mousePressEvent = lambda e: self.m.show_lyrics(False)
        h.addWidget(self.cover, 0, Qt.AlignTop)
        self.gap = QWidget()                             # la place du disque quand il sort
        self.gap.setFixedWidth(1)
        h.addWidget(self.gap)

        self.mid = v = QVBoxLayout()
        v.setSpacing(2)
        v.addStretch(0)
        self.kicker = ElidedLabel("", "stagekicker")
        v.addWidget(self.kicker)
        self.title = ElidedLabel("", "stagetitle")
        v.addWidget(self.title)
        self.artist = ArtistLabel("", "stageartist")
        self.artist.artist_clicked.connect(self.m.show_artist)
        v.addWidget(self.artist)
        v.addStretch(1)
        self.roll = LyricRoll(1, 23)
        v.addWidget(self.roll)
        # en pause : « Reprendre »
        self.pause_box = QWidget()
        pb = QHBoxLayout(self.pause_box)
        pb.setContentsMargins(0, 16, 0, 0)
        pb.setSpacing(14)
        self.resume = QPushButton("  Reprendre")
        self.resume.setObjectName("stageresume")
        self.resume.setIcon(gfx.icon("play", "#111111"))
        self.resume.setIconSize(QSize(15, 15))
        self.resume.setFixedHeight(36)
        self.resume.setCursor(Qt.PointingHandCursor)
        self.resume.clicked.connect(self.m.toggle_play)
        pb.addWidget(self.resume)
        self.at = ElidedLabel("", "stageartist")
        pb.addWidget(self.at, 1)
        v.addWidget(self.pause_box)
        v.addStretch(0)
        h.addLayout(v, 1)

        self.sep = QFrame()
        self.sep.setObjectName("stagesep")
        self.sep.setFixedWidth(1)
        h.addWidget(self.sep)
        self.side = QWidget()
        self.side.setFixedWidth(290)
        sv = QVBoxLayout(self.side)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(1)
        lab = QLabel(tr("À suivre").upper())
        lab.setObjectName("stagekicker")
        lab.setContentsMargins(8, 0, 0, 5)
        sv.addWidget(lab)
        self.nexts = [_Next(self) for _ in range(4)]
        for n in self.nexts:
            sv.addWidget(n)
        sv.addStretch()
        h.addWidget(self.side)

        self._timer = QTimer(self, interval=80, timeout=self._tick)
        self._spin = QTimer(self, interval=33, timeout=self._spin_tick)
        self._last = time.perf_counter()
        p = main.player
        p.track_changed.connect(self.set_track)
        p.position_changed.connect(self._on_pos)
        p.playing_changed.connect(lambda _on: self._sync_state())
        p.queue_changed.connect(self._fill_next)
        self.set_track(p.current)

    # ------------------------------------------------------------------ contenu
    def set_track(self, t):
        self.setVisible(bool(t))
        if not t:
            return
        from .karaoke import cover_color, palette_from_cover
        cols = palette_from_cover(t, cover_color(t, self.m.settings.colors["accent"]))
        if cols is not self._cols:
            self._cols_from = self._cols if self.isVisible() and motion() else None
            self._cols, self._mix = cols, 0.0 if self._cols_from else 1.0
            self._mix_t0 = time.perf_counter()
        self._disc = None
        self._paint_cover(t)
        self.title.set_full(t.get("title") or "")
        self.artist.set_artist(t.get("artist") or "", True)
        self._lines = cached_lines(t)
        self.roll.set_lines(self._lines)
        self.roll.set_time(self.m.player.mp.position() / 1000, jump=True)
        self._fill_next()
        self._sync_state()
        self.update()

    def _paint_cover(self, t):
        dpr = self.devicePixelRatioF()
        pm = QPixmap(gfx.track_cover(t, int(self.COVER * dpr), int(16 * dpr)))
        pm.setDevicePixelRatio(dpr)
        from .anim import crossfade_pixmap
        if self.isVisible() and self.cover.pixmap() and not self.cover.pixmap().isNull() and \
                self.cover.pixmap().size() == pm.size():
            crossfade_pixmap(self.cover, pm)
        else:
            self.cover.setPixmap(pm)

    def _sync_state(self):
        """Lecture : les paroles. Pause ou démarrage : « Reprendre », avec le moment où on s'est arrêté."""
        pl = self.m.player
        t = pl.current
        if not t:
            return
        on = pl.is_playing() or bool(getattr(pl, "_want_play", False))
        ctx = getattr(pl, "context", None)
        src = (self.m.lib.get_playlist(ctx) or {}).get("name", "") if ctx else ""
        self.kicker.set_full((tr("En lecture" if on else "En pause") + (f" · {src}" if src else "")).upper())
        ms = getattr(pl, "_resume_ms", None) or pl.mp.position()
        total = fmt_time(t.get("duration") or 0)
        self.at.set_full(f"{fmt_time(ms / 1000)} / {total}" if ms > 1000 else total)
        self.pause_box.setVisible(not on)
        self.roll.setVisible(on and bool(self._lines))
        full = on and bool(self._lines)
        # avec des paroles : titre en haut, paroles en bas ; sinon tout est centré
        self.mid.setStretch(0, 0 if full else 1)
        self.mid.setStretch(4, 1 if full else 0)
        self.mid.setStretch(self.mid.count() - 1, 0 if full else 1)
        self._sync_timer()

    def _fill_next(self):
        pl = self.m.player
        base = pl.index + 1
        got = []
        for k, tid in enumerate(pl.upcoming()[:12]):
            t = self.m.lib.get(tid)
            if t:
                got.append((t, base + k))
            if len(got) == len(self.nexts):
                break
        for i, n in enumerate(self.nexts):
            n.setVisible(i < len(got))
            if i < len(got):
                n.set_track(*got[i])
        self._has_next = bool(got)
        self._fit_side()

    def _fit_side(self):
        on = self.width() >= 860 and getattr(self, "_has_next", False)
        self.gap.setFixedWidth(max(1, self._reach() - 12 if self.vinyl() else 1))
        self.side.setVisible(on)
        self.sep.setVisible(on)

    def _on_pos(self, ms):
        if self._lines and self.isVisible():
            self.roll.set_time(ms / 1000)

    # ------------------------------------------------------------------ vinyle
    def vinyl(self):
        from .fx import STATE
        return bool(STATE.get("vinyl", True))

    def restyle(self):
        """Réglage « vinyle » changé."""
        self._fit_side()
        self._sync_timer()
        self.update()

    def _reach(self):
        """De combien le disque dépasse de la pochette, tout sorti."""
        return round(self.COVER * (0.42 if self.width() >= 1040 else 0.24)) if self.vinyl() else 0

    def _disc_rect(self):
        c, d = self.cover.geometry(), self.COVER - 14
        out = self._reach() * (0.35 + 0.65 * self._out)      # en pause, il dépasse encore un peu
        return QRectF(c.right() + 1 + out - d, c.y() + 7, d, d)

    def _spin_tick(self):
        now = time.perf_counter()
        dt = min(0.1, now - self._spin_last)
        self._spin_last = now
        if self.m.isMinimized():
            return
        goal = 1.0 if self.m.player.is_playing() else 0.0
        self._out += (goal - self._out) * min(1.0, dt * 5)
        if abs(goal - self._out) < 0.004:
            self._out = goal
        self._turn = (self._turn + 80 * dt * self._out) % 360      # il ralentit en rentrant
        self.update(self._disc_rect().adjusted(-60, -6, 60, 10).toAlignedRect())
        if self._out == goal == 0.0:
            self._spin.stop()

    def _paint_disc(self, p):
        if not self.vinyl():
            return
        r, dpr = self._disc_rect(), self.devicePixelRatioF()
        if self._disc is None:
            self._disc = vinyl_pixmap(self.m.player.current, r.width(), dpr)
        p.save()
        c = self.cover.geometry()
        p.setClipRect(QRectF(c.right() - 14, 0, self.width(), self.height()), Qt.IntersectClip)
        p.setPen(Qt.NoPen)
        for i in range(1, 7):
            p.setBrush(QColor(0, 0, 0, 16))
            p.drawEllipse(r.adjusted(-i, -i + 3, i, i + 3))
        p.translate(r.center())
        p.save()
        p.rotate(self._turn)
        b = QRectF(-r.width() / 2, -r.height() / 2, r.width(), r.height())
        p.drawPixmap(b, self._disc, QRectF(self._disc.rect()))
        p.restore()
        g = QConicalGradient(0, 0, 35)                   # les reflets, eux, ne tournent pas
        for at, a in ((0, 34), (0.09, 0), (0.41, 0), (0.5, 34), (0.59, 0), (0.91, 0), (1, 34)):
            g.setColorAt(at, QColor(255, 255, 255, a))
        p.setBrush(g)
        p.drawEllipse(b)
        p.restore()

    # ------------------------------------------------------------------ fond vivant
    def _sync_timer(self):
        run = self.isVisible() and motion() and (self.m.player.is_playing() or self._mix < 1)
        if run and not self._timer.isActive():
            self._last = time.perf_counter()
            self._timer.start()
        elif not run:
            self._timer.stop()
        if not motion():
            self._out = 1.0 if self.m.player.is_playing() else 0.0
        goal = 1.0 if self.m.player.is_playing() else 0.0
        if self.isVisible() and motion() and self.vinyl() and (goal or self._out > 0):
            if not self._spin.isActive():
                self._spin_last = time.perf_counter()
                self._spin.start()
        else:
            self._spin.stop()

    def _tick(self):
        now = time.perf_counter()
        if self.m.isMinimized():
            return
        self._phase += min(0.2, now - self._last)
        self._last = now
        if self._mix < 1:
            self._mix = min(1.0, (now - self._mix_t0) / 0.9)
        self.update()
        self._sync_timer()

    def showEvent(self, e):
        super().showEvent(e)
        self._sync_state()

    def hideEvent(self, e):
        self._timer.stop()
        self._spin.stop()
        self._mix = 1.0
        super().hideEvent(e)

    def paintEvent(self, _e):
        from .karaoke import blend_colors, mesh_image
        if not self._cols:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(r, 18, 18)
        p.setClipPath(path)
        cols = blend_colors(self._cols_from, self._cols, self._mix)
        key = (self._phase, self._mix, self.width(), self.height(), cols[0].rgb(), cols[-1].rgb())
        if self._mesh[0] != key:                       # entre deux images du fond, seul le disque bouge
            self._mesh = (key, mesh_image(cols, self.width(), self.height(), self._phase))
        p.drawImage(r, self._mesh[1])
        g = QLinearGradient(0, 0, r.width(), 0)        # un peu plus sombre à droite, sous la liste
        g.setColorAt(0.35, QColor(8, 8, 12, 0))
        g.setColorAt(1, QColor(8, 8, 12, 70))
        p.fillRect(r, g)
        key = self.COVER
        if key not in self._shadow:
            self._shadow[key] = soft_shadow(self.COVER, 16, 26, 12)
        pm, pad = self._shadow[key]
        self._paint_disc(p)
        c = self.cover.geometry()
        p.drawPixmap(QRectF(c.x() - pad, c.y() - pad, self.COVER + 2 * pad, self.COVER + 2 * pad + 12), pm,
                     QRectF(pm.rect()))
        p.end()

    def resizeEvent(self, e):
        """Fenêtre étroite : pochette plus petite, « À suivre » s'efface, les paroles gardent leur place."""
        size = 220 if self.width() >= 700 else 168
        if size != self.COVER:
            self.COVER = size
            self._disc = None
            self.cover.setFixedSize(size, size)
            self.setFixedHeight(size + 2 * self.PAD)
            self.roll.set_px(23 if size > 200 else 19)
            t = self.m.player.current
            if t:
                self._paint_cover(t)
        self._fit_side()
        super().resizeEvent(e)
