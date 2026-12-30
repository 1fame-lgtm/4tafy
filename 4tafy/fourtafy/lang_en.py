"""Traductions anglaises de l'interface (voir i18n.py).
Clé = le texte français exact affiché par 4tafy ; « F:… {} … » = texte avec des parties variables ({}), dans le
même ordre côté anglais. Ajouter une langue = copier ce fichier (lang_xx.py) et l'ajouter dans i18n.LANGUAGES."""

EN = {
    # ---------------------------------------------------------------- navigation, fenêtre, lecteur
    "Accueil": "Home", "Bibliothèque": "Library", "Titres likés": "Liked songs", "Outils": "Tools",
    "Studio": "Studio", "Plugins": "Plugins", "Importer": "Import", "File d'attente": "Queue",
    "Personnaliser": "Personalize", "Paramètres": "Settings", "Playlists": "Playlists", "Rechercher": "Search",
    "Recherche": "Search", "Paroles": "Lyrics", "4tafy": "4tafy",
    "Nouvelle playlist": "New playlist", "Précédent (Alt+←)": "Back (Alt+←)", "Suivant (Alt+→)": "Forward (Alt+→)",
    "Importer de la musique (Ctrl+I)": "Import music (Ctrl+I)", "Rien en lecture": "Nothing playing",
    "Choisis un son pour commencer": "Pick a song to start", "J'aime": "Like", "Aléatoire": "Shuffle",
    "Précédent (Ctrl+←)": "Previous (Ctrl+←)", "Lecture / Pause (Espace)": "Play / Pause (Space)",
    "Suivant (Ctrl+→)": "Next (Ctrl+→)", "Répéter": "Repeat", "Répéter : désactivé": "Repeat: off",
    "Répéter : tout": "Repeat: all", "Répéter : ce titre": "Repeat: this song", "Couper le son": "Mute",
    "Paroles en karaoké": "Karaoke lyrics", "Fermer les paroles": "Close lyrics", "Précédent": "Previous",
    "Suivant": "Next", "Lecture / Pause": "Play / Pause", "Lecture aléatoire": "Shuffle play",
    "Lecture aléatoire activée": "Shuffle on", "Lecture aléatoire désactivée": "Shuffle off",
    "Options de la playlist": "Playlist options", "Filtrer…": "Filter…",
    "Sortie audio changée": "Audio output changed",
    "Sortie audio débranchée : lecture mise en pause": "Audio output unplugged: playback paused",
    "Mise à jour installée : redémarrage…": "Update installed: restarting…",

    # ---------------------------------------------------------------- accueil
    "Bonjour": "Good morning", "Bonsoir": "Good evening", "Toute la bibliothèque": "Whole library",
    "Ajoutés récemment": "Recently added", "Tes playlists": "Your playlists", "Tes plus écoutés": "Your top songs",
    "Ta bibliothèque est vide": "Your library is empty",
    "Importe des sons depuis YouTube, Spotify, TikTok, SoundCloud ou tes fichiers MP3 (tu peux aussi glisser-déposer "
    "des fichiers ou des liens sur la fenêtre).":
        "Import songs from YouTube, Spotify, TikTok, SoundCloud or your MP3 files (you can also drag and drop files "
        "or links onto the window).",
    "Importer de la musique": "Import music", "Artiste inconnu": "Unknown artist",
    "Rechercher un nouveau son…": "Search for a new song…",
    "Titre, artiste… : trouve des sons que tu n'as pas encore et ajoute-les à 4tafy.\nTu peux aussi coller un lien "
    "(YouTube, Spotify…) puis appuyer sur Entrée.":
        "Title, artist…: find songs you don't have yet and add them to 4tafy.\nYou can also paste a link (YouTube, "
        "Spotify…) and press Enter.",
    "Recherche en ligne…": "Searching online…", "Appuie sur Entrée pour importer ce lien.": "Press Enter to import this link.",
    "Aucun son trouvé. Essaie avec le titre et l'artiste.": "No songs found. Try the title and the artist.",
    "Lien ajouté à la file d'import": "Link added to the import queue",
    "Télécharger ce son dans ta bibliothèque 4tafy": "Download this song into your 4tafy library",
    "4tafy cherche et télécharge ce son…": "4tafy is finding and downloading this song…",
    "Déjà dans ta bibliothèque : lire": "Already in your library: play", "Ajout…": "Adding…", "Ajouter": "Add",
    "Lire": "Play", "Ajouter ailleurs…": "Add somewhere else…", "Ajouter à la bibliothèque": "Add to library",
    "Ajouter aux titres likés": "Add to liked songs", "Ajouter à ta bibliothèque": "Add to your library",
    "tes titres likés": "your liked songs", "ta bibliothèque": "your library",

    # ---------------------------------------------------------------- listes de titres
    "BIBLIOTHÈQUE": "LIBRARY", "PLAYLIST": "PLAYLIST", "RECHERCHE": "SEARCH", "Ta bibliothèque": "Your library",
    "Les titres que tu likes (♥) apparaîtront ici.": "Songs you like (♥) will show up here.",
    "Cette playlist est vide.\nClic droit sur un titre → « Ajouter à la playlist ».":
        "This playlist is empty.\nRight-click a song → “Add to playlist”.",
    "Aucun titre pour l'instant. Va dans « Importer » pour ajouter de la musique.":
        "No songs yet. Go to “Import” to add music.",
    "Cliquer pour changer la pochette": "Click to change the cover", "Cette playlist est vide.": "This playlist is empty.",
    "Ajouté le": "Added", "  à vérifier": "  to check", "YouTube": "YouTube", "Deezer": "Deezer",
    "Titre": "Title", "Album": "Album", "Source": "Source", "Ajouté": "Added", "Durée": "Duration", "#": "#",
    "Fichier local": "Local file", "Web": "Web",
    "En cours de lecture": "Now playing", "À suivre": "Up next",

    # ---------------------------------------------------------------- menus (clic droit)
    "Lire ensuite": "Play next", "Ajouter à la file d'attente": "Add to queue", "Ajouter à la playlist": "Add to playlist",
    "+ Nouvelle playlist…": "+ New playlist…", "Retirer des titres likés": "Remove from liked songs",
    "Retirer de cette playlist": "Remove from this playlist", "Monter": "Move up", "Descendre": "Move down",
    "Retirer de la file d'attente": "Remove from queue", "Ouvrir dans le Studio…": "Open in Studio…",
    "Corriger le son (mauvaise musique)…": "Fix the song (wrong music)…", "Modifier les infos…": "Edit info…",
    "Afficher le fichier": "Show file", "Ouvrir la page d'origine": "Open source page",
    "Supprimer de la bibliothèque…": "Delete from library…", "Supprimer de la bibliothèque": "Delete from library",
    "Renommer…": "Rename…", "Modifier la description…": "Edit description…", "Changer la pochette…": "Change cover…",
    "Exporter en .m3u…": "Export as .m3u…", "Mettre toute la playlist en 8D…": "Make the whole playlist 8D…",
    "Fusionner toute la playlist en une musique…": "Merge the whole playlist into one song…",
    "Supprimer la playlist…": "Delete playlist…", "Lecture": "Playback", "Nouvelle playlist…": "New playlist…",
    "Nom de la playlist :": "Playlist name:", "Nom de la playlist": "Playlist name", "Renommer": "Rename",
    "Nouveau nom :": "New name:", "Description": "Description", "Description :": "Description:",
    "Pochette de la playlist": "Playlist cover", "Exporter la playlist": "Export playlist",
    "Playlist (*.m3u)": "Playlist (*.m3u)", "Playlist exportée !": "Playlist exported!", "Supprimer": "Delete",
    "Supprimer aussi les fichiers téléchargés par 4tafy": "Also delete the files downloaded by 4tafy",
    "Modifier les infos": "Edit info", "Nom": "Name", "Pochette": "Cover", "Choisir une image…": "Choose an image…",
    "Retiré des titres likés": "Removed from liked songs", "Ajouté aux titres likés ♥": "Added to liked songs ♥",
    "Sélectionne au moins 2 sons (Ctrl+clic ou Maj+clic).": "Select at least 2 songs (Ctrl+click or Shift+click).",
    "Ma playlist n°": "My playlist #", "Playlist": "Playlist", "Annuler": "Cancel", "OK": "OK",
    "Enregistrer": "Save", "Fermer": "Close", "Oui": "Yes", "Non": "No",

    # ---------------------------------------------------------------- import
    "Colle un ou plusieurs liens (un par ligne). Titres seuls, playlists, albums, profils TikTok… tout est téléchargé "
    "dans ta bibliothèque pour écouter hors-ligne.":
        "Paste one or more links (one per line). Single songs, playlists, albums, TikTok profiles… everything is "
        "downloaded into your library to listen offline.",
    "Ajouter à :": "Add to:", "Automatique (les playlists deviennent des playlists 4tafy)":
        "Automatic (playlists become 4tafy playlists)",
    "Bibliothèque uniquement": "Library only", "Fichiers audio…": "Audio files…", "Dossier entier…": "Whole folder…",
    "Astuce : glisse-dépose des fichiers, des dossiers ou des liens n'importe où sur la fenêtre.":
        "Tip: drag and drop files, folders or links anywhere on the window.",
    "Progression": "Progress", "Aucun import en cours.": "No import running.", "Terminé.": "Done.",
    "Colle au moins un lien valide.": "Paste at least one valid link.", "Import annulé.": "Import cancelled.",
    "Lecture des informations…": "Reading info…", "Lecture des infos Spotify…": "Reading Spotify info…",
    "Import du dossier en cours…": "Importing folder…", "Importer un dossier": "Import a folder",
    "YouTube demande une vérification anti-robot : 4tafy ralentit et essaie d'autres méthodes…":
        "YouTube is asking for a bot check: 4tafy slows down and tries other methods…",
    "Fichier introuvable": "File not found", "Fichier introuvable pour ce son": "File not found for this song",
    "son illisible": "unreadable song", "son trop court ou illisible": "song too short or unreadable",

    # ---------------------------------------------------------------- découvertes
    "DÉCOUVERTE": "DISCOVERY", "DÉCOUVERTE · SON SIMILAIRE": "DISCOVERY · SIMILAR SONG", "Passer": "Skip",
    "Masquer": "Hide", "+ Ajouter": "+ Add", "Ajouté": "Added",
    "Ajouter à la bibliothèque seulement": "Add to library only",
    "Fin de la playlist : recherche de sons similaires…": "End of playlist: looking for similar songs…",
    "Aucun son similaire trouvé (connexion internet ?)": "No similar songs found (internet connection?)",
    "Ajouté à ta bibliothèque": "Added to your library", "Ajouté aux titres likés": "Added to liked songs",

    # ---------------------------------------------------------------- paroles / karaoké
    "Autres paroles": "Other lyrics", "Chercher à nouveau les paroles de ce son": "Search again for this song's lyrics",
    "Décalage des paroles pour ce son": "Lyrics offset for this song",
    "Paroles en retard : les afficher plus tôt (−0,25 s)": "Lyrics late: show them earlier (−0.25 s)",
    "Paroles en avance : les afficher plus tard (+0,25 s)": "Lyrics early: show them later (+0.25 s)",
    "Lance une musique pour chanter avec ses paroles.": "Play a song to sing along with its lyrics.",
    "Recherche des paroles…": "Searching for lyrics…", "Morceau instrumental : pas de paroles.": "Instrumental: no lyrics.",
    "Connexion impossible au service de paroles.": "Can't reach the lyrics service.",
    "Pas de paroles trouvées pour ce son.\nEssaie « Autres paroles » ou corrige le titre / l'artiste (clic droit → "
    "Modifier les infos).":
        "No lyrics found for this song.\nTry “Other lyrics” or fix the title / artist (right-click → Edit info).",
    "paroles synchronisées": "synced lyrics", "paroles mot à mot": "word-by-word lyrics",
    "paroles non synchronisées": "unsynced lyrics", "0,00 s": "0.00 s",

    # ---------------------------------------------------------------- personnaliser
    "Personnaliser 4tafy": "Personalize 4tafy",
    "Le look de 4tafy : thèmes, couleurs, fond d'écran, police, icône. Tout s'applique en direct.":
        "4tafy's look: themes, colors, wallpaper, font, icon. Everything applies live.",
    "Thèmes": "Themes", "Choisis un thème de départ, puis ajuste chaque couleur si tu veux.":
        "Pick a starting theme, then tweak each color if you like.",
    "Mes thèmes": "My themes",
    "Les thèmes de tes packs : ils changent tout le look, pas seulement les couleurs (forme des boutons, contours, "
    "menu, polices, fond d'écran…). Clic = appliquer.":
        "Themes from your packs: they change the whole look, not just the colors (button shapes, borders, menu, "
        "fonts, wallpaper…). Click = apply.",
    "Charger un pack de thèmes…": "Load a theme pack…", "Importer un thème…": "Import a theme…",
    "Ouvrir le dossier des thèmes": "Open themes folder",
    "Choisis le dossier du pack (par exemple « Pack de thèmes »)": "Choose the pack folder (e.g. “Pack de thèmes”)",
    "Aucun thème pour l'instant : clique sur « Charger un pack de thèmes… » et choisis le dossier du pack.":
        "No themes yet: click “Load a theme pack…” and choose the pack folder.",
    "Choisir le dossier du pack de thèmes": "Choose the theme pack folder",
    "Aucun thème 4tafy (.json) dans ce dossier.": "No 4tafy theme (.json) in this folder.",
    "Ce thème n'est plus lisible.": "This theme can no longer be read.",
    "Couleurs": "Colors", "Fond": "Background", "Panneaux": "Panels", "Cartes / champs": "Cards / fields",
    "Survol": "Hover", "Accent": "Accent", "Texte": "Text", "Texte secondaire": "Secondary text", "Bordures": "Borders",
    "Fond d'écran": "Wallpaper",
    "Une image (PNG, JPG, WEBP) ou même un GIF animé derrière toute l'application.":
        "An image (PNG, JPG, WEBP) or even an animated GIF behind the whole app.",
    "Aucun fond d'écran": "No wallpaper", "Retirer": "Remove", "Assombrissement du fond": "Background dimming",
    "Flou du fond": "Background blur", "Apparence": "Appearance", "Opacité des panneaux": "Panel opacity",
    "Coins arrondis": "Rounded corners", "Police": "Font", "Taille": "Size",
    "Dégradé de couleur d'accent en haut de l'écran (sans fond d'écran)":
        "Accent color gradient at the top of the screen (without wallpaper)",
    "Ombre douce autour de la fenêtre (style macOS)": "Soft shadow around the window (macOS style)",
    "Icône de l'application": "App icon",
    "Choisis n'importe quelle image (PNG, JPG, WEBP, ICO…) : elle devient l'icône de la fenêtre, de la barre des "
    "tâches et du logo. Aucune compilation nécessaire.":
        "Pick any image (PNG, JPG, WEBP, ICO…): it becomes the icon of the window, the taskbar and the logo. "
        "No compiling needed.",
    "Icône 4tafy par défaut": "Default 4tafy icon", "Arrondir l'icône façon macOS": "Round the icon macOS-style",
    "Créer un raccourci sur le Bureau avec cette icône": "Create a desktop shortcut with this icon",
    "Partager mon thème": "Share my theme",
    "Exporte ton look actuel (couleurs, forme, police et fond d'écran) en fichier .json pour le partager.":
        "Export your current look (colors, shape, font and wallpaper) as a .json file to share it.",
    "Exporter mon thème…": "Export my theme…", "Réinitialiser l'apparence": "Reset appearance",
    "Exporter le thème": "Export theme", "Thème 4tafy (*.json)": "4tafy theme (*.json)", "Thème exporté !": "Theme exported!",
    "Importer un thème": "Import a theme", "Choisir un fond d'écran": "Choose a wallpaper",
    "Choisir l'icône de 4tafy": "Choose 4tafy's icon", "Cette image ne peut pas être lue.": "This image can't be read.",
    "Nouvelle icône appliquée !": "New icon applied!", "Raccourci « 4tafy » créé sur le Bureau !":
        "“4tafy” shortcut created on the desktop!",
    "Impossible de créer le raccourci :\n": "Couldn't create the shortcut:\n",
    "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)": "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)",
    "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.ico *.svg)": "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.ico *.svg)",
    "Personnalisé": "Custom", "Importé": "Imported",

    # ---------------------------------------------------------------- paramètres
    "Lecture, sortie du son, imports et mises à jour. Le look de 4tafy est dans « Personnaliser ».":
        "Playback, audio output, imports and updates. 4tafy's look is in “Personalize”.",
    "Langue": "Language", "Langue de l'interface (redémarre 4tafy pour l'appliquer).":
        "Interface language (restart 4tafy to apply it).",
    "Redémarrer maintenant": "Restart now",
    "Découvertes : quand ta musique se termine, 4tafy continue avec des sons similaires que tu n'as pas encore.":
        "Discoveries: when your music ends, 4tafy keeps playing similar songs you don't have yet.",
    "Continuer avec des sons similaires à la fin d'une playlist": "Keep playing similar songs when a playlist ends",
    "Aussi après un son lancé tout seul": "Also after a single song",
    "Carte « + Ajouter » pendant une découverte": "“+ Add” card during a discovery",
    "Sortie du son": "Audio output",
    "Choisis où 4tafy joue la musique : casque, enceintes, écran HDMI, câble virtuel… Le lecteur, le Studio et les "
    "plugins en direct utilisent tous cette sortie.":
        "Choose where 4tafy plays music: headphones, speakers, HDMI screen, virtual cable… The player, the Studio "
        "and live plugins all use this output.",
    "Appareil": "Device", "Tester le son": "Test sound", "Pause si la sortie est débranchée (casque…)":
        "Pause when the output is unplugged (headphones…)",
    "Met la musique en pause quand la sortie utilisée est débranchée (casque, Bluetooth…)":
        "Pauses the music when the output in use is unplugged (headphones, Bluetooth…)",
    "(débranché) appareil choisi précédemment": "(unplugged) previously chosen device",
    "Qualité audio": "Audio quality",
    "Les sons téléchargés sont gardés tels quels, dans la meilleure qualité proposée par le site (aucun réencodage). "
    "Les sons que 4tafy crée (Studio, 8D, plugins, fusions) sont enregistrés dans le format choisi ici.":
        "Downloaded songs are kept as they are, in the best quality the site offers (no re-encoding). Songs 4tafy "
        "creates (Studio, 8D, plugins, merges) are saved in the format chosen here.",
    "Sons créés": "Created songs", "FLAC sans perte (qualité CD, ~3× plus lourd)": "Lossless FLAC (CD quality, ~3× bigger)",
    "MP3 256 kbps (plus léger)": "MP3 256 kbps (smaller)", "FLAC sans perte": "Lossless FLAC", "MP3 256 kbps": "MP3 256 kbps",
    "Imports": "Imports", "Téléchargement des sons (YouTube, Spotify, TikTok, SoundCloud…).":
        "Song downloads (YouTube, Spotify, TikTok, SoundCloud…).",
    "Nettoyer les titres importés": "Clean up imported titles",
    "Retire « Official Video », « Lyrics », « Clip officiel »… des titres importés":
        "Removes “Official Video”, “Lyrics”… from imported titles",
    "YouTube / TikTok changent souvent : si un import échoue, mets à jour le moteur de téléchargement (yt-dlp).":
        "YouTube / TikTok change often: if an import fails, update the download engine (yt-dlp).",
    "Mettre à jour yt-dlp": "Update yt-dlp", "Mise à jour…": "Updating…",
    "yt-dlp est à jour ! Redémarre 4tafy pour l'utiliser.": "yt-dlp is up to date! Restart 4tafy to use it.",
    "Cookies YouTube : si YouTube affiche « Sign in to confirm you're not a bot », choisis le navigateur où tu es "
    "connecté à YouTube. 4tafy utilise alors ta session (comme quand tu regardes une vidéo). Rien n'est envoyé ailleurs "
    "qu'à YouTube. Firefox marche le mieux ; avec Chrome / Edge, ferme le navigateur pendant l'import.":
        "YouTube cookies: if YouTube shows “Sign in to confirm you're not a bot”, pick the browser where you're "
        "signed in to YouTube. 4tafy then uses your session (like when you watch a video). Nothing is sent anywhere "
        "but YouTube. Firefox works best; with Chrome / Edge, close the browser while importing.",
    "Non (par défaut)": "No (default)", "Mises à jour de 4tafy": "4tafy updates",
    "Vérifier les mises à jour": "Check for updates", "Mettre à jour et redémarrer": "Update and restart",
    "Mise à jour automatique au lancement": "Update automatically at launch",
    "Sans rien demander. Jamais pendant que la musique joue : dans ce cas, la mise à jour se fait à la fermeture de "
    "4tafy.":
        "Without asking. Never while music is playing: in that case, the update happens when 4tafy closes.",
    "Revenir en arrière": "Roll back", "Remet les fichiers d'avant la dernière mise à jour":
        "Restores the files from before the last update",
    "Vérification…": "Checking…", "Téléchargement de la nouvelle version…": "Downloading the new version…",
    "Mise à jour en cours… (installation des composants si besoin)": "Updating… (installing components if needed)",
    "Installer quand même": "Install anyway", "Voir sur GitHub": "See on GitHub",
    "Nouvelle version téléchargée : installation…": "New version downloaded: installing…",
    "copie installée à la main": "manually installed copy",
    "Stockage": "Storage", "Ouvrir le dossier": "Open folder",
    "aucune release publiée sur GitHub pour l'instant": "no release published on GitHub yet",
    "pas de connexion internet": "no internet connection",
    "le serveur met trop de temps à répondre": "the server is taking too long to respond",

    # ---------------------------------------------------------------- studio
    "Modifie n'importe quel son de ta bibliothèque : basses, égaliseur, volume, tempo, tonalité, effets, découpe… "
    "Lance la lecture et bouge les curseurs : tu entends le résultat en direct. Tes réglages sont mémorisés pour "
    "chaque son.":
        "Edit any song in your library: bass, equalizer, volume, tempo, key, effects, trimming… Start playback and "
        "move the sliders: you hear the result live. Your settings are remembered for each song.",
    "Choisis ou tape le nom d'un son…": "Pick or type a song name…", "ou colle un lien :": "or paste a link:",
    "Choisis un son pour afficher sa forme d'onde": "Pick a song to show its waveform", "Aucun son chargé": "No song loaded",
    "Chargement du son…": "Loading song…", "Préréglages": "Presets", "Réglages par défaut": "Default settings",
    "Réglages mémorisés restaurés": "Saved settings restored", "Original": "Original", "Modifié": "Edited",
    "Enregistrer dans 4tafy": "Save to 4tafy", "Exporter un fichier…": "Export a file…", "Exporter le son": "Export song",
    "Export…": "Exporting…", "Enregistrement…": "Saving…", "Calcul avant enregistrement…": "Processing before saving…",
    "Ajouter aux mêmes playlists": "Add to the same playlists", "Annuler la découpe": "Undo trim",
    "Astuce : tire les poignées blanches de la forme d'onde pour couper le début ou la fin, clique dessus pour te "
    "déplacer. Double-clic sur un curseur = remise à zéro. Espace = lecture / pause.":
        "Tip: drag the white handles on the waveform to trim the start or end, click it to move around. Double-click "
        "a slider = reset. Space = play / pause.",
    "Appliquer à toute une playlist…": "Apply to a whole playlist…",
    "Applique ces réglages (sans la découpe) à tous les sons d'une playlist ou de la bibliothèque : nouvelle playlist, "
    "mêmes playlists, ou remplacement des originaux":
        "Applies these settings (without trimming) to every song of a playlist or the library: new playlist, same "
        "playlists, or replacing the originals",
    "Appliquer le Studio à toute une playlist": "Apply the Studio to a whole playlist",
    "Les réglages actuels du Studio (sans la découpe) sont appliqués à chaque son.":
        "The current Studio settings (without trimming) are applied to each song.",
    "Appliquer à": "Apply to", "Créer une nouvelle playlist avec les sons modifiés": "Create a new playlist with the edited songs",
    "Nouveaux titres, ajoutés aux mêmes playlists que l'original": "New songs, added to the same playlists as the original",
    "Remplacer les originaux (mêmes titres, mêmes playlists)": "Replace the originals (same titles, same playlists)",
    "Remplacer définitivement les sons d'origine ?": "Permanently replace the original songs?",
    "Arrêter le traitement de la playlist": "Stop processing the playlist", "Arrêter": "Stop", "Lancer": "Start",
    "Arrêt après le son en cours…": "Stopping after the current song…", "Finalisation…": "Finishing…",
    "Aucun son à traiter dans cette playlist": "No songs to process in this playlist",
    "Aucun son dans cette source": "No songs in this source", "Aucun son n'a été converti": "No song was converted",
    "Tous les sons de la source choisie en haut": "All songs from the source chosen above",
    "Fichier introuvable : ": "File not found: ",

    # ---------------------------------------------------------------- 8D / fusion / corriger
    "8D sur toute la playlist": "8D on the whole playlist", "Intensité 8D": "8D intensity",
    "Plus c'est haut, plus le son tourne franchement d'une oreille à l'autre":
        "The higher it is, the more the sound swings from one ear to the other",
    "Réverbe d'ambiance": "Ambient reverb", "Un peu d'espace rend l'effet 8D plus immersif":
        "A bit of space makes the 8D effect more immersive",
    "Créer une nouvelle playlist avec les versions 8D": "Create a new playlist with the 8D versions",
    "Remplacer les sons de cette playlist par leur version 8D": "Replace this playlist's songs with their 8D version",
    "Appliquer le 8D": "Apply 8D", "ex. 8D 60 %": "e.g. 8D 60 %",
    "Fusionner en une seule musique": "Merge into one song", "Fusionner": "Merge",
    "Glisse les sons pour changer l'ordre. Les originaux ne sont pas modifiés.":
        "Drag the songs to change the order. The originals are not modified.",
    "Fondu enchaîné entre les sons": "Crossfade between songs", "Aucun (bout à bout)": "None (back to back)",
    "Harmoniser le volume entre les sons": "Even out the volume between songs",
    "Couper les silences au début et à la fin de chaque son": "Trim silences at the start and end of each song",
    "Pochette automatique": "Automatic cover", "  (un peu moins avec les silences coupés)": "  (a bit less with silences trimmed)",
    "Corriger le son": "Fix the song", "Recherche des meilleures versions…": "Searching for the best versions…",
    "Remplacer par cette version": "Replace with this version", "Voir sur YouTube": "See on YouTube",
    "Remplacement en cours… (suivi dans Importer)": "Replacing… (progress in Import)",

    # ---------------------------------------------------------------- plugins (page)
    "Ajoute des transformations à 4tafy. Un plugin est un simple fichier Python (.py) : installe uniquement ceux qui "
    "viennent d'une source de confiance.":
        "Adds transformations to 4tafy. A plugin is a simple Python file (.py): only install ones from a trusted "
        "source.",
    "Chercher un plugin…": "Search plugins…", "Tous": "All", "Transformer un son": "Transform a song",
    "En direct": "Live", "Installés": "Installed", "Aucun plugin ne correspond.": "No plugin matches.",
    "Installer un plugin…": "Install a plugin…", "Créer un plugin (modèle)": "Create a plugin (template)",
    "Recharger": "Reload", "Ouvrir le dossier des plugins": "Open plugins folder", "Activé": "Enabled",
    "Active ce plugin pour l'utiliser.": "Enable this plugin to use it.", "Choisis le son à transformer…":
        "Choose the song to transform…", "— choisis un son —": "— choose a song —", "Ce son": "This song",
    "  Arrêter l'aperçu": "  Stop preview", "Appliquer et enregistrer": "Apply and save",
    "Appliquer et remplacer": "Apply and replace", "Aperçu prêt": "Preview ready", "Prêt": "Ready",
    "Choisis d'abord un son": "Pick a song first", "Enregistrement du fichier…": "Saving file…",
    "Installer un plugin": "Install a plugin", "Installer un plugin 4tafy": "Install a 4tafy plugin",
    "Plugin 4tafy (*.py)": "4tafy plugin (*.py)", "Créer de nouveaux titres (copies)": "Create new songs (copies)",
    "Remplacer les originaux": "Replace the originals",
    "Ajouter aux mêmes playlists que l'original": "Add to the same playlists as the original", "Résultat": "Result",
    "‹ Précédent": "‹ Previous", "Suivant ›": "Next ›", "Son": "Song", "Utiliser : ": "Use: ",

    # ---------------------------------------------------------------- textes à parties variables
    "F:{}  ({} sons)": "{}  ({} songs)", "F:{} (Studio)": "{} (Studio)", "F:{} : ajouté à {}": "{}: added to {}",
    "F:Titres likés ({})": "Liked songs ({})", "F:Playlist • {} titre{}": "Playlist • {} song{}",
    "F:{} • {} titre{}": "{} • {} song{}", "F:{} titre{} • {}": "{} song{} • {}", "F:{} écoute(s)": "{} play(s)",
    "F:Résultats pour « {} »": "Results for “{}”",
    "F:{} son{} trouvé{} via {} • « Ajouter » le télécharge dans ta bibliothèque":
        "{0} song{1} found via {3} • “Add” downloads it into your library",
    "F:Recherche impossible : {}": "Search failed: {}", "F:Ajouter à « {} »": "Add to “{}”",
    "F:{} résultat{}": "{} result{}", "F:{} titre(s) joué(s) ensuite": "{} song(s) playing next",
    "F:{} titre(s) ajouté(s) à la file": "{} song(s) added to the queue",
    "F:{} titre(s) ajouté(s) à « {} »": "{} song(s) added to “{}”", "F:Déjà dans « {} »": "Already in “{}”",
    "F:Fusionner ces {} sons en une seule musique…": "Merge these {} songs into one song…",
    "F:Fusionner {} sons en une seule musique": "Merge {} songs into one song",
    "F:Supprimer de la bibliothèque{}…": "Delete from library{}…",
    "F:Supprimer la playlist « {} » ?\n(les titres restent dans ta bibliothèque)":
        "Delete the playlist “{}”?\n(the songs stay in your library)",
    "F:Supprimer {} titre(s) de ta bibliothèque ?": "Delete {} song(s) from your library?",
    "F:Playlist « {} » créée": "Playlist “{}” created", "F:Ma playlist n°{}": "My playlist #{}",
    "F:{} lien(s) ajouté(s) à la file d'import": "{} link(s) added to the import queue",
    "F:{} fichier(s) en cours d'import": "{} file(s) being imported",
    "F:Import lancé : {} fichier(s), {} lien(s)": "Import started: {} file(s), {} link(s)",
    "F:Analyse du lien {} : {}": "Analyzing {} link: {}", "F:Playlist « {} » : {} titres": "Playlist “{}”: {} songs",
    "F:« {} » importée : {}/{} titres.": "“{}” imported: {}/{} songs.",
    "F:Spotify « {} » : {} titres → recherche sur YouTube": "Spotify “{}”: {} songs → searching YouTube",
    "F:Spotify « {} » : {}/{} titres importés.": "Spotify “{}”: {}/{} songs imported.",
    "F:[{}/{}] Recherche de la bonne version : {}": "[{}/{}] Finding the right version: {}",
    "F:Recherche de la bonne version : {}": "Finding the right version: {}", "F:Recherche : {}": "Search: {}",
    "F:Recherche impossible pour {} : {}": "Search failed for {}: {}", "F:Introuvable sur YouTube : {}": "Not found on YouTube: {}",
    "F:À vérifier : « {} » → « {} » (clic droit sur le titre → Corriger le son)":
        "To check: “{}” → “{}” (right-click the song → Fix the song)",
    "F:Ajouté : {}{}": "Added: {}{}", "F:Déjà dans la bibliothèque : {}": "Already in the library: {}",
    "F:Son corrigé : {} → {}": "Song fixed: {} → {}", "F:Correction : {}": "Fixing: {}",
    "F:Échec : {} — {}": "Failed: {} — {}", "F:Échec : {}": "Failed: {}", "F:Erreur : {}": "Error: {}",
    "F:{} fichier(s) audio importé(s).": "{} audio file(s) imported.",
    "F:Playlist « {} » importée ({} titres).": "Playlist “{}” imported ({} songs).",
    "F:YouTube a refusé ce téléchargement, nouvel essai avec un autre client… ({}/{})":
        "YouTube refused this download, trying again with another client… ({}/{})",
    "F:Fichier introuvable : {}": "File not found: {}", "F:Lecture impossible ({}) : {}": "Can't play ({}): {}",
    "F:DÉCOUVERTE · POUR « {} »": "DISCOVERY · FOR “{}”",
    "F:{} : ajouté à {}": "{}: added to {}",
    "F:4tafy {} est prêt : il s'installera quand tu fermeras l'appli": "4tafy {} is ready: it will install when you close the app",
    "F:4tafy {} installé : les nouveautés seront là au prochain lancement": "4tafy {} installed: the new features will be there next launch",
    "F:4tafy {} installé : redémarrage…": "4tafy {} installed: restarting…",
    "F:Version {} téléchargée : elle s'installera quand tu fermeras 4tafy": "Version {} downloaded: it will install when you close 4tafy",
    "F:4tafy {} est disponible : Paramètres → Mises à jour": "4tafy {} is available: Settings → Updates",
    "F:Entre ton mot de passe Linux pour installer 4tafy {}": "Enter your Linux password to install 4tafy {}",
    "Entre ton mot de passe Linux pour installer la mise à jour.": "Enter your Linux password to install the update.",
    "Mise à jour pas encore installée.": "Update not installed yet.",
    "Mise à jour pas encore installée": "Update not installed yet", "Mise à jour de 4tafy": "4tafy update", "Copier": "Copy", "Copié": "Copied",
    "Linux n'a pas reçu ton mot de passe. Tu peux réessayer dans Paramètres → Mises à jour, ou fermer 4tafy et "
    "lancer cette commande dans un terminal :":
        "Linux didn't get your password. You can try again in Settings → Updates, or close 4tafy and run this "
        "command in a terminal:",
    "F:Mise à jour de 4tafy vers la version {}…": "Updating 4tafy to version {}…",
    "F:Thème « {} » appliqué": "Theme “{}” applied", "F:{} thème(s) ajouté(s) à « Mes thèmes »": "{} theme(s) added to “My themes”",
    "F:Thème invalide : {}": "Invalid theme: {}", "F:\nPack : {}": "\nPack: {}",
    "F:Musique, pochettes et réglages : {}": "Music, covers and settings: {}",
    "F:Joue actuellement sur : {} — {} Hz, {} canaux": "Now playing on: {} — {} Hz, {} channels",
    "F:Sortie par défaut de Windows ({})": "Windows default output ({})", "F:Sortie du son : {}": "Audio output: {}",
    "F:Version installée : <b>{}</b>{}": "Installed version: <b>{}</b>{}",
    "F: (« {} » du {})": " (“{}” from {})",
    "F:Impossible de vérifier : {}": "Couldn't check: {}",
    "F:Ta version (<b>{}</b>) est plus récente que la dernière release GitHub ({}) : rien à installer.":
        "Your version (<b>{}</b>) is newer than the latest GitHub release ({}): nothing to install.",
    "F:4tafy est à jour : <b>{}</b> (« {} » du {}).": "4tafy is up to date: <b>{}</b> (“{}” from {}).",
    "F:Dernière release : <b>{}</b> du {}. Ta copie a été modifiée APRÈS cette release ({} fichier(s)) : c'est "
    "sûrement ta version de travail, plus récente. Installer la release remplacerait ces modifications (une sauvegarde "
    "est faite).":
        "Latest release: <b>{}</b> from {}. Your copy was modified AFTER this release ({} file(s)): it's probably "
        "your newer working copy. Installing the release would replace these changes (a backup is made).",
    "F:Nouvelle version <b>{}</b> disponible (tu as : {}) — « {} » du {}.<br>{} fichier(s) à mettre à jour.":
        "New version <b>{}</b> available (you have: {}) — “{}” from {}.<br>{} file(s) to update.",
    "F:Nouvelle version <b>{}</b> disponible (tu as : {}) — « {} » du {}.":
        "New version <b>{}</b> available (you have: {}) — “{}” from {}.",
    "F:Installer {} et redémarrer": "Install {} and restart", "F:Installer {}": "Install {}",
    "F:Impossible de revenir en arrière : {}": "Couldn't roll back: {}",
    "F:Échec de la mise à jour : {}": "Update failed: {}", "F:Échec du téléchargement : {}": "Download failed: {}",
    "F:{} fichier(s) ajouté(s) ou remplacé(s). Sauvegarde : {}": "{} file(s) added or replaced. Backup: {}",
    "F:Cette release n'a pas d'installateur : télécharge la nouvelle version sur {}/releases":
        "This release has no installer: download the new version from {}/releases",
    "F:Récupère la dernière version depuis le dépôt GitHub ({}). Une mise à jour ajoute ou remplace des fichiers, "
    "elle n'en supprime jamais. Tes musiques, playlists et réglages ne sont pas touchés, et les fichiers remplacés "
    "sont sauvegardés avant (bouton « Revenir en arrière »).":
        "Gets the latest version from the GitHub repository ({}). An update adds or replaces files, it never "
        "deletes any. Your music, playlists and settings are not touched, and replaced files are backed up first "
        "(“Roll back” button).",
    "F:{} v{} — lecteur de musique libre et open source (licence MIT). Fait avec Python, PySide6, yt-dlp et mutagen. "
    "Modifie le code comme tu veux !":
        "{} v{} — free and open-source music player (MIT license). Made with Python, PySide6, yt-dlp and mutagen. "
        "Change the code however you like!",
    "F:Sons créés : {}": "Created songs: {}", "F:Cookies YouTube : {}": "YouTube cookies: {}",
    "F:Échec de l'enregistrement : {}": "Save failed: {}", "F:Échec de l'export : {}": "Export failed: {}",
    "F:Exporté : {}": "Exported: {}", "F:« {} » ajouté à ta bibliothèque": "“{}” added to your library",
    "F:« {} » ajouté à ta bibliothèque et à {} playlist(s)": "“{}” added to your library and to {} playlist(s)",
    "F:Préréglage « {} » appliqué": "Preset “{}” applied", "F:Chargement de « {} »…": "Loading “{}”…",
    "F:Impossible de lire ce son : {}": "Can't read this song: {}", "F:Découpe : {} → {}": "Trim: {} → {}",
    "F:Durée attendue : {}   •   Version actuelle : {}": "Expected length: {}   •   Current version: {}",
    "F:Tempo d'origine ≈ {} BPM": "Original tempo ≈ {} BPM", "F:  →  {} BPM": "  →  {} BPM",
    "F:  •  ≈ {} BPM": "  •  ≈ {} BPM", "F:{} demi-ton": "{} semitone",
    "F:Calcul de la tonalité {}…": "Detecting key {}…", "F:Erreur de calcul : {}": "Processing error: {}",
    "F:Morceau complet : crête {} dB  •  niveau moyen {} dB{}": "Whole song: peak {} dB  •  average level {} dB{}",
    "F:Appliquer « {} » à {} son(s) de « {} » et {} ?": "Apply “{}” to {} song(s) of “{}” and {}?",
    "F:{} son(s) seront REMPLACÉS par leur version modifiée (impossible d'annuler).":
        "{} song(s) will be REPLACED by their edited version (can't be undone).",
    "F:Tous les sons : {}/{} — {}": "All songs: {}/{} — {}", "F:{} : {}/{} son(s) traité(s)": "{}: {}/{} song(s) processed",
    "F:Terminé : {} son(s) ajouté(s) à ta bibliothèque": "Done: {} song(s) added to your library",
    "F:Terminé : {} son(s) dans la playlist « {} »": "Done: {} song(s) in the playlist “{}”",
    "F:Terminé : {} son(s) remplacé(s)": "Done: {} song(s) replaced", "F:Son ignoré ({}) : {}": "Song skipped ({}): {}",
    "F:Son ignoré : {}": "Song skipped: {}", "F:Pochette non copiée : {}": "Cover not copied: {}",
    "F:illisible : {}": "unreadable: {}", "F:Mettre « {} » en 8D": "Make “{}” 8D",
    "F:{} son(s). Le son tourne autour de ta tête : à écouter au casque. Les originaux ne sont jamais modifiés.":
        "{} song(s). The sound spins around your head: listen with headphones. The originals are never modified.",
    "F:{} son(s) traités → nouvelle playlist « {} ». Les originaux ne changent pas.":
        "{} song(s) processed → new playlist “{}”. The originals don't change.",
    "F:{} son(s) traités → nouveaux titres « … ({}) » rangés dans les mêmes playlists que l'original.":
        "{} song(s) processed → new songs “… ({})” in the same playlists as the original.",
    "F:8D {} %": "8D {} %", "F:Reverb {} %": "Reverb {} %", "F:« {} » créé ({})": "“{}” created ({})",
    "F:{} sons • durée finale ≈ {}": "{} songs • final length ≈ {}", "F:La fusion a échoué : {}": "Merge failed: {}",
    "F:Corriger : {}{}": "Fix: {}{}",
    "F:{} versions trouvées, classées de la plus probable à la moins probable. Double-clic pour choisir.":
        "{} versions found, ranked from most to least likely. Double-click to choose.",
    "F:Remplacer « {} » par sa version « {} » ?": "Replace “{}” with its “{}” version?",
    "F:{} plugin(s)": "{} plugin(s)", "F:Plugin « {} » installé": "Plugin “{}” installed",
    "F:Supprimer le plugin « {} » ?": "Delete the plugin “{}”?",
    "F:Installer « {} » ?\n\nUn plugin est du code Python qui s'exécute sur ton ordinateur : installe-le seulement s'il "
    "vient d'une source de confiance.":
        "Install “{}”?\n\nA plugin is Python code that runs on your computer: only install it if it comes from a "
        "trusted source.",
    "F:Ce plugin ne peut pas être installé :\n{}": "This plugin can't be installed:\n{}",
    "F:Ce plugin n'a pas pu démarrer : {}": "This plugin couldn't start: {}",
    "F:Modèle créé : {} — modifie-le puis clique sur « Recharger »": "Template created: {} — edit it, then click “Reload”",
    "F:Utiliser : {}": "Use: {}", "F:Choisis « {} »": "Choose “{}”", "F:Playlist : {}": "Playlist: {}",
    "F:  Écouter un aperçu ({} s)": "  Listen to a preview ({} s)", "F:{} — 4tafy": "{} — 4tafy",
    "F:{} • {} — 4tafy": "{} • {} — 4tafy", "F:{}Corriger le son (mauvaise musique)…": "{}Fix the song (wrong music)…",
    # 1.39 : idées 6 à 17
    'Animations et raccourcis': 'Animations and shortcuts',
    'Vinyle': 'Vinyl',
    "Sur l'accueil, le disque sort de la pochette et tourne pendant la lecture.": 'On Home, the record slides out of the cover and spins while playing.',
    'Onde liquide': 'Liquid wave',
    "La barre de lecture ondule pendant qu'un son joue, et s'aplatit en pause.": 'The progress bar ripples while a song plays and flattens on pause.',
    'Cartes en relief': 'Tilting cards',
    "Les pochettes s'inclinent sous la souris, avec un reflet.": 'Covers tilt under the mouse, with a soft reflection.',
    'Playlists en éventail': 'Fanned playlists',
    "Au survol d'une playlist, ses pochettes se déplient. Un clic sur l'une d'elles la lance.": 'Hover a playlist and its covers fan out. Click one to play it.',
    "File d'attente en carrousel": 'Queue carousel',
    'Les pochettes de la file en perspective, au-dessus de la liste.': 'Queue covers in perspective, above the list.',
    'Recherche au centre': 'Center search',
    'Ctrl+K ouvre un champ au milieu de la fenêtre : titres, artistes, paroles et playlists.': 'Ctrl+K opens a field in the middle of the window: songs, artists, lyrics and playlists.',
    "Pastille en haut de l'écran": 'Pill at the top of the screen',
    "Quand 4tafy est réduit ou fermé près de l'horloge : le son en cours et ses boutons. Elle s'efface devant un jeu en plein écran.": 'When 4tafy is minimized or closed to the tray: the current song and its buttons. It hides behind full-screen games.',
    'Carrousel': 'Carousel',
    'Dans les paroles': 'In the lyrics',
    'En ligne': 'Online',
    'Chercher un titre, un artiste, des paroles…': 'Search a song, an artist, lyrics…',
    'F:Chercher « {} » en ligne': 'Search “{}” online',
    'Entrée : écouter': 'Enter: play',
    "Entrée : voir l'artiste": 'Enter: see artist',
    'Entrée : ouvrir': 'Enter: open',
    'Entrée : chercher': 'Enter: search',
    '4tafy : son en cours': '4tafy: now playing',
    'Ne plus afficher cette pastille': 'Stop showing this pill',
    '  Écouter': '  Play',
    "  Importer l'album": '  Import album',
    'F:Album « {} »': 'Album “{}”',
    "Chargement des sons de l'album…": "Loading the album's songs…",
    'F:Import de « {} » lancé': 'Importing “{}”',
    'Albums': 'Albums',
}

