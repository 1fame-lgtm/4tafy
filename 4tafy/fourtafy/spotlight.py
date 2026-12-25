"""Recherche au centre de l'écran (Ctrl+K) : un champ, le meilleur résultat en grand, les autres à droite.

Cherche dans ta bibliothèque : titres, artistes, paroles, playlists. La dernière ligne cherche les mêmes mots en
ligne. Flèches pour choisir, Entrée pour lancer, Échap pour fermer."""
from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath
from PySide6.QtWidgets import QLineEdit, QWidget

from . import graphics as gfx
from .i18n import tr
from .matcher import norm
from .stage_view import motion
from .widgets import artist_names, fmt_time

ROW, HEAD = 46, 28


def search_library(m, query):
    """[(sorte, éléments)] : titres, paroles, artistes et playlists qui correspondent, les plus écoutés d'abord."""
    q = norm(query)
    tracks = m.lib.all_tracks()
    if not q:
        top = sorted((t for t in tracks if t.get("plays")), key=lambda t: -t["plays"])[:7]
        return [("top", top or tracks[:7])] if tracks else []
    words, hits, artists = q.split(), [], {}
    for t in tracks:
        title, artist = norm(t["title"]), norm(t["artist"])
        if all(w in title or w in artist for w in words):
            rank = 0 if title.startswith(q) else 1 if q in title else 2 if artist.startswith(q) else 3
            hits.append((rank, -t.get("plays", 0), t))
        for name in artist_names(t["artist"]):
            if q in norm(name):
                artists[name] = artists.get(name, 0) + 1 + t.get("plays", 0)
    hits.sort(key=lambda x: x[:2])
    found = [t for _r, _p, t in hits[:5]]
    have = {t["id"] for _r, _p, t in hits}
    said = [(m.lib.get(tid), line) for tid, line in m.lyrics_index.find(query).items() if tid not in have]
    names = sorted(artists, key=lambda n: (not norm(n).startswith(q), -artists[n]))[:2]
    pls = [p for p in m.lib.playlists if q in norm(p["name"])][:3]
    out = [("tracks", found), ("lyrics", [x for x in said if x[0]][:3]), ("artists", names), ("playlists", pls)]
    return [(k, v) for k, v in out if v]


