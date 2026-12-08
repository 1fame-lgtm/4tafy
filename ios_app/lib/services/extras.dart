// Services de fond : recherche dans les paroles, nouvelles sorties + artistes suivis, Découvertes, Wrapped,
// mises à jour (GitHub), outils (doublons, pochettes HD, infos).
import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:package_info_plus/package_info_plus.dart';

import '../core/library.dart';
import '../core/norm.dart';
import '../core/paths.dart';
import '../core/store.dart';
import 'deezer.dart';
import 'lyrics.dart';
import 'net.dart';
import 'youtube.dart';

// ============================================================================ recherche dans les paroles
class LyricsIndex {
  final Library lib;
  bool _stop = false;
  LyricsIndex(this.lib);

  static String _flat(String s) => norm(s);

  /// {id du son : ligne trouvée} pour une phrase (4 caractères min).
  Map<String, String> find(String query) {
    final q = _flat(query);
    if (q.length < 4) return {};
    final out = <String, String>{};
    for (final t in lib.allTracks()) {
      final d = cachedLyrics(t.id);
      if (d == null) continue;
      final raw = (d['plainLyrics'] ?? (d['syncedLyrics'] as String? ?? '').replaceAll(RegExp(r'\[[^\]]*\]'), '')) as String;
      for (final line in raw.split('\n')) {
        if (_flat(line).contains(q)) {
          out[t.id] = line.replaceAll(RegExp(r'<[^>]*>'), '').trim();
          break;
        }
      }
    }
    return out;
  }

  /// En arrière-plan : paroles manquantes (un son toutes les 1,5 s), sons sans paroles notés 14 jours.
  Future<void> prefetch() async {
    await Future<void>.delayed(const Duration(seconds: 20));
    final f = Paths.file('lyrics/_absentes.json');
    final absent = readJson(f);
    for (final t in lib.allTracks()) {
      if (_stop) return;
      if (cachedLyrics(t.id) != null) continue;
      final when = ((absent[t.id] ?? 0) as num).toDouble();
      if (DateTime.now().millisecondsSinceEpoch / 1000 - when < 14 * 86400) continue;
      try {
        final d = await loadLyrics(t, lib);
        if (d.isEmpty) {
          absent[t.id] = DateTime.now().millisecondsSinceEpoch / 1000;
          writeJson(f, absent);
        }
      } catch (_) {
        return;   // pas d'internet : on réessaiera au prochain lancement
      }
      await Future<void>.delayed(const Duration(milliseconds: 1500));
    }
  }

  void stop() => _stop = true;
}

// ============================================================================ artistes suivis + nouvelles sorties
class Follow {
  final Settings settings;
  Follow(this.settings);

  List<Map<String, dynamic>> get followed => [
    for (final f in (settings['followed'] as List? ?? [])) if (f is Map && f['name'] != null) Map<String, dynamic>.from(f)
  ];
  List<String> get names => [for (final f in followed) f['name'] as String];
  bool isFollowed(String name) => followed.any((f) => norm(f['name'] as String) == norm(name));

  bool toggle(String name) {
    final cur = followed;
    final on = !isFollowed(name);
    settings['followed'] = on
        ? [...cur, {'name': name, 'since': DateTime.now().toIso8601String().substring(0, 10)}]
        : cur.where((f) => norm(f['name'] as String) != norm(name)).toList();
    return on;
  }

  /// Sorties à annoncer : d'un artiste suivi, sorties depuis qu'on le suit, jamais annoncées.
  List<OnlineItem> newReleases(List<OnlineItem> items) {
    final since = {for (final f in followed) norm(f['name'] as String): f['since'] as String? ?? ''};
    final done = Set<String>.from((settings['releases_notified'] as List? ?? []).cast<String>());
    final out = <OnlineItem>[];
    for (final it in items) {
      if (done.contains(it.key)) continue;
      final keys = [norm(it.forArtist), norm(it.artist), ...it.artist.split(',').map(norm)];
      final start = keys.map((k) => since[k]).firstWhere((s) => s != null, orElse: () => null);
      if (start != null && it.released.compareTo(start) >= 0) out.add(it);
    }
    if (out.isNotEmpty) {
      final all = [...done, ...out.map((e) => e.key)];
      settings['releases_notified'] = all.length > 400 ? all.sublist(all.length - 400) : all;
    }
    return out;
  }
}

