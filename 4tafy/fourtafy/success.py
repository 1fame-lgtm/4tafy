"""Succès et niveaux : ce que tu écoutes fait monter ton niveau et débloque des badges.

Niveau : passer du niveau N au suivant demande N heures d'écoute (2 = 1 h, 5 = 10 h, 10 = 45 h, 20 = 190 h).
Les heures viennent de stats.json (effet « Statistiques d'écoute »), sinon elles sont estimées d'après les écoutes.
Ce que 4tafy ne peut pas recalculer (blind test, clips, dates de déblocage) est dans PROFILE_DIR/succes.json."""
import datetime
import json
import math
import os
import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from . import config, graphics as gfx
from .i18n import tr
from .matcher import split_artists

# clé, nom, explication, objectif, icône, couleurs du badge
BADGES = [
    ("night", "Oiseau de nuit", "50 écoutes la nuit", 50, "moon", "#38bdf8", "#1e3a8a"),
    ("streak7", "7 jours d'affilée", "Une semaine sans pause", 7, "flame", "#fdba74", "#ea580c"),
    ("hours10", "10 heures", "Le début d'une histoire", 10, "history", "#93c5fd", "#4f46e5"),
    ("likes", "Cœur ouvert", "100 titres likés", 100, "heart_full", "#f9a8d4", "#be185d"),
    ("artists", "Explorateur", "50 artistes écoutés", 50, "person", "#5eead4", "#0f766e"),
    ("morning", "Lève-tôt", "50 écoutes le matin", 50, "sun", "#fde68a", "#d97706"),
    ("blind", "Oreille absolue", "10 bonnes réponses sur 10 au blind test", 10, "note", "#c4b5fd", "#6d28d9"),
    ("loop", "En boucle", "Le même son écouté 100 fois", 100, "repeat", "#86efac", "#15803d"),
    ("hours100", "100 heures", "Le temps passe vite", 100, "history", "#a5b4fc", "#4338ca"),
    ("marathon", "Marathon", "5 heures d'écoute dans la journée", 5, "play", "#fca5a5", "#b91c1c"),
    ("library", "Collectionneur", "500 sons dans la bibliothèque", 500, "library", "#7dd3fc", "#0369a1"),
    ("clip", "Réalisateur", "Un premier clip vidéo créé", 1, "cinema", "#f0abfc", "#a21caf"),
    ("streak30", "Un mois d'affilée", "30 jours sans pause", 30, "flame", "#fda4af", "#be123c"),
    ("playlists", "Bien rangé", "10 playlists", 10, "list", "#bef264", "#4d7c0f"),
    ("year", "Un an ensemble", "Un an depuis ton premier son", 365, "star", "#fde047", "#ca8a04"),
    ("hours1000", "1 000 heures", "Une vie en musique", 1000, "trophy", "#fcd34d", "#92400e"),
]


def level_of(hours):
    """→ (niveau, avancement 0..1 vers le suivant, heures restantes)"""
    n = 1
    while hours >= n * (n + 1) / 2:
        n += 1
    done = hours - n * (n - 1) / 2
    return n, done / n, n - done


