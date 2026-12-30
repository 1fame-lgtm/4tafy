"""Chemins, constantes et réglages persistants de 4tafy."""
import copy
import json
import os
from pathlib import Path

APP_NAME = "4tafy"
VERSION = "1.42"   # affichage seulement : les mises à jour se basent sur les releases GitHub
# Application Discord « 4tafy » (discord.com/developers/applications) : identifiant public, pas un secret.
# Vide = pas d'activité Discord.
DISCORD_APP_ID = "1580663957780176938"

# Toutes les données vivent dans ~/4tafy (modifiable avec la variable FOURTAFY_HOME)
DATA_DIR = Path(os.environ.get("FOURTAFY_HOME", Path.home() / "4tafy"))
MUSIC_DIR = DATA_DIR / "music"
COVERS_DIR = DATA_DIR / "covers"
WALLPAPER_DIR = DATA_DIR / "wallpapers"
THEMES_DIR = DATA_DIR / "themes"
ICON_DIR = DATA_DIR / "icon"
ICON_ICO = ICON_DIR / "4tafy.ico"   # icône Windows utilisée par le raccourci du Bureau
LIBRARY_FILE = DATA_DIR / "library.json"
SETTINGS_FILE = DATA_DIR / "settings.json"

# Profil d'écoute en cours (voir profiles.py). Le profil « main » (celui d'avant les profils) garde ses fichiers à la
# racine de DATA_DIR ; les autres ont leur dossier DATA_DIR/profiles/<id>. La musique et les pochettes restent communes.
PROFILE_ID = "main"
PROFILE_DIR = DATA_DIR


def set_profile(pid):
    """Choisit le profil AVANT de créer la fenêtre : réglages, titres likés, playlists, écoutes et bilan suivent."""
    global PROFILE_ID, PROFILE_DIR, SETTINGS_FILE
    PROFILE_ID = pid or "main"
    PROFILE_DIR = DATA_DIR if PROFILE_ID == "main" else DATA_DIR / "profiles" / PROFILE_ID
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE = PROFILE_DIR / "settings.json"

AUDIO_EXTENSIONS = {
    ".mp3", ".flac", ".wav", ".ogg", ".oga", ".opus", ".m4a", ".aac",
    ".wma", ".webm", ".mp4", ".aiff", ".aif", ".alac",
}
IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)"
VIDEO_WALL_EXT = (".mp4", ".webm", ".mov", ".mkv", ".m4v")
WALLPAPER_FILTER = ("Images, GIF et vidéos (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.mp4 *.webm *.mov *.mkv *.m4v);;"
                    "Vidéos (*.mp4 *.webm *.mov *.mkv *.m4v);;Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)")


def ensure_dirs():
    for d in (DATA_DIR, MUSIC_DIR, COVERS_DIR, WALLPAPER_DIR, THEMES_DIR, ICON_DIR):
        d.mkdir(parents=True, exist_ok=True)


UI_VERSION = 2  # incrémenté quand le look par défaut change