# ---------------------------------------------------------------- Studio, thèmes intégrés, notes, divers
EN.update({
    "  macOS Sombre": "  macOS Dark", "  macOS Clair": "  macOS Light", "  macOS Bleu": "  macOS Blue",
    "  Minuit": "  Midnight", "  Océan": "  Ocean", "  Coucher de soleil": "  Sunset", "  Or && Noir": "  Gold && Black",
    "Sub-basses": "Sub-bass", "Basses": "Bass", "Bas-médiums": "Low-mids", "Médiums": "Mids", "Présence": "Presence",
    "Aigus": "Treble", "Bas-médiums\n400 Hz": "Low-mids\n400 Hz", "Médiums\n1k Hz": "Mids\n1k Hz",
    "Présence\n5k Hz": "Presence\n5k Hz", "Bas-médiums (400 Hz)": "Low-mids (400 Hz)", "Médiums (1 kHz)": "Mids (1 kHz)",
    "Présence (5 kHz)": "Presence (5 kHz)", "Égaliseur": "Equalizer", "Volume & dynamique": "Volume & dynamics",
    "Volume": "Volume", "Compression": "Compression", "Impact des beats": "Beat impact",
    "Fait ressortir les kicks et les snares": "Makes kicks and snares stand out",
    "Rend le son plus dense et plus fort": "Makes the sound denser and louder",
    "Gain général en décibels": "Overall gain in decibels",
    "Normaliser (volume max sans saturer)": "Normalize (max volume without clipping)", "Normalisé": "Normalized",
    "Niveau de sortie (gauche / droite)": "Output level (left / right)", "Tempo & tonalité": "Tempo & key",
    "Vitesse (vinyle)": "Speed (vinyl)", "Tonalité": "Key",
    "Change le tempo ET la tonalité (slowed / nightcore)": "Changes tempo AND key (slowed / nightcore)",
    "Change la hauteur sans changer le tempo": "Changes pitch without changing tempo", "Effets": "Effects",
    "Réverbération": "Reverb", "Audio 8D": "8D audio",
    "Le son tourne autour de toi (casque !)": "The sound spins around you (headphones!)",
    "Le son tourne autour de la tête (panoramique automatique).": "The sound spins around your head (auto-panning).",
    "Largeur stéréo": "Stereo width", "Son vintage, filtré, avec craquements": "Vintage, filtered sound with crackle",
    "Montage": "Editing", "Fondu d'entrée": "Fade in", "Fondu de sortie": "Fade out", "Réinitialiser": "Reset",
    "Voix claire": "Clear vocals", "Large": "Wide", "Étroit": "Narrow",
    "Courbe de réponse de l'égaliseur (20 Hz → 20 kHz, ±15 dB).": "Equalizer response curve (20 Hz → 20 kHz, ±15 dB).",
    "Vumètre stéréo (crête en dB) façon console de mixage.": "Stereo VU meter (peak in dB), mixing-desk style.",
    "Énergie de chaque note (Do → Si), sur tout le morceau.": "Energy of each note (C → B), over the whole song.",
    "Appliquer les réglages du Studio à toute une playlist.": "Apply the Studio settings to a whole playlist.",
    "Playlist Studio": "Studio playlist",
    "Plugins utilisables sur un son (menu clic droit).": "Plugins usable on a song (right-click menu).",
    "Espace = lecture / pause.": "Space = play / pause.", "FLAC (sans perte)": "FLAC (lossless)",
    "FLAC sans perte (*.flac)": "Lossless FLAC (*.flac)", "Ajout au titre": "Added to title", "Chargement…": "Loading…",
    "Do": "C", "Do#": "C#", "Ré": "D", "Mi♭": "E♭", "Mi": "E", "Fa": "F", "Fa#": "F#", "Sol": "G", "La♭": "A♭",
    "La": "A", "Si♭": "B♭", "Si": "B", "Ajouter à la playlist": "Add to playlist",
    "F:{}   ✎ modifié": "{}   ✎ edited", "Recherche": "Search",
})

