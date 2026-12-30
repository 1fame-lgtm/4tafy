"""Blind test : un extrait, quatre réponses, quinze secondes. La pochette devient nette avec le temps.

Seul ou jusqu'à quatre sur le même PC, chacun son tour. Les extraits passent par leur propre lecteur : la musique en
cours est mise en pause et ta file d'attente ne bouge pas. Touches 1 à 4 pour répondre, Entrée pour continuer."""
import os
import random
import time

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from . import graphics as gfx, profiles, success
from .i18n import tr
from .success import _font
from .sync_core import song_key

SECONDS = 15
SHOW = 2.8                 # secondes pendant lesquelles la réponse reste affichée
PLAYERS = 4


def pick_rounds(tracks, count, rnd=random):
    """→ [(son, [4 réponses mélangées])] ; jamais deux fois le même titre, dans le jeu comme dans les réponses."""
    pool, seen = [], set()
    for t in rnd.sample(tracks, len(tracks)):
        k = song_key(t.get("title"), t.get("artist"))
        if k not in seen and (t.get("title") or "").strip():
            seen.add(k)
            pool.append(t)
    if len(pool) < 4:
        return []
    out = []
    for t in pool[:count]:
        rest = [x for x in pool if x is not t]
        same = [x for x in rest if x.get("artist") == t.get("artist")]     # un piège : un autre son du même artiste
        wrong = rnd.sample(same, 1) if same else []
        wrong += rnd.sample([x for x in rest if x not in wrong], 3 - len(wrong))
        ans = [t, *wrong]
        rnd.shuffle(ans)
        out.append((t, ans))
    return out


def points(left):
    return 50 + int(round(10 * max(0.0, left)))


