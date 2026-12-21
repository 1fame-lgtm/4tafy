"""Auto-test de démarrage (surtout pour vérifier 4tafy.exe après un build).

FOURTAFY_SELFTEST=<fichier.json> : 4tafy s'ouvre, vérifie ses composants, écrit le rapport puis se ferme.
FOURTAFY_SELFTEST_AUDIO=<son> (facultatif) : vérifie aussi que le lecteur sait ouvrir ce fichier.
"""
import json
import os
import sys
import traceback

from PySide6.QtCore import QTimer


def schedule(win):
    out = os.environ.get("FOURTAFY_SELFTEST")
    if not out:
        return
    QTimer.singleShot(2500, lambda: _run(win, out))


def _check(report, name, fn):
    try:
        report[name] = fn()
    except Exception as e:
        report[name] = f"ERREUR : {type(e).__name__} : {e}"
        report.setdefault("errors", []).append(name)


def _run(win, out):
    from PySide6.QtWidgets import QApplication
    report = {"frozen": bool(getattr(sys, "frozen", False)), "python": sys.version.split()[0]}

    def plugins():
        from . import plugins as P
        found = P.discover()
        bad = {p.id: p.error for p in found if not p.ok}
        if bad:
            raise RuntimeError(json.dumps(bad, ensure_ascii=False)[:600])
        return f"{len(found)} effets et outils chargés"

    def ytdlp():
        import yt_dlp
        return f"{yt_dlp.version.__version__} ({os.path.basename(os.path.dirname(os.path.dirname(yt_dlp.__file__)))})"

    def science():
        import numpy
        import scipy.signal
        x = scipy.signal.lfilter([1.0], [1.0, -0.5], numpy.ones(8))
        return f"numpy {numpy.__version__}, scipy ok ({x[-1]:.3f})"

    def encoders():
        import lameenc
        import soundfile
        import mutagen
        enc = lameenc.Encoder()
        enc.set_channels(2)
        enc.set_in_sample_rate(44100)
        enc.set_bit_rate(128)
        return f"lameenc ok, soundfile {soundfile.__version__}, mutagen {mutagen.version_string}"

    def javascript():
        """Moteur JavaScript de yt-dlp (Deno) et ses scripts YouTube (yt-dlp-ejs) : présents et qui démarrent."""
        import importlib.util
        import subprocess
        from .ytguard import deno_path
        deno = deno_path()
        if not deno:
            raise RuntimeError("Deno introuvable")
        out = subprocess.run([deno, "--version"], capture_output=True, text=True, timeout=60,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.split("\n")[0]
        if not importlib.util.find_spec("yt_dlp_ejs"):
            raise RuntimeError("yt-dlp-ejs manquant")
        return f"{out.strip()}, yt-dlp-ejs ok"

    def tiktok():
        import curl_cffi
        return f"curl_cffi {curl_cffi.__version__}"

    def ssl_mode():
        from . import net
        return net.mode

    def lyrics():
        from . import lyrics as L
        lines = L.parse("[00:01.00]Bonjour tout le monde\n[00:03.00]Deuxième ligne", 0, 0, "")
        return f"{len(lines)} lignes, {len(lines[0].words)} mots"

    def windows_media():
        if QApplication.platformName() != "windows":
            return "non testé (pas de fenêtre Windows)"
        if win.winmedia is None:
            raise RuntimeError("contrôles multimédia de Windows non reliés")
        return "panneau multimédia de Windows relié"

    def audio():
        path = os.environ.get("FOURTAFY_SELFTEST_AUDIO")
        if not path:
            return "non testé"
        from PySide6.QtCore import QEventLoop, QUrl
        from PySide6.QtMultimedia import QMediaPlayer
        mp = QMediaPlayer()
        mp.setSource(QUrl.fromLocalFile(path))
        loop_end = __import__("time").time() + 6
        while mp.mediaStatus() not in (QMediaPlayer.LoadedMedia, QMediaPlayer.InvalidMedia) and \
                __import__("time").time() < loop_end:
            QApplication.processEvents(QEventLoop.AllEvents, 50)
        st = mp.mediaStatus()
        if st != QMediaPlayer.LoadedMedia:
            raise RuntimeError(f"statut {st}, erreur « {mp.errorString()} »")
        return f"fichier ouvert, durée {mp.duration() / 1000:.0f} s"

    def iphone():
        import json as _j
        import urllib.request
        from .phone_sync import Converter, PhoneServer, QrView
        q = QrView()
        q.set_text("http://192.168.1.2:8766/?k=test")
        if not q.matrix:
            raise RuntimeError("QR code impossible (module qrcode absent)")
        srv = PhoneServer(win.lib)
        srv.start()
        try:
            port = srv.host.split(":")[1]
            data = _j.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/manifest?k={srv.key}", timeout=5).read())
        finally:
            srv.stop()
        from . import share_link
        back = share_link.decode(share_link.encode("é", [{"url": "https://youtu.be/dQw4w9WgXcQ", "title": "t"}]))
        if back["tracks"][0]["vid"] != "dQw4w9WgXcQ":
            raise RuntimeError("lien de partage illisible")
        return f"QR {len(q.matrix)}×{len(q.matrix)}, lien de partage ok, serveur ok ({len(data['playlists'])} playlists), "                f"MP3 {'ok' if Converter.available() else 'absent'}"

    def wallpaper():
        """Fond animé : avec FOURTAFY_SELFTEST_WALL=<gif ou vidéo>, vérifie qu'une image s'affiche."""
        path = os.environ.get("FOURTAFY_SELFTEST_WALL")
        if not path:
            return "non testé"
        import time as _t
        from PySide6.QtWidgets import QApplication as _A
        old = win.settings["wallpaper"]
        win.settings["wallpaper"] = path
        try:
            win.bg.reload()
            end = _t.time() + 12
            while win.bg._frame is None and _t.time() < end:
                _A.processEvents()
                _t.sleep(0.02)
            if win.bg._frame is None:
                raise RuntimeError(f"aucune image du fond animé (pause {win.bg._paused}, vidéo {win.bg._video is not None}, "
                                   f"visible {win.isVisible()}, état {win.bg._video.mediaStatus() if win.bg._video else None})")
            img = win.bg._frame[0]
            return f"image {img.width()}×{img.height()} ({'vidéo' if win.bg._video else 'GIF'})"
        finally:
            win.settings["wallpaper"] = old
            win.bg.reload()

    def mixes_check():
        """Daily Mix et « Faits pour toi » : calcul sur la bibliothèque + pochettes dessinées (rien n'est écrit)."""
        from . import mixes
        d = mixes.compute(win.lib)
        for mx in d["daily"] + d["special"]:
            if win.mix_cover(mx, 150, 10).isNull():
                raise RuntimeError(f"pochette vide pour {mx['name']}")
        return f"{len(d['daily'])} Daily Mix, {len(d['special'])} autres, {sum(len(x['ids']) for x in d['daily'])} sons"

    for name, fn in (("iphone", iphone), ("mixes", mixes_check), ("plugins", plugins), ("yt_dlp", ytdlp), ("javascript", javascript), ("calcul", science), ("encodeurs", encoders),
                     ("tiktok", tiktok), ("https", ssl_mode), ("paroles", lyrics), ("windows", windows_media),
                     ("audio", audio), ("fond_anime", wallpaper)):
        _check(report, name, fn)
    report["ok"] = not report.get("errors")
    try:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
    except OSError:
        traceback.print_exc()
    win._really_quit = True   # vraiment quitter (sinon la fenêtre se cache près de l'horloge)
    win.close()
    QApplication.instance().exit(0 if report["ok"] else 3)