# ---------------------------------------------------------------- plugins intégrés
EN.update({
    # noms
    "Analyse de qualité": "Quality analysis", "Bass House / Tech House": "Bass House / Tech House",
    "Bass House (wobble)": "Bass House (wobble)", "Tech House (basse roulante)": "Tech House (rolling bass)",
    "Contrôle au clavier global": "Global keyboard control", "Spatialisation 3D / Concert": "3D spatialization / Concert",
    "Convertisseur": "Converter", "Coupe-silences": "Silence trimmer", "Mode DJ / Crossfade": "DJ mode / Crossfade",
    "Découpeur en morceaux": "Track splitter", "Détecteur de doublons": "Duplicate finder",
    "Écoute avec moi": "Listen with me", "Égaliseur en direct": "Live equalizer",
    "Version Club / Extended": "Club / Extended version", "Extracteur d'extraits": "Clip extractor",
    "Graves & Aigus": "Bass & Treble", "Mode karaoké en direct": "Live karaoke mode",
    "Pitch par paliers (key change)": "Stepped pitch (key change)", "Correcteur de métadonnées": "Metadata fixer",
    "Mini-lecteur flottant": "Floating mini player", "Minuteur de sommeil": "Sleep timer", "Montée + Drop": "Build-up + Drop",
    "Sous l'eau / Muffled": "Underwater / Muffled", "Normaliseur de volume": "Volume normalizer",
    "Paroles synchronisées": "Synced lyrics", "Pochettes HD": "HD covers", "Radio auto": "Auto radio",
    "Retour son (Discord)": "Sound return (Discord)", "Réveil musical": "Music alarm",
    "Reverse / Écho inversé": "Reverse / Reverse echo", "Reverse / Écho inversé…": "Reverse / Reverse echo…",
    "Séparateur voix / instru": "Vocal / instrumental splitter",
    "Séparateur voix / instru…": "Vocal / instrumental splitter…", "Statistiques d'écoute": "Listening stats",
    "Statut Discord": "Discord status", "Effet téléphone / radio": "Phone / radio effect",
    "Effet téléphone / radio…": "Phone / radio effect…", "Détecteur de tonalité": "Key detector",
    "Visualiseur": "Visualizer", "Version acoustique": "Acoustic version",
    # descriptions
    "Accentue ou adoucit les graves et les aigus d'un son, comme les boutons Bass / Treble d'une chaîne hi-fi, avec "
    "renfort de sub-basses et protection anti-saturation.":
        "Boosts or softens a song's bass and treble, like the Bass / Treble knobs of a hi-fi, with sub-bass boost and "
        "clipping protection.",
    "Accélère le son. Mode Nightcore : plus rapide ET plus aigu (voix « chipmunk »). Mode Sped up : plus rapide en "
    "gardant la tonalité d'origine.":
        "Speeds the song up. Nightcore mode: faster AND higher (“chipmunk” vocals). Sped up mode: faster while keeping "
        "the original key.",
    "Affiche les paroles du titre en cours et les fait défiler en rythme (base libre LRCLIB), avec réglage de décalage "
    "et fenêtre flottante.":
        "Shows the current song's lyrics and scrolls them in time (free LRCLIB database), with offset setting and "
        "floating window.",
    "Affiche une notification à chaque nouveau son et ajoute une icône près de l'horloge pour mettre en pause, passer "
    "au suivant ou rouvrir 4tafy.":
        "Shows a notification for each new song and adds an icon next to the clock to pause, skip or reopen 4tafy.",
    "Affiche « Écoute : Titre — Artiste » sur ton profil Discord avec la progression du morceau (Rich Presence).":
        "Shows “Listening: Title — Artist” on your Discord profile with the song's progress (Rich Presence).",
    "Ajoute le rythme dembow (le « boom-ch-boom-chick » du reggaeton) sous le morceau, avec basse dans la tonalité, "
    "vers 95 BPM.":
        "Adds the dembow rhythm (reggaeton's “boom-ch-boom-chick”) under the song, with an in-key bass, around 95 BPM.",
    "Ajoute une montée façon festival (riser, roulement de caisse claire qui accélère, filtre qui s'ouvre) puis un "
    "drop avec impact, juste avant le refrain.":
        "Adds a festival-style build-up (riser, accelerating snare roll, opening filter) then a drop with impact, "
        "right before the chorus.",
    "Allonge le morceau comme une version extended de DJ : intro et fin bouclées, refrain rejoué, chaque raccord calé "
    "pile sur une mesure.":
        "Extends the song like a DJ extended version: looped intro and outro, replayed chorus, every cut aligned on "
        "a bar.",
    "Analyse la vraie qualité de tes sons : débit réel (repère les faux 320 kbit/s), saturation, volume perçu. Idéal "
    "pour savoir quels sons remplacer par une meilleure version.":
        "Analyzes your songs' real quality: real bitrate (spots fake 320 kbit/s), clipping, perceived loudness. Great "
        "to know which songs to replace with a better version.",
    "Baisse le son progressivement puis met en pause après 15, 30, 60 minutes… ou à la fin du titre en cours. Parfait "
    "pour s'endormir en musique.":
        "Gradually lowers the volume then pauses after 15, 30, 60 minutes… or at the end of the current song. "
        "Perfect to fall asleep to music.",
    "Compte ton temps d'écoute et te montre tes sons et artistes les plus écoutés, avec un graphique jour par jour "
    "(7 jours, 30 jours, un an). Tout reste sur ton PC.":
        "Counts your listening time and shows your most played songs and artists, with a day-by-day chart (7 days, "
        "30 days, a year). Everything stays on your PC.",
    "Convertit des sons en MP3, WAV, FLAC ou OGG (débit MP3 au choix). Avec « Remplacer les originaux », toute une "
    "playlist change de format d'un coup.":
        "Converts songs to MP3, WAV, FLAC or OGG (MP3 bitrate of your choice). With “Replace the originals”, a whole "
        "playlist changes format at once.",
    "Coupe un long mix, un album complet ou un podcast en titres séparés (sur les silences, ou toutes les X minutes) "
    "et les range dans une nouvelle playlist.":
        "Cuts a long mix, a full album or a podcast into separate tracks (on silences, or every X minutes) and puts "
        "them in a new playlist.",
    "Crée une version karaoké (sans la voix) ou a cappella (voix seule) d'un son, par analyse stéréo du mixage. "
    "Fonctionne sans IA, en quelques secondes.":
        "Creates a karaoke (no vocals) or a cappella (vocals only) version of a song, through stereo analysis of the "
        "mix. Works without AI, in a few seconds.",
    "Découpe le morceau en boucles de 4 mesures et le remonte comme un DJ : les passages forts sont doublés, les creux "
    "raccourcis, avec des « beat repeat » en fin de phrase. Chaque version est unique.":
        "Cuts the song into 4-bar loops and rebuilds it like a DJ: strong parts are doubled, dips shortened, with "
        "“beat repeats” at phrase ends. Every version is unique.",
    "Donne un côté « unplugged » : basses et batterie atténuées (attaques adoucies), son plus chaud et plus intime, "
    "réverbe de petite salle.":
        "Gives an “unplugged” feel: softer bass and drums (gentler attacks), warmer and more intimate sound, "
        "small-room reverb.",
    "Effet « muffled » : la musique semble venir de sous l'eau, d'une autre pièce, de la fête d'à côté ou de la "
    "voiture voisine. Option pour revenir au son normal au refrain.":
        "“Muffled” effect: the music seems to come from underwater, another room, the party next door or the car next "
        "to you. Option to go back to normal sound at the chorus.",
    "Enchaîne automatiquement les titres en fondu enchaîné, comme un DJ : le suivant démarre pendant que le précédent "
    "s'efface. Durée du fondu réglable.":
        "Automatically crossfades between songs like a DJ: the next one starts while the previous one fades out. "
        "Adjustable fade length.",
    "Enlève la voix principale pendant que tu écoutes (graves et batterie conservés), avec un réglage de voix guide et "
    "de tonalité. Parfait avec le plugin Paroles.":
        "Removes the lead vocals while you listen (bass and drums kept), with guide-vocal and key settings. Perfect "
        "with the Lyrics plugin.",
    "Envoie la musique en direct vers une 2e sortie audio (ex. câble virtuel pour Discord) avec son propre volume, pan "
    "stéréo et mode mono, pendant que tu continues de l'entendre.":
        "Sends the music live to a 2nd audio output (e.g. a virtual cable for Discord) with its own volume, stereo "
        "pan and mono mode, while you keep hearing it.",
    "Fait sonner le morceau comme au téléphone, dans une vieille radio AM (grésillements, réglage qui dérive), un "
    "talkie-walkie ou un mégaphone.":
        "Makes the song sound like a phone call, an old AM radio (crackle, drifting tuning), a walkie-talkie or a "
        "megaphone.",
    "Joue le morceau à l'envers, ajoute l'effet « reverse reverb » (le son qui aspire avant chaque phrase) ou inverse "
    "un passage toutes les quelques mesures, calé sur le rythme.":
        "Plays the song backwards, adds the “reverse reverb” effect (the sucking sound before each phrase) or reverses "
        "a passage every few bars, in time.",
    "La musique ne s'arrête jamais : à la fin de la file d'attente, ajoute des sons proches de celui qui joue (même "
    "artiste, mêmes playlists, tempo / tonalité compatibles).":
        "The music never stops: at the end of the queue, adds songs close to the one playing (same artist, same "
        "playlists, compatible tempo / key).",
    "La tonalité monte d'un cran à chaque refrain (le fameux « key change » du dernier refrain), sans changer le "
    "tempo.":
        "The key goes up a step at each chorus (the famous last-chorus “key change”), without changing the tempo.",
    "Lecture/pause, suivant, précédent, volume et « j'aime » depuis n'importe quel programme, même en jeu, avec des "
    "raccourcis clavier globaux.":
        "Play/pause, next, previous, volume and “like” from any program, even in-game, with global keyboard shortcuts.",
    "Met les sons au même volume perçu (LUFS, comme Spotify / YouTube). Applique-le à toute la bibliothèque en "
    "remplaçant les originaux pour ne plus jamais toucher au volume.":
        "Brings songs to the same perceived loudness (LUFS, like Spotify / YouTube). Apply it to the whole library, "
        "replacing the originals, to never touch the volume again.",
    "Partage ta musique en synchro avec ton téléphone ou les appareils de ton Wi-Fi : ils ouvrent un lien dans leur "
    "navigateur et entendent la même chose que toi, au même moment.":
        "Shares your music in sync with your phone or devices on your Wi-Fi: they open a link in their browser and "
        "hear the same thing as you, at the same time.",
    "Petite fenêtre toujours visible par-dessus les autres programmes (pochette, titre, lecture, suivant, j'aime), "
    "déplaçable où tu veux. Peut s'ouvrir tout seul quand tu réduis 4tafy.":
        "Small always-on-top window (cover, title, play, next, like) you can move anywhere. Can open by itself when "
        "you minimize 4tafy.",
    "Pose un beat drill ou trap sous le morceau : charleys avec roulements, 808 qui glisse entre les notes de la "
    "tonalité, kick syncopé et caisse claire en demi-temps, vers 140 BPM.":
        "Puts a drill or trap beat under the song: rolling hi-hats, an 808 sliding between the notes of the key, "
        "syncopated kick and half-time snare, around 140 BPM.",
    "Ralentit le son (plus grave, plus planant), ajoute une grande réverbe et un léger grain. Le style « slowed + "
    "reverb » de TikTok en un clic.":
        "Slows the song down (deeper, dreamier), adds a big reverb and light grain. TikTok's “slowed + reverb” style in "
        "one click.",
    "Remplace les pochettes floues ou rectangulaires (miniatures YouTube) par les vraies pochettes d'album en 1000 × "
    "1000, pour toute la bibliothèque ou une playlist.":
        "Replaces blurry or rectangular covers (YouTube thumbnails) with the real 1000 × 1000 album covers, for the "
        "whole library or a playlist.",
    "Retire les blancs au début et à la fin des sons et peut raccourcir les longs silences au milieu. Applique-le à "
    "toute une playlist pour des enchaînements sans trou.":
        "Removes silence at the start and end of songs and can shorten long silences in the middle. Apply it to a "
        "whole playlist for gapless transitions.",
    "Retrouve automatiquement le bon artiste, titre, album, année et genre de tes sons (catalogue public iTunes) et "
    "corrige ceux que tu coches, pochette HD comprise.":
        "Automatically finds the right artist, title, album, year and genre of your songs (public iTunes catalog) and "
        "fixes the ones you tick, HD cover included.",
    "Spectre animé synchronisé avec la musique, aux couleurs de ton thème : barres, ondes ou cercle, en fenêtre ou en "
    "plein écran.":
        "Animated spectrum synced with the music, in your theme's colors: bars, waves or circle, windowed or "
        "fullscreen.",
    "Superpose deux sons calés sur le même tempo et la même tonalité, ou mélange la voix de l'un avec l'instrumental "
    "de l'autre.":
        "Layers two songs matched to the same tempo and key, or mixes the vocals of one with the instrumental of the "
        "other.",
    "Te réveille avec la playlist de ton choix à l'heure voulue, certains jours seulement, avec un volume qui monte "
    "progressivement.":
        "Wakes you up with the playlist of your choice at the time you want, only on certain days, with a gradually "
        "rising volume.",
    "Transforme un son en bass house : kick 4/4, basse « wobble » dans la tonalité du morceau, clap, charleys ouverts "
    "et sidechain, vers 125 BPM.":
        "Turns a song into bass house: 4/4 kick, in-key “wobble” bass, clap, open hi-hats and sidechain, around 125 BPM.",
    "Transforme un son en drift phonk : voix ralentie, cowbell mélodique dans la tonalité du morceau, 808 saturée, "
    "clap, charleys et sidechain.":
        "Turns a song into drift phonk: slowed vocals, melodic in-key cowbell, distorted 808, clap, hi-hats and "
        "sidechain.",
    "Transforme un son en hardtekk : tempo accéléré (~170 BPM), gros kicks distordus sur chaque temps, basse en "
    "contretemps, hi-hats, clap et sidechain qui fait pomper le morceau.":
        "Turns a song into hardtekk: sped-up tempo (~170 BPM), big distorted kicks on every beat, offbeat bass, "
        "hi-hats, clap and pumping sidechain.",
    "Transforme un son en jersey club : rafales de kicks typiques, grincements « de lit », clap et voix accélérée, "
    "vers 140 BPM. Le style des remix TikTok.":
        "Turns a song into jersey club: typical kick bursts, “bed squeak” sounds, clap and sped-up vocals, around "
        "140 BPM. The TikTok remix style.",
    "Transforme un son en lo-fi : légèrement ralenti, filtré et chaud, craquements de vinyle, flottement de vitesse "
    "comme une vieille cassette, ambiance feutrée.":
        "Turns a song into lo-fi: slightly slowed, filtered and warm, vinyl crackle, old-cassette wow and flutter, "
        "cozy mood.",
    "Trouve automatiquement le passage le plus accrocheur (souvent le refrain) et en fait un extrait de 15 à 60 s, "
    "calé sur les mesures, avec fondus. Idéal pour un statut, une story ou une sonnerie.":
        "Automatically finds the catchiest part (often the chorus) and makes a 15 to 60 s clip, aligned on bars, "
        "with fades. Great for a status, a story or a ringtone.",
    "Trouve la tonalité (et son code Camelot) et le BPM d'un son ou de toute la bibliothèque, et liste les sons "
    "compatibles pour un mashup.":
        "Finds the key (and its Camelot code) and BPM of a song or the whole library, and lists compatible songs for a "
        "mashup.",
    "Trouve les sons en double dans la bibliothèque (même titre écrit autrement, même lien, ou même audio) et garde le "
    "meilleur en un clic.":
        "Finds duplicate songs in the library (same title written differently, same link, or same audio) and keeps "
        "the best one in one click.",
    "Écoute comme si tu étais dans une salle de concert, un stade ou un club, ou avec un son 3D élargi au casque. En "
    "direct, sur tous tes sons.":
        "Listen as if you were in a concert hall, a stadium or a club, or with widened 3D sound on headphones. Live, "
        "on all your songs.",
    "Égaliseur 6 bandes appliqué en direct à tout ce que tu écoutes (sans créer de fichier), avec préréglages et "
    "protection anti-saturation.":
        "6-band equalizer applied live to everything you listen to (without creating files), with presets and "
        "clipping protection.",
    # réglages, panneaux, messages
    "Activer l'égaliseur en direct": "Enable live equalizer",
    "Activer la radio auto (la musique continue après la fin de la file)":
        "Enable auto radio (music keeps going after the queue ends)",
    "Activer la spatialisation": "Enable spatialization", "Activer le karaoké (enlever la voix)": "Enable karaoke (remove vocals)",
    "Activer le retour son": "Enable sound return", "Activer le réveil": "Enable alarm",
    "Activer les notifications et l'icône près de l'horloge": "Enable notifications and the icon next to the clock",
    "Activer les raccourcis globaux": "Enable global shortcuts", "Adoucir la batterie": "Soften the drums",
    "Afficher ce que j'écoute sur mon profil Discord": "Show what I'm listening to on my Discord profile",
    "Afficher le mini-lecteur": "Show mini player", "Analyser toute la bibliothèque": "Analyze the whole library",
    "Annuler le minuteur": "Cancel timer", "Année / genre": "Year / genre", "Application ID": "Application ID",
    "Appliquer les corrections cochées": "Apply ticked fixes", "Artistes les plus écoutés": "Most played artists",
    "Attention : le retour part vers ta sortie actuelle (tu entendras le son en double)":
        "Warning: the return goes to your current output (you'll hear the sound twice)",
    "Aucun doublon trouvé 🎉": "No duplicates found 🎉", "Aucun minuteur en cours.": "No timer running.",
    "Aucun silence assez long trouvé : baisse le silence minimum ou monte le seuil.":
        "No long enough silence found: lower the minimum silence or raise the threshold.",
    "Aucun son compatible analysé — lance « Analyser toute la bibliothèque ».":
        "No compatible song analyzed — run “Analyze the whole library”.",
    "Aucune musique en cours": "No music playing", "Aucune sortie audio trouvée.": "No audio output found.",
    "Basse en contretemps": "Offbeat bass", "Beat repeat en fin de phrase": "Beat repeat at phrase end",
    "Bonne nuit 🌙 — lecture mise en pause.": "Good night 🌙 — playback paused.",
    "Caler le tempo du 2e son sur le 1er": "Match the 2nd song's tempo to the 1st", "Chaleur (filtre)": "Warmth (filter)",
    "Change le lien : les anciens liens ne marchent plus": "Changes the link: old links stop working",
    "Charleys (roulements)": "Hi-hats (rolls)", "Chercher les bonnes infos": "Find the right info",
    "Chercher les doublons": "Find duplicates", "Choisis un son puis clique sur « Analyser ».": "Pick a song then click “Analyze”.",
    "Clap + charleys": "Clap + hi-hats", "Coche au moins un jour.": "Tick at least one day.",
    "Coche au moins une correction": "Tick at least one fix",
    "Colle d'abord l'Application ID de ton application Discord (que des chiffres).":
        "First paste the Application ID of your Discord application (digits only).",
    "Copier le lien": "Copy link", "Couper les kicks dans les passages calmes": "Cut kicks in quiet parts",
    "Couper toutes les": "Cut every", "Craquements vinyle": "Vinyl crackle", "Dembow (kick + caisse claire)": "Dembow (kick + snare)",
    "Distance de la scène": "Distance from the stage", "Distorsion du kick": "Kick distortion",
    "Dosage de la reverse reverb": "Reverse reverb amount",
    "Double-clic / F : plein écran • M : changer de style • Espace : pause • Échap : fermer":
        "Double-click / F: fullscreen • M: change style • Space: pause • Esc: close",
    "Durée de l'extrait": "Clip length", "Durée du fondu": "Fade length", "Durée minimale d'un titre": "Minimum track length",
    "Débit MP3": "MP3 bitrate", "Décalage": "Offset", "Découpage…": "Splitting…",
    "Découper et créer la playlist": "Split and create the playlist",
    "Déplace-le en le faisant glisser. Double-clic dessus pour revenir dans 4tafy.":
        "Drag it to move it. Double-click it to go back to 4tafy.",
    "Enchaînement terminé.": "Transition done.", "Enchaîner les titres en fondu (mode DJ)": "Crossfade between songs (DJ mode)",
    "Envoie un bip de 2 secondes dans le retour, même sans musique": "Sends a 2-second beep into the return, even without music",
    "Envoyer vers": "Send to", "Envoyé par 4tafy": "Sent by 4tafy", "Fenêtre flottante": "Floating window",
    "Fenêtre flottante toujours au premier plan": "Floating window always on top", "Flottement cassette": "Cassette wobble",
    "Fonctionne avec les playlists, la file d'attente et « Répéter tout ». Ignoré en « Répéter ce titre » et quand un "
    "plugin joue lui-même le son (égaliseur en direct).":
        "Works with playlists, the queue and “Repeat all”. Ignored in “Repeat this song” and when a plugin plays the "
        "sound itself (live equalizer).",
    "Force de la séparation": "Separation strength", "Fréquence des aigus": "Treble frequency",
    "Fréquence des graves": "Bass frequency", "Garder la tonalité (sinon voix aiguës)": "Keep the key (otherwise high-pitched vocals)",
    "Garder la tonalité d'origine": "Keep the original key",
    "Garder la tonalité d'origine (sinon voix plus aiguë)": "Keep the original key (otherwise higher vocals)",
    "Garder le meilleur de chaque groupe, supprimer les autres": "Keep the best of each group, delete the others",
    "Garder les graves sous": "Keep bass below", "Grain vinyle": "Vinyl grain", "Graves en plus": "Extra bass",
    "Hauteur du kick": "Kick pitch",
    "Ignorer les versions Studio / plugins (ce ne sont pas des doublons)": "Ignore Studio / plugin versions (they're not duplicates)",
    "Inclure les versions Studio / plugins": "Include Studio / plugin versions",
    "Instru du 1er + voix du 2e": "1st's instrumental + 2nd's vocals", "Instrumental (karaoké)": "Instrumental (karaoke)",
    "Kick + caisse claire": "Kick + snare",
    "L'afficher automatiquement quand 4tafy est réduit (et le cacher au retour)":
        "Show it automatically when 4tafy is minimized (and hide it when back)",
    "L'écoute est comptée tant que ce plugin est activé, même sans ouvrir cette page.":
        "Listening is counted as long as this plugin is enabled, even without opening this page.",
    "La zone de notification n'est pas disponible sur ce système.": "The notification area isn't available on this system.",
    "Lance une musique (ou clique sur « Son de test ») pour vérifier que le son arrive.":
        "Play some music (or click “Test sound”) to check that the sound arrives.",
    "Lance une musique : le visualiseur suit exactement ce que tu entends. Raccourcis dans la fenêtre : double-clic ou "
    "F (plein écran), M (style), Espace (pause), Échap (fermer).":
        "Play some music: the visualizer follows exactly what you hear. Window shortcuts: double-click or F "
        "(fullscreen), M (style), Space (pause), Esc (close).",
    "Lance une musique pour voir ses paroles.": "Play a song to see its lyrics.", "Largeur 3D": "3D width",
    "Le lien apparaîtra ici une fois le partage activé": "The link will appear here once sharing is on",
    "Le son passe par le moteur de 4tafy pendant que l'égaliseur est actif (le volume et la pause du lecteur "
    "fonctionnent normalement). Le limiteur évite toute saturation quand tu montes les graves.":
        "The sound goes through 4tafy's engine while the equalizer is on (the player's volume and pause work "
        "normally). The limiter prevents clipping when you boost the bass.",
    "Le son « s'ouvre » au passage le plus fort (refrain)": "The sound “opens up” at the loudest part (chorus)",
    "Le style de DJ Screw : morceau très ralenti et grave, avec des passages « hachés » (répétés, bégayés) calés sur le "
    "rythme.":
        "DJ Screw's style: a very slowed-down, deep song with “chopped” parts (repeated, stuttered) in time with the "
        "beat.",
    "Les pochettes viennent du catalogue public d'iTunes.": "Covers come from the public iTunes catalog.",
    "Les raccourcis globaux ne sont disponibles que sous Windows.": "Global shortcuts are only available on Windows.",
    "Lien copié": "Link copied", "Longueur de l'intro bouclée": "Looped intro length", "Longueur de la montée": "Build-up length",
    "Marche le mieux sur les sons où la voix est au centre (la grande majorité des morceaux pop, rap, rock). Les "
    "réverbes larges de la voix peuvent rester légèrement audibles.":
        "Works best on songs with centered vocals (the vast majority of pop, rap and rock songs). Wide vocal reverbs "
        "may remain slightly audible.",
    "Marge gardée": "Margin kept",
    "Meilleur rendu au casque. Le volume et la pause du lecteur fonctionnent normalement.":
        "Best on headphones. The player's volume and pause work normally.",
    "Mettre au même volume (-14 LUFS)": "Same loudness (-14 LUFS)",
    "Minuteur : pause à la fin du titre en cours": "Timer: pause at the end of the current song",
    "Minuteur annulé.": "Timer cancelled.",
    "Mono (le pan est alors désactivé : tout le monde entend tout le morceau)":
        "Mono (pan is then disabled: everyone hears the whole song)",
    "Montée du volume": "Volume ramp-up", "Montée à chaque refrain": "Rise at each chorus", "Mélange": "Mix", "Méthode": "Method",
    "Ne plus entendre la musique chez moi (seulement sur Discord)": "Don't hear the music here (only on Discord)",
    "Nettoyage terminé.": "Cleanup done.", "Nettoyer les basses d'origine": "Clean up the original bass",
    "Nightcore (plus aigu)": "Nightcore (higher)", "Nombre de paliers maximum": "Maximum number of steps",
    "Note de la basse": "Bass note", "Notifier à chaque nouveau son": "Notify for each new song", "Nouvelle clé": "New key",
    "Optimisé pour Discord : volume fort et constant, son plus dense (recommandé)":
        "Optimized for Discord: loud and steady volume, denser sound (recommended)",
    "Ordre aléatoire": "Random order", "Ouvrir 4tafy": "Open 4tafy", "Ouvrir en plein écran": "Open fullscreen",
    "Ouvrir le portail Discord": "Open the Discord portal", "Ouvrir le visualiseur": "Open the visualizer",
    "Pan stéréo du retour": "Return stereo pan",
    "Paroles fournies par LRCLIB (base libre et collaborative).": "Lyrics provided by LRCLIB (free, community database).",
    "Partage actif. Ouvre le lien sur ton téléphone (même Wi-Fi), puis appuie sur « Rejoindre l'écoute ».":
        "Sharing on. Open the link on your phone (same Wi-Fi), then tap “Join the session”.",
    "Partager mon écoute sur le réseau local": "Share my listening on the local network", "Pas encore analysé.": "Not analyzed yet.",
    "Passage inversé toutes les": "Reversed passage every",
    "Place le son du retour à gauche ou à droite": "Puts the return sound left or right", "Plafond des crêtes": "Peak ceiling",
    "Pour Discord : installe un câble audio virtuel (ex. « VB-Audio Virtual Cable », gratuit), choisis « CABLE Input » "
    "ci-dessous, puis dans Discord → Paramètres → Voix et vidéo, mets « CABLE Output » comme périphérique d'entrée.":
        "For Discord: install a virtual audio cable (e.g. the free “VB-Audio Virtual Cable”), choose “CABLE Input” "
        "below, then in Discord → Settings → Voice & Video, set “CABLE Output” as the input device.",
    "Proposition (catalogue iTunes)": "Suggestion (iTunes catalog)", "Protéger contre la saturation": "Protect against clipping",
    "Préréglage": "Preset", "Présence / clarté des voix": "Presence / vocal clarity", "Punch (compression)": "Punch (compression)",
    "Période": "Period", "Qualité réelle": "Real quality", "Quantité de salle": "Room amount",
    "Raccourcir aussi les longs silences au milieu": "Also shorten long silences in the middle",
    "Raccourcis actifs partout sur le PC.": "Shortcuts active everywhere on the PC.", "Rafales de kicks": "Kick bursts",
    "Rechercher à nouveau": "Search again", "Rejouer le refrain": "Replay the chorus",
    "Remplacer aussi la pochette par la version HD": "Also replace the cover with the HD version",
    "Renfort des sub-basses (≈ 45 Hz)": "Sub-bass boost (≈ 45 Hz)", "Retirer les basses": "Remove the bass",
    "Retour son désactivé.": "Sound return off.", "Reçu par Discord": "Received by Discord",
    "Reçu par Discord (non mesurable)": "Received by Discord (not measurable)",
    "Rien pour l'instant : lance un son !": "Nothing yet: play a song!", "Roulement de caisse claire": "Snare roll",
    "Récupérer les pochettes HD": "Get HD covers", "Répétitions de l'intro": "Intro repeats",
    "Répétitions de la fin": "Outro repeats", "Réveil : aucun son dans la bibliothèque": "Alarm: no songs in the library",
    "Réveil désactivé.": "Alarm off.", "Réverbe": "Reverb", "Salle (réverbe)": "Room (reverb)",
    "Sans silences": "Without silences", "Saturation de la 808": "808 saturation", "Seuil du silence": "Silence threshold",
    "Seulement au dernier refrain": "Only at the last chorus",
    "Seulement les pochettes floues ou rectangulaires": "Only blurry or rectangular covers",
    "Seulement les sons sans album": "Only songs without an album",
    "Seulement quand 4tafy n'est pas au premier plan": "Only when 4tafy isn't in the foreground",
    "Seulement sur l'intro (puis le vrai son revient)": "Only on the intro (then the real sound comes back)",
    "Sidechain (pompage)": "Sidechain (pumping)", "Silence avant le drop": "Silence before the drop",
    "Silence maximum au milieu": "Maximum silence in the middle",
    "Silence minimum entre deux titres": "Minimum silence between two tracks", "Son de test": "Test sound",
    "Son précédent": "Previous song", "Son suivant": "Next song", "Son à découper": "Song to split",
    "Sons ajoutés à chaque fois": "Songs added each time",
    "Sons compatibles pour un mashup (tonalité voisine et tempo proche) :":
        "Songs compatible for a mashup (nearby key and close tempo):",
    "Sons les plus écoutés": "Most played songs", "Sped up (tonalité gardée)": "Sped up (key kept)",
    "Statut désactivé.": "Status off.", "Superposer les deux": "Layer both", "Suppression de la voix": "Vocal removal",
    "Tempo cible": "Target tempo", "Tester maintenant": "Test now", "Touches à maintenir": "Keys to hold",
    "Toute la bibliothèque est déjà analysée": "The whole library is already analyzed",
    "Toutes les pochettes sont déjà en bonne qualité 👌": "All covers are already good quality 👌",
    "Transposer le 2e son dans la tonalité du 1er": "Transpose the 2nd song into the 1st's key", "Téléphone": "Phone",
    "Variante n°": "Variant #", "Voix (a cappella)": "Vocals (a cappella)",
    "Voix du 1er + instru du 2e": "1st's vocals + 2nd's instrumental",
    "Voix guide (on l'entend un peu)": "Guide vocals (slightly audible)", "Volume du kick": "Kick volume",
    "Volume du retour": "Return volume", "Volume final": "Final volume", "Volume perçu": "Perceived loudness",
    "aucune correspondance sûre": "no reliable match", "ex. 1234567890123456789": "e.g. 1234567890123456789",
    "immédiat": "immediate", "qualité faible": "low quality", "recherche…": "searching…", "saturé": "clipped",
    "très compressé": "heavily compressed", "très faible": "very low",
    "À la fin du titre en cours": "At the end of the current song",
    "Énergie (garder les passages forts)": "Energy (keep the strong parts)",
    "Équilibre 1er ↔ 2e son": "Balance 1st ↔ 2nd song",
    "— (déjà pris par un autre programme)": "— (already taken by another program)", "⏰ Réveil !": "⏰ Wake up!",
    "ℹ Le vocal Discord transmet ton micro en MONO : le pan n'est pas entendu par tes amis en vocal. Il fonctionne en "
    "partage d'écran (Go Live, stéréo) ou si tu écoutes le câble.":
        "ℹ Discord voice sends your mic in MONO: your friends in voice won't hear the pan. It works in screen share "
        "(Go Live, stereo) or if you listen to the cable.",
    "4tafy envoie le son mais rien n'arrive au bout du câble : dans Windows (Paramètres → Son), vérifie que « CABLE "
    "Input » et « CABLE Output » sont activés, puis clique sur Actualiser.":
        "4tafy sends the sound but nothing reaches the end of the cable: in Windows (Settings → Sound), check that "
        "“CABLE Input” and “CABLE Output” are enabled, then click Refresh.",
    "Toute personne connectée au même Wi-Fi et qui a le lien peut écouter. Active-le seulement chez toi, et clique "
    "« Nouvelle clé » pour couper l'accès à un ancien lien. Windows peut demander d'autoriser 4tafy dans le pare-feu : "
    "choisis « Réseaux privés » uniquement.":
        "Anyone on the same Wi-Fi with the link can listen. Only turn it on at home, and click “New key” to cut "
        "access to an old link. Windows may ask to allow 4tafy through the firewall: choose “Private networks” only.",
    "Le son arrive bien sur le câble. Si tes amis n'entendent rien, c'est un réglage de Discord (voir ci-dessous).":
        "The sound does reach the cable. If your friends hear nothing, it's a Discord setting (see below).",
    "bon": "good", "Baisser le volume": "Volume down", "Monter le volume": "Volume up", "Lecture / pause": "Play / pause",
    "Cathédrale": "Cathedral", "Salle de concert": "Concert hall", "Électro / club": "Electro / club",
    "Depuis le début": "From the start",
    "Monte les basses pour plus de puissance, les aigus pour plus de clarté.":
        "Boost the bass for more power, the treble for more clarity.",
    "Privilégier le même artiste": "Prefer the same artist",
    "Privilégier les sons des mêmes playlists": "Prefer songs from the same playlists",
    "Privilégier les titres likés": "Prefer liked songs", "Sur les silences": "On silences",
    "Toutes les X minutes": "Every X minutes",
    "Tempo et tonalité compatibles (sons analysés par « Détecteur de tonalité »)":
        "Compatible tempo and key (songs analyzed by “Key detector”)",
    "intégré": "built-in", "4tafy — Paroles": "4tafy — Lyrics", "4tafy — Visualiseur": "4tafy — Visualizer",
    "4tafy — mini-lecteur": "4tafy — mini player",
    "<b>Si tes amis n'entendent rien sur Discord</b> (Paramètres → Voix et vidéo) :<br>• <b>Suppression du bruit : "
    "Aucune</b> (Krisp efface la musique, il la prend pour du bruit)<br>• Désactive « Annulation de l'écho » et "
    "« Contrôle automatique du gain »<br>• Sensibilité d'entrée : décoche « Déterminer automatiquement » et baisse le "
    "seuil au minimum<br>• Tu ne t'entends jamais toi-même sur Discord : utilise « Vérifions ça » (test du micro) ou "
    "demande à un ami":
        "<b>If your friends hear nothing on Discord</b> (Settings → Voice & Video):<br>• <b>Noise suppression: "
        "None</b> (Krisp erases the music, thinking it's noise)<br>• Turn off “Echo cancellation” and “Automatic gain "
        "control”<br>• Input sensitivity: untick “Automatically determine” and lower the threshold to the minimum<br>• "
        "You never hear yourself on Discord: use “Let's check” (mic test) or ask a friend",
    "1. Ouvre discord.com/developers/applications → « New Application » → nomme-la <b>4tafy</b>.<br>2. Copie "
    "l'<b>Application ID</b> et colle-le ci-dessous.<br>3. Dans Discord : Paramètres → Confidentialité de l'activité → "
    "active le partage de ton activité.":
        "1. Open discord.com/developers/applications → “New Application” → name it <b>4tafy</b>.<br>2. Copy the "
        "<b>Application ID</b> and paste it below.<br>3. In Discord: Settings → Activity Privacy → turn on activity "
        "sharing.",
    # textes à parties variables
    "F:4tafy : {}": "4tafy: {}", "F:Analyse de {} sons…": "Analyzing {} songs…",
    "F:Analyse terminée ({} son(s)).": "Analysis done ({} song(s)).",
    "F:Baisser le son en douceur pendant les {} dernières secondes": "Gently lower the volume during the last {} seconds",
    "F:Comparaison… {}/{}": "Comparing… {}/{}",
    "F:Discord : {}. Lance l'application Discord de bureau (le statut réessaiera tout seul).":
        "Discord: {}. Start the Discord desktop app (the status will retry by itself).",
    "F:Envoi vers « {} » ({}) : {}": "Sending to “{}” ({}): {}", "F:Fondu vers « {} »…": "Fading to “{}”…",
    "F:Impossible d'ouvrir le port {} ({}). Choisis un autre port.": "Couldn't open port {} ({}). Choose another port.",
    "F:Minuteur : pause dans {} min": "Timer: pause in {} min", "F:Partie {} : {} → {}  ({})": "Part {}: {} → {}  ({})",
    "F:Pause dans {}:{}": "Pause in {}:{}", "F:Playlist « {} » créée ({} morceaux)": "Playlist “{}” created ({} tracks)",
    "F:Prochain réveil : {} à {}. Laisse le PC allumé (pas en veille) et 4tafy ouvert.":
        "Next alarm: {} at {}. Leave the PC on (not asleep) and 4tafy open.",
    "F:Préparation du retour : {}…": "Preparing the return: {}…",
    "F:Prêt — envoi vers « {} » dès que tu lances une musique.": "Ready — sending to “{}” as soon as you play music.",
    "F:Recherche de {} son(s)…": "Searching {} song(s)…",
    "F:Recherche terminée : {} proposition(s) sur {} son(s).": "Search done: {} suggestion(s) for {} song(s).",
    "F:Reçu par Discord ({})": "Received by Discord ({})", "F:Son illisible : {}": "Unreadable song: {}",
    "F:Supprimer {} son(s) en double ?\nLe meilleur exemplaire de chaque groupe est gardé (et reste dans tes "
    "playlists).":
        "Delete {} duplicate song(s)?\nThe best copy of each group is kept (and stays in your playlists).",
    "F:{} d'écoute": "{} of listening", "F:{} doublon(s) supprimé(s)": "{} duplicate(s) deleted",
    "F:{} groupe(s) de doublons, {} son(s) en trop.": "{} duplicate group(s), {} extra song(s).",
    "F:{} morceau(x) trouvé(s).": "{} track(s) found.",
    "F:{} morceaux créés dans la playlist « {} ».": "{} tracks created in the playlist “{}”.",
    "F:{} passage(s)": "{} passage(s)", "F:{} pochette(s) HD": "{} HD cover(s)",
    "F:{} pochette(s) remplacée(s) par la version HD.": "{} cover(s) replaced with the HD version.",
    "F:{} son(s) corrigé(s)": "{} song(s) fixed", "F:Statut affiché sur Discord : {}": "Status shown on Discord: {}",
    "F:{} demi-ton(s)": "{} semitone(s)", "F:Radio : ajouté {}": "Radio: added {}",
})

