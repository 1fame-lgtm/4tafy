"""« Fusionner en une seule musique » : met plusieurs sons bout à bout dans un seul fichier,
avec fondus enchaînés, volume harmonisé et silences coupés.

Le traitement se fait son par son et l'encodage au fil de l'eau : même un mix d'une heure
ne charge jamais tous les sons en mémoire à la fois.
"""
import threading
import uuid
import wave
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QProgressBar, QPushButton, QVBoxLayout)

from . import graphics as gfx
from . import studio_dsp as dsp
from .config import COVERS_DIR, MUSIC_DIR
from .studio_live import Limiter
from .studio_page import AudioLoader, ParamSlider
from .widgets import fmt_time

SR = dsp.SR
TARGET_RMS_DB = -16.0


def trim_silence(x, threshold_db=-48.0):
    """Coupe le silence au début et à la fin (par tranches de 20 ms)."""
    hop = int(SR * 0.02)
    n = len(x) // hop
    if n < 3:
        return x
    rms = np.sqrt(np.mean(x[: n * hop].reshape(n, hop, 2) ** 2, axis=(1, 2)))
    loud = np.where(20 * np.log10(rms + 1e-9) > threshold_db)[0]
    if not len(loud):
        return x
    return x[max(0, loud[0] - 1) * hop: min(n, loud[-1] + 2) * hop]


def loudness_gain(x):
    """Gain qui ramène le niveau moyen (hors silences) vers TARGET_RMS_DB, limité à ±12 dB."""
    hop = int(SR * 0.05)
    n = len(x) // hop
    if n < 2:
        return 1.0
    rms = np.sqrt(np.mean(x[: n * hop].reshape(n, hop, 2) ** 2, axis=(1, 2)))
    active = rms[rms > 10 ** (-45 / 20)]
    if not len(active):
        return 1.0
    level = 20 * np.log10(np.sqrt(np.mean(active ** 2)))
    return float(10 ** (np.clip(TARGET_RMS_DB - level, -12, 12) / 20))


class StreamWriter:
    """Écrit le son morceau par morceau (FLAC sans perte, MP3 ou WAV) : même un mix d'une heure reste léger en
    mémoire."""

    def __init__(self, path):
        self.path = Path(path)
        self.frames = 0
        self.sf = None
        if self.path.suffix == ".flac":
            import soundfile
            self.enc = None
            self.sf = soundfile.SoundFile(str(self.path), "w", samplerate=SR, channels=2, format="FLAC",
                                          subtype="PCM_16", compression_level=1.0)
        elif self.path.suffix == ".mp3":
            import lameenc
            self.enc = lameenc.Encoder()
            self.enc.set_bit_rate(256)
            self.enc.set_in_sample_rate(SR)
            self.enc.set_channels(2)
            self.enc.set_quality(5)
            self.f = open(self.path, "wb")
        else:
            self.enc = None
            self.f = wave.open(str(self.path), "wb")
            self.f.setnchannels(2)
            self.f.setsampwidth(2)
            self.f.setframerate(SR)

    def write(self, x):
        if not len(x):
            return
        self.frames += len(x)
        if self.sf is not None:
            return self.sf.write(dsp.to_int16_dither(x))
        data = dsp.to_int16(x).tobytes()
        if self.enc:
            self.f.write(self.enc.encode(data))
        else:
            self.f.writeframes(data)

    def close(self):
        if self.sf is not None:
            return self.sf.close()
        if self.enc:
            self.f.write(self.enc.flush())
        self.f.close()