/// Artistes dont on cherche les sorties : suivis d'abord, puis les plus présents / écoutés.
List<String> releaseArtists(Library lib, Follow follow) {
  final score = <String, int>{}, shown = <String, String>{};
  for (final t in lib.allTracks()) {
    for (final n in artistNames(t.artist)) {
      final k = norm(n);
      if (k.isEmpty) continue;
      score[k] = (score[k] ?? 0) + 1 + t.plays;
      shown.putIfAbsent(k, () => n);
    }
  }
  final top = score.keys.toList()..sort((a, b) => score[b]!.compareTo(score[a]!));
  final out = <String>[];
  final seen = <String>{};
  for (final n in [...follow.names, ...top.take(15).map((k) => shown[k]!)]) {
    if (seen.add(norm(n))) out.add(n);
  }
  return out.take(max(15, min(30, follow.names.length))).toList();
}

/// Sorties récentes (cache de 6 h : releases.json).
Future<List<OnlineItem>> loadReleases(List<String> names) async {
  final f = Paths.file('releases.json');
  final key = (List.of(names.map(norm))..sort()).join('|');
  final c = readJson(f);
  final now = DateTime.now().millisecondsSinceEpoch / 1000;
  OnlineItem fromJson(Map m) => OnlineItem(key: m['key'], title: m['title'], artist: m['artist'], album: m['album'],
      duration: (m['duration'] as num).toDouble(), cover: m['cover'], thumb: m['thumb'], forArtist: m['forArtist'],
      released: m['released']);
  if (c['artists'] == key && now - ((c['time'] ?? 0) as num) < 6 * 3600) {
    return [for (final m in (c['items'] as List)) fromJson(m as Map)];
  }
  final out = <OnlineItem>[];
  final seen = <String>{};
  for (final n in names) {
    try {
      for (final it in await recentReleases(n)) {
        if (seen.add(it.key)) out.add(it);
      }
    } catch (_) {}
    await Future<void>.delayed(const Duration(milliseconds: 120));
  }
  out.sort((a, b) => b.released.compareTo(a.released));
  final items = out.take(24).toList();
  writeJson(f, {'time': now, 'artists': key, 'items': [
    for (final it in items) {'key': it.key, 'title': it.title, 'artist': it.artist, 'album': it.album,
      'duration': it.duration, 'cover': it.cover, 'thumb': it.thumb, 'forArtist': it.forArtist,
      'released': it.released}
  ]});
  return items;
}

// ============================================================================ notifications
class Notifier {
  final _n = FlutterLocalNotificationsPlugin();
  bool _ready = false;

  Future<void> init() async {
    if (_ready) return;
    try {
      await _n.initialize(settings: const InitializationSettings(
        iOS: DarwinInitializationSettings(requestAlertPermission: true),
        windows: WindowsInitializationSettings(appName: '4tafy', appUserModelId: '4tafy.player',
            guid: '7a0c5a0e-4b8e-4a7b-9a3b-4f7a2e7c1a10'),
      ));
      _ready = true;
    } catch (_) {}
  }

  Future<void> show(String title, String body) async {
    await init();
    try {
      await _n.show(id: DateTime.now().millisecondsSinceEpoch % 100000, title: title, body: body,
          notificationDetails: const NotificationDetails(iOS: DarwinNotificationDetails()));
    } catch (_) {}
  }
}

// ============================================================================ Découvertes
/// Fin de playlist : des sons proches de ceux qu'on vient d'écouter, qu'on n'a pas encore (radio Deezer),
/// téléchargés et ajoutés à la file. Ceux qu'on ne garde pas sont supprimés au prochain lancement.
class Discover {
  final Library lib;
  final Settings settings;
  Discover(this.lib, this.settings);

