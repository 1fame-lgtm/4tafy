"""NOUVEAUTÉS : bouton en haut à droite qui montre ce qui a changé dans la dernière mise à jour.
Un point de couleur s'allume tant que les nouveautés de la version installée n'ont pas été ouvertes.
À chaque release : ajouter la nouvelle version EN PREMIER dans NEWS (et ses textes anglais dans lang_en.py)."""
from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from . import graphics as gfx
from .config import VERSION
from .themes import qcolor

# version → [(icône, titre, détail)] ; la plus récente d'abord
NEWS = [
    ("1.42", [
        ("repeat", "Les mêmes playlists partout",
         "Tes playlists, tes titres likés et tes écoutes deviennent les mêmes sur ton PC, ton Linux et ton iPhone. Pour commencer : Paramètres, « Synchroniser mes appareils ». Tout est chiffré avant de partir, le site 4tafy ne peut rien lire."),
        ("cinema", "Créer un clip vidéo",
         "Clic droit sur un son, « Créer un clip vidéo… » : choisis le passage, 10, 15 ou 30 secondes, et un style avec les paroles, la pochette ou un vinyle. La vidéo est au format des stories et de TikTok."),
        ("quiz", "Blind test",
         "Sur l'Accueil : reconnais tes propres sons en quinze secondes, seul ou jusqu'à quatre joueurs, chacun son tour. La pochette devient nette avec le temps."),
        ("trophy", "Succès et niveaux",
         "Ton niveau monte avec tes heures d'écoute, et seize succès se débloquent au fil du temps. À retrouver sur l'Accueil."),
        ("note", "Pluie, et des barres sans attente",
         "Nouveau style du mode cinéma : des gouttes glissent sur la pochette floue. Et les barres du son sous le titre s'affichent presque tout de suite, au lieu de plusieurs secondes."),
    ]),
    ("1.41", [
        ("cinema", "Plein écran sans attendre",
         "Agrandir la fenêtre ou appuyer sur F11 ne bloque plus 4tafy pendant plusieurs secondes. Avec le thème Liquid "
         "Glass, la barre de lecture ne passe plus par-dessus le mode cinéma."),
    ]),
    ("1.40", [
        ("cinema", "Le mode cinéma",
         "Le nouveau bouton à côté du cœur met le son en cours sur tout l'écran, sans les paroles. Six styles faits avec "
         "la pochette : Film, Vinyle, Spectre, Reflet, Mur et Kaléidoscope. Bouge la souris pour voir les commandes, "
         "flèches pour changer de style, Échap pour revenir."),
    ]),
    ("1.39", [
        ("home", "Un accueil aux couleurs du son",
         "Le son en cours prend toute la largeur, avec ses paroles qui défilent et la suite à droite. À l'ouverture de "
         "4tafy, « Reprendre » relance le son là où tu l'avais laissé."),
        ("grid", "Le mur de pochettes",
         "Ta bibliothèque rangée par couleur, par écoutes ou par date. Plus tu écoutes un son, plus sa pochette est "
         "grande. La liste est toujours là, dernier bouton à droite."),
        ("mic", "Mode ambiance",
         "Deux minutes sans rien toucher : il ne reste que la pochette, les paroles et l'heure. Bouge la souris pour "
         "revenir. Pour l'ouvrir tout de suite : Ctrl+Maj+A."),
        ("person", "De ton profil à ta musique",
         "Quand tu choisis qui écoute, la fenêtre ne se ferme plus : ta photo passe au centre pendant le chargement, "
         "puis se range dans le menu pendant que 4tafy apparaît autour."),
        ("download", "Moins d'attente pendant les imports",
         "Pour chaque titre, 4tafy envoie environ 30 % de demandes en moins à YouTube. Et si YouTube demande quand même "
         "de ralentir, il cherche sur SoundCloud, seulement si le titre, l'artiste et la durée correspondent. Pour le "
         "couper : Paramètres, « Autres sources »."),
        ("note", "Des pochettes vivantes",
         "Un vinyle sort de la pochette et tourne pendant la lecture, les cartes se penchent sous la souris, la barre de lecture ondule et les playlists s'ouvrent en éventail. Chaque animation se coupe dans Paramètres, « Animations et raccourcis »."),
        ("search", "Tout chercher avec Ctrl+K",
         "Titres, artistes, playlists et phrases des paroles au même endroit. Entrée lance le premier résultat."),
        ("queue", "La file en carrousel",
         "La page File montre les pochettes en relief : clique sur une pochette, fais-la glisser ou utilise les flèches. La liste est toujours là, en haut à droite."),
        ("person", "Une vraie page artiste",
         "Sa photo en grand, ses titres que tu écoutes le plus et ses albums, que tu peux ouvrir et importer."),
        ("mini", "Une pastille en haut de l'écran",
         "Quand 4tafy est réduit, le son en cours reste visible en haut de l'écran, avec pause et suivant. Clic droit pour ne plus l'afficher."),
        ("phone", "L'app iPhone refaite",
         "Lecteur aux couleurs de la pochette, pochettes à faire glisser pour changer de son, mur de pochettes et nouvelle barre du bas."),
    ]),
    ("1.38", [
        ("phone", "4tafy web",
         "Les liens de partage ouvrent maintenant un vrai lecteur dans le navigateur, avec les paroles : celui qui "
         "reçoit ta playlist l'écoute tout de suite, sans rien installer."),
        ("person", "Qui écoute ?",
         "À l'ouverture, 4tafy demande qui écoute : choisis ton profil ou ajoutes-en un. Pour ne plus le voir, ouvre "
         "ton profil et coupe « Demander qui écoute au démarrage »."),
    ]),
    ("1.37", [
        ("phone", "Partage depuis l'iPhone",
         "Dans l'app iPhone, le menu d'une playlist a maintenant « Partager » : tes sons partent sur le site 4tafy et "
         "tu envoies le lien à qui tu veux."),
        ("sparkle", "Mise à jour sur Linux",
         "Le mot de passe est demandé pendant que 4tafy est ouvert. Si tu annules, 4tafy reste ouvert et te donne la "
         "commande à lancer, au lieu de redémarrer en boucle."),
    ]),
    ("1.36", [
        ("mic", "La page Paroles, refaite",
         "Grande pochette, fond aux couleurs du son, mots qui s'allument un par un, plein écran avec F11, taille du "
         "texte au choix. Tu peux coller tes paroles et les caler sur la musique."),
        ("wand", "Tous les effets revus",
         "Mode DJ, karaoké, retour Discord, minuteur, réveil, radio… : chaque effet a été testé, réparé et amélioré. "
         "Un seul interrupteur par effet, directement sur sa carte."),
        ("sliders", "Un meilleur son",
         "Vitesse et tonalité plus propres, voix mieux enlevée, vraie rotation 8D, basses plus nettes. Le Mode DJ et la "
         "sortie haute qualité marchent maintenant avec l'égaliseur et le mode scène."),
        ("sparkle", "Corrections",
         "Lecteur du bas bien aligné, changement de son plus fiable, calage des paroles dans le bon sens, et mise à "
         "jour automatique réparée sur Linux."),
    ]),
    ("1.35", [
        ("home", "Une nouvelle fenêtre",
         "Une fine barre d'icônes à gauche, ta musique juste à côté (playlists, titres, artistes) et, sur l'Accueil, "
         "le son en cours en grand avec ses paroles. Ctrl+B replie la colonne."),
        ("person", "Un profil par personne",
         "Chacun choisit son nom et sa photo, et garde ses likes, ses playlists, son historique et son bilan. "
         "Clique sur ta photo en bas à gauche pour ajouter un profil ou en changer."),
        ("sparkle", "Des animations plus douces",
         "Les pages glissent, les pochettes se fondent, les menus et les messages apparaissent en douceur."),
    ]),
    ("1.34", [
        ("download", "YouTube plus fiable",
         "4tafy embarque le moteur JavaScript que YouTube demande maintenant : tous les formats sont de nouveau "
         "disponibles. Quand YouTube demande de ralentir, 4tafy fait une pause puis reprend tout seul, sans perdre "
         "de son."),
        ("history", "Écoutes et sauvegardes",
         "Une écoute compte après 30 secondes écoutées. Ta bibliothèque est copiée chaque jour (les 7 derniers "
         "jours sont gardés)."),
        ("sparkle", "4tafy sur Linux",
         "Un paquet .deb pour Debian et Ubuntu est disponible sur la page de téléchargement."),
    ]),
    ("1.33", [
        ("sliders", "Beaucoup moins de mémoire",
         "4tafy démarre avec environ 3 fois moins de mémoire, et ne garde plus en mémoire les sons déjà écoutés "
         "(la mémoire ne monte plus au fil des heures)."),
    ]),
    ("1.32", [
        ("mix", "Panneau de mix",
         "« Mixer ces 2 sons » ouvre une timeline avec les ondes des deux sons : glisse-les à la souris pour les "
         "caler, écoute le résultat avec le bouton lecture, puis crée le mix."),
    ]),
    ("1.31", [
        ("list", "Sélection au clic droit",
         "Maintiens le clic droit sur un son et glisse vers le bas : tous les sons survolés se sélectionnent. "
         "Au relâché, le menu s'ouvre pour toute la sélection. Ctrl et Maj + clic marchent toujours."),
    ]),
    ("1.30", [
        ("mix", "Mixer 2 sons",
         "Sélectionne 2 sons, clic droit, « Mixer ces 2 sons » : ils sont superposés en un seul son, avec le volume "
         "de chacun, un décalage possible et une pochette qui mélange les deux, marquée MIX."),
        ("dots", "Menu du clic droit",
         "Chaque action du clic droit sur un son a maintenant son icône."),
    ]),
    ("1.29", [
        ("brush", "Plus de thèmes",
         "Dans Personnaliser, « Découvrir plus de thèmes » ouvre la page des packs sur le site 4tafy, avec un aperçu "
         "de chaque thème. « Importer un thème… » prend maintenant le .zip du pack tel quel, sans le décompresser."),
        ("help", "Besoin d'aide ?",
         "Nouveau dans le menu de l'engrenage : il ouvre la page d'aide du site, avec les questions les plus "
         "courantes (installation, imports, paroles, iPhone, partage en ligne)."),
    ]),
    ("1.28", [
        ("link", "Partage en ligne",
         "Dans « Envoyer vers l'iPhone », « Créer un lien en ligne » envoie les playlists cochées sur le site 4tafy. "
         "Le lien marche de partout, sans être sur le même Wi-Fi : écoute et téléchargement dans un navigateur, ou "
         "« Ouvrir dans 4tafy » sur iPhone. Il s'efface tout seul au bout de 7 jours."),
    ]),
    ("1.27", [
        ("brush", "Liquid Glass refait",
         "Le thème Liquid Glass suit maintenant le modèle : fond sombre uni, petits boutons ronds en verre, "
         "recherche en pilule et lecteur en capsule de verre qui flotte en bas de la fenêtre."),
        ("mic", "Paroles corrigées",
         "Plus de rectangles plus clairs dans le fond quand la pochette change, plus de boîte grise autour des mots "
         "chantés sur deux lignes, et plus de contour de couleur autour de la pochette."),
    ]),
    ("1.26", [
        ("brush", "Thème Liquid Glass",
         "Nouveau thème de base : verre liquide façon Apple. Le menu, le contenu et la barre de lecture deviennent "
         "des plaques de verre qui flottent sur un fond liquide, avec verre dépoli, effet de lentille sur les bords, "
         "reflets et liserés lumineux. Boutons, champs et tuiles en bulles de verre."),
        ("mic", "Paroles vivantes",
         "Fond aux couleurs de la pochette qui dérive doucement, ligne chantée qui s'avance, mots qui se soulèvent, "
         "lueur toujours blanche, lignes lointaines floutées, défilement en vague, pochette qui bat sur les basses."),
    ]),
    ("1.25", [
        ("list", "Défilement tout doux",
         "La molette fait glisser les pages et les listes en douceur au lieu de sauter d'un coup, et les sons qui "
         "entrent à l'écran apparaissent en fondu en glissant un peu. Se coupe avec « Animations » dans Personnaliser."),
    ]),
    ("1.24", [
        ("list", "Sélection plus douce",
         "Un titre sélectionné n'est plus rempli de la couleur d'accent : verre teinté, fin contour et petite barre "
         "d'accent, le texte reste lisible. Menus et listes déroulantes adoucis de la même façon."),
        ("play", "Lecture qui brille",
         "La barre de progression se remplit en dégradé avec un point lumineux au bout, et le bouton lecture respire "
         "doucement pendant la musique."),
    ]),
    ("1.23", [
        ("sparkle", "Une interface qui s'allume sous la souris",
         "Quadrillage en fond qui s'illumine autour du curseur, cartes et lignes qui brillent au survol, pochettes qui "
         "zooment, onde au clic, cartes de l'accueil qui apparaissent l'une après l'autre et repère du menu qui glisse. "
         "Tout se règle dans Personnaliser."),
    ]),
    ("1.22", [
        ("repeat", "Ctrl+R relance 4tafy",
         "Ferme et rouvre 4tafy d'un coup (la musique reprend en pause au même endroit). La répétition passe sur Ctrl+Maj+R. "
         "Le changement de langue et la mise à jour relancent de nouveau 4tafy correctement."),
    ]),
    ("1.21", [
        ("library", "Tes Daily Mix",
         "Sur l'accueil, jusqu'à 6 mixes faits à partir de tes artistes les plus écoutés et de ceux qui vont avec. "
         "Ils changent chaque jour, et « Enregistrer comme playlist » garde celui qui te plaît."),
        ("repeat", "Faits pour toi",
         "En boucle (ce que tu écoutes le plus en ce moment), Souvenirs (tes anciens favoris) et Jamais écoutés "
         "(les sons de ta bibliothèque que tu n'as encore jamais lancés)."),
    ]),
    ("1.20", [
        ("search", "La barre du haut trouve de nouveaux sons",
         "« Que veux-tu écouter ? » cherche en ligne comme l'accueil : sons et playlists à ajouter en un clic."),
        ("brush", "Fond d'écran GIF et vidéo",
         "Personnaliser > Fond d'écran accepte les GIF animés et les vidéos (MP4, WebM, MOV), muettes et en boucle. "
         "L'animation se met en pause quand 4tafy est réduit."),
        ("sparkle", "Un seul 4tafy à la fois",
         "Même en cliquant dix fois sur l'icône, un seul 4tafy se lance : les autres ramènent simplement sa fenêtre."),
    ]),
    ("1.19.1", [
        ("play", "Curseur de volume réparé",
         "La poignée du volume était coupée par le bord de la fenêtre : la barre du bas fait de la place à tous "
         "ses boutons et la poignée reste ronde et entière."),
    ]),
    ("1.19", [
        ("sidebar", "Menu de gauche repliable",
         "Bouton en haut à gauche (ou Ctrl+B) : il ne reste que les icônes et les pochettes, plus de place pour la musique."),
        ("queue", "File d'attente à droite",
         "Le bouton file d'attente (ou Ctrl+Q) ouvre un panneau qui glisse sur la page, sans quitter ce que tu regardais."),
        ("grid", "Bibliothèque en grille",
         "Bascule liste / grille à côté du filtre : toutes tes pochettes en grand."),
        ("plus", "Glisser un son sur une playlist",
         "Attrape un son dans une liste et lâche-le sur une playlist du menu de gauche pour l'y ajouter."),
        ("play", "Bulle sur la barre de lecture et corrections",
         "Au survol, une bulle montre le moment visé et la phrase chantée. La vitesse marche aussi en sortie haute "
         "qualité, la molette ne change plus le volume, la poignée du volume est réparée."),
    ]),
    ("1.18", [
        ("play", "Vitesse de lecture",
         "Bouton « 1× » dans la barre du bas : 1,25×, 0,8× en un clic, plus de choix au clic droit, tonalité gardée."),
        ("home", "Accueil selon l'heure",
         "Bonjour, bon après-midi, bonsoir ou bonne nuit, et une section avec ce que tu écoutes le plus à cette heure-ci."),
        ("sparkle", "Fond qui bouge avec la musique",
         "Des lueurs douces à la couleur de la pochette respirent au rythme du son (désactivable dans Paramètres)."),
        ("brush", "Playlists colorées et petites animations",
         "Le haut des playlists prend la couleur de leur pochette. Boutons, menus et messages s'animent en douceur."),
        ("mini", "Un seul mini-lecteur",
         "L'ancien plugin est fusionné : option « Mini-lecteur quand je réduis 4tafy » dans Paramètres. "
         "Les coins arrondis de la fenêtre sont corrigés."),
    ]),
    ("1.17", [
        ("search", "Barre de recherche en haut",
         "Bouton Accueil et grande recherche au centre du haut, qui s'agrandit avec la fenêtre."),
        ("gear", "Outils dans le rouage",
         "Importer, Studio, Effets, Personnaliser et Paramètres sont dans le rouage tout en haut à droite."),
        ("play", "Activité Discord",
         "Ton profil Discord affiche « Écoute 4tafy » avec le son en cours et un bouton pour télécharger 4tafy. "
         "Automatique, désactivable dans Paramètres."),
    ]),
    ("1.16", [
        ("sparkle", "Couleurs de la pochette",
         "La barre du bas prend en douceur la couleur de la pochette du son en cours (désactivable dans Paramètres)."),
        ("eq", "Forme d'onde",
         "Passe la souris sur la barre de progression : elle se transforme en forme du son, pour voir où sont les "
         "drops. Un clic pour y aller."),
        ("mini", "Mini-lecteur",
         "Bouton à côté de la file d'attente (ou Ctrl+M) : une petite fenêtre toujours visible pour piloter la musique."),
        ("play", "La musique continue quand tu fermes",
         "Fermer 4tafy le laisse près de l'horloge : clic pour revenir, clic droit → Quitter pour fermer."),
        ("wand", "Effets plus propres et choix des sons",
         "Sped up, tonalité, réverbe, compression, lo-fi, 8D et séparateur de voix sonnent mieux. Dans Effets et "
         "Studio, les sons se choisissent dans une liste avec pochettes, recherche et cases à cocher."),
    ]),
    ("1.15.1", [
        ("phone", "iPhone : l'ajout de sons remarche",
         "YouTube a changé sa façon de donner les sons : sur iPhone, l'ajout chargeait sans fin. C'est réparé, et "
         "un son qui n'arrive pas affiche maintenant un message au lieu de charger pour toujours."),
    ]),
    ("1.15", [
        ("dots", "Menus plus courts",
         "Le clic droit sur un son ou une playlist ne montre plus que l'essentiel. Le reste (Studio, effets, "
         "modifier, exporter…) est rangé sous « Plus »."),
        ("search", "Ajouter en un clic",
         "Dans la recherche, clique sur un son : il est ajouté à ta bibliothèque et se lance dès qu'il est prêt."),
        ("phone", "iPhone : ajouts même app fermée",
         "Sur iPhone, les sons trouvés continuent de se télécharger quand tu fermes l'app ou verrouilles le "
         "téléphone."),
    ]),
    ("1.14", [
        ("link", "Partager une playlist avec un lien",
         "Clic droit sur une playlist → « Partager la playlist » : un lien à envoyer à qui tu veux (WhatsApp, SMS, "
         "Discord…), ou un QR code. Ton pote l'ouvre sur iPhone ou le colle dans 4tafy sur PC, et la playlist "
         "s'ajoute. Rien à mémoriser, ton PC n'a pas besoin d'être allumé."),
        ("gear", "Paramètres plus clairs",
         "Une carte par sujet (Général, Lecture, Sortie du son, Qualité audio, Imports, Spotify, Mises à jour…), "
         "chaque réglage sur sa ligne avec un interrupteur."),
    ]),
    ("1.13", [
        ("phone", "Tes playlists sur l'iPhone",
         "Clic droit sur une playlist → « Envoyer vers l'iPhone » : scanne le QR code avec l'iPhone, c'est copié par "
         "le Wi-Fi, sans compte ni serveur. Et sur l'Accueil, un tuto pour installer 4tafy sur iPhone."),
        ("plus", "Ajouter, plus simple",
         "Un bouton « Ajouter » en haut à droite regroupe tout : lien copié, fichiers, dossier, playlist. "
         "Et Ctrl+V n'importe où importe le lien que tu viens de copier."),
        ("download", "Playlists Spotify en entier",
         "Plus de limite à 100 titres avec ta clé Spotify gratuite (Paramètres → Imports). Les playlists se "
         "téléchargent aussi plus vite : 4 sons à la fois par défaut, réglable."),
    ]),
    ("1.12", [
        ("volume", "Sortie haute qualité",
         "Tous les sons passent maintenant par la chaîne 4tafy (48 kHz, 32 bits flottants), même sans effet. "
         "Presque tous les sons décodés dépassent le maximum : à fort volume, ils ne saturent plus, les crêtes sont "
         "adoucies. Aux volumes normaux, rien n'est touché."),
        ("play", "Plus aucun clic",
         "Pause, reprise et changement de son en fondu. Après une longue pause, la sortie son se ferme : le PC peut "
         "se mettre en veille."),
        ("download", "4tafy sur iPhone",
         "Une app iPhone avec les mêmes fonctions (bibliothèque, paroles, égaliseur, mode scène, Studio). "
         "Installation et mises à jour automatiques avec SideStore ou AltStore : voir IPHONE.md sur GitHub."),
    ]),
    ("1.11", [
        ("mic", "Beaucoup plus de paroles",
         "Recherche plus fine (titres « Studio », « Ultra Slowed »…), Genius en secours, et les versions Studio "
         "reprennent les paroles de l'original. Paroles sans minutage : « Caler les paroles » (Espace à chaque "
         "ligne). Introuvables : « Ajouter les paroles »."),
        ("volume", "Qualité audio au maximum",
         "Le son en direct (égaliseur, mode scène…) passe en 48 kHz et 32 bits flottants, sans conversion en plus. "
         "Paramètres → Qualité audio : « Améliorer » re-télécharge en Opus les sons pris avant en AAC 128 kb/s."),
        ("person", "Suivre des artistes",
         "Bouton « Suivre » sur la page d'un artiste : ses nouveaux sons passent en premier dans « Nouvelles "
         "sorties », et une notification te prévient quand il en sort un."),
    ]),
    ("1.10", [
        ("sparkle", "4tafy Wrapped",
         "Ton année en musique en une image à partager en story : minutes d'écoute, ton son de l'année, tes top "
         "artistes et sons. Sur l'accueil : « Ton bilan »."),
        ("play", "Reprendre où tu t'étais arrêté",
         "Au lancement, 4tafy rouvre le son, le moment et la file d'attente d'avant, en pause. Réglable dans "
         "Paramètres."),
        ("queue", "Glisser-déposer",
         "Change l'ordre des sons d'une playlist, de la file d'attente et de tes playlists (barre de gauche) en "
         "les faisant glisser."),
        ("eq", "Égaliseur plus propre",
         "Basses boostées sans son écrasé ni grésillement : sur les coups les plus forts, c'est le boost qui recule "
         "un instant. Curseurs et préréglages changent sans clic, et le panneau ne se ferme plus tout seul."),
        ("volume", "Son en direct plus stable",
         "Avec le mode scène, l'égaliseur ou le karaoké en direct : plus de petits sauts ni de coupures, même quand "
         "l'appli travaille. Le début des sons n'est plus coupé et le son suivant est préparé à l'avance."),
    ]),
    ("1.09", [
        ("stage", "Mode scène",
         "Nouveau bouton à gauche de l'égaliseur : écoute tes sons comme en concert, du petit bar au stade. Choisis "
         "ta place sur le plan : devant la scène, au fond, sur le côté. Remplace la spatialisation 3D."),
    ]),
    ("1.08", [
        ("search", "Rechercher des playlists",
         "La recherche de l'accueil trouve aussi des playlists : ouvre-en une pour voir ses sons, ou importe-la "
         "entière en un clic. Les liens Deezer s'importent aussi."),
        ("eq", "Égaliseur en direct",
         "Nouveau bouton à côté du micro des paroles : 6 curseurs et des préréglages, appliqués à tout ce que tu "
         "écoutes."),
        ("wand", "Effets & outils",
         "La page Plugins devient « Effets » : plus simple, 25 effets et outils gardés, plus d'installation de "
         "plugins."),
    ]),
    ("1.07", [
        ("note", "Nouvelles sorties de tes artistes",
         "Sur l'accueil : les sons sortis ces deux derniers mois par les artistes que tu écoutes le plus, à "
         "ajouter en un clic."),
        ("volume", "4tafy dans Windows",
         "Le son en cours s'affiche dans le panneau multimédia de Windows (touches de volume) et sur l'écran de "
         "verrouillage. Les touches multimédia du clavier et les boutons du casque pilotent 4tafy, même réduit."),
        ("search", "Retrouver un son par ses paroles",
         "Tape une phrase entendue dans la recherche à gauche : le son apparaît avec la ligne trouvée. Les "
         "paroles se téléchargent toutes seules en arrière-plan."),
    ]),
    ("1.06", [
        ("person", "Page Artiste",
         "Clique sur le nom d'un artiste (liste des titres, lecteur, paroles, recherche en ligne) : tous ses sons "
         "de ta bibliothèque, et ses titres populaires à ajouter en un clic."),
        ("sparkle", "Nouveautés",
         "Ce bouton liste ce qui change à chaque mise à jour. Un point s'allume quand il y a du nouveau."),
        ("brush", "Pack de thèmes n° 2",
         "24 nouveaux thèmes à télécharger avec la mise à jour : Aurore boréale, Cyberpunk, Marbre & Or, "
         "Pixel rétro… Personnaliser → Mes thèmes → Charger un pack de thèmes."),
    ]),
    ("1.05", [
        ("mic", "Nouvel écran des paroles",
         "Pochette ronde qui bouge avec la musique, commandes de lecture et paroles karaoké à côté, sur un fond "
         "aux couleurs de la pochette."),
        ("note", "Son sans perte (FLAC)",
         "Les sons créés (Studio, 8D, plugins, fusions) sont enregistrés en FLAC : qualité maximale, plus léger "
         "que le WAV."),
        ("gear", "Interface en anglais",
         "Paramètres → Langue : toute l'interface passe en anglais."),
    ]),
]
SHOWN = 2  # versions affichées dans le panneau (la dernière + la précédente)