def _read():
    try:
        d = json.loads((config.PROFILE_DIR / "succes.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(d):
    try:
        f = config.PROFILE_DIR / "succes.json"
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        pass


def record(key, value, add=False):
    """Compteurs que seuls le blind test et les clips connaissent (le meilleur résultat, ou une somme)."""
    d = _read()
    n = d.setdefault("n", {})
    n[key] = n.get(key, 0) + value if add else max(n.get(key, 0), value)
    _write(d)


def measure(lib):
    """Où en est chaque succès → {"hours", "streak", "level"…, "values": {clé: valeur}}"""
    from .wrapped import _days
    tracks = lib.all_tracks()
    per_day = {}
    for k, rec in _days().items():
        try:
            day = datetime.date.fromisoformat(k)
            per_day[day] = sum(v for v in rec.values() if isinstance(v, (int, float)))
        except (ValueError, AttributeError):
            continue
    total = max(sum(per_day.values()), sum((t.get("plays") or 0) * (t.get("duration") or 180) for t in tracks))
    on = sorted(d for d, s in per_day.items() if s >= 60)          # une minute suffit pour garder la série
    best = run = 0
    prev = None
    for d in on:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best, prev = max(best, run), d
    streak = run if prev and (datetime.date.today() - prev).days <= 1 else 0
    heard, slots = set(), {"nuit": 0, "matin": 0}
    for t in tracks:
        if t.get("plays"):
            heard.update(split_artists(t.get("artist")))
        for k in slots:
            slots[k] += (t.get("slots") or {}).get(k, 0)
    first = min([t["added"] for t in tracks if t.get("added")], default=time.time())
    n = _read().get("n", {})
    hours = total / 3600
    lvl, k, left = level_of(hours)
    return {"hours": hours, "streak": streak, "level": lvl, "progress": k, "left": left, "values": {
        "night": slots["nuit"], "morning": slots["matin"], "streak7": best, "streak30": best,
        "hours10": hours, "hours100": hours, "hours1000": hours, "likes": len(lib.liked_tracks()),
        "artists": len(heard), "blind": n.get("blind", 0), "clip": n.get("clip", 0),
        "loop": max((t.get("plays") or 0 for t in tracks), default=0),
        "marathon": max(per_day.values(), default=0) / 3600, "library": len(tracks),
        "playlists": len(lib.playlists), "year": max(0, (time.time() - first) / 86400)}}


class Watcher(QObject):
    """Regarde de temps en temps si un succès vient d'être débloqué, et le dit."""

    def __init__(self, main):
        super().__init__(main)
        self.m = main
        self._t = QTimer(self, interval=90000, timeout=self.check)
        self._t.start()
        QTimer.singleShot(20000, self.check)

    def check(self):
        s = measure(self.m.lib)
        d = _read()
        first = "done" not in d                   # première fois : ce qui est déjà gagné ne fait pas une pluie de messages
        done = d.setdefault("done", {})
        new = [b for b in BADGES if b[0] not in done and s["values"][b[0]] >= b[3]]
        up = d.get("level", s["level"]) < s["level"]
        if first or new or d.get("level") != s["level"]:
            for b in new:
                done[b[0]] = int(time.time())
            d["level"] = s["level"]
            _write(d)
        if new and not first:
            self.m.toast(tr("Succès débloqué :") + " " + tr(new[0][1]) + (f" (+{len(new) - 1})" if len(new) > 1 else ""))
        elif up and not first:
            self.m.toast(tr("Niveau") + f" {s['level']}")
        return s


def _font(w, px, weight):
    f = QFont(w.font())
    f.setPixelSize(int(px))
    f.setWeight(weight)
    return f


def fmt_left(h):
    m = max(1, math.ceil(h * 60))
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


class _Head(QWidget):
    """Photo entourée de l'avancement, niveau, et trois chiffres à droite."""

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setFixedHeight(132)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, _e):
        s, c = self.page.state, self.page.m.settings.colors
        if not s:
            return
        from . import profiles
        text, sub = QColor(c["text"]), QColor(c["subtext"])
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(6, 12, 104, 104)
        track = QColor(text)
        track.setAlpha(36)
        p.setPen(QPen(track, 6))
        p.drawEllipse(r)
        p.setPen(QPen(text, 6, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(r, 90 * 16, -int(360 * 16 * max(0.004, s["progress"])))
        p.drawPixmap(QPointF(r.x() + 10, r.y() + 10), profiles.avatar(profiles.current(), 84, self.devicePixelRatioF()))
        # chiffres à droite, puis le niveau dans la place qui reste
        cols = [(f"{int(s['hours'])} h", tr("écoutées")), (str(s["won"]), tr("succès")),
                (str(s["streak"]), tr("jours d'affilée"))]
        fb, fs = _font(self, 23, QFont.Bold), _font(self, 12, QFont.Medium)
        mb, ms = QFontMetricsF(fb), QFontMetricsF(fs)
        x = float(self.width() - 4)
        for big, small in reversed(cols):
            w = max(mb.horizontalAdvance(big), ms.horizontalAdvance(small)) + 6
            p.setFont(fb)
            p.setPen(text)
            p.drawText(QRectF(x - w, 38, w, 30), Qt.AlignCenter, big)
            p.setFont(fs)
            p.setPen(sub)
            p.drawText(QRectF(x - w, 68, w, 18), Qt.AlignCenter, small)
            x -= w + 24
        room = x - 134
        p.setPen(text)
        p.setFont(_font(self, 30, QFont.ExtraBold))
        p.drawText(QRectF(134, 32, room, 38), Qt.AlignLeft | Qt.AlignVCenter, tr("Niveau") + f" {s['level']}")
        f = _font(self, 14, QFont.Medium)
        p.setFont(f)
        p.setPen(sub)
        line = tr(f"Encore {fmt_left(s['left'])} avant le niveau {s['level'] + 1}")
        p.drawText(QRectF(134, 71, room, 40), Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, line)


class _Grid(QWidget):
    H, GAP = 196, 14

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def _cols(self):
        return max(2, min(5, int((self.width() + self.GAP) / 190)))

    def resizeEvent(self, _e):
        rows = math.ceil(len(BADGES) / self._cols())
        self.setFixedHeight(rows * (self.H + self.GAP))

    def paintEvent(self, e):
        s, c = self.page.state, self.page.m.settings.colors
        if not s:
            return
        n = self._cols()
        w = (self.width() - self.GAP * (n - 1)) / n
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        order = sorted(BADGES, key=lambda b: s["values"][b[0]] < b[3])        # gagnés d'abord
        for i, b in enumerate(order):
            r = QRectF((i % n) * (w + self.GAP), (i // n) * (self.H + self.GAP), w, self.H)
            if r.intersects(QRectF(e.rect())):
                self._badge(p, r, b, s["values"][b[0]], c)

    def _badge(self, p, r, b, value, c):
        _key, name, desc, goal, icon, c1, c2 = b
        won, text, sub = value >= goal, QColor(c["text"]), QColor(c["subtext"])
        box = QColor(text)
        box.setAlpha(22 if won else 11)
        p.setPen(Qt.NoPen)
        p.setBrush(box)
        p.drawRoundedRect(r, 16, 16)
        cx, cy, rad = r.center().x(), r.y() + 56, 36
        hexa = QPolygonF([QPointF(cx + rad * math.sin(k * math.pi / 3), cy - rad * math.cos(k * math.pi / 3))
                          for k in range(6)])
        g = QLinearGradient(cx - rad, cy - rad, cx + rad, cy + rad)
        if won:
            g.setColorAt(0, QColor(c1))
            g.setColorAt(1, QColor(c2))
        else:
            for at, a in ((0, 60), (1, 24)):
                q = QColor(text)
                q.setAlpha(a)
                g.setColorAt(at, q)
        path = QPainterPath()
        path.addPolygon(hexa)
        path.closeSubpath()
        pen = QPen(g, 9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)              # trait de la même couleur : coins ronds
        if won:
            p.setPen(pen)
            p.setBrush(g)
        else:
            p.setBrush(g)
        p.drawPath(path)
        ic = gfx.icon(icon, "#ffffff" if won else c["subtext"])
        p.drawPixmap(QRectF(cx - 14, cy - 14, 28, 28).toRect(), ic.pixmap(56, 56))
        inner = r.width() - 20
        f = _font(self, 14, QFont.DemiBold)
        p.setFont(f)
        p.setPen(text if won else sub)
        p.drawText(QRectF(r.x() + 10, r.y() + 106, inner, 20), Qt.AlignCenter,
                   QFontMetricsF(f).elidedText(tr(name), Qt.ElideRight, inner))
        f = _font(self, 12, QFont.Normal)
        p.setFont(f)
        p.setPen(sub)
        p.drawText(QRectF(r.x() + 10, r.y() + 127, inner, 32), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, tr(desc))
        if not won:
            bar = QRectF(r.x() + r.width() * 0.24, r.bottom() - 24, r.width() * 0.52, 4)
            p.setPen(Qt.NoPen)
            q = QColor(text)
            q.setAlpha(36)
            p.setBrush(q)
            p.drawRoundedRect(bar, 2, 2)
            k = min(1.0, value / goal)
            if k > 0:
                p.setBrush(text)
                p.drawRoundedRect(QRectF(bar.x(), bar.y(), max(4, bar.width() * k), 4), 2, 2)


class SuccessPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.m, self.state = main, None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        v = QVBoxLayout(inner)
        v.setContentsMargins(28, 0, 28, 20)
        v.setSpacing(12)
        self.head, self.grid = _Head(self), _Grid(self)
        v.addWidget(self.head)
        v.addWidget(self.grid)
        note = QLabel("Chaque niveau demande une heure d'écoute de plus que le précédent.")
        note.setObjectName("small")
        note.setWordWrap(True)
        v.addWidget(note)
        v.addStretch()
        area.setWidget(inner)
        lay.addWidget(area)

    def open(self):
        self.state = s = self.m.success.check()
        s["won"] = sum(s["values"][b[0]] >= b[3] for b in BADGES)
        self.head.update()
        self.grid.update()

    def apply_theme(self):
        self.head.update()
        self.grid.update()
