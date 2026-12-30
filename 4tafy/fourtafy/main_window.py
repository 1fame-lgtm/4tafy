"""Fenêtre principale de 4tafy : barre latérale, pages, barre de lecture."""
import datetime
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPropertyAnimation, QRect, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontMetrics, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                               QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPushButton, QSizePolicy,
                               QSpacerItem, QStackedWidget, QVBoxLayout, QWidget)

from . import graphics as gfx
from .config import AUDIO_EXTENSIONS, COVERS_DIR, IMAGE_FILTER, VERSION, Settings, ensure_dirs
from .i18n import tr
from .importer import ImportWorker
from .artist_page import ArtistPage
from .karaoke import KaraokePage
from .library import Library
from .pages import HomePage, ImportPage, QueuePage, TrackListPage
from .player import REPEAT_OFF, REPEAT_ONE, Player
from .settings_page import SettingsPage
from .studio_page import StudioPage
from .taskbar import LIKE, NEXT, PLAY, PREV, TaskbarButtons
from .plugins_page import PluginsPage
from .themes import build_qss, on_color
from .chrome import ContentFrame, DragArea, TrafficLights, WindowBackground, WindowOutline
from .widgets import ArtistLabel, artist_names, fmt_time

AUDIO_FILTER = "Audio (" + " ".join(f"*{e}" for e in sorted(AUDIO_EXTENSIONS)) + " *.m3u *.m3u8)"


class EditTrackDialog(QDialog):
    def __init__(self, parent, track):
        super().__init__(parent)
        self.setWindowTitle("Modifier les infos")
        self.track = track
        self.new_cover = None
        lay = QHBoxLayout(self)
        lay.setSpacing(18)
        left = QVBoxLayout()
        self.cover = QLabel()
        self.cover.setFixedSize(180, 180)
        self.cover.setPixmap(gfx.track_cover(track, 180, 8))
        left.addWidget(self.cover)
        b = QPushButton("Changer la pochette…")
        b.setObjectName("dlg")
        b.clicked.connect(self._pick)
        left.addWidget(b)
        left.addStretch()
        lay.addLayout(left)
        form = QFormLayout()
        self.title = QLineEdit(track["title"])
        self.artist = QLineEdit(track["artist"])
        self.album = QLineEdit(track["album"])
        form.addRow("Titre", self.title)
        form.addRow("Artiste", self.artist)
        form.addRow("Album", self.album)
        right = QVBoxLayout()
        right.addLayout(form)
        right.addStretch()
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("Enregistrer")
        bb.button(QDialogButtonBox.Cancel).setText("Annuler")
        for btn in bb.buttons():
            btn.setObjectName("dlg")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        right.addWidget(bb)
        lay.addLayout(right, 1)
        self.resize(560, 240)

    def _pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "Pochette", str(Path.home() / "Pictures"), IMAGE_FILTER)
        if path:
            self.new_cover = path
            pm = gfx.load_square(path, 180)
            if pm:
                self.cover.setPixmap(pm)