EN.update({
    "Actualiser": "Refresh", "Actuellement": "Currently", "Analyser": "Analyze", "Appliquer": "Apply",
    "Chaleur": "Warmth", "Lieu": "Place", "Heure": "Time", "Jours": "Days", "J'aime / je n'aime plus": "Like / unlike",
    "Lun": "Mon", "Mar": "Tue", "Mer": "Wed", "Jeu": "Thu", "Ven": "Fri", "Sam": "Sat", "Dim": "Sun",
    "en direct": "live", "outil": "tool", "transformer": "transform", "Aigus (12 kHz)": "Treble (12 kHz)",
    "Basses (120 Hz)": "Bass (120 Hz)", "Sub-basses (40 Hz)": "Sub-bass (40 Hz)",
    "Sub-basses\n40 Hz": "Sub-bass\n40 Hz", "Basses\n120 Hz": "Bass\n120 Hz", "Aigus\n12k Hz": "Treble\n12k Hz",
    "F:v{} • par {}": "v{} • by {}", "F:par {}": "by {}", "F:{} + Espace": "{} + Space",
})

EN.update({
    # ---------------------------------------------------------------- 1.06 : Nouveautés
    "Nouveautés": "What's new", "DANS CETTE VERSION": "IN THIS VERSION",
    "Page Artiste": "Artist page",
    "Clique sur le nom d'un artiste (liste des titres, lecteur, paroles, recherche en ligne) : tous ses sons de ta "
    "bibliothèque, et ses titres populaires à ajouter en un clic.":
        "Click an artist's name (song list, player, lyrics, online search): all their songs from your library, "
        "and their popular songs to add in one click.",
    "Ce bouton liste ce qui change à chaque mise à jour. Un point s'allume quand il y a du nouveau.":
        "This button lists what changes in each update. A dot lights up when there's something new.",
    "Pack de thèmes n° 2": "Theme pack #2",
    "24 nouveaux thèmes à télécharger avec la mise à jour : Aurore boréale, Cyberpunk, Marbre & Or, Pixel rétro… "
    "Personnaliser → Mes thèmes → Charger un pack de thèmes.":
        "24 new themes to download with the update: Northern lights, Cyberpunk, Marble & Gold, Retro pixel… "
        "Personalize → My themes → Load a theme pack.",
    "Nouvel écran des paroles": "New lyrics screen",
    "Pochette ronde qui bouge avec la musique, commandes de lecture et paroles karaoké à côté, sur un fond aux "
    "couleurs de la pochette.":
        "Round cover that moves with the music, playback controls and karaoke lyrics next to it, on a background "
        "in the cover's colors.",
    "Son sans perte (FLAC)": "Lossless sound (FLAC)",
    "Les sons créés (Studio, 8D, plugins, fusions) sont enregistrés en FLAC : qualité maximale, plus léger que le "
    "WAV.":
        "Created sounds (Studio, 8D, plugins, merges) are saved as FLAC: maximum quality, lighter than WAV.",
    "Interface en anglais": "English interface",
    "Paramètres → Langue : toute l'interface passe en anglais.": "Settings → Language: the whole interface "
                                                                   "switches to English.",
    # ---------------------------------------------------------------- 1.06 : page Artiste
    "Artiste": "Artist", "ARTISTE": "ARTIST", "Voir l'artiste": "Go to artist",
    "Dans ta bibliothèque": "In your library", "Titres populaires": "Popular songs", "Afficher plus": "Show more",
    "Recherche sur Deezer…": "Searching Deezer…",
    "Les plus écoutés sur Deezer • « Ajouter » télécharge le son dans ta bibliothèque":
        "Most played on Deezer • “Add” downloads the song to your library",
    "Aucun son de cet artiste dans ta bibliothèque pour l'instant : ajoute-en depuis ses titres populaires "
    "ci-dessous.": "No songs by this artist in your library yet: add some from their popular songs below.",
    "F:{} fans sur Deezer": "{} fans on Deezer",
    "F:« {} » n'a pas été trouvé sur Deezer : seuls tes sons sont affichés.":
        "“{}” wasn't found on Deezer: only your songs are shown.",
    "F:Impossible de charger les titres populaires : {}": "Couldn't load popular songs: {}",
})

EN.update({
    # ---------------------------------------------------------------- 1.07
    "Nouvelles sorties de tes artistes": "New releases from your artists",
    "Sortis ces deux derniers mois, d'après Deezer • « Ajouter » le télécharge dans ta bibliothèque":
        "Released in the last two months, according to Deezer • “Add” downloads it to your library",
    "F:{} • aujourd'hui": "{} • today", "F:{} • hier": "{} • yesterday",
    "F:{} • il y a {} jours": "{} • {} days ago", "F:{} • il y a {} semaines": "{} • {} weeks ago",
    "Cherche dans les titres, les artistes, les albums… et les paroles":
        "Searches titles, artists, albums… and lyrics",
    "4tafy dans Windows": "4tafy in Windows",
    "Sur l'accueil : les sons sortis ces deux derniers mois par les artistes que tu écoutes le plus, à ajouter en "
    "un clic.": "On Home: songs released in the last two months by the artists you listen to most, to add in one "
                "click.",
    "Le son en cours s'affiche dans le panneau multimédia de Windows (touches de volume) et sur l'écran de "
    "verrouillage. Les touches multimédia du clavier et les boutons du casque pilotent 4tafy, même réduit.":
        "The current song shows in the Windows media panel (volume keys) and on the lock screen. Keyboard media "
        "keys and headset buttons control 4tafy, even when minimized.",
    "Retrouver un son par ses paroles": "Find a song by its lyrics",
    "Tape une phrase entendue dans la recherche à gauche : le son apparaît avec la ligne trouvée. Les paroles se "
    "téléchargent toutes seules en arrière-plan.":
        "Type a line you heard in the search on the left: the song shows up with the matching line. Lyrics "
        "download by themselves in the background.",
})

EN.update({
    # ---------------------------------------------------------------- 1.08 : playlists en ligne
    "Rechercher un son ou une playlist…": "Search for a song or a playlist…",
    "Titre, artiste, playlist… : trouve des sons et des playlists que tu n'as pas encore et ajoute-les à 4tafy.\n"
    "Tu peux aussi coller un lien (YouTube, Spotify, Deezer…) puis appuyer sur Entrée.":
        "Title, artist, playlist…: find songs and playlists you don't have yet and add them to 4tafy.\n"
        "You can also paste a link (YouTube, Spotify, Deezer…) and press Enter.",
    "Sons": "Songs", "‹ Résultats": "‹ Results", "Importer la playlist": "Import playlist",
    "Import lancé": "Import started", "Voir les sons": "See songs",
    "Chargement des sons de la playlist…": "Loading the playlist's songs…",
    "F:Playlist « {} »": "Playlist “{}”", "F:{} titre{}": "{} song{}",
    "F:Import de « {} » lancé : {} sons dans une nouvelle playlist": "Importing “{}”: {} songs into a new playlist",
    # ---------------------------------------------------------------- 1.08 : égaliseur
    "Égaliseur": "Equalizer", "Égaliseur (activé)": "Equalizer (on)", "Remettre à zéro": "Reset",
    "Neutre": "Flat", "Bass boost": "Bass boost", "Graves + aigus (V)": "Bass + treble (V)",
    "Rap / trap": "Rap / trap", "Casque doux": "Soft headphones", "Petit haut-parleur": "Small speaker",
    "Médiums (1.5 kHz)": "Mids (1.5 kHz)",
    "En direct sur tout ce que tu écoutes, sans créer de fichier.\nDouble-clic sur un curseur = 0 dB.":
        "Live on everything you play, without creating a file.\nDouble-click a slider = 0 dB.",
    # ---------------------------------------------------------------- 1.08 : page Effets
    "Effets & outils": "Effects & tools", "Chercher…": "Search…", "Aucun résultat.": "No results.",
    "Vitesse": "Speed",
    "Transforme un son (slowed, sped up…), range ta bibliothèque, et active ce qui tourne pendant l'écoute "
    "(radio, minuteur, retour Discord…).":
        "Transform a song (slowed, sped up…), tidy up your library, and turn on what runs while you listen "
        "(radio, sleep timer, Discord sound feed…).",
    "Active-le (case « Activé ») pour l'utiliser.": "Turn it on (“On” box) to use it.",
    "F:Cette fonction n'a pas pu démarrer : {}": "This feature couldn't start: {}",
    # ---------------------------------------------------------------- 1.08 : Nouveautés
    "Rechercher des playlists": "Search playlists",
    "La recherche de l'accueil trouve aussi des playlists : ouvre-en une pour voir ses sons, ou importe-la entière "
    "en un clic. Les liens Deezer s'importent aussi.":
        "The Home search also finds playlists: open one to see its songs, or import all of it in one click. "
        "Deezer links can be imported too.",
    "Égaliseur en direct": "Live equalizer",
    "Nouveau bouton à côté du micro des paroles : 6 curseurs et des préréglages, appliqués à tout ce que tu "
    "écoutes.": "New button next to the lyrics mic: 6 sliders and presets, applied to everything you play.",
    "La page Plugins devient « Effets » : plus simple, 25 effets et outils gardés, plus d'installation de plugins.":
        "The Plugins page becomes “Effects”: simpler, 25 effects and tools kept, no more plugin installs.",
})