  Future<List<Track>> suggest(List<String> seedIds, {int n = 3}) async {
    final artists = <String, int>{};
    for (final id in seedIds) {
      final t = lib.get(id);
      if (t == null) continue;
      for (final a in artistNames(t.artist).take(1)) {
        artists[a] = (artists[a] ?? 0) + 1;
      }
    }
    final seeds = artists.keys.toList()..sort((a, b) => artists[b]!.compareTo(artists[a]!));
    final have = {for (final t in lib.tracks.values) trackKey(t.title, t.artist)};
    final pool = <OnlineItem>[];
    for (final s in seeds.take(3)) {
      try {
        pool.addAll((await artistRadio(s)).where((it) => !have.contains(trackKey(it.title, it.artist))));
      } catch (_) {}
    }
    pool.shuffle(Random());
    final out = <Track>[];
    for (final it in pool) {
      if (out.length >= n) break;
      try {
        final (best, _) = await bestMatch(it.title, it.artist, it.duration);
        if (best == null) continue;
        final file = await downloadAudio(best.id, Paths.music);
        final t = lib.addTrack({'title': it.title, 'artist': it.artist, 'album': it.album, 'duration': it.duration,
          'path': Paths.relative(file.path), 'source': 'deezer', 'source_id': it.key, 'discover': true,
          'url': best.url, 'query': {'title': it.title, 'artist': it.artist}});
        try {
          final b = await getBytes(it.cover.isNotEmpty ? it.cover : videoThumb(best.id));
          final f = File('${Paths.covers.path}${Platform.pathSeparator}${t.id}.jpg')..writeAsBytesSync(b);
          lib.update(t.id, {'cover': Paths.relative(f.path)});
        } catch (_) {}
        out.add(t);
      } catch (_) {}
    }
    return out;
  }

  /// Au lancement : les découvertes ni gardées, ni likées, ni dans une playlist sont supprimées.
  void cleanup() {
    final inPl = {for (final p in lib.playlists) ...p.trackIds};
    final drop = [for (final t in lib.tracks.values) if (t.discover && !t.liked && !inPl.contains(t.id)) t.id];
    if (drop.isNotEmpty) lib.removeTracks(drop);
  }
}

// ============================================================================ Wrapped
class WrappedData {
  final int year, minutes, nTracks, nArtists, nDays, plays;
  final String source;
  final List<(Track, double)> topTracks;
  final List<(String, double, Track)> topArtists;
  final (String, double)? bestDay;
  WrappedData(this.year, this.source, this.minutes, this.nTracks, this.nArtists, this.nDays, this.plays,
      this.topTracks, this.topArtists, this.bestDay);
}

List<int> wrappedYears() {
  final days = (readJson(Paths.file('stats.json'))['days'] as Map?) ?? {};
  final ys = {for (final k in days.keys) int.tryParse((k as String).substring(0, 4)) ?? 0}..remove(0);
  ys.add(DateTime.now().year);
  return ys.toList()..sort((a, b) => b.compareTo(a));
}

WrappedData computeWrapped(Library lib, int year) {
  final days = Map<String, dynamic>.from((readJson(Paths.file('stats.json'))['days'] as Map?) ?? {});
  final perTrack = <String, double>{};
  final perDay = <String, double>{};
  for (final e in days.entries) {
    if (!e.key.startsWith('$year-')) continue;
    var sum = 0.0;
    for (final r in (e.value as Map).entries) {
      final v = (r.value as num).toDouble();
      perTrack[r.key as String] = (perTrack[r.key] ?? 0) + v;
      sum += v;
    }
    perDay[e.key] = sum;
  }
  var source = 'stats';
  if (!perTrack.keys.any((id) => lib.get(id) != null)) {
    source = 'plays';
    perTrack.clear();
    for (final t in lib.allTracks()) {
      if (t.plays > 0) perTrack[t.id] = t.plays * (t.duration > 0 ? t.duration : 180);
    }
  }
  final tracks = [for (final e in perTrack.entries) if (lib.get(e.key) != null && e.value > 0) (lib.get(e.key)!, e.value)]
    ..sort((a, b) => b.$2.compareTo(a.$2));
  final perArtist = <String, double>{}, face = <String, Track>{};
  for (final (t, s) in tracks) {
    final names = artistNames(t.artist);
    final name = names.isEmpty ? 'Artiste inconnu' : names.first;
    perArtist[name] = (perArtist[name] ?? 0) + s;
    face.putIfAbsent(name, () => t);
  }
  final artists = perArtist.keys.toList()..sort((a, b) => perArtist[b]!.compareTo(perArtist[a]!));
  final total = tracks.fold<double>(0, (a, b) => a + b.$2);
  (String, double)? best;
  if (source == 'stats' && perDay.isNotEmpty) {
    final k = perDay.keys.reduce((a, b) => perDay[a]! >= perDay[b]! ? a : b);
    best = (k, perDay[k]!);
  }
  return WrappedData(year, source, (total / 60).round(), tracks.length, perArtist.length,
      source == 'stats' ? perDay.values.where((v) => v > 0).length : 0,
      tracks.fold<int>(0, (a, b) => a + b.$1.plays), tracks.take(5).toList(),
      [for (final a in artists.take(5)) (a, perArtist[a]!, face[a]!)], best);
}