class NewsButton(QPushButton):
    """Icône « Nouveautés » de la barre du haut, avec un point tant que la version n'a pas été vue."""

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.setObjectName("icon")
        self.setToolTip("Nouveautés")
        self.setCursor(Qt.PointingHandCursor)
        main.bind_icon(self, "sparkle", "text", 18)
        self.clicked.connect(self.open)

    def unseen(self):
        return self.m.settings["news_seen"] != VERSION

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.unseen():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.m.settings.colors["accent"]))
        p.drawEllipse(QPointF(self.width() - 7, 7), 3.5, 3.5)
        p.end()

    def open(self):
        if self.unseen():
            self.m.settings["news_seen"] = VERSION
            self.m.settings.save()
            self.update()
        NewsPopup(self.m).show_under(self)


class _ItemIcon(QWidget):
    """Petite pastille arrondie teintée de l'accent, avec l'icône de la nouveauté."""

    def __init__(self, name, accent):
        super().__init__()
        self.setFixedSize(34, 34)
        self.accent = accent
        self.pm = gfx.icon(name, accent).pixmap(QSize(18, 18), 2.0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor(self.accent, 0.16))
        p.drawRoundedRect(QRectF(self.rect()), 9, 9)
        p.drawPixmap(8, 8, 18, 18, self.pm)
        p.end()