EN.update({
    # ---------------------------------------------------------------- 1.09 : mode scène
    "Mode scène": "Stage mode", "Mode scène (activé)": "Stage mode (on)", "Scène": "Stage",
    "Petite salle / bar": "Small venue / bar", "Club": "Club", "Arena": "Arena", "Stade": "Stadium",
    "Festival en plein air": "Open-air festival",
    "Clique ou glisse le point pour choisir ta place. Plus tu recules, plus la salle s'entend. Fait pour le casque.":
        "Click or drag the dot to pick your spot. The further back you go, the more you hear the room. Made for "
        "headphones.",
    "F:À {} m de la scène, {}": "{} m from the stage, {}", "F:Au premier rang, {}": "Front row, {}",
    "au centre": "in the middle", "un peu à gauche": "slightly to the left", "un peu à droite": "slightly to the right",
    "à gauche": "on the left", "à droite": "on the right",
    "Nouveau bouton à gauche de l'égaliseur : écoute tes sons comme en concert, du petit bar au stade. Choisis ta "
    "place sur le plan : devant la scène, au fond, sur le côté. Remplace la spatialisation 3D.":
        "New button left of the equalizer: hear your songs like at a concert, from a small bar to a stadium. Pick "
        "your spot on the map: in front of the stage, at the back, on the side. Replaces 3D spatialization.",
    # ---------------------------------------------------------------- 1.10 : son en direct
    "Son en direct plus stable": "Steadier live sound",
    "Avec le mode scène, l'égaliseur ou le karaoké en direct : plus de petits sauts ni de coupures, même quand "
    "l'appli travaille. Le début des sons n'est plus coupé et le son suivant est préparé à l'avance.":
        "With stage mode, the equalizer or live karaoke: no more tiny skips or dropouts, even while the app is "
        "busy. Songs no longer lose their first seconds, and the next song is prepared in advance.",
    # ---------------------------------------------------------------- 1.10 : Wrapped, reprise, glisser-déposer
    "Ton bilan": "Your recap", "F:Ton bilan {}": "Your {} recap",
    "4tafy Wrapped : ton année en musique, en une image à partager":
        "4tafy Wrapped: your year in music, as one image to share",
    "Ton année en musique, en une image à partager en story (Snap, Insta, Discord…).":
        "Your year in music, as one image to share in a story (Snap, Insta, Discord…).",
    "Année": "Year", "Enregistrer l'image": "Save image", "Copier l'image": "Copy image",
    "Ton année en musique": "Your year in music", "F:minutes d'écoute en {}": "minutes listened in {}",
    "F:Ton record : {} le {}": "Your record: {} on {}", "sons": "songs", "artistes": "artists",
    "jours d'écoute": "listening days", "écoutes": "plays", "TON SON DE L'ANNÉE": "YOUR SONG OF THE YEAR",
    "d'écoute": "listened", "Lance des sons pour remplir ton bilan !": "Play some songs to fill your recap!",
    "TOP ARTISTES": "TOP ARTISTS", "TOP SONS": "TOP SONGS",
    "d'après ton temps d'écoute": "based on your listening time", "estimé d'après tes écoutes": "estimated from your plays",
    "Pas encore d'écoutes cette année : lance des sons et reviens ici.":
        "No plays this year yet: play some songs and come back here.",
    "minutes écoutées": "minutes listened", "Artiste n°1": "Top artist", "Son n°1": "Top song",
    "Active « Statistiques d'écoute » (page Effets) pour un bilan au temps d'écoute près. En attendant, il est estimé "
    "d'après le nombre d'écoutes de chaque son.":
        "Turn on “Listening statistics” (Effects page) for a recap based on real listening time. Until then, it is "
        "estimated from how many times each song was played.",
    "Enregistrer ton bilan": "Save your recap", "Image PNG (*.png)": "PNG image (*.png)",
    "Image enregistrée": "Image saved", "Impossible d'enregistrer l'image ici": "Couldn't save the image here",
    "Image copiée : colle-la dans Discord, Snap…": "Image copied: paste it into Discord, Snap…",
    "Au lancement, reprendre où je m'étais arrêté (même son, même moment, même file)":
        "On launch, resume where I left off (same song, same moment, same queue)",
    "Ton année en musique en une image à partager en story : minutes d'écoute, ton son de l'année, tes top artistes "
    "et sons. Sur l'accueil : « Ton bilan ».":
        "Your year in music as one image to share in a story: minutes listened, your song of the year, your top "
        "artists and songs. On Home: “Your recap”.",
    "Reprendre où tu t'étais arrêté": "Resume where you left off",
    "Au lancement, 4tafy rouvre le son, le moment et la file d'attente d'avant, en pause. Réglable dans Paramètres.":
        "On launch, 4tafy reopens the previous song, moment and queue, paused. Can be changed in Settings.",
    "Glisser-déposer": "Drag and drop",
    # ---------------------------------------------------------------- 1.11 : paroles, qualité, suivre
    "Beaucoup plus de paroles": "Many more lyrics",
    "Recherche plus fine (titres « Studio », « Ultra Slowed »…), Genius en secours, et les versions Studio reprennent "
    "les paroles de l'original. Paroles sans minutage : « Caler les paroles » (Espace à chaque ligne). Introuvables : "
    "« Ajouter les paroles ».":
        "Smarter search (“Studio”, “Ultra Slowed” titles…), Genius as a backup, and Studio versions reuse the "
        "original's lyrics. Lyrics without timing: “Sync lyrics” (Space at each line). Not found: “Add lyrics”.",
    "Qualité audio au maximum": "Maximum audio quality",
    "Le son en direct (égaliseur, mode scène…) passe en 48 kHz et 32 bits flottants, sans conversion en plus. "
    "Paramètres → Qualité audio : « Améliorer » re-télécharge en Opus les sons pris avant en AAC 128 kb/s.":
        "Live sound (equalizer, stage mode…) now runs at 48 kHz in 32-bit float, with no extra conversion. "
        "Settings → Audio quality: “Upgrade” re-downloads in Opus the songs taken earlier in AAC 128 kb/s.",
    "Suivre des artistes": "Follow artists",
    # ---------------------------------------------------------------- 1.12 : sortie haute qualité
    "Sortie haute qualité": "High-quality output",
    "Tous les sons passent maintenant par la chaîne 4tafy (48 kHz, 32 bits flottants), même sans effet. Presque tous "
    "les sons décodés dépassent le maximum : à fort volume, ils ne saturent plus, les crêtes sont adoucies. Aux "
    "volumes normaux, rien n'est touché.":
        "Every song now goes through the 4tafy chain (48 kHz, 32-bit float), even without effects. Almost every "
        "decoded song goes over the maximum: at high volume they no longer distort, the peaks are smoothed. At "
        "normal volumes nothing is touched.",
    "Plus aucun clic": "No more clicks",
    "Pause, reprise et changement de son en fondu. Après une longue pause, la sortie son se ferme : le PC peut se "
    "mettre en veille.":
        "Pause, resume and song changes fade smoothly. After a long pause the audio output closes, so the PC can "
        "go to sleep.",
    "4tafy sur iPhone": "4tafy on iPhone",
    "Une app iPhone avec les mêmes fonctions (bibliothèque, paroles, égaliseur, mode scène, Studio). Installation et "
    "mises à jour automatiques avec SideStore ou AltStore : voir IPHONE.md sur GitHub.":
        "An iPhone app with the same features (library, lyrics, equalizer, stage mode, Studio). Install it and get "
        "automatic updates with SideStore or AltStore: see IPHONE.md on GitHub.",
    "Sortie haute qualité 4tafy (recommandé)": "4tafy high-quality output (recommended)",
    "Tous les sons passent par la chaîne de 4tafy : 48 kHz, 32 bits flottants, pas de saturation, fondus sans clic":
        "Every song goes through the 4tafy chain: 48 kHz, 32-bit float, no distortion, click-free fades",
    "Tous les sons passent par la chaîne de 4tafy, en 48 kHz et 32 bits flottants : pas de conversion en plus, et les "
    "crêtes qui dépassent le maximum (presque tous les sons décodés en ont) sont adoucies au lieu de saturer. Pause, "
    "reprise et changement de son se font en fondu, sans clic. Le volume agit avant tout traitement : aux volumes "
    "normaux, rien n'est touché.":
        "Every song goes through the 4tafy chain at 48 kHz in 32-bit float: no extra conversion, and peaks above "
        "the maximum (almost every decoded song has some) are smoothed instead of distorting. Pause, resume and "
        "song changes fade without clicks. Volume is applied before any processing: at normal volumes nothing is "
        "touched.",
    "Bouton « Suivre » sur la page d'un artiste : ses nouveaux sons passent en premier dans « Nouvelles sorties », et "
    "une notification te prévient quand il en sort un.":
        "“Follow” button on an artist's page: their new songs come first in “New releases”, and a notification "
        "tells you when they release one.",
    "Suivre": "Follow", "Suivi": "Following", "F:Tu suis {}": "You follow {}", "F:Tu ne suis plus {}": "You unfollowed {}",
    "Ses nouveaux sons passent en premier dans « Nouvelles sorties », et 4tafy te prévient quand il en sort un":
        "Their new songs come first in “New releases”, and 4tafy tells you when they release one",
    "Tes artistes suivis": "Artists you follow",
    "Sortis ces deux derniers mois chez les artistes que tu suis et ceux que tu écoutes le plus, d'après Deezer • "
    "« Ajouter » le télécharge dans ta bibliothèque":
        "Released in the last two months by the artists you follow and those you listen to most, from Deezer • "
        "“Add” downloads it to your library",
    "F:Nouveau son de {}": "New song by {}", "F:{} nouveaux sons de tes artistes": "{} new songs from your artists",
    "Caler les paroles": "Sync lyrics", "Ligne suivante": "Next line",
    "Ces paroles ne sont pas minutées : le son repart du début et tu appuies sur Espace au début de chaque ligne. "
    "Ensuite, le karaoké les suit mot à mot.":
        "These lyrics have no timing: the song restarts and you press Space at the start of each line. Then the "
        "karaoke follows them word by word.",
    "F:Calage {} / {} : Espace à chaque ligne • Retour arrière : annuler • Échap : arrêter":
        "Syncing {} / {}: Space at each line • Backspace: undo • Esc: stop",
    "Paroles calées : le karaoké les suit maintenant": "Lyrics synced: the karaoke follows them now",
    "Ajouter les paroles": "Add lyrics",
    "Aucun service n'a les paroles de ce son : colle-les (depuis n'importe quel site), puis cale-les sur le son":
        "No service has the lyrics of this song: paste them (from any site), then sync them to the song",
    "Colle les paroles du son, une ligne par phrase. Ensuite, « Caler les paroles » les met en rythme : Espace au "
    "début de chaque ligne.":
        "Paste the song's lyrics, one line per phrase. Then “Sync lyrics” puts them in time: Space at the start of "
        "each line.",
    "Pas de paroles trouvées pour ce son (LRCLIB, Genius).\nSi le son en a, « Ajouter les paroles » : colle-les puis "
    "cale-les sur le son.":
        "No lyrics found for this song (LRCLIB, Genius).\nIf it has some, “Add lyrics”: paste them, then sync them to "
        "the song.",
    "Ta bibliothèque :": "Your library:", "Ta bibliothèque est vide.": "Your library is empty.",
    "F:{} en Opus (le meilleur format gratuit de YouTube)": "{} in Opus (YouTube's best free format)",
    "F:{} en AAC": "{} in AAC", "F:{} en MP3": "{} in MP3", "F:{} sans perte (FLAC / WAV)": "{} lossless (FLAC / WAV)",
    "F:{} sons téléchargés avant en AAC 128 kb/s peuvent passer en Opus (meilleur son, re-téléchargés depuis "
    "YouTube).": "{} songs downloaded earlier in AAC 128 kb/s can move to Opus (better sound, re-downloaded from "
                 "YouTube).",
    "Avec ton compte YouTube connecté, 4tafy prend le 256 kb/s s'il est proposé.":
        "With your YouTube account connected, 4tafy takes 256 kb/s when it's offered.",
    "Améliorer": "Upgrade", "F:Améliorer ({})": "Upgrade ({})",
    "F:{} sons re-téléchargés en meilleure qualité, en arrière-plan":
        "{} songs being re-downloaded in better quality, in the background",
    "Les sons passent par la sortie en direct de 4tafy (égaliseur, mode scène…) en 48 kHz et en 32 bits flottants : "
    "pas de conversion en plus, pas d'arrondi.":
        "Songs go through 4tafy's live output (equalizer, stage mode…) at 48 kHz in 32-bit float: no extra "
        "conversion, no rounding.",
    "F:Meilleure qualité : {}": "Better quality: {}",
    "F:Déjà dans la meilleure qualité disponible : {}": "Already in the best available quality: {}",
    "Égaliseur plus propre": "Cleaner equalizer",
    "Basses boostées sans son écrasé ni grésillement : sur les coups les plus forts, c'est le boost qui recule un "
    "instant. Curseurs et préréglages changent sans clic, et le panneau ne se ferme plus tout seul.":
        "Boosted bass without squashed or crackling sound: on the loudest hits, the boost steps back for a moment. "
        "Sliders and presets change without clicks, and the panel no longer closes by itself.",
    "Change l'ordre des sons d'une playlist, de la file d'attente et de tes playlists (barre de gauche) en les "
    "faisant glisser.":
        "Reorder the songs of a playlist, the queue and your playlists (left sidebar) by dragging them.",
})

EN.update({
    # ---------------------------------------------------------------- 1.13 : vers l'iPhone, menu Ajouter, clé Spotify
    "Tes playlists sur l'iPhone": "Your playlists on iPhone",
    "Clic droit sur une playlist → « Envoyer vers l'iPhone » : scanne le QR code avec l'iPhone, c'est copié par le "
    "Wi-Fi, sans compte ni serveur. Et sur l'Accueil, un tuto pour installer 4tafy sur iPhone.":
        "Right-click a playlist → “Send to iPhone”: scan the QR code with the iPhone, it's copied over Wi-Fi, no "
        "account or server. And on Home, a guide to install 4tafy on iPhone.",
    "Ajouter, plus simple": "Adding, made simpler",
    "Un bouton « Ajouter » en haut à droite regroupe tout : lien copié, fichiers, dossier, playlist. Et "
    "Ctrl+V n'importe où importe le lien que tu viens de copier.":
        "An “Add” button at the top right has everything: copied link, files, folder, playlist. And "
        "Ctrl+V anywhere imports the link you just copied.",
    "Playlists Spotify en entier": "Full Spotify playlists",
    "Plus de limite à 100 titres avec ta clé Spotify gratuite (Paramètres → Imports). Les playlists se "
    "téléchargent aussi plus vite : 4 sons à la fois par défaut, réglable.":
        "No more 100-song limit with your free Spotify key (Settings → Imports). Playlists also download faster: "
        "4 songs at a time by default, adjustable.",
    # tuto « 4tafy sur iPhone »
    "4tafy sur iPhone": "4tafy on iPhone", "4tafy sur iPhone…": "4tafy on iPhone…",
    "Installe l'app sur ton iPhone : le tuto pas à pas": "Install the app on your iPhone: step-by-step guide",
    "Le tuto pas à pas pour installer 4tafy sur ton iPhone": "Step-by-step guide to install 4tafy on your iPhone",
    "Bannière masquée. Le tuto reste dans Paramètres → Mises à jour de 4tafy.":
        "Banner hidden. The guide stays in Settings → 4tafy updates.",
    "Installer 4tafy sur iPhone": "Install 4tafy on iPhone",
    "4tafy n'est pas sur l'App Store : on l'installe soi-même, gratuitement, avec ce PC et un identifiant Apple. "
    "Compte 10 minutes la première fois.": "4tafy isn't on the App Store: you install it yourself, for free, with "
        "this PC and an Apple ID. Allow 10 minutes the first time.",
    "Installe iTunes et AltServer sur ce PC": "Install iTunes and AltServer on this PC",
    "iTunes sert à parler à l'iPhone, AltServer à y installer des apps avec ton identifiant Apple (gratuit).":
        "iTunes talks to the iPhone, AltServer installs apps on it with your Apple ID (free).",
    "Ouvrir iTunes (Microsoft Store)": "Open iTunes (Microsoft Store)", "Ouvrir altstore.io": "Open altstore.io",
    "Lance AltServer en administrateur": "Run AltServer as administrator",
    "Clic droit sur AltServer → « Exécuter en tant qu'administrateur ». Son icône apparaît près de l'horloge. Un "
    "seul AltServer à la fois.": "Right-click AltServer → “Run as administrator”. Its icon appears near the clock. "
        "Only one AltServer at a time.",
    "Branche l'iPhone en USB": "Plug the iPhone in with USB",
    "Déverrouille-le et touche « Se fier à cet ordinateur ». Dans iTunes : connecte-toi avec ton identifiant Apple, "
    "ouvre l'iPhone, coche « Synchroniser avec cet iPhone en Wi-Fi », puis Appliquer.":
        "Unlock it and tap “Trust This Computer”. In iTunes: sign in with your Apple ID, open the iPhone, tick "
        "“Sync with this iPhone over Wi-Fi”, then Apply.",
    "Installe AltStore": "Install AltStore",
    "Icône AltServer près de l'horloge → Install AltStore → ton iPhone. Entre ton identifiant Apple : il n'est "
    "envoyé qu'à Apple.": "AltServer icon near the clock → Install AltStore → your iPhone. Enter your Apple ID: it "
        "is only sent to Apple.",
    "Autorise l'app sur l'iPhone": "Allow the app on the iPhone",
    "Réglages → Général → VPN et gestion de l'appareil → ton identifiant → Faire confiance. Puis Réglages → "
    "Confidentialité et sécurité → Mode développeur → Activé (l'iPhone redémarre).":
        "Settings → General → VPN & Device Management → your Apple ID → Trust. Then Settings → Privacy & Security "
        "→ Developer Mode → On (the iPhone restarts).",
    "Ajoute 4tafy dans AltStore": "Add 4tafy in AltStore",
    "Ouvre AltStore → Sources → + → colle l'adresse de la source 4tafy, puis installe 4tafy.":
        "Open AltStore → Sources → + → paste the 4tafy source address, then install 4tafy.",
    "Copier l'adresse de la source": "Copy the source address",
    "C'est fini": "Done",
    "Les nouvelles versions arrivent dans AltStore → My Apps. Tous les 7 jours, AltStore renouvelle l'app tout seul "
    "si ce PC (AltServer ouvert) est sur le même Wi-Fi. Pour copier tes playlists : clic droit sur une playlist → "
    "« Envoyer vers l'iPhone ».": "New versions arrive in AltStore → My Apps. Every 7 days, AltStore renews the app "
        "on its own if this PC (AltServer open) is on the same Wi-Fi. To copy your playlists: right-click a "
        "playlist → “Send to iPhone”.",
    "Si ça bloque": "If it gets stuck",
    "« AltServer could not be found »": "“AltServer could not be found”",
    "L'iPhone et le PC doivent être sur le même Wi-Fi. Sous Windows, passe ton réseau en « Privé » (Paramètres → "
    "Réseau et Internet → ton réseau → Privé) et autorise AltServer quand le pare-feu le demande.":
        "The iPhone and the PC must be on the same Wi-Fi. In Windows, set your network to “Private” (Settings → "
        "Network & Internet → your network → Private) and allow AltServer when the firewall asks.",
    "Erreur HTTP 503 ou serveurs Apple": "HTTP 503 error or Apple servers",
    "Panne passagère chez Apple : réessaie quelques minutes plus tard.":
        "Temporary outage at Apple: try again a few minutes later.",
    "Ça bloque sans message": "Stuck with no message",
    "Ferme tous les AltServer (icône près de l'horloge → Quit), puis relance-en un seul, en administrateur.":
        "Close every AltServer (icon near the clock → Quit), then start a single one, as administrator.",
    "Limite d'apps": "App limit",
    "Avec un identifiant Apple gratuit : 3 apps installées de cette façon au maximum (AltStore compte pour une).":
        "With a free Apple ID: 3 apps installed this way at most (AltStore counts as one).",
    "Adresse copiée : colle-la dans AltStore → Sources → +": "Address copied: paste it in AltStore → Sources → +",
    "Masquer": "Hide", "Fermer": "Close",
    "Ma musique": "My music",
    "Ajouter de la musique (lien copié, fichiers, dossier, playlist)":
        "Add music (copied link, files, folder, playlist)",
    "Coller le lien copié (Ctrl+V)": "Paste copied link (Ctrl+V)", "Importer des liens…": "Import links…",
    "Envoyer vers l'iPhone…": "Send to iPhone…", "Envoyer vers l'iPhone": "Send to iPhone",
    "Aucun lien copié. Copie le lien d'une vidéo, d'un son ou d'une playlist, puis réessaie.":
        "No link copied. Copy the link of a video, song or playlist, then try again.",
    "F:Import lancé : {} lien(s). Suivi dans « Importer ».": "Import started: {} link(s). Follow it in “Import”.",
    "Crée d'abord une playlist : ce sont les playlists qui sont envoyées à l'iPhone.":
        "Create a playlist first: playlists are what gets sent to the iPhone.",
    "Coche les playlists, puis scanne le QR code avec l'appareil photo de l'iPhone. L'iPhone et le PC doivent être "
    "sur le même Wi-Fi. Rien ne passe par internet.":
        "Tick the playlists, then scan the QR code with the iPhone camera. The iPhone and the PC must be on the "
        "same Wi-Fi. Nothing goes through the internet.",
    "1. Ouvre l'appareil photo de l'iPhone": "1. Open the iPhone camera",
    "2. Vise le QR code et touche le lien": "2. Point it at the QR code and tap the link",
    "3. Touche « Ouvrir dans 4tafy »": "3. Tap “Open in 4tafy”",
    "Tout cocher": "Tick all", "Tout décocher": "Untick all", "Terminé": "Done",
    "À coller dans 4tafy sur iPhone (Réglages → Recevoir des playlists du PC) si l'appareil photo ne trouve pas le "
    "QR code": "Paste it in 4tafy on iPhone (Settings → Receive playlists from PC) if the camera can't find the QR code",
    "En attente de l'iPhone…": "Waiting for the iPhone…", "Lien copié.": "Link copied.",
    "F:{} playlist(s) · {} sons": "{} playlist(s) · {} songs", "F:{}  ·  {} sons": "{}  ·  {} songs",
    "iPhone connecté : choisis les playlists sur l'iPhone, puis touche « Recevoir ».":
        "iPhone connected: pick the playlists on the iPhone, then tap “Receive”.",
    "F:{} son(s) envoyé(s) à l'iPhone. Garde cette fenêtre ouverte jusqu'à la fin.":
        "{} song(s) sent to the iPhone. Keep this window open until the end.",
    "Ce PC n'est connecté à aucun réseau : branche-le au même Wi-Fi que l'iPhone.":
        "This PC isn't connected to any network: connect it to the same Wi-Fi as the iPhone.",
    "F:Impossible d'ouvrir le partage sur le réseau ({}).": "Couldn't open sharing on the network ({}).",
    "Sons téléchargés en même temps (playlists). Plus = plus rapide ; au-delà de 6, YouTube bloque plus souvent.":
        "Songs downloaded at the same time (playlists). More = faster; above 6, YouTube blocks more often.",
    "Clé Spotify (gratuite) : sans elle, Spotify ne donne que les 100 premiers titres d'une playlist. Crée une app "
    "sur developer.spotify.com (Dashboard → Create app), puis colle son Client ID et son Client secret. Ils restent "
    "sur ce PC.": "Spotify key (free): without it, Spotify only gives the first 100 songs of a playlist. Create an "
        "app on developer.spotify.com (Dashboard → Create app), then paste its Client ID and Client secret. They "
        "stay on this PC.",
    "Client ID": "Client ID", "Client secret": "Client secret", "Créer une clé": "Create a key",
    "Spotify ne montre que les 100 premiers titres de cette playlist. Pour l'avoir en entier : Paramètres → Imports → "
    "Clé Spotify (gratuite).": "Spotify only shows the first 100 songs of this playlist. To get all of it: "
        "Settings → Imports → Spotify key (free).",
    "clé Spotify refusée : vérifie le Client ID et le Client secret dans les Paramètres":
        "Spotify key refused: check the Client ID and Client secret in Settings",
})