DEFAULT_SETTINGS = {
    "online_shares": [],          # liens de partage en ligne créés (code, jeton pour les supprimer, expiration)
    "ui_version": UI_VERSION,
    "preset": "macOS Sombre",
    "colors": {
        "bg": "#1c1c1e",
        "panel": "#28282b",
        "card": "#2c2c2e",
        "hover": "#3a3a3c",
        "accent": "#fa2d48",
        "text": "#f5f5f7",
        "subtext": "#98989d",
        "border": "#3a3a3c",
    },
    "wallpaper": "",          # chemin d'une image (png/jpg/webp), d'un GIF animé ou d'une vidéo (mp4/webm/mov)
    "wallpaper_dim": 55,      # 0-100 : assombrissement du fond
    "wallpaper_blur": 0,      # 0-40 : flou du fond
    "panel_opacity": 92,      # 0-100 : opacité des panneaux
    "radius": 12,             # coins arrondis (px)
    "font_family": "Inter",
    "font_size": 10,
    "window_shadow": True,    # ombre portée autour de la fenêtre (style macOS)
    "custom_icon": "",        # image choisie comme icône de l'application ("" = icône 4tafy)
    "icon_round": True,       # arrondir l'icône perso façon macOS
    "plugins_disabled": [],   # identifiants des plugins désactivés
    "plugin_params": {},      # derniers réglages utilisés pour chaque plugin
    "accent_glow": True,      # dégradé coloré en haut des pages
    "fx_grid": True,          # quadrillage en fond + lumière qui suit la souris (fx.py)
    "fx_hover": True,         # lueur des cartes au survol, onde au clic, lueur des boutons lecture
    "fx_motion": True,        # animations : cartes qui apparaissent l'une après l'autre, pochettes qui zooment
    "style": {},              # forme du thème (boutons, contours, menu, titres…) : voir themes.STYLE_DEFAULTS
    "clean_titles": True,     # retire "(Official Video)" etc. des titres
    "import_workers": 3,      # (ancien réglage, remplacé par import_parallel)
    "import_parallel": 4,     # sons téléchargés en même temps (playlists, Spotify, Deezer)
    "spotify_id": "",         # clé Spotify de l'utilisateur (Client ID) : playlists de plus de 100 titres
    "iphone_banner_hidden": False,   # bannière « 4tafy sur iPhone » de l'Accueil masquée (croix)
    "spotify_secret": "",     # … et son Client secret (restent sur ce PC)
    "other_sources": True,    # YouTube demande de ralentir : chercher le titre sur SoundCloud (altsource.py)
    "yt_cookies_browser": "", # navigateur dont 4tafy utilise les cookies YouTube ("" = aucun)
    "convert_mp3": False,     # ré-encoder les sons téléchargés en MP3 (plus lent, inutile pour 4tafy)
    "created_format": "flac", # sons créés (Studio, 8D, plugins, fusions) : flac (sans perte) / mp3 (plus léger)
    "language": "fr",         # langue de l'interface : fr / en (voir i18n.py)
    "eq": {"on": False, "gains": [0.0] * 6, "preset": "Neutre"},   # égaliseur en direct (bouton du lecteur)
    "stage": {"on": False, "venue": "Salle de concert", "pos": [0.0, 0.3]},   # mode scène (bouton du lecteur)
    "news_seen": "",          # dernière version dont on a ouvert les Nouveautés (sinon : point sur le bouton)
    "audio_device": "",       # sortie du son ("" = sortie par défaut de Windows)
    "pause_unplug": True,     # pause quand la sortie utilisée est débranchée (casque…)
    "update_tried": {},       # dernière mise à jour tentée {tag, at} : jamais deux fois de suite toute seule
    "check_updates": True,    # chercher une mise à jour de 4tafy (GitHub) au démarrage
    "skip_update": "",        # version (commit) que l'utilisateur a choisi d'ignorer
    "discover": True,         # fin de playlist → sons similaires qu'on n'a pas encore (Découvertes)
    "discover_single": False, # … aussi après un son lancé tout seul
    "discover_card": True,    # carte « + Ajouter » pendant une découverte
    "resume": True,           # au lancement : reprendre le son, le moment et la file d'attente d'avant
    "resume_state": {},       # … ce qui a été mémorisé (file, son en cours, position, aléatoire, répétition)
    "speed": 1.0,             # vitesse de lecture (bouton « 1× » de la barre du bas)
    "speed_keep_pitch": True, # vitesse sans changer la tonalité
    "discord_presence": True,  # activité Discord automatique (« Écoute 4tafy » + bouton vers le GitHub)
    "library_grid": False,    # bibliothèque et playlists en grille de pochettes (au lieu de la liste)
    "library_view": "color",  # bibliothèque : mur de pochettes (color / plays / recent) ou list (voir wall.py)
    "ambient": True,          # deux minutes sans rien toucher : pochette, paroles et heure seulement (ambient.py)
    "cinema_style": "film",   # mode cinéma : dernier style choisi (cinema.py)
    # animations et vues que l'on peut couper une par une (Paramètres → Animations)
    "anim_vinyl": True,       # accueil : le disque sort de la pochette et tourne (stage_view.py)
    "anim_wave": True,        # barre de lecture : la partie écoutée ondule pendant la lecture (nowplaying.py)
    "anim_tilt": True,        # les cartes s'inclinent sous la souris (fx.CoverView)
    "anim_fan": True,         # survol d'une playlist : ses pochettes se déplient (fan.py)
    "queue_carousel": True,   # file d'attente : pochettes en perspective au-dessus de la liste (carousel.py)
    "spotlight": True,        # Ctrl+K : recherche au centre de l'écran (spotlight.py)
    "pill": True,             # 4tafy réduit : pastille du son en cours en haut de l'écran (pill.py)
    "side_collapsed": False,  # menu de gauche replié (icônes seules) — Ctrl+B
    "lyrics_size": 1,         # taille du texte des paroles : 0 petite, 1 moyenne, 2 grande
    "music_background": True, # le fond respire au rythme du son en cours
    "mini_on_minimize": False, # réduire 4tafy ouvre le mini-lecteur (et le cache au retour)
    "close_to_tray": True,    # fermer la fenêtre = 4tafy reste en arrière-plan (icône près de l'horloge)
    "tray_hint_shown": False, # bulle « 4tafy continue en arrière-plan » déjà montrée une fois
    "cover_colors": True,     # la barre du bas et le mini-lecteur prennent la couleur de la pochette
    "mini_pos": None,         # position du mini-lecteur sur l'écran
    "hq_output": True,        # sortie haute qualité : tous les sons passent par la chaîne 48 kHz flottante 4tafy
    "followed": [],           # artistes suivis : [{"name", "since"}] (voir follow.py)
    "releases_notified": [],  # sorties d'artistes suivis déjà annoncées (notification)
    "volume": 70,
    "shuffle": False,
    "repeat": 0,              # 0 = off, 1 = tout, 2 = un seul titre
}


