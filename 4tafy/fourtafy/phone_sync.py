"""« Envoyer vers l'iPhone » : copie des playlists du PC vers 4tafy sur iPhone, sans serveur en ligne.

Le PC ouvre un petit serveur temporaire sur le Wi-Fi de la maison et affiche un QR code. L'iPhone le scanne avec
l'appareil photo, ouvre 4tafy et récupère les playlists cochées directement sur le PC :
- sons dans un format lisible par l'iPhone (m4a, mp3, flac, wav…) : le fichier est copié tel quel (rapide) ;
- sons WebM / Opus (YouTube), OGG… : convertis en MP3 par le PC, à la volée (bien plus rapide que de les
  retélécharger sur l'iPhone). Sans encodeur MP3, l'iPhone les retélécharge depuis la même vidéo YouTube.
Sécurité : clé secrète à usage unique dans le QR code, réseau local uniquement, seuls les sons des playlists
cochées sont servis. Le serveur s'arrête quand la fenêtre se ferme.
"""
import json
import mimetypes
import os
import secrets
import shutil
import socket
import tempfile
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .audio_out import read_pcm
from PySide6.QtCore import QObject, QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLayout, QListWidget, QListWidgetItem, QPushButton,
                               QVBoxLayout, QWidget)

try:
    import qrcode
except ImportError:   # sans le module, on affiche seulement l'adresse à taper
    qrcode = None

PORT = 8766
IOS_AUDIO = {".m4a", ".mp3", ".aac", ".wav", ".flac", ".aif", ".aiff", ".caf"}   # lus tels quels par l'iPhone
CONVERT = {".webm", ".opus", ".ogg", ".oga", ".wma", ".mp4", ".alac"}               # convertis en MP3 par le PC
MP3_KBPS = 192


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.1.1", 9))   # aucun paquet n'est envoyé : sert juste à connaître l'interface locale
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def is_private(addr):
    addr = addr.removeprefix("::ffff:")
    return addr.startswith(("10.", "192.168.", "127.", "169.254.")) or \
        (addr.startswith("172.") and 16 <= int(addr.split(".")[1]) <= 31)


class _Signals(QObject):
    event = Signal(str, int)   # ("manifest" | "audio", nombre de sons envoyés)


