"""Point d'entrée de l'application."""
import os
import sys

# Qt Multimedia / FFmpeg sont très bavards dans la console (version d'FFmpeg, infos des fichiers…).
# On coupe ces messages d'information ; mettre FOURTAFY_DEBUG=1 pour les revoir.
if not os.environ.get("FOURTAFY_DEBUG"):
    os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia*=false")

from PySide6.QtCore import QEvent, QObject, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtWidgets import (QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QApplication,  # noqa: E402
                               QComboBox, QScrollBar)

from .config import APP_NAME, DATA_DIR, ensure_dirs  # noqa: E402

LAUNCHERS = {"py.exe", "pyw.exe", "python.exe", "pythonw.exe", "python3.exe"}


def _console_owners():
    """Noms des programmes qui partagent la console de 4tafy (Windows)."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    pids = (wintypes.DWORD * 16)()
    n = k32.GetConsoleProcessList(pids, 16)
    names = []
    for pid in pids[:n]:
        if pid == os.getpid():
            continue
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        name = "?"
        if h:
            buf = ctypes.create_unicode_buffer(512)
            size = wintypes.DWORD(512)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                name = os.path.basename(buf.value).lower()
            k32.CloseHandle(h)
        names.append(name)
    return names


def _hide_console():
    """Cache la fenêtre du terminal quand 4tafy a été lancé par double-clic (main.py ou le .bat).

    Si tu lances 4tafy toi-même depuis un terminal déjà ouvert, on n'y touche pas
    (tu gardes les messages). FOURTAFY_DEBUG=1 garde toujours la console visible.
    """
    if sys.platform != "win32" or os.environ.get("FOURTAFY_DEBUG"):
        return
    try:
        import ctypes
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if not hwnd:
            return  # lancé avec pythonw / 4tafy.pyw : pas de console du tout
        others = _console_owners()
        launched_by_us = os.environ.get("FOURTAFY_HIDE_CONSOLE") == "1"
        only_launchers = all(n in LAUNCHERS for n in others)  # double-clic sur main.py
        if not (launched_by_us or only_launchers):
            return
        ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE (console classique)
        # Windows Terminal ne se cache pas : on relance 4tafy avec pythonw (sans terminal)
        # puis on quitte, ce qui ferme le terminal.
        pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        script = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
        if os.path.exists(pythonw) and os.path.isfile(script) and not os.environ.get("FOURTAFY_RELAUNCHED"):
            import subprocess
            env = dict(os.environ, FOURTAFY_RELAUNCHED="1")
            env.pop("FOURTAFY_HIDE_CONSOLE", None)
            subprocess.Popen([pythonw, script, *sys.argv[1:]], env=env, cwd=os.path.dirname(script),
                             creationflags=0x00000008 | 0x00000200,  # DETACHED_PROCESS | NEW_PROCESS_GROUP
                             close_fds=True)
            os._exit(0)
    except Exception:
        pass


def _quiet_native_logs():
    """Envoie les messages techniques (FFmpeg, yt-dlp…) dans ~/4tafy/4tafy.log.

    - avec une console : les erreurs Python restent visibles dans la console ;
    - sans console (pythonw / 4tafy.pyw) : tout va dans le journal, au lieu de faire planter
      les bibliothèques qui écrivent dans une sortie inexistante.
    """
    if os.environ.get("FOURTAFY_DEBUG"):
        return
    try:
        ensure_dirs()
        log = open(DATA_DIR / "4tafy.log", "w", encoding="utf-8", errors="replace", buffering=1)
        if sys.stderr is None or sys.stdout is None:  # pas de console
            if sys.stdout is None:
                sys.stdout = log
            if sys.stderr is None:
                sys.stderr = log
            return
        sys.stderr.flush()
        console = os.dup(2)
        os.dup2(log.fileno(), 2)
        sys.stderr = os.fdopen(console, "w", encoding="utf-8", errors="replace", buffering=1)
    except OSError:
        pass


class WheelGuard(QObject):
    """La molette ne modifie plus les curseurs, listes déroulantes et champs numériques (on les changeait
    sans le vouloir en faisant défiler une page) : elle fait défiler la page à la place.
    Exception : les widgets marqués setProperty("wheel_ok", True) (aucun depuis 1.19 : même le volume est protégé)."""

    def eventFilter(self, obj, e):
        if e.type() != QEvent.Wheel or not isinstance(obj, (QAbstractSlider, QComboBox, QAbstractSpinBox)):
            return False
        if isinstance(obj, QScrollBar) or obj.property("wheel_ok"):
            return False
        w = obj.parentWidget()
        while w is not None and not isinstance(w, QAbstractScrollArea):
            w = w.parentWidget()
        if w is not None:  # on fait défiler la page qui contient le réglage
            bar = w.horizontalScrollBar() if e.angleDelta().y() == 0 else w.verticalScrollBar()
            from .fx import STATE, smooth_scroll
            if not (bar is w.verticalScrollBar() and STATE["motion"] and e.pixelDelta().isNull()
                    and bar.maximum() > bar.minimum() and smooth_scroll(bar, e.angleDelta().y() / 120.0)):
                QApplication.sendEvent(bar, e)
        return True


_MUTEX = None


def _instance_name():
    import hashlib
    from .config import DATA_DIR
    return "4tafy-" + hashlib.md5(str(DATA_DIR).lower().encode()).hexdigest()[:12]


def _first_instance():
    """Verrou système pris DÈS le lancement (avant Qt) : si on lance 4tafy dix fois d'affilée, un seul passe.
    Les autres préviennent le premier (sa fenêtre revient) puis s'arrêtent. Le système libère le verrou tout
    seul si 4tafy se ferme ou plante."""
    global _MUTEX
    if sys.platform != "win32" or os.environ.get("FOURTAFY_SELFTEST"):
        return True
    # relance (Ctrl+R, langue, mise à jour) : l'ancien 4tafy est en train de se fermer, on attend qu'il libère
    # le verrou au lieu de le réveiller
    restarted = os.environ.pop("FOURTAFY_RESTARTED", None) is not None
    try:
        import ctypes
        import time
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = ctypes.c_void_p
        end = time.time() + (15 if restarted else 0)
        while True:
            h = k32.CreateMutexW(None, False, "Local\\" + _instance_name())
            if not h:
                return True
            if ctypes.get_last_error() != 183:      # 183 = ERROR_ALREADY_EXISTS : un 4tafy tourne ou démarre
                _MUTEX = h                          # gardé ouvert tant que 4tafy vit
                return True
            k32.CloseHandle(ctypes.c_void_p(h))
            if time.time() >= end:
                return False
            time.sleep(0.2)
    except Exception:
        pass
    return True


def release_instance_lock():
    """Avant une relance : le nouveau 4tafy doit pouvoir prendre le verrou."""
    global _MUTEX
    if _MUTEX:
        try:
            import ctypes
            ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(_MUTEX))
        except Exception:
            pass
        _MUTEX = None


def _wake_first(seconds=10.0):
    """Un autre 4tafy a le verrou : on lui demande de montrer sa fenêtre (il peut être encore en train de
    démarrer, on réessaie quelques secondes)."""
    import time
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtNetwork import QLocalSocket
    _wake_first.app = QCoreApplication.instance() or QCoreApplication(sys.argv)   # gardée en vie
    end = time.time() + seconds
    while time.time() < end:
        sock = QLocalSocket()
        sock.connectToServer(_instance_name())
        if sock.waitForConnected(300):
            sock.write(b"show")
            sock.flush()
            sock.waitForBytesWritten(400)
            sock.disconnectFromServer()
            return
        time.sleep(0.25)


def _single_instance(app):
    """Un seul 4tafy à la fois : relancer 4tafy (ouvert, réduit ou en arrière-plan) ramène simplement sa fenêtre.
    Renvoie le serveur local, ou None si un 4tafy tourne déjà (il vient d'être prévenu)."""
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    name = _instance_name()
    sock = QLocalSocket()
    sock.connectToServer(name)
    if sock.waitForConnected(400):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(400)
        sock.disconnectFromServer()
        return None
    QLocalServer.removeServer(name)     # serveur resté d'un 4tafy qui a planté
    server = QLocalServer(app)
    server.listen(name)
    return server


def run():
    restarted = "FOURTAFY_RESTARTED" in os.environ     # relance (Ctrl+R, changement de profil…) : pas de « Qui écoute ? »
    from . import config as _cfg, profiles
    _cfg.set_profile(profiles.startup_profile())        # profil d'écoute, avant de lire le moindre réglage
    if not _first_instance():           # déjà lancé (ou en train de se lancer) : on réveille l'autre et on part
        _hide_console()
        _wake_first()
        sys.exit(0)
    from .frozen import use_updated_ytdlp
    use_updated_ytdlp()  # version .exe : yt-dlp à jour (téléchargé), avant le premier « import yt_dlp »
    _hide_console()
    _quiet_native_logs()
    from .net import setup_ssl
    setup_ssl()  # HTTPS : certificats de Windows (corrige « CERTIFICATE_VERIFY_FAILED »)
    if sys.platform == "win32":
        try:  # icône propre dans la barre des tâches Windows
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("4tafy.player")
        except Exception:
            pass
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    from . import i18n
    from .config import Settings
    i18n.install(Settings()["language"])   # langue de l'interface, avant de créer la moindre fenêtre
    app = QApplication(sys.argv)
    i18n.install_filter(app)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app._wheel_guard = WheelGuard(app)
    app.installEventFilter(app._wheel_guard)
    from .fx import SmoothWheel
    app._smooth_wheel = SmoothWheel(app)          # défilement doux à la molette (pages et listes)
    app.installEventFilter(app._smooth_wheel)

    server = None
    if not os.environ.get("FOURTAFY_SELFTEST"):
        server = _single_instance(app)
        if server is None:
            sys.exit(0)          # 4tafy tourne déjà : sa fenêtre revient au premier plan
    who = None
    ask = not restarted and profiles.should_ask()
    if ask or profiles.SWITCHED:
        from .config import Settings as _S
        from .profile_ui import WhoIsListening
        who = WhoIsListening.choose(_S().colors, None if ask else _cfg.PROFILE_ID)
        if who is None:
            sys.exit(0)                                  # fenêtre « Qui écoute ? » fermée : on quitte
        if who.choice != _cfg.PROFILE_ID:
            _cfg.set_profile(who.choice)       # (la langue reste celle déjà installée)
        profiles.set_current(who.choice)
    from .main_window import MainWindow
    if who is None:
        win = MainWindow()
        win.show()
    else:                       # la même fenêtre continue : l'écran de choix devient 4tafy (arrival.py)
        from . import arrival, fx
        fx.HOLD = True
        MainWindow.on_step, MainWindow.start_max = who.cover.built, who.isMaximized()
        win = MainWindow()
        MainWindow.on_step, MainWindow.start_max = None, False
        arrival.hand_over(who, win)
        who = None
    if server is not None:
        app._instance_server = server
        server.newConnection.connect(lambda: (server.nextPendingConnection(), win.show_main()))
    from .selftest import schedule
    schedule(win)  # seulement si FOURTAFY_SELFTEST est défini (vérification d'un build)
    sys.exit(app.exec())