class MergeDialog(QDialog):
    step = Signal(str)          # "" = son traité, sinon message d'erreur
    finished_sig = Signal(object)

    def __init__(self, main, tids, pid=None):
        super().__init__(main)
        self.m = main
        self.pid = pid
        self.tracks = [main.lib.get(t) for t in tids if main.lib.get(t)]
        self.tracks = [t for t in self.tracks if t.get("path") and Path(t["path"]).exists()]
        self.running = False
        self.cancelled = False
        self.setWindowTitle("Fusionner en une seule musique")
        self.resize(640, 640)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        h = QLabel(f"Fusionner {len(self.tracks)} sons en une seule musique")
        h.setObjectName("h2")
        lay.addWidget(h)
        sub = QLabel("Glisse les sons pour changer l'ordre. Les originaux ne sont pas modifiés.")
        sub.setObjectName("sub")
        lay.addWidget(sub)

        self.list = QListWidget()
        self.list.setIconSize(QSize(36, 36))
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        for t in self.tracks:
            it = QListWidgetItem(gfx.track_cover(t, 36, 5),
                                 f"{t['title']}\n{t['artist'] or 'Artiste inconnu'} • {fmt_time(t['duration'])}")
            it.setData(Qt.UserRole, t["id"])
            it.setSizeHint(QSize(0, 48))
            self.list.addItem(it)
        self.list.model().rowsMoved.connect(lambda *a: self._update_summary())
        lay.addWidget(self.list, 1)

        row = QHBoxLayout()
        for text, fn in (("↑ Monter", lambda: self._move(-1)), ("↓ Descendre", lambda: self._move(1)),
                         ("Retirer", self._remove)):
            b = QPushButton(text)
            b.setObjectName("dlg")
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch()
        lay.addLayout(row)

        saved = main.settings.data.get("plugin_params", {}).get("_merge", {})
        self.fade = ParamSlider("Fondu enchaîné entre les sons", 0, 15, 0.5,
                                lambda v: "Aucun (bout à bout)" if v == 0 else f"{v:.1f} s")
        self.fade.default = 4.0
        self.fade.set_value(saved.get("fade", 4.0))
        self.fade.changed.connect(lambda v: self._update_summary())
        lay.addWidget(self.fade)
        self.level = QCheckBox("Harmoniser le volume entre les sons")
        self.level.setChecked(saved.get("level", True))
        self.trim = QCheckBox("Couper les silences au début et à la fin de chaque son")
        self.trim.setChecked(saved.get("trim", True))
        self.trim.toggled.connect(lambda v: self._update_summary())
        lay.addWidget(self.level)
        lay.addWidget(self.trim)

        nrow = QHBoxLayout()
        nrow.addWidget(QLabel("Nom"))
        self.name = QLineEdit(self._default_name())
        nrow.addWidget(self.name, 1)
        lay.addLayout(nrow)
        prow = QHBoxLayout()
        prow.addWidget(QLabel("Ajouter à"))
        self.target = QComboBox()
        self.target.addItem("Bibliothèque uniquement", None)
        for p in main.lib.playlists:
            self.target.addItem(f"Playlist : {p['name']}", p["id"])
        if pid:
            self.target.setCurrentIndex(max(0, self.target.findData(pid)))
        prow.addWidget(self.target, 1)
        lay.addLayout(prow)

        self.summary = QLabel("")
        self.summary.setObjectName("small")
        lay.addWidget(self.summary)
        self.status = QLabel("")
        self.status.setObjectName("small")
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.hide()
        lay.addWidget(self.status)
        lay.addWidget(self.bar)

        btns = QHBoxLayout()
        btns.addStretch()
        self.cancel_btn = QPushButton("Annuler")
        self.cancel_btn.setObjectName("dlg")
        self.cancel_btn.clicked.connect(self._cancel)
        self.go_btn = QPushButton("Fusionner")
        self.go_btn.setObjectName("accent")
        self.go_btn.setCursor(Qt.PointingHandCursor)
        self.go_btn.clicked.connect(self.start)
        btns.addWidget(self.cancel_btn)
        btns.addWidget(self.go_btn)
        lay.addLayout(btns)

        self.loader = AudioLoader(self)
        self.loader.loaded.connect(self._process)
        self.loader.failed.connect(lambda msg: self.step.emit(f"illisible : {msg}"))
        self.step.connect(self._after_one)
        self.finished_sig.connect(self._done)
        self._update_summary()

    # ------------------------------------------------------------------ interface
    def _default_name(self):
        artists = []
        for t in self.tracks:
            a = (t["artist"] or "").split(",")[0].strip()
            if a and a not in artists:
                artists.append(a)
        who = ", ".join(artists[:3]) + (" & co" if len(artists) > 3 else "")
        return f"Mix — {who}" if who else f"Mix de {len(self.tracks)} sons"

    def order(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]

    def _move(self, d):
        r = self.list.currentRow()
        if r < 0 or not (0 <= r + d < self.list.count()):
            return
        it = self.list.takeItem(r)
        self.list.insertItem(r + d, it)
        self.list.setCurrentRow(r + d)
        self._update_summary()

    def _remove(self):
        r = self.list.currentRow()
        if r >= 0 and self.list.count() > 2:
            self.list.takeItem(r)
            self._update_summary()

    def _update_summary(self):
        ids = self.order()
        total = sum(self.m.lib.get(t)["duration"] for t in ids) - self.fade.value() * max(0, len(ids) - 1)
        self.summary.setText(f"{len(ids)} sons • durée finale ≈ {fmt_time(max(0, total))}"
                             + ("  (un peu moins avec les silences coupés)" if self.trim.isChecked() else ""))
        self.go_btn.setEnabled(len(ids) >= 2 and not self.running)

    # ------------------------------------------------------------------ fusion
    def start(self):
        self.m.settings.data.setdefault("plugin_params", {})["_merge"] = {
            "fade": self.fade.value(), "level": self.level.isChecked(), "trim": self.trim.isChecked()}
        self.m.settings.save()
        self.queue = self.order()
        self.ids = list(self.queue)
        self.running = True
        self.fade_s = self.fade.value()
        self.do_level = self.level.isChecked()
        self.do_trim = self.trim.isChecked()
        self.dest = MUSIC_DIR / f"Mix_{uuid.uuid4().hex[:10]}{dsp.created_ext()}"
        self.writer = StreamWriter(self.dest)
        self.limiter = Limiter()
        self.tail = np.zeros((0, 2), np.float32)   # fin du son précédent, gardée pour le fondu
        self.done_n = 0
        for w in (self.list, self.fade, self.level, self.trim, self.name, self.target, self.go_btn):
            w.setEnabled(False)
        self.cancel_btn.setText("Arrêter")
        self.bar.setRange(0, len(self.ids))
        self.bar.setValue(0)
        self.bar.show()
        self._next()

    def _next(self):
        if self.cancelled or not self.queue:
            self._finish()
            return
        self.cur = self.m.lib.get(self.queue.pop(0))
        self.status.setText(f"{self.done_n + 1}/{len(self.ids)} — {self.cur['title'][:60]}")
        self.loader.load(self.cur["path"])

    def _process(self, audio):
        def job():
            try:
                x = trim_silence(audio) if self.do_trim else audio
                if self.do_level:
                    x = x * loudness_gain(x)
                x = x.astype(np.float32)
                k = int(self.fade_s * SR)
                k = min(k, len(self.tail), len(x) // 2)
                if k > 0:  # fondu enchaîné à puissance constante
                    t = np.linspace(0, np.pi / 2, k, dtype=np.float32)[:, None]
                    mixed = self.tail[-k:] * np.cos(t) + x[:k] * np.sin(t)
                    self._emit(np.concatenate([self.tail[:-k], mixed]))
                    body = x[k:]
                else:
                    self._emit(self.tail)
                    body = x
                keep = min(int(self.fade_s * SR), len(body) // 2) if self.queue else 0
                if keep:
                    self._emit(body[:-keep])
                    self.tail = body[-keep:].copy()
                else:
                    self._emit(body)
                    self.tail = np.zeros((0, 2), np.float32)
                self.step.emit("")
            except Exception as e:
                self.step.emit(str(e))

        threading.Thread(target=job, daemon=True).start()

    def _emit(self, x):
        """Limiteur (pour ne jamais saturer aux jonctions) puis écriture."""
        if len(x):
            self.writer.write(self.limiter.process(np.ascontiguousarray(x, dtype=np.float32)))

    def _after_one(self, error):
        if error:
            self.m.toast(f"Son ignoré ({self.cur['title'][:30]}) : {error[:60]}")
        self.done_n += 1
        self.bar.setValue(self.done_n)
        self._next()

    def _finish(self):
        self.status.setText("Finalisation…")

        def job():
            try:
                self._emit(self.tail)
                L = 2 * Limiter.LOOK  # on vide le retard du limiteur
                self.writer.write(self.limiter.process(np.zeros((L, 2), np.float32)))
                self.writer.close()
                self.finished_sig.emit(None)
            except Exception as e:
                self.finished_sig.emit(str(e))

        threading.Thread(target=job, daemon=True).start()

    def _collage(self):
        """Pochette mosaïque à partir des pochettes des sons (jusqu'à 4)."""
        covers = []
        for tid in self.ids:
            c = self.m.lib.get(tid).get("cover")
            if c and Path(c).exists() and c not in covers:
                covers.append(c)
        if not covers:
            return ""
        size = 600
        img = QImage(size, size, QImage.Format_RGB32)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        if len(covers) < 4:
            pm = gfx.load_square(covers[0], size)
            p.drawPixmap(0, 0, pm)
        else:
            half = size // 2
            for i, c in enumerate(covers[:4]):
                pm = gfx.load_square(c, half)
                if pm:
                    p.drawPixmap(QRectF((i % 2) * half, (i // 2) * half, half, half).toRect(), pm)
        p.end()
        dest = COVERS_DIR / f"mix_{self.dest.stem}.jpg"
        img.save(str(dest), "JPG", 92)
        return str(dest)

    def _done(self, error):
        self.running = False
        if error:
            self.m.toast(f"La fusion a échoué : {error}")
            self.reject()
            return
        if self.cancelled and self.writer.frames == 0:
            self.dest.unlink(missing_ok=True)
            self.reject()
            return
        lib = self.m.lib
        artists = []
        for tid in self.ids:
            a = lib.get(tid)["artist"]
            if a and a not in artists:
                artists.append(a)
        new = lib.add_track(title=self.name.text().strip() or self._default_name(),
                            artist=artists[0] if len(artists) == 1 else "Divers artistes",
                            album="Mix 4tafy", duration=self.writer.frames / SR, path=str(self.dest),
                            cover=self._collage(), source="studio", source_id="", url="")
        pid = self.target.currentData()
        if pid:
            lib.add_to_playlist(pid, [new["id"]])
        self.m.toast(f"« {new['title']} » créé ({fmt_time(new['duration'])})"
                     + (" — arrêté en cours de route" if self.cancelled else ""))
        self.m.refresh_all()
        self.accept()

    def _cancel(self):
        if self.running:
            self.cancelled = True
            self.queue.clear()
            self.status.setText("Arrêt après le son en cours…")
            self.cancel_btn.setEnabled(False)
        else:
            self.reject()

    def reject(self):
        if self.running:
            self._cancel()
        else:
            super().reject()

    def closeEvent(self, e):
        if self.running:
            self._cancel()
            e.ignore()
        else:
            super().closeEvent(e)