class MainWindow(QMainWindow):
    NAV = [
        ("Ma musique", [("home", "Accueil", "home"), ("library", "Bibliothèque", "library"),
                        ("liked", "Titres likés", "heart_full"), ("queue", "File d'attente", "queue")]),
    ]
    # barre d'icônes de gauche (refonte « lecteur au centre »)
    RAIL = [("home", "Accueil", "home"), ("library", "Bibliothèque", "library"), ("liked", "Titres likés", "heart_full"),
            ("queue", "File d'attente", "queue"), ("studio", "Studio", "sliders"), ("plugins", "Effets", "wand"),
            ("import", "Importer", "download")]
    # outils : dans le menu du bouton rouage, en haut à droite
    TOOLS = [("import", "Importer", "download"), ("studio", "Studio", "sliders"), ("plugins", "Effets", "wand"),
             ("settings", "Personnaliser", "brush"), ("params", "Paramètres", "gear")]

    start_max = False     # l'écran « Qui écoute ? » était agrandi : 4tafy s'ouvre agrandi
    on_step = None        # arrivée depuis « Qui écoute ? » : appelée avec l'avancement (0 à 1) pendant la construction

    def _built(self, k):
        if MainWindow.on_step:
            MainWindow.on_step(k)

    def __init__(self):
        super().__init__()
        ensure_dirs()
        self.settings = Settings()
        from . import studio_dsp
        studio_dsp.CREATED_FORMAT = self.settings["created_format"]   # FLAC sans perte par défaut
        self.lib = Library()
        from . import altsource, audio_out, ytguard
        ytguard.configure(self.settings)
        altsource.configure(self.settings)
        ytguard.update_ytdlp_background()  # yt-dlp à jour (tous les 3 jours, en arrière-plan)
        audio_out.watch()
        audio_out.set_wanted(self.settings["audio_device"])  # avant le lecteur : il démarre sur la bonne sortie
        audio_out.notifier.unplugged.connect(self._on_output_unplugged)
        self.player = Player(self.lib)
        from .live_eq import LiveEQ
        self.eq = LiveEQ(self)   # égaliseur en direct (bouton à côté du micro des paroles)
        from .live_stage import LiveStage
        self.stage = LiveStage(self)   # mode scène : le son comme en concert (bouton à gauche de l'égaliseur)
        self.worker = ImportWorker(self.lib, self.settings)
        from .lyrics_index import LyricsIndex
        self.lyrics_index = LyricsIndex(self.lib)   # recherche dans les paroles
        self.lyrics_index.start_prefetch()
        self._icon_bindings = []
        self._seeking = False
        self.view = ("home", None)
        self._back, self._fwd = [], []
        self._navigating = False

        # fenêtre sans bordure Windows (on dessine nous-mêmes coins arrondis + ombre)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("4tafy")
        self.resize(1360, 860)
        self.setMinimumSize(1000, 660)
        self.setAcceptDrops(True)
        self.immersive = False                    # paroles en plein écran (F11)

        self.bg = WindowBackground(self.settings)
        self.setCentralWidget(self.bg)
        root = QVBoxLayout(self.bg)
        root.setSpacing(0)
        top = QHBoxLayout()
        top.setSpacing(0)
        self._built(0.04)
        top.addWidget(self._build_sidebar())
        self._built(0.18)
        self.main_panel = ContentFrame(self.bg)
        self.main_panel.setObjectName("content")
        ml = QVBoxLayout(self.main_panel)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(0)
        self._toolbar = self._build_toolbar()
        ml.addWidget(self._toolbar)
        self.main_panel.grid.top = 52              # le quadrillage commence sous la barre du haut
        self.stack = QStackedWidget()
        ml.addWidget(self.stack, 1)
        top.addWidget(self.main_panel, 1)
        root.addLayout(top, 1)
        from .chrome import CapsuleWrap
        self.bar_wrap = CapsuleWrap(self._build_player_bar())   # thème Liquid Glass : capsule flottante
        root.addWidget(self.bar_wrap)
        self.outline = WindowOutline(self.bg)
        self.bg.capsule = self.bar
        self.main_panel.installEventFilter(self)      # la capsule suit la taille de la zone de contenu

        self.home = HomePage(self)
        self.tracks_page = TrackListPage(self)
        self.import_page = ImportPage(self)
        self.queue_page = QueuePage(self)
        self._built(0.24)
        self.settings_page = SettingsPage(self)
        self._built(0.32)
        self.studio_page = StudioPage(self)
        self._built(0.38)
        self.plugins_page = PluginsPage(self)
        self._built(0.46)
        self.lyrics_page = KaraokePage(self)
        self.artist_page = ArtistPage(self)
        # sortie haute qualité (Paramètres → Qualité audio) : tous les sons passent par la chaîne 4tafy. Le fondu
        # enchaîné (Mode DJ) et le retour Discord vivent dans cette chaîne : ils l'allument aussi
        from . import live_tap
        live_tap.hq_wanted = lambda: bool(self.settings["hq_output"]) or live_tap.crossfade > 0 or bool(live_tap.taps)
        QTimer.singleShot(0, lambda: live_tap.route(self.player))
        from .wrapped import WrappedPage
        self.wrapped_page = WrappedPage(self)    # 4tafy Wrapped : bilan de l'année en image
        from .blindtest import BlindTestPage
        from .clip import ClipPage
        from .success import SuccessPage, Watcher
        self.success = Watcher(self)
        self.blind_page, self.success_page, self.clip_page = BlindTestPage(self), SuccessPage(self), ClipPage(self)
        for p in (self.home, self.tracks_page, self.import_page, self.queue_page, self.settings_page,
                  self.blind_page, self.success_page, self.clip_page,
                  self.settings_page.params_page, self.studio_page, self.plugins_page, self.lyrics_page,
                  self.artist_page, self.wrapped_page):
            self.stack.addWidget(p)

        self.toast_lbl = QLabel(self.bg)
        self.toast_lbl.hide()
        self._fade_lbl = QLabel(self.bg)     # fondu entre les pages (voir _fade_out_page)
        self._fade_lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._fade_lbl.hide()
        self._fade_fx = QGraphicsOpacityEffect(self._fade_lbl)
        self._fade_lbl.setGraphicsEffect(self._fade_fx)
        self._fade_anim = QPropertyAnimation(self._fade_fx, b"opacity", self)
        self._fade_anim.setDuration(180)
        self._fade_anim.setStartValue(1.0)
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._fade_anim.finished.connect(self._fade_lbl.hide)
        self._fade_slide = QPropertyAnimation(self._fade_lbl, b"pos", self)
        self._fade_slide.setDuration(200)
        self._fade_slide.setEasingCurve(QEasingCurve.OutCubic)
        self._toast_timer = QTimer(self, singleShot=True, interval=2800, timeout=self._toast_hide)

        self._theme_timer = QTimer(self, singleShot=True, interval=60, timeout=self.apply_theme)
        self._refresh_timer = QTimer(self, singleShot=True, interval=500, timeout=self.refresh_all)
        self._anim = QTimer(self, interval=110, timeout=self._animate)
        self._anim.start()

        # signaux
        p = self.player
        p.track_changed.connect(self._on_track)
        p.playing_changed.connect(self._on_playing)
        p.playing_changed.connect(lambda on: self.studio_page.pause() if on else None)
        p.playing_changed.connect(lambda on: self.plugins_page.pause() if on else None)
        p.position_changed.connect(self._on_position)
        p.duration_changed.connect(lambda d: self.seek.setRange(0, max(0, d)))
        p.queue_changed.connect(lambda: self.queue_page.refresh() if self.view[0] == "queue" else None)
        p.error.connect(self.toast)
        self.worker.library_changed.connect(self.schedule_refresh)
        from .sync import SyncService
        self.sync = SyncService(self)                 # mêmes playlists sur tous les appareils
        self.sync.changed.connect(self.settings_page.show_sync)
        self.worker.log.connect(lambda msg, lvl: self.toast(msg) if lvl == "err" else None)

        # réglages de lecture restaurés
        self.vol.setValue(self.settings["volume"])
        self.player.set_volume(self.settings["volume"])
        self.player.shuffle = self.settings["shuffle"]
        self.player.repeat = self.settings["repeat"]

        # Découvertes : à la fin d'une playlist, des sons similaires qu'on n'a pas encore
        from .discover import Discover
        self.discover = Discover(self)
        if self.settings["check_updates"]:
            QTimer.singleShot(4000, self._check_updates_quietly)

        # boutons dans l'aperçu de la barre des tâches Windows (survol de l'icône)
        self.taskbar = TaskbarButtons(self, self._taskbar_click)

        self._shortcuts()
        self.worker.start()
        if MainWindow.start_max:
            self.setWindowState(Qt.WindowMaximized)
        self._built(0.52)
        self.apply_theme()
        self._built(0.88)
        self.show_home()
        self._built(0.94)
        self.winmedia = None
        # forme d'onde, mini-lecteur, icône près de l'horloge (musique en arrière-plan)
        from .nowplaying import MiniPlayer, WaveLoader
        self.waves = WaveLoader(self)
        self.waves.ready.connect(self._on_wave)
        self.mini = MiniPlayer(self)
        self.mini.expand_requested.connect(self.exit_mini)
        self.tray = None
        self._really_quit = False
        self.update_tray()
        self.seek.info = self._seek_info           # bulle au survol de la forme d'onde
        self.mini.seek.info = self._seek_info
        from .queue_panel import QueuePanel
        self.queue_panel = QueuePanel(self)       # file d'attente qui glisse à droite
        if self.settings["side_collapsed"]:
            self.set_sidebar_collapsed(True)
        from .anim import MenuFader
        self._menu_fader = MenuFader(self)        # les menus s'ouvrent en fondu
        QApplication.instance().installEventFilter(self._menu_fader)
        from .ambient import Watcher
        from .cinema import Cinema
        self.cinema = Cinema(self)                # le son en cours sur tout l'écran, sans les paroles
        self.ambient = Watcher(self)              # deux minutes sans rien toucher : pochette, paroles et heure
        from .pill import Pill
        self.pill = Pill(self)                    # 4tafy réduit : pastille du son en cours en haut de l'écran
        for w in (self.seek, self.mini.seek):     # la partie écoutée ondule pendant la lecture
            self.player.playing_changed.connect(w.set_live)
        from .nowplaying import MusicPulse
        self.pulse = MusicPulse(self)             # fond qui respire avec la musique
        from .discord_presence import DiscordPresence
        self.discord = DiscordPresence(self)      # activité Discord automatique (« Écoute 4tafy » + lien GitHub)
        QApplication.instance().commitDataRequest.connect(lambda _m: self.quit_app())   # arrêt de Windows
        QTimer.singleShot(0, self._start_windows_media)   # une fois la fenêtre affichée (il faut son handle)
        QTimer.singleShot(0, self._resume_session)        # le son, le moment et la file d'avant (en pause)
        self._session_timer = QTimer(self, interval=30000, timeout=lambda: self._save_session(write=True))
        self._session_timer.start()
        self.player.track_changed.connect(lambda _t: self._save_session(write=True))

    # ================================================================ construction
    def bind_icon(self, button, name, color_key="subtext", size=None):
        self._icon_bindings.append((button, name, color_key))
        if size:
            button.setIconSize(QSize(size, size))

    def _color(self, key):
        c = self.settings.colors
        return on_color(c["accent"]) if key == "on_accent" else c[key]

    def _icon_btn(self, name, tip, size=20, color_key="subtext", slot=None):
        b = QPushButton()
        b.setObjectName("icon")
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setIconSize(QSize(size, size))
        self.bind_icon(b, name, color_key)
        if slot:
            b.clicked.connect(slot)
        return b

    def _build_sidebar(self):
        """Refonte « lecteur au centre » : une barre d'icônes (fenêtre, logo, pages, profil, réglages) puis la
        colonne « Ma musique » (playlists, titres, artistes). Ctrl+B replie la colonne, la barre d'icônes reste."""
        side = QFrame()
        side.setObjectName("side")
        side.setFixedWidth(self.SIDE_W)
        outer = QHBoxLayout(side)
        outer.setContentsMargins(0, 0, 0, 10)
        outer.setSpacing(0)
        self._side, self._side_compact, self._side_gain = side, False, 0
        self._side_gaps, self._side_titles = [], []

        # ---- barre d'icônes
        rail = self._rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(self.SIDE_MINI)
        v = QVBoxLayout(rail)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        head = DragArea()
        head.setFixedHeight(44)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(10, 0, 6, 0)
        self.lights = TrafficLights()
        hl.addWidget(self.lights)
        hl.addStretch()
        v.addWidget(head)
        self.version_lbl = QLabel(f"v{VERSION}")
        self.version_lbl.setObjectName("version")
        self.version_lbl.hide()
        self.logo_text = QLabel("4tafy")
        self.logo_text.setObjectName("logo")
        self.logo_text.hide()
        self.logo_icon = QLabel()
        self.logo_icon.setFixedSize(34, 34)
        self.logo_icon.setToolTip(f"4tafy {VERSION}")
        v.addWidget(self.logo_icon, 0, Qt.AlignHCenter)
        v.addSpacing(14)
        # recherche du menu : gardée pour le code qui s'en sert, la recherche visible est celle du haut
        self.search_box = QLineEdit()
        self.search_box.setObjectName("search")
        self.search_box.hide()
        self.search_box.textChanged.connect(lambda t: self._on_search(t))
        self.search_box.returnPressed.connect(lambda: self._on_search(self.search_box.text(), force=True))
        self._search_action = self.search_box.addAction(gfx.icon("search", "#888888"), QLineEdit.LeadingPosition)

        self.nav_group = QButtonGroup(self)
        self.nav_btns = {}
        actions = {"home": self.show_home, "library": self.show_library, "liked": self.show_liked,
                   "import": self.show_import, "queue": self.show_queue, "settings": self.show_settings,
                   "params": self.show_params, "studio": self.show_studio, "plugins": self.show_plugins}
        self._ph_label = None
        for key, text, ic in self.RAIL:
            b = QPushButton()
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setFixedSize(44, 44)
            b.setIconSize(QSize(20, 20))
            b._full_text = text
            b.setToolTip(text)
            b.setAccessibleName(text)
            b.setStyleSheet("text-align: center; padding: 0;")
            b.clicked.connect(actions[key])
            self.bind_icon(b, ic, "subtext")
            self.nav_group.addButton(b)
            self.nav_btns[key] = b
            v.addWidget(b, 0, Qt.AlignHCenter)
            if not hasattr(self, "nav_ind"):
                from .fx import NavIndicator
                self.nav_ind = NavIndicator(rail)
        v.addStretch()
        self.profile_btn = QPushButton()
        self.profile_btn.setObjectName("avatar")
        self.profile_btn.setFixedSize(40, 40)
        self.profile_btn.setIconSize(QSize(34, 34))
        self.profile_btn.setCursor(Qt.PointingHandCursor)
        self.profile_btn.clicked.connect(self._profile_menu)
        v.addWidget(self.profile_btn, 0, Qt.AlignHCenter)
        v.addSpacing(4)
        for key, text, ic in (("params", "Paramètres", "gear"),):
            b = QPushButton()
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setFixedSize(44, 44)
            b.setIconSize(QSize(20, 20))
            b._full_text = text
            b.setToolTip(text)
            b.setAccessibleName(text)
            b.setStyleSheet("text-align: center; padding: 0;")
            b.clicked.connect(actions[key])
            self.bind_icon(b, ic, "subtext")
            self.nav_group.addButton(b)
            self.nav_btns[key] = b
            v.addWidget(b, 0, Qt.AlignHCenter)
        outer.addWidget(rail)

        # ---- colonne « Ma musique »
        col = self._libcol = QFrame()
        col.setObjectName("libcol")
        c = QVBoxLayout(col)
        c.setContentsMargins(12, 0, 8, 0)
        c.setSpacing(0)
        chead = DragArea()
        chead.setFixedHeight(52)
        ch = QHBoxLayout(chead)
        ch.setContentsMargins(4, 6, 0, 0)
        t = QLabel("Ma musique")
        t.setObjectName("coltitle")
        ch.addWidget(t)
        ch.addStretch()
        self._ph_plus = self._icon_btn("plus", "Nouvelle playlist", 16, "text", slot=lambda: self.new_playlist())
        ch.addWidget(self._ph_plus)
        self._ph_row = ch
        c.addWidget(chead)
        self.search_box.setPlaceholderText("Rechercher")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.setFocusPolicy(Qt.ClickFocus)
        c.addWidget(self.search_box)          # fenêtre étroite : la recherche du haut descend ici
        c.addSpacing(6)
        tabs = QHBoxLayout()
        tabs.setContentsMargins(4, 2, 0, 10)
        tabs.setSpacing(6)
        self._col_group = QButtonGroup(self)
        self._col_tabs = {}
        for key, text in (("playlists", "Playlists"), ("tracks", "Titres"), ("artists", "Artistes")):
            b = QPushButton(text)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _c=False, k=key: self._col_show(k))
            self._col_group.addButton(b)
            self._col_tabs[key] = b
            tabs.addWidget(b)
        tabs.addStretch()
        c.addLayout(tabs)
        from .widgets import ReorderList
        self._col_stack = QStackedWidget()
        self.pl_list = ReorderList(self.settings.colors)     # glisser-déposer pour changer l'ordre
        self.pl_list.set_reorderable(True)
        self.pl_list.rows_moved.connect(self._playlists_moved)
        self.pl_list.tracks_dropped.connect(self._tracks_dropped_on_pl)
        self.pl_list.setIconSize(QSize(42, 42))
        self.pl_list.setSpacing(0)
        self.pl_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pl_list.itemClicked.connect(lambda it: self.open_playlist(it.data(Qt.UserRole)))
        self.pl_list.itemDoubleClicked.connect(lambda it: self.play_playlist(it.data(Qt.UserRole)))
        self.pl_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.pl_list.customContextMenuRequested.connect(self._pl_list_menu)
        self._col_stack.addWidget(self.pl_list)
        self.col_tracks = ReorderList(self.settings.colors)
        self.col_tracks.setIconSize(QSize(42, 42))
        self.col_tracks.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.col_tracks.itemDoubleClicked.connect(self._col_play_track)
        self.col_tracks.itemClicked.connect(self._col_play_track)
        self._col_stack.addWidget(self.col_tracks)
        self.col_artists = ReorderList(self.settings.colors)
        self.col_artists.setIconSize(QSize(42, 42))
        self.col_artists.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.col_artists.itemClicked.connect(lambda it: self.show_artist(it.data(Qt.UserRole)))
        self._col_stack.addWidget(self.col_artists)
        from .widgets import TwoLineDelegate
        for lst in (self.pl_list, self.col_tracks, self.col_artists):
            lst.setItemDelegate(TwoLineDelegate(lambda: self.settings.colors, lst))
            lst.setMouseTracking(True)
            lst.setObjectName("collist")
        c.addWidget(self._col_stack, 1)
        outer.addWidget(col, 1)
        self._col_tabs["playlists"].setChecked(True)
        return side

    def _col_show(self, key):
        """Onglets de la colonne « Ma musique »."""
        self._col_tabs[key].setChecked(True)
        self._col_key = key
        self._col_stack.setCurrentIndex(("playlists", "tracks", "artists").index(key))
        self._ph_plus.setVisible(key == "playlists")
        self._refresh_col()

    def _refresh_col(self):
        key = getattr(self, "_col_key", "playlists")
        if key == "tracks":
            lst = self.col_tracks
            lst.colors = self.settings.colors
            lst.clear()
            cur = self.player.current_id
            for t in self.lib.all_tracks()[:300]:
                it = QListWidgetItem(gfx.track_cover(t, 42, 8), f"{t['title']}\n{t.get('artist') or ''}")
                it.setData(Qt.UserRole, t["id"])
                it.setToolTip(f"{t['title']} • {t.get('artist') or ''}")
                it.setSizeHint(QSize(0, 56))
                lst.addItem(it)
                if t["id"] == cur:
                    it.setSelected(True)
        elif key == "artists":
            from collections import Counter
            from .widgets import artist_names
            lst = self.col_artists
            lst.colors = self.settings.colors
            lst.clear()
            count, cover = Counter(), {}
            for t in self.lib.all_tracks():
                for a in artist_names(t.get("artist") or ""):
                    count[a] += 1
                    cover.setdefault(a, t)
            for a, n in sorted(count.items(), key=lambda x: (-x[1], x[0].lower()))[:300]:
                it = QListWidgetItem(gfx.track_cover(cover[a], 42, 21), f"{a}\n{n} titre{'s' * (n > 1)}")
                it.setData(Qt.UserRole, a)
                it.setSizeHint(QSize(0, 56))
                lst.addItem(it)

    def _col_play_track(self, it):
        ids = [self.col_tracks.item(i).data(Qt.UserRole) for i in range(self.col_tracks.count())]
        tid = it.data(Qt.UserRole)
        if tid in ids:
            self.play_ids(ids, ids.index(tid))

    # ------------------------------------------------------------------ profils d'écoute
    def _sync_profile_btn(self):
        from . import profiles
        p = profiles.current()
        self.profile_btn.setIcon(QIcon(profiles.avatar(p, 34, self.devicePixelRatioF(),
                                                       ring="#ffffff" if QColor(self.settings.colors["bg"]).lightness() < 140
                                                       else "#1c1c1e")))
        self.profile_btn.setToolTip(f"{p['name']} · " + tr("changer de profil"))
        self.profile_btn.setAccessibleName(p["name"])

    def _profile_menu(self):
        from . import profiles
        from .config import PROFILE_ID
        m = QMenu(self)
        d = profiles.load()
        dpr = self.devicePixelRatioF()
        for p in d["profiles"]:
            a = m.addAction(QIcon(profiles.avatar(p, 26, dpr)), p["name"] + ("   ·  " + tr("en cours") if p["id"] == PROFILE_ID else ""))
            a.setEnabled(p["id"] != PROFILE_ID)
            a.triggered.connect(lambda _c=False, pid=p["id"]: self.switch_profile(pid))
        m.addSeparator()
        m.addAction(gfx.icon("edit", self.settings.colors["subtext"]), tr("Modifier mon profil…"), self._edit_profile)
        m.addAction(gfx.icon("plus", self.settings.colors["subtext"]), tr("Ajouter un profil…"), self._add_profile)
        m.exec(self.profile_btn.mapToGlobal(QPoint(self.profile_btn.width() + 8, self.profile_btn.height())
                                            - QPoint(0, m.sizeHint().height())))

    def _edit_profile(self):
        from .config import PROFILE_ID
        from .profile_ui import ProfileDialog
        from . import profiles
        before = profiles.load()["shared"]
        if ProfileDialog(PROFILE_ID, self.settings.colors, self).exec():
            self._sync_profile_btn()
            if profiles.load()["shared"] != before:      # la bibliothèque visible change : on relance
                self.restart_app()

    def _add_profile(self):
        from .profile_ui import ProfileDialog
        d = ProfileDialog(None, self.settings.colors, self)
        if d.exec() and d.pid:
            self.switch_profile(d.pid)

    def switch_profile(self, pid):
        """Change de profil : 4tafy se relance tout de suite sur ce profil (tout est enregistré avant)."""
        import os
        from . import profiles
        profiles.set_current(pid)
        os.environ["FOURTAFY_PROFILE"] = pid
        self.restart_app()

    # ------------------------------------------------------------------ menu de gauche repliable
    SIDE_W, SIDE_MINI = 72 + 270, 72

    def _seek_info(self, frac):
        """Pour la bulle de la barre de progression : « 1:42 » et la ligne de paroles chantée à ce moment
        (seulement si les paroles synchronisées sont déjà en cache : rien n'est téléchargé au survol)."""
        t = self.player.current
        dur = self.player.mp.duration() / 1000 or (t or {}).get("duration") or 0
        if not t or not dur:
            return "", ""
        sec = frac * dur
        key = t["id"]
        if getattr(self, "_seek_lines_key", None) != key:
            self._seek_lines_key, self._seek_lines = key, []
            try:
                import json
                from . import lyrics as L
                f = L.CACHE_DIR / f"{key}.json"
                if f.exists():
                    d = json.loads(f.read_text(encoding="utf-8"))
                    title = (t.get("query") or {}).get("title") or t.get("title", "")
                    off = float(d.get("_offset", 0.0))
                    lines = L.parse(d.get("syncedLyrics"), t.get("duration") or 0, d.get("duration") or 0, title,
                                    rescale=bool(d.get("_rescale")))
                    self._seek_lines = [(ln.start - off, ln.end - off, ln.text) for ln in lines
                                        if ln.text.strip() and not ln.dots]
            except Exception:
                self._seek_lines = []
        line = ""
        for a, b, txt in self._seek_lines:
            if a <= sec < max(b, a + 0.1):
                line = txt
                break
        return fmt_time(sec), line

    def queue_btn_sync(self, on):
        """Le bouton « file d'attente » de la barre du bas reste allumé tant que le panneau est ouvert."""
        self.queue_btn.setIcon(gfx.icon("queue", self.bar_accent() if on else self.settings.colors["subtext"]))
        if on:
            from .anim import pop
            pop(self.queue_btn, 1.2, 200)

    def toggle_sidebar(self):
        self.set_sidebar_collapsed(not self.settings["side_collapsed"], animate=True)

    def set_sidebar_collapsed(self, on, animate=False):
        """Replié : une colonne d'icônes et de petites pochettes de playlists (plus de place pour le contenu)."""
        from PySide6.QtCore import QVariantAnimation
        self.settings["side_collapsed"] = bool(on)
        self.settings.save()
        side = self._side
        start, end = side.width(), (self.SIDE_MINI if on else self.SIDE_W)
        if on:
            self._apply_side_mode(True)        # les textes partent tout de suite
        if not animate or not self.isVisible() or start == end:
            side.setFixedWidth(end)
            self._apply_side_mode(on)
            QTimer.singleShot(0, self._place_topsearch)
            return
        a = QVariantAnimation(self, startValue=start, endValue=end, duration=220)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.valueChanged.connect(lambda w: (side.setFixedWidth(int(w)), self._place_topsearch()))
        a.finished.connect(lambda: (self._apply_side_mode(on), self._place_topsearch()))
        self._side_anim = a
        a.start()

    def _sync_capsule(self):
        """Liquid Glass : place la capsule du lecteur. Centrée sur la zone de contenu si elle y tient, sinon sur
        toute la fenêtre. Le contenu (et le menu, si la capsule passe dessous) garde une marge en bas : la capsule
        ne cache jamais rien."""
        from . import glass
        bar = self.bar
        ml = self.main_panel.layout()
        sl = self._side.layout()
        if self.immersive:                               # paroles en plein écran : le lecteur est caché
            bar.hide()
            ml.setContentsMargins(0, 0, 0, 0)
            return
        if not getattr(bar, "floating", False):
            ml.setContentsMargins(0, 0, 0, 0)
            m = sl.contentsMargins()
            sl.setContentsMargins(m.left(), m.top(), m.right(), 10)
            return
        zone = glass.CAPSULE_H + glass.CAPSULE_BOTTOM + 8
        need = 940                                       # largeur dont la barre a besoin (rien ne se chevauche)
        body = self.bg.body_rect()
        mp = self.main_panel.geometry()
        if mp.width() - 2 * glass.CAPSULE_SIDE >= need:
            left, width, over_side = mp.left(), mp.width(), False
        else:
            left, width, over_side = int(body.left()), int(body.width()), True
        cw = max(need if width - 2 * glass.CAPSULE_SIDE >= need else width - 2 * glass.CAPSULE_SIDE,
                 min(width - 2 * glass.CAPSULE_SIDE, glass.CAPSULE_MAX))
        x = left + (width - cw) // 2
        y = int(body.bottom()) - glass.CAPSULE_BOTTOM - glass.CAPSULE_H
        bar.setGeometry(x, y, cw, glass.CAPSULE_H)
        bar.raise_()
        if hasattr(self, "outline"):
            self.outline.raise_()
        self._cinema_top()
        ml.setContentsMargins(0, 0, 0, zone)
        m = sl.contentsMargins()
        sl.setContentsMargins(m.left(), m.top(), m.right(), zone if over_side else 10)
        self.bg.update()
        QTimer.singleShot(0, self._fit_bar)

    def _sync_nav_ind(self, key=None):
        if not hasattr(self, "nav_ind"):
            return
        from .themes import style_of
        st = style_of(self.settings)
        soft = st["nav"] == "soft" and not st.get("glass") and not self.settings["side_collapsed"]
        self.nav_ind.follow(self.nav_btns.get(key or self.view[0]), soft)

    def _apply_side_mode(self, on):
        """Replié (Ctrl+B) : la colonne « Ma musique » disparaît, la barre d'icônes reste."""
        self._side_mini = on
        self.side_btn.setToolTip("Afficher « Ma musique » (Ctrl+B)" if on else "Masquer « Ma musique » (Ctrl+B)")
        self._libcol.setVisible(not on)
        self.lights.setVisible(True)
        self._refresh_playlists()
        QTimer.singleShot(0, self._place_topsearch)
        QTimer.singleShot(0, self._sync_nav_ind)

    def _side_gap(self, lay, size):
        gap = QSpacerItem(0, size, QSizePolicy.Minimum, QSizePolicy.Fixed)
        lay.addSpacerItem(gap)
        self._side_gaps.append((gap, size))

    def _fit_sidebar(self):
        """La barre d'icônes a toujours la place (boutons de 44 px) : rien à resserrer."""

    def _set_side_compact(self, on):
        self._side_compact = on

    def _build_toolbar(self):
        """Barre du haut du contenu : précédent / suivant + titre ; sert aussi à déplacer la fenêtre."""
        bar = DragArea()
        bar.setFixedHeight(52)
        h = QHBoxLayout(bar)
        h.setContentsMargins(18, 0, 14, 0)
        h.setSpacing(4)
        self.side_btn = self._icon_btn("sidebar", "Replier le menu (Ctrl+B)", 18, "text", self.toggle_sidebar)
        h.addWidget(self.side_btn)
        h.addSpacing(4)
        self.back_btn = self._icon_btn("chevron_left", "Précédent (Alt+←)", 18, "text", self.go_back)
        self.fwd_btn = self._icon_btn("chevron_right", "Suivant (Alt+→)", 18, "text", self.go_forward)
        h.addWidget(self.back_btn)
        h.addWidget(self.fwd_btn)
        for b in (self.side_btn, self.back_btn, self.fwd_btn):
            b.setProperty("tb", True)          # Liquid Glass : petits ronds de verre
        h.addSpacing(10)
        self.toolbar_title = QLabel("")
        self.toolbar_title.setObjectName("toolbartitle")
        h.addWidget(self.toolbar_title)
        h.addStretch()
        from .news import NewsButton
        self.news_btn = NewsButton(self)   # Nouveautés de la dernière mise à jour
        h.addWidget(self.news_btn)
        h.addSpacing(2)
        # « Ajouter » : toutes les façons d'ajouter de la musique, au même endroit
        add = QPushButton("  Ajouter")
        add.setObjectName("ghost")
        add.setCursor(Qt.PointingHandCursor)
        add.setToolTip("Ajouter de la musique (lien copié, fichiers, dossier, playlist)")
        self.bind_icon(add, "plus", "text", 14)
        add.clicked.connect(lambda: self._add_menu(add))
        h.addWidget(add)
        h.addSpacing(6)
        # rouage : Importer, Studio, Effets, Personnaliser, Paramètres
        self.tools_btn = QPushButton()
        self.tools_btn.setObjectName("topgear")
        self.tools_btn.setFixedSize(36, 36)
        self.tools_btn.setIconSize(QSize(18, 18))
        self.tools_btn.setCursor(Qt.PointingHandCursor)
        self.tools_btn.setToolTip("Outils et paramètres")
        self.tools_btn.setCheckable(True)
        self.bind_icon(self.tools_btn, "gear", "text")
        self.tools_btn.clicked.connect(self._tools_menu)
        h.addWidget(self.tools_btn)
        self._build_topsearch(bar)
        return bar

    def _build_topsearch(self, bar):
        """Barre façon Spotify au centre du haut : bouton Accueil rond + grande recherche.
        Placée au centre exact ; se décale ou se cache plutôt que de passer sur le titre ou « Ajouter »."""
        box = self.topsearch = QWidget(bar)
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.top_home = QPushButton()
        self.top_home.setObjectName("tophome")
        self.top_home.setFixedSize(40, 40)
        self.top_home.setIconSize(QSize(20, 20))
        self.top_home.setCursor(Qt.PointingHandCursor)
        self.top_home.setToolTip("Accueil")
        self.bind_icon(self.top_home, "home", "text")
        self.top_home.clicked.connect(self.show_home)
        h.addWidget(self.top_home)
        self.top_search = QLineEdit()
        self.top_search.setObjectName("topsearch")
        self.top_search.setFixedHeight(40)
        self.top_search.setPlaceholderText("Que veux-tu écouter ?")
        self.top_search.setToolTip("Trouve de nouveaux sons et playlists à ajouter, comme la recherche de l'accueil "
                                   "(Ctrl+K)")
        self.top_search.setClearButtonEnabled(True)
        self._top_search_icon = self.top_search.addAction(gfx.icon("search", "#888888"), QLineEdit.LeadingPosition)
        self._top_lib = self.top_search.addAction(gfx.icon("library", "#888888"), QLineEdit.TrailingPosition)
        self._top_lib.setToolTip("Parcourir ta bibliothèque")
        self._top_lib.triggered.connect(self.show_library)
        self.top_search.textChanged.connect(self._top_query)          # recherche EN LIGNE (comme l'accueil)
        self.top_search.returnPressed.connect(self._top_enter)
        h.addWidget(self.top_search, 1)
        bar.installEventFilter(self)
        QTimer.singleShot(0, self._place_topsearch)

    def eventFilter(self, obj, e):
        if e.type() in (QEvent.Resize, QEvent.Show) and getattr(self, "topsearch", None) is not None \
                and obj is self.topsearch.parentWidget():
            QTimer.singleShot(0, self._place_topsearch)
        if e.type() == QEvent.LayoutRequest and obj is getattr(self, "_bar_right", None):
            QTimer.singleShot(0, self._fit_bar)        # un bouton apparaît / disparaît à droite
        if e.type() in (QEvent.Resize, QEvent.Move) and obj is getattr(self, "main_panel", None) \
                and getattr(getattr(self, "bar", None), "floating", False):
            QTimer.singleShot(0, self._sync_capsule)   # la capsule suit la zone de contenu
        return super().eventFilter(obj, e)

    def _focus_search(self):
        box = self.top_search if self.topsearch.isVisible() else self.search_box
        box.setFocus()
        box.selectAll()

    def open_spotlight(self):
        """Ctrl+K : la recherche au centre (ou la barre du haut si elle est coupée dans Paramètres)."""
        if not self.settings["spotlight"] or self.immersive:
            return self._focus_search()
        from .spotlight import Spotlight
        self.queue_panel.close_panel()
        self._spotlight = Spotlight(self)

    def search_online(self, text):
        """Cherche ces mots en ligne (résultats sur l'accueil)."""
        self.show_home()
        self.top_search.setText(text)
        self.home.online.setText(text)
        self.home._run_search(force=True)

    def _top_query(self, text):
        """La barre du haut cherche de nouveaux sons en ligne : elle pilote la recherche de l'accueil."""
        h = self.home
        if text.strip() and self.stack.currentWidget() is not h:
            self.show_home()
        if h.online.text() != text:
            h.online.setText(text)

    def _top_enter(self):
        q = self.top_search.text()
        if self.stack.currentWidget() is not self.home:
            self.show_home()
        if self.home.online.text() != q:
            self.home.online.setText(q)
        self.home._on_enter()
        if not self.home.online.text():          # lien importé : le champ de l'accueil s'est vidé
            self.top_search.blockSignals(True)
            self.top_search.clear()
            self.top_search.blockSignals(False)

    def _mirror_search(self, text, other):
        """Les deux champs de recherche (menu et haut) restent identiques."""
        if other.text() != text:
            other.blockSignals(True)
            other.setText(text)
            other.blockSignals(False)
        self._on_search(text)

    def _place_topsearch(self):
        box = getattr(self, "topsearch", None)
        if box is None:
            return
        bar = box.parentWidget()
        fm = self.toolbar_title.fontMetrics()
        left = self.toolbar_title.x() + min(self.toolbar_title.width(),
                                            fm.horizontalAdvance(self.toolbar_title.text()) + 4) + 16
        right = self.news_btn.x() - 16
        room = right - left
        if room < 240:                     # fenêtre trop étroite : la recherche revient dans le menu de gauche
            if box.isVisible() and self.top_search.hasFocus():
                self.search_box.setFocus()
            box.hide()
            self.search_box.setVisible(not getattr(self, "_side_mini", False))
            self.home.online.show()          # la recherche en ligne reste possible sur l'accueil
            return
        if self.search_box.hasFocus():
            self.top_search.setFocus()
        self.search_box.hide()
        w = min(room, max(360, int(bar.width() * 0.5)))   # s'étire avec la fenêtre
        x = max(left, min((bar.width() - w) // 2, right - w))
        box.setGeometry(x, (bar.height() - 40) // 2, w, 40)
        box.show()
        box.raise_()
        self.home.online.hide()              # même recherche que la barre du haut : pas de doublon

    def _tools_menu(self):
        btn = self.tools_btn
        menu = self._new_menu()
        menu.setObjectName("toolsmenu")
        acc = self.settings.colors["accent"]
        for key, text, ic in self.TOOLS:
            a = menu.addAction(gfx.icon(ic, acc), text, getattr(self, self._TOOL_SLOTS[key]))
            if self.view[0] == key:
                menu.setActiveAction(a)
        menu.addSeparator()
        menu.addAction(gfx.icon("help", acc), "Besoin d'aide ?", self.open_support)
        btn.setChecked(True)
        from .anim import spin
        spin(btn, gfx.icon("gear", self.settings.colors["text"]).pixmap(btn.iconSize(), self.devicePixelRatioF()))
        menu.aboutToHide.connect(lambda: btn.setChecked(self.view[0] in self._TOOL_SLOTS))
        menu.adjustSize()
        pos = btn.mapToGlobal(QPoint(btn.width() - menu.sizeHint().width(), btn.height() + 6))
        menu.exec(pos)

    def open_support(self):
        """Page Support du site 4tafy (questions courantes) dans le navigateur."""
        from PySide6.QtGui import QDesktopServices
        from .online_share import support_url
        QDesktopServices.openUrl(QUrl(support_url()))

    _TOOL_SLOTS = {"import": "show_import", "studio": "show_studio", "plugins": "show_plugins",
                   "settings": "show_settings", "params": "show_params"}

    def _add_menu(self, btn):
        menu = self._new_menu()
        menu.addAction("Coller le lien copié (Ctrl+V)", self.paste_link)
        menu.addAction("Importer des liens…", self.show_import)
        menu.addAction("Fichiers audio…", lambda: self.import_files_dialog())
        menu.addAction("Dossier entier…", lambda: self.import_folder_dialog())
        menu.addSeparator()
        menu.addAction("Nouvelle playlist…", lambda: self.new_playlist())
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    def paste_link(self):
        """Ctrl+V n'importe où (hors champ de texte) : le lien copié est importé tout de suite."""
        text = QApplication.clipboard().text() or ""
        links = [w for w in text.split() if w.startswith(("http://", "https://", "spotify:", "fourtafy://playlist"))]
        if not links:
            return self.toast("Aucun lien copié. Copie le lien d'une vidéo, d'un son ou d'une playlist, puis réessaie.")
        self.worker.add_urls(links, "auto")
        self.toast(f"Import lancé : {len(links)} lien(s). Suivi dans « Importer ».")

    def share_playlist(self, pid):
        from .share_link import share_dialog
        share_dialog(self, pid)

    def send_to_phone(self, pids=None):
        from .phone_sync import PhoneSyncDialog
        if not self.lib.playlists:
            return self.toast("Crée d'abord une playlist : ce sont les playlists qui sont envoyées à l'iPhone.")
        PhoneSyncDialog(self, pids).exec()

    def _build_player_bar(self):
        from .nowplaying import TintBar
        bar = self.bar = TintBar()            # teintée de la couleur de la pochette en cours
        bar.setObjectName("bar")
        bar.setFixedHeight(92)
        # une seule ligne pour tout (pochette, titre, cœur, boutons, outils, volume) ; la progression juste
        # au-dessus des boutons, dans la colonne du milieu
        h = QGridLayout(bar)
        h.setContentsMargins(16, 4, 20, 8)
        h.setHorizontalSpacing(16)
        h.setVerticalSpacing(0)

        left = self._bar_left = QWidget()
        left.setFixedWidth(330)
        ll = QHBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(12)
        self.now_cover = QLabel()
        self.now_cover.setFixedSize(48, 48)
        self.now_cover.setCursor(Qt.PointingHandCursor)
        self.now_cover.mousePressEvent = lambda e: self.show_queue()
        ll.addWidget(self.now_cover)
        txt = QVBoxLayout()
        txt.setSpacing(0)
        txt.addStretch()
        self.now_title = QLabel("Rien en lecture")
        self.now_title.setObjectName("nowtitle")
        self.now_artist = ArtistLabel("", "nowartist")   # clic sur un artiste → sa page
        self.now_artist.set_artist("Choisis un son pour commencer", False)
        self.now_artist.artist_clicked.connect(self.show_artist)
        txt.addWidget(self.now_title)
        txt.addWidget(self.now_artist)
        txt.addStretch()
        ll.addLayout(txt, 1)
        self.like_btn = self._icon_btn("heart", "J'aime", 20, slot=self._like_current)
        self.cine_btn = self._icon_btn("cinema", "Mode cinéma (Ctrl+Maj+C)", 20, slot=lambda: self.cinema.toggle())
        hearts = QHBoxLayout()                # les deux boutons côte à côte
        hearts.setSpacing(0)
        hearts.addWidget(self.like_btn)
        hearts.addWidget(self.cine_btn)
        ll.addLayout(hearts)
        h.addWidget(left, 1, 0, Qt.AlignVCenter)

        ctr = QHBoxLayout()
        ctr.setSpacing(18)
        ctr.addStretch()
        self.shuffle_btn = self._icon_btn("shuffle", "Aléatoire", 20, slot=self._toggle_shuffle)
        self.prev_btn = self._icon_btn("prev", "Précédent (Ctrl+←)", 20, "text", self.player.prev)
        self.play_btn = QPushButton()
        self.play_btn.setObjectName("playmain")
        self.play_btn.setFixedSize(42, 42)
        self.play_btn.setIconSize(QSize(18, 18))
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.setToolTip("Lecture / Pause (Espace)")
        self.play_btn.clicked.connect(self.toggle_play)
        self.next_btn = self._icon_btn("next", "Suivant (Ctrl+→)", 20, "text", lambda: self.player.next())
        self.repeat_btn = self._icon_btn("repeat", "Répéter", 20, slot=self._cycle_repeat)
        for b in (self.shuffle_btn, self.prev_btn, self.play_btn, self.next_btn, self.repeat_btn):
            ctr.addWidget(b)
        ctr.addStretch()
        seek_row = QHBoxLayout()
        seek_row.setSpacing(10)
        self.t_cur = QLabel("0:00")
        self.t_cur.setObjectName("small")
        self.t_tot = QLabel("0:00")
        self.t_tot.setObjectName("small")
        # même largeur des deux côtés : la barre reste centrée sous le bouton lecture
        for lb, al in ((self.t_cur, Qt.AlignRight), (self.t_tot, Qt.AlignLeft)):
            lb.setMinimumWidth(40)
            lb.setAlignment(al | Qt.AlignVCenter)
        from .nowplaying import WaveSeek
        self.seek = WaveSeek(lambda: self.settings.colors)   # forme d'onde du son en cours
        self.seek.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.seek.sliderReleased.connect(self._seek_release)
        self.seek.sliderMoved.connect(lambda v: self.t_cur.setText(fmt_time(v / 1000)))
        seek_row.addWidget(self.t_cur)
        seek_row.addWidget(self.seek, 1)
        seek_row.addWidget(self.t_tot)
        h.addLayout(seek_row, 0, 1)          # la progression au-dessus…
        h.addLayout(ctr, 1, 1)               # … et les boutons sur la ligne commune
        h.setColumnStretch(1, 1)

        right = self._bar_right = QWidget()
        # largeur = celle de son contenu (avant : 330 px fixes, trop étroit depuis le bouton vitesse → le volume
        # débordait et sa poignée était coupée par le bord de la fenêtre)
        right.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        right.installEventFilter(self)
        rl = QHBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addStretch()
        # karaoké : icône gérée à part (elle passe à la couleur d'accent quand les paroles sont ouvertes)
        from .live_eq import EqButton
        from .live_stage import StageButton
        from .nowplaying import SpeedButton
        self.speed_btn = SpeedButton(self)        # vitesse de lecture (1× / 1,25× / 0,8×…)
        rl.addWidget(self.speed_btn)
        self.stage_btn = StageButton(self)
        rl.addWidget(self.stage_btn)
        self.eq_btn = EqButton(self)
        rl.addWidget(self.eq_btn)
        self.lyrics_btn = QPushButton()
        self.lyrics_btn.setObjectName("icon")
        self.lyrics_btn.setToolTip("Paroles en karaoké")
        self.lyrics_btn.setCursor(Qt.PointingHandCursor)
        self.lyrics_btn.setIconSize(QSize(20, 20))
        self.lyrics_btn.clicked.connect(lambda: self.show_lyrics())
        rl.addWidget(self.lyrics_btn)
        self.queue_btn = self._icon_btn("queue", "File d'attente (Ctrl+Q)", 20, slot=lambda: self.queue_panel.toggle())
        rl.addWidget(self.queue_btn)
        rl.addWidget(self._icon_btn("mini", "Mini-lecteur (Ctrl+M)", 20, slot=self.enter_mini))
        self.vol_btn = self._icon_btn("volume", "Couper le son", 20, slot=self._toggle_mute)
        rl.addWidget(self.vol_btn)
        from .widgets import VolumeSlider
        self.vol = VolumeSlider(lambda: self.settings.colors)
        self.vol.setRange(0, 100)
        self.vol.setFixedWidth(110)
        # pas de molette sur le volume (comme sur tous les curseurs) : elle le changeait par erreur en défilant
        self.vol.valueChanged.connect(self._on_volume)
        rl.addWidget(self.vol)
        h.addWidget(right, 1, 2, Qt.AlignVCenter)
        return bar

    def _shortcuts(self):
        def sc(keys, fn):
            for k in keys if isinstance(keys, (list, tuple)) else [keys]:
                s = QShortcut(QKeySequence(k), self)
                s.activated.connect(fn)
        sc(["Space", Qt.Key_MediaPlay, Qt.Key_MediaTogglePlayPause, Qt.Key_MediaPause], self.toggle_play)
        sc(["Ctrl+Right", Qt.Key_MediaNext], lambda: self.player.next())
        sc(["Ctrl+Left", Qt.Key_MediaPrevious], self.player.prev)
        sc("Ctrl+Up", lambda: self.vol.setValue(self.vol.value() + 5))
        sc("Ctrl+Down", lambda: self.vol.setValue(self.vol.value() - 5))
        sc("Ctrl+F", self._focus_search)
        sc("Ctrl+K", self.open_spotlight)
        sc("Ctrl+B", self.toggle_sidebar)
        sc("Ctrl+Q", lambda: self.queue_panel.toggle())
        sc("Escape", self._escape)
        sc("F11", self.toggle_immersive)
        sc("Alt+Left", self.go_back)
        sc("Alt+Right", self.go_forward)
        sc("Ctrl+I", self.show_import)
        sc("Ctrl+V", self.paste_link)   # les champs de texte gardent leur propre Ctrl+V
        sc("Ctrl+L", self._like_current)
        sc("Ctrl+S", self._toggle_shuffle)
        sc("Ctrl+R", self.restart_app)          # relancer 4tafy (la répétition passe sur Ctrl+Maj+R)
        sc("Ctrl+Shift+R", self._cycle_repeat)
        sc("Ctrl+M", self.enter_mini)
        sc("Ctrl+Shift+A", lambda: self.ambient.open())
        sc("Ctrl+Shift+C", lambda: self.cinema.toggle())

    def _escape(self):
        if self.view[0] == "lyrics" and self.lyrics_page.close_panel():
            return
        if self.queue_panel.isVisible():
            return self.queue_panel.close_panel()
        self.set_immersive(False)

    # ================================================================ paroles en plein écran
    def toggle_immersive(self):
        self.set_immersive(not self.immersive)

    def set_immersive(self, on):
        """F11 : les paroles prennent tout l'écran (menu, barre du haut et lecteur du bas cachés)."""
        if on == self.immersive:
            return
        if on:
            self.show_lyrics(toggle=False)
            self.queue_panel.close_panel()
            self._was_max = self.isMaximized()
        self.immersive = on
        for w in (self._side, self._toolbar, self.bar_wrap):
            w.setVisible(not on)
        self.bar.setVisible(not on)
        self.lyrics_page.set_immersive(on)
        if on:
            self.showFullScreen()
        elif self.isFullScreen():
            self.showMaximized() if self._was_max else self.showNormal()
        self._sync_capsule()
        QTimer.singleShot(0, self._fit_bar)

    def _filled(self):
        """La fenêtre touche les bords de l'écran : ni ombre ni coins ronds."""
        return self.isMaximized() or self.isFullScreen()

    def restart_app(self):
        """Ctrl+R : ferme 4tafy et le rouvre tout de suite (la musique reprend en pause au même endroit)."""
        if getattr(self, "_restarting", False):
            return
        self._restarting = True
        self.toast("Relance de 4tafy…")
        from .updater import restart
        QTimer.singleShot(250, lambda: restart(self))

    # ================================================================ thème
    def schedule_theme(self):
        self._theme_timer.start()

    def _fit_logo(self):
        """Police de titre très large : le logo « 4tafy » rapetisse un peu au lieu d'être coupé par le numéro de
        version (la barre latérale a une largeur fixe)."""
        lbl = self.logo_text
        lbl.setStyleSheet("")
        lbl.parentWidget().layout().activate()
        room = lbl.width()
        if lbl.sizeHint().width() <= room:
            return
        f = QFont(lbl.font())
        px = f.pixelSize() > 0
        size = f.pixelSize() if px else f.pointSizeF()
        while size > 8 and QFontMetrics(f).horizontalAdvance("4tafy") + 4 > room:
            size -= 1 if px else 0.5
            f.setPixelSize(int(size)) if px else f.setPointSizeF(size)
        lbl.setStyleSheet(f"font-size: {size}{'px' if px else 'pt'};")

    def apply_theme(self):
        s = self.settings
        from . import fx
        fx.configure(s)                       # couleurs et réglages des effets (quadrillage, lueurs, animations)
        app = QApplication.instance()
        app.setFont(QFont(s["font_family"], s["font_size"]))
        self.restyle_shape()
        qss = build_qss(s)
        if app.styleSheet() != qss:           # tout restyler prend du temps : seulement si ça change
            app.setStyleSheet(qss)
        self._built(0.66)
        from . import glass                   # Liquid Glass : lecteur en capsule flottante
        self.bar_wrap.set_floating(glass.is_on(s), self.bg)
        self._sync_capsule()
        from .themes import style_of
        filled = style_of(s)["nav"] == "accent"    # onglet choisi rempli d'accent : son icône passe en contraste
        for btn, name, key in self._icon_bindings:
            ic = gfx.icon(name, self._color(key))
            if btn.objectName() == "nav" and btn.isCheckable():     # page ouverte : icône claire (ou sur l'accent)
                on = gfx.icon(name, self._color("on_accent" if filled else "text"))
                ic.addPixmap(on.pixmap(48, 48), QIcon.Normal, QIcon.On)
                ic.addPixmap(on.pixmap(48, 48), QIcon.Active, QIcon.On)
            btn.setIcon(ic)
        icon = self.current_icon()
        self.setWindowIcon(icon)
        app.setWindowIcon(icon)
        self.logo_icon.setPixmap(icon.pixmap(QSize(34, 34), self.devicePixelRatioF()))   # en haut de la barre d'icônes
        self._sync_profile_btn()
        self._set_side_compact(False)                  # nouveau thème (densité, police) : on remesure le menu
        QTimer.singleShot(0, self._fit_sidebar)
        self.studio_page.apply_theme()
        self.plugins_page.apply_theme()
        self.lyrics_page.apply_theme()
        self._built(0.74)
        self._sync_lyrics_btn()
        self.eq_btn.sync()
        self.stage_btn.sync()
        self.wrapped_page.apply_theme()
        for p in (self.blind_page, self.success_page, self.clip_page):
            p.apply_theme()
        self._search_action.setIcon(gfx.icon("search", s.colors["subtext"]))
        self._top_search_icon.setIcon(gfx.icon("search", s.colors["subtext"]))
        self._top_lib.setIcon(gfx.icon("library", s.colors["subtext"]))
        if hasattr(self, "mini"):           # nouveau thème : couleurs du mini-lecteur et de la barre recalculées
            self.apply_cover_tint(animate=False)
            self.mini.refresh()
            if self.tray is not None:
                self.tray.setIcon(icon)
        self._card_icon = gfx.icon("play", on_color(s.colors["accent"]))
        c = s.colors
        self.toast_lbl.setStyleSheet(
            f"background:{c['text']}; color:{c['bg']}; border-radius:10px; padding:10px 18px; font-weight:700;")
        self.bg.reload()
        self.bg.set_maximized(self._filled())
        fx.glow_button(self.play_btn, 0.9)               # lueur d'accent autour des boutons lecture
        fx.glow_button(self.tracks_page.play_btn, 1.0)
        self.main_panel.update()
        QTimer.singleShot(0, self._sync_nav_ind)
        self._place_outline()
        self.sync_player_buttons()
        self._on_track(self.player.current)
        self._built(0.80)
        s.save()
        self.refresh_all()

    def _taskbar_click(self, button):
        if button == PLAY:
            self.toggle_play()
        elif button == NEXT:
            self.player.next()
        elif button == PREV:
            self.player.prev()
        elif button == LIKE:
            self._like_current()

    def nativeEvent(self, event_type, message):
        if bytes(event_type) == b"windows_generic_MSG":
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if self.taskbar.native_event(msg):
                return True, 0
            for hook in list(getattr(self, "native_hooks", [])):  # plugins (raccourcis clavier globaux…)
                try:
                    if hook(msg):
                        return True, 0
                except Exception:
                    pass
        return super().nativeEvent(event_type, message)

    def sync_player_buttons(self):
        c = self.settings.colors
        p = self.player
        # petites animations : l'icône « saute » quand son état change (j'aime, aléatoire, répéter, lecture)
        t0 = p.current
        state = (p.current_id, bool(t0 and t0["liked"]), p.shuffle, p.repeat, p.is_playing())
        old = getattr(self, "_btn_state", None)
        self._btn_state = state
        from .fx import breathe
        breathe(self.play_btn, state[4])           # lueur du bouton lecture qui respire pendant la lecture
        if old is not None:
            from .anim import pop
            if old[0] == state[0] and not old[1] and state[1]:
                pop(self.like_btn, 1.45, 320)
            if old[2] != state[2]:
                pop(self.shuffle_btn)
            if old[3] != state[3]:
                pop(self.repeat_btn)
            if old[4] != state[4]:
                pop(self.play_btn, 1.18, 220)
        self.play_btn.setIcon(gfx.icon("pause" if p.is_playing() else "play", c["bg"]))
        acc = self.bar_accent()
        self.shuffle_btn.setIcon(gfx.icon("shuffle", acc if p.shuffle else c["subtext"]))
        self.repeat_btn.setIcon(gfx.icon("repeat_one" if p.repeat == REPEAT_ONE else "repeat",
                                         c["subtext"] if p.repeat == REPEAT_OFF else acc))
        self.repeat_btn.setToolTip(["Répéter : désactivé", "Répéter : tout", "Répéter : ce titre"][p.repeat])
        t = p.current
        liked = bool(t and t["liked"])
        self.like_btn.setIcon(gfx.icon("heart_full" if liked else "heart", acc if liked else c["subtext"]))
        if hasattr(self, "speed_btn"):
            self.speed_btn.restyle()
        if hasattr(self, "cinema") and self.cinema.view is not None:
            self.cinema.view.dock.sync()
        if hasattr(self, "taskbar"):
            self.taskbar.update(playing=p.is_playing(), liked=liked, enabled=p.current_id is not None)
        v = self.vol.value()
        muted = p.is_muted() or v == 0
        self.vol_btn.setIcon(gfx.icon("volume_mute" if muted else ("volume_low" if v < 50 else "volume"),
                                      c["subtext"]))

    # ================================================================ navigation
    TITLES = {"home": "Accueil", "library": "Bibliothèque", "liked": "Titres likés", "search": "Recherche",
              "import": "Importer", "queue": "File d'attente", "settings": "Personnaliser", "studio": "Studio",
              "plugins": "Effets & outils", "lyrics": "Paroles", "params": "Paramètres", "artist": "Artiste",
              "wrapped": "Ton bilan", "blindtest": "Blind test", "success": "Succès", "clip": "Créer un clip"}

    def _set_nav(self, key):
        if key in getattr(self, "nav_btns", {}) and not self.nav_btns[key].isChecked():
            from .anim import pop
            pop(self.nav_btns[key], 1.25, 240)
        if hasattr(self, "tools_btn"):
            self.tools_btn.setChecked(key in self._TOOL_SLOTS)
        QTimer.singleShot(0, lambda k=key: self._sync_nav_ind(k))   # barre d'accent qui glisse jusqu'à l'onglet
        if key in self.nav_btns:
            self.nav_btns[key].setChecked(True)
        else:
            self.nav_group.setExclusive(False)
            for b in self.nav_btns.values():
                b.setChecked(False)
            self.nav_group.setExclusive(True)
        if key != "playlist":
            self.pl_list.clearSelection()
        if key != "search":
            boxes = [self.search_box]
            if key != "home":                       # la barre du haut cherche sur l'accueil : on la garde
                boxes.append(getattr(self, "top_search", None))
            for box in boxes:
                if box is not None and box.text():
                    box.blockSignals(True)
                    box.clear()
                    box.blockSignals(False)

    def _fade_out_page(self):
        """Fondu enchaîné entre deux pages : une image de la page actuelle s'efface doucement par-dessus la
        nouvelle (rapide : une seule image animée, rien n'est redessiné pendant le fondu)."""
        if not self.isVisible() or not hasattr(self, "_fade_lbl"):
            return
        r = QRect(self.stack.mapTo(self.bg, QPoint(0, 0)), self.stack.size())
        if r.isEmpty():
            return
        self._fade_anim.stop()
        self._fade_lbl.hide()
        self._fade_lbl.setPixmap(self.bg.grab(r))
        self._fade_lbl.setGeometry(r)
        self._fade_fx.setOpacity(1.0)
        self._fade_lbl.show()
        self._fade_lbl.raise_()
        self.toast_lbl.raise_()
        self.outline.raise_()
        self._cinema_top()
        self._fade_slide.stop()
        from .fx import STATE
        if STATE.get("motion", True):
            dx = 18 if getattr(self, "_going_back", False) else -18
            self._fade_slide.setStartValue(r.topLeft())
            self._fade_slide.setEndValue(r.topLeft() + QPoint(dx, 0))
            QTimer.singleShot(0, self._fade_slide.start)
        QTimer.singleShot(0, self._fade_anim.start)   # après le changement de page

    def _remember(self, view):
        """Mémorise la page actuelle pour les boutons précédent / suivant."""
        if view[0] != "lyrics":
            self.set_immersive(False)
        if view != self.view:
            self._fade_out_page()
        if view[0] != "studio":
            self.studio_page.pause()
        if view[0] != "plugins":
            self.plugins_page.pause()
        if view != self.view and not self._navigating:
            self._back.append(self.view)
            self._back = self._back[-50:]
            self._fwd.clear()
        self.view = view
        if view[0] not in ("library", "liked", "playlist", "artist", "mix"):
            self.set_tint(None)
        if view[0] == "playlist":
            pl = self.lib.get_playlist(view[1])
            self.toolbar_title.setText(pl["name"] if pl else "")
        elif view[0] == "artist":
            self.toolbar_title.setText("")          # le nom est dans le bandeau ; il vient ici en défilant
        elif view[0] == "mix":
            from . import mixes
            mix = mixes.find(self.lib, view[1])
            self.toolbar_title.setText(tr(mix["name"]) if mix else "")
        else:
            self.toolbar_title.setText(self.TITLES.get(view[0], ""))
        QTimer.singleShot(0, self._place_topsearch)
        self.back_btn.setEnabled(bool(self._back))
        self.fwd_btn.setEnabled(bool(self._fwd))
        self._sync_lyrics_btn()

    def _sync_lyrics_btn(self):
        if hasattr(self, "lyrics_btn"):
            on = self.view[0] == "lyrics"
            self.lyrics_btn.setIcon(gfx.icon("mic", self.settings.colors["accent" if on else "subtext"]))
            self.lyrics_btn.setToolTip("Fermer les paroles" if on else "Paroles en karaoké")

    def show_artist(self, name):
        """Page d'un artiste : ses sons de la bibliothèque + ses titres populaires à ajouter."""
        name = (name or "").strip()
        if not name:
            return
        self._remember(("artist", name))
        self._set_nav("artist")
        self.artist_page.open(name)
        self.stack.setCurrentWidget(self.artist_page)

    # ================================================================ mixes (Daily Mix, En boucle…)
    def mix_cover(self, mix, size, radius):
        if mix["kind"] == "daily":
            return gfx.mix_cover(size, radius, mix["hue"], self.lib.get(mix["face"]), num=mix["num"])
        return gfx.mix_cover(size, radius, mix["hue"], icon_name=mix["icon"], label=tr(mix["name"]))

    def show_mix(self, key):
        self._show_tracks("mix", key)

    def play_mix(self, key, shuffle=False):
        from . import mixes
        mix = mixes.find(self.lib, key)
        if not mix or not mix["ids"]:
            return self.toast("Ce mix est vide.")
        if shuffle:
            self.player.play_shuffled(list(mix["ids"]))
            self.sync_player_buttons()
        else:
            self.player.play_list(list(mix["ids"]), 0)

    def save_mix(self, key):
        """Le mix du jour → une vraie playlist (qui ne changera plus)."""
        from . import mixes
        mix = mixes.find(self.lib, key)
        if not mix or not mix["ids"]:
            return
        name = f"{tr(mix['name'])} — {datetime.date.today().strftime('%d/%m')}"
        pl = self.lib.create_playlist(name, tr(mixes.description(mix)))
        self.lib.add_to_playlist(pl["id"], list(mix["ids"]))
        self.refresh_all()
        self.toast(f"Playlist « {name} » créée")

    def mix_menu(self, key, pos):
        menu = self._new_menu()
        menu.addAction("Lire", lambda: self.play_mix(key))
        menu.addAction("Lecture aléatoire", lambda: self.play_mix(key, shuffle=True))
        from . import mixes
        menu.addAction("Ajouter à la file d'attente",
                       lambda: self.player.enqueue(list((mixes.find(self.lib, key) or {"ids": []})["ids"])))
        menu.addAction("Enregistrer comme playlist", lambda: self.save_mix(key))
        menu.exec(pos)

    def show_wrapped(self):
        """4tafy Wrapped : ton année en musique, en une image à partager."""
        self._remember(("wrapped", None))
        self._set_nav("wrapped")
        self.wrapped_page.open()
        self.stack.setCurrentWidget(self.wrapped_page)

    def show_blindtest(self):
        self._remember(("blindtest", None))
        self._set_nav("blindtest")
        self.blind_page.open()
        self.stack.setCurrentWidget(self.blind_page)

    def show_success(self):
        self._remember(("success", None))
        self._set_nav("success")
        self.success_page.open()
        self.stack.setCurrentWidget(self.success_page)

    def show_clip(self, tid):
        """Créer un clip vidéo d'un son (menu clic droit)."""
        t = self.lib.get(tid)
        if not t:
            return self.show_home()
        self._remember(("clip", tid))
        self._set_nav("clip")
        self.clip_page.open(t)
        self.stack.setCurrentWidget(self.clip_page)

    def show_lyrics(self, toggle=True):
        """Bouton micro : ouvre les paroles en karaoké (re-clic = retour à la page d'avant)."""
        if toggle and self.view[0] == "lyrics":
            if self._back:
                return self.go_back()
            return self.show_home()
        self._remember(("lyrics", None))
        self._set_nav("lyrics")
        self.stack.setCurrentWidget(self.lyrics_page)

    def _open_view(self, view):
        self._navigating = True
        try:
            kind, pid = view
            if kind == "playlist" and self.lib.get_playlist(pid):
                self.open_playlist(pid)
            elif kind == "search":
                self._show_tracks("search")
            elif kind == "artist":
                self.show_artist(pid)
            elif kind == "mix":
                self.show_mix(pid)
            else:
                {"library": self.show_library, "liked": self.show_liked, "import": self.show_import,
                 "queue": self.show_queue, "settings": self.show_settings, "params": self.show_params,
                 "studio": self.show_studio, "plugins": self.show_plugins, "wrapped": self.show_wrapped,
                 "blindtest": self.show_blindtest, "success": self.show_success, "clip": lambda: self.show_clip(pid),
                 "lyrics": lambda: self.show_lyrics(toggle=False)}.get(kind, self.show_home)()
        finally:
            self._navigating = False

    def go_back(self):
        if self._back:
            self._fwd.append(self.view)
            self._going_back = True
            try:
                self._open_view(self._back.pop())
            finally:
                self._going_back = False
            self.back_btn.setEnabled(bool(self._back))
            self.fwd_btn.setEnabled(bool(self._fwd))

    def go_forward(self):
        if self._fwd:
            self._back.append(self.view)
            self._open_view(self._fwd.pop())
            self.back_btn.setEnabled(bool(self._back))
            self.fwd_btn.setEnabled(bool(self._fwd))

    def _on_search(self, text, force=False):
        if text.strip() or force:
            if self.view[0] != "search":
                self._show_tracks("search")
            self.tracks_page.set_filter(text)
        elif self.view[0] == "search":
            self.tracks_page.set_filter("")

    def show_home(self):
        self._remember(("home", None))
        self._set_nav("home")
        self.home._cascade_next = True       # cartes qui apparaissent l'une après l'autre
        self.home.rebuild()
        self.stack.setCurrentWidget(self.home)

    def _show_tracks(self, mode, pid=None):
        self._remember((mode, pid))
        self._set_nav(mode)
        self.tracks_page.show_mode(mode, pid)
        self.stack.setCurrentWidget(self.tracks_page)

    def show_library(self):
        self._show_tracks("library")

    def show_liked(self):
        self._show_tracks("liked")

    def show_search(self):
        self.search_box.setFocus()

    def open_playlist(self, pid):
        self._show_tracks("playlist", pid)
        for i in range(self.pl_list.count()):
            it = self.pl_list.item(i)
            if it.data(Qt.UserRole) == pid:
                self.pl_list.setCurrentItem(it)

    def show_import(self):
        self._remember(("import", None))
        self._set_nav("import")
        self.import_page.refresh_targets()
        self.stack.setCurrentWidget(self.import_page)
        self.import_page.links.setFocus()

    def show_queue(self):
        self._remember(("queue", None))
        self._set_nav("queue")
        self.queue_page.refresh()
        self.stack.setCurrentWidget(self.queue_page)

    def show_settings(self):
        self._remember(("settings", None))
        self._set_nav("settings")
        self.settings_page.load()
        self.stack.setCurrentWidget(self.settings_page)

    def show_params(self):
        self._remember(("params", None))
        self._set_nav("params")
        self.settings_page.load()
        self.stack.setCurrentWidget(self.settings_page.params_page)

    def show_studio(self):
        self._remember(("studio", None))
        self._set_nav("studio")
        self.studio_page.refresh_sources()
        self.stack.setCurrentWidget(self.studio_page)

    def show_plugins(self):
        self._remember(("plugins", None))
        self._set_nav("plugins")
        self.plugins_page.refresh_sources()
        self.stack.setCurrentWidget(self.plugins_page)

    def open_plugin(self, pid, tid):
        self.show_plugins()
        self.plugins_page.open_with(pid, tid)

    def open_studio(self, tid):
        self.show_studio()
        self.studio_page.load_track(tid)

    def current_icon(self):
        """Icône perso (Personnaliser → Icône de l'application) ou l'icône 4tafy aux couleurs du thème."""
        s = self.settings
        icon = gfx.custom_app_icon(s["custom_icon"], s["icon_round"]) if s["custom_icon"] else None
        icon = icon or gfx.app_icon(s.colors["accent"])
        try:  # copie .ico, toujours à jour, pour le raccourci du Bureau
            from .config import ICON_ICO
            ICON_ICO.parent.mkdir(parents=True, exist_ok=True)
            gfx.save_ico(icon, ICON_ICO)
        except Exception:
            pass
        return icon

    def set_tint(self, color):
        self.main_panel.set_tint(color)

    def card_play_icon(self):
        return self._card_icon

    def schedule_refresh(self):
        if not self._refresh_timer.isActive():
            self._refresh_timer.start()

    def refresh_all(self):
        self._refresh_playlists()
        self._refresh_col()
        self.import_page.refresh_targets()
        kind = self.view[0]
        if kind == "home":
            self.home.rebuild()
        elif kind in ("library", "liked", "playlist", "search", "mix"):
            self.tracks_page.refresh()
        elif kind == "queue":
            self.queue_page.refresh()
        elif kind == "artist":
            self.artist_page.refresh()

    def _playlists_moved(self, rows, to):
        ids = [p["id"] for p in self.lib.playlists]
        block = [ids[r] for r in rows if r < len(ids)]
        rest = [pid for i, pid in enumerate(ids) if i not in rows]
        k = sum(1 for i in range(len(ids)) if i not in rows and i < to)
        self.lib.reorder_playlists(rest[:k] + block + rest[k:])
        self.refresh_all()

    def _refresh_playlists(self):
        self.pl_list.colors = self.settings.colors
        cur = self.view[1] if self.view[0] == "playlist" else None
        self.pl_list.clear()
        self.pl_list.setIconSize(QSize(42, 42))
        for pl in self.lib.playlists:
            n = len(pl["tracks"])
            sub = tr("Playlist · {n} titres").format(n=n) if n != 1 else tr("Playlist · 1 titre")
            it = QListWidgetItem(self.playlist_cover(pl, 42, 8), f"{pl['name']}\n{sub}")
            it.setToolTip(f"{pl['name']} • {n} titre{'s' * (n > 1)}")
            it.setData(Qt.UserRole, pl["id"])
            it.setSizeHint(QSize(0, 56))
            self.pl_list.addItem(it)
            if pl["id"] == cur:
                it.setSelected(True)

    # ================================================================ lecture
    def play_ids(self, ids, start=0):
        self.player.play_list(ids, start, self.view[1] if self.view[0] == "playlist" else None)

    def play_playlist(self, pid, shuffle=False):
        ids = [t["id"] for t in self.lib.playlist_tracks(pid)]
        if not ids:
            return self.toast("Cette playlist est vide.")
        if shuffle:
            self.player.play_shuffled(ids, pid)
            self.sync_player_buttons()
        else:
            self.player.play_list(ids, 0, pid)

    def _on_output_unplugged(self, _dev):
        if self.settings["pause_unplug"] and self.player.is_playing():
            self.player.toggle()
            self.toast("Sortie audio débranchée : lecture mise en pause")
        else:
            self.toast("Sortie audio changée")

    def _check_updates_quietly(self):
        from .updater import Updater
        self._updater = Updater(self)
        self._updater.checked.connect(self._on_launch_update)
        self._updater.applied.connect(self._on_launch_update_applied)
        self._updater.check()

    def _on_launch_update(self, r):
        """Vérification au lancement : s'il y a une version plus récente, elle s'installe toute seule, sans
        question (fichiers ajoutés / remplacés, jamais supprimés ; les anciens sont sauvegardés)."""
        from .updater import vstr
        if r.get("error") or r.get("up_to_date") or r.get("devcopy"):
            return  # pas de réseau, déjà à jour, ou ta copie modifiée par toi : on n'y touche pas tout seul
        if r.get("frozen") and not r["commit"].get("installer"):
            return  # release sans installateur : rien à installer automatiquement
        c = r["commit"]
        self._update_label = vstr(c["version"]) if c.get("version") else c["label"]
        if not r.get("frozen") and self._busy():
            # version Python pendant l'écoute : on n'écrit pas les fichiers de l'appli qui tourne, ce sera à la
            # fermeture (rapide : tout est déjà téléchargé)
            self._apply_on_exit = True
            self.toast(f"4tafy {self._update_label} est prêt : il s'installera quand tu fermeras l'appli")
            return
        if r.get("frozen"):
            from .updater import remember_try, tried_recently
            if tried_recently(self.settings, c):    # refusée ou ratée : pas de nouvel essai tout seul avant demain
                self.toast(f"4tafy {self._update_label} est disponible : Paramètres → Mises à jour")
                return
            remember_try(self.settings, c)
        self.toast(f"Mise à jour de 4tafy vers la version {self._update_label}…")
        self._updater.update()

    def _busy(self):
        """Ne pas redémarrer maintenant : musique en cours, import en cours, ou Studio / Plugins ouverts."""
        return (self.player.is_playing() or self.worker.total > 0
                or self.view[0] in ("studio", "plugins"))

    def _on_launch_update_applied(self, res):
        if not res["ok"]:
            return self.toast(res["msg"])
        label = getattr(self, "_update_label", "")
        if self._busy():  # on ne coupe pas la musique : la nouvelle version sera là au prochain lancement
            self.toast(f"Version {label} téléchargée : elle s'installera quand tu fermeras 4tafy" if res.get("frozen")
                       else f"4tafy {label} installé : les nouveautés seront là au prochain lancement")
            return
        from .updater import restart
        if res.get("frozen") and sys.platform != "win32":
            self.toast(f"Entre ton mot de passe Linux pour installer 4tafy {label}")
        else:
            self.toast(f"4tafy {label} installé : redémarrage…")
        QTimer.singleShot(1500, lambda: restart(self))

    def update_refused(self, path):
        """Linux : mot de passe annulé, ou système qui ne sait pas le demander. 4tafy reste ouvert et donne la
        commande à lancer soi-même."""
        from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLayout, QLineEdit, QPushButton, QVBoxLayout
        from .updater import linux_command
        d = QDialog(self)
        d.setAttribute(Qt.WA_DeleteOnClose)
        d.setWindowTitle("Mise à jour de 4tafy")
        root = QVBoxLayout(d)
        root.setSizeConstraint(QLayout.SetMinimumSize)
        root.setContentsMargins(24, 22, 24, 18)
        root.setSpacing(12)
        h = QLabel("Mise à jour pas encore installée")
        h.setObjectName("h2")
        root.addWidget(h)
        sub = QLabel("Linux n'a pas reçu ton mot de passe. Tu peux réessayer dans Paramètres → Mises à jour, ou "
                     "fermer 4tafy et lancer cette commande dans un terminal :")
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        sub.setFixedWidth(512)
        root.addWidget(sub)
        row = QHBoxLayout()
        field = QLineEdit(linux_command(path))
        field.setReadOnly(True)
        field.setCursorPosition(0)
        row.addWidget(field, 1)
        copy = QPushButton("Copier")
        copy.setObjectName("accent")
        copy.setCursor(Qt.PointingHandCursor)
        copy.clicked.connect(lambda: (QApplication.clipboard().setText(field.text()), copy.setText("Copié")))
        row.addWidget(copy)
        root.addLayout(row)
        foot = QHBoxLayout()
        foot.addStretch()
        ok = QPushButton("Fermer")
        ok.setObjectName("dlg")
        ok.clicked.connect(d.accept)
        foot.addWidget(ok)
        root.addLayout(foot)
        d.open()

    def _resume_session(self):
        """Au lancement : reprendre où on s'était arrêté (Paramètres → Lecture), en pause."""
        st = self.settings["resume_state"]
        if not self.settings["resume"] or not st or self.player.current_id:
            return
        if self.player.restore(st):
            self.sync_player_buttons()

    def _save_session(self, write=False):
        """Mémorise la file, le son en cours et le moment (toutes les 30 s, à chaque son, à la fermeture)."""
        if not self.settings["resume"]:
            if self.settings["resume_state"]:
                self.settings["resume_state"] = {}
                write and self.settings.save()
            return
        if not self.player.current_id:
            return
        self.settings["resume_state"] = self.player.state()
        if write:
            self.settings.save()

    def announce_releases(self, items):
        """Nouveaux sons d'artistes suivis (voir follow.py) : notification Windows, une seule fois par son."""
        from . import follow
        new = follow.new_releases(self.settings, items)
        if not new:
            return
        first = new[0]
        artist = first.get("for_artist") or first.get("artist") or ""
        if len(new) == 1:
            self.notify(f"Nouveau son de {artist}", f"{first['title']} — {first.get('album', '')}".strip(" —"),
                        artist)
        else:
            who = sorted({it.get("for_artist") or it.get("artist") or "" for it in new})
            self.notify(f"{len(new)} nouveaux sons de tes artistes", ", ".join(who[:4]), artist)

    def notify(self, title, text, artist=None):
        """Notification Windows (bulle près de l'horloge) ; un clic dessus ouvre l'artiste."""
        from PySide6.QtWidgets import QSystemTrayIcon
        from .i18n import tr
        self.toast(f"{tr(title)} : {text}")
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self._notify_artist = artist
        if self.tray is not None:            # icône permanente (musique en arrière-plan) : on la réutilise
            self.tray.showMessage(tr(title), text, self.windowIcon(), 8000)
            return
        tray = getattr(self, "_notify_tray", None)
        if tray is None:
            tray = self._notify_tray = QSystemTrayIcon(self.windowIcon(), self)
            tray.messageClicked.connect(self._tray_message_clicked)
        tray.show()
        tray.showMessage(tr(title), text, self.windowIcon(), 8000)
        QTimer.singleShot(12000, tray.hide)

    def _start_windows_media(self):
        """Panneau multimédia de Windows, écran de verrouillage, touches multimédia et casque (winmedia.py)."""
        if QApplication.platformName() != "windows":
            return   # captures hors écran (tests) : pas de vraie fenêtre Windows
        from .winmedia import WindowsMedia
        try:
            self.winmedia = WindowsMedia(self)
        except OSError as e:   # Windows trop ancien ou service multimédia indisponible : 4tafy marche sans
            print(f"[4tafy] contrôles multimédia de Windows indisponibles : {e}")

    def toggle_play(self):
        if self.view[0] == "studio" and self.studio_page.audio is not None:
            self.studio_page.toggle_play()  # Espace dans le Studio = pré-écoute en direct
            return
        if not self.player.toggle():
            ids = self.tracks_page.table.visible_ids() if self.view[0] in ("library", "liked", "playlist", "search") \
                else [t["id"] for t in self.lib.all_tracks()]
            if ids:
                self.player.play_list(ids, 0, self.view[1] if self.view[0] == "playlist" else None)

    def _on_track(self, t):
        if t:
            self.now_title.setText(self._elide(t["title"], self.now_title, 210))
            self.now_artist.set_artist(t["artist"] or "Artiste inconnu", bool(t["artist"]))
            self.now_title.setToolTip(t["title"])
            self.setWindowTitle(f"{t['title']} • {t['artist']} — 4tafy" if t["artist"] else f"{t['title']} — 4tafy")
            if hasattr(self, "taskbar"):
                self.taskbar.set_tooltip(f"{t['title']} — {t['artist']}" if t["artist"] else t["title"])
            self.t_tot.setText(fmt_time(t["duration"]))
        else:
            self.now_title.setText("Rien en lecture")
            self.now_artist.set_artist("Choisis un son pour commencer", False)
            self.setWindowTitle("4tafy")
        from .anim import crossfade_pixmap
        crossfade_pixmap(self.now_cover, gfx.track_cover(t, 48, 6))
        if hasattr(self, "waves") and t:
            from .anim import fade_in
            for w in (self.now_cover, self.now_title):     # le nouveau son apparaît en fondu
                fade_in(w, 260, 0.15)
        if hasattr(self, "waves"):
            self.seek.set_wave(None)
            self.mini.seek.set_wave(None)
            self.waves.request(t)
            self.apply_cover_tint()
            if self.tray is not None:
                self.tray.setToolTip(f"4tafy — {t['title']}" if t else "4tafy")
        for tbl in (self.tracks_page.table, self.queue_page.now, self.queue_page.next, self.artist_page.table):
            tbl.playing_id = self.player.current_id
            tbl.viewport().update()
        self.sync_player_buttons()

    # ================================================================ couleur, forme d'onde, mini-lecteur, arrière-plan
    def apply_cover_tint(self, animate=True):
        from .nowplaying import cover_tint
        if not hasattr(self, "mini"):      # appelé pendant la construction de la page Paramètres
            return
        t = self.player.current
        tint = cover_tint(t, self.settings.colors) if self.settings["cover_colors"] else None
        for w in (self.bar, self.seek, self.mini):
            w.set_tint(tint, animate)
        self._tint = tint
        QTimer.singleShot(600 if animate else 0, self._apply_bar_accent)   # après le fondu de couleur

    def bar_accent(self):
        """Couleur d'accent de la barre du bas : celle de la pochette (si activé), sinon celle du thème."""
        t = getattr(self, "_tint", None)
        return t.name() if t is not None and t.alpha() else self.settings.colors["accent"]

    def _apply_bar_accent(self):
        acc = self.bar_accent()
        self.vol.set_accent(acc)          # dessiné à la main (voir VolumeSlider) : poignée toujours ronde et entière
        self.sync_player_buttons()

    def _on_wave(self, tid, wave):
        if tid == self.player.current_id:
            self.seek.set_wave(wave)
            self.mini.seek.set_wave(wave)
            nxt = self.player.upcoming()[:1]       # la suivante est préparée : elle s'affichera tout de suite
            if nxt and self.lib.get(nxt[0]):
                QTimer.singleShot(1500, lambda t=self.lib.get(nxt[0]): self.waves.prefetch(t))

    def enter_mini(self):
        """La grande fenêtre laisse place au mini-lecteur (toujours au premier plan)."""
        self.mini.refresh()
        self.mini.seek.setRange(0, max(1, self.player.mp.duration()))
        self.mini._pos(self.player.mp.position())
        self.mini.show()
        self.mini.raise_()
        self.hide()

    def _mini_for_minimize(self):
        if not self.isMinimized():
            return
        self.mini.refresh()
        self.mini.seek.setRange(0, max(1, self.player.mp.duration()))
        self.mini._pos(self.player.mp.position())
        self.mini.show()
        self.mini.raise_()

    def exit_mini(self):
        self.mini.hide()
        self.show_main()

    def show_main(self):
        self.mini.hide()
        self.showNormal()
        self.raise_()
        self.activateWindow()
        if hasattr(self, "pill"):
            self.pill.arm()

    def update_tray(self):
        """Icône près de l'horloge : présente tant que « garder la musique en arrière-plan » est activé."""
        from PySide6.QtWidgets import QMenu, QSystemTrayIcon
        if not hasattr(self, "tray"):      # appelé pendant la construction de la page Paramètres
            return
        app = QApplication.instance()
        want = self.settings["close_to_tray"] and QSystemTrayIcon.isSystemTrayAvailable()
        app.setQuitOnLastWindowClosed(not want)
        if not want:
            if self.tray is not None:
                self.tray.hide()
            return
        if self.tray is None:
            self.tray = QSystemTrayIcon(self.windowIcon(), self)
            self.tray.setToolTip("4tafy")
            menu = QMenu()
            menu.addAction("Ouvrir 4tafy", self.show_main)
            menu.addAction("Mini-lecteur", self.enter_mini)
            menu.addSeparator()
            menu.addAction("Lecture / Pause", self.toggle_play)
            menu.addAction("Suivant", lambda: self.player.next())
            menu.addAction("Précédent", self.player.prev)
            menu.addSeparator()
            menu.addAction("Quitter 4tafy", self.quit_app)
            self._tray_menu = menu
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(self._tray_clicked)
            self.tray.messageClicked.connect(self._tray_message_clicked)
        self.tray.setIcon(self.windowIcon())
        self.tray.show()

    def _tray_clicked(self, reason):
        from PySide6.QtWidgets import QSystemTrayIcon
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show_main()

    def _tray_message_clicked(self):
        self.show_main()
        if getattr(self, "_notify_artist", None):
            self.show_artist(self._notify_artist)
            self._notify_artist = None

    def quit_app(self):
        """Quitter pour de vrai (menu de l'icône près de l'horloge, arrêt de Windows)."""
        self._really_quit = True
        self.mini.hide()
        if self.tray is not None:
            self.tray.hide()
        self.close()
        QApplication.instance().quit()

    @staticmethod
    def _elide(text, label, width):
        return label.fontMetrics().elidedText(text, Qt.ElideRight, width)

    def _on_playing(self, playing):
        for tbl in (self.tracks_page.table, self.queue_page.now, self.queue_page.next, self.artist_page.table):
            tbl.is_playing = playing
            tbl.viewport().update()
        self.sync_player_buttons()

    def _on_position(self, ms):
        if not self._seeking:
            self.seek.setValue(ms)
            self.t_cur.setText(fmt_time(ms / 1000))
        d = self.player.mp.duration()
        if d > 0:
            self.t_tot.setText(fmt_time(d / 1000))

    def _seek_release(self):
        self._seeking = False
        self.player.seek(self.seek.value())

    def _on_volume(self, v):
        self.player.set_volume(v)
        if v > 0 and self.player.is_muted():
            self.player.set_muted(False)
        self.settings["volume"] = v
        self.sync_player_buttons()

    def _toggle_mute(self):
        self.player.set_muted(not self.player.is_muted())
        self.sync_player_buttons()

    def _toggle_shuffle(self):
        self.player.set_shuffle(not self.player.shuffle)
        self.settings["shuffle"] = self.player.shuffle
        self.sync_player_buttons()
        self.toast("Lecture aléatoire activée" if self.player.shuffle else "Lecture aléatoire désactivée")

    def _cycle_repeat(self):
        self.settings["repeat"] = self.player.cycle_repeat()
        self.sync_player_buttons()

    def _like_current(self):
        if self.player.current_id:
            self.toggle_like(self.player.current_id)

    def toggle_like(self, tid):
        liked = self.lib.toggle_like(tid)
        self.toast("Ajouté aux titres likés ♥" if liked else "Retiré des titres likés")
        self.sync_player_buttons()
        if self.view[0] == "liked":
            self.tracks_page.refresh()
        else:
            self.tracks_page.table.viewport().update()

    def _animate(self):
        if self.player.is_playing():
            for tbl in (self.tracks_page.table, self.queue_page.now, self.queue_page.next):
                if tbl.isVisible():
                    tbl.phase += 0.55
                    tbl.viewport().update()

    # ================================================================ menus
    def track_menu(self, tids, pos, pid=None, queue_positions=None):
        tids = [t for t in tids if self.lib.get(t)]
        if not tids:
            return
        n = len(tids)
        menu = self._new_menu()
        col = self.settings.colors["subtext"]
        ic = lambda name: gfx.icon(name, col)

        def sub_menu(text, icon_name):
            m = self._new_menu(text)
            m.setIcon(ic(icon_name))
            return m
        menu.addAction(ic("play"), "Lire", lambda: self.play_ids(tids, 0))
        menu.addAction(ic("next"), "Lire ensuite", lambda: (self.player.enqueue(tids, play_next=True),
                                                 self.toast(f"{n} titre(s) joué(s) ensuite")))
        menu.addAction(ic("queue"), "Ajouter à la file d'attente", lambda: (self.player.enqueue(tids),
                                                                self.toast(f"{n} titre(s) ajouté(s) à la file")))
        sub = sub_menu("Ajouter à la playlist", "list")
        menu.addMenu(sub)
        sub.addAction(ic("plus"), "Nouvelle playlist…", lambda: self.new_playlist(tids))
        if self.lib.playlists:
            sub.addSeparator()
        for pl in self.lib.playlists:
            sub.addAction(pl["name"], lambda p=pl["id"], name=pl["name"]: self._add_to_pl(p, name, tids))
        all_liked = all(self.lib.get(t)["liked"] for t in tids)
        menu.addAction(ic("heart_full" if all_liked else "heart"),
                       "Retirer des titres likés" if all_liked else "Ajouter aux titres likés",
                       lambda: self._set_liked(tids, not all_liked))
        names = artist_names(self.lib.get(tids[0])["artist"]) if n == 1 else []
        if len(names) == 1:
            menu.addAction(ic("person"), "Voir l'artiste", lambda: self.show_artist(names[0]))
        elif names:
            am = sub_menu("Voir l'artiste", "person")
            for name in names:
                am.addAction(name, lambda a=name: self.show_artist(a))
            menu.addMenu(am)
        if pid:
            menu.addAction(ic("close"), "Retirer de cette playlist", lambda: (self.lib.remove_from_playlist(pid, tids),
                                                                  self.refresh_all()))
        if queue_positions:
            menu.addAction(ic("close"), "Retirer de la file d'attente", lambda: self.player.remove_from_queue(queue_positions))
        t = self.lib.get(tids[0]) if n == 1 else None
        if t and t["source"] not in ("local", "studio") and t.get("match") == "uncertain":
            menu.addAction(ic("search"), "Corriger le son (mauvaise musique)…", lambda: self.fix_match(tids[0]))
        if n == 2:
            menu.addAction(ic("mix"), "Mixer ces 2 sons (superposés)…", lambda: self.overlay_mix(tids, pid))
        if t:
            menu.addAction(ic("cinema"), "Créer un clip vidéo…", lambda: self.show_clip(tids[0]))
        # le reste, moins courant, est rangé sous « Plus »
        more = sub_menu("Plus", "dots")
        if n >= 2:
            more.addAction(ic("link"), f"Fusionner ces {n} sons en une seule musique…", lambda: self.merge_tracks(tids, pid))
        if pid and n == 1:
            more.addAction(ic("up"), "Monter", lambda: (self.lib.move_in_playlist(pid, tids[0], -1), self.refresh_all()))
            more.addAction(ic("down"), "Descendre", lambda: (self.lib.move_in_playlist(pid, tids[0], 1), self.refresh_all()))
        if t:
            more.addAction(ic("sliders"), "Ouvrir dans le Studio…", lambda: self.open_studio(tids[0]))
            usable = self.plugins_page.transform_plugins()
            if usable:
                pm = sub_menu("Effets", "wand")
                for pl in usable:
                    pm.addAction(f"{pl.name}…", lambda pid=pl.id, tid=tids[0]: self.open_plugin(pid, tid))
                more.addMenu(pm)
            if t["source"] not in ("local", "studio") and t.get("match") != "uncertain":
                more.addAction(ic("search"), "Corriger le son (mauvaise musique)…", lambda: self.fix_match(tids[0]))
            more.addAction(ic("edit"), "Modifier les infos…", lambda: self.edit_track(tids[0]))
            more.addAction(ic("folder"), "Afficher le fichier", lambda: self._reveal(t["path"]))
            if t["url"].startswith("http"):
                more.addAction(ic("link"), "Ouvrir la page d'origine", lambda: QDesktopServices.openUrl(QUrl(t["url"])))
        if not more.isEmpty():
            menu.addMenu(more)
        menu.addSeparator()
        menu.addAction(ic("trash"), f"Supprimer de la bibliothèque{' (' + str(n) + ')' if n > 1 else ''}…",
                       lambda: self.delete_tracks(tids))
        menu.exec(pos)

    def _set_liked(self, tids, value):
        for t in tids:
            self.lib.tracks[t]["liked"] = value
        self.lib.save()
        self.sync_player_buttons()
        self.refresh_all()

    def _add_to_pl(self, pid, name, tids):
        added = self.lib.add_to_playlist(pid, tids)
        self.toast(f"{added} titre(s) ajouté(s) à « {name} »" if added else f"Déjà dans « {name} »")
        self.refresh_all()

    def _tracks_dropped_on_pl(self, row, tids):
        """Sons glissés depuis une liste et lâchés sur une playlist du menu de gauche."""
        it = self.pl_list.item(row)
        pl = self.lib.get_playlist(it.data(Qt.UserRole)) if it else None
        if pl:
            self._add_to_pl(pl["id"], pl["name"], tids)

    def _pl_list_menu(self, pos):
        it = self.pl_list.itemAt(pos)
        if it:
            self.playlist_menu(it.data(Qt.UserRole), self.pl_list.viewport().mapToGlobal(pos))
        else:
            menu = self._new_menu()
            menu.addAction("Nouvelle playlist…", lambda: self.new_playlist())
            menu.exec(self.pl_list.viewport().mapToGlobal(pos))

    def playlist_menu(self, pid, pos):
        pl = self.lib.get_playlist(pid)
        if not pl:
            return
        menu = self._new_menu()
        menu.addAction("Lire", lambda: self.play_playlist(pid))
        menu.addAction("Lecture aléatoire", lambda: self.play_playlist(pid, shuffle=True))
        menu.addAction("Partager la playlist…", lambda: self.share_playlist(pid))
        menu.addAction("Envoyer vers mon iPhone (Wi-Fi)…", lambda: self.send_to_phone([pid]))
        menu.addAction("Renommer…", lambda: self.rename_playlist(pid))
        more = self._new_menu("Plus")
        more.addAction("Ajouter à la file d'attente",
                       lambda: self.player.enqueue([t["id"] for t in self.lib.playlist_tracks(pid)]))
        more.addAction("Modifier la description…", lambda: self.describe_playlist(pid))
        more.addAction("Changer la pochette…", lambda: self.change_playlist_cover(pid))
        if pl.get("cover"):
            more.addAction("Pochette automatique", lambda: (self.lib.update_playlist(pid, cover=""),
                                                            self.refresh_all()))
        more.addAction("Exporter en .m3u…", lambda: self.export_playlist(pid))
        more.addSeparator()
        more.addAction("Mettre toute la playlist en 8D…", lambda: self.playlist_8d(pid))
        more.addAction("Fusionner toute la playlist en une musique…",
                       lambda: self.merge_tracks([t["id"] for t in self.lib.playlist_tracks(pid)], pid))
        menu.addMenu(more)
        menu.addSeparator()
        menu.addAction("Supprimer la playlist…", lambda: self.delete_playlist(pid))
        menu.exec(pos)

    def overlay_mix(self, tids, pid=None):
        """Superpose 2 sons en un seul (on entend les deux en même temps)."""
        from pathlib import Path as _P
        from .overlay_mix import OverlayMixDialog
        ts = [self.lib.get(t) for t in tids[:2]]
        if len(ts) < 2 or not all(t and t.get("path") and _P(t["path"]).exists() for t in ts):
            return self.toast("Il faut 2 sons présents sur le PC pour faire un mix.")
        OverlayMixDialog(self, tids, pid).exec()

    def merge_tracks(self, tids, pid=None):
        from .merge_dialog import MergeDialog
        if len(tids) < 2:
            return self.toast("Sélectionne au moins 2 sons (Ctrl+clic ou Maj+clic).")
        MergeDialog(self, tids, pid).exec()

    def playlist_8d(self, pid):
        from .playlist_fx import Playlist8DDialog
        if not self.lib.playlist_tracks(pid):
            return self.toast("Cette playlist est vide.")
        Playlist8DDialog(self, pid).exec()

    # ================================================================ playlists
    def playlist_cover(self, pl, size, radius):
        if pl.get("cover") and Path(pl["cover"]).exists():
            return gfx.cover(pl["cover"], size, radius, pl["name"])
        t = self.lib.playlist_cover_track(pl["id"])
        if t:
            return gfx.cover(t["cover"], size, radius, pl["name"])
        return gfx.cover("", size, radius, pl["name"])

    def new_playlist(self, tids=None):
        name, ok = QInputDialog.getText(self, "Nouvelle playlist", "Nom de la playlist :",
                                        text=f"Ma playlist n°{len(self.lib.playlists) + 1}")
        if not ok or not name.strip():
            return
        pl = self.lib.create_playlist(name.strip())
        if tids:
            self.lib.add_to_playlist(pl["id"], tids)
            self.toast(f"Playlist « {pl['name']} » créée")
            self.refresh_all()
        else:
            self._refresh_playlists()
            self.open_playlist(pl["id"])

    def rename_playlist(self, pid):
        pl = self.lib.get_playlist(pid)
        name, ok = QInputDialog.getText(self, "Renommer", "Nouveau nom :", text=pl["name"])
        if ok and name.strip():
            self.lib.update_playlist(pid, name=name.strip())
            self.refresh_all()

    def describe_playlist(self, pid):
        pl = self.lib.get_playlist(pid)
        text, ok = QInputDialog.getText(self, "Description", "Description :", text=pl.get("description", ""))
        if ok:
            self.lib.update_playlist(pid, description=text.strip())
            self.refresh_all()

    def change_playlist_cover(self, pid):
        path, _ = QFileDialog.getOpenFileName(self, "Pochette de la playlist", str(Path.home() / "Pictures"),
                                              IMAGE_FILTER)
        if not path:
            return
        dest = COVERS_DIR / f"pl_{pid}{Path(path).suffix.lower()}"
        shutil.copy2(path, dest)
        gfx.forget_cover(str(dest))
        self.lib.update_playlist(pid, cover=str(dest))
        self.refresh_all()

    def export_playlist(self, pid):
        pl = self.lib.get_playlist(pid)
        path, _ = QFileDialog.getSaveFileName(self, "Exporter la playlist", str(Path.home() / f"{pl['name']}.m3u"),
                                              "Playlist (*.m3u)")
        if path:
            self.lib.export_m3u(pid, path)
            self.toast("Playlist exportée !")

    def delete_playlist(self, pid):
        pl = self.lib.get_playlist(pid)
        if QMessageBox.question(self, "Supprimer", f"Supprimer la playlist « {pl['name']} » ?\n"
                                "(les titres restent dans ta bibliothèque)") == QMessageBox.Yes:
            self.lib.delete_playlist(pid)
            if self.view == ("playlist", pid):
                self.show_home()
            self.refresh_all()

    # ================================================================ titres
    def edit_track(self, tid):
        t = self.lib.get(tid)
        dlg = EditTrackDialog(self, t)
        if dlg.exec() != QDialog.Accepted:
            return
        fields = {"title": dlg.title.text().strip() or t["title"], "artist": dlg.artist.text().strip(),
                  "album": dlg.album.text().strip()}
        if dlg.new_cover:
            dest = COVERS_DIR / f"{tid}{Path(dlg.new_cover).suffix.lower()}"
            try:
                shutil.copy2(dlg.new_cover, dest)
                gfx.forget_cover(str(dest))
                fields["cover"] = str(dest)
            except OSError as e:
                self.toast(f"Pochette non copiée : {e}")
        self.lib.update_track(tid, **fields)
        if tid == self.player.current_id:
            self._on_track(self.lib.get(tid))
        self.refresh_all()

    def fix_match(self, tid):
        from .fix_dialog import FixMatchDialog
        t = self.lib.get(tid)
        if t:
            FixMatchDialog(self, t).exec()

    def delete_tracks(self, tids):
        box = QMessageBox(self)
        box.setWindowTitle("Supprimer")
        box.setText(f"Supprimer {len(tids)} titre(s) de ta bibliothèque ?")
        cb = QCheckBox("Supprimer aussi les fichiers téléchargés par 4tafy")
        cb.setChecked(True)
        box.setCheckBox(cb)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
        if box.exec() != QMessageBox.Yes:
            return
        self.player.forget(set(tids))
        self.lib.remove_tracks(tids, delete_files=cb.isChecked())
        self.refresh_all()

    def _reveal(self, path):
        if not path or not Path(path).exists():
            return self.toast("Fichier introuvable")
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))

    # ================================================================ import
    def import_files_dialog(self, target="none"):
        files, _ = QFileDialog.getOpenFileNames(self, "Importer des fichiers audio", str(Path.home() / "Music"),
                                                AUDIO_FILTER)
        if files:
            self.worker.add_files(files, target)
            self.toast(f"{len(files)} fichier(s) en cours d'import")

    def import_folder_dialog(self, target="none"):
        folder = QFileDialog.getExistingDirectory(self, "Importer un dossier", str(Path.home() / "Music"))
        if folder:
            self.worker.add_files([folder], target)
            self.toast("Import du dossier en cours…")

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        md = e.mimeData()
        files, links = [], []
        for u in md.urls():
            if u.isLocalFile():
                files.append(u.toLocalFile())
            elif u.scheme() in ("http", "https"):
                links.append(u.toString())
        if not md.hasUrls() and md.hasText():
            links = [w for w in md.text().split() if w.startswith(("http", "spotify:"))]
        if files:
            self.worker.add_files(files, "none")
        if links:
            self.worker.add_urls(links, "auto")
        if files or links:
            self.toast(f"Import lancé : {len(files)} fichier(s), {len(links)} lien(s)")

    # ================================================================ divers
    def toast(self, msg):
        from .i18n import tr
        msg = tr(msg)
        self.toast_lbl.setText(msg if len(msg) < 140 else msg[:137] + "…")
        self.toast_lbl.adjustSize()
        w = min(self.toast_lbl.width(), self.bg.width() - 40)
        self.toast_lbl.resize(w, self.toast_lbl.height())
        self.toast_lbl.move((self.bg.width() - w) // 2,
                            self.bg.height() - self.bg.margin - 84 - 24 - self.toast_lbl.height())
        was = self.toast_lbl.isVisible()
        self.toast_lbl.show()
        self.toast_lbl.raise_()
        if not was or getattr(self.toast_lbl, "_fade_anim_out", None) is not None:
            from .anim import fade_in, slide_in
            old = getattr(self.toast_lbl, "_fade_anim_out", None)
            if old is not None:
                old.stop()
                self.toast_lbl._fade_anim_out = None
            fade_in(self.toast_lbl, 200)
            slide_in(self.toast_lbl, 0, 12, 240)
        self._toast_timer.start()

    def _toast_hide(self):
        from .anim import fade_out
        fade_out(self.toast_lbl, 220, then=lambda: setattr(self.toast_lbl, "_fade_anim_out", None))

    def _new_menu(self, title=""):
        """Menu contextuel aux coins arrondis (fond transparent autour)."""
        from .i18n import tr
        m = QMenu(tr(title), self)   # traduit tout de suite : le titre d'un sous-menu est recopié à son ajout
        m.setWindowFlags(m.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        m.setAttribute(Qt.WA_TranslucentBackground)
        return m

    def _place_outline(self):
        self.outline.setGeometry(self.bg.rect())
        self.outline.raise_()
        self._cinema_top()
        self.toast_lbl.raise_()

    def _cinema_top(self):
        """Le mode cinéma reste devant tout ce qui vient de repasser au premier plan (capsule, liseré, fondu)."""
        view = getattr(getattr(self, "cinema", None), "view", None)
        if view is not None:
            view.raise_()

    def _fit_bar(self):
        """Barre du bas : la zone de gauche prend la même largeur que celle de droite (commandes bien au centre),
        mais se resserre si la fenêtre est étroite pour laisser au moins 420 px aux commandes du milieu."""
        if not hasattr(self, "_bar_right"):
            return
        m = self.bar.layout().contentsMargins()
        avail = self.bar.width() - m.left() - m.right()
        need = self._bar_right.sizeHint().width()
        left = need if avail - 2 * need >= 420 else max(240, avail - need - 420)
        if self._bar_left.width() != left:
            self._bar_left.setFixedWidth(left)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_outline()
        QTimer.singleShot(0, self._fit_bar)
        QTimer.singleShot(0, self._fit_sidebar)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.WindowStateChange:
            if self.immersive and not self.isFullScreen() and not self.isMinimized():
                QTimer.singleShot(0, lambda: None if self.isFullScreen() or self.isMinimized()
                                  else self.set_immersive(False))      # sorti du plein écran par Windows
            if hasattr(self, "mini") and self.settings["mini_on_minimize"]:
                if self.isMinimized():               # réduit : le mini-lecteur prend le relais
                    QTimer.singleShot(0, self._mini_for_minimize)
                elif self.isVisible() and self.mini.isVisible():
                    self.mini.hide()
            if hasattr(self, "pill"):
                QTimer.singleShot(0, self.pill.arm)
            self.bg.set_maximized(self._filled())
            self.bg.set_paused(self.isMinimized())          # fond GIF / vidéo : en pause quand c'est réduit
            self.restyle_shape()
            self._place_outline()
        elif e.type() == QEvent.ActivationChange:
            self.lights.update()

    def restyle_shape(self):
        """Coins ronds ou droits selon la place de la fenêtre : seuls les trois panneaux qui touchent les coins sont
        restylés (tout restyler figeait 4tafy). Pendant le mode cinéma l'interface est cachée : il le redemande."""
        if getattr(getattr(self, "cinema", None), "view", None) is not None:   # (au démarrage, il n'existe pas encore)
            return
        edge = self._filled()
        for name in ("side", "content", "bar"):
            w = self.findChild(QFrame, name)
            if w is not None and bool(w.property("edge")) != edge:
                w.setProperty("edge", edge)
                w.style().unpolish(w)
                w.style().polish(w)
                w.update()

    def showEvent(self, e):
        super().showEvent(e)
        if sys.platform == "win32" and not getattr(self, "_styled", False):
            self._styled = True
            try:  # permet de réduire / restaurer la fenêtre en cliquant sur la barre des tâches
                import ctypes
                hwnd = int(self.winId())
                GWL_STYLE, WS_MINIMIZEBOX = -16, 0x00020000
                style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_STYLE)
                ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, style | WS_MINIMIZEBOX)
            except Exception:
                pass
            # au cas où le message « bouton de barre des tâches créé » serait arrivé trop tôt
            QTimer.singleShot(800, self.taskbar._add)

    def closeEvent(self, e):
        if self.tray is not None and self.tray.isVisible() and not self._really_quit:
            # fermer = cacher : la musique continue, 4tafy reste près de l'horloge
            e.ignore()
            self._save_session()
            self.settings.save()
            self.lib.save()
            self.hide()
            self.pill.arm()
            if not self.settings["tray_hint_shown"]:
                from .i18n import tr
                self.settings["tray_hint_shown"] = True
                self.settings.save()
                self.tray.showMessage(tr("4tafy continue en arrière-plan"),
                                      tr("La musique continue. Clique sur l'icône 4tafy près de l'horloge pour "
                                         "revenir, clic droit → Quitter pour fermer."), self.windowIcon(), 8000)
            return
        self.mini.hide()
        self.pill.hide()
        from .updater import install_on_exit
        install_on_exit()  # version .exe : mise à jour téléchargée pendant l'écoute → installée maintenant
        if getattr(self, "_apply_on_exit", False):  # version Python : mise à jour gardée pour la fermeture
            self._apply_on_exit = False
            self._updater.apply_now()
        self._save_session()
        self.settings.save()
        self.lib.save()
        if self.winmedia:
            self.winmedia.close()   # la carte disparaît du panneau multimédia de Windows
        self.lyrics_index.stop()
        self.discord.shutdown()
        self.stage.shutdown()
        self.eq.shutdown()
        self.studio_page.shutdown()
        self.plugins_page.shutdown()
        from . import live_tap
        live_tap.shutdown()   # après les effets en direct : il arrête aussi le fil audio
        self.discover.shutdown()
        self.worker.stop()
        if not self.worker.wait(2000):
            os._exit(0)  # un téléchargement bloqué ne doit pas empêcher de quitter
        super().closeEvent(e)
