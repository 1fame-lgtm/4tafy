"""Plugin intégré 4tafy : MINI-LECTEUR FLOTTANT — une petite fenêtre toujours au premier plan avec la pochette,
le titre et les boutons, pour piloter la musique sans revenir dans 4tafy."""
from PySide6.QtCore import QEvent, QPoint, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from fourtafy.plugins_builtin._live import live_panel_module

PLUGIN = {
    "id": "mini_lecteur",
    "name": "Mini-lecteur flottant",
    "type": "panel",
    "category": "direct",
    "version": "1.0",
    "author": "4tafy",
    "description": "Petite fenêtre toujours visible par-dessus les autres programmes (pochette, titre, lecture, "
                   "suivant, j'aime), déplaçable où tu veux. Peut s'ouvrir tout seul quand tu réduis 4tafy.",
}


class MiniWindow(QWidget):
    def __init__(self, api):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.api = api
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("4tafy — mini-lecteur")
        self.setFixedSize(340, 96)
        self._drag = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)
        self.cover = QLabel()
        self.cover.setFixedSize(64, 64)
        lay.addWidget(self.cover)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.title = QLabel()
        self.artist = QLabel()
        col.addWidget(self.title)
        col.addWidget(self.artist)
        btns = QHBoxLayout()
        btns.setSpacing(4)
        self.b_prev = self._btn(api.player.prev)
        self.b_play = self._btn(api.main.toggle_play)
        self.b_next = self._btn(lambda: api.player.next())
        self.b_like = self._btn(api.main._like_current)
        for b in (self.b_prev, self.b_play, self.b_next, self.b_like):
            btns.addWidget(b)
        btns.addStretch()
        self.b_close = self._btn(self.hide_by_user)
        self.b_close.setText("✕")
        btns.addWidget(self.b_close)
        col.addLayout(btns)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(3)
        col.addWidget(self.bar)
        lay.addLayout(col, 1)
        self.on_close = None
        p = api.player
        p.track_changed.connect(self.refresh)
        p.playing_changed.connect(lambda _x: self.refresh())
        p.position_changed.connect(self._pos)
        self.refresh()

    def _btn(self, fn):
        b = QPushButton()
        b.setFixedSize(28, 28)
        b.setIconSize(QSize(18, 18))
        b.setCursor(Qt.PointingHandCursor)
        b.setFlat(True)
        b.clicked.connect(fn)
        b.clicked.connect(lambda: self.refresh())
        return b

    def refresh(self, *_):
        from fourtafy import graphics as gfx
        c = self.api.colors()
        t = self.api.player.current
        self.cover.setPixmap(gfx.track_cover(t, 64, 8))
        el = self.title.fontMetrics()
        self.title.setText(el.elidedText(t["title"] if t else "Rien en lecture", Qt.ElideRight, 220))
        self.artist.setText(el.elidedText((t["artist"] or "Artiste inconnu") if t else "4tafy", Qt.ElideRight, 220))
        self.title.setStyleSheet(f"color:{c['text']};font-weight:600;background:transparent")
        self.artist.setStyleSheet(f"color:{c['subtext']};font-size:12px;background:transparent")
        style = f"QPushButton{{border:none;border-radius:14px;background:transparent;color:{c['subtext']}}}" \
                f"QPushButton:hover{{background:{c['card']}}}"
        for b in (self.b_prev, self.b_play, self.b_next, self.b_like, self.b_close):
            b.setStyleSheet(style)
        self.b_prev.setIcon(gfx.icon("prev", c["text"]))
        self.b_next.setIcon(gfx.icon("next", c["text"]))
        self.b_play.setIcon(gfx.icon("pause" if self.api.player.is_playing() else "play", c["accent"]))
        liked = bool(t and t.get("liked"))
        self.b_like.setIcon(gfx.icon("heart_full" if liked else "heart", c["accent"] if liked else c["subtext"]))
        self.bar.setStyleSheet(f"QProgressBar{{background:{c['card']};border:none;border-radius:1px}}"
                               f"QProgressBar::chunk{{background:{c['accent']};border-radius:1px}}")
        self.update()

    def _pos(self, ms):
        d = self.api.player.mp.duration()
        self.bar.setRange(0, max(1, d))
        self.bar.setValue(ms)

    def paintEvent(self, e):
        c = self.api.colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(self.rect().adjusted(1, 1, -1, -1), 16, 16)
        bg = QColor(c["panel"])
        bg.setAlpha(245)
        p.fillPath(path, bg)
        p.setPen(QColor(255, 255, 255, 30))
        p.drawPath(path)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.api.save("pos", [self.x(), self.y()])

    def mouseDoubleClickEvent(self, e):
        m = self.api.main
        m.showNormal()
        m.raise_()
        m.activateWindow()

    def hide_by_user(self):
        self.hide()
        if self.on_close:
            self.on_close()


class MiniPanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.win = MiniWindow(api)
        self.win.on_close = lambda: self.show_box.setChecked(False)
        pos = api.load("pos")
        if pos:
            self.win.move(QPoint(*pos))
        else:
            geo = api.main.screen().availableGeometry()
            self.win.move(geo.right() - 360, geo.bottom() - 120)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        row = QHBoxLayout()
        self.show_box = QCheckBox("Afficher le mini-lecteur")
        self.show_box.toggled.connect(self._show)
        row.addWidget(self.show_box)
        row.addStretch()
        lay.addLayout(row)
        self.auto = QCheckBox("L'afficher automatiquement quand 4tafy est réduit (et le cacher au retour)")
        self.auto.setChecked(api.load("auto", True))
        self.auto.toggled.connect(lambda v: api.save("auto", v))
        lay.addWidget(self.auto)
        note = QLabel("Déplace-le en le faisant glisser. Double-clic dessus pour revenir dans 4tafy.")
        note.setObjectName("small")
        lay.addWidget(note)
        api.main.installEventFilter(self)
        if api.load("shown", False):
            self.show_box.setChecked(True)

    def _show(self, on):
        self.api.save("shown", on)
        if on:
            self.win.refresh()
            self.win.show()
        else:
            self.win.hide()

    def eventFilter(self, obj, e):
        if e.type() == QEvent.WindowStateChange and self.auto.isChecked() and not self.show_box.isChecked():
            if obj.isMinimized():
                self.win.refresh()
                self.win.show()
            else:
                self.win.hide()
        return False

    def shutdown(self):
        self.api.main.removeEventFilter(self)
        self.win.hide()
        self.win.deleteLater()


panel, stop = live_panel_module(MiniPanel)
