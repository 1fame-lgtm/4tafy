"""Page « Personnaliser » (le look : thèmes, couleurs, fond d'écran, police, icône, export/import de thèmes)
et page « Paramètres » (engrenage : lecture, sortie du son, imports, mises à jour, stockage) — SettingsPage
construit les deux ; la 2e est self.params_page."""
import json
import shutil
import sys
import time
from pathlib import Path

from PySide6.QtCore import QProcess, QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QPainter, QPixmap
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QColorDialog, QComboBox, QFileDialog, QFontComboBox, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSlider, QSpinBox,
                               QVBoxLayout, QWidget)

from .config import APP_NAME, DATA_DIR, THEMES_DIR, VERSION, VIDEO_WALL_EXT, WALLPAPER_DIR, \
    WALLPAPER_FILTER
from . import theme_pack
from .themes import COLOR_LABELS, PRESETS
from . import graphics as gfx
from .widgets import ElidedLabel, Switch, clear_layout, hline

def preset_icon(colors, size=44):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(colors["bg"]))
    p.drawRoundedRect(QRectF(0, 0, size, size), 8, 8)
    p.setBrush(QColor(colors["panel"]))
    p.drawRoundedRect(QRectF(4, 4, size * 0.35, size - 8), 4, 4)
    p.setBrush(QColor(colors["accent"]))
    p.drawEllipse(QRectF(size * 0.5, size * 0.5, size * 0.38, size * 0.38))
    p.setBrush(QColor(colors["text"]))
    p.drawRoundedRect(QRectF(size * 0.48, size * 0.18, size * 0.42, 4), 2, 2)
    p.end()
    return QIcon(pm)


def color_icon(hex_color, w=40, h=26):
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(hex_color))
    p.drawRoundedRect(QRectF(0, 0, w, h), 6, 6)
    p.end()
    return QIcon(pm)


