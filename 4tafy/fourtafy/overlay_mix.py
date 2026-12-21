"""« Mixer 2 sons » : superpose deux sons dans un seul fichier (on entend les deux en même temps).

Panneau simple : les deux ondes sur une timeline, on glisse chaque son à la souris, bouton pour écouter le
résultat avant de le créer. Réglages : volume de chaque son, volume harmonisé. Le résultat est un nouveau son de la
bibliothèque (« Mix · A × B »), avec une pochette qui fond les deux pochettes l'une dans l'autre et marquée MIX.
Les originaux ne sont pas modifiés.
"""
import threading
import uuid
from pathlib import Path

import numpy as np
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QProgressBar,
                               QPushButton, QVBoxLayout, QWidget)

from . import graphics as gfx
from . import studio_dsp as dsp
from .config import COVERS_DIR, MUSIC_DIR
from .merge_dialog import StreamWriter, loudness_gain
from .studio_live import Limiter
from .studio_page import AudioLoader, ParamSlider
from .widgets import fmt_time

SR = dsp.SR
BLOCK = SR * 10   # le limiteur traite le mix par tranches de 10 s


def mix_cover(path_a, path_b, size=600):
    """Les deux pochettes fondues en diagonale (A en haut à gauche, B en bas à droite), avec « MIX » en bas."""
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor("#202020"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    a = gfx.load_square(path_a, size) if path_a and Path(path_a).exists() else None
    b = gfx.load_square(path_b, size) if path_b and Path(path_b).exists() else None
    if a:
        p.drawPixmap(0, 0, a)
    if b:
        layer = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
        layer.fill(Qt.transparent)
        q = QPainter(layer)
        q.drawPixmap(0, 0, b)
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        g = QLinearGradient(0, 0, size, size)          # fondu doux le long de la diagonale
        g.setColorAt(0.38, QColor(0, 0, 0, 0))
        g.setColorAt(0.62, QColor(0, 0, 0, 255))
        q.fillRect(layer.rect(), g)
        q.end()
        p.drawImage(0, 0, layer)
    # bandeau sombre en bas puis « MIX »
    shade = QLinearGradient(0, size * 0.62, 0, size)
    shade.setColorAt(0, QColor(0, 0, 0, 0))
    shade.setColorAt(1, QColor(0, 0, 0, 170))
    p.fillRect(QRectF(0, size * 0.62, size, size * 0.38), shade)
    f = QFont("Segoe UI", 1, QFont.Black)
    f.setPixelSize(int(size * 0.15))
    f.setLetterSpacing(QFont.PercentageSpacing, 92)
    path = QPainterPath()
    path.addText(QPointF(size * 0.07, size * 0.92), f, "MIX")
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255))
    p.drawPath(path)
    p.end()
    return img


def render(a, b, off_a, off_b, ga, gb):
    """Le mix brut (float32 stéréo) : A à off_a échantillons, B à off_b."""
    n = max(off_a + len(a), off_b + len(b))
    out = np.zeros((n, 2), np.float32)
    out[off_a:off_a + len(a)] += a * ga
    out[off_b:off_b + len(b)] += b * gb
    return out * 0.75                       # marge : deux sons pleins s'additionnent