String fmtHours(double seconds) {
  final h = seconds ~/ 3600, m = (seconds % 3600) ~/ 60;
  return h > 0 ? '$h h ${m.toString().padLeft(2, '0')}' : '$m min';
}

// ============================================================================ mises à jour (GitHub)
const repo = '1fame-lgtm/4tafy';
const sourceUrl = 'https://raw.githubusercontent.com/$repo/main/altstore/source.json';

class UpdateInfo {
  final String version, notes, ipaUrl;
  UpdateInfo(this.version, this.notes, this.ipaUrl);
}

bool newerVersion(String a, String b) {
  List<int> p(String v) => v.replaceAll(RegExp(r'[^0-9.]'), '').split('.').map((e) => int.tryParse(e) ?? 0).toList();
  final x = p(a), y = p(b);
  for (var i = 0; i < max(x.length, y.length); i++) {
    final u = i < x.length ? x[i] : 0, v = i < y.length ? y[i] : 0;
    if (u != v) return u > v;
  }
  return false;
}

/// Dernière release GitHub qui contient l'app iPhone (.ipa) : null si on est à jour.
Future<UpdateInfo?> checkUpdate() async {
  final info = await PackageInfo.fromPlatform();
  final rels = await getJson('https://api.github.com/repos/$repo/releases?per_page=10') as List;
  for (final r in rels) {
    final assets = (r['assets'] as List).cast<Map>();
    final ipa = assets.where((a) => (a['name'] as String).endsWith('.ipa')).toList();
    if (ipa.isEmpty) continue;
    final tag = (r['tag_name'] as String).replaceFirst(RegExp(r'^v'), '');
    if (newerVersion(tag, info.version)) {
      return UpdateInfo(tag, (r['body'] ?? '') as String, ipa.first['browser_download_url'] as String);
    }
    return null;
  }
  return null;
}

// ============================================================================ outils
/// Doublons : même titre + même artiste (groupes de 2 sons ou plus).
List<List<Track>> findDuplicates(Library lib) {
  final groups = <String, List<Track>>{};
  for (final t in lib.allTracks()) {
    if (t.version != null) continue;
    groups.putIfAbsent(trackKey(t.title, t.artist), () => []).add(t);
  }
  return groups.values.where((g) => g.length > 1).toList();
}

/// Pochette HD (1000 × 1000) depuis le catalogue iTunes.
Future<bool> hdCover(Library lib, Track t) async {
  final q = Uri.encodeQueryComponent('${t.artist} ${t.title}');
  final r = await getJson('https://itunes.apple.com/search?term=$q&entity=song&limit=5');
  for (final x in (r['results'] as List? ?? [])) {
    if (similarity(norm(x['trackName'] as String?), norm(t.title)) < 0.7) continue;
    final url = (x['artworkUrl100'] as String? ?? '').replaceAll('100x100', '1000x1000');
    if (url.isEmpty) continue;
    final b = await getBytes(url);
    final f = File('${Paths.covers.path}${Platform.pathSeparator}${t.id}.jpg')..writeAsBytesSync(b);
    lib.update(t.id, {'cover': Paths.relative(f.path)});
    return true;
  }
  return false;
}

/// Infos d'un fichier (format, débit, taille).
String fileInfo(Track t) {
  try {
    final f = File(t.path);
    final size = f.lengthSync();
    final ext = t.path.split('.').last.toUpperCase();
    final kbps = t.duration > 1 ? (size * 8 / t.duration / 1000).round() : 0;
    final codec = {'M4A': 'AAC', 'MP3': 'MP3', 'FLAC': 'FLAC', 'WAV': 'WAV', 'WEBM': 'Opus', 'OPUS': 'Opus'}[ext] ?? ext;
    return '$codec · $kbps kb/s · ${(size / 1e6).toStringAsFixed(1)} Mo';
  } catch (_) {
    return '';
  }
}

String jsonPretty(Object o) => const JsonEncoder.withIndent('  ').convert(o);
void debugLog(String s) => debugPrint(s);