class Converter(QObject):
    """Convertit en MP3 (lisible par l'iPhone) les sons WebM / Opus / OGG des playlists envoyées.
    Le décodage passe par Qt (le même moteur que la lecture), l'encodage MP3 par LAME, dans des fichiers temporaires
    effacés à la fermeture. Plusieurs sons à la fois ; celui que l'iPhone demande passe en premier."""
    WORKERS = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dir = Path(tempfile.mkdtemp(prefix="4tafy_iphone_"))
        self.lock = threading.Lock()
        self.queue, self.done, self.events, self.paths = [], {}, {}, {}
        self.active = 0
        self.decoders = []
        self.timer = QTimer(self, interval=120, timeout=self._pump)
        self.timer.start()

    @staticmethod
    def available():
        try:
            import lameenc  # noqa: F401
            import numpy  # noqa: F401
            return True
        except ImportError:
            return False

    def want(self, items):
        """items : [(id du son, chemin du fichier)], dans l'ordre où l'iPhone les demandera."""
        with self.lock:
            for tid, path in items:
                if tid not in self.events:
                    self.events[tid] = threading.Event()
                    self.paths[tid] = path
                    self.queue.append(tid)

    def wait_for(self, tid, timeout=240):
        with self.lock:
            ev = self.events.get(tid)
            if ev is None:
                return None
            if tid in self.queue:            # demandé par l'iPhone : passe devant
                self.queue.remove(tid)
                self.queue.insert(0, tid)
        ev.wait(timeout)
        return self.done.get(tid) or None

    def _pump(self):
        while True:
            with self.lock:
                if self.active >= self.WORKERS or not self.queue:
                    return
                tid = self.queue.pop(0)
                self.active += 1
            self._decode(tid, self.paths[tid])

    def _finish(self, tid, path):
        with self.lock:
            self.done[tid] = path
            self.active -= 1
            ev = self.events.get(tid)
        if ev:
            ev.set()

    def _decode(self, tid, src):
        from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat
        dec = QAudioDecoder(self)
        fmt = QAudioFormat()
        fmt.setSampleRate(44100)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Int16)
        dec.setAudioFormat(fmt)
        chunks = []
        self.decoders.append(dec)

        def release():
            for sig in (dec.bufferReady, dec.finished, dec.error):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
            dec.stop()
            dec.setSource(QUrl())
            if dec in self.decoders:
                self.decoders.remove(dec)
            dec.deleteLater()

        def finished():
            pcm = b"".join(chunks)
            chunks.clear()
            release()
            if len(pcm) < 44100 * 4:
                return self._finish(tid, "")
            threading.Thread(target=self._encode, args=(tid, pcm), daemon=True).start()

        def failed(_e):
            release()
            self._finish(tid, "")

        dec.bufferReady.connect(lambda: chunks.append(read_pcm(dec)))
        dec.finished.connect(finished)
        dec.error.connect(failed)
        dec.setSource(QUrl.fromLocalFile(str(src)))
        dec.start()

    def _encode(self, tid, pcm):
        try:
            import lameenc
            enc = lameenc.Encoder()
            enc.set_bit_rate(MP3_KBPS)
            enc.set_in_sample_rate(44100)
            enc.set_channels(2)
            enc.set_quality(7)   # rapide (2× plus que la qualité standard), sans différence audible à 192 kbps
            data = enc.encode(pcm[: len(pcm) // 4 * 4]) + enc.flush()
            out = self.dir / f"{tid}.mp3"
            out.write_bytes(data)
            self._finish(tid, str(out))
        except Exception:
            self._finish(tid, "")

    def close(self):
        self.timer.stop()
        with self.lock:
            self.queue.clear()
            for ev in self.events.values():
                ev.set()
        for dec in list(self.decoders):
            try:
                dec.stop()
            except RuntimeError:
                pass
        shutil.rmtree(self.dir, ignore_errors=True)


class PhoneServer:
    """Serveur local : /manifest, /audio/<id>, /cover/<id>, /plcover/<id> et la page d'accueil (QR code)."""

    def __init__(self, lib, converter=None):
        self.lib = lib
        self.converter = converter      # None : les sons WebM / Opus sont retéléchargés par l'iPhone
        self.key = secrets.token_urlsafe(12)
        self.playlist_ids = []          # playlists cochées (mises à jour depuis la fenêtre)
        self.sent = 0
        self.signals = _Signals()
        self.httpd = None
        self.host = ""

    # -------------------------------------------------------------- données
    def _allowed_tracks(self):
        tids = []
        for pid in list(self.playlist_ids):
            pl = self.lib.get_playlist(pid)
            if pl:
                tids += [t for t in pl["tracks"] if t not in tids]
        return tids

    def manifest(self):
        pls, tracks = [], {}
        for pid in list(self.playlist_ids):
            pl = self.lib.get_playlist(pid)
            if not pl:
                continue
            ids = [t for t in pl["tracks"] if self.lib.get(t)]
            pls.append({"id": pid, "name": pl["name"], "tracks": ids,
                        "cover": bool(pl.get("cover") and Path(pl["cover"]).is_file())})
            for tid in ids:
                t = self.lib.get(tid)
                path = Path(t.get("path") or "")
                ext = path.suffix.lower()
                tracks[tid] = {
                    "title": t.get("title", ""), "artist": t.get("artist", ""), "album": t.get("album", ""),
                    "duration": float(t.get("duration") or 0), "source": t.get("source", ""),
                    "source_id": t.get("source_id", ""), "url": t.get("url", ""), "liked": bool(t.get("liked")),
                    "query": t.get("query") if isinstance(t.get("query"), dict) else None,
                    "cover": bool(t.get("cover") and Path(t["cover"]).is_file()),
                    "audio": self._audio_ext(path),
                }
        return {"pc": socket.gethostname() or "PC", "playlists": pls, "tracks": tracks}

    def _audio_ext(self, path):
        ext = path.suffix.lower()
        if not path.is_file():
            return None
        if ext in IOS_AUDIO:
            return ext[1:]
        return "mp3" if ext in CONVERT and self.converter else None

    def to_convert(self):
        """Sons des playlists cochées à convertir en MP3, dans l'ordre d'envoi."""
        out = []
        for tid in self._allowed_tracks():
            t = self.lib.get(tid)
            path = Path((t or {}).get("path") or "")
            if t and path.suffix.lower() in CONVERT and path.is_file():
                out.append((tid, str(path)))
        return out

    def file_for(self, kind, ident):
        if kind == "plcover":
            pl = self.lib.get_playlist(ident) if ident in self.playlist_ids else None
            p = pl.get("cover") if pl else ""
        else:
            t = self.lib.get(ident) if ident in self._allowed_tracks() else None
            if not t:
                return None
            p = t.get("path") if kind == "audio" else t.get("cover")
            ext = Path(p or "").suffix.lower()
            if kind == "audio" and ext in CONVERT and self.converter:
                self.converter.want(self.to_convert())
                return self.converter.wait_for(ident)
            if kind == "audio" and ext not in IOS_AUDIO:
                return None
        return p if p and Path(p).is_file() else None

    # -------------------------------------------------------------- serveur
    @property
    def address(self):
        return f"http://{self.host}/?k={self.key}"

    @property
    def app_link(self):
        return f"fourtafy://recevoir?h={self.host}&k={urllib.parse.quote(self.key)}"

    def start(self):
        owner = self

        class Handler(_Handler):
            server_owner = owner

        for port in (PORT, PORT + 1, PORT + 2, 0):
            try:
                self.httpd = ThreadingHTTPServer(("0.0.0.0", port), Handler)
                break
            except OSError:
                continue
        if not self.httpd:
            raise OSError("aucun port libre")
        self.httpd.daemon_threads = True
        self.host = f"{local_ip()}:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        srv, self.httpd = self.httpd, None
        if srv:
            threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()


class _Handler(BaseHTTPRequestHandler):
    server_owner = None   # PhoneServer

    def log_message(self, *_a):
        pass

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        o = self.server_owner
        if not is_private(self.client_address[0]):
            return self._send(403)
        url = urllib.parse.urlsplit(self.path)
        key = urllib.parse.parse_qs(url.query).get("k", [""])[0]
        if not secrets.compare_digest(key.encode(), o.key.encode()):
            return self._send(403, "Lien expiré : rescanne le QR code affiché sur le PC.".encode())
        parts = [p for p in url.path.split("/") if p]
        if not parts:
            return self._send(200, _page(o).encode(), "text/html; charset=utf-8")
        if parts == ["manifest"]:
            o.signals.event.emit("manifest", o.sent)
            if o.converter:
                o.converter.want(o.to_convert())
            return self._send(200, json.dumps(o.manifest(), ensure_ascii=False).encode(), "application/json")
        if len(parts) == 2 and parts[0] in ("audio", "cover", "plcover"):
            path = o.file_for(parts[0], parts[1])
            if not path:
                return self._send(404)
            self._file(path)
            if parts[0] == "audio":
                o.sent += 1
                o.signals.event.emit("audio", o.sent)
            return None
        return self._send(404)

    def _file(self, path):
        size = os.path.getsize(path)
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].split(",")[0].partition("-")
            start = int(a) if a else max(0, size - int(b or 0))
            end = min(size - 1, int(b)) if a and b else end
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(262144, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (ConnectionError, OSError):
            pass


def _page(o):
    """Page ouverte par l'appareil photo de l'iPhone : elle ouvre 4tafy (bouton de secours si besoin)."""
    link = o.app_link.replace("&", "&amp;")
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>4tafy</title>
<style>body{{margin:0;font:17px -apple-system,system-ui,sans-serif;background:#111;color:#f5f5f7;
display:flex;min-height:100vh;align-items:center;justify-content:center;text-align:center}}
main{{padding:28px;max-width:420px}}h1{{font-size:24px;margin:0 0 10px}}p{{color:#a1a1a6;line-height:1.45}}
a{{display:inline-block;margin-top:18px;padding:14px 26px;border-radius:999px;background:#fa2d48;color:#fff;
text-decoration:none;font-weight:600}}</style></head><body><main><h1>Recevoir les playlists du PC</h1>
<p>Touche le bouton pour ouvrir 4tafy sur ton iPhone et choisir les playlists à copier.</p>
<a href="{link}">Ouvrir dans 4tafy</a>
<p style="font-size:14px;margin-top:22px">4tafy doit être installé sur cet iPhone (version 1.13 ou plus).</p>
</main><script>setTimeout(function(){{location.href="{o.app_link}"}},400)</script></body></html>"""


class QrView(QWidget):
    """QR code dessiné à la main (pas besoin d'images), sur fond blanc arrondi."""

    def __init__(self, size=232):
        super().__init__()
        self.setFixedSize(size, size)
        self.matrix = []

    def set_text(self, text):
        self.matrix = []
        if qrcode is not None:
            q = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M)
            q.add_data(text)
            q.make(fit=True)
            self.matrix = q.get_matrix()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(self.rect()), 14, 14)
        n = len(self.matrix)
        if n:
            quiet = 14
            cell = (self.width() - 2 * quiet) / n
            p.setRenderHint(QPainter.Antialiasing, False)
            p.setBrush(QColor("#000000"))
            for y, row in enumerate(self.matrix):
                for x, on in enumerate(row):
                    if on:
                        p.drawRect(QRectF(quiet + x * cell, quiet + y * cell, cell + 0.6, cell + 0.6))
        p.end()


class PhoneSyncDialog(QDialog):
    """Fenêtre « Envoyer vers l'iPhone » : playlists à cocher + QR code à scanner."""

    def __init__(self, main, preselect=None):
        super().__init__(main)
        self.m = main
        self.setWindowTitle("Envoyer vers l'iPhone")
        self.converter = Converter(self) if Converter.available() else None
        self.server = PhoneServer(main.lib, self.converter)
        root = QVBoxLayout(self)
        root.setSizeConstraint(QLayout.SetMinimumSize)   # la fenêtre ne peut pas être plus petite que son contenu
        root.setContentsMargins(24, 22, 24, 18)
        root.setSpacing(10)
        h = QLabel("Envoyer vers l'iPhone")
        h.setObjectName("h2")
        root.addWidget(h)
        sub = QLabel("Coche les playlists, puis scanne le QR code avec l'appareil photo de l'iPhone. "
                     "Sur le même Wi-Fi, rien ne passe par internet. Pas sur le même réseau, ou pour envoyer tes "
                     "sons à quelqu'un d'autre : « Créer un lien en ligne ».")
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        root.addWidget(sub)

        body = QHBoxLayout()
        body.setSpacing(22)
        left = QVBoxLayout()
        left.setSpacing(6)
        self.list = QListWidget()
        self.list.setObjectName("phonelist")
        self.list.setMinimumWidth(300)
        pre = set(preselect or [])
        for pl in main.lib.playlists:
            it = QListWidgetItem(f"{pl['name']}  ·  {len(pl['tracks'])} sons")
            it.setData(Qt.UserRole, pl["id"])
            it.setFlags(Qt.ItemIsEnabled)   # la case se coche d'un clic n'importe où sur la ligne
            it.setCheckState(Qt.Checked if (not pre or pl["id"] in pre) else Qt.Unchecked)
            self.list.addItem(it)
        self.list.itemChanged.connect(self._sync_selection)
        self.list.itemClicked.connect(self._toggle_on_click)
        left.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.all_btn = QPushButton("Tout cocher")
        self.all_btn.setObjectName("dlg")
        self.all_btn.clicked.connect(self._toggle_all)
        row.addWidget(self.all_btn)
        row.addStretch()
        self.count = QLabel("")
        self.count.setObjectName("sub")
        row.addWidget(self.count)
        left.addLayout(row)
        body.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(8)
        self.qr = QrView()
        right.addWidget(self.qr, 0, Qt.AlignHCenter)
        steps = self.steps = QLabel("1. Ouvre l'appareil photo de l'iPhone\n2. Vise le QR code et touche le lien\n"
                                    "3. Touche « Ouvrir dans 4tafy »")
        steps.setObjectName("sub")
        steps.setWordWrap(True)
        steps.setMaximumWidth(232)
        right.addSpacing(4)
        right.addWidget(steps)
        self.addr = QLabel("")
        self.addr.setObjectName("small")
        self.addr.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.addr.setWordWrap(True)
        self.addr.setMaximumWidth(232)
        right.addWidget(self.addr)
        copy = QPushButton("Copier le lien")
        copy.setObjectName("dlg")
        copy.setToolTip("À coller dans 4tafy sur iPhone (Réglages → Recevoir des playlists du PC) "
                        "si l'appareil photo ne trouve pas le QR code")
        copy.clicked.connect(self._copy)
        right.addWidget(copy, 0, Qt.AlignLeft)
        right.addStretch()
        body.addLayout(right)
        root.addLayout(body, 1)

        foot = QHBoxLayout()
        self.status = QLabel("En attente de l'iPhone…")
        self.status.setObjectName("sub")
        self.status.setWordWrap(True)
        foot.addWidget(self.status, 1)
        self.online_btn = QPushButton("Créer un lien en ligne")
        self.online_btn.setObjectName("dlg")
        self.online_btn.setToolTip("Envoie les playlists cochées sur le site 4tafy : le lien marche de partout, "
                                   "dans un navigateur ou dans 4tafy sur iPhone, pendant 7 jours")
        self.online_btn.clicked.connect(self._online)
        foot.addWidget(self.online_btn)
        close = QPushButton("Terminé")
        close.setObjectName("dlg")
        close.clicked.connect(self.accept)
        foot.addWidget(close)
        root.addLayout(foot)

        self.server.signals.event.connect(self._on_event)
        self.link = ""            # lien affiché (Wi-Fi, ou lien en ligne une fois créé)
        self.share = None         # envoi en ligne en cours
        self.online = None        # lien en ligne créé : {code, token, url, ...}
        try:
            self.server.start()
            self.link = self.server.address
            self.qr.set_text(self.server.address)
            self.addr.setText(self.server.address)
            if self.server.host.startswith("127."):
                self.status.setText("Ce PC n'est connecté à aucun réseau : branche-le au même Wi-Fi que l'iPhone.")
        except OSError as e:
            self.status.setText(f"Impossible d'ouvrir le partage sur le réseau ({e}).")
        self._sync_selection()
        self.resize(760, 560)

    # -------------------------------------------------------------- sélection
    def _checked(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())
                if self.list.item(i).checkState() == Qt.Checked]

    def _toggle_on_click(self, it):
        it.setCheckState(Qt.Unchecked if it.checkState() == Qt.Checked else Qt.Checked)

    def _toggle_all(self):
        on = len(self._checked()) < self.list.count()
        self.list.blockSignals(True)
        for i in range(self.list.count()):
            self.list.item(i).setCheckState(Qt.Checked if on else Qt.Unchecked)
        self.list.blockSignals(False)
        self._sync_selection()

    def _sync_selection(self, *_a):
        pids = self._checked()
        self.server.playlist_ids = pids
        if self.converter:       # on prépare les MP3 pendant que tu scannes le QR code
            self.converter.want(self.server.to_convert())
        n = len({t for pid in pids for t in (self.m.lib.get_playlist(pid) or {}).get("tracks", [])})
        self.count.setText(f"{len(pids)} playlist(s) · {n} sons")
        self.all_btn.setText("Tout décocher" if len(pids) == self.list.count() and pids else "Tout cocher")

    def _copy(self):
        QGuiApplication.clipboard().setText(self.link or self.server.address)
        self.status.setText("Lien copié.")

    # -------------------------------------------------------------- lien en ligne (site 4tafy)
    def _online(self):
        from . import online_share
        if self.online:                         # le bouton sert alors à supprimer le lien
            try:
                online_share.delete(self.online)
            except online_share.ShareError as e:
                return self.status.setText(str(e))
            self.online = None
            self.link = self.server.address
            self.qr.set_text(self.server.address)
            self.addr.setText(self.server.address)
            self.steps.setText("1. Ouvre l'appareil photo de l'iPhone\n2. Vise le QR code et touche le lien\n"
                               "3. Touche « Ouvrir dans 4tafy »")
            self.online_btn.setText("Créer un lien en ligne")
            self.list.setEnabled(True)
            self.all_btn.setEnabled(True)
            return self.status.setText("Lien en ligne supprimé : plus personne ne peut l'ouvrir.")
        if self.share:                          # envoi en cours : le bouton l'annule
            self.share.cancel()
            return self.status.setText("Annulation…")
        if not self._checked():
            return self.status.setText("Coche au moins une playlist.")
        self.share = online_share.OnlineShare(self.server, self)
        from .i18n import tr
        self.share.progress.connect(lambda done, total, text: self.status.setText(
            f"{tr(text)}  ({round(100 * done / max(1, total))} %)"))
        self.share.finished.connect(self._online_done)
        self.share.failed.connect(self._online_failed)
        self.list.setEnabled(False)
        self.all_btn.setEnabled(False)
        self.online_btn.setText("Annuler l'envoi")
        self.share.start()

    def _online_done(self, info):
        from . import online_share
        self.share = None
        self.online = info
        online_share.remember(self.m.settings, info)
        self.link = info["url"]
        self.qr.set_text(info["url"])
        self.addr.setText(info["url"])
        self.steps.setText("Envoie ce lien à qui tu veux : il s'ouvre dans un navigateur (écouter, télécharger) "
                           "ou dans 4tafy sur iPhone. Il s'efface tout seul dans 7 jours.")
        self.online_btn.setText("Supprimer le lien")
        QGuiApplication.clipboard().setText(info["url"])
        self.status.setText(f"Lien en ligne prêt ({info.get('tracks', 0)} sons) et copié. Tu peux fermer cette fenêtre.")

    def _online_failed(self, msg):
        self.share = None
        self.list.setEnabled(True)
        self.all_btn.setEnabled(True)
        self.online_btn.setText("Créer un lien en ligne")
        self.status.setText(msg)

    def _on_event(self, kind, sent):
        if kind == "manifest" and not sent:
            self.status.setText("iPhone connecté : choisis les playlists sur l'iPhone, puis touche « Recevoir ».")
        elif kind == "audio":
            self.status.setText(f"{sent} son(s) envoyé(s) à l'iPhone. Garde cette fenêtre ouverte jusqu'à la fin.")

    def done(self, r):
        if self.share:
            self.share.cancel()
        self.server.stop()
        if self.converter:
            self.converter.close()
        super().done(r)
