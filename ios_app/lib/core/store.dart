// Fichiers JSON écrits sans risque (fichier temporaire puis renommage), et réglages de l'app.
import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';

import 'paths.dart';

Map<String, dynamic> readJson(File f, [Map<String, dynamic>? fallback]) {
  try {
    if (f.existsSync()) {
      final v = jsonDecode(f.readAsStringSync());
      if (v is Map<String, dynamic>) return v;
    }
  } catch (_) {}
  return fallback ?? <String, dynamic>{};
}

void writeJson(File f, Object data) {
  final tmp = File('${f.path}.tmp');
  tmp.writeAsStringSync(jsonEncode(data));
  if (f.existsSync()) f.deleteSync();
  tmp.renameSync(f.path);
}

/// Réglages : mêmes noms que la version PC (settings.json) quand c'est la même chose.
class Settings extends ChangeNotifier {
  static const defaults = <String, dynamic>{
    'language': 'fr',
    'preset': 'Aurore boréale',
    'playlist_grid': true,   // bibliothèque : playlists en grille (sinon en liste, à réordonner)
    'track_wall': false,     // « Tous les titres » en mur de pochettes
    'accent': '',
    'volume': 1.0,
    'shuffle': false,
    'repeat': 0,
    'resume': true,
    'resume_state': <String, dynamic>{},
    'eq': {'on': false, 'gains': [0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 'preset': 'Neutre'},
    'stage': {'on': false, 'venue': 'Salle de concert', 'pos': [0.0, 0.3]},
    'discover': true,
    'discover_single': false,
    'followed': <dynamic>[],
    'releases_notified': <dynamic>[],
    'news_seen': '',
    'clean_titles': true,
    'sleep_fade': true,
    'last_update_check': 0,
    'online_shares': <String, dynamic>{},   // liens de partage créés ici : id de la playlist -> lien
    'spotify_id': '',       // clé Spotify de l'utilisateur (playlists de plus de 100 titres)
    'spotify_secret': '',
  };

  late Map<String, dynamic> data;
  File get _file => Paths.file('settings.json');

  void load() {
    data = Map<String, dynamic>.from(jsonDecode(jsonEncode(defaults)));
    final saved = readJson(_file);
    for (final e in saved.entries) {
      if (defaults.containsKey(e.key)) data[e.key] = e.value;
    }
  }

  dynamic operator [](String k) => data[k];

  void operator []=(String k, dynamic v) {
    data[k] = v;
    save();
    notifyListeners();
  }

  /// Pendant un glissement (égaliseur, place dans la salle) : change la valeur sans écrire le fichier à chaque pas.
  void set(String k, dynamic v, {bool save = true}) {
    data[k] = v;
    if (save) this.save();
    notifyListeners();
  }

  void save() {
    try {
      writeJson(_file, data);
    } catch (_) {}
  }
}
