"""4TAFY WRAPPED : ton bilan de l'année en une image à partager en story (1080 × 1920 : Snap, Insta, Discord).

Calculé à partir de stats.json (temps d'écoute de chaque son, jour par jour, compté par l'effet « Statistiques
d'écoute »). Sans statistiques pour l'année, le bilan est estimé d'après le nombre d'écoutes de chaque son."""
import datetime
import json
from collections import Counter

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QGuiApplication, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPixmap)
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from . import graphics as gfx
from .config import DATA_DIR  # noqa: F401
from . import config as _config
from .i18n import tr
from .themes import qcolor
from .widgets import artist_names

W, H = 1080, 1920
SIDE = 84


# =========================================================================== calcul
def _days():
    try:
        return json.loads((_config.PROFILE_DIR / "stats.json").read_text(encoding="utf-8")).get("days", {})
    except (OSError, ValueError, AttributeError):
        return {}


def years():
    """Années qui ont des statistiques (la plus récente d'abord), toujours avec l'année en cours."""
    ys = {int(k[:4]) for k in _days() if k[:4].isdigit()}
    ys.add(datetime.date.today().year)
    return sorted(ys, reverse=True)


def compute(lib, year):
    days = {k: v for k, v in _days().items() if k.startswith(f"{year}-") and isinstance(v, dict)}
    per_track = Counter()
    for rec in days.values():
        per_track.update({k: v for k, v in rec.items() if isinstance(v, (int, float))})
    source = "stats"
    if not any(lib.get(t) for t in per_track):
        source = "plays"                     # pas de statistiques : estimation d'après les écoutes
        per_track = Counter({t["id"]: t["plays"] * (t.get("duration") or 180)
                             for t in lib.all_tracks() if t.get("plays")})
    tracks = [(lib.get(tid), s) for tid, s in per_track.most_common() if lib.get(tid) and s > 0]
    per_artist, face = Counter(), {}
    for t, s in tracks:
        name = (artist_names(t.get("artist")) or [tr("Artiste inconnu")])[0]
        per_artist[name] += s
        face.setdefault(name, t)            # pochette du son le plus écouté de l'artiste
    per_day = {k: sum(v for v in rec.values() if isinstance(v, (int, float))) for k, rec in days.items()}
    best = max(per_day.items(), key=lambda kv: kv[1]) if per_day and source == "stats" else None
    total = sum(s for _t, s in tracks)
    return {
        "year": year, "source": source, "seconds": total, "minutes": int(round(total / 60)),
        "n_tracks": len(tracks), "n_artists": len(per_artist),
        "n_days": sum(1 for v in per_day.values() if v > 0) if source == "stats" else 0,
        "plays": sum(t.get("plays", 0) for t, _s in tracks),
        "top_tracks": tracks[:5],
        "top_artists": [(a, s, face[a]) for a, s in per_artist.most_common(5)],
        "best_day": best,
    }


