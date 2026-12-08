# 4tafy — app iPhone (Flutter)

Même lecteur que la version PC, pour iPhone. Installation : voir [../IPHONE.md](../IPHONE.md).

- `lib/core/` : bibliothèque (`library.json`, mêmes champs que la version PC, chemins relatifs), réglages, thèmes, langue
- `lib/services/` : recherche Deezer, YouTube (téléchargement AAC), Spotify, paroles (LRCLIB + Genius), nouveautés,
  Découvertes, Wrapped, mises à jour GitHub
- `lib/audio/` : file de lecture, effets ; le moteur iPhone est en Swift (`ios/Runner/AppDelegate.swift`,
  AVAudioEngine : égaliseur, scène, Studio, limiteur, écran verrouillé)
- `lib/ui/` : écrans

Compilation de l'IPA : automatique sur GitHub (`.github/workflows/ios.yml`) à chaque release.

Sur PC (aperçu, sans les effets) : `flutter run -d windows` (le mode développeur de Windows doit être activé).
Captures de tous les écrans aux tailles iPhone : `flutter test test/screens_test.dart` → `test/screens/`.
