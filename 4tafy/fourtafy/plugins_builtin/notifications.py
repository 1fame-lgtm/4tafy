"""Plugin intégré 4tafy : NOTIFICATIONS — une notification à chaque nouveau son, et une icône dans la
zone de notification (à côté de l'horloge) pour piloter la musique."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QCheckBox, QLabel, QMenu, QSystemTrayIcon, QVBoxLayout, QWidget

from fourtafy.plugins_builtin._live import live_panel_module

PLUGIN = {
    "id": "notifications",
    "name": "Notifications",
    "type": "panel",
    "category": "direct",
    "version": "1.0",
    "author": "4tafy",
    "description": "Affiche une notification à chaque nouveau son et ajoute une icône près de l'horloge pour mettre "
                   "en pause, passer au suivant ou rouvrir 4tafy.",
}


class NotifPanel(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        self.main = api.main
        self.tray = None
        self._last = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        self.enabled = QCheckBox("Activer les notifications et l'icône près de l'horloge")
        self.enabled.toggled.connect(self._toggle)
        lay.addWidget(self.enabled)
        self.only_bg = QCheckBox("Seulement quand 4tafy n'est pas au premier plan")
        self.only_bg.setChecked(api.load("only_bg", True))
        self.only_bg.toggled.connect(lambda v: api.save("only_bg", v))
        lay.addWidget(self.only_bg)
        self.notify = QCheckBox("Notifier à chaque nouveau son")
        self.notify.setChecked(api.load("notify", True))
        self.notify.toggled.connect(lambda v: api.save("notify", v))
        lay.addWidget(self.notify)
        self.status = QLabel("")
        self.status.setObjectName("small")
        lay.addWidget(self.status)
        api.player.track_changed.connect(self._on_track)
        api.player.playing_changed.connect(lambda _p: self._menu_texts())
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.enabled.setEnabled(False)
            self.status.setText("La zone de notification n'est pas disponible sur ce système.")
        elif api.load("enabled", False):
            self.enabled.setChecked(True)

    def _toggle(self, on):
        self.api.save("enabled", on)
        if on and self.tray is None:
            self.tray = QSystemTrayIcon(self.main.windowIcon(), self)
            self.tray.setToolTip("4tafy")
            menu = QMenu()
            self.a_play = QAction("Lecture", menu, triggered=lambda: self.main.toggle_play())
            menu.addAction(self.a_play)
            menu.addAction(QAction("Son suivant", menu, triggered=lambda: self.api.player.next()))
            menu.addAction(QAction("Son précédent", menu, triggered=lambda: self.api.player.prev()))
            menu.addAction(QAction("J'aime", menu, triggered=lambda: self.main._like_current()))
            menu.addSeparator()
            menu.addAction(QAction("Ouvrir 4tafy", menu, triggered=lambda: self._show_main()))
            self._menu = menu
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(self._activated)
            self.tray.messageClicked.connect(self._show_main)
            self.tray.show()
            self._menu_texts()
        elif not on and self.tray is not None:
            self.tray.hide()
            self.tray.deleteLater()
            self.tray = None

    def _activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self._show_main()
        elif reason == QSystemTrayIcon.MiddleClick:
            self.main.toggle_play()

    def _show_main(self):
        if self.main.isMinimized() or not self.main.isVisible():      # une fenêtre agrandie le reste
            self.main.setWindowState(self.main.windowState() & ~Qt.WindowMinimized)
            self.main.show()
        self.main.raise_()
        self.main.activateWindow()

    def _menu_texts(self):
        if self.tray is not None:
            self.a_play.setText("Pause" if self.api.player.is_playing() else "Lecture")

    def _on_track(self, t):
        if self.tray is None or not t:
            return
        label = f"{t['title']} — {t['artist']}" if t["artist"] else t["title"]
        self.tray.setToolTip(f"4tafy : {label}"[:127])
        if t["id"] == self._last or not self.notify.isChecked():
            return
        self._last = t["id"]
        if self.only_bg.isChecked() and self.main.isActiveWindow() and not self.main.isMinimized():
            return
        from fourtafy import graphics as gfx
        from PySide6.QtGui import QIcon
        icon = QIcon(gfx.track_cover(t, 128, 10))
        # léger délai : le titre est parfois changé deux fois de suite (son illisible sauté…)
        QTimer.singleShot(400, lambda: self.tray and self.api.player.current_id == t["id"] and
                          self.tray.showMessage(t["title"], t["artist"] or "4tafy", icon, 4000))

    def shutdown(self):
        if self.tray is not None:
            self.tray.hide()
            self.tray.deleteLater()
            self.tray = None


panel, stop = live_panel_module(NotifPanel)
