"""Refonte « lecteur au centre » : le son en cours en grand en haut de l'Accueil (pochette, titre, artiste et trois
lignes de paroles synchronisées quand elles sont en cache). Clic sur la pochette : paroles en karaoké."""
import json

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QRadialGradient
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from . import graphics as gfx
from .i18n import tr
from .widgets import ArtistLabel, ElidedLabel


class NowStage(QWidget):
    COVER = 260

    def __init__(self, main):
        super().__init__()
        self.m = main
        self._glow = QColor(main.settings.colors["accent"])
        self._lines, self._key, self._cur = [], None, -2
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(self.COVER + 48)
        h = QHBoxLayout(self)
        h.setContentsMargins(24, 24, 24, 24)
        h.setSpacing(40)
        self.cover = QLabel()
        self.cover.setFixedSize(self.COVER, self.COVER)
        self.cover.setCursor(Qt.PointingHandCursor)
        self.cover.setToolTip(tr("Paroles en karaoké"))
        self.cover.mousePressEvent = lambda e: self.m.show_lyrics(False)
        sh = QGraphicsDropShadowEffect(self.cover)
        sh.setBlurRadius(60)
        sh.setOffset(0, 24)
        sh.setColor(QColor(0, 0, 0, 140))
        self.cover.setGraphicsEffect(sh)
        h.addWidget(self.cover)
        v = QVBoxLayout()
        v.setSpacing(4)
        v.addStretch()
        self.kicker = ElidedLabel("", "stagekicker")
        v.addWidget(self.kicker)
        v.addSpacing(4)
        self.title = ElidedLabel("", "stagetitle")
        v.addWidget(self.title)
        self.artist = ArtistLabel("", "stageartist")
        self.artist.artist_clicked.connect(self.m.show_artist)
        v.addWidget(self.artist)
        v.addSpacing(18)
        self.lyr = []
        for i in range(3):
            lb = ElidedLabel("", "stagelyric" if i != 1 else "stagelyriccur")
            self.lyr.append(lb)
            v.addWidget(lb)
        glow = QGraphicsDropShadowEffect(self.lyr[1])      # lueur des paroles : toujours blanche
        glow.setBlurRadius(22)
        glow.setOffset(0, 0)
        glow.setColor(QColor(255, 255, 255, 110))
        self.lyr[1].setGraphicsEffect(glow)
        v.addStretch()
        h.addLayout(v, 1)
        main.player.track_changed.connect(self.set_track)
        main.player.position_changed.connect(self._on_pos)
        self.set_track(main.player.current)

    # ------------------------------------------------------------------ contenu
    def set_track(self, t):
        self.setVisible(bool(t))
        if not t:
            return
        try:
            from .karaoke import cover_color
            self._glow = QColor(cover_color(t, self.m.settings.colors["accent"]))
        except Exception:
            self._glow = QColor(self.m.settings.colors["accent"])
        self.cover.setPixmap(gfx.track_cover(t, self.COVER, 22))
        src = ""
        ctx = getattr(self.m.player, "context", None)
        if ctx:
            pl = self.m.lib.get_playlist(ctx)
            src = pl["name"] if pl else ""
        self.kicker.set_full((tr("En lecture") + (f" · {src}" if src else "")).upper())
        self.title.set_full(t.get("title") or "")
        self.artist.set_artist(t.get("artist") or "", True)
        self._load_lines(t)
        self._cur = -2
        self._on_pos(self.m.player.mp.position())
        self.update()

    def _load_lines(self, t):
        self._lines = []
        try:
            from . import lyrics as L
            f = L.CACHE_DIR / f"{t['id']}.json"
            if f.exists():
                d = json.loads(f.read_text(encoding="utf-8"))
                title = (t.get("query") or {}).get("title") or t.get("title", "")
                off = float(d.get("_offset", 0.0))
                lines = L.parse(d.get("syncedLyrics"), t.get("duration") or 0, d.get("duration") or 0, title,
                                rescale=bool(d.get("_rescale")))
                self._lines = [(ln.start - off, ln.text) for ln in lines if ln.text.strip() and not ln.dots]
        except Exception:
            self._lines = []
        for lb in self.lyr:
            lb.setVisible(bool(self._lines))

    def _on_pos(self, ms):
        if not self._lines or not self.isVisible():
            return
        sec = ms / 1000
        i = -1
        for k, (a, _txt) in enumerate(self._lines):
            if a <= sec:
                i = k
            else:
                break
        if i == self._cur:
            return
        self._cur = i
        for j, lb in enumerate(self.lyr):
            k = i - 1 + j
            lb.set_full(self._lines[k][1] if 0 <= k < len(self._lines) else "")

    def showEvent(self, e):
        super().showEvent(e)
        if self.m.player.current and self.m.player.current.get("id") != getattr(self, "_shown_id", None):
            self._shown_id = self.m.player.current.get("id")

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        g = QRadialGradient(QPointF(24 + self.COVER / 2, r.height() / 2), r.height() * 0.62)
        c = QColor(self._glow)
        c.setAlpha(60)
        g.setColorAt(0, c)
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(r, g)
        p.end()

    def resizeEvent(self, e):
        """Fenêtre étroite : pochette plus petite, les paroles gardent leur place."""
        size = 260 if self.width() >= 900 else 180
        if size != self.cover.width():
            self.COVER = size
            self.cover.setFixedSize(size, size)
            self.setFixedHeight(max(size + 48, self.layout().sizeHint().height()))   # le texte ne se fait jamais couper
            t = self.m.player.current
            if t:
                self.cover.setPixmap(gfx.track_cover(t, size, 22 if size > 200 else 16))
        super().resizeEvent(e)