def fmt_hours(seconds):
    h, m = int(seconds // 3600), int(seconds % 3600 // 60)
    return f"{h} h {m:02d}" if h else f"{m} min"


def _num(n):
    return f"{n:,}".replace(",", " ")    # 12 840 (espace fine insécable)


# =========================================================================== image
def _font(px, weight=QFont.Normal, spacing=0.0):
    f = QFont(QApplication.font().family())
    f.setPixelSize(int(px))
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


def _fit(text, px, weight, width, min_px=24):
    """Police la plus grande (≤ px) pour que le texte tienne dans `width`."""
    while px > min_px and QFontMetrics(_font(px, weight)).horizontalAdvance(text) > width:
        px -= 4
    return _font(px, weight)


def _text(p, rect, text, font, color, align=Qt.AlignLeft | Qt.AlignVCenter):
    """Texte sur une ligne, raccourci avec « … » s'il ne tient pas (jamais de débordement)."""
    p.setFont(font)
    p.setPen(color)
    p.drawText(rect, align, QFontMetrics(font).elidedText(text, Qt.ElideRight, int(rect.width())))


def _cover(p, track, x, y, size, radius, round_=False):
    pm = gfx.track_cover(track, size * 2, 0)
    path = QPainterPath()
    if round_:
        path.addEllipse(QRectF(x, y, size, size))
    else:
        path.addRoundedRect(QRectF(x, y, size, size), radius, radius)
    p.save()
    p.setClipPath(path)
    p.drawPixmap(QRectF(x, y, size, size), pm, QRectF(pm.rect()))
    p.restore()


def render(data, accent="#fa2d48"):
    img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor("#0b0b0f"))
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
    acc = QColor(accent)
    white = QColor("#ffffff")
    soft = qcolor("#ffffff", 0.72)
    faint = qcolor("#ffffff", 0.50)
    top = data["top_tracks"][0][0] if data["top_tracks"] else None

    # fond : la pochette du son de l'année, floutée et assombrie (sinon un dégradé de la couleur d'accent)
    if top is not None:
        bg = gfx.blurred(gfx.track_cover(top, 540, 0), 60).scaled(H, H, Qt.KeepAspectRatioByExpanding,
                                                                   Qt.SmoothTransformation)
        p.drawPixmap(QRectF((W - H) / 2, 0, H, H), bg, QRectF(bg.rect()))
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0.0, qcolor("#000000", 0.45 if top is not None else 0.0))
    g.setColorAt(0.45, qcolor("#000000", 0.70))
    g.setColorAt(1.0, qcolor("#000000", 0.92))
    if top is None:
        p.fillRect(QRectF(0, 0, W, H), QColor(acc.darker(260)))
    p.fillRect(QRectF(0, 0, W, H), g)
    inner = W - 2 * SIDE

    # en-tête : 4tafy · WRAPPED 2026
    logo = _font(46, QFont.Bold)
    p.setFont(logo)
    p.setPen(acc)
    p.drawText(QRectF(SIDE, 80, 60, 70), Qt.AlignLeft | Qt.AlignVCenter, "4")
    w4 = QFontMetrics(logo).horizontalAdvance("4")
    p.setPen(white)
    p.drawText(QRectF(SIDE + w4, 80, 300, 70), Qt.AlignLeft | Qt.AlignVCenter, "tafy")
    _text(p, QRectF(SIDE + 300, 80, inner - 300, 70), f"WRAPPED {data['year']}", _font(30, QFont.DemiBold, 6),
          soft, Qt.AlignRight | Qt.AlignVCenter)

    # le chiffre de l'année
    _text(p, QRectF(SIDE, 210, inner, 70), tr("Ton année en musique"), _font(50, QFont.DemiBold), white)
    big = _num(data["minutes"])
    _text(p, QRectF(SIDE, 285, inner, 230), big, _fit(big, 210, QFont.Black, inner), white)
    _text(p, QRectF(SIDE, 510, inner, 60), tr(f"minutes d'écoute en {data['year']}"), _font(42, QFont.DemiBold), acc)
    if data["best_day"]:
        day, secs = data["best_day"]
        d = datetime.date.fromisoformat(day)
        _text(p, QRectF(SIDE, 572, inner, 50), tr(f"Ton record : {fmt_hours(secs)} le {d.day:02d}/{d.month:02d}"),
              _font(32), soft)

    # trois chiffres
    chips = [(_num(data["n_tracks"]), tr("sons")), (_num(data["n_artists"]), tr("artistes"))]
    chips.append((_num(data["n_days"]), tr("jours d'écoute")) if data["source"] == "stats"
                 else (_num(data["plays"]), tr("écoutes")))
    cw, gap, cy = (inner - 2 * 24) / 3, 24, 660
    for i, (val, label) in enumerate(chips):
        r = QRectF(SIDE + i * (cw + gap), cy, cw, 140)
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor("#ffffff", 0.10))
        p.drawRoundedRect(r, 26, 26)
        _text(p, QRectF(r.x() + 28, cy + 16, cw - 56, 64), val, _fit(val, 56, QFont.Bold, cw - 56), white)
        _text(p, QRectF(r.x() + 28, cy + 80, cw - 56, 42), label, _font(28), soft)

    # le son de l'année
    y = 860
    _text(p, QRectF(SIDE, y, inner, 44), tr("TON SON DE L'ANNÉE"), _font(28, QFont.DemiBold, 4), faint)
    if top is not None:
        size = 280
        _cover(p, top, SIDE, y + 60, size, 28)
        tx, tw = SIDE + size + 44, inner - size - 44
        title = top.get("title") or ""
        tf = _fit(title, 56, QFont.Bold, tw, 40)
        fm = QFontMetrics(tf)
        # titre sur 2 lignes au plus
        words, lines = title.split(), [""]
        for w_ in words:
            cand = (lines[-1] + " " + w_).strip()
            if fm.horizontalAdvance(cand) <= tw or not lines[-1]:
                lines[-1] = cand
            elif len(lines) < 2:
                lines.append(w_)
            else:
                lines[-1] = cand
        ty = y + 60 + 20
        for line in lines[:2]:
            _text(p, QRectF(tx, ty, tw, fm.height() + 6), line, tf, white)
            ty += fm.height() + 4
        _text(p, QRectF(tx, ty + 6, tw, 48), top.get("artist") or tr("Artiste inconnu"), _font(36), soft)
        listened = fmt_hours(data["top_tracks"][0][1]) + " " + tr("d'écoute")
        _text(p, QRectF(tx, ty + 62, tw, 44), listened, _font(30, QFont.DemiBold), acc)
    else:
        _text(p, QRectF(SIDE, y + 70, inner, 60), tr("Lance des sons pour remplir ton bilan !"), _font(40), soft)

    # tops : artistes | sons
    y = 1250
    col = (inner - 48) / 2
    for c, (head, items) in enumerate(((tr("TOP ARTISTES"), data["top_artists"]),
                                       (tr("TOP SONS"), data["top_tracks"]))):
        x = SIDE + c * (col + 48)
        _text(p, QRectF(x, y, col, 44), head, _font(28, QFont.DemiBold, 4), faint)
        for i, item in enumerate(items[:5]):
            ry = y + 64 + i * 96
            _text(p, QRectF(x, ry, 44, 76), str(i + 1), _font(40, QFont.Bold), acc)
            if c == 0:
                name, secs, face = item
                _cover(p, face, x + 50, ry + 4, 68, 34, round_=True)
                _text(p, QRectF(x + 134, ry + 2, col - 134, 44), name, _font(34, QFont.DemiBold), white)
                _text(p, QRectF(x + 134, ry + 42, col - 134, 34), fmt_hours(secs), _font(26), faint)
            else:
                t, secs = item
                _cover(p, t, x + 50, ry + 4, 68, 12)
                _text(p, QRectF(x + 134, ry + 2, col - 134, 44), t.get("title") or "", _font(32, QFont.DemiBold),
                      white)
                _text(p, QRectF(x + 134, ry + 42, col - 134, 34), t.get("artist") or "", _font(26), faint)

    # pied
    note = tr("d'après ton temps d'écoute") if data["source"] == "stats" else tr("estimé d'après tes écoutes")
    _text(p, QRectF(SIDE, H - 110, inner, 40), f"4tafy · {note}", _font(26), faint, Qt.AlignCenter)
    p.end()
    return img


