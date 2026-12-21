"""File d'attente en panneau à droite : elle glisse par-dessus la page, sans quitter ce que tu regardais.

- « En cours » puis « À suivre » (60 sons au plus, avec « Tout voir » pour la page complète) ;
- clic sur un son = on saute dessus ; clic droit = menu habituel du son ;
- se ferme avec la croix, Échap, ou un nouveau clic sur le bouton de la barre du bas.
"""
from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from . import graphics as gfx
from .i18n import tr
from .widgets import Clickable

WIDTH = 340
SHOWN = 60


def _fmt(sec):
    sec = int(sec or 0)
    return f"{sec // 60}:{sec % 60:02d}"


class _Row(Clickable):
    def __init__(self, main, track, pos, current=False):
        super().__init__("qrow")
        self.setFixedHeight(54)
        c = main.settings.colors
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 10, 6)
        lay.setSpacing(10)
        img = QLabel()
        img.setPixmap(gfx.track_cover(track, 40, 5))
        img.setFixedSize(40, 40)
        lay.addWidget(img)
        col = QVBoxLayout()
        col.setSpacing(0)
        fm = QFontMetrics(self.font())
        t = QLabel(fm.elidedText(track["title"], Qt.ElideRight, WIDTH - 150))
        t.setStyleSheet(f"color: {c['accent'] if current else c['text']}; font-weight: 600;")
        a = QLabel(fm.elidedText(track["artist"] or tr("Artiste inconnu"), Qt.ElideRight, WIDTH - 150))
        a.setObjectName("small")
        col.addWidget(t)
        col.addWidget(a)
        lay.addLayout(col, 1)
        d = QLabel(_fmt(track.get("duration")))
        d.setObjectName("small")
        lay.addWidget(d)
        self.setToolTip(f"{track['title']} — {track['artist']}" if track["artist"] else track["title"])
        if pos is not None:
            self.clicked.connect(lambda: main.player.jump_to(pos))
        self.right_clicked.connect(lambda gp, tid=track["id"]: main.track_menu([tid], gp))


class QueuePanel(QFrame):
    def __init__(self, main):
        super().__init__(main.main_panel)
        self.m = main
        self.setObjectName("queuepanel")
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.hide()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 8, 12)
        lay.setSpacing(6)
        head = QHBoxLayout()
        title = QLabel(tr("File d'attente"))
        title.setObjectName("h3")
        head.addWidget(title)
        head.addStretch()
        allb = QPushButton(tr("Tout voir"))
        allb.setObjectName("ghost")
        allb.setCursor(Qt.PointingHandCursor)
        allb.clicked.connect(lambda: (self.close_panel(), main.show_queue()))
        head.addWidget(allb)
        x = QPushButton()
        x.setObjectName("icon")
        x.setCursor(Qt.PointingHandCursor)
        x.setToolTip(tr("Fermer (Échap)"))
        x.setIconSize(QSize(16, 16))
        main.bind_icon(x, "close", "subtext")
        x.setIcon(gfx.icon("close", main.settings.colors["subtext"]))    # le thème est déjà appliqué
        x.clicked.connect(self.close_panel)
        head.addWidget(x)
        lay.addLayout(head)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        lay.addWidget(self.scroll, 1)
        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._closing = False
        self._anim.finished.connect(lambda: self._closing and self.hide())
        main.player.queue_changed.connect(self._maybe_refresh)
        main.player.track_changed.connect(lambda _t: self._maybe_refresh())
        main.main_panel.installEventFilter(self)

    # ------------------------------------------------------------------ contenu
    def _maybe_refresh(self):
        if self.isVisible():
            self.refresh()

    def refresh(self):
        p = self.m.player
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 6, 0)
        v.setSpacing(2)
        cur = p.current
        if cur:
            v.addWidget(self._section("En cours"))
            v.addWidget(_Row(self.m, cur, None, current=True))
        nxt = p.upcoming()
        start = p.index + 1 if p.index >= 0 else 0
        if nxt:
            v.addSpacing(8)
            v.addWidget(self._section("À suivre"))
            for k, tid in enumerate(nxt[:SHOWN]):
                t = self.m.lib.get(tid)
                if t:
                    v.addWidget(_Row(self.m, t, start + k))
            if len(nxt) > SHOWN:
                more = QLabel(f"+ {len(nxt) - SHOWN}")
                more.setObjectName("small")
                more.setContentsMargins(10, 6, 0, 0)
                v.addWidget(more)
        if not cur and not nxt:
            e = QLabel(tr("Rien à suivre. Lance une playlist ou un son."))
            e.setObjectName("sub")
            e.setWordWrap(True)
            e.setContentsMargins(8, 10, 8, 0)
            v.addWidget(e)
        v.addStretch()
        self.scroll.setWidget(box)

    @staticmethod
    def _section(text):
        lab = QLabel(tr(text))
        lab.setObjectName("section")
        lab.setContentsMargins(8, 4, 0, 2)
        return lab

    # ------------------------------------------------------------------ ouverture / fermeture
    def _target(self):
        mp = self.m.main_panel
        top = 52                                  # sous la barre du haut
        return QRectF(mp.width() - WIDTH - 10, top, WIDTH, max(120, mp.height() - top - 10))

    def toggle(self):
        self.close_panel() if self.isVisible() and not self._closing else self.open_panel()

    def _hidden_pos(self):
        return QPoint(self.m.main_panel.width() + 4, 52)

    def open_panel(self):
        r = self._target()
        self.setGeometry(int(r.x()), int(r.y()), int(r.width()), int(r.height()))
        self.refresh()
        self.show()
        self.raise_()
        self._anim.stop()
        self._closing = False
        self._anim.setStartValue(self._hidden_pos())
        self._anim.setEndValue(QPoint(int(r.x()), int(r.y())))
        self._anim.start()
        self.m.queue_btn_sync(True)

    def close_panel(self):
        if not self.isVisible():
            return
        self._anim.stop()
        self._closing = True
        self._anim.setStartValue(self.pos())
        self._anim.setEndValue(self._hidden_pos())
        self._anim.start()
        self.m.queue_btn_sync(False)

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Resize and self.isVisible() and self._anim.state() != QPropertyAnimation.Running:
            r = self._target()
            self.setGeometry(int(r.x()), int(r.y()), int(r.width()), int(r.height()))
        return False

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_panel()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _e):
        c = self.m.settings.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)
        bg = QColor(c["panel"])
        bg.setAlphaF(0.97)
        p.fillPath(path, bg)
        line = QColor(c["text"])
        line.setAlphaF(0.10)
        p.setPen(line)
        p.drawPath(path)
        p.end()
