# 4tafy 🎵

Lecteur de musique **open source** façon Spotify, écrit en Python.
Importe tes sons depuis **YouTube, YouTube Music, Spotify, TikTok, SoundCloud, Bandcamp**
(et ~1000 autres sites) ou depuis tes **fichiers MP3 / FLAC / WAV / OGG / M4A**, puis écoute-les hors-ligne
dans une interface entièrement personnalisable.

## Fonctionnalités

- **Import par lien** : colle un ou plusieurs liens (un par ligne)
  - titre seul, **playlist entière**, album, profil TikTok…
  - **Spotify** : titres, albums et playlists publiques. Comme l'audio Spotify est protégé (DRM),
    4tafy lit les infos (titre, artiste, durée exacte, pochette officielle) puis retrouve **la bonne version**
    sur YouTube : plusieurs candidats sont notés (titre, artiste, durée à la seconde près, chaîne officielle
    « Topic » / VEVO) et les reprises, remixes, live, sped up, karaoké… sont écartés.
    Les correspondances douteuses sont marquées « ⚠ à vérifier ».
  - **Corriger le son** (clic droit) : si un son n'est pas le bon, choisis la bonne version dans la liste
    classée ou colle un lien ; le titre, l'artiste et la pochette sont conservés.
  - anti-doublons : un son déjà importé n'est pas re-téléchargé
