// Bibliothèque : sons et playlists (library.json, même format que la version PC, chemins relatifs).
import 'dart:io';
import 'dart:math';

import 'package:flutter/foundation.dart';

import 'norm.dart';
import 'paths.dart';
import 'store.dart';

String newId() {
  final r = Random.secure();
  return List.generate(6, (_) => r.nextInt(256).toRadixString(16).padLeft(2, '0')).join();
}

/// Un son. Les champs vivent dans [data] (JSON) ; les getters rendent le code lisible.
class Track {
  final Map<String, dynamic> data;
  Track(this.data);

  String get id => data['id'] as String;
  String get title => (data['title'] ?? '') as String;
  String get artist => (data['artist'] ?? '') as String;
  String get album => (data['album'] ?? '') as String;
  double get duration => ((data['duration'] ?? 0) as num).toDouble();
  String get path => Paths.absolute((data['path'] ?? '') as String);
  String get cover => Paths.absolute((data['cover'] ?? '') as String);
  String get source => (data['source'] ?? '') as String;
  String get url => (data['url'] ?? '') as String;
  bool get liked => data['liked'] == true;
  int get plays => ((data['plays'] ?? 0) as num).toInt();
  double get added => ((data['added'] ?? 0) as num).toDouble();
  bool get discover => data['discover'] == true;

  /// Version Studio (effets appliqués en direct à un autre son) : {"base": id, "fx": {...}}.
  Map<String, dynamic>? get version => data['version'] as Map<String, dynamic>?;
  bool get exists => version != null || (path.isNotEmpty && File(path).existsSync());

  /// Titre / artiste d'origine (Spotify, Deezer) : sert aux paroles.
  String get queryTitle => ((data['query'] ?? const {})['title'] ?? title) as String;
  String get queryArtist => ((data['query'] ?? const {})['artist'] ?? artist) as String;
}

class Playlist {
  final Map<String, dynamic> data;
  Playlist(this.data);
  String get id => data['id'] as String;
  String get name => (data['name'] ?? '') as String;
  String get description => (data['description'] ?? '') as String;
  List<String> get trackIds => (data['tracks'] as List).cast<String>();
  String get cover => Paths.absolute((data['cover'] ?? '') as String);
}

class Library extends ChangeNotifier {
  final Map<String, Track> tracks = {};
  final List<Playlist> playlists = [];
  int rev = 0;               // +1 à chaque enregistrement (la synchro voit qu'il y a du nouveau)
  File get _file => Paths.file('library.json');

  void load() {
    final d = readJson(_file, {'tracks': {}, 'playlists': []});
    tracks.clear();
    playlists.clear();
    final t = d['tracks'];
    if (t is Map) {
      for (final e in t.entries) {
        final m = Map<String, dynamic>.from(e.value as Map);
        m['id'] = e.key;
        tracks[e.key as String] = Track(m);
      }
    }
    for (final p in (d['playlists'] as List? ?? [])) {
      final m = Map<String, dynamic>.from(p as Map);
      m['tracks'] = List<String>.from(m['tracks'] ?? []);
      playlists.add(Playlist(m));
    }
  }

  void save({bool notify = true}) {
    rev++;
    writeJson(_file, {
      'tracks': {for (final t in tracks.values) t.id: t.data},
      'playlists': [for (final p in playlists) p.data],
    });
    if (notify) notifyListeners();
  }

  // ------------------------------------------------------------------ sons
  Track addTrack(Map<String, dynamic> fields) {
    final id = newId();
    final m = <String, dynamic>{
      'title': '', 'artist': '', 'album': '', 'duration': 0, 'path': '', 'cover': '', 'source': '', 'source_id': '',
      'url': '', 'added': DateTime.now().millisecondsSinceEpoch / 1000, 'liked': false, 'plays': 0,
    }..addAll(fields);
    m['id'] = id;
    final t = Track(m);
    tracks[id] = t;
    save();
    return t;
  }

  Track? get(String? id) => id == null ? null : tracks[id];

