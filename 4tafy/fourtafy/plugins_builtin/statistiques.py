"""Plugin intégré 4tafy : STATISTIQUES D'ÉCOUTE — combien de temps tu écoutes, tes sons et artistes préférés,
jour par jour. Tout reste sur ton PC (fichier stats.json dans le dossier de 4tafy)."""
import datetime
import json
from collections import Counter

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from fourtafy.plugins_builtin._live import live_panel_module

PLUGIN = {
    "id": "statistiques",
    "name": "Statistiques d'écoute",
    "type": "panel",
    "category": "direct",
    "version": "1.0",
    "author": "4tafy",
    "description": "Compte ton temps d'écoute et te montre tes sons et artistes les plus écoutés, avec un graphique "
                   "jour par jour (7 jours, 30 jours, un an). Tout reste sur ton PC.",
}

TICK = 5  # secondes


def fmt_dur(s):
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


class DayChart(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.values = []
        self.setMinimumHeight(140)

    def set_values(self, values):
        self.values = values  # [(date, secondes)]
        self.update()

    def paintEvent(self, e):
        if not self.values:
            return
        c = self.api.colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height() - 18
        n = len(self.values)
        top = max(v for _d, v in self.values) or 1
        bw = w / n
        p.setPen(Qt.NoPen)
        for i, (d, v) in enumerate(self.values):
            bh = max(2, (h - 10) * v / top) if v else 2
            col = QColor(c["accent"] if v else c["card"])
            p.setBrush(col)
            p.drawRoundedRect(QRectF(i * bw + bw * 0.15, h - bh, bw * 0.7, bh), 3, 3)
        p.setPen(QColor(c["subtext"]))
        f = p.font()
        f.setPointSizeF(7.5)
        p.setFont(f)
        step = max(1, n // 8)
        for i in range(0, n, step):
            p.drawText(QRectF(i * bw - 10, h + 2, bw + 20, 16), Qt.AlignHCenter, self.values[i][0].strftime("%d/%m"))


class StatsPanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        from fourtafy import config as _config
        self.file = _config.PROFILE_DIR / "stats.json"
        try:
            self.data = json.loads(self.file.read_text(encoding="utf-8"))
        except Exception:
            self.data = {"days": {}}
        self._dirty = 0
        self._tick = QTimer(self, interval=TICK * 1000, timeout=self._count)
        self._tick.start()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        self.enabled = QCheckBox("Compter mon temps d'écoute")
        self.enabled.setChecked(api.load("enabled", True))
        self.enabled.toggled.connect(lambda v: (api.save("enabled", v), None if v else self.save()))
        lay.addWidget(self.enabled)
        top = QHBoxLayout()
        top.addWidget(QLabel("Période"))
        self.period = QComboBox()
        self.period.addItems(["7 derniers jours", "30 derniers jours", "12 derniers mois", "Depuis le début"])
        self.period.setCurrentIndex(api.load("period", 1))
        self.period.currentIndexChanged.connect(lambda i: (api.save("period", i), self.refresh()))
        top.addWidget(self.period)
        top.addStretch()
        rb = QPushButton("Actualiser")
        rb.setObjectName("ghost")
        rb.clicked.connect(self.refresh)
        top.addWidget(rb)
        lay.addLayout(top)
        self.total = QLabel()
        self.total.setStyleSheet("font-size:22px;font-weight:700")
        lay.addWidget(self.total)
        self.chart = DayChart(api)
        lay.addWidget(self.chart)
        g = QGridLayout()
        g.setHorizontalSpacing(30)
        t1, t2 = QLabel("Sons les plus écoutés"), QLabel("Artistes les plus écoutés")
        for t in (t1, t2):
            t.setStyleSheet("font-weight:600")
        g.addWidget(t1, 0, 0)
        g.addWidget(t2, 0, 1)
        self.top_tracks, self.top_artists = QLabel(), QLabel()
        for lbl in (self.top_tracks, self.top_artists):
            lbl.setWordWrap(True)
            lbl.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            lbl.setTextFormat(Qt.RichText)
        g.addWidget(self.top_tracks, 1, 0)
        g.addWidget(self.top_artists, 1, 1)
        g.setColumnStretch(0, 3)
        g.setColumnStretch(1, 2)
        lay.addLayout(g)
        note = QLabel("L'écoute est comptée même sans ouvrir cette page. Elle sert aussi à ton bilan 4tafy Wrapped.")
        note.setObjectName("small")
        note.setWordWrap(True)
        lay.addWidget(note)

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()

    def _count(self):
        p = self.api.player
        if not self.enabled.isChecked() or not p.is_playing() or not p.current_id or p.is_muted():
            return
        day = datetime.date.today().isoformat()
        d = self.data.setdefault("days", {}).setdefault(day, {})
        d[p.current_id] = d.get(p.current_id, 0) + TICK
        self._dirty += 1
        if self._dirty >= 12:  # on enregistre une fois par minute d'écoute
            self.save()
        if self.isVisible():
            self.refresh()

    def save(self):
        self._dirty = 0
        try:
            tmp = self.file.with_suffix(".tmp")          # jamais de fichier à moitié écrit si le PC s'éteint
            tmp.write_text(json.dumps(self.data), encoding="utf-8")
            tmp.replace(self.file)
        except Exception:
            pass

    def refresh(self):
        today = datetime.date.today()
        days = self.data.get("days", {})
        span = [7, 30, 365, None][self.period.currentIndex()]
        if span is None:
            first = min((datetime.date.fromisoformat(k) for k in days), default=today)
            span = max(1, (today - first).days + 1)
        dates = [today - datetime.timedelta(days=span - 1 - i) for i in range(span)]
        per_track = Counter()
        series = []
        for d in dates:
            rec = days.get(d.isoformat(), {})
            per_track.update(rec)
            series.append((d, sum(rec.values())))
        if span > 60:  # regroupe par semaine pour garder un graphique lisible
            series = [(series[i][0], sum(v for _d, v in series[i:i + 7])) for i in range(0, len(series), 7)]
        self.chart.set_values(series)
        total = sum(per_track.values())
        self.total.setText(f"{fmt_dur(total)} d'écoute")
        lib = self.api.lib
        per_artist = Counter()
        lines = []
        for tid, s in per_track.most_common():
            t = lib.get(tid)
            if not t:
                continue
            for a in (t["artist"] or "Artiste inconnu").split(",")[:1]:
                per_artist[a.strip()] += s
            if len(lines) < 10:
                lines.append(f"{len(lines) + 1}. {t['title'][:48]} <span style='color:gray'>— {fmt_dur(s)}</span>")
        self.top_tracks.setText("<br>".join(lines) or "Rien pour l'instant : lance un son !")
        self.top_artists.setText("<br>".join(f"{i + 1}. {a[:32]} <span style='color:gray'>— {fmt_dur(s)}</span>"
                                             for i, (a, s) in enumerate(per_artist.most_common(8))) or "—")

    def shutdown(self):
        self._tick.stop()
        self.save()


panel, stop = live_panel_module(StatsPanel)