# modèles écrits à la main (expressions régulières) pour des textes assemblés autrement
# 1.14 : partage par lien, Paramètres en cartes
EN.update({
    "Menus plus courts": "Shorter menus",
    "Le clic droit sur un son ou une playlist ne montre plus que l'essentiel. Le reste (Studio, effets, modifier, exporter…) est rangé sous « Plus ».": "Right-clicking a song or playlist now shows only the essentials. The rest (Studio, effects, edit, export…) is under “More”.",
    "Ajouter en un clic": "Add in one click",
    "Dans la recherche, clique sur un son : il est ajouté à ta bibliothèque et se lance dès qu'il est prêt.": "In search, click a song: it's added to your library and plays as soon as it's ready.",
    "iPhone : ajouts même app fermée": "iPhone: adding even with the app closed",
    "Sur iPhone, les sons trouvés continuent de se télécharger quand tu fermes l'app ou verrouilles le téléphone.": "On iPhone, songs keep downloading when you close the app or lock the phone.",
    "Plus": "More",
    "Clic : ajouter et écouter": "Click: add and play",
    "Clic : écouter": "Click: play",
    "F:{} : téléchargement, il se lance dès qu'il est prêt": "{}: downloading, it will play as soon as it's ready",
    "Partager une playlist avec un lien": "Share a playlist with a link",
    "Clic droit sur une playlist → « Partager la playlist » : un lien à envoyer à qui tu veux (WhatsApp, SMS, Discord…), ou un QR code. Ton pote l'ouvre sur iPhone ou le colle dans 4tafy sur PC, et la playlist s'ajoute. Rien à mémoriser, ton PC n'a pas besoin d'être allumé.": "Right-click a playlist → “Share playlist”: a link to send to anyone (WhatsApp, SMS, Discord…), or a QR code. Your friend opens it on iPhone or pastes it into 4tafy on PC, and the playlist is added. Nothing to remember, your PC doesn't need to be on.",
    "Paramètres plus clairs": "Clearer settings",
    "Une carte par sujet (Général, Lecture, Sortie du son, Qualité audio, Imports, Spotify, Mises à jour…), chaque réglage sur sa ligne avec un interrupteur.": "One card per topic (General, Playback, Sound output, Audio quality, Imports, Spotify, Updates…), each setting on its own line with a switch.",
    "Retire « Official Video », « Lyrics », « Clip officiel »…": "Removes “Official Video”, “Lyrics”, “Clip officiel”…",
    "F:{} sons": "{} songs",
    "48 kHz, 32 bits flottants, pas de saturation, fondus sans clic.": "48 kHz, 32-bit float, no clipping, click-free fades.",
    "4tafy utilise alors ta session (comme quand tu regardes une vidéo). Rien n'est envoyé ailleurs qu'à YouTube. Firefox marche le mieux ; avec Chrome / Edge, ferme le navigateur pendant l'import.": "4tafy then uses your session (like when you watch a video). Nothing is sent anywhere but YouTube. Firefox works best; with Chrome / Edge, close the browser while importing.",
    "Au lancement : même son, même moment, même file d'attente.": "On launch: same song, same position, same queue.",
    "Casque, enceintes, écran HDMI, câble virtuel… Le lecteur, le Studio et les effets en direct utilisent tous cette sortie.": "Headphones, speakers, HDMI screen, virtual cable… The player, the Studio and live plugins all use this output.",
    "Clé Spotify (gratuite)": "Spotify key (free)",
    "Dernière version depuis le dépôt GitHub (https://github.com/1fame-lgtm/4tafy). Une mise à jour ajoute ou remplace des fichiers, elle n'en supprime jamais. Tes musiques, playlists et réglages ne sont pas touchés.": "Latest version from the GitHub repository (https://github.com/1fame-lgtm/4tafy). An update adds or replaces files, it never deletes any. Your music, playlists and settings are not touched.",
    "Découvertes": "Discoveries",
    "Envoie ce lien à qui tu veux (WhatsApp, SMS, Discord…). Sur iPhone, il ouvre 4tafy et ajoute la playlist ; sur PC, colle-le dans 4tafy (Ctrl+V). Les sons sont retrouvés sur YouTube : pas besoin que ce PC soit allumé.": "Send this link to anyone (WhatsApp, SMS, Discord…). On iPhone it opens 4tafy and adds the playlist; on PC, paste it into 4tafy (Ctrl+V). Songs are fetched from YouTube: this PC doesn't need to be on.",
    "Format des sons créés": "Format of created songs",
    "Général": "General",
    "Jamais pendant que la musique joue : dans ce cas, à la fermeture de 4tafy.": "Never while music is playing: in that case, when 4tafy closes.",
    "Le look de 4tafy (thèmes, couleurs, police) est dans « Personnaliser ».": "4tafy's look (themes, colors, font) is in “Customize”.",
    "Le tuto pas à pas pour installer l'app. Pour copier une playlist : clic droit dessus, puis « Partager » ou « Envoyer vers mon iPhone ».": "The step-by-step guide to install the app. To copy a playlist: right-click it, then “Share” or “Send to my iPhone”.",
    "Les crêtes qui dépassent le maximum (presque tous les sons décodés en ont) sont adoucies au lieu de saturer. Le volume agit avant tout traitement : aux volumes normaux, rien n'est touché.": "Peaks above the maximum (almost every decoded song has some) are softened instead of clipping. Volume is applied before any processing: at normal volumes nothing is touched.",
    "Les sons téléchargés sont gardés tels quels, dans la meilleure qualité proposée par le site (aucun réencodage).": "Downloaded songs are kept as is, in the best quality the site offers (no re-encoding).",
    "Ma bibliothèque": "My library",
    "Moteur de téléchargement": "Download engine",
    "Musique, pochettes et réglages": "Music, covers and settings",
    "Nettoyer les titres": "Clean up titles",
    "Ou scanne ce QR code avec l'appareil photo de l'iPhone.": "Or scan this QR code with the iPhone camera.",
    "Partager la playlist": "Share playlist",
    "Partager la playlist…": "Share playlist…",
    "F:Partager « {} »": "Share “{}”",
    "Copier le lien": "Copy link",
    "Lien copié": "Link copied",
    "Fermer": "Close",
    "Cette playlist est vide.": "This playlist is empty.",
    "Envoyer vers mon iPhone (Wi-Fi)…": "Send to my iPhone (Wi-Fi)…",
    "Pause si la sortie est débranchée": "Pause when the output is unplugged",
    "Casque, Bluetooth…": "Headphones, Bluetooth…",
    "Playlist trop longue pour un QR code : envoie le lien.": "Playlist too long for a QR code: send the link.",
    "Plus = plus rapide. Au-delà de 6, YouTube bloque plus souvent.": "More = faster. Above 6, YouTube blocks more often.",
    "Quand une playlist se termine, 4tafy continue avec des sons similaires que tu n'as pas.": "When a playlist ends, 4tafy keeps going with similar songs you don't have.",
    "Aussi après un son lancé tout seul": "Also after a single song",
    "Carte « + Ajouter » pendant une découverte": "“+ Add” card during a discovery",
    "Redémarre 4tafy pour l'appliquer.": "Restart 4tafy to apply it.",
    "Remet les fichiers d'avant la dernière mise à jour (ils sont sauvegardés).": "Restores the files from before the last update (they are backed up).",
    "Reprendre où je m'étais arrêté": "Resume where I left off",
    "Sans elle, Spotify ne donne que les 100 premiers titres d'une playlist. Crée une app sur developer.spotify.com puis colle son Client ID et son Client secret. Ils restent sur ce PC.": "Without it, Spotify only gives the first 100 songs of a playlist. Create an app on developer.spotify.com, then paste its Client ID and Client secret. They stay on this PC.",
    "Si YouTube demande « Sign in to confirm you're not a bot » : choisis le navigateur où tu es connecté.": "If YouTube asks “Sign in to confirm you're not a bot”: pick the browser where you're signed in.",
    "Sortie haute qualité 4tafy": "4tafy high-quality output",
    "Studio, effets, fusions. FLAC = qualité CD, environ 3 fois plus lourd.": "Studio, effects, merges. FLAC = CD quality, about 3 times bigger.",
    "Téléchargements en même temps": "Simultaneous downloads",
    "Version de 4tafy": "4tafy version",
    "Version précédente": "Previous version",
    "Voir le tuto": "Open the guide",
    "Vérifier": "Check",
    "Tester": "Test",
    "FLAC sans perte": "Lossless FLAC",
    "YouTube et TikTok changent souvent : si un import échoue, mets-le à jour.": "YouTube and TikTok change often: if an import fails, update it.",
    "Playlist partagée": "Shared playlist",
})

EXTRA_PATTERNS = [
    (r"(\d+) titres? • (.+)", "{} songs • {}"),
    (r"(\d\d/\d\d/\d{4}) à (\d\d?:\d\d)", "{} at {}"),
]

# 1.15.1
EN.update({
    "iPhone : l'ajout de sons remarche": "iPhone: adding songs works again",
    "YouTube a changé sa façon de donner les sons : sur iPhone, l'ajout chargeait sans fin. C'est réparé, et "
    "un son qui n'arrive pas affiche maintenant un message au lieu de charger pour toujours.":
        "YouTube changed how it serves songs: on iPhone, adding a song kept loading forever. It's fixed, and a "
        "song that can't arrive now shows a message instead of loading forever.",
})

# 1.16 : sélecteur de sons (Effets, Studio)
EN.update({
    "Rechercher un son…": "Search a song…", "Brillance": "Brightness", "modifié": "edited",
    "Clique sur les sons à cocher": "Click songs to tick them",
    "F:1 son coché : « {} »": "1 song ticked: “{}”", "F:{} sons cochés": "{} songs ticked",
    "Pour les sons cochés": "For ticked songs",
    "F:Appliquer ({} sons)": "Apply ({} songs)", "F:Remplacer ({} sons)": "Replace ({} songs)",
    "Coche au moins un son dans la liste": "Tick at least one song in the list",
    "Clique d'abord sur un son de la liste": "Click a song in the list first",
    "F:Appliquer « {} » à {} sons cochés et {} ?": "Apply “{}” to {} ticked songs and {}?",
    "créer une copie de chacun": "create a copy of each", "remplacer les originaux": "replace the originals",
})

# 1.16 : couleur de la pochette, forme d'onde, mini-lecteur, arrière-plan
EN.update({
    "Mini-lecteur": "Mini player", "Mini-lecteur (Ctrl+M)": "Mini player (Ctrl+M)", "Revenir à 4tafy": "Back to 4tafy",
    "Quitter 4tafy": "Quit 4tafy", "Rien en lecture": "Nothing playing",
    "4tafy continue en arrière-plan": "4tafy keeps running in the background",
    "La musique continue. Clique sur l'icône 4tafy près de l'horloge pour revenir, clic droit → Quitter pour fermer.":
        "The music keeps playing. Click the 4tafy icon near the clock to come back, right-click → Quit to close.",
    "Garder la musique quand je ferme 4tafy": "Keep the music playing when I close 4tafy",
    "La fenêtre se ferme mais la musique continue. 4tafy reste près de l'horloge : clic pour revenir, "
    "clic droit pour quitter.":
        "The window closes but the music keeps playing. 4tafy stays near the clock: click to come back, "
        "right-click to quit.",
    "Couleurs de la pochette": "Cover colors",
    "La barre du bas et le mini-lecteur prennent la couleur du son en cours.":
        "The bottom bar and the mini player take the color of the current song.",
    "4tafy — mini-lecteur": "4tafy — mini player",
})

# 1.16 : nouveautés
EN.update({
    "Couleurs de la pochette": "Cover colors",
    "La barre du bas prend en douceur la couleur de la pochette du son en cours (désactivable dans Paramètres).":
        "The bottom bar smoothly takes the cover color of the current song (can be turned off in Settings).",
    "Forme d'onde": "Waveform",
    "Passe la souris sur la barre de progression : elle se transforme en forme du son, pour voir où sont les "
    "drops. Un clic pour y aller.":
        "Hover the progress bar: it turns into the shape of the song, so you can see where the drops are. "
        "Click to jump there.",
    "Bouton à côté de la file d'attente (ou Ctrl+M) : une petite fenêtre toujours visible pour piloter la musique.":
        "Button next to the queue (or Ctrl+M): a small always-on-top window to control the music.",
    "La musique continue quand tu fermes": "The music keeps playing when you close",
    "Fermer 4tafy le laisse près de l'horloge : clic pour revenir, clic droit → Quitter pour fermer.":
        "Closing 4tafy leaves it near the clock: click to come back, right-click → Quit to close.",
    "Effets plus propres et choix des sons": "Cleaner effects and song picker",
    "Sped up, tonalité, réverbe, compression, lo-fi, 8D et séparateur de voix sonnent mieux. Dans Effets et "
    "Studio, les sons se choisissent dans une liste avec pochettes, recherche et cases à cocher.":
        "Sped up, pitch, reverb, compression, lo-fi, 8D and the vocal splitter sound better. In Effects and "
        "Studio, pick songs from a list with covers, search and checkboxes.",
})

# 1.17 : barre de recherche du haut
EN.update({
    "Que veux-tu écouter ?": "What do you want to play?",
    "Parcourir ta bibliothèque": "Browse your library",
    "Cherche dans les titres, les artistes, les albums… et les paroles (Ctrl+K)":
        "Search titles, artists, albums… and lyrics (Ctrl+K)",
    "Outils et paramètres": "Tools and settings",
})

# 1.17 : activité Discord
EN.update({
    "Activité Discord": "Discord activity",
    "Ton profil Discord affiche « Écoute 4tafy » avec le son en cours et un bouton pour que tes amis téléchargent "
    "4tafy. Il faut l'application Discord de bureau.":
        "Your Discord profile shows “Listening to 4tafy” with the current song and a button so your friends can "
        "download 4tafy. Needs the Discord desktop app.",
    "Télécharger 4tafy": "Download 4tafy", "Lecteur de musique gratuit": "Free music player",
    "PC et iPhone": "PC and iPhone", "En pause": "Paused",
    "par": "by",
})

# 1.17 : nouveautés
EN.update({
    "Barre de recherche en haut": "Search bar at the top",
    "Bouton Accueil et grande recherche au centre du haut, qui s'agrandit avec la fenêtre.":
        "Home button and a big search in the top center, which grows with the window.",
    "Outils dans le rouage": "Tools in the gear",
    "Importer, Studio, Effets, Personnaliser et Paramètres sont dans le rouage tout en haut à droite.":
        "Import, Studio, Effects, Personalize and Settings are in the gear at the top right.",
    "Ton profil Discord affiche « Écoute 4tafy » avec le son en cours et un bouton pour télécharger 4tafy. "
    "Automatique, désactivable dans Paramètres.":
        "Your Discord profile shows “Listening to 4tafy” with the current song and a button to download 4tafy. "
        "Automatic, can be turned off in Settings.",
})

# 1.18 : vitesse, accueil selon l'heure, fond qui bouge, mini-lecteur
EN.update({
    "Garder la tonalité": "Keep the pitch",
    "Vitesse de lecture (clic droit : plus de choix)": "Playback speed (right-click: more choices)",
    "Bon après-midi": "Good afternoon", "Bonne nuit": "Good night",
    "Pour ton matin": "For your morning", "Pour ton après-midi": "For your afternoon",
    "Pour ta soirée": "For your evening", "Pour ta nuit": "For your night",
    "Ce que tu écoutes le plus à cette heure-ci.": "What you play the most at this time of day.",
    "Fond qui bouge avec la musique": "Background that moves with the music",
    "Des lueurs douces, à la couleur de la pochette, respirent au rythme du son en cours.":
        "Soft glows in the cover's color breathe to the rhythm of the current song.",
    "Mini-lecteur quand je réduis 4tafy": "Mini player when I minimize 4tafy",
    "Réduire la fenêtre ouvre le mini-lecteur ; il se cache quand tu reviens dans 4tafy.":
        "Minimizing the window opens the mini player; it hides when you come back to 4tafy.",
})

# 1.18 : nouveautés
EN.update({
    "Vitesse de lecture": "Playback speed",
    "Bouton « 1× » dans la barre du bas : 1,25×, 0,8× en un clic, plus de choix au clic droit, tonalité gardée.":
        "“1×” button in the bottom bar: 1.25×, 0.8× in one click, more choices on right-click, pitch kept.",
    "Accueil selon l'heure": "Home by time of day",
    "Bonjour, bon après-midi, bonsoir ou bonne nuit, et une section avec ce que tu écoutes le plus à cette heure-ci.":
        "Good morning, afternoon, evening or night, and a section with what you play most at this time of day.",
    "Des lueurs douces à la couleur de la pochette respirent au rythme du son (désactivable dans Paramètres).":
        "Soft glows in the cover's color breathe to the rhythm of the song (can be turned off in Settings).",
    "Playlists colorées et petites animations": "Colored playlists and small animations",
    "Le haut des playlists prend la couleur de leur pochette. Boutons, menus et messages s'animent en douceur.":
        "The top of playlists takes their cover's color. Buttons, menus and messages animate smoothly.",
    "Un seul mini-lecteur": "A single mini player",
    "L'ancien plugin est fusionné : option « Mini-lecteur quand je réduis 4tafy » dans Paramètres. "
    "Les coins arrondis de la fenêtre sont corrigés.":
        "The old plugin is merged: “Mini player when I minimize 4tafy” option in Settings. "
        "The window's rounded corners are fixed.",
})


# 1.19 : menu repliable, file d'attente à droite, grille, glisser vers une playlist, bulle
EN.update({
    "Replier le menu (Ctrl+B)": "Collapse sidebar (Ctrl+B)",
    "Déplier le menu (Ctrl+B)": "Expand sidebar (Ctrl+B)",
    "File d'attente (Ctrl+Q)": "Queue (Ctrl+Q)",
    "Fermer (Échap)": "Close (Esc)",
    "Tout voir": "See all",
    "En cours": "Now playing",
    "Rien à suivre. Lance une playlist ou un son.": "Nothing up next. Play a playlist or a song.",
    "{} titres": "{} songs",
    "Vue en liste": "List view",
    "Vue en grille": "Grid view",
    "Menu de gauche repliable": "Collapsible sidebar",
    "Bouton en haut à gauche (ou Ctrl+B) : il ne reste que les icônes et les pochettes, plus de place pour la musique.":
        "Button at the top left (or Ctrl+B): only icons and covers remain, more room for the music.",
    "File d'attente à droite": "Queue on the right",
    "Le bouton file d'attente (ou Ctrl+Q) ouvre un panneau qui glisse sur la page, sans quitter ce que tu regardais.":
        "The queue button (or Ctrl+Q) opens a panel that slides over the page, without leaving what you were looking at.",
    "Bibliothèque en grille": "Library as a grid",
    "Bascule liste / grille à côté du filtre : toutes tes pochettes en grand.":
        "List / grid switch next to the filter: all your covers, big.",
    "Glisser un son sur une playlist": "Drag a song onto a playlist",
    "Attrape un son dans une liste et lâche-le sur une playlist du menu de gauche pour l'y ajouter.":
        "Grab a song in a list and drop it on a playlist in the sidebar to add it.",
    "Bulle sur la barre de lecture et corrections": "Bubble on the progress bar and fixes",
    "Au survol, une bulle montre le moment visé et la phrase chantée. La vitesse marche aussi en sortie haute "
    "qualité, la molette ne change plus le volume, la poignée du volume est réparée.":
        "On hover, a bubble shows the time and the line being sung. Speed now works with high-quality output, "
        "the mouse wheel no longer changes the volume, and the volume handle is fixed.",
})


# 1.19.1 : curseur de volume
EN.update({
    "Curseur de volume réparé": "Volume slider fixed",
    "La poignée du volume était coupée par le bord de la fenêtre : la barre du bas fait de la place à tous "
    "ses boutons et la poignée reste ronde et entière.":
        "The volume handle was cut off by the window edge: the bottom bar now makes room for all its buttons "
        "and the handle stays round and whole.",
})


# 1.20 : recherche en ligne en haut, fond GIF / vidéo, une seule instance
EN.update({
    "Trouve de nouveaux sons et playlists à ajouter, comme la recherche de l'accueil (Ctrl+K)":
        "Find new songs and playlists to add, like the Home search (Ctrl+K)",
    "Choisir une image, un GIF ou une vidéo…": "Choose an image, a GIF or a video…",
    "Vidéo": "Video",
    "Images, GIF et vidéos (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.mp4 *.webm *.mov *.mkv *.m4v);;"
    "Vidéos (*.mp4 *.webm *.mov *.mkv *.m4v);;Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)":
        "Images, GIFs and videos (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.mp4 *.webm *.mov *.mkv *.m4v);;"
        "Videos (*.mp4 *.webm *.mov *.mkv *.m4v);;Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)",
    "La barre du haut trouve de nouveaux sons": "The top bar finds new songs",
    "« Que veux-tu écouter ? » cherche en ligne comme l'accueil : sons et playlists à ajouter en un clic.":
        "“What do you want to play?” searches online like Home: songs and playlists to add in one click.",
    "Fond d'écran GIF et vidéo": "GIF and video wallpaper",
    "Personnaliser > Fond d'écran accepte les GIF animés et les vidéos (MP4, WebM, MOV), muettes et en boucle. "
    "L'animation se met en pause quand 4tafy est réduit.":
        "Customize > Wallpaper accepts animated GIFs and videos (MP4, WebM, MOV), muted and looping. "
        "The animation pauses when 4tafy is minimized.",
    "Un seul 4tafy à la fois": "Only one 4tafy at a time",
    "Même en cliquant dix fois sur l'icône, un seul 4tafy se lance : les autres ramènent simplement sa fenêtre.":
        "Even if you click the icon ten times, only one 4tafy starts: the others just bring its window back.",
    "Une image (PNG, JPG, WEBP), un GIF animé ou une vidéo (MP4, WebM, MOV, muette et en boucle) "
    "derrière toute l'application.":
        "An image (PNG, JPG, WEBP), an animated GIF or a video (MP4, WebM, MOV, muted and looping) behind the whole app.",
})


# 1.21 : Daily Mix et mixes « Faits pour toi »
EN.update({
    "Tes Daily Mix": "Your Daily Mixes",
    "Renouvelés chaque jour, à partir de ce que tu écoutes.": "Refreshed every day, based on what you listen to.",
    "Faits pour toi": "Made for you",
    "En boucle": "On repeat",
    "Souvenirs": "Throwbacks",
    "Jamais écoutés": "Never played",
    "Les sons que tu écoutes le plus en ce moment.": "The songs you play the most right now.",
    "Tes anciens favoris, que tu n'as pas écoutés depuis un moment.": "Your old favorites you haven't played in a while.",
    "Des sons de ta bibliothèque que tu n'as encore jamais lancés.": "Songs from your library you've never played yet.",
    "F:{} et plus": "{} and more",
    "F:{}. Renouvelé chaque jour.": "{}. Refreshed every day.",
    "F:{} et plus. Renouvelé chaque jour.": "{} and more. Refreshed every day.",
    "MIX": "MIX",
    "Options du mix": "Mix options",
    "Ce mix est vide.": "This mix is empty.",
    "Enregistrer comme playlist": "Save as playlist",
})
EN.update({
    "Sur l'accueil, jusqu'à 6 mixes faits à partir de tes artistes les plus écoutés et de ceux qui vont avec. "
    "Ils changent chaque jour, et « Enregistrer comme playlist » garde celui qui te plaît.":
        "On Home, up to 6 mixes built from your most played artists and the ones that go with them. "
        "They change every day, and “Save as playlist” keeps the one you like.",
    "En boucle (ce que tu écoutes le plus en ce moment), Souvenirs (tes anciens favoris) et Jamais écoutés "
    "(les sons de ta bibliothèque que tu n'as encore jamais lancés).":
        "On repeat (what you play the most right now), Throwbacks (your old favorites) and Never played "
        "(the songs in your library you've never played yet).",
})


# 1.22 : Ctrl+R relance 4tafy
EN.update({
    "Relance de 4tafy…": "Restarting 4tafy…",
    "Ctrl+R relance 4tafy": "Ctrl+R restarts 4tafy",
    "Ferme et rouvre 4tafy d'un coup (la musique reprend en pause au même endroit). La répétition passe sur Ctrl+Maj+R. "
    "Le changement de langue et la mise à jour relancent de nouveau 4tafy correctement.":
        "Closes and reopens 4tafy in one go (the music comes back paused at the same spot). Repeat moves to "
        "Ctrl+Shift+R. Changing the language and updating restart 4tafy properly again.",
})


# 1.23 : effets visuels (quadrillage lumineux, lueurs, animations)
EN.update({
    "Quadrillage en fond, qui s'allume autour de la souris": "Background grid that lights up around the mouse",
    "Lueurs au survol : cartes, lignes des listes, boutons lecture, onde au clic":
        "Hover glows: cards, list rows, play buttons, ripple on click",
    "Animations : cartes qui apparaissent l'une après l'autre, pochettes qui zooment, repère du menu qui glisse":
        "Animations: cards appearing one after another, covers zooming in, sliding menu marker",
    "Animations : cartes en cascade, pochettes qui zooment, repère du menu, défilement doux":
        "Animations: card cascade, zooming covers, menu marker, smooth scrolling",
    "Une interface qui s'allume sous la souris": "An interface that lights up under your mouse",
    "Quadrillage en fond qui s'illumine autour du curseur, cartes et lignes qui brillent au survol, pochettes qui "
    "zooment, onde au clic, cartes de l'accueil qui apparaissent l'une après l'autre et repère du menu qui glisse. "
    "Tout se règle dans Personnaliser.":
        "A background grid that glows around the cursor, cards and rows that light up on hover, covers that zoom in, "
        "a ripple on click, Home cards appearing one after another and a sliding menu marker. "
        "Everything can be tuned in Customize.",
})