class Settings:
    def __init__(self, path=None):
        self.path = Path(path or SETTINGS_FILE)          # SETTINGS_FILE lu à l'appel : il suit le profil
        self.data = copy.deepcopy(DEFAULT_SETTINGS)
        self.load()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                saved = json.load(f)
        except (OSError, ValueError):
            return
        if saved.get("ui_version", 1) < UI_VERSION:
            # nouveau look par défaut : on garde les réglages de lecture, pas l'ancien thème
            saved = {k: saved[k] for k in ("volume", "shuffle", "repeat", "clean_titles", "discover",
                                            "discover_single", "discover_card") if k in saved}
        colors = saved.pop("colors", {})
        self.data.update({k: v for k, v in saved.items() if k in DEFAULT_SETTINGS})
        self.data["colors"].update({k: v for k, v in colors.items() if k in DEFAULT_SETTINGS["colors"]})

    def save(self):
        ensure_dirs()
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    def reset_look(self):
        keep = {k: self.data[k] for k in ("online_shares", "volume", "shuffle", "repeat", "plugins_disabled", "plugin_params",
                                           "custom_icon", "icon_round", "news_seen", "language",
                                           "created_format", "eq", "stage", "resume",
                                           "resume_state", "followed", "releases_notified", "hq_output",
                                           "close_to_tray", "tray_hint_shown", "mini_pos", "discord_presence",
                                           "mini_on_minimize", "speed", "speed_keep_pitch", "ambient", "cinema_style", "library_view",
                                           "anim_vinyl", "anim_wave", "anim_tilt", "anim_fan", "queue_carousel",
                                           "spotlight", "pill")}
        self.data = copy.deepcopy(DEFAULT_SETTINGS)
        self.data.update(keep)

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    @property
    def colors(self):
        return self.data["colors"]