class Spotlight(QWidget):
    TITLES = {"top": "Tes plus écoutés", "tracks": "Titres", "lyrics": "Dans les paroles", "artists": "Artistes",
              "playlists": "Playlists"}

    def __init__(self, main):
        super().__init__(main)
        self.m = main
        self.rows, self.sel, self._scroll = [], 0, 0      # rows : ("head", texte) ou (sorte, élément)
        self._k, self._back = 0.0, None
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.edit = QLineEdit(self)
        self.edit.setFrame(False)
        self.edit.setPlaceholderText("Chercher un titre, un artiste, des paroles…")
        c = main.settings.colors
        self.edit.setStyleSheet(f"QLineEdit {{ background: transparent; border: none; color: {c['text']}; padding: 0; "
                                f"font-size: 19px; font-weight: 600; }}")
        self.edit.textChanged.connect(self._search)
        self.edit.installEventFilter(self)
        self._backdrop()
        self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=170)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._fade)
        self._search("")
        self.setGeometry(main.rect())
        self.show()
        self.raise_()
        self.edit.setFocus()
        if motion():
            self._anim.start()
        else:
            self._fade(1.0)
        main.installEventFilter(self)

    def _backdrop(self):
        """La fenêtre derrière, floue : une seule image, faite à l'ouverture."""
        shot = self.m.grab()
        small = shot.scaled(QSize(max(1, shot.width() // 14), max(1, shot.height() // 14)), Qt.IgnoreAspectRatio,
                            Qt.SmoothTransformation)
        self._back = gfx.blurred(small, 3)

    def _fade(self, v):
        self._k = float(v)
        self.update()

    def leave(self):
        self.m.removeEventFilter(self)
        self.hide()
        self.close()

    # ------------------------------------------------------------------ contenu
    def _search(self, text):
        self.rows = []
        for kind, items in search_library(self.m, text):
            self.rows.append(("head", tr(self.TITLES[kind])))
            self.rows += [("tracks" if kind == "top" else kind, x) for x in items]
        if text.strip():
            self.rows.append(("head", tr("En ligne")))
            self.rows.append(("online", text.strip()))
        self.sel = next((i for i, r in enumerate(self.rows) if r[0] != "head"), -1)
        self._scroll = 0
        self.update()

    def _panel(self):
        w = min(780, self.width() - 40)
        h = min(500, self.height() - 60)
        return QRectF((self.width() - w) / 2, max(30.0, (self.height() - h) * 0.42), w, h)

    def _wide(self):
        return self._panel().width() >= 620

    def _list_rect(self):
        p = self._panel()
        x = 268 if self._wide() else 10
        return QRectF(p.x() + x, p.y() + 66, p.width() - x - 10, p.height() - 76)

    def _place(self):
        p = self._panel()
        self.edit.setGeometry(int(p.x() + 54), int(p.y() + 10), int(p.width() - 54 - 24), 40)

    def resizeEvent(self, e):
        self._place()
        super().resizeEvent(e)

    def _geo(self):
        """[(numéro, rectangle)] des lignes visibles."""
        r = self._list_rect()
        y, out = r.y() - self._scroll, []
        for i, (k, _x) in enumerate(self.rows):
            h = HEAD if k == "head" else ROW
            out.append((i, QRectF(r.x(), y, r.width(), h)))
            y += h
        self._total = y + self._scroll - r.y()
        return out

    # ------------------------------------------------------------------ dessin
    def _text(self, p, r, text, px, color, weight=QFont.Normal, align=Qt.AlignLeft):
        f = QFont(self.font())
        f.setPixelSize(px)
        f.setWeight(weight)
        p.setFont(f)
        p.setPen(QColor(color))
        p.drawText(r, align | Qt.AlignVCenter, QFontMetricsF(f).elidedText(text, Qt.ElideRight, r.width()))

    def paintEvent(self, _e):
        c, k = self.m.settings.colors, self._k
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        clip = QPainterPath()                            # la fenêtre a des coins ronds
        rad = 0 if self.m._filled() else 12
        g = 0 if self.m._filled() else self.m.bg.margin
        area = QRectF(self.m.bg.rect()).adjusted(g, g, -g, -g)
        clip.addRoundedRect(area, rad, rad)
        p.setClipPath(clip)
        p.setOpacity(k)
        p.drawPixmap(QRectF(self.rect()), self._back, QRectF(self._back.rect()))
        p.fillRect(self.rect(), QColor(0, 0, 0, 120))
        b = self._panel().translated(0, -10 * (1 - k))
        path = QPainterPath()
        path.addRoundedRect(b, 18, 18)
        p.setPen(Qt.NoPen)
        for i in range(1, 14):                           # ombre du panneau
            p.setBrush(QColor(0, 0, 0, 7))
            p.drawRoundedRect(b.adjusted(-i * 2, -i * 2 + 10, i * 2, i * 2 + 10), 18 + i, 18 + i)
        panel = QColor(c["panel"])
        panel.setAlpha(255)
        p.fillPath(path, panel)
        soft = QColor(c["text"])
        soft.setAlphaF(0.09)
        p.fillRect(QRectF(b.x(), b.y() + 58, b.width(), 1), soft)
        gfx.icon("search", c["subtext"]).paint(p, QRectF(b.x() + 20, b.y() + 20, 20, 20).toRect())
        if self._wide():
            self._preview(p, b, c)
        lst = self._list_rect().translated(0, -10 * (1 - k))
        p.save()
        p.setClipRect(lst, Qt.IntersectClip)
        for i, r in self._geo():
            if r.bottom() < lst.top() or r.top() > lst.bottom():
                continue
            self._row(p, i, r, c, soft)
        p.restore()
        p.end()

    def _row(self, p, i, r, c, soft):
        kind, x = self.rows[i]
        if kind == "head":
            return self._text(p, r.adjusted(8, 4, -8, 0), x.upper(), 11, c["subtext"], QFont.Bold)
        if i == self.sel:
            p.setPen(Qt.NoPen)
            p.setBrush(soft)
            p.drawRoundedRect(r.adjusted(0, 1, 0, -1), 9, 9)
        img = QRectF(r.x() + 7, r.y() + 6, 34, 34)
        title, sub, right = self._words(kind, x)
        pm = self._image(kind, x, 34)
        if pm is not None:
            p.drawPixmap(img, pm, QRectF(pm.rect()))
        else:
            gfx.icon("search" if kind == "online" else "person", c["subtext"]).paint(
                p, img.adjusted(8, 8, -8, -8).toRect())
        w = r.width() - 52 - (52 if right else 10)
        self._text(p, QRectF(r.x() + 52, r.y() + (5 if sub else 13), w, 20), title, 14, c["text"], QFont.DemiBold)
        if sub:
            self._text(p, QRectF(r.x() + 52, r.y() + 24, w, 17), sub, 12, c["subtext"])
        if right:
            self._text(p, QRectF(r.right() - 56, r.y(), 46, r.height()), right, 12, c["subtext"], align=Qt.AlignRight)

    def _words(self, kind, x):
        if kind == "tracks":
            return x["title"], x["artist"] or tr("Artiste inconnu"), fmt_time(x["duration"])
        if kind == "lyrics":
            return x[1], f"{x[0]['title']} • {x[0]['artist']}", ""
        if kind == "artists":
            return x, tr("Artiste"), ""
        if kind == "playlists":
            n = len(x["tracks"])
            return x["name"], tr(f"{n} titre{'s' * (n > 1)}"), ""
        return tr(f"Chercher « {x} » en ligne"), "", ""

    def _image(self, kind, x, size):
        dpr = self.devicePixelRatioF()
        s, rad = int(size * dpr), int((6 if size < 60 else 14) * dpr)
        if kind == "tracks":
            return gfx.track_cover(x, s, rad)
        if kind == "lyrics":
            return gfx.track_cover(x[0], s, rad)
        if kind == "playlists":
            return self.m.playlist_cover(x, s, rad)
        return None

    def _preview(self, p, b, c):
        """À gauche : ce qui est choisi, en grand."""
        if not 0 <= self.sel < len(self.rows):
            return
        kind, x = self.rows[self.sel]
        title, sub, _r = self._words(kind, x)
        if kind == "lyrics":
            title, sub = x[0]["title"], x[0]["artist"]
        size = min(218.0, b.height() - 58 - 150)
        r = QRectF(b.x() + 24, b.y() + 80, size, size)
        pm = self._image(kind, x, int(size))
        if pm is not None:
            p.drawPixmap(r, pm, QRectF(pm.rect()))
        else:
            soft = QColor(c["text"])
            soft.setAlphaF(0.07)
            p.setPen(Qt.NoPen)
            p.setBrush(soft)
            p.drawRoundedRect(r, 14, 14)
            gfx.icon("search" if kind == "online" else "person", c["subtext"]).paint(
                p, r.adjusted(size * .34, size * .34, -size * .34, -size * .34).toRect())
        y = r.bottom() + 12
        self._text(p, QRectF(b.x() + 24, y, 218, 24), title, 17, c["text"], QFont.Bold)
        if sub:
            self._text(p, QRectF(b.x() + 24, y + 24, 218, 18), sub, 13, c["subtext"])
        hint = {"artists": "Entrée : voir l'artiste", "playlists": "Entrée : ouvrir", "online": "Entrée : chercher"}
        self._text(p, QRectF(b.x() + 24, y + 48, 218, 18), tr(hint.get(kind, "Entrée : écouter")), 12, c["subtext"])

    # ------------------------------------------------------------------ choix
    def _move(self, d):
        i = self.sel + d
        while 0 <= i < len(self.rows) and self.rows[i][0] == "head":
            i += d
        if 0 <= i < len(self.rows):
            self.sel = i
            r, lst = dict(self._geo())[i], self._list_rect()
            if r.top() - HEAD < lst.top():
                self._scroll = max(0, self._scroll - (lst.top() - r.top() + HEAD))
            elif r.bottom() > lst.bottom():
                self._scroll += r.bottom() - lst.bottom()
            self.update()

    def _run(self, i):
        if not 0 <= i < len(self.rows) or self.rows[i][0] == "head":
            return
        kind, x = self.rows[i]
        m = self.m
        same = [r[1]["id"] for r in self.rows if r[0] == "tracks"]
        self.leave()
        if kind == "tracks":
            m.play_ids(same, same.index(x["id"]))
        elif kind == "lyrics":
            m.play_ids([x[0]["id"]], 0)
        elif kind == "artists":
            m.show_artist(x)
        elif kind == "playlists":
            m.open_playlist(x["id"])
        else:
            m.search_online(x)

    def eventFilter(self, o, e):
        if o is self.m:
            if e.type() == QEvent.Resize:
                self.setGeometry(self.m.rect())
            return False
        if e.type() == QEvent.ShortcutOverride:          # Échap, Espace… : la touche reste dans la recherche
            e.accept()
            return True
        if e.type() == QEvent.KeyPress:
            k = e.key()
            if k == Qt.Key_Escape or (k == Qt.Key_K and e.modifiers() & Qt.ControlModifier):
                self.leave()
                return True
            if k in (Qt.Key_Down, Qt.Key_Up):
                self._move(1 if k == Qt.Key_Down else -1)
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter):
                self._run(self.sel)
                return True
        return False

    def _row_at(self, pos):
        if not self._list_rect().contains(pos):
            return None
        return next((i for i, r in self._geo() if r.contains(pos) and self.rows[i][0] != "head"), None)

    def mouseMoveEvent(self, e):
        i = self._row_at(e.position())
        self.setCursor(Qt.PointingHandCursor if i is not None else Qt.ArrowCursor)
        if i is not None and i != self.sel:
            self.sel = i
            self.update()

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        i = self._row_at(e.position())
        if i is not None and e.button() == Qt.LeftButton:
            self._run(i)
        elif not self._panel().contains(e.position()):
            self.leave()

    def wheelEvent(self, e):
        self._geo()
        room = max(0.0, self._total - self._list_rect().height())
        self._scroll = max(0.0, min(room, self._scroll - e.angleDelta().y() * 0.5))
        self.update()
        e.accept()