# 1.24 : sélection douce, barre de lecture qui brille
EN.update({
    "Sélection plus douce": "Softer selection",
    "Un titre sélectionné n'est plus rempli de la couleur d'accent : verre teinté, fin contour et petite barre "
    "d'accent, le texte reste lisible. Menus et listes déroulantes adoucis de la même façon.":
        "A selected song is no longer filled with the accent color: tinted glass, a thin outline and a small accent "
        "bar, and the text stays readable. Menus and drop-down lists are softened the same way.",
    "Lecture qui brille": "Glowing playback",
    "La barre de progression se remplit en dégradé avec un point lumineux au bout, et le bouton lecture respire "
    "doucement pendant la musique.":
        "The progress bar fills with a gradient and a glowing dot at its tip, and the play button gently breathes "
        "while music plays.",
})


# 1.25 : défilement doux
EN.update({
    "Défilement tout doux": "Silky scrolling",
    "La molette fait glisser les pages et les listes en douceur au lieu de sauter d'un coup, et les sons qui "
    "entrent à l'écran apparaissent en fondu en glissant un peu. Se coupe avec « Animations » dans Personnaliser.":
        "The mouse wheel glides pages and lists smoothly instead of jumping, and songs coming into view fade in "
        "with a small slide. Turn it off with “Animations” in Personalize.",
})


# 1.26 : thème Liquid Glass
EN.update({
    "Verre liquide façon Apple : panneaux de verre qui flottent sur un fond liquide":
        "Apple-style liquid glass: glass panels floating over a liquid background",
    "Besoin d'aide ?": "Need help?",
    "Ajouter à": "Add to",
    "Mixer ces 2 sons (superposés)…": "Mix these 2 songs (layered)…",
    "Mixer 2 sons": "Mix 2 songs",
    "Glisse les sons sur la timeline pour les caler, puis écoute. Les originaux ne sont pas modifiés.": "Drag the songs on the timeline to line them up, then listen. The originals are not changed.",
    "Chargement des ondes…": "Loading waveforms…",
    "Les deux sons sont superposés : on les entend en même temps. Les originaux ne sont pas modifiés.": "The two songs are layered: you hear both at the same time. The originals are not changed.",
    "Le son B commence après": "Song B starts after",
    "En même temps": "At the same time",
    "Mettre les deux sons au même niveau avant de les mixer": "Bring both songs to the same level before mixing",
    "Créer le mix": "Create the mix",
    "Lecture du son A…": "Reading song A…",
    "Lecture du son B…": "Reading song B…",
    "Mixage…": "Mixing…",
    "Il faut 2 sons présents sur le PC pour faire un mix.": "A mix needs 2 songs that are on this PC.",
    "F:Volume de A ({})": "Volume of A ({})",
    "F:Volume de B ({})": "Volume of B ({})",
    "F:Le mix a échoué : {}": "The mix failed: {}",
    "F:son illisible : {}": "unreadable song: {}",
    "Découvrir plus de thèmes": "Discover more themes",
    "Aucun thème pour l'instant : télécharge un pack sur le site avec « Découvrir plus de thèmes », puis « Importer un thème… » et choisis le fichier .zip.": "No themes yet: download a pack from the website with “Discover more themes”, then “Import a theme…” and pick the .zip file.",
    "Les packs de thèmes gratuits sur le site 4tafy, avec un aperçu de chaque thème": "Free theme packs on the 4tafy website, with a preview of each theme",
    "Importer un thème ou un pack": "Import a theme or a pack",
    "Thème ou pack 4tafy (*.json *.zip)": "4tafy theme or pack (*.json *.zip)",
    "F:Pack invalide : {}": "Invalid pack: {}",
    "ce fichier .zip est abîmé ou n'en est pas un": "this .zip file is damaged or is not a zip",
    "ce pack est trop gros": "this pack is too big",
    "aucun thème 4tafy dans ce .zip": "no 4tafy theme in this .zip",
    # 1.28 : partage en ligne
    "Partage en ligne": "Online sharing",
    "Plus de thèmes": "More themes",
    "YouTube plus fiable": "More reliable YouTube",
    "4tafy embarque le moteur JavaScript que YouTube demande maintenant : tous les formats sont de nouveau disponibles. Quand YouTube demande de ralentir, 4tafy fait une pause puis reprend tout seul, sans perdre de son.": "4tafy now ships the JavaScript engine YouTube requires: all formats are available again. When YouTube asks to slow down, 4tafy pauses and then resumes on its own, without losing any song.",
    "Écoutes et sauvegardes": "Plays and backups",
    "Une écoute compte après 30 secondes écoutées. Ta bibliothèque est copiée chaque jour (les 7 derniers jours sont gardés).": "A play counts after 30 seconds of listening. Your library is copied every day (the last 7 days are kept).",
    "4tafy sur Linux": "4tafy on Linux",
    "Un paquet .deb pour Debian et Ubuntu est disponible sur la page de téléchargement.": "A .deb package for Debian and Ubuntu is available on the download page.",
    "F:YouTube demande de ralentir : 4tafy fait une pause de {} min puis reprend tout seul.": "YouTube is asking to slow down: 4tafy pauses for {} min and then resumes on its own.",
    "Beaucoup moins de mémoire": "Much less memory",
    "4tafy démarre avec environ 3 fois moins de mémoire, et ne garde plus en mémoire les sons déjà écoutés (la mémoire ne monte plus au fil des heures).": "4tafy starts with about 3 times less memory and no longer keeps songs you already played in memory (memory no longer grows over the hours).",
    "Panneau de mix": "Mix panel",
    "« Mixer ces 2 sons » ouvre une timeline avec les ondes des deux sons : glisse-les à la souris pour les caler, écoute le résultat avec le bouton lecture, puis crée le mix.": "“Mix these 2 songs” opens a timeline with both waveforms: drag them with the mouse to line them up, listen with the play button, then create the mix.",
    "Sélection au clic droit": "Right-click selection",
    "Maintiens le clic droit sur un son et glisse vers le bas : tous les sons survolés se sélectionnent. Au relâché, le menu s'ouvre pour toute la sélection. Ctrl et Maj + clic marchent toujours.": "Hold the right button on a song and drag down: every song you pass over gets selected. When you let go, the menu opens for the whole selection. Ctrl and Shift + click still work.",
    "Menu du clic droit": "Right-click menu",
    "Sélectionne 2 sons, clic droit, « Mixer ces 2 sons » : ils sont superposés en un seul son, avec le volume de chacun, un décalage possible et une pochette qui mélange les deux, marquée MIX.": "Select 2 songs, right-click, “Mix these 2 songs”: they are layered into one song, with a volume for each, an optional offset and a cover that blends both, marked MIX.",
    "Chaque action du clic droit sur un son a maintenant son icône.": "Every action in a song’s right-click menu now has its icon.",
    "Dans Personnaliser, « Découvrir plus de thèmes » ouvre la page des packs sur le site 4tafy, avec un aperçu de chaque thème. « Importer un thème… » prend maintenant le .zip du pack tel quel, sans le décompresser.": "In Personalize, “Discover more themes” opens the theme packs page on the 4tafy website, with a preview of each theme. “Import a theme…” now takes the pack’s .zip as is, no need to unzip it.",
    "Nouveau dans le menu de l'engrenage : il ouvre la page d'aide du site, avec les questions les plus courantes (installation, imports, paroles, iPhone, partage en ligne).": "New in the gear menu: it opens the website’s help page, with the most common questions (installation, imports, lyrics, iPhone, online sharing).",
    "Dans « Envoyer vers l'iPhone », « Créer un lien en ligne » envoie les playlists cochées sur le site 4tafy. "
    "Le lien marche de partout, sans être sur le même Wi-Fi : écoute et téléchargement dans un navigateur, ou "
    "« Ouvrir dans 4tafy » sur iPhone. Il s'efface tout seul au bout de 7 jours.":
        "In \"Send to iPhone\", \"Create an online link\" uploads the ticked playlists to the 4tafy website. The link "
        "works from anywhere, no shared Wi-Fi needed: listen and download in a browser, or \"Open in 4tafy\" on "
        "iPhone. It deletes itself after 7 days.",
    "Coche les playlists, puis scanne le QR code avec l'appareil photo de l'iPhone. "
    "Sur le même Wi-Fi, rien ne passe par internet. Pas sur le même réseau, ou pour envoyer tes "
    "sons à quelqu'un d'autre : « Créer un lien en ligne ».":
        "Tick the playlists, then scan the QR code with the iPhone camera. On the same Wi-Fi, nothing goes through "
        "the internet. Not on the same network, or sending your songs to someone else: \"Create an online link\".",
    "Créer un lien en ligne": "Create an online link",
    "Envoie les playlists cochées sur le site 4tafy : le lien marche de partout, "
    "dans un navigateur ou dans 4tafy sur iPhone, pendant 7 jours":
        "Uploads the ticked playlists to the 4tafy website: the link works from anywhere, in a browser or in 4tafy "
        "on iPhone, for 7 days",
    "Supprimer le lien": "Delete the link",
    "Annuler l'envoi": "Cancel upload",
    "Annulation…": "Cancelling…",
    "Coche au moins une playlist.": "Tick at least one playlist.",
    "Lien en ligne supprimé : plus personne ne peut l'ouvrir.": "Online link deleted: nobody can open it any more.",
    "Envoie ce lien à qui tu veux : il s'ouvre dans un navigateur (écouter, télécharger) "
    "ou dans 4tafy sur iPhone. Il s'efface tout seul dans 7 jours.":
        "Send this link to anyone: it opens in a browser (listen, download) or in 4tafy on iPhone. It deletes "
        "itself after 7 days.",
    "F:Lien en ligne prêt ({} sons) et copié. Tu peux fermer cette fenêtre.":
        "Online link ready ({} songs) and copied. You can close this window.",
    "Création du lien…": "Creating the link…",
    "F:Conversion en MP3 du son {} sur {}…": "Converting song {} of {} to MP3…",
    "F:Envoi du son {} sur {}…": "Uploading song {} of {}…",
    "Envoi des pochettes…": "Uploading covers…",
    "Lien prêt.": "Link ready.",
    "Envoi annulé.": "Upload cancelled.",
    "Aucun son de ces playlists n'a de fichier à envoyer.": "None of these playlists' songs has a file to upload.",
    "F:Trop gros pour un lien : environ {} Mo, {} Mo au plus. Coche moins de playlists.":
        "Too big for a link: about {} MB, {} MB at most. Tick fewer playlists.",
    "F:Site 4tafy injoignable : vérifie ta connexion internet ({}).":
        "Can't reach the 4tafy website: check your internet connection ({}).",
    "F:Le site a répondu une erreur (HTTP {}).": "The website returned an error (HTTP {}).",
    "F:Envoi impossible : {}": "Upload failed: {}",
    "Trop de partages d'un coup, réessaie dans une heure.": "Too many shares at once, try again in an hour.",
    "Partage inconnu ou expiré": "Unknown or expired share",
    "Site 4tafy injoignable : vérifie ta connexion internet.": "Can't reach the 4tafy website: check your internet connection.",
    "Le site 4tafy n'est pas encore en ligne.": "The 4tafy website isn't online yet.",
    "Liquid Glass refait": "Liquid Glass redone",
    "Le thème Liquid Glass suit maintenant le modèle : fond sombre uni, petits boutons ronds en verre, "
    "recherche en pilule et lecteur en capsule de verre qui flotte en bas de la fenêtre.":
        "The Liquid Glass theme now follows the reference: plain dark background, small round glass buttons, "
        "pill search field and a glass capsule player floating at the bottom of the window.",
    "Paroles corrigées": "Lyrics fixed",
    "Plus de rectangles plus clairs dans le fond quand la pochette change, plus de boîte grise autour des mots "
    "chantés sur deux lignes, et plus de contour de couleur autour de la pochette.":
        "No more lighter patches in the background when the cover changes, no more grey box around sung words on "
        "two lines, and no more coloured ring around the cover.",
    "Fond sombre, boutons ronds en verre et lecteur en capsule qui flotte":
        "Dark background, round glass buttons and a floating capsule player",
    "Thème Liquid Glass": "Liquid Glass theme",
    "Nouveau thème de base : verre liquide façon Apple. Le menu, le contenu et la barre de lecture deviennent "
    "des plaques de verre qui flottent sur un fond liquide, avec verre dépoli, effet de lentille sur les bords, "
    "reflets et liserés lumineux. Boutons, champs et tuiles en bulles de verre.":
        "New built-in theme: Apple-style liquid glass. The menu, the content and the player bar become glass panels "
        "floating over a liquid background, with frosted glass, a lens effect on the edges, reflections and glowing "
        "rims. Buttons, fields and tiles turn into glass bubbles.",
})
EN.update({
    "Paroles vivantes": "Living lyrics",
    "Fond aux couleurs de la pochette qui dérive doucement, ligne chantée qui s'avance, mots qui se soulèvent, "
    "lueur toujours blanche, lignes lointaines floutées, défilement en vague, pochette qui bat sur les basses.":
        "A background in the cover's colors that drifts slowly, the sung line stepping forward, words lifting up, "
        "an always-white glow, blurred far-away lines, wave scrolling and a cover that beats with the bass.",
})

# ---- refonte « lecteur au centre » + profils d'écoute
EN.update({
    "Ma musique": "My music", "Playlists": "Playlists", "Titres": "Songs", "Artistes": "Artists",
    "Playlist · {n} titres": "Playlist · {n} songs", "Playlist · 1 titre": "Playlist · 1 song",
    "En lecture": "Now playing", "Paroles en karaoké": "Karaoke lyrics",
    "Afficher « Ma musique » (Ctrl+B)": "Show “My music” (Ctrl+B)",
    "Masquer « Ma musique » (Ctrl+B)": "Hide “My music” (Ctrl+B)",
    "Qui écoute ?": "Who's listening?",
    "Chaque profil a ses titres likés, ses playlists, son historique et son bilan.":
        "Each profile has its own liked songs, playlists, history and recap.",
    "Gérer les profils": "Manage profiles", "Terminé": "Done", "Ajouter": "Add", "Ajouter un profil": "Add a profile",
    "1 titre liké": "1 liked song", "{n} titres likés": "{n} liked songs",
    "Modifier le profil": "Edit profile", "Nouveau profil": "New profile",
    "Choisir une photo…": "Choose a photo…", "Choisir une photo": "Choose a photo", "Images": "Images",
    "Utiliser l'initiale": "Use the initial", "Nom du profil": "Profile name", "Ton prénom": "Your first name",
    "Bibliothèque partagée": "Shared library",
    "Les sons importés sont visibles par tous les profils": "Imported songs are visible to every profile",
    "Demander qui écoute au démarrage": "Ask who's listening at startup",
    "Sinon, 4tafy rouvre le dernier profil utilisé": "Otherwise 4tafy reopens the last profile used",
    "Supprimer le profil": "Delete profile", "Annuler": "Cancel", "Enregistrer": "Save",
    "Créer le profil": "Create profile", "Écris un nom": "Type a name",
    "Confirmer : ses likes et playlists seront effacés": "Confirm: its likes and playlists will be erased",
    "changer de profil": "switch profile", "en cours": "current",
    "Modifier mon profil…": "Edit my profile…", "Ajouter un profil…": "Add a profile…",
})
EN.update({
    "Une nouvelle fenêtre": "A brand-new window",
    "Une fine barre d'icônes à gauche, ta musique juste à côté (playlists, titres, artistes) et, sur l'Accueil, "
    "le son en cours en grand avec ses paroles. Ctrl+B replie la colonne.":
        "A slim icon bar on the left, your music right next to it (playlists, songs, artists) and, on Home, the "
        "song playing shown large with its lyrics. Ctrl+B folds the column.",
    "Un profil par personne": "One profile per person",
    "Chacun choisit son nom et sa photo, et garde ses likes, ses playlists, son historique et son bilan. "
    "Clique sur ta photo en bas à gauche pour ajouter un profil ou en changer.":
        "Everyone picks a name and a photo and keeps their own likes, playlists, history and recap. Click your "
        "photo at the bottom left to add or switch profiles.",
    "Des animations plus douces": "Smoother animations",
    "Les pages glissent, les pochettes se fondent, les menus et les messages apparaissent en douceur.":
        "Pages slide, covers cross-fade, and menus and messages fade in gently.",
})

# 1.36 : page Paroles refaite
EN.update({
    "Revenir à la ligne en cours": "Back to the current line", "Réglages des paroles": "Lyrics settings",
    "Plein écran (F11)": "Fullscreen (F11)", "Quitter le plein écran (Échap)": "Exit fullscreen (Esc)",
    "Chercher à nouveau": "Search again", "Annuler la dernière": "Undo last", "Arrêter": "Stop",
    "Retour arrière": "Backspace", "Échap": "Esc", "Espace": "Space",
    "Taille du texte": "Text size", "Petite": "Small", "Moyenne": "Medium", "Grande": "Large", "Décalage": "Offset",
    "Coller des paroles": "Paste lyrics",
    "Remplacer les paroles de ce son par les tiennes": "Replace this song's lyrics with your own",
    "Rien en lecture": "Nothing playing",
    "Lance une musique pour chanter avec ses paroles.": "Play a song to sing along with its lyrics.",
    "Morceau instrumental": "Instrumental track",
    "Pas de paroles à chanter sur ce son.": "There is nothing to sing on this one.",
    "Connexion impossible": "Can't connect",
    "Le service de paroles ne répond pas. Vérifie ta connexion.":
        "The lyrics service isn't responding. Check your connection.",
    "Pas encore de paroles": "No lyrics yet",
    "Aucun service n'a les paroles de ce son. Colle-les, puis cale-les sur la musique.":
        "No service has the lyrics for this song. Paste them, then sync them to the music.",
    "Paroles mot à mot": "Word-by-word lyrics", "Paroles synchronisées": "Synced lyrics",
    "Paroles sans minutage : elles défilent avec le son": "Untimed lyrics: they scroll with the song",
    "Pas de paroles pour ce son": "No lyrics for this song",
    "Calage": "Syncing", "Espace au début de chaque ligne": "Space at the start of each line",
})

# 1.36 : effets revus
EN.update({
    "Mode DJ": "DJ mode",
    "Enchaîne les titres en fondu, sans blanc entre deux sons. Les basses passent d'un titre à l'autre au milieu du "
    "fondu, comme le fait un DJ.":
        "Blends songs together with no gap in between. The bass switches from one song to the next halfway through, "
        "the way a DJ does it.",
    "Trouve les sons en double dans la bibliothèque (même titre écrit autrement ou même lien) et garde le meilleur. "
    "Tu choisis toi-même ce qui part.":
        "Finds duplicate songs in your library (same title spelled differently, or same link) and keeps the best one. "
        "You choose what goes.",
    "Retrouve automatiquement le bon artiste, titre, album, année et genre de tes sons (catalogues publics iTunes et "
    "Deezer) et corrige ceux que tu coches, pochette HD comprise.":
        "Finds the right artist, title, album, year and genre for your songs (public iTunes and Deezer catalogs) and "
        "fixes the ones you tick, HD cover included.",
    "Ralenti + réverbe…": "Slowing down + reverb…", "Mise au même volume…": "Matching the volume…",
    "Accélération…": "Speeding up…", "Découpe…": "Cutting…", "Séparation…": "Separating…",
    "le FLAC / OGG nécessite le composant « soundfile » (pip install soundfile)":
        "FLAC / OGG needs the “soundfile” component (pip install soundfile)",
    "le FLAC / OGG nécessite le composant « soundfile »": "FLAC / OGG needs the “soundfile” component",
    "le MP3 nécessite le composant « lameenc »": "MP3 needs the “lameenc” component",
    "F:{} s de silence retirées": "{} s of silence removed",
    "le son est entièrement silencieux à ce seuil": "the whole song is silent at this threshold",
    "Recherche du passage le plus accrocheur…": "Looking for the catchiest part…",
    "F:Extrait pris à {}:{}": "Clip taken at {}:{}",
    "le son est déjà plus court que l'extrait demandé": "the song is already shorter than the clip you asked for",
    "-9 LUFS (très fort, club)": "-9 LUFS (very loud, club)",
    "Mesure du volume perçu…": "Measuring loudness…", "son silencieux": "silent song",
    "ce son est en mono : la séparation a besoin d'un mixage stéréo":
        "this song is mono: separation needs a stereo mix",
    "≈ 160 à 192 kbit/s": "≈ 160 to 192 kbit/s", "≈ 96 kbit/s ou moins": "≈ 96 kbit/s or less",
    "≈ 256 kbit/s ou plus": "≈ 256 kbit/s or more", "sans coupure nette": "no sharp cutoff",
    "F:≈ 160 à 192 kbit/s  ({} kHz)": "≈ 160 to 192 kbit/s  ({} kHz)",
    "F:≈ 96 kbit/s ou moins  ({} kHz)": "≈ 96 kbit/s or less  ({} kHz)",
    "F:≈ 256 kbit/s ou plus  ({} kHz)": "≈ 256 kbit/s or more  ({} kHz)",
    "F:sans coupure nette  ({} kHz)": "no sharp cutoff  ({} kHz)",
    "F:Aigus présents jusqu'à {} kHz": "Highs present up to {} kHz",
    "Bon": "Good", "Qualité faible": "Low quality", "Saturé": "Clipped", "Très compressé": "Very compressed",
    "Très faible": "Very quiet", "Aucun son à analyser.": "No song to analyze.", "aucune": "none",
    "Recherche des coupures…": "Looking for the cuts…", "F:{} (découpé)": "{} (split)",
    "F:Découpage… {}/{}": "Splitting… {}/{}", "F:Découpage impossible : {}": "Can't split: {}",
    "Ignorer les versions créées avec les effets et le Studio": "Ignore versions made with the effects and the Studio",
    "Écoutes": "Plays", "Aucun doublon trouvé.": "No duplicates found.",
    "F:{} exemplaires : {}": "{} copies: {}",
    "F:{} groupe(s) de doublons, {} son(s) en trop. Coché = à supprimer.":
        "{} duplicate group(s), {} extra song(s). Ticked = to delete.",
    "Supprimer les sons cochés": "Delete ticked songs", "F:Supprimer les sons cochés ({})": "Delete ticked songs ({})",
    "F:Supprimer {} son(s) en double ?\nL'exemplaire gardé prend leur place dans tes playlists.":
        "Delete {} duplicate song(s)?\nThe copy you keep takes their place in your playlists.",
    "F:{} son(s) corrigé(s).": "{} song(s) fixed.",
    "Connexion impossible : les catalogues ne répondent pas.": "Can't connect: the catalogs aren't responding.",
    "les catalogues ne répondent pas": "the catalogs aren't responding",
    "Rien à corriger : tous ces sons ont déjà un album.": "Nothing to fix: all these songs already have an album.",
    "Les pochettes viennent des catalogues publics d'iTunes et de Deezer.":
        "Covers come from the public iTunes and Deezer catalogs.",
    "Toutes les pochettes sont déjà en bonne qualité.": "All covers are already good quality.",
    "Rejoindre l'écoute": "Join in",
    "Le son suit le lecteur 4tafy. Garde cette page ouverte.": "The sound follows the 4tafy player. Keep this page open.",
    "Connexion perdue. 4tafy est-il toujours ouvert ?": "Connection lost. Is 4tafy still open?",
    "Ce navigateur ne sait pas lire le format de ce son.": "This browser cannot play the format of this song.",
    "Écoute avec moi": "Listen with me", "Connexion…": "Connecting…",
    "Karaoké en direct": "Live karaoke",
    "Enlève la voix pendant que tu écoutes, sans toucher à la batterie ni à la basse. Tu peux garder un peu de voix "
    "pour te guider et changer la tonalité. À utiliser avec la page Paroles.":
        "Removes the vocals while you listen, without touching the drums or the bass. You can keep a little of the "
        "vocals as a guide and change the key. Made to go with the Lyrics page.",
    "Enlever la voix": "Remove the vocals", "Voix gardée pour te guider": "Vocals kept as a guide",
    "Tonalité": "Key", "d'origine": "original", "Garder les graves sous": "Keep the bass below",
    "Marche le mieux quand la voix est au centre du morceau, ce qui est presque toujours le cas. L'écho de la voix peut "
    "rester un peu.":
        "Works best when the vocals are in the center of the mix, which is almost always the case. A bit of vocal echo "
        "may remain.",
    "Baisse ou monte la musique pour chanter dans ta voix (le tempo ne change pas)":
        "Lowers or raises the music to fit your voice (the tempo doesn't change)",
    "F:{} demi-tons": "{} semitones", "F:{} demi-ton": "{} semitone",
    "Bonne nuit. La lecture est en pause.": "Good night. Playback is paused.",
    "Continuer la musique après la fin de la file": "Keep the music going after the queue ends",
    "Privilégier un tempo et une tonalité proches": "Prefer a similar tempo and key",
    "Inclure les versions créées avec les effets et le Studio": "Include versions made with the effects and the Studio",
    "Marche avec les sons analysés par le « Détecteur de tonalité »": "Works with songs analyzed by the “Key detector”",
    "Optimisé pour Discord : volume fort et constant (recommandé)": "Optimized for Discord: loud, steady volume (recommended)",
    "Le vocal Discord transmet ton micro en MONO : le pan n'est pas entendu par tes amis en vocal. Il fonctionne en "
    "partage d'écran (Go Live, stéréo) ou si tu écoutes le câble.":
        "Discord voice sends your mic in MONO: your friends won't hear the pan in voice chat. It works with screen "
        "sharing (Go Live, stereo) or if you listen to the cable.",
    "Choisis d'abord une autre sortie que celle que tu écoutes (par exemple un câble virtuel).":
        "First pick a different output from the one you're listening to (a virtual cable, for example).",
    "Retour son : choisis une autre sortie que la tienne": "Sound return: pick a different output from yours",
    "Active d'abord le retour son": "Turn on the sound return first",
    "F:Prochain réveil : {} à {}. Laisse le PC allumé et 4tafy ouvert.":
        "Next alarm: {} at {}. Leave the PC on and 4tafy open.",
    "Réveil !": "Wake up!", "Compter mon temps d'écoute": "Count my listening time",
    "L'écoute est comptée même sans ouvrir cette page. Elle sert aussi à ton bilan 4tafy Wrapped.":
        "Listening is counted even without opening this page. It also feeds your 4tafy Wrapped.",
    "Enchaîner les titres en fondu": "Blend songs together", "Durée du fondu": "Fade length",
    "Sauter les blancs à la fin et au début des titres": "Skip silence at the end and start of songs",
    "Marche avec les playlists, la file d'attente et « Répéter tout », même avec l'égaliseur ou le mode scène. Si tu "
    "répètes un seul titre, il n'y a pas de fondu.":
        "Works with playlists, the queue and “Repeat all”, even with the equalizer or stage mode on. If you repeat a "
        "single song, there is no fade.",
    "Allumer ou éteindre": "Turn on or off",
    "F:L'effet n'a pas pu être appliqué : {}": "The effect couldn't be applied: {}",
    "F:Impossible de lire le 2e son : {}": "Can't read the 2nd song: {}",
    "F:Appliquer ({} sons)": "Apply ({} songs)", "F:Remplacer ({} sons)": "Replace ({} songs)",
    "F:« {} » remplacé par sa version {}": "“{}” replaced by its {} version",
    "F:« {} » ajouté (et à {} playlist(s))": "“{}” added (and to {} playlist(s))", "F:« {} » ajouté": "“{}” added",
    "F:{} : {} son(s) créé(s)": "{}: {} song(s) created", "F:{} : {} son(s) remplacé(s)": "{}: {} song(s) replaced",
    "F:{} : {} son(s) créé(s), {} ignoré(s)": "{}: {} song(s) created, {} skipped",
    "F:{} — arrêté en cours de route": "{} — stopped early", "F:Qualité faible, {}": "Low quality, {}",
    "F:Saturé, {}": "Clipped, {}", "saturé": "clipped", "très compressé": "very compressed", "très faible": "very quiet",
    "saturé, très compressé": "clipped, very compressed", "saturé, très faible": "clipped, very quiet",
    "lundi": "Monday", "mardi": "Tuesday", "mercredi": "Wednesday", "jeudi": "Thursday", "vendredi": "Friday",
    "samedi": "Saturday", "dimanche": "Sunday", "aujourd'hui": "today", "demain": "tomorrow",
    "F:Ajouté à « {} »": "Added to “{}”", "F:Version Studio ({}) de « {} »": "Studio version ({}) of “{}”",
    "F:{} : {} son(s) remplacé(s), {} ignoré(s)": "{}: {} song(s) replaced, {} skipped",
})

