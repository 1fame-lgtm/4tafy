# 4tafy sur iPhone

L'app iPhone fait la même chose que la version PC : recherche et ajout de sons (YouTube, Spotify, Deezer, fichiers),
playlists, écoute hors connexion, paroles karaoké, égaliseur, mode scène, versions Studio (slowed, nightcore, 8D),
Wrapped, nouveautés des artistes suivis. Elle n'est pas sur l'App Store : on l'installe soi-même, **gratuitement,
avec un simple identifiant Apple**.

Chaque release GitHub contient `4tafy.ipa` (compilé automatiquement par GitHub). La source ci-dessous permet à
SideStore / AltStore de proposer chaque nouvelle version **tout seul**.

```
https://raw.githubusercontent.com/1fame-lgtm/4tafy/main/altstore/source.json
```

## Méthode conseillée : SideStore (mises à jour depuis l'iPhone)

1. Installe **SideStore** en suivant le guide officiel : <https://docs.sidestore.io>
   (un ordinateur est nécessaire une seule fois, avec ton identifiant Apple).
2. Dans SideStore : **Sources** → **+** → colle l'adresse de la source ci-dessus.
3. Ouvre la source **4tafy** → **Installer**.
4. iOS 16 ou plus : **Réglages → Confidentialité et sécurité → Mode développeur → Activé** (l'iPhone redémarre).
5. Ensuite, les nouvelles versions apparaissent dans **Mes apps → Mettre à jour**. Tes sons et playlists sont gardés.

## Autre méthode : AltStore (avec le PC)

1. Sur le PC, installe **AltServer** : <https://altstore.io> (il demande iTunes et iCloud **du site d'Apple**,
   pas ceux du Microsoft Store).
2. iPhone branché en USB, AltServer → *Install AltStore* → choisis ton iPhone, entre ton identifiant Apple.
3. Dans AltStore : **Browse / Sources** → **+** → colle l'adresse de la source → installe **4tafy**.
4. Les mises à jour arrivent dans **My Apps** (le PC avec AltServer doit être sur le même Wi-Fi pour renouveler).

## Sans source : Sideloadly

Télécharge `4tafy.ipa` dans la dernière release, puis installe-le avec **Sideloadly** (<https://sideloadly.io>).
Simple, mais pas de mise à jour automatique : il faut refaire l'opération à chaque version.

## À savoir (identifiant Apple gratuit)

- L'app doit être **renouvelée tous les 7 jours** : SideStore et AltStore le font en un appui (ou tout seuls en
  arrière-plan). Si elle expire, rien n'est perdu : renouvelle-la et tout revient.
- **3 apps maximum** installées de cette façon en même temps (SideStore / AltStore compte pour une).
- Dans l'app, *Réglages → Vérifier les mises à jour* indique si une nouvelle version est sortie.
- Tes sons sont dans l'app **Fichiers → Sur mon iPhone → 4tafy** (on peut aussi y déposer des MP3 / M4A, puis
  *Bibliothèque → Importer des fichiers*).