# =========================================================================== page
class _Preview(QWidget):
    """L'image en entier, réduite pour tenir dans la place disponible (proportions gardées)."""

    def __init__(self):
        super().__init__()
        self.img = None
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(200, 300)

    def set_image(self, img):
        self.img = img
        self.update()

    def paintEvent(self, e):
        if self.img is None:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        h = self.height()
        w = h * W / H
        if w > self.width():
            w = self.width()
            h = w * H / W
        r = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
        path = QPainterPath()
        path.addRoundedRect(r, 18, 18)
        p.setClipPath(path)
        p.drawImage(r, self.img)
        p.end()


class WrappedPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.m = main
        self.img = None
        self.data = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(28, 6, 28, 16)
        lay.setSpacing(32)
        left = QVBoxLayout()
        left.setSpacing(10)
        title = QLabel("4tafy Wrapped")
        title.setObjectName("h1")
        left.addWidget(title)
        sub = QLabel("Ton année en musique, en une image à partager en story (Snap, Insta, Discord…).")
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        left.addWidget(sub)
        left.addSpacing(6)
        row = QHBoxLayout()
        row.addWidget(QLabel("Année"))
        self.year = QComboBox()
        self.year.activated.connect(lambda _i: self.refresh())
        row.addWidget(self.year, 1)
        left.addLayout(row)
        self.save_btn = QPushButton("  Enregistrer l'image")
        self.save_btn.setObjectName("accent")
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.clicked.connect(self.save)
        left.addWidget(self.save_btn)
        self.copy_btn = QPushButton("Copier l'image")
        self.copy_btn.setObjectName("ghost")
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.clicked.connect(self.copy)
        left.addWidget(self.copy_btn)
        left.addSpacing(6)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.RichText)
        self.summary.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        left.addWidget(self.summary)
        self.note = QLabel()
        self.note.setObjectName("small")
        self.note.setWordWrap(True)
        left.addWidget(self.note)
        left.addStretch()
        box = QWidget()
        box.setLayout(left)
        box.setFixedWidth(330)
        lay.addWidget(box)
        self.preview = _Preview()
        lay.addWidget(self.preview, 1)

    def open(self):
        ys = years()
        cur = self.year.currentData()
        self.year.clear()
        for y in ys:
            self.year.addItem(str(y), y)
        self.year.setCurrentIndex(max(0, self.year.findData(cur)) if cur in ys else 0)
        self.refresh()

    def refresh(self):
        year = self.year.currentData() or datetime.date.today().year
        self.data = d = compute(self.m.lib, year)
        self.img = render(d, self.m.settings.colors["accent"])
        self.preview.set_image(self.img)
        empty = not d["top_tracks"]
        self.save_btn.setEnabled(not empty)
        self.copy_btn.setEnabled(not empty)
        if empty:
            self.summary.setText(tr("Pas encore d'écoutes cette année : lance des sons et reviens ici."))
        else:
            artist = d["top_artists"][0][0] if d["top_artists"] else "—"
            song = d["top_tracks"][0][0]
            self.summary.setText(
                f"<b>{_num(d['minutes'])}</b> {tr('minutes écoutées')}<br>"
                f"{tr('Artiste n°1')} : <b>{_html(artist)}</b><br>"
                f"{tr('Son n°1')} : <b>{_html(song.get('title') or '')}</b>")
        self.note.setText("" if d["source"] == "stats" else tr(
            "Active « Statistiques d'écoute » (page Effets) pour un bilan au temps d'écoute près. En attendant, il "
            "est estimé d'après le nombre d'écoutes de chaque son."))
        self.note.setVisible(d["source"] != "stats")

    def save(self):
        if self.img is None:
            return
        from pathlib import Path
        folder = Path.home() / "Pictures"
        default = (folder if folder.exists() else Path.home()) / f"4tafy-Wrapped-{self.data['year']}.png"
        path, _f = QFileDialog.getSaveFileName(self, tr("Enregistrer ton bilan"), str(default),
                                               tr("Image PNG (*.png)"))
        if path:
            if not path.lower().endswith(".png"):
                path += ".png"
            ok = self.img.save(path, "PNG")
            self.m.toast("Image enregistrée" if ok else "Impossible d'enregistrer l'image ici")

    def copy(self):
        if self.img is not None:
            QGuiApplication.clipboard().setImage(self.img)
            self.m.toast("Image copiée : colle-la dans Discord, Snap…")

    def apply_theme(self):
        if self.isVisible():
            self.refresh()


def _html(text):
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def tile_pixmap(accent, size=64):
    """Petite vignette pour l'accueil : dégradé de la couleur d'accent + étoile."""
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    acc = QColor(accent)
    g = QLinearGradient(0, 0, size * 2, size * 2)
    g.setColorAt(0, acc.lighter(115))
    g.setColorAt(1, acc.darker(220))
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size * 2, size * 2), 12, 12)
    p.fillPath(path, g)
    star = gfx.icon("sparkle", "#ffffff", size).pixmap(size, size)
    p.drawPixmap(QPointF(size / 2, size / 2), star)
    p.end()
    pm.setDevicePixelRatio(2)
    return pm