- **Rechercher un nouveau son** (barre en haut de l'*Accueil*) : tape un titre ou un artiste, 4tafy cherche en ligne
  (catalogue Deezer, YouTube en secours) les sons que tu n'as pas encore. **+ Ajouter** le télécharge dans ta
  bibliothèque (ou ⋯ → titres likés / une playlist), en retrouvant la bonne version comme pour Spotify. Les sons que
  tu as déjà affichent **Lire**. Tu peux aussi y coller un lien puis appuyer sur Entrée.
  La recherche trouve aussi des **playlists** (Deezer) : clique sur une playlist pour voir ses sons, ou
  **Importer la playlist** pour la récupérer entière (nouvelle playlist 4tafy, même nom et même pochette).
  Les liens Deezer (playlist, album, titre) s'importent de la même façon.
- **Import local** : fichiers, dossiers entiers (récursif) et playlists `.m3u`
- **Découvertes** : quand ta playlist se termine, la musique continue avec des **sons similaires que tu n'as pas
  encore** (artistes proches, via le catalogue public de Deezer ; audio depuis YouTube). Ils sont préparés pendant le
  dernier son, donc ça s'enchaîne sans blanc. Une carte **« + Ajouter »** apparaît pendant l'écoute (▾ pour choisir
  une autre playlist, les titres likés ou la bibliothèque) ; liker une découverte la garde aussi. Ce que tu ne gardes
  pas est supprimé à la fermeture. Réglages dans *Paramètres*.
  (titre, artiste, album et pochette lus depuis les tags)
- **Glisser-déposer** des fichiers, dossiers ou liens n'importe où sur la fenêtre
- **Lecteur complet** : lecture/pause, suivant/précédent, aléatoire, répéter (tout / un titre),
  barre de progression cliquable, volume, file d'attente, « lire ensuite »
- **Reprendre où tu t'étais arrêté** : au lancement, le son, le moment et la file d'attente d'avant reviennent
  (en pause). Réglable dans *Paramètres → Lecture*.
- **Glisser-déposer pour réordonner** les sons d'une playlist, la file d'attente (« À suivre ») et les playlists de
  la barre de gauche (la liste défile toute seule près des bords, Échap annule).
- **4tafy Wrapped** (accueil → « Ton bilan ») : ton année en musique en une image à partager en story
  (1080 × 1920) : minutes d'écoute, record, ton son de l'année, top artistes et top sons, d'après les
  *Statistiques d'écoute* (ou estimé d'après le nombre d'écoutes). Enregistrer en PNG ou copier.
- **Mode scène** (bouton à gauche de l'égaliseur) : écoute tes sons comme en concert, en direct et sans créer de
  fichier. Choisis le lieu (petite salle / bar, club, salle de concert, arena, stade, festival en plein air) et ta
  place sur le plan de la salle : devant la scène, au fond, sur le côté. Les deux sonos de la scène t'arrivent avec
  le retard, le volume et les aigus de ta place, chaque oreille les entend un peu différemment (fait pour le casque),
  la salle répond avec sa réverbe et, dans les grands lieux, l'écho des tribunes revient. Plus tu recules, plus la
  salle s'entend. Remplace l'ancienne « Spatialisation 3D / Concert » (lieu et distance repris).
- **Égaliseur en direct** (bouton à côté du micro des paroles) : 6 faders verticaux et des préréglages
  (Bass boost, Rap / trap, Voix claire…), appliqués à tout ce que tu écoutes sans créer de fichier ; marche aussi
  avec le mode scène et le karaoké en direct (une seule sortie son, jamais en double). Propre même sur des sons
  déjà très forts : léger préampli automatique quand on booste, et sur les crêtes c'est le boost qui recule un
  instant au lieu d'écraser tout le son ; réglages et préréglages en fondu, sans clic. Ces effets en direct jouent
  dans un fil audio à part : pas de coupure ni de saut quand l'appli travaille, le son est décodé en flux (le début
  des sons n'est jamais coupé, le suivant est préparé à l'avance).
- **Paroles introuvables ? Il y en a beaucoup plus** : titres nettoyés (« (Studio) », « - Ultra Slowed »…),
  plusieurs recherches sur LRCLIB (paroles synchronisées), puis Genius en secours (texte) ; une version Studio
  reprend les paroles de son original. Paroles en texte seul : **« Caler les paroles »** (le son repart, Espace au
  début de chaque ligne, le karaoké les suit ensuite mot à mot). Introuvables partout : **« Ajouter les
  paroles »** (colle-les depuis n'importe quel site, puis cale-les).
- **Sortie haute qualité** (*Paramètres → Qualité audio*, activée par défaut) : TOUS les sons passent par la chaîne
  4tafy, en 48 kHz et en 32 bits flottants (format natif de Windows, pas de conversion en plus ni d'arrondi). Le
  volume agit avant tout traitement ; les crêtes au-dessus du maximum (95 % des sons décodés en ont, jusqu'à
  +4 dB) sont adoucies par un limiteur au lieu de saturer à fort volume. Pause, reprise et changement de son en
  fondu, sans clic ; après 15 s de pause la sortie se ferme (le PC peut se mettre en veille). Le Mode DJ (fondu
  enchaîné) reprend le lecteur normal quand il est activé.
- **Qualité audio au maximum** : la sortie en direct (égaliseur, mode scène, karaoké) tourne en 48 kHz et en
  32 bits flottants (format natif de Windows, pas de conversion en plus ni d'arrondi). *Paramètres → Qualité
  audio* montre ce que valent tes fichiers et **« Améliorer »** re-télécharge en Opus (meilleur format gratuit de
  YouTube, 256 kb/s avec YouTube Premium) les sons pris avant en AAC 128 kb/s.
- **Suivre des artistes** (bouton sur la page Artiste) : leurs nouveaux sons passent en premier dans « Nouvelles
  sorties », notification Windows quand l'un d'eux sort un son, et une rangée « Tes artistes suivis » sur l'accueil.
- **Paroles en karaoké** 🎤 (bouton micro à côté de la file d'attente) : les paroles du titre en cours en grand,
  sur un fond aux couleurs de la pochette. La ligne chantée se colore **mot par mot** au rythme de l'artiste, dans
  la couleur de la pochette, avec un halo lumineux (rendu fluide à 60 images / s) ; « • • • » pendant les pauses. Clic sur une ligne = on saute à ce moment,
  décalage − / + mémorisé pour chaque son, fonctionne aussi avec les versions sped up / slowed / 8D.
  Paroles : LRCLIB (base libre).
- **Page Artiste** : clique sur le nom d'un artiste (liste des titres, lecteur, paroles, recherche en ligne, ou
  clic droit → *Voir l'artiste*) : tous ses sons de ta bibliothèque (duos et featurings compris), puis ses titres
  les plus écoutés sur Deezer, avec « Ajouter » pour ceux que tu n'as pas encore.
- **Nouveautés** (icône étoile en haut à droite) : ce qui change dans la dernière mise à jour ; un point s'allume
  quand il y a du nouveau.
- **Nouvelles sorties de tes artistes** (accueil) : les sons sortis ces deux derniers mois par les artistes que tu
  écoutes le plus (catalogue Deezer), avec « Ajouter ».
- **4tafy dans Windows** : le son en cours (pochette, titre, progression) s'affiche dans le panneau multimédia de
  Windows et sur l'écran de verrouillage ; les touches multimédia du clavier et les boutons d'un casque pilotent
  4tafy même quand la fenêtre est réduite. Sans paquet en plus (API Windows appelée directement).
- **Retrouver un son par ses paroles** : la recherche de gauche cherche aussi dans les paroles (la ligne trouvée
  s'affiche). Les paroles manquantes sont récupérées tout doucement en arrière-plan sur LRCLIB.
- **Boutons dans la barre des tâches Windows** (comme Spotify) : survole l'icône de 4tafy pour ❤ liker,
  ⏮ revenir, ▶/⏸ lire ou mettre en pause et ⏭ passer au suivant, sans ouvrir la fenêtre
- **Playlists** : créer, renommer, description, pochette perso, réordonner, exporter en `.m3u`
- **Fusionner des sons en une seule musique** : sélectionne plusieurs sons (Ctrl+clic / Maj+clic) → clic droit →
  *Fusionner…* (ou toute une playlist). Ordre modifiable, fondu enchaîné réglable, volume harmonisé, silences
  coupés, pochette mosaïque. Encodage au fil de l'eau : même un mix d'une heure reste léger en mémoire.
- **8D sur toute une playlist** (clic droit sur la playlist) : intensité en %, réverbe d'ambiance, nouvelle
  playlist « Nom (8D 60 %) » ou remplacement des sons — les originaux restent dans la bibliothèque
- **Titres likés** ♥, recherche instantanée, tri par colonne, « tes plus écoutés »
- **Modifier les infos** d'un titre (titre, artiste, album, pochette)
- **Studio** 🎛️ : modifie n'importe quel son (de la bibliothèque ou d'une playlist, ou clic droit → *Ouvrir dans le Studio*)
  - égaliseur 6 bandes avec courbe en direct (sub-basses, basses, médiums, présence, aigus…)
  - volume en dB, **impact des beats**, compression, normalisation, indicateur de crête / niveau
  - vitesse « vinyle » (slowed / nightcore), **tonalité** sans changer le tempo, détection du **BPM**
  - réverbération, **audio 8D**, largeur stéréo, lo-fi
  - découpe sur la forme d'onde, fondus d'entrée / sortie
  - préréglages : Bass Boost, Slowed + Reverb, Nightcore, 8D, Lo-fi, Voix claire, Club
  - **rendu en direct** : lance la lecture et bouge les curseurs, tu entends le résultat instantanément,
    avec vumètre et comparaison **Original / Modifié**. Moteur temps réel dans un fil dédié (pas de
    craquements), réglages lissés (pas de clics), vitesse en interpolation cubique, vrai limiteur
    anti-saturation. **Le fichier enregistré est exactement ce que tu entends** (même moteur).
  - **réglages mémorisés pour chaque son** (marqués « ✎ modifié »), retrouvés à la prochaine ouverture
  - enregistre le résultat comme nouveau titre (dans les mêmes playlists) ou exporte en MP3 / WAV
  - **enregistrer tous les sons** d'une playlist ou de la bibliothèque avec les mêmes réglages, en un clic
- **Look macOS** : fenêtre sans bordure avec coins arrondis et ombre douce, boutons
  rouge / jaune / vert, barre latérale avec recherche, navigation précédent / suivant (`Alt + ←/→`),
  menus arrondis, en-têtes teintés selon la pochette. Glisse la barre du haut pour déplacer la fenêtre,
  double-clique pour l'agrandir, tire sur les bords pour la redimensionner.
- **Personnalisation totale** (onglet *Personnaliser*) :
  - 13 thèmes intégrés (macOS Sombre / Clair / Bleu, 4tafy, Spotify Classic, Minuit, Océan, Dracula, Matrix, Sakura…)
  - chaque couleur modifiable (fond, panneaux, accent, texte…)
  - **fond d'écran** perso (PNG/JPG/WEBP ou **GIF animé**) avec assombrissement et flou réglables
  - opacité des panneaux (effet verre), coins arrondis, police et taille du texte
  - **packs de thèmes** (*Mes thèmes → Charger un pack de thèmes…*) : des thèmes qui changent TOUT le look,
    pas seulement les couleurs — forme des boutons (arrondis, pilule, carrés), contours (néon, gros traits),
    menu de gauche, curseurs, police et taille des titres, densité, fond d'écran. Pack fourni : Néon Tokyo,
    Terminal, Papier, Verre, Brutal, Vaporwave, Arcade, Forêt, Minimal, Lave (`packaging/make_theme_pack.py`)
  - **export / import de thèmes** en `.json` (forme et fond d'écran compris) pour les partager
  - **icône de l'application** : n'importe quelle image (PNG, JPG, WEBP, ICO…), arrondie façon macOS si tu veux,
    appliquée à la fenêtre, à la barre des tâches et au logo, sans compiler. Un bouton crée un raccourci
    « 4tafy » sur le Bureau avec cette icône.

## Réglages utiles (Paramètres ⚙)

- **Sortie du son** : choisis l'appareil (casque, enceintes USB, écran HDMI, câble virtuel VB-Audio…), bouton
  *Tester le son*, pause automatique quand le casque est débranché. Le lecteur, le Studio et les plugins en direct
  utilisent tous cette sortie.
- **Mises à jour de 4tafy** : automatiques, sans aucune question. Au lancement, 4tafy regarde la dernière release
  du [dépôt GitHub](https://github.com/1fame-lgtm/4tafy), télécharge son zip et **ajoute / remplace** les fichiers :
  il n'en **supprime jamais** (ce que la release ne contient pas reste là). Si rien ne joue, 4tafy redémarre tout
  de suite sur la nouvelle version ; si la musique tourne, la mise à jour attend que tu fermes l'appli. Tes
  musiques / playlists / réglages ne sont jamais touchés ; les fichiers remplacés sont sauvegardés dans
  `~/4tafy/sauvegardes/` et *Revenir en arrière* les remet. Un fichier du code que tu as modifié toi-même n'est
  jamais écrasé tout seul. Désactivable dans *Paramètres → Mises à jour*.
- **Studio sur toute une playlist** : Studio → *Appliquer à toute une playlist…* → nouvelle playlist
  « Ma playlist (8D 60 % + Reverb 22 %) », nouveaux titres dans les mêmes playlists, ou remplacement des originaux.

## Effets & outils 🪄

Page **Effets** (anciennement *Plugins*) : il n'y a plus de système de plugins à installer, seulement une liste
fixe d'effets et d'outils intégrés, rangée en onglets (**Tous · Effets · Outils · En direct**) avec une recherche.
Le panneau de l'élément choisi s'ouvre en haut de la page. Les effets et outils qui transforment un son sont aussi
accessibles par clic droit sur un son → *Effets*.

**Effets** (créent une nouvelle version du son, l'original n'est pas modifié ; aperçu de 30 s) — Slowed + Reverb ·
Nightcore / Sped up.

**Outils** — Séparateur voix / instru · Normaliseur (LUFS) · Coupe-silences · Convertisseur (MP3 / WAV / FLAC / OGG) ·
Détecteur de tonalité (Camelot, BPM) · Extracteur d'extraits (le meilleur passage, pour une sonnerie ou un statut) ·
Détecteur de doublons · Correcteur de métadonnées (catalogue iTunes) · Pochettes HD (1000 × 1000) · Découpeur en
morceaux (long mix → titres + playlist) · Analyse de qualité (vrai débit, saturation, volume).

**En direct** (pendant l'écoute, sans créer de fichier ; chacun a sa case *Activé*) — Retour son (Discord) ·
Statut Discord · Mode DJ / Crossfade · Radio auto · Minuteur de sommeil ·
Mode karaoké en direct · Mini-lecteur flottant · Notifications (+ icône près de l'horloge) · Réveil musical ·
Statistiques d'écoute · Écoute avec moi (partage synchronisé sur le Wi-Fi, protégé par une clé).

**Retour son (Discord)** envoie la musique en cours vers une 2e sortie audio (ex. *CABLE Input* de VB-Audio Virtual
Cable) pendant que tu continues de l'entendre, avec son propre volume, **pan stéréo** et mode **mono**. Dans
Discord : *Paramètres → Voix et vidéo → Périphérique d'entrée : CABLE Output*.

Les effets et outils qui transforment un son s'appliquent à **un son** ou à **toute une playlist / la
bibliothèque**, en créant des copies ou en **remplaçant les originaux** (ex. normaliser ou convertir toute la
bibliothèque d'un coup).

Le code de chaque élément est dans `fourtafy/plugins_builtin/` ; la liste affichée est `KEPT` dans
`fourtafy/plugins.py`.

## Installation

### Sans Python (Windows)

Télécharge **`4tafy-Setup-x.xx.exe`** dans les [releases](https://github.com/1fame-lgtm/4tafy/releases) et lance-le
(pas besoin d'être administrateur). Ou bien la version portable `4tafy-x.xx-windows.zip` : dézippe, puis
double-clic sur `4tafy.exe`. Les mises à jour s'installent toutes seules (l'installateur de la nouvelle version
copie ses fichiers par-dessus, sans rien supprimer, en arrière-plan), et yt-dlp se met à jour tout seul.

**Construire le .exe soi-même** : double-clic sur `packaging/build_exe.bat` (il faut Python + les composants
ci-dessous, PyInstaller est installé si besoin). Résultat dans `packaging/dist/` : le dossier `4tafy/`, le `.zip`
portable et, si [Inno Setup 6](https://jrsoftware.org/isinfo.php) est installé (`winget install JRSoftware.InnoSetup`),
l'installateur. Le build lance un auto-test du `.exe`. **Avant de publier une release, change `VERSION` dans
`fourtafy/config.py`** : c'est ce numéro que les `.exe` installés comparent à la release.

### Avec Python

Il faut **Python 3.10+**.

```bash
pip install -r requirements.txt
```

### Lancer 4tafy (sans fenêtre de terminal)

- **Double-clic sur `4tafy.pyw`** : seule l'interface s'ouvre, aucun terminal. Au tout premier lancement,
  les composants manquants sont installés en arrière-plan. Si plusieurs Python sont installés, le bon est
  retrouvé automatiquement.
- **Double-clic sur `lancer_4tafy.bat`** : le terminal démarre réduit et se ferme tout seul.
- **Raccourci sur le Bureau** : *Personnaliser → Créer un raccourci sur le Bureau* (avec ton icône).
- `python main.py` depuis un terminal : 4tafy garde ce terminal ouvert pour afficher les messages
  (pratique pour développer). Les messages techniques vont dans `~/4tafy/4tafy.log`.

> 💡 **Optionnel** : si [FFmpeg](https://ffmpeg.org) est installé (dans le PATH), les sons téléchargés
> sont automatiquement convertis en vrais `.mp3`. Sans FFmpeg, ils sont gardés en `.m4a`/`.webm`
> (même qualité, lus sans problème par 4tafy).

## Raccourcis clavier

| Touche | Action |
|---|---|
| `Espace` | Lecture / pause |
| `Ctrl + →` / `Ctrl + ←` | Titre suivant / précédent |
| `Ctrl + ↑` / `Ctrl + ↓` | Volume + / − |
| `Ctrl + F` | Rechercher |
| `Ctrl + I` | Importer |
| `Ctrl + Maj + C` | Mode cinéma (`←` / `→` : changer de style, `Échap` : revenir) |
| `Ctrl + L` | Liker le titre en cours |
| `Ctrl + S` / `Ctrl + R` | Aléatoire / Répéter |

## Où sont mes fichiers ?

Tout est dans `~/4tafy` (`C:\Users\<toi>\4tafy` sous Windows) :

```
4tafy/
├── music/          sons téléchargés
├── covers/         pochettes
├── wallpapers/     fonds d'écran
├── themes/         thèmes exportés
├── library.json    ta bibliothèque et tes playlists
└── settings.json   tes réglages
```

Change cet emplacement avec la variable d'environnement `FOURTAFY_HOME`.

## Structure du code

```
main.py                    point d'entrée
fourtafy/
├── app.py                 création de l'application Qt
├── main_window.py         fenêtre : barre latérale, barre de lecture, menus
├── pages.py               pages Accueil / Titres / Import / File d'attente
├── settings_page.py       pages Personnaliser (le look) et Paramètres (lecture, son, imports, mises à jour)
├── live_tap.py            « lecteur fantôme » pour les plugins en direct (analyse / sortie traitée)
├── taskbar.py             boutons de l'aperçu de la barre des tâches Windows
├── chrome.py              fenêtre style macOS (sans bordure, ombre, boutons ronds)
├── widgets.py             table des titres, cartes, curseurs…
├── player.py              lecteur audio (QtMultimedia) + file d'attente
├── discover.py            Découvertes : sons similaires à la fin d'une playlist (Deezer + YouTube)
├── online_search.py       recherche en ligne de l'Accueil (Deezer, YouTube en secours)
├── karaoke.py             page Paroles en karaoké (remplissage mot par mot, dégradé, halo)
├── lyrics.py              paroles synchronisées (LRCLIB) + minutage mot par mot
├── frozen.py              version .exe : pas de pip, yt-dlp téléchargé, mises à jour par installateur
├── selftest.py            auto-test (FOURTAFY_SELFTEST) utilisé par le build du .exe
├── studio_page.py         page Studio (forme d'onde, égaliseur, pré-écoute)
├── studio_dsp.py          moteur audio du Studio (numpy / scipy)
├── studio_live.py         moteur de rendu du Studio (direct + enregistrement, limiteur)
├── matcher.py             recherche de la bonne version YouTube d'un titre Spotify
├── plugins.py             effets & outils intégrés (liste KEPT, chargement, exécution)
├── plugins_page.py        page Effets & outils
├── plugins_builtin/       effets & outils intégrés (les fichiers _*.py sont des outils partagés)
├── merge_dialog.py        « Fusionner en une seule musique »
├── playlist_fx.py         « Mettre toute la playlist en 8D »
├── fix_dialog.py          fenêtre « Corriger le son »
├── importer.py            import YouTube / Spotify / TikTok / fichiers (yt-dlp, mutagen)
├── library.py             bibliothèque & playlists (JSON)
├── themes.py              thèmes prédéfinis + feuille de style
├── graphics.py            icônes vectorielles et pochettes générées
└── config.py              chemins et réglages par défaut
```

`packaging/` : construction de la version Windows (`build_exe.bat`, recette PyInstaller `4tafy.spec`,
installateur Inno Setup `4tafy.iss`).

**Ajouter un thème intégré** : ajoute une entrée dans `PRESETS` (`fourtafy/themes.py`).
**Ajouter une icône** : ajoute un cas dans `_draw()` (`fourtafy/graphics.py`).

## Dépannage

- **« CERTIFICATE_VERIFY_FAILED »** (surtout sous Windows 10) : 4tafy utilise maintenant les certificats de
  Windows + ceux de certifi, et installe ce qu'il manque tout seul. Si ça persiste :
  `py -m pip install --upgrade certifi truststore` puis relance 4tafy.

- **Un import YouTube/TikTok échoue** → ces sites changent souvent : *Paramètres → Mettre à jour yt-dlp*
  (ou `pip install -U yt-dlp`), puis redémarre 4tafy.
- **Playlist Spotify incomplète** → la page publique de Spotify ne donne qu'une partie des très grandes
  playlists (environ 100 titres). La playlist doit être publique.

## Mention légale

4tafy est un outil personnel. Ne télécharge que des contenus que tu as le droit de télécharger
(contenus libres, tes propres créations, ou ce que la loi de ton pays autorise pour un usage privé),
et respecte les conditions d'utilisation des plateformes.

## Licence

MIT — fais-en ce que tu veux. Voir [LICENSE](LICENSE).

Le **logo** et le **nom 4tafy** ne sont pas sous MIT : © 4tafy, tous droits réservés. Voir [LICENCE-LOGO.md](../LICENCE-LOGO.md).