  Track? findBySource(String sourceId) {
    if (sourceId.isEmpty) return null;
    for (final t in tracks.values) {
      if (t.data['source_id'] == sourceId && !t.discover) return t;
    }
    return null;
  }

  /// Le son est-il déjà dans la bibliothèque (même titre complet, même artiste principal) ?
  Track? findByKey(String title, String artist) {
    final k = trackKey(title, artist);
    for (final t in tracks.values) {
      if (!t.discover && trackKey(t.title, t.artist) == k) return t;
    }
    return null;
  }

  void update(String id, Map<String, dynamic> fields) {
    final t = tracks[id];
    if (t == null) return;
    t.data.addAll(fields);
    save();
  }

  void toggleLike(String id) {
    final t = tracks[id];
    if (t == null) return;
    t.data['liked'] = !t.liked;
    if (t.liked) t.data.remove('discover');
    save();
  }

  void removeTracks(List<String> ids, {bool deleteFiles = true}) {
    for (final id in ids) {
      final t = tracks.remove(id);
      if (t == null) continue;
      if (deleteFiles && t.version == null) {
        final used = tracks.values.any((o) => o.data['path'] == t.data['path']);
        if (!used) {
          for (final p in [t.path, t.cover]) {
            try {
              if (p.isNotEmpty && p.startsWith(Paths.root.path)) File(p).deleteSync();
            } catch (_) {}
          }
        }
      }
    }
    for (final p in playlists) {
      p.trackIds.removeWhere(ids.contains);
    }
    save();
  }

  List<Track> allTracks({bool discoveries = false}) {
    final l = tracks.values.where((t) => discoveries || !t.discover).toList();
    l.sort((a, b) => b.added.compareTo(a.added));
    return l;
  }

  List<Track> likedTracks() => allTracks().where((t) => t.liked).toList();

  // ------------------------------------------------------------------ playlists
  Playlist createPlaylist(String name, {String description = ''}) {
    final p = Playlist({'id': newId(), 'name': name, 'description': description, 'tracks': <String>[],
      'created': DateTime.now().millisecondsSinceEpoch / 1000});
    playlists.add(p);
    save();
    return p;
  }

  Playlist? playlist(String? id) {
    for (final p in playlists) {
      if (p.id == id) return p;
    }
    return null;
  }

  void updatePlaylist(String id, Map<String, dynamic> fields) {
    playlist(id)?.data.addAll(fields);
    save();
  }

  void deletePlaylist(String id) {
    playlists.removeWhere((p) => p.id == id);
    save();
  }

  int addToPlaylist(String pid, List<String> ids) {
    final p = playlist(pid);
    if (p == null) return 0;
    var n = 0;
    for (final id in ids) {
      if (tracks.containsKey(id) && !p.trackIds.contains(id)) {
        p.trackIds.add(id);
        tracks[id]!.data.remove('discover');
        n++;
      }
    }
    save();
    return n;
  }

  void removeFromPlaylist(String pid, List<String> ids) {
    playlist(pid)?.trackIds.removeWhere(ids.contains);
    save();
  }

  /// Glisser-déposer : déplace un son d'une place à une autre.
  void moveInPlaylist(String pid, int from, int to) {
    final p = playlist(pid);
    if (p == null || from < 0 || from >= p.trackIds.length) return;
    final id = p.trackIds.removeAt(from);
    p.trackIds.insert(to.clamp(0, p.trackIds.length), id);
    save();
  }

  void movePlaylist(int from, int to) {
    if (from < 0 || from >= playlists.length) return;
    final p = playlists.removeAt(from);
    playlists.insert(to.clamp(0, playlists.length), p);
    save();
  }

  List<Track> playlistTracks(String pid) =>
      [for (final id in playlist(pid)?.trackIds ?? const <String>[]) if (tracks[id] != null) tracks[id]!];

  Track? playlistCoverTrack(String pid) {
    for (final t in playlistTracks(pid)) {
      if (t.cover.isNotEmpty) return t;
    }
    return null;
  }
}