def envelope(x, bins=2400):
    """Crêtes de l'onde (0..1), une valeur par case : de quoi la dessiner à n'importe quelle largeur."""
    m = np.abs(x).max(axis=1) if len(x) else np.zeros(1, np.float32)
    k = max(1, len(m) // bins)
    m = m[: len(m) // k * k].reshape(-1, k).max(axis=1)
    return m / max(float(m.max()), 1e-6)


class Timeline(QWidget):
    """Deux pistes (A, B) : chaque son est un bloc avec son onde, qu'on glisse à la souris. Clic ailleurs = tête
    de lecture."""
    changed = Signal()
    seeked = Signal(float)
    LANE, RULER, GAP = 76, 22, 10

    def __init__(self, colors, names):
        super().__init__()
        self.c = colors
        self.names = names
        self.env = [None, None]
        self.dur = [0.0, 0.0]
        self.off = [0.0, 0.0]               # début de chaque son, en secondes
        self.head = 0.0
        self.span = 10.0
        self.drag = None
        self.setMinimumHeight(self.RULER + 2 * self.LANE + 2 * self.GAP)
        self.setMouseTracking(True)

    def set_audio(self, i, x):
        self.env[i] = envelope(x)
        self.dur[i] = len(x) / SR
        self._fit()

    def _fit(self):
        self.span = max(5.0, max(o + d for o, d in zip(self.off, self.dur)) * 1.15)
        self.update()

    def total(self):
        return max(o + d for o, d in zip(self.off, self.dur))

    def x_of(self, t):
        return 8 + t / self.span * (self.width() - 16)

    def t_of(self, x):
        return max(0.0, (x - 8) / max(1, self.width() - 16) * self.span)

    def lane_rect(self, i):
        y = self.RULER + self.GAP + i * (self.LANE + self.GAP)
        x0, x1 = self.x_of(self.off[i]), self.x_of(self.off[i] + self.dur[i])
        return QRectF(x0, y, max(4.0, x1 - x0), self.LANE)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sub = QColor(self.c["subtext"])
        # règle : une graduation toutes les 5, 10 ou 30 s selon la longueur
        step = next(s for s in (1, 2, 5, 10, 15, 30, 60, 120) if self.span / s <= 14)
        f = p.font(); f.setPixelSize(10); p.setFont(f)
        t = 0
        while t <= self.span:
            x = self.x_of(t)
            p.setPen(QPen(QColor(sub.red(), sub.green(), sub.blue(), 70), 1))
            p.drawLine(QPointF(x, self.RULER - 4), QPointF(x, self.height()))
            p.setPen(sub)
            p.drawText(QPointF(x + 3, 12), f"{int(t) // 60}:{int(t) % 60:02d}")
            t += step
        cols = [QColor(self.c["accent"]), QColor(self.c["text"])]
        for i in range(2):
            r = self.lane_rect(i)
            col = cols[i]
            bg = QColor(col); bg.setAlpha(46 if self.drag and self.drag[0] == i else 30)
            p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 120), 1))
            p.setBrush(bg)
            p.drawRoundedRect(r, 8, 8)
            env = self.env[i]
            if env is not None:
                wc = QColor(col); wc.setAlpha(210)
                p.setPen(QPen(wc, 1))
                mid, half = r.y() + 20 + (r.height() - 24) / 2, (r.height() - 24) / 2   # sous le nom
                w = int(r.width())
                for px in range(0, w, 2):
                    v = env[min(len(env) - 1, int(px / w * len(env)))]
                    p.drawLine(QPointF(r.x() + px, mid - v * half), QPointF(r.x() + px, mid + v * half))
            p.setPen(QColor(self.c["text"]))
            fb = p.font(); fb.setBold(True); fb.setPixelSize(11); p.setFont(fb)
            p.drawText(r.adjusted(8, 3, -8, 0), Qt.AlignLeft | Qt.AlignTop,
                       p.fontMetrics().elidedText(f"{'AB'[i]} · {self.names[i]}", Qt.ElideRight, int(r.width()) - 16))
            fb.setBold(False); p.setFont(fb)
        x = self.x_of(self.head)            # tête de lecture
        p.setPen(QPen(QColor(self.c["text"]), 2))
        p.drawLine(QPointF(x, 2), QPointF(x, self.height()))
        p.end()

    def mousePressEvent(self, e):
        pos = e.position()
        for i in range(2):
            if self.lane_rect(i).contains(pos):
                self.drag = (i, pos.x(), self.off[i])
                self.setCursor(Qt.ClosedHandCursor)
                self.changed.emit()
                return self.update()
        self.head = self.t_of(pos.x())
        self.seeked.emit(self.head)
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self.drag:
            i, x0, o0 = self.drag
            self.off[i] = max(0.0, o0 + (pos.x() - x0) / max(1, self.width() - 16) * self.span)
            self.update()
        else:
            on = any(self.lane_rect(i).contains(pos) for i in range(2))
            self.setCursor(Qt.OpenHandCursor if on else Qt.ArrowCursor)

    def mouseReleaseEvent(self, _e):
        if self.drag:
            self.drag = None
            shift = min(self.off)           # le premier son commence toujours à 0
            self.off = [o - shift for o in self.off]
            self.setCursor(Qt.OpenHandCursor)
            self._fit()
            self.changed.emit()