class NewsPopup(QFrame):
    """Panneau flottant sous le bouton ; se ferme en cliquant ailleurs (ou Échap)."""
    WIDTH = 400

    def __init__(self, main):
        super().__init__(main, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.m = main
        c = main.settings.colors
        self.colors = c
        self.setFixedWidth(self.WIDTH)
        self.setStyleSheet(
            f"QLabel{{background:transparent;color:{c['text']}}}"
            f"QLabel#newstitle{{font-size:15pt;font-weight:700}}"
            f"QLabel#newsver{{color:{c['subtext']};font-size:9pt}}"
            f"QLabel#newshead{{color:{c['subtext']};font-size:8pt;font-weight:700}}"
            f"QLabel#newsname{{font-size:10pt;font-weight:700}}"
            f"QLabel#newsdesc{{color:{c['subtext']};font-size:9pt}}"
            "QScrollArea, QScrollArea > QWidget > QWidget{background:transparent;border:none}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 14, 16)
        lay.setSpacing(10)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 8, 0)
        title = QLabel("Nouveautés")
        title.setObjectName("newstitle")
        head.addWidget(title)
        head.addStretch()
        ver = QLabel(f"4tafy {VERSION}")
        ver.setObjectName("newsver")
        head.addWidget(ver, 0, Qt.AlignBottom)
        lay.addLayout(head)

        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 8, 0)
        bl.setSpacing(12)
        for n, (version, items) in enumerate(NEWS[:SHOWN]):
            if n:
                bl.addSpacing(4)
            label = "DANS CETTE VERSION" if version == VERSION else f"VERSION {version}"
            h = QLabel(label)
            h.setObjectName("newshead")
            bl.addWidget(h)
            for icon_name, name, desc in items:
                bl.addWidget(self._item(icon_name, name, desc))
        bl.addStretch()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setWidget(body)
        lay.addWidget(self.scroll)
        self.body = body

    def _item(self, icon_name, name, desc):
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(12)
        h.addWidget(_ItemIcon(icon_name, self.colors["accent"]), 0, Qt.AlignTop)
        txt = QVBoxLayout()
        txt.setSpacing(2)
        a = QLabel(name)
        a.setObjectName("newsname")
        a.setWordWrap(True)   # police large / anglais : le titre passe à la ligne au lieu de déborder
        b = QLabel(desc)
        b.setObjectName("newsdesc")
        b.setWordWrap(True)
        txt.addWidget(a)
        txt.addWidget(b)
        h.addLayout(txt, 1)
        return row

    def show_under(self, button):
        """Sous le bouton, aligné sur son bord droit, sans sortir de l'écran ni de la fenêtre."""
        win = self.m.frameGeometry()
        anchor = button.mapToGlobal(QPoint(button.width(), button.height() + 6))
        self.body.setFixedWidth(self.WIDTH - 22 - 14 - 12)   # place pour la barre de défilement
        self.body.adjustSize()
        room = max(220, win.bottom() - anchor.y() - 110)   # ne descend pas sur la barre de lecture
        self.scroll.setFixedHeight(min(self.body.sizeHint().height(), room - 70))
        self.adjustSize()
        screen = (QGuiApplication.screenAt(anchor) or QGuiApplication.primaryScreen()).availableGeometry()
        x = max(screen.left() + 8, min(anchor.x() - self.width(), screen.right() - self.width() - 8))
        self.move(x, anchor.y())
        self.show()

    def paintEvent(self, e):
        c = self.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
        p.fillPath(path, QColor(c["panel"]))
        p.fillPath(path, qcolor(c["text"], 0.03))
        p.setPen(qcolor(c["text"], 0.10))
        p.drawPath(path)
        p.end()