class _Disc(QWidget):
    """Le temps qui reste, sur la pochette floue."""

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setMinimumSize(200, 220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._pm, self._key = None, None

    def paintEvent(self, _e):
        g, c = self.page, self.page.m.settings.colors
        t = g.track
        if t is None:
            return
        text = QColor(c["text"])
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        side = min(self.width() - 16, self.height() - 46, 380)
        r = QRectF((self.width() - side) / 2, (self.height() - side - 34) / 2, side, side)
        k = 1.0 if g.answered else min(1.0, g.elapsed() / SECONDS)
        ring = QColor(text)
        ring.setAlpha(36)
        p.setPen(QPen(ring, 6))
        p.drawEllipse(r.adjusted(4, 4, -4, -4))
        left = max(0.0, SECONDS - g.elapsed()) if not g.answered else g.left
        p.setPen(QPen(text, 6, Qt.SolidLine, Qt.RoundCap))
        if left > 0:
            p.drawArc(r.adjusted(4, 4, -4, -4), 90 * 16, -int(360 * 16 * left / SECONDS))
        n = 0 if g.answered else 3 + int(44 * k ** 2.2)           # pochette réduite à n points puis agrandie : du flou
        if self._key != (t["id"], n):
            cov = gfx.track_cover(t, 400, 0)
            if n:
                small = cov.scaled(n, n, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                cov = small.scaled(n * 6, n * 6, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self._pm, self._key = cov, (t["id"], n)
        inner = r.adjusted(18, 18, -18, -18)
        path = QPainterPath()
        path.addEllipse(inner)
        p.setClipPath(path)
        p.drawPixmap(inner, self._pm, QRectF(self._pm.rect()))
        if not g.answered:
            p.fillRect(inner, QColor(10, 10, 16, 95))
        p.setClipping(False)
        if not g.answered:
            p.setPen(Qt.white)
            p.setFont(_font(self, side * 0.27, QFont.Bold))
            p.drawText(inner.adjusted(0, -side * 0.05, 0, -side * 0.05), Qt.AlignCenter, str(int(left + 0.999)))
            p.setFont(_font(self, max(12, side * 0.045), QFont.Medium))
            p.drawText(QRectF(inner.x(), inner.center().y() + side * 0.12, inner.width(), side * 0.1), Qt.AlignCenter,
                       tr("secondes"))
        p.setPen(QColor(c["subtext"]))
        f = _font(self, 13, QFont.Medium)
        p.setFont(f)
        p.drawText(QRectF(0, r.bottom() + 8, self.width(), 24), Qt.AlignCenter,
                   QFontMetricsF(f).elidedText(g.verdict() if g.answered else tr("La pochette devient nette avec le temps"),
                                               Qt.ElideRight, self.width()))


class _Answer(QAbstractButton):
    def __init__(self, page, i):
        super().__init__()
        self.page, self.i = page, i
        self.setMinimumHeight(58)
        self.setMaximumHeight(76)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.clicked.connect(lambda: page.answer(i))

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _e):
        g, c = self.page, self.page.m.settings.colors
        if self.i >= len(g.answers):
            return
        t = g.answers[self.i]
        good = g.answered and t is g.track
        bad = g.answered and g.choice == self.i and not good
        ink, sub = QColor(c["text"]), QColor(c["subtext"])
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        box = QColor(ink)
        box.setAlpha(255 if good else 34 if self.underMouse() and not g.answered or bad else 18)
        p.setPen(Qt.NoPen)
        p.setBrush(box)
        r = QRectF(self.rect())
        p.drawRoundedRect(r, 14, 14)
        if good:
            ink, sub = QColor(c["bg"]), QColor(c["bg"])
            sub.setAlpha(170)
        elif g.answered:
            p.setOpacity(0.85 if bad else 0.45)
        cy = r.center().y()
        num = QColor(ink)
        num.setAlpha(255 if good else 36)
        p.setBrush(num)
        p.drawRoundedRect(QRectF(16, cy - 14, 28, 28), 8, 8)
        p.setPen(QColor(c["text"]))
        p.setFont(_font(self, 13, QFont.Bold))
        p.drawText(QRectF(16, cy - 14, 28, 28), Qt.AlignCenter, str(self.i + 1))
        w = r.width() - 60 - 50
        f = _font(self, 15, QFont.DemiBold)
        p.setFont(f)
        p.setPen(ink)
        p.drawText(QRectF(60, cy - 21, w, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetricsF(f).elidedText(t.get("title") or "", Qt.ElideRight, w))
        f = _font(self, 12, QFont.Normal)
        p.setFont(f)
        p.setPen(sub)
        p.drawText(QRectF(60, cy + 2, w, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetricsF(f).elidedText(t.get("artist") or tr("Artiste inconnu"), Qt.ElideRight, w))
        if good or bad:
            pm = gfx.icon("check" if good else "close", ink.name()).pixmap(40, 40)
            p.drawPixmap(QRectF(r.right() - 38, cy - 10, 20, 20).toRect(), pm)


class _Scores(QWidget):
    """Une case par joueur ; celui qui joue est éclairé."""

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setFixedHeight(62)

    def paintEvent(self, _e):
        g, c = self.page, self.page.m.settings.colors
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        n = len(g.players)
        gap, w = 10, min(240.0, (self.width() - 10 * (max(1, n) - 1)) / max(1, n))
        for i, pl in enumerate(g.players):
            r = QRectF(i * (w + gap), 2, w, 58)
            box = QColor(c["text"])
            box.setAlpha(44 if i == g.turn and n > 1 else 18)
            p.setPen(Qt.NoPen)
            p.setBrush(box)
            p.drawRoundedRect(r, 14, 14)
            p.drawPixmap(QPointF(r.x() + 12, r.y() + 12), pl["pic"])
            tw = w - 68
            f = _font(self, 13, QFont.DemiBold)
            p.setFont(f)
            p.setPen(QColor(c["text"]))
            p.drawText(QRectF(r.x() + 56, r.y() + 9, tw, 18), Qt.AlignLeft | Qt.AlignVCenter,
                       QFontMetricsF(f).elidedText(pl["name"], Qt.ElideRight, tw))
            p.setFont(_font(self, 16, QFont.Bold))
            p.drawText(QRectF(r.x() + 56, r.y() + 27, tw, 22), Qt.AlignLeft | Qt.AlignVCenter, str(pl["score"]))


class _Dots(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setFixedHeight(16)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, _e):
        g = self.page
        n = len(g.rounds)
        if not n:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        step = min(16.0, (self.width() - 20) / n)
        d = min(7.0, step * 0.6)
        x = (self.width() - step * n - 12) / 2
        for i in range(n):
            col = QColor(g.m.settings.colors["text"])
            col.setAlpha(255 if i <= g.at else 60)
            p.setBrush(col)
            w = d + (12 if i == g.at else 0)
            p.drawRoundedRect(QRectF(x, 8 - d / 2, w, d), d / 2, d / 2)
            x += step + (12 if i == g.at else 0)


class BlindTestPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.m = main
        self.rounds, self.at, self.answers, self.track = [], 0, [], None
        self.players, self.turn = [], 0
        self.answered, self.choice, self.left = False, None, 0.0
        self._t0 = self._end = 0.0
        self.mp = None
        self.setFocusPolicy(Qt.StrongFocus)
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 4, 28, 18)
        self.pages = QStackedWidget()
        root.addWidget(self.pages)
        self.pages.addWidget(self._setup())
        self.pages.addWidget(self._game())
        self.pages.addWidget(self._results())
        self.timer = QTimer(self, interval=33, timeout=self._tick)
        main.player.playing_changed.connect(lambda on: self.stop() if on and self.running else None)

    # ------------------------------------------------------------------ écrans
    @staticmethod
    def _lab(text, name="sub", wrap=True):
        w = QLabel(text)
        w.setObjectName(name)
        w.setWordWrap(wrap)
        return w

    def _btn(self, text, fn, name="ghost"):
        b = QPushButton(text)
        b.setObjectName(name)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda: fn())
        return b

    def _setup(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        v.addWidget(self._lab("Blind test", "h1"))
        v.addWidget(self._lab("Un extrait de ta bibliothèque, quatre réponses, quinze secondes. Plus tu réponds vite, "
                              "plus tu marques de points."))
        v.addSpacing(10)
        v.addWidget(self._lab("Avec quels sons", "rowtitle"))
        self.source = QComboBox()
        self.source.setFixedWidth(320)
        v.addWidget(self.source)
        v.addSpacing(8)
        v.addWidget(self._lab("Nombre de manches", "rowtitle"))
        row = QHBoxLayout()
        self.count = QButtonGroup(self)
        for n in (5, 10, 20):
            b = QPushButton(str(n))
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(n == 10)
            self.count.addButton(b, n)
            row.addWidget(b)
        row.addStretch()
        v.addLayout(row)
        v.addSpacing(8)
        v.addWidget(self._lab("Joueurs, chacun son tour", "rowtitle"))
        row = QHBoxLayout()
        self.names = []
        for i in range(PLAYERS):
            e = QLineEdit()
            e.setPlaceholderText(f"Joueur {i + 1}")
            e.setMaxLength(18)
            e.setMaximumWidth(200)
            self.names.append(e)
            row.addWidget(e)
        row.addStretch()
        v.addLayout(row)
        self.warn = self._lab("", "small")
        v.addWidget(self.warn)
        v.addSpacing(4)
        self.go = self._btn("Commencer", self.start, "accent")
        self.go.setFixedWidth(180)
        v.addWidget(self.go)
        v.addStretch()
        return w

    def _game(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(self._lab("Blind test", "h2", False))
        self.dots = _Dots(self)
        top.addWidget(self.dots, 1)
        self.round_lbl = self._lab("", "rowtitle", False)
        top.addWidget(self.round_lbl)
        v.addLayout(top)
        mid = QHBoxLayout()
        mid.setSpacing(28)
        self.disc = _Disc(self)
        mid.addWidget(self.disc, 5)
        right = QVBoxLayout()
        right.setSpacing(9)
        self.ask = self._lab("Quel est ce son ?", "h1")
        right.addWidget(self.ask)
        right.addSpacing(4)
        self.btns = [_Answer(self, i) for i in range(4)]
        for b in self.btns:
            right.addWidget(b, 1)
        right.addStretch()
        mid.addLayout(right, 7)
        v.addLayout(mid, 1)
        foot = QHBoxLayout()
        foot.setSpacing(12)
        self.scores = _Scores(self)
        foot.addWidget(self.scores, 1)
        foot.addWidget(self._btn("Arrêter", self.stop))
        v.addLayout(foot)
        return w

    def _results(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        v.addStretch()
        self.win = self._lab("", "h1")
        self.win.setAlignment(Qt.AlignCenter)
        v.addWidget(self.win)
        self.table = self._lab("", "sub")
        self.table.setAlignment(Qt.AlignCenter)
        v.addWidget(self.table)
        v.addSpacing(8)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self._btn("Rejouer", self.start, "accent"))
        row.addWidget(self._btn("Changer les réglages", self.show_setup))
        row.addStretch()
        v.addLayout(row)
        v.addStretch()
        return w

    # ------------------------------------------------------------------ vie de la page
    @property
    def running(self):
        return self.pages.currentIndex() == 1

    def open(self):
        if self.running:
            return
        cur = self.source.currentData()
        self.source.clear()
        self.source.addItem(tr("Toute la bibliothèque"), "all")
        self.source.addItem(tr("Titres likés"), "liked")
        for pl in self.m.lib.playlists:
            self.source.addItem(pl["name"], pl["id"])
        self.source.setCurrentIndex(max(0, self.source.findData(cur)))
        if not self.names[0].text():
            self.names[0].setText(profiles.current()["name"][:18])
        self.show_setup()

    def show_setup(self):
        self.warn.setText("")
        self.pages.setCurrentIndex(0)

    def apply_theme(self):
        self.update()

    def hideEvent(self, e):
        super().hideEvent(e)
        if self.running and not self.isVisible() and not self.m.isMinimized():
            self.stop()

    # ------------------------------------------------------------------ partie
    def _tracks(self):
        key, lib = self.source.currentData(), self.m.lib
        ts = lib.liked_tracks() if key == "liked" else lib.playlist_tracks(key) if key not in ("all", None) \
            else lib.all_tracks()
        return [t for t in ts if t.get("path") and os.path.isfile(str(t["path"])) and (t.get("duration") or 0) >= 25]

    def start(self):
        self.rounds = pick_rounds(self._tracks(), self.count.checkedId())
        if not self.rounds:
            self.pages.setCurrentIndex(0)
            return self.warn.setText(tr("Il faut au moins 4 sons différents. Choisis une autre liste."))
        names = [n for n in (e.text().strip() for e in self.names) if n] or [profiles.current()["name"]]
        me, dpr = profiles.current(), self.devicePixelRatioF()
        self.players = [{"name": n, "score": 0, "good": 0, "played": 0, "pic": profiles.avatar(
            me if n == me["name"] else {"id": "bt" + n, "name": n, "photo": ""}, 34, dpr)} for n in names]
        if self.m.player.is_playing():
            self.m.toggle_play()
        if self.mp is None:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
            from . import audio_out
            self.mp, self.out = QMediaPlayer(self), QAudioOutput(self)
            audio_out.bind(self.out)
            self.mp.setAudioOutput(self.out)
            self.mp.mediaStatusChanged.connect(self._loaded)
        self.at = -1
        self.pages.setCurrentIndex(1)
        self.setFocus()
        self.timer.start()
        self._next()

    def _next(self):
        self.at += 1
        if self.at >= len(self.rounds):
            return self._finish()
        self.track, self.answers = self.rounds[self.at]
        self.turn = self.at % len(self.players)
        self.answered, self.choice, self.left = False, None, 0.0
        self.ask.setText(tr("Quel est ce son ?") if len(self.players) == 1 else
                         tr(f"À toi, {self.players[self.turn]['name']}"))
        self.round_lbl.setText(tr(f"Manche {self.at + 1} sur {len(self.rounds)}"))
        dur = self.track["duration"]
        self._seek = int(1000 * random.uniform(0.2, max(0.21, min(0.6, 1 - (SECONDS + 5) / dur))) * dur)
        self._t0 = time.monotonic() + 0.4                   # le temps d'ouvrir le fichier
        self.out.setVolume(self.m.player.effective_volume())
        self.mp.setSource(QUrl.fromLocalFile(str(self.track["path"])))
        self.mp.play()
        for b in (*self.btns, self.disc, self.scores, self.dots):
            b.update()

    def _loaded(self, status):
        from PySide6.QtMultimedia import QMediaPlayer
        if status in (QMediaPlayer.LoadedMedia, QMediaPlayer.BufferedMedia) and self._seek:
            self.mp.setPosition(self._seek)
            self._seek = 0
            if not self.answered:
                self._t0 = time.monotonic()

    def elapsed(self):
        return max(0.0, time.monotonic() - self._t0)

    def _tick(self):
        if not self.answered:
            if self.elapsed() >= SECONDS:
                return self.answer(None)
            self.disc.update()
        elif time.monotonic() >= self._end:
            self._next()

    def answer(self, i):
        if self.answered or not self.running or i is not None and i >= len(self.answers):
            return
        self.left = max(0.0, SECONDS - self.elapsed()) if i is not None else 0.0
        self.answered, self.choice = True, i
        pl = self.players[self.turn]
        pl["played"] += 1
        if self.right():
            pl["score"] += points(self.left)
            pl["good"] += 1
        self._end = time.monotonic() + SHOW
        for b in (*self.btns, self.disc, self.scores):
            b.update()

    def right(self):
        return self.choice is not None and self.answers[self.choice] is self.track

    def verdict(self):
        if self.right():
            return tr("Bien joué") + f"  +{points(self.left)}"
        return tr("Temps écoulé") if self.choice is None else tr("Raté")

    def _finish(self):
        self._silence()
        order = sorted(self.players, key=lambda p: -p["score"])
        if len(order) == 1:
            p = order[0]
            self.win.setText(tr(f"{p['score']} points"))
            self.table.setText(tr(f"{p['good']} bonne(s) réponse(s) sur {p['played']}"))
        else:
            tie = order[0]["score"] == order[1]["score"]
            self.win.setText(tr("Égalité") if tie else tr(f"{order[0]['name']} gagne"))
            self.table.setText("\n".join(f"{i + 1}.  {p['name']}   {p['score']}   ({p['good']}/{p['played']})"
                                         for i, p in enumerate(order)))
        solo = self.players[0]
        if len(self.players) == 1 and solo["played"] >= 10:
            success.record("blind", int(10 * solo["good"] / solo["played"]))
        self.pages.setCurrentIndex(2)

    def _silence(self):
        self.timer.stop()
        if self.mp is not None:
            self.mp.stop()
            self.mp.setSource(QUrl())                       # rend le fichier

    def stop(self):
        self._silence()
        self.track = None
        self.show_setup()

    # ------------------------------------------------------------------ clavier
    def event(self, e):
        if e.type() == QEvent.ShortcutOverride and self.running and e.key() in (
                Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape, Qt.Key_1, Qt.Key_2, Qt.Key_3, Qt.Key_4):
            e.accept()                                      # espace ne relance pas la musique en pleine partie
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        k = e.key()
        if self.running and k in (Qt.Key_1, Qt.Key_2, Qt.Key_3, Qt.Key_4):
            self.answer(k - Qt.Key_1)
        elif self.running and e.text() in ("&", "é", '"', "'"):    # chiffres d'un clavier AZERTY, sans Maj
            self.answer("&é\"'".index(e.text()))
        elif self.running and self.answered and k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self._next()
        elif self.running and k == Qt.Key_Escape:
            self.stop()
        else:
            super().keyPressEvent(e)


def tile_pixmap(icon, c1, c2, size=64):
    """Vignette de l'accueil : une icône blanche sur un dégradé."""
    from PySide6.QtGui import QLinearGradient
    n = size * 2
    pm = QPixmap(n, n)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, n, n)
    g.setColorAt(0, QColor(c1))
    g.setColorAt(1, QColor(c2))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(QRectF(0, 0, n, n), 12, 12)
    p.drawPixmap(QPointF(size / 2, size / 2), gfx.icon(icon, "#ffffff", size).pixmap(size, size))
    p.end()
    pm.setDevicePixelRatio(2)
    return pm