class OverlayMixDialog(QDialog):
    finished_sig = Signal(object)    # None = réussi, sinon message d'erreur

    def __init__(self, main, tids, pid=None):
        super().__init__(main)
        self.m = main
        self.tracks = [main.lib.get(t) for t in tids[:2]]
        self.audio = []
        self.running = False
        self.sink = self.buf = None
        self.play_from = 0.0
        self.setWindowTitle("Mixer 2 sons")
        self.resize(820, 0)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(16)
        self.preview = QLabel()
        self.preview.setFixedSize(96, 96)
        pm = QPixmap.fromImage(mix_cover(self.tracks[0].get("cover"), self.tracks[1].get("cover"), 192))
        pm.setDevicePixelRatio(2)
        self.preview.setPixmap(pm)
        top.addWidget(self.preview, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(4)
        h = QLabel("Mixer 2 sons")
        h.setObjectName("h2")
        col.addWidget(h)
        sub = QLabel("Glisse les sons sur la timeline pour les caler, puis écoute. Les originaux ne sont pas "
                     "modifiés.")
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        col.addWidget(sub)
        col.addStretch()
        top.addLayout(col, 1)
        lay.addLayout(top)

        self.tl = Timeline(main.settings.colors, [t["title"] for t in self.tracks])
        self.tl.changed.connect(self._stop)
        self.tl.seeked.connect(self._seek)
        lay.addWidget(self.tl)

        prow = QHBoxLayout()
        self.play_btn = QPushButton()
        self.play_btn.setObjectName("dlg")
        self.play_btn.setFixedSize(44, 34)
        self.play_btn.setStyleSheet("min-width:44px; max-width:44px; padding:0;")
        self.play_btn.setIcon(gfx.icon("play", main.settings.colors["text"]))
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.setEnabled(False)
        self.play_btn.clicked.connect(self._toggle)
        prow.addWidget(self.play_btn)
        self.time_lbl = QLabel("Chargement des ondes…")
        self.time_lbl.setObjectName("small")
        prow.addWidget(self.time_lbl, 1)
        lay.addLayout(prow)

        saved = main.settings.data.get("plugin_params", {}).get("_overlay", {})
        pct = lambda v: f"{v:.0f} %"
        vrow = QHBoxLayout()
        vrow.setSpacing(18)
        self.vol_a = ParamSlider(f"Volume de A ({self.tracks[0]['title'][:30]})", 0, 150, 5, pct)
        self.vol_b = ParamSlider(f"Volume de B ({self.tracks[1]['title'][:30]})", 0, 150, 5, pct)
        for s in (self.vol_a, self.vol_b):
            s.default = 100
            s.set_value(100)
            s.changed.connect(lambda _v: self._stop())
            vrow.addWidget(s, 1)
        lay.addLayout(vrow)
        self.level = QCheckBox("Mettre les deux sons au même niveau avant de les mixer")
        self.level.setChecked(saved.get("level", True))
        self.level.toggled.connect(lambda _v: self._stop())
        lay.addWidget(self.level)

        nrow = QHBoxLayout()
        nrow.addWidget(QLabel("Nom"))
        self.name = QLineEdit(f"Mix · {self.tracks[0]['title']} × {self.tracks[1]['title']}")
        nrow.addWidget(self.name, 1)
        nrow.addSpacing(12)
        nrow.addWidget(QLabel("Ajouter à"))
        self.target = QComboBox()
        self.target.addItem("Bibliothèque uniquement", None)
        for p in main.lib.playlists:
            self.target.addItem(f"Playlist : {p['name']}", p["id"])
        if pid:
            self.target.setCurrentIndex(max(0, self.target.findData(pid)))
        nrow.addWidget(self.target, 1)
        lay.addLayout(nrow)

        self.status = QLabel("")
        self.status.setObjectName("small")
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 0)
        self.bar.hide()
        lay.addWidget(self.status)
        lay.addWidget(self.bar)

        btns = QHBoxLayout()
        btns.addStretch()
        self.cancel_btn = QPushButton("Annuler")
        self.cancel_btn.setObjectName("dlg")
        self.cancel_btn.clicked.connect(self.reject)
        self.go_btn = QPushButton("Créer le mix")
        self.go_btn.setObjectName("accent")
        self.go_btn.setCursor(Qt.PointingHandCursor)
        self.go_btn.setEnabled(False)
        self.go_btn.clicked.connect(self.start)
        btns.addWidget(self.cancel_btn)
        btns.addWidget(self.go_btn)
        lay.addLayout(btns)

        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self._tick)
        self.loader = AudioLoader(self)
        self.loader.loaded.connect(self._loaded)
        self.loader.failed.connect(lambda msg: self._done(f"son illisible : {msg}"))
        self.finished_sig.connect(self._done)
        self.loader.load(self.tracks[0]["path"])

    # ------------------------------------------------------------ chargement
    def _loaded(self, audio):
        i = len(self.audio)
        self.audio.append(np.asarray(audio, np.float32))
        self.tl.set_audio(i, self.audio[i])
        if i == 0:
            return self.loader.load(self.tracks[1]["path"])
        self.gains = [loudness_gain(x) for x in self.audio]
        self.play_btn.setEnabled(True)
        self.go_btn.setEnabled(True)
        self._show_time()

    def _mix(self):
        lv = self.level.isChecked()
        ga = self.vol_a.value() / 100 * (self.gains[0] if lv else 1)
        gb = self.vol_b.value() / 100 * (self.gains[1] if lv else 1)
        return render(self.audio[0], self.audio[1], int(self.tl.off[0] * SR), int(self.tl.off[1] * SR), ga, gb)

    # ------------------------------------------------------------ écoute
    def _toggle(self):
        if self.sink:
            return self._stop()
        start = self.tl.head if self.tl.head < self.tl.total() - 0.2 else 0.0
        x = np.clip(self._mix()[int(start * SR):], -1, 1)
        self.buf = QBuffer(self)
        self.buf.setData(QByteArray((x * 32767).astype(np.int16).tobytes()))
        self.buf.open(QIODevice.ReadOnly)
        fmt = QAudioFormat()
        fmt.setSampleRate(SR)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Int16)
        self.sink = QAudioSink(QMediaDevices.defaultAudioOutput(), fmt, self)
        self.sink.start(self.buf)
        self.play_from = start
        self.play_btn.setIcon(gfx.icon("pause", self.m.settings.colors["text"]))
        self.timer.start()

    def _stop(self):
        if self.sink:
            self.timer.stop()
            self.sink.stop()
            self.sink.deleteLater()
            self.sink = None
            self.play_btn.setIcon(gfx.icon("play", self.m.settings.colors["text"]))
        self._show_time()

    def _seek(self, t):
        if self.sink:
            self._stop()
            self._toggle()
        self._show_time()

    def _tick(self):
        t = self.play_from + self.sink.processedUSecs() / 1e6
        if t >= self.tl.total():
            self.tl.head = 0.0
            return self._stop()
        self.tl.head = t
        self.tl.update()
        self._show_time()

    def _show_time(self):
        if len(self.audio) == 2:
            self.time_lbl.setText(f"{fmt_time(self.tl.head)} / {fmt_time(self.tl.total())}")

    # ------------------------------------------------------------ création
    def start(self):
        self._stop()
        self.m.settings.data.setdefault("plugin_params", {})["_overlay"] = {"level": self.level.isChecked()}
        self.m.settings.save()
        self.running = True
        for w in (self.tl, self.play_btn, self.vol_a, self.vol_b, self.level, self.name, self.target, self.go_btn):
            w.setEnabled(False)
        self.bar.show()
        self.status.setText("Mixage…")
        threading.Thread(target=self._write, args=(self._mix(),), daemon=True).start()

    def _write(self, out):
        try:
            self.dest = MUSIC_DIR / f"Mix_{uuid.uuid4().hex[:10]}{dsp.created_ext()}"
            writer, lim = StreamWriter(self.dest), Limiter()
            for i in range(0, len(out), BLOCK):
                writer.write(lim.process(np.ascontiguousarray(out[i:i + BLOCK])))
            writer.write(lim.process(np.zeros((2 * Limiter.LOOK, 2), np.float32)))
            writer.close()
            self.frames = writer.frames
            self.finished_sig.emit(None)
        except Exception as e:
            self.finished_sig.emit(str(e))

    def _done(self, error):
        self.running = False
        if error:
            self.m.toast(f"Le mix a échoué : {error}")
            return self.reject()
        lib = self.m.lib
        a, b = self.tracks
        cover = COVERS_DIR / f"mix_{self.dest.stem}.jpg"
        COVERS_DIR.mkdir(parents=True, exist_ok=True)
        mix_cover(a.get("cover"), b.get("cover")).save(str(cover), "JPG", 92)
        artists = [x for x in dict.fromkeys((a["artist"], b["artist"])) if x]
        new = lib.add_track(title=self.name.text().strip() or f"Mix · {a['title']} × {b['title']}",
                            artist=" × ".join(artists) or "Mix", album="Mix 4tafy", duration=self.frames / SR,
                            path=str(self.dest), cover=str(cover), source="studio", source_id="", url="")
        pid = self.target.currentData()
        if pid:
            lib.add_to_playlist(pid, [new["id"]])
        self.m.toast(f"« {new['title']} » créé ({fmt_time(new['duration'])})")
        self.m.refresh_all()
        self.accept()

    def reject(self):
        if self.running:      # le mix en cours finit tout seul ; on ne ferme pas au milieu
            return
        self._stop()
        super().reject()