_NOTES = zip(("Do", "Do#", "Ré", "Mi♭", "Mi", "Fa", "Fa#", "Sol", "La♭", "La", "Si♭", "Si"),
             ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"))
for _fr, _en in _NOTES:
    EN[f"{_fr} majeur ({_en})"] = f"{_en} major"
    EN[f"{_fr} mineur ({_en}m)"] = f"{_en} minor"
EN.update({"Garder": "Keep", "illisible": "unreadable", "F:{} passage(s)": "{} spot(s)", "recherche…": "searching…",
           "aucune correspondance sûre": "no reliable match"})

EN.update({
    "4tafy web": "4tafy web",
    "Les liens de partage ouvrent maintenant un vrai lecteur dans le navigateur, avec les paroles : celui qui "
    "reçoit ta playlist l'écoute tout de suite, sans rien installer.":
        "Share links now open a real player in the browser, with lyrics: whoever gets your playlist can listen right "
        "away, with nothing to install.",
    "À l'ouverture, 4tafy demande qui écoute : choisis ton profil ou ajoutes-en un. Pour ne plus le voir, ouvre "
    "ton profil et coupe « Demander qui écoute au démarrage ».":
        "When it opens, 4tafy asks who's listening: pick your profile or add one. To stop seeing it, open your profile "
        "and turn off “Ask who's listening at startup”.",
    "Partage depuis l'iPhone": "Share from the iPhone",
    "Dans l'app iPhone, le menu d'une playlist a maintenant « Partager » : tes sons partent sur le site 4tafy et "
    "tu envoies le lien à qui tu veux.":
        "In the iPhone app, a playlist's menu now has \"Share\": your songs go to the 4tafy website and you send the "
        "link to anyone you like.",
    "Mise à jour sur Linux": "Updates on Linux",
    "Le mot de passe est demandé pendant que 4tafy est ouvert. Si tu annules, 4tafy reste ouvert et te donne la "
    "commande à lancer, au lieu de redémarrer en boucle.":
        "The password is asked while 4tafy is open. If you cancel, 4tafy stays open and gives you the command to run, "
        "instead of restarting over and over.",
    "La page Paroles, refaite": "The Lyrics page, redone",
    "Grande pochette, fond aux couleurs du son, mots qui s'allument un par un, plein écran avec F11, taille du texte au "
    "choix. Tu peux coller tes paroles et les caler sur la musique.":
        "Large cover, background in the song's colors, words lighting up one by one, fullscreen with F11, your choice of "
        "text size. You can paste your own lyrics and sync them to the music.",
    "Tous les effets revus": "Every effect reworked",
    "Mode DJ, karaoké, retour Discord, minuteur, réveil, radio… : chaque effet a été testé, réparé et amélioré. Un seul "
    "interrupteur par effet, directement sur sa carte.":
        "DJ mode, karaoke, Discord return, sleep timer, alarm, radio…: every effect was tested, fixed and improved. One "
        "switch per effect, right on its card.",
    "Un meilleur son": "Better sound",
    "Vitesse et tonalité plus propres, voix mieux enlevée, vraie rotation 8D, basses plus nettes. Le Mode DJ et la sortie "
    "haute qualité marchent maintenant avec l'égaliseur et le mode scène.":
        "Cleaner speed and key changes, better vocal removal, true 8D rotation, tighter bass. DJ mode and high-quality "
        "output now work with the equalizer and stage mode.",
    "Corrections": "Fixes",
    "Lecteur du bas bien aligné, changement de son plus fiable, calage des paroles dans le bon sens, et mise à jour "
    "automatique réparée sur Linux.":
        "Bottom player properly aligned, more reliable song changes, lyrics offset going the right way, and automatic "
        "updates fixed on Linux.",

    # ---------------------------------------------------------------- 1.39 : autres sources, passage du profil à 4tafy
    "Autres sources": "Other sources", "Cookies YouTube": "YouTube cookies",
    "Si YouTube demande de ralentir, ou n'a rien de sûr, 4tafy cherche le titre sur SoundCloud.":
        "If YouTube asks to slow down, or has no sure match, 4tafy looks for the song on SoundCloud.",
    "Seulement si le titre, l'artiste et la durée correspondent. Dans un gros import, un titre sur trois est cherché là en "
    "premier.":
        "Only if the title, artist and length match. In a big import, one song in three is looked up there first.",
    "F:Pris sur {} : {} - {}": "Taken from {}: {} - {}",
    "De ton profil à ta musique": "From your profile to your music",
    "Quand tu choisis qui écoute, la fenêtre ne se ferme plus : ta photo passe au centre pendant le chargement, puis se "
    "range dans le menu pendant que 4tafy apparaît autour.":
        "When you pick who's listening, the window no longer closes: your photo moves to the center while 4tafy loads, then "
        "settles into the menu as the app appears around it.",
    "Des pochettes vivantes": "Living covers",
    "Un vinyle sort de la pochette et tourne pendant la lecture, les cartes se penchent sous la souris, la barre de lecture ondule et les playlists s'ouvrent en éventail. Chaque animation se coupe dans Paramètres, « Animations et raccourcis ».":
        "A vinyl slides out of the cover and spins while playing, cards tilt under the mouse, the progress bar ripples and playlists fan out. Each animation can be turned off in Settings, \"Animations and shortcuts\".",
    "Tout chercher avec Ctrl+K": "Search everything with Ctrl+K",
    "Titres, artistes, playlists et phrases des paroles au même endroit. Entrée lance le premier résultat.":
        "Songs, artists, playlists and lyrics in one place. Enter plays the first result.",
    "La file en carrousel": "The queue as a carousel",
    "La page File montre les pochettes en relief : clique sur une pochette, fais-la glisser ou utilise les flèches. La liste est toujours là, en haut à droite.":
        "The Queue page shows covers in perspective: click a cover, drag it or use the arrow keys. The list is still there, at the top right.",
    "Une vraie page artiste": "A real artist page",
    "Sa photo en grand, ses titres que tu écoutes le plus et ses albums, que tu peux ouvrir et importer.":
        "Their photo in large, the songs you play most and their albums, which you can open and import.",
    "Une pastille en haut de l'écran": "A pill at the top of the screen",
    "Quand 4tafy est réduit, le son en cours reste visible en haut de l'écran, avec pause et suivant. Clic droit pour ne plus l'afficher.":
        "When 4tafy is minimized, the current song stays visible at the top of the screen, with pause and next. Right-click to hide it for good.",
    "L'app iPhone refaite": "The iPhone app, redone",
    "Lecteur aux couleurs de la pochette, pochettes à faire glisser pour changer de son, mur de pochettes et nouvelle barre du bas.":
        "A player in the colors of the cover, covers you swipe to change song, a cover wall and a new bottom bar.",
    "Importer des fichiers audio": "Import audio files",
    "Moins d'attente pendant les imports": "Less waiting during imports",
    "Pour chaque titre, 4tafy envoie environ 30 % de demandes en moins à YouTube. Et si YouTube demande quand même de "
    "ralentir, il cherche sur SoundCloud, seulement si le titre, l'artiste et la durée correspondent. Pour le couper : "
    "Paramètres, « Autres sources ».":
        "For each song, 4tafy sends about 30% fewer requests to YouTube. And if YouTube still asks to slow down, it looks on "
        "SoundCloud, only if the title, artist and length match. To turn it off: Settings, “Other sources”.",
    # accueil, mur de pochettes, mode ambiance (1.39)
    "Aucun son ne correspond.": "No song matches.",
    "Couleur": "Color", "Récents": "Recent", "Liste": "List", "Reprendre": "Resume", "Essayer": "Try it",
    "F:{} écoute{}": "{} play{}", "Mode ambiance": "Ambient mode", "Lance d'abord un son.": "Play a song first.",
    "Deux minutes sans rien toucher : il reste la pochette, les paroles et l'heure. Bouge la souris pour revenir. "
    "Raccourci : Ctrl+Maj+A.":
        "After two minutes without touching anything, only the cover, the lyrics and the time remain. Move the mouse to "
        "come back. Shortcut: Ctrl+Shift+A.",
    "Un accueil aux couleurs du son": "A home page in the song's colors",
    "Le son en cours prend toute la largeur, avec ses paroles qui défilent et la suite à droite. À l'ouverture de 4tafy, "
    "« Reprendre » relance le son là où tu l'avais laissé.":
        "The song playing takes the full width, with its lyrics scrolling and what's next on the right. When 4tafy opens, "
        "“Resume” picks the song up where you left it.",
    "Le mur de pochettes": "The cover wall",
    "Ta bibliothèque rangée par couleur, par écoutes ou par date. Plus tu écoutes un son, plus sa pochette est grande. La "
    "liste est toujours là, dernier bouton à droite.":
        "Your library sorted by color, plays or date. The more you play a song, the bigger its cover. The list is still "
        "there: last button on the right.",
    "Deux minutes sans rien toucher : il ne reste que la pochette, les paroles et l'heure. Bouge la souris pour revenir. "
    "Pour l'ouvrir tout de suite : Ctrl+Maj+A.":
        "After two minutes without touching anything, only the cover, the lyrics and the time remain. Move the mouse to come "
        "back. To open it right away: Ctrl+Shift+A.",
    # nouveautés 1.42
    "Les mêmes playlists partout": "The same playlists everywhere",
    "Tes playlists, tes titres likés et tes écoutes deviennent les mêmes sur ton PC, ton Linux et ton iPhone. Pour commencer : Paramètres, « Synchroniser mes appareils ». Tout est chiffré avant de partir, le site 4tafy ne peut rien lire.": "Your playlists, liked songs and plays become the same on your PC, Linux and iPhone. To start: Settings, “Sync my devices”. Everything is encrypted before it leaves, the 4tafy website can't read any of it.",
    "Créer un clip vidéo": "Create a video clip",
    "Clic droit sur un son, « Créer un clip vidéo… » : choisis le passage, 10, 15 ou 30 secondes, et un style avec les paroles, la pochette ou un vinyle. La vidéo est au format des stories et de TikTok.": "Right-click a song, “Create a video clip…”: pick the part, 10, 15 or 30 seconds, and a style with the lyrics, the cover or a vinyl. The video has the stories and TikTok format.",
    "Blind test": "Blind test",
    "Sur l'Accueil : reconnais tes propres sons en quinze secondes, seul ou jusqu'à quatre joueurs, chacun son tour. La pochette devient nette avec le temps.": "On Home: recognise your own songs in fifteen seconds, alone or with up to four players taking turns. The cover sharpens over time.",
    "Succès et niveaux": "Achievements and levels",
    "Ton niveau monte avec tes heures d'écoute, et seize succès se débloquent au fil du temps. À retrouver sur l'Accueil.": "Your level goes up with your listening hours, and sixteen achievements unlock over time. Find them on Home.",
    "Pluie, et des barres sans attente": "Rain, and bars without the wait",
    "Nouveau style du mode cinéma : des gouttes glissent sur la pochette floue. Et les barres du son sous le titre s'affichent presque tout de suite, au lieu de plusieurs secondes.": "A new cinema style: drops slide over the blurred cover. And the sound bars under the title show up almost at once, instead of after several seconds.",
    # plein écran (1.41)
    "Plein écran sans attendre": "Full screen without the wait",
    "Agrandir la fenêtre ou appuyer sur F11 ne bloque plus 4tafy pendant plusieurs secondes. Avec le thème Liquid Glass, "
    "la barre de lecture ne passe plus par-dessus le mode cinéma.":
        "Maximizing the window or pressing F11 no longer freezes 4tafy for several seconds. With the Liquid Glass theme, "
        "the player bar no longer covers cinema mode.",
    # mode cinéma (1.40)
    "Mode cinéma (Ctrl+Maj+C)": "Cinema mode (Ctrl+Shift+C)", "Quitter le mode cinéma (Échap)": "Leave cinema mode (Esc)",
    "Film": "Film", "Spectre": "Spectrum", "Reflet": "Mirror", "Mur": "Wall", "Kaléidoscope": "Kaleidoscope",
    "Le mode cinéma": "Cinema mode",
    "Le nouveau bouton à côté du cœur met le son en cours sur tout l'écran, sans les paroles. Six styles faits avec la "
    "pochette : Film, Vinyle, Spectre, Reflet, Mur et Kaléidoscope. Bouge la souris pour voir les commandes, flèches pour "
    "changer de style, Échap pour revenir.":
        "The new button next to the heart shows the current song across the whole screen, without the lyrics. Six styles "
        "made from the cover: Film, Vinyl, Spectrum, Mirror, Wall and Kaleidoscope. Move the mouse to see the controls, "
        "use the arrows to change style, Esc to go back.",
    # ---------------------------------------------------------------- 1.42 : synchro, clips, blind test, succès
    "Oiseau de nuit": "Night owl",
    "50 écoutes la nuit": "50 plays at night",
    "7 jours d'affilée": "7 days in a row",
    "Une semaine sans pause": "A whole week, no break",
    "10 heures": "10 hours",
    "100 heures": "100 hours",
    "1 000 heures": "1,000 hours",
    "Le début d'une histoire": "The start of a story",
    "Cœur ouvert": "Open heart",
    "100 titres likés": "100 liked songs",
    "Explorateur": "Explorer",
    "50 artistes écoutés": "50 artists played",
    "Lève-tôt": "Early bird",
    "50 écoutes le matin": "50 plays in the morning",
    "Oreille absolue": "Perfect pitch",
    "10 bonnes réponses sur 10 au blind test": "10 out of 10 in the blind test",
    "Le même son écouté 100 fois": "The same song played 100 times",
    "Le temps passe vite": "Time flies",
    "Marathon": "Marathon",
    "5 heures d'écoute dans la journée": "5 hours of music in one day",
    "Collectionneur": "Collector",
    "500 sons dans la bibliothèque": "500 songs in the library",
    "Réalisateur": "Director",
    "Un premier clip vidéo créé": "Your first video clip",
    "Un mois d'affilée": "A month in a row",
    "30 jours sans pause": "30 days, no break",
    "Bien rangé": "Well organised",
    "Un an ensemble": "One year together",
    "Un an depuis ton premier son": "One year since your first song",
    "Une vie en musique": "A life in music",
    "F:Encore {} avant le niveau {}": "{} to go until level {}",
    "Chaque niveau demande une heure d'écoute de plus que le précédent.": "Each level takes one more hour of listening than the one before.",
    "écoutées": "played",
    "succès": "achievements",
    "Succès": "Achievements",
    "jours d'affilée": "days in a row",
    "Succès débloqué :": "Achievement unlocked:",
    "Niveau": "Level",
    "Succès et niveau": "Achievements and level",
    "Reconnais tes sons, seul ou à plusieurs": "Recognise your songs, alone or with friends",
    "Quel est ce son ?": "What song is this?",
    "Un extrait de ta bibliothèque, quatre réponses, quinze secondes. Plus tu réponds vite, plus tu marques de points.": "A snippet from your library, four answers, fifteen seconds. The faster you answer, the more points you score.",
    "Avec quels sons": "Which songs",
    "Nombre de manches": "Number of rounds",
    "Joueurs, chacun son tour": "Players, taking turns",
    "F:Joueur {}": "Player {}",
    "Commencer": "Start",
    "Rejouer": "Play again",
    "Changer les réglages": "Change the settings",
    "F:Manche {} sur {}": "Round {} of {}",
    "Temps écoulé": "Time's up",
    "Raté": "Missed",
    "Il faut au moins 4 sons différents. Choisis une autre liste.": "You need at least 4 different songs. Choose another list.",
    "F:À toi, {}": "Your turn, {}",
    "Bien joué": "Well done",
    "F:{} bonne(s) réponse(s) sur {}": "{} right out of {}",
    "F:{} points": "{} points",
    "F:{} gagne": "{} wins",
    "La pochette devient nette avec le temps": "The cover sharpens over time",
    "Égalité": "It's a tie",
    "secondes": "seconds",
    "Écouter le passage": "Play this part",
    "Enregistrer la vidéo": "Save the video",
    "Vidéo enregistrée": "Video saved",
    "Vidéo annulée": "Video cancelled",
    "Vidéo impossible :": "Couldn't make the video:",
    "Créer un clip": "Create a clip",
    "Créer un clip vidéo…": "Create a video clip…",
    "Choisis un passage et un style : la vidéo est prête pour TikTok, Reels et les stories.": "Pick a part and a style: the video is ready for TikTok, Reels and stories.",
    "Ce son n'est plus sur le disque.": "This song is no longer on the disk.",
    "Cet ordinateur ne sait pas créer de vidéo (codec H.264 absent).": "This computer can't create videos (no H.264 codec).",
    "Pas de paroles minutées pour ce son.": "No timed lyrics for this song.",
    "Afficher": "Show",
    "Pluie": "Rain",
    "Synchro": "Sync",
    "Mes appareils": "My devices",
    "Synchroniser mes appareils": "Sync my devices",
    "Mêmes playlists, titres likés et écoutes sur tes PC et ton iPhone.": "Same playlists, liked songs and plays on your PCs and iPhone.",
    "Code affiché sur l'autre appareil": "Code shown on the other device",
    "Télécharger": "Download",
    "Synchroniser": "Sync now",
    "Synchronisation…": "Syncing…",
    "Arrêter la synchro…": "Stop syncing…",
    "Arrêter la synchro": "Stop syncing",
    "Seulement ici": "Only here",
    "Partout": "Everywhere",
    "Code copié": "Code copied",
    "Relier": "Link",
    "Premier appareil": "First device",
    "Tes playlists et tes sons restent sur chaque appareil, ils ne se mettront simplement plus à jour entre eux.": "Your playlists and songs stay on each device, they just stop updating each other.",
    "Pas de connexion : la synchro reprendra toute seule.": "No connection: sync will resume by itself.",
    "Synchro arrêtée depuis un autre appareil": "Sync was stopped from another device",
    "Désactivée": "Off",
    "Prête": "Ready",
    "À jour, à l'instant": "Up to date, just now",
    "Tes playlists, tes titres likés et tes écoutes deviennent les mêmes sur ton PC, ton Linux et ton iPhone. Tout est chiffré ici avant de partir : le site 4tafy ne peut rien lire.": "Your playlists, liked songs and plays become the same on your PC, Linux and iPhone. Everything is encrypted here before it leaves: the 4tafy website can't read any of it.",
    "Créer ma synchro": "Create my sync",
    "J'ai déjà une synchro sur un autre appareil": "I already sync on another device",
    "Ajouter un appareil": "Add a device",
    "iPhone : scanne le QR code avec l'appareil photo. PC ou Linux : ouvre cette fenêtre dans son 4tafy et tape le code.": "iPhone: scan the QR code with the camera. PC or Linux: open this window in its 4tafy and type the code.",
    "Garde ce code pour toi : il donne accès à tes playlists.": "Keep this code to yourself: it gives access to your playlists.",
    "Télécharger ici les sons ajoutés ailleurs": "Download songs added elsewhere here",
    "F:{} son(s) à télécharger ici.": "{} song(s) to download here.",
    "F:{} son(s) seulement sur un autre appareil (fichiers perso ou introuvables).": "{} song(s) only on another device (personal files or not found).",
    "Ce code n'est pas bon : il fait 20 lettres et chiffres, par exemple 4T2K-…": "This code isn't right: it has 20 letters and digits, for example 4T2K-…",
    "F:{} son(s) en téléchargement": "{} song(s) downloading",
    "Un import est déjà en cours, réessaie après.": "An import is already running, try again after it.",
    "Un autre appareil synchronise en même temps, nouvel essai bientôt.": "Another device is syncing at the same time, retrying soon.",
    "F:À jour, il y a {} min": "Up to date, {} min ago",
    "F:À jour, il y a {} h": "Up to date, {} h ago",
    "données de synchro illisibles": "The sync data can't be read",
    "F:Synchro impossible : {}": "Couldn't sync: {}",
}
)