class SettingsPage(QScrollArea):
    ytdlp_done = Signal(bool, str)   # version .exe : fin du téléchargement de yt-dlp (depuis un thread)

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.s = main.settings
        self._loading = False
        self.ytdlp_done.connect(lambda ok, msg: self._update_done(None, 0 if ok else 1, msg))
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 24, 28, 40)
        lay.setSpacing(12)
        self.setWidget(body)
        # 2e page « Paramètres » (engrenage) : les vrais réglages, séparés du look. Mêmes contrôles / même logique
        # que cette page (load(), _set()…), seulement affichés ailleurs.
        self.params_page = QScrollArea()
        self.params_page.setWidgetResizable(True)
        self.params_page.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        params_body = QWidget()
        params_lay = QVBoxLayout(params_body)
        params_lay.setContentsMargins(28, 24, 28, 40)
        params_lay.setSpacing(12)
        self.params_page.setWidget(params_body)

        def title(text, sub=None):
            lay.addSpacing(10)
            lb = QLabel(text)
            lb.setObjectName("h2")
            lay.addWidget(lb)
            if sub:
                s = QLabel(sub)
                s.setObjectName("sub")
                s.setWordWrap(True)
                lay.addWidget(s)

        h1 = QLabel("Personnaliser 4tafy")
        h1.setObjectName("h1")
        lay.addWidget(h1)
        sub = QLabel("Le look de 4tafy : thèmes, couleurs, fond d'écran, police, icône. Tout s'applique en direct.")
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        lay.addWidget(sub)

        # ------------------------------------------------ thèmes
        title("Thèmes", "Choisis un thème de départ, puis ajuste chaque couleur si tu veux.")
        grid = QGridLayout()
        grid.setSpacing(10)
        self.preset_group = QButtonGroup(self)
        self.preset_btns = {}
        for i, (name, colors) in enumerate(PRESETS.items()):
            b = QPushButton(f"  {name}".replace("&", "&&"))
            b.setObjectName("preset")
            b.setCheckable(True)
            b.setIcon(preset_icon(colors))
            b.setIconSize(QSize(36, 36))
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(56)
            b.clicked.connect(lambda _=False, n=name: self.apply_preset(n))
            self.preset_group.addButton(b)
            self.preset_btns[name] = b
            grid.addWidget(b, i // 4, i % 4)
        from . import glass                              # thème complet (forme + fond), pas seulement des couleurs
        i = len(PRESETS)
        b = QPushButton(f"  {glass.NAME}")
        b.setObjectName("preset")
        b.setCheckable(True)
        b.setIcon(glass.preset_icon())
        b.setIconSize(QSize(36, 36))
        b.setCursor(Qt.PointingHandCursor)
        b.setMinimumHeight(56)
        b.setToolTip("Fond sombre, boutons ronds en verre et lecteur en capsule qui flotte")
        b.clicked.connect(self.apply_glass)
        self.preset_group.addButton(b)
        self.preset_btns[glass.NAME] = b
        grid.addWidget(b, i // 4, i % 4)
        lay.addLayout(grid)

        # ------------------------------------------------ mes thèmes (packs)
        title("Mes thèmes", "Les thèmes de tes packs : ils changent tout le look, pas seulement les couleurs "
              "(forme des boutons, contours, menu, polices, fond d'écran…). Clic = appliquer.")
        prow = QHBoxLayout()
        prow.setSpacing(10)
        load_pack = QPushButton("Charger un pack de thèmes…")
        load_pack.setObjectName("accent")
        load_pack.setCursor(Qt.PointingHandCursor)
        load_pack.setToolTip("Choisis le dossier du pack (par exemple « Pack de thèmes »)")
        load_pack.clicked.connect(self.load_pack)
        prow.addWidget(load_pack)
        for text, fn in (("Importer un thème…", self.import_theme),
                         ("Ouvrir le dossier des thèmes", lambda: (THEMES_DIR.mkdir(parents=True, exist_ok=True),
                                                                   QDesktopServices.openUrl(
                                                                       QUrl.fromLocalFile(str(THEMES_DIR)))))):
            b = QPushButton(text)
            b.setObjectName("ghost")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(fn)
            prow.addWidget(b)
        prow.addStretch()
        lay.addLayout(prow)
        self.my_box = QWidget()
        self.my_grid = QGridLayout(self.my_box)
        self.my_grid.setContentsMargins(0, 4, 0, 0)
        self.my_grid.setSpacing(10)
        self.my_btns = {}
        lay.addWidget(self.my_box)
        self.my_empty = QLabel("Aucun thème pour l'instant : télécharge un pack sur le site avec « Découvrir plus de "
                               "thèmes », puis « Importer un thème… » et choisis le fichier .zip.")
        self.my_empty.setObjectName("small")
        self.my_empty.setWordWrap(True)
        lay.addWidget(self.my_empty)
        mrow = QHBoxLayout()                       # sur sa ligne : la rangée du dessus est déjà pleine à 1000 px
        mrow.setContentsMargins(0, 2, 0, 0)
        more = QPushButton("Découvrir plus de thèmes")
        more.setObjectName("ghost")
        more.setCursor(Qt.PointingHandCursor)
        more.setIcon(gfx.icon("sparkle", self.s.colors["accent"]))
        more.setIconSize(QSize(16, 16))
        more.setToolTip("Les packs de thèmes gratuits sur le site 4tafy, avec un aperçu de chaque thème")
        more.clicked.connect(self.discover_themes)
        mrow.addWidget(more)
        mrow.addStretch()
        lay.addLayout(mrow)
        self._refresh_my_themes()

        # ------------------------------------------------ couleurs
        title("Couleurs")
        cgrid = QGridLayout()
        cgrid.setHorizontalSpacing(18)
        cgrid.setVerticalSpacing(8)
        self.color_btns = {}
        for i, (key, label) in enumerate(COLOR_LABELS.items()):
            b = QPushButton()
            b.setObjectName("swatch")
            b.setFixedSize(52, 34)
            b.setIconSize(QSize(40, 24))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.pick_color(k))
            self.color_btns[key] = b
            row, col = divmod(i, 4)
            cell = QHBoxLayout()
            cell.addWidget(b)
            cell.addWidget(QLabel(label))
            cell.addStretch()
            cgrid.addLayout(cell, row, col)
        lay.addLayout(cgrid)

        # ------------------------------------------------ fond d'écran
        title("Fond d'écran", "Une image (PNG, JPG, WEBP), un GIF animé ou une vidéo (MP4, WebM, MOV, muette et en boucle) "
                             "derrière toute l'application.")
        wrow = QHBoxLayout()
        wrow.setSpacing(18)
        self.wall_preview = QLabel()
        self.wall_preview.setFixedSize(256, 144)
        self.wall_preview.setAlignment(Qt.AlignCenter)
        self.wall_preview.setObjectName("chip")
        wrow.addWidget(self.wall_preview)
        wcol = QVBoxLayout()
        wcol.setSpacing(8)
        btns = QHBoxLayout()
        choose = QPushButton("Choisir une image, un GIF ou une vidéo…")
        choose.setObjectName("accent")
        choose.setCursor(Qt.PointingHandCursor)
        choose.clicked.connect(self.choose_wallpaper)
        remove = QPushButton("Retirer")
        remove.setObjectName("ghost")
        remove.setCursor(Qt.PointingHandCursor)
        remove.clicked.connect(self.remove_wallpaper)
        btns.addWidget(choose)
        btns.addWidget(remove)
        btns.addStretch()
        wcol.addLayout(btns)
        self.dim = self._slider(wcol, "Assombrissement du fond", 0, 95, "wallpaper_dim", "%")
        self.blur = self._slider(wcol, "Flou du fond", 0, 40, "wallpaper_blur", " px", live=False)
        wcol.addStretch()
        wrow.addLayout(wcol, 1)
        lay.addLayout(wrow)

        # ------------------------------------------------ apparence
        title("Apparence")
        app = QVBoxLayout()
        app.setSpacing(8)
        self.opacity = self._slider(app, "Opacité des panneaux", 0, 100, "panel_opacity", "%")
        self.radius = self._slider(app, "Coins arrondis", 0, 28, "radius", " px")
        frow = QHBoxLayout()
        frow.addWidget(QLabel("Police"))
        self.font_box = QFontComboBox()
        self.font_box.setMinimumWidth(240)
        self.font_box.currentFontChanged.connect(lambda f: self._set("font_family", f.family()))
        frow.addWidget(self.font_box)
        frow.addSpacing(20)
        frow.addWidget(QLabel("Taille"))
        self.font_size = QSpinBox()
        self.font_size.setRange(8, 16)
        self.font_size.setSuffix(" pt")
        self.font_size.valueChanged.connect(lambda v: self._set("font_size", v))
        frow.addWidget(self.font_size)
        frow.addStretch()
        app.addLayout(frow)
        self.glow = QCheckBox("Dégradé de couleur d'accent en haut de l'écran (sans fond d'écran)")
        self.glow.toggled.connect(lambda v: self._set("accent_glow", v))
        app.addWidget(self.glow)
        self.shadow = QCheckBox("Ombre douce autour de la fenêtre (style macOS)")
        self.shadow.toggled.connect(lambda v: self._set("window_shadow", v))
        app.addWidget(self.shadow)
        # effets visuels (fx.py)
        self.fx_grid = QCheckBox("Quadrillage en fond, qui s'allume autour de la souris")
        self.fx_grid.toggled.connect(lambda v: self._set("fx_grid", v))
        app.addWidget(self.fx_grid)
        self.fx_hover = QCheckBox("Lueurs au survol : cartes, lignes des listes, boutons lecture, onde au clic")
        self.fx_hover.toggled.connect(lambda v: self._set("fx_hover", v))
        app.addWidget(self.fx_hover)
        self.fx_motion = QCheckBox("Animations : cartes en cascade, pochettes qui zooment, repère du menu, "
                                   "défilement doux")
        self.fx_motion.toggled.connect(lambda v: self._set("fx_motion", v))
        self.fx_motion.setMinimumWidth(0)
        app.addWidget(self.fx_motion)
        lay.addLayout(app)

        # ------------------------------------------------ icône de l'application
        title("Icône de l'application", "Choisis n'importe quelle image (PNG, JPG, WEBP, ICO…) : elle devient "
              "l'icône de la fenêtre, de la barre des tâches et du logo. Aucune compilation nécessaire.")
        irow = QHBoxLayout()
        irow.setSpacing(18)
        self.icon_preview = QLabel()
        self.icon_preview.setFixedSize(96, 96)
        irow.addWidget(self.icon_preview)
        icol = QVBoxLayout()
        icol.setSpacing(8)
        ib = QHBoxLayout()
        pick_icon = QPushButton("Choisir une image…")
        pick_icon.setObjectName("accent")
        pick_icon.setCursor(Qt.PointingHandCursor)
        pick_icon.clicked.connect(self.choose_icon)
        default_icon = QPushButton("Icône 4tafy par défaut")
        default_icon.setObjectName("ghost")
        default_icon.clicked.connect(self.reset_icon)
        ib.addWidget(pick_icon)
        ib.addWidget(default_icon)
        ib.addStretch()
        icol.addLayout(ib)
        self.icon_round = QCheckBox("Arrondir l'icône façon macOS")
        self.icon_round.toggled.connect(self._toggle_icon_round)
        icol.addWidget(self.icon_round)
        sc = QHBoxLayout()
        self.shortcut_btn = QPushButton("Créer un raccourci sur le Bureau avec cette icône")
        self.shortcut_btn.setObjectName("ghost")
        self.shortcut_btn.clicked.connect(self.create_shortcut)
        self.shortcut_btn.setVisible(sys.platform == "win32")
        sc.addWidget(self.shortcut_btn)
        sc.addStretch()
        icol.addLayout(sc)
        icol.addStretch()
        irow.addLayout(icol, 1)
        lay.addLayout(irow)

        # ------------------------------------------------ partage
        title("Partager mon thème", "Exporte ton look actuel (couleurs, forme, police et fond d'écran) en fichier "
              ".json pour le partager.")
        srow = QHBoxLayout()
        for text, fn in (("Exporter mon thème…", self.export_theme), ("Réinitialiser l'apparence", self.reset)):
            b = QPushButton(text)
            b.setObjectName("ghost")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(fn)
            srow.addWidget(b)
        srow.addStretch()
        lay.addLayout(srow)
        lay.addStretch()

        # ================================================ page « Paramètres » : une carte par sujet, chaque réglage
        # sur une ligne (nom + explication courte à gauche, contrôle à droite), comme les Réglages de macOS.
        pcol = QWidget()
        lay = QVBoxLayout(pcol)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        pwrap = QHBoxLayout()
        pwrap.addStretch(1)
        pwrap.addWidget(pcol, 40)
        pwrap.addStretch(1)
        pcol.setMaximumWidth(900)
        params_lay.addLayout(pwrap)
        params_lay.addStretch()
        h1 = QLabel("Paramètres")
        h1.setObjectName("h1")
        lay.addWidget(h1)
        sub = QLabel("Le look de 4tafy (thèmes, couleurs, police) est dans « Personnaliser ».")
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        lay.addWidget(sub)
        lay.addSpacing(4)
        colors = lambda: self.s.colors

        def card(name, icon_name):
            box = QFrame()
            box.setObjectName("setcard")
            v = QVBoxLayout(box)
            v.setContentsMargins(18, 14, 18, 8)
            v.setSpacing(0)
            head = QHBoxLayout()
            head.setSpacing(10)
            ic = QLabel()
            ic.setPixmap(gfx.icon(icon_name, self.s.colors["accent"], 40).pixmap(20, 20))
            ic.setFixedSize(22, 22)
            head.addWidget(ic)
            t = QLabel(name)
            t.setObjectName("cardtitle")
            head.addWidget(t, 1)
            v.addLayout(head)
            v.addSpacing(6)
            lay.addWidget(box)
            box._rows = 0
            return v

        def row(v, name, desc=None, *controls, tip=None):
            """Une ligne de réglage : séparateur, nom (+ explication) à gauche, contrôles à droite."""
            if getattr(v.parentWidget(), "_rows", 0):
                v.addWidget(hline())
            v.parentWidget()._rows = getattr(v.parentWidget(), "_rows", 0) + 1
            h = QHBoxLayout()
            h.setContentsMargins(0, 10, 0, 10)
            h.setSpacing(12)
            left = QVBoxLayout()
            left.setSpacing(2)
            lb = QLabel(name)
            lb.setObjectName("rowtitle")
            lb.setWordWrap(True)
            left.addWidget(lb)
            d = None
            if desc is not None:
                d = QLabel(desc)
                d.setObjectName("small")
                d.setWordWrap(True)
                left.addWidget(d)
            h.addLayout(left, 1)
            for c in controls:
                h.addWidget(c, 0, Qt.AlignVCenter)
            if tip:
                lb.setToolTip(tip)
                if d is not None:
                    d.setToolTip(tip)
            v.addLayout(h)
            return d

        def ghost(text, fn, accent=False):
            b = QPushButton(text)
            b.setObjectName("accent" if accent else "ghost")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(fn)
            return b

        # ------------------------------------------------ général
        c = card("Général", "gear")
        self.lang_box = QComboBox()
        from .i18n import LANGUAGES
        for code, name in LANGUAGES:
            self.lang_box.addItem(name, code)
        self.lang_box.activated.connect(lambda _i: self._set_language(self.lang_box.currentData()))
        self.lang_restart = ghost("Redémarrer maintenant",
                                  lambda: __import__("fourtafy.updater", fromlist=["restart"]).restart(self.m), True)
        self.lang_restart.hide()
        row(c, "Langue", "Redémarre 4tafy pour l'appliquer.", self.lang_restart, self.lang_box)
        self.resume = Switch(colors)
        self.resume.toggled.connect(lambda v: self._set("resume", v, restyle=False))
        row(c, "Reprendre où je m'étais arrêté", "Au lancement : même son, même moment, même file d'attente.",
            self.resume)
        self.tray = Switch(colors)
        self.tray.toggled.connect(lambda v: (self._set("close_to_tray", v, restyle=False), self.m.update_tray()))
        row(c, "Garder la musique quand je ferme 4tafy",
            "La fenêtre se ferme mais la musique continue. 4tafy reste près de l'horloge : clic pour revenir, "
            "clic droit pour quitter.", self.tray)
        self.cover_col = Switch(colors)
        self.cover_col.toggled.connect(lambda v: (self._set("cover_colors", v, restyle=False),
                                                  self.m.apply_cover_tint(animate=True)))
        row(c, "Couleurs de la pochette", "La barre du bas et le mini-lecteur prennent la couleur du son en cours.",
            self.cover_col)
        self.music_bg = Switch(colors)
        self.music_bg.toggled.connect(lambda v: (self._set("music_background", v, restyle=False),
                                                 hasattr(self.m, "pulse") and self.m.pulse.update_state()))
        row(c, "Fond qui bouge avec la musique", "Des lueurs douces, à la couleur de la pochette, respirent au rythme "
            "du son en cours.", self.music_bg)
        self.ambient = Switch(colors)
        self.ambient.toggled.connect(lambda v: (self._set("ambient", v, restyle=False),
                                                hasattr(self.m, "ambient") and self.m.ambient.restart()))
        self.ambient_try = ghost("Essayer", lambda: self.m.ambient.open() if self.m.player.current
                                 else self.m.toast("Lance d'abord un son."))
        row(c, "Mode ambiance", "Deux minutes sans rien toucher : il reste la pochette, les paroles et l'heure. "
            "Bouge la souris pour revenir. Raccourci : Ctrl+Maj+A.", self.ambient_try, self.ambient)
        self.mini_min = Switch(colors)
        self.mini_min.toggled.connect(lambda v: self._set("mini_on_minimize", v, restyle=False))
        row(c, "Mini-lecteur quand je réduis 4tafy", "Réduire la fenêtre ouvre le mini-lecteur ; il se cache "
            "quand tu reviens dans 4tafy.", self.mini_min)
        self.discord_sw = Switch(colors)
        self.discord_sw.toggled.connect(lambda v: (self._set("discord_presence", v, restyle=False),
                                                   hasattr(self.m, "discord") and self.m.discord.apply()))
        row(c, "Activité Discord", "Ton profil Discord affiche « Écoute 4tafy » avec le son en cours et un bouton "
            "pour que tes amis téléchargent 4tafy. Il faut l'application Discord de bureau.", self.discord_sw)

        # ------------------------------------------------ lecture / découvertes
        c = card("Animations et raccourcis", "sparkle")
        self.anims = {}

        def anim(key, name, desc):
            sw = self.anims[key] = Switch(colors)
            sw.toggled.connect(lambda v: (self._set(key, v, restyle=False), self._anims_changed()))
            row(c, name, desc, sw)
        anim("anim_vinyl", "Vinyle", "Sur l'accueil, le disque sort de la pochette et tourne pendant la lecture.")
        anim("anim_wave", "Onde liquide", "La barre de lecture ondule pendant qu'un son joue, et s'aplatit en pause.")
        anim("anim_tilt", "Cartes en relief", "Les pochettes s'inclinent sous la souris, avec un reflet.")
        anim("anim_fan", "Playlists en éventail", "Au survol d'une playlist, ses pochettes se déplient. Un clic sur "
             "l'une d'elles la lance.")
        anim("queue_carousel", "File d'attente en carrousel", "Les pochettes de la file en perspective, au-dessus de "
             "la liste.")
        anim("spotlight", "Recherche au centre", "Ctrl+K ouvre un champ au milieu de la fenêtre : titres, artistes, "
             "paroles et playlists.")
        anim("pill", "Pastille en haut de l'écran", "Quand 4tafy est réduit ou fermé près de l'horloge : le son en "
             "cours et ses boutons. Elle s'efface devant un jeu en plein écran.")
        c = card("Lecture", "play")
        self.disc = Switch(colors)
        self.disc.toggled.connect(lambda v: (self._set("discover", v, restyle=False), self._loading or self.m.discover.refresh()))
        row(c, "Découvertes", "Quand une playlist se termine, 4tafy continue avec des sons similaires que tu n'as pas.",
            self.disc)
        self.disc_single = Switch(colors)
        self.disc_single.toggled.connect(lambda v: self._set("discover_single", v, restyle=False))
        row(c, "Aussi après un son lancé tout seul", None, self.disc_single)
        self.disc_card = Switch(colors)
        self.disc_card.toggled.connect(lambda v: (self._set("discover_card", v, restyle=False), self._loading or self.m.discover.refresh()))
        row(c, "Carte « + Ajouter » pendant une découverte", None, self.disc_card)

        # ------------------------------------------------ sortie du son
        c = card("Sortie du son", "volume")
        self.out_box = QComboBox()
        self.out_box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.out_box.setMinimumContentsLength(18)
        self.out_box.activated.connect(self._pick_output)
        test = ghost("Tester", self._test_output)
        self.out_info = row(c, "Appareil", "", self.out_box, test,
                            tip="Casque, enceintes, écran HDMI, câble virtuel… Le lecteur, le Studio et les effets "
                                "en direct utilisent tous cette sortie.")
        self.pause_unplug = Switch(colors)
        self.pause_unplug.toggled.connect(lambda v: self._set("pause_unplug", v, restyle=False))
        row(c, "Pause si la sortie est débranchée", "Casque, Bluetooth…", self.pause_unplug)
        from . import audio_out
        audio_out.notifier.changed.connect(self._fill_outputs)
        self._devs = QMediaDevices(self)
        self._devs.audioOutputsChanged.connect(self._fill_outputs)

        # ------------------------------------------------ qualité audio
        c = card("Qualité audio", "eq")
        self.hq = Switch(colors)
        self.hq.toggled.connect(self._set_hq)
        row(c, "Sortie haute qualité 4tafy", "48 kHz, 32 bits flottants, pas de saturation, fondus sans clic.",
            self.hq, tip="Les crêtes qui dépassent le maximum (presque tous les sons décodés en ont) sont adoucies "
                         "au lieu de saturer. Le volume agit avant tout traitement : aux volumes normaux, rien n'est "
                         "touché.")
        self.created_box = QComboBox()
        self.created_box.addItem("FLAC sans perte", "flac")
        self.created_box.addItem("MP3 256 kbps", "mp3")
        self.created_box.activated.connect(lambda _i: self._set_created(self.created_box.currentData()))
        row(c, "Format des sons créés", "Studio, effets, fusions. FLAC = qualité CD, environ 3 fois plus lourd.",
            self.created_box,
            tip="Les sons téléchargés sont gardés tels quels, dans la meilleure qualité proposée par le site "
                "(aucun réencodage).")
        self.upgrade_btn = ghost("Améliorer", self._upgrade_library, True)
        self.quality_info = row(c, "Ma bibliothèque", "", self.upgrade_btn)

        # ------------------------------------------------ imports
        c = card("Imports", "download")
        self.clean = Switch(colors)
        self.clean.toggled.connect(lambda v: self._set("clean_titles", v, restyle=False))
        row(c, "Nettoyer les titres", "Retire « Official Video », « Lyrics », « Clip officiel »…", self.clean)
        self.parallel = QSpinBox()
        self.parallel.setRange(1, 8)
        self.parallel.setMinimumWidth(72)
        self.parallel.setValue(int(self.s.data.get("import_parallel", 4)))
        self.parallel.valueChanged.connect(lambda v: self._set("import_parallel", v, restyle=False))
        row(c, "Téléchargements en même temps", "Plus = plus rapide. Au-delà de 6, YouTube bloque plus souvent.",
            self.parallel)
        self.other_src = Switch(colors)
        self.other_src.toggled.connect(lambda v: self._set("other_sources", v, restyle=False))
        row(c, "Autres sources", "Si YouTube demande de ralentir, ou n'a rien de sûr, 4tafy cherche le titre sur SoundCloud.",
            self.other_src, tip="Seulement si le titre, l'artiste et la durée correspondent. Dans un gros import, un titre "
                                "sur trois est cherché là en premier.")
        from .ytguard import BROWSERS
        self.cookie_box = QComboBox()
        for key, label in BROWSERS:
            self.cookie_box.addItem(label, key)
        self.cookie_box.activated.connect(
            lambda _i: (self._set("yt_cookies_browser", self.cookie_box.currentData(), restyle=False),
                        self.m.toast("Cookies YouTube : " + self.cookie_box.currentText())))
        row(c, "Cookies YouTube", "Si YouTube demande « Sign in to confirm you're not a bot » : choisis le "
            "navigateur où tu es connecté.", self.cookie_box,
            tip="4tafy utilise alors ta session (comme quand tu regardes une vidéo). Rien n'est envoyé ailleurs "
                "qu'à YouTube. Firefox marche le mieux ; avec Chrome / Edge, ferme le navigateur pendant l'import.")
        self.update_btn = ghost("Mettre à jour yt-dlp", self.update_ytdlp)
        row(c, "Moteur de téléchargement", "YouTube et TikTok changent souvent : si un import échoue, mets-le à jour.",
            self.update_btn)

        # ------------------------------------------------ Spotify
        c = card("Spotify", "link")
        self.sp_id = QLineEdit(str(self.s.data.get("spotify_id", "")))
        self.sp_id.setPlaceholderText("Client ID")
        self.sp_secret = QLineEdit(str(self.s.data.get("spotify_secret", "")))
        self.sp_secret.setPlaceholderText("Client secret")
        self.sp_secret.setEchoMode(QLineEdit.Password)
        for w, key in ((self.sp_id, "spotify_id"), (self.sp_secret, "spotify_secret")):
            w.editingFinished.connect(lambda w=w, key=key: self._set(key, w.text().strip(), restyle=False))
            w.setMinimumWidth(150)
        sp_site = ghost("Créer une clé", lambda: QDesktopServices.openUrl(QUrl("https://developer.spotify.com/dashboard")))
        row(c, "Clé Spotify (gratuite)", "Sans elle, Spotify ne donne que les 100 premiers titres d'une playlist. "
            "Crée une app sur developer.spotify.com puis colle son Client ID et son Client secret. Ils restent sur "
            "ce PC.", sp_site)
        keys = QHBoxLayout()
        keys.setContentsMargins(0, 0, 0, 12)
        keys.setSpacing(8)
        keys.addWidget(self.sp_id, 1)
        keys.addWidget(self.sp_secret, 1)
        c.addLayout(keys)

        # ------------------------------------------------ mises à jour
        from .updater import REPO_URL, Updater, fmt_date, installed, last_backup
        self._fmt_date, self._installed, self._last_backup = fmt_date, installed, last_backup
        c = card("Mises à jour de 4tafy", "sparkle")
        self.upd_check = ghost("Vérifier", self._check_update)
        self.upd_apply = ghost("Mettre à jour et redémarrer", self._apply_update, True)
        self.upd_apply.hide()
        self.upd_status = row(c, "Version de 4tafy", "", self.upd_apply, self.upd_check,
                              tip=f"Dernière version depuis le dépôt GitHub ({REPO_URL}). Une mise à jour ajoute ou "
                                  "remplace des fichiers, elle n'en supprime jamais. Tes musiques, playlists et "
                                  "réglages ne sont pas touchés.")
        self.upd_status.setTextFormat(Qt.RichText)
        self.upd_auto = Switch(colors)
        self.upd_auto.toggled.connect(lambda v: self._set("check_updates", v, restyle=False))
        row(c, "Mise à jour automatique au lancement", "Jamais pendant que la musique joue : dans ce cas, à la "
            "fermeture de 4tafy.", self.upd_auto)
        self.upd_restore = ghost("Revenir en arrière", self._restore_update)
        row(c, "Version précédente", "Remet les fichiers d'avant la dernière mise à jour (ils sont sauvegardés).",
            self.upd_restore)
        self.updater = Updater(self)
        self.updater.checked.connect(self._on_checked)
        self.updater.applied.connect(self._on_applied)
        self._show_installed()

        # ------------------------------------------------ synchro
        c = card("Synchro", "repeat")
        self.sync_info = row(c, "Mes appareils", "", ghost("Synchroniser mes appareils", self._open_sync))

        # ------------------------------------------------ iPhone
        c = card("iPhone", "phone")
        row(c, "4tafy sur iPhone", "Le tuto pas à pas pour installer l'app. Pour copier une playlist : clic droit "
            "dessus, puis « Partager » ou « Envoyer vers mon iPhone ».", ghost("Voir le tuto", self._iphone_guide))

        # ------------------------------------------------ stockage / à propos
        c = card("Stockage", "folder")
        path = ElidedLabel(str(DATA_DIR), "small")   # un chemin ne se coupe pas : « … »
        path.setMinimumWidth(120)
        h = QHBoxLayout()
        h.setContentsMargins(0, 10, 0, 10)
        h.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(2)
        lb = QLabel("Musique, pochettes et réglages")
        lb.setObjectName("rowtitle")
        left.addWidget(lb)
        left.addWidget(path)
        h.addLayout(left, 1)
        h.addWidget(ghost("Ouvrir le dossier",
                          lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA_DIR)))), 0, Qt.AlignVCenter)
        c.addLayout(h)
        about = QLabel(f"{APP_NAME} v{VERSION} — lecteur de musique libre et open source (licence MIT). "
                       "Fait avec Python, PySide6, yt-dlp et mutagen. Modifie le code comme tu veux !")
        about.setObjectName("small")
        about.setWordWrap(True)
        lay.addWidget(about)
        self.load()

    # ---------------------------------------------------------------- sortie du son
    def _fill_outputs(self):
        from . import audio_out
        self.out_box.blockSignals(True)
        self.out_box.clear()
        default = QMediaDevices.defaultAudioOutput()
        self.out_box.addItem(f"Sortie par défaut de Windows ({default.description()})", "")
        for d in audio_out.outputs():
            self.out_box.addItem(d.description(), audio_out.device_id(d))
        want = self.s["audio_device"]
        i = self.out_box.findData(want)
        if want and i < 0:  # appareil choisi mais débranché
            self.out_box.addItem("(débranché) appareil choisi précédemment", want)
            i = self.out_box.count() - 1
        self.out_box.setCurrentIndex(max(0, i))
        self.out_box.blockSignals(False)
        cur = audio_out.output_device()
        fmt = cur.preferredFormat()
        self.out_info.setText(f"Joue actuellement sur : {cur.description()} — {fmt.sampleRate()} Hz, "
                              f"{fmt.channelCount()} canaux")

    def _pick_output(self, _i):
        from . import audio_out
        dev = self.out_box.currentData() or ""
        self.s["audio_device"] = dev
        self.s.save()
        audio_out.set_wanted(dev)
        self.m.toast(f"Sortie du son : {audio_out.output_device().description()}")

    def _test_output(self):
        """Petit « ding » sur la sortie choisie."""
        import numpy as np
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QTimer
        from PySide6.QtMultimedia import QAudioFormat, QAudioSink
        from . import audio_out
        sr = 44100
        t = np.arange(int(sr * 0.9)) / sr
        env = np.exp(-t * 5) * np.minimum(1, t * 200)
        tone = (np.sin(2 * np.pi * 880 * t) * 0.6 + np.sin(2 * np.pi * 1320 * t) * 0.25) * env * 0.5
        data = (np.stack([tone, tone], 1) * 32767).astype("<i2").tobytes()
        fmt = QAudioFormat()
        fmt.setSampleRate(sr)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Int16)
        self._test_buf = QBuffer(self)
        self._test_buf.setData(QByteArray(data))
        self._test_buf.open(QIODevice.ReadOnly)
        self._test_sink = QAudioSink(audio_out.output_device(), fmt, self)
        self._test_sink.setVolume(max(0.2, self.m.player.effective_volume()))
        self._test_sink.start(self._test_buf)
        QTimer.singleShot(1500, self._test_sink.stop)

    # ---------------------------------------------------------------- mises à jour
    def _show_installed(self):
        from .updater import local_label
        st = self._installed()
        self.upd_restore.setEnabled(self._last_backup() is not None)
        extra = f" (« {st['label']} » du {self._fmt_date(st['date'])})" if st.get("label") else ""
        self.upd_status.setText(f"Version installée : <b>{local_label()}</b>{extra}")

    def _open_sync(self):
        from .sync import SyncDialog
        SyncDialog(self.m).exec()

    def show_sync(self):
        from .i18n import tr
        self.sync_info.setText(tr("Mêmes playlists, titres likés et écoutes sur tes PC et ton iPhone.") + " "
                               + self.m.sync.summary() + ("" if self.m.sync.summary().endswith(".") else "."))

    def _iphone_guide(self):
        from .iphone_guide import IphoneGuideDialog
        IphoneGuideDialog(self.m).exec()

    def _check_update(self):
        self.upd_check.setEnabled(False)
        self.upd_apply.hide()
        self.upd_status.setText("Vérification…")
        self.updater.check()

    def _on_checked(self, r):
        self.upd_check.setEnabled(True)
        if r.get("error"):
            self.upd_status.setText(f"Impossible de vérifier : {r['error']}")
            return
        c = r["commit"]
        when = self._fmt_date(c["date"])
        from .updater import vstr
        remote = vstr(c["version"]) if c.get("version") else c["label"]
        if r["up_to_date"]:
            if r.get("ahead"):
                self.upd_status.setText(f"Ta version (<b>{r['local']}</b>) est plus récente que la dernière release "
                                        f"GitHub ({remote}) : rien à installer.")
            else:
                self.upd_status.setText(f"4tafy est à jour : <b>{remote}</b> (« {c['label']} » du {when}).")
            return
        n = len(r["new"]) + len(r["changed"])
        if r.get("frozen"):
            self.upd_status.setText(f"Nouvelle version <b>{remote}</b> disponible (tu as : {r['local']}) — "
                                    f"« {c['label']} » du {when}.")
            self.upd_apply.setText(f"Installer {remote}" if c.get("installer") else "Voir sur GitHub")
        elif r.get("devcopy"):
            self.upd_status.setText(
                f"Dernière release : <b>{remote}</b> du {when}. Ta copie a été modifiée APRÈS cette release "
                f"({len(r['devcopy'])} fichier(s)) : c'est sûrement ta version de travail, plus récente. "
                "Installer la release remplacerait ces modifications (une sauvegarde est faite).")
            self.upd_apply.setText("Installer quand même")
        else:
            self.upd_status.setText(f"Nouvelle version <b>{remote}</b> disponible (tu as : {r['local']}) — "
                                    f"« {c['label']} » du {when}.<br>{n} fichier(s) à mettre à jour.")
            self.upd_apply.setText(f"Installer {remote} et redémarrer")
        self.upd_apply.show()

    def _apply_update(self):
        """Clic sur « Installer » : on le fait directement, sans « voulez-vous vraiment ». Les fichiers remplacés
        sont sauvegardés avant (bouton « Revenir en arrière ») et rien n'est supprimé."""
        r = self.updater.result or {}
        if r.get("frozen") and not r["commit"].get("installer"):  # release sans installateur : page GitHub
            from .updater import REPO_URL
            return QDesktopServices.openUrl(QUrl(f"{REPO_URL}/releases/latest"))
        self.upd_apply.setEnabled(False)
        self.upd_check.setEnabled(False)
        self.upd_status.setText("Téléchargement de la nouvelle version…" if r.get("frozen") else
                                "Mise à jour en cours… (installation des composants si besoin)")
        self.updater.update()

    def _on_applied(self, res):
        self.upd_apply.setEnabled(True)
        self.upd_check.setEnabled(True)
        self.upd_status.setText(res["msg"])
        if res["ok"]:
            from .updater import restart
            if res.get("frozen") and sys.platform != "win32":
                self.upd_status.setText("Entre ton mot de passe Linux pour installer la mise à jour.")
            else:
                self.m.toast("Mise à jour installée : redémarrage…")
            restart(self.m, failed=lambda: self.upd_status.setText("Mise à jour pas encore installée."))

    def _restore_update(self):
        from .updater import restart, restore
        bak = self._last_backup()
        if not bak:
            return
        try:
            restore(bak)
        except Exception as e:
            return self.m.toast(f"Impossible de revenir en arrière : {e}")
        restart(self.m)

    # ---------------------------------------------------------------- helpers
    def _slider(self, layout, label, lo, hi, key, suffix, live=True):
        row = QHBoxLayout()
        lb = QLabel(label)
        lb.setMinimumWidth(200)
        sl = QSlider(Qt.Horizontal)
        sl.setRange(lo, hi)
        sl.setMaximumWidth(380)
        val = QLabel()
        val.setObjectName("sub")
        val.setMinimumWidth(50)
        sl.valueChanged.connect(lambda v: val.setText(f"{v}{suffix}"))
        if live:
            sl.valueChanged.connect(lambda v: self._set(key, v))
        else:  # le flou est coûteux : on l'applique au relâchement
            sl.sliderReleased.connect(lambda: self._set(key, sl.value()))
            sl.valueChanged.connect(lambda v: None if sl.isSliderDown() else self._set(key, v))
        row.addWidget(lb)
        row.addWidget(sl, 1)
        row.addWidget(val)
        row.addStretch()
        layout.addLayout(row)
        sl._val = val
        sl._suffix = suffix
        return sl

    def _set_language(self, code):
        from . import i18n
        self._set("language", code, restyle=False)
        self.lang_restart.setVisible(code != i18n.LANG)   # la langue change au redémarrage

    def _set_created(self, fmt):
        from . import studio_dsp
        self._set("created_format", fmt, restyle=False)
        studio_dsp.CREATED_FORMAT = fmt
        self.m.toast("Sons créés : " + ("FLAC sans perte" if fmt == "flac" else "MP3 256 kbps"))

    def _set(self, key, value, restyle=True):
        if self._loading:
            return
        self.s[key] = value
        if restyle:
            self.m.schedule_theme()
        else:
            self.s.save()

    def _refresh_quality(self):
        from . import quality
        lib = self.m.lib
        c = quality.summary(lib)
        premium = bool(self.m.settings.data.get("yt_cookies_browser"))
        todo = quality.candidates(lib, premium)
        from .i18n import tr
        parts = []
        if c["opus"]:
            parts.append(tr(f"{c['opus']} en Opus (le meilleur format gratuit de YouTube)"))
        if c["aac"]:
            parts.append(tr(f"{c['aac']} en AAC"))
        if c["mp3"]:
            parts.append(tr(f"{c['mp3']} en MP3"))
        if c["lossless"]:
            parts.append(tr(f"{c['lossless']} sans perte (FLAC / WAV)"))
        text = tr("Ta bibliothèque :") + " " + ", ".join(parts) + "." if parts else tr("Ta bibliothèque est vide.")
        if todo:
            text += " " + tr(f"{len(todo)} sons téléchargés avant en AAC 128 kb/s peuvent passer en Opus (meilleur son, "
                             f"re-téléchargés depuis YouTube).")
            if premium:
                text += " " + tr("Avec ton compte YouTube connecté, 4tafy prend le 256 kb/s s'il est proposé.")
        self.quality_info.setText(text)
        self.upgrade_btn.setText(f"Améliorer ({len(todo)})" if todo else "Améliorer")
        self.upgrade_btn.setVisible(bool(todo))
        self._upgrade_ids = [t["id"] for t in todo]

    def _set_hq(self, on):
        self._set("hq_output", bool(on), restyle=False)
        if not self._loading:
            from . import live_tap
            live_tap.route(self.m.player)

    def _upgrade_library(self):
        ids = getattr(self, "_upgrade_ids", [])
        if not ids:
            return
        self.m.worker.add_upgrades(ids)
        self.upgrade_btn.setEnabled(False)
        self.upgrade_btn.setText("En cours…")
        self.m.toast(f"{len(ids)} sons re-téléchargés en meilleure qualité, en arrière-plan")

    def load(self):
        """Synchronise les contrôles avec les réglages."""
        self._loading = True
        if hasattr(self.m, "sync"):
            self.show_sync()
        s = self.s
        every = {**self.my_btns, **self.preset_btns}
        for name, b in every.items():
            b.setChecked(name == s["preset"])
        if s["preset"] not in every:
            self.preset_group.setExclusive(False)
            for b in every.values():
                b.setChecked(False)
            self.preset_group.setExclusive(True)
        for k, b in self.color_btns.items():
            b.setIcon(color_icon(s.colors[k]))
            b.setToolTip(s.colors[k])
        for sl, key in ((self.dim, "wallpaper_dim"), (self.blur, "wallpaper_blur"),
                        (self.opacity, "panel_opacity"), (self.radius, "radius")):
            sl.setValue(s[key])
            sl._val.setText(f"{s[key]}{sl._suffix}")
        self.font_box.setCurrentFont(QFont(s["font_family"]))
        self.font_size.setValue(s["font_size"])
        self.glow.setChecked(s["accent_glow"])
        self.icon_round.setChecked(s["icon_round"])
        self._update_icon_preview()
        self.shadow.setChecked(s["window_shadow"])
        self.fx_grid.setChecked(s["fx_grid"])
        self.fx_hover.setChecked(s["fx_hover"])
        self.fx_motion.setChecked(s["fx_motion"])
        self.clean.setChecked(s["clean_titles"])
        self.other_src.setChecked(s["other_sources"])
        self.created_box.setCurrentIndex(max(0, self.created_box.findData(s["created_format"])))
        self.lang_box.setCurrentIndex(max(0, self.lang_box.findData(s["language"])))
        self.disc.setChecked(s["discover"])
        self.pause_unplug.setChecked(s["pause_unplug"])
        self.cookie_box.setCurrentIndex(max(0, self.cookie_box.findData(s["yt_cookies_browser"])))
        self.upd_auto.setChecked(s["check_updates"])
        self._fill_outputs()
        self.disc_single.setChecked(s["discover_single"])
        self.disc_card.setChecked(s["discover_card"])
        self.resume.setChecked(s["resume"])
        self.tray.setChecked(s["close_to_tray"])
        self.cover_col.setChecked(s["cover_colors"])
        self.discord_sw.setChecked(s["discord_presence"])
        self.mini_min.setChecked(s["mini_on_minimize"])
        self.music_bg.setChecked(s["music_background"])
        self.ambient.setChecked(s["ambient"])
        for key, sw in self.anims.items():
            sw.setChecked(s[key])
        self.hq.setChecked(s["hq_output"])
        self._refresh_quality()
        self._update_wall_preview()
        self._loading = False

    def _anims_changed(self):
        """Un interrupteur d'« Animations » a bougé : appliqué tout de suite."""
        m = self.m
        if self._loading or not hasattr(m, "pill"):
            return
        from . import fx
        fx.configure(self.s)
        m.home.stage.restyle()
        for w in (m.seek, m.mini.seek):
            w.sync_flow()
            w.update()
        m.pill.sync()

    def _update_wall_preview(self):
        path = self.s["wallpaper"]
        if path and path.lower().endswith(VIDEO_WALL_EXT):
            pm = self.m.bg.current_frame() or QPixmap()
            if pm.isNull():                    # première image pas encore lue : on réessaie dans un instant
                from PySide6.QtCore import QTimer
                self.wall_preview.setPixmap(QPixmap())
                from .i18n import tr
                self.wall_preview.setText(tr("Vidéo") + " : " + Path(path).name)
                if getattr(self, "_wall_retry", 0) < 10:
                    self._wall_retry = getattr(self, "_wall_retry", 0) + 1
                    QTimer.singleShot(400, self._update_wall_preview)
                return
            self._wall_retry = 0
        else:
            pm = QPixmap(path) if path else QPixmap()
        if pm.isNull():
            self.wall_preview.setPixmap(QPixmap())
            self.wall_preview.setText("Aucun fond d'écran")
        else:
            self.wall_preview.setPixmap(pm.scaled(256, 144, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                                        .copy(0, 0, 256, 144))

    # ---------------------------------------------------------------- actions
    def apply_preset(self, name):
        theme_pack.leave_theme(self.s)   # thème intégré = couleurs seules : on enlève la forme d'un thème de pack
        self.s["preset"] = name
        self.s.colors.update(PRESETS[name])
        self.load()
        self.m.schedule_theme()

    def apply_glass(self):
        from . import glass
        theme_pack.apply_theme(self.s, glass.theme_data(), None)
        self.load()
        self.m.schedule_theme()
        self.m.toast(f"Thème « {glass.NAME} » appliqué")

    # ---------------------------------------------------------------- mes thèmes (packs)
    def _refresh_my_themes(self):
        clear_layout(self.my_grid)
        for b in self.my_btns.values():
            self.preset_group.removeButton(b)
        self.my_btns = {}
        themes = theme_pack.installed_themes()
        for i, (path, data) in enumerate(themes):
            b = QPushButton(f"  {data['name']}".replace("&", "&&"))
            b.setObjectName("preset")
            b.setCheckable(True)
            b.setIcon(theme_pack.preview_icon(data, path.parent))
            b.setIconSize(QSize(54, 37))
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(60)
            b.setToolTip(data.get("description", "") + (f"\nPack : {path.parent.name}" if path.parent.name else ""))
            b.clicked.connect(lambda _=False, p=path: self.apply_my_theme(p))
            self.preset_group.addButton(b)
            self.my_btns[data["name"]] = b
            self.my_grid.addWidget(b, i // 3, i % 3)
        self.my_empty.setVisible(not themes)
        self.my_box.setVisible(bool(themes))

    def apply_my_theme(self, path):
        data = theme_pack.read_theme(path)
        if not data:
            return self.m.toast("Ce thème n'est plus lisible.")
        theme_pack.apply_theme(self.s, data, path.parent)
        self.load()
        self.m.schedule_theme()
        self.m.toast(f"Thème « {data['name']} » appliqué")

    def load_pack(self):
        start = Path.home() / "Downloads" if (Path.home() / "Downloads").exists() else Path.home()
        folder = QFileDialog.getExistingDirectory(self, "Choisir le dossier du pack de thèmes", str(start))
        if not folder:
            return
        done = theme_pack.install_pack(folder)
        if not done:
            return QMessageBox.warning(self, "4tafy", "Aucun thème 4tafy (.json) dans ce dossier.")
        self._refresh_my_themes()
        self.load()
        self.m.toast(f"{len(done)} thème(s) ajouté(s) à « Mes thèmes »")

    def pick_color(self, key):
        c = QColorDialog.getColor(QColor(self.s.colors[key]), self, f"Couleur : {COLOR_LABELS[key]}")
        if c.isValid():
            self.s.colors[key] = c.name()
            self.s["preset"] = "Personnalisé"
            self.load()
            self.m.schedule_theme()

    def choose_wallpaper(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choisir un fond d'écran", str(Path.home() / "Pictures"),
                                              WALLPAPER_FILTER)
        if not path:
            return
        WALLPAPER_DIR.mkdir(parents=True, exist_ok=True)
        dest = WALLPAPER_DIR / f"{int(time.time())}_{Path(path).name}"
        try:
            shutil.copy2(path, dest)
        except OSError:
            dest = Path(path)
        self.s["wallpaper"] = str(dest)
        self._update_wall_preview()
        self.m.schedule_theme()

    def remove_wallpaper(self):
        self.s["wallpaper"] = ""
        self._update_wall_preview()
        self.m.schedule_theme()

    def export_theme(self):
        THEMES_DIR.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Exporter le thème", str(THEMES_DIR / "mon_theme.4tafy.json"),
                                              "Thème 4tafy (*.json)")
        if not path:
            return
        theme_pack.export_theme(self.s, path)
        self.m.toast("Thème exporté !")

    def discover_themes(self):
        from .online_share import themes_url
        QDesktopServices.openUrl(QUrl(themes_url()))

    def import_theme(self):
        start = Path.home() / "Downloads"
        path, _ = QFileDialog.getOpenFileName(self, "Importer un thème ou un pack",
                                              str(start if start.exists() else Path.home()),
                                              "Thème ou pack 4tafy (*.json *.zip)")
        if not path:
            return
        if path.lower().endswith(".zip"):
            try:
                done = theme_pack.install_zip(path)
            except ValueError as e:
                return QMessageBox.warning(self, "4tafy", f"Pack invalide : {e}")
            self._refresh_my_themes()
            self.load()
            return self.m.toast(f"{len(done)} thème(s) ajouté(s) à « Mes thèmes »")
        try:
            dest = theme_pack.install_theme_file(path)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "4tafy", f"Thème invalide : {e}")
            return
        self._refresh_my_themes()
        self.apply_my_theme(dest)

    def update_ytdlp(self):
        self.update_btn.setEnabled(False)
        self.update_btn.setText("Mise à jour…")
        from .frozen import FROZEN, download_ytdlp_background
        if FROZEN:  # version .exe : pas de pip, on télécharge l'archive officielle de yt-dlp
            return download_ytdlp_background(lambda ok, msg: self.ytdlp_done.emit(ok, msg))
        proc = QProcess(self)
        proc.finished.connect(lambda code, _st: self._update_done(proc, code))
        proc.start(sys.executable, ["-m", "pip", "install", "-U", "yt-dlp"])

    def _update_done(self, proc, code, msg=None):
        self.update_btn.setEnabled(True)
        self.update_btn.setText("Mettre à jour yt-dlp")
        if msg:
            self.m.toast(msg)
        elif code == 0:
            self.m.toast("yt-dlp est à jour ! Redémarre 4tafy pour l'utiliser.")
        else:
            err = bytes(proc.readAllStandardError()).decode(errors="replace")[-200:]
            self.m.toast(f"Échec de la mise à jour : {err}")

    # ---------------------------------------------------------------- icône
    def _update_icon_preview(self):
        self.icon_preview.setPixmap(self.m.current_icon().pixmap(QSize(96, 96), self.devicePixelRatioF()))

    def choose_icon(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choisir l'icône de 4tafy", str(Path.home() / "Pictures"),
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.ico *.svg)")
        if not path:
            return
        from .config import ICON_DIR
        ICON_DIR.mkdir(parents=True, exist_ok=True)
        for old in ICON_DIR.glob("custom_*"):  # on ne garde que la dernière icône choisie
            try:
                old.unlink()
            except OSError:
                pass
        dest = ICON_DIR / f"custom_{int(time.time())}{Path(path).suffix.lower()}"
        try:
            shutil.copy2(path, dest)
        except OSError:
            dest = Path(path)
        from . import graphics as gfx
        if gfx.custom_app_icon(str(dest)) is None:
            QMessageBox.warning(self, "4tafy", "Cette image ne peut pas être lue.")
            return
        self.s["custom_icon"] = str(dest)
        self._apply_icon()
        self.m.toast("Nouvelle icône appliquée !")

    def reset_icon(self):
        self.s["custom_icon"] = ""
        self._apply_icon()

    def _toggle_icon_round(self, on):
        if self._loading:
            return
        self.s["icon_round"] = on
        self._apply_icon()

    def _apply_icon(self):
        self.s.save()
        self.m.apply_theme()
        self._update_icon_preview()

    def create_shortcut(self):
        """Raccourci « 4tafy » sur le Bureau, qui lance l'appli sans console, avec l'icône choisie."""
        from .config import ICON_ICO
        import subprocess
        self.m.current_icon()  # (ré)écrit le fichier .ico
        from .frozen import FROZEN
        exe = Path(sys.executable)
        if FROZEN:  # version .exe : le raccourci lance directement 4tafy.exe
            target, args, workdir = exe, "''", exe.parent
        else:
            pythonw = exe.with_name("pythonw.exe")
            target = pythonw if pythonw.exists() else exe
            script = Path(__file__).resolve().parents[1] / "main.py"
            args, workdir = None, script.parent
        import base64
        q = lambda v: str(v).replace("'", "''")  # échappement d'une chaîne PowerShell entre apostrophes
        ps = "\n".join([
            "$ErrorActionPreference = 'Stop'",
            "$d = [Environment]::GetFolderPath('Desktop')",
            "$s = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d '4tafy.lnk'))",
            f"$s.TargetPath = '{q(target)}'",
            f"$s.Arguments = {args}" if args else f"$s.Arguments = '\"' + '{q(script)}' + '\"'",
            f"$s.WorkingDirectory = '{q(workdir)}'",
            f"$s.IconLocation = '{q(ICON_ICO)},0'",
            "$s.Description = '4tafy - lecteur de musique'",
            "$s.Save()",
        ])
        # script encodé en base64 (UTF-16) : aucun souci de guillemets ni d'accents dans les chemins
        encoded = base64.b64encode(ps.encode("utf-16-le")).decode("ascii")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                "-EncodedCommand", encoded],
                               capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            ok = r.returncode == 0
        except Exception as e:
            ok, r = False, type("R", (), {"stderr": str(e)})
        if ok:
            self.m.toast("Raccourci « 4tafy » créé sur le Bureau !")
        else:
            QMessageBox.warning(self, "4tafy", "Impossible de créer le raccourci :\n" + (r.stderr or "")[-300:])

    def reset(self):
        self.s.reset_look()
        self.load()
        self.m.schedule_theme()
