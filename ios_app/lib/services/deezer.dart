// Catalogue public de Deezer (sans compte) : recherche, artistes, playlists, albums, radio (comme la version PC).
import '../core/i18n.dart';
import '../core/norm.dart';
import 'net.dart';

const _api = 'https://api.deezer.com';

Future<Map<String, dynamic>> _deezer(String path, [Map<String, Object?> params = const {}]) async {
  final q = params.entries.map((e) => '${e.key}=${Uri.encodeQueryComponent('${e.value}')}').join('&');
  final d = await getJson('$_api$path${q.isEmpty ? '' : '?$q'}');
  if (d is Map && d['error'] != null) throw Exception((d['error'] as Map)['message'] ?? 'erreur Deezer');
  return Map<String, dynamic>.from(d as Map);
}

/// Un son trouvé en ligne (pas encore dans la bibliothèque).
class OnlineItem {
  final String key, title, artist, album, cover, thumb, kind, url;
  final double duration;
  String note;
  String forArtist;
  String released;
  OnlineItem({required this.key, required this.title, required this.artist, this.album = '', this.cover = '',
      this.thumb = '', this.kind = 'deezer', this.url = '', this.duration = 0, this.note = '', this.forArtist = '',
      this.released = ''});

  factory OnlineItem.deezer(Map t) {
    final album = (t['album'] ?? {}) as Map;
    return OnlineItem(
      key: 'deezer:track:${t['id']}',
      title: (t['title'] ?? t['title_short'] ?? '') as String,
      artist: ((t['artist'] ?? {}) as Map)['name'] as String? ?? '',
      album: (album['title'] ?? '') as String,
      duration: ((t['duration'] ?? 0) as num).toDouble(),
      cover: (album['cover_xl'] ?? album['cover_big'] ?? '') as String,
      thumb: (album['cover_medium'] ?? album['cover_small'] ?? '') as String,
    );
  }
}

class OnlinePlaylist {
  final String key, title, creator, link, thumb;
  final int id, count;
  OnlinePlaylist(this.id, this.title, this.creator, this.count, this.link, this.thumb) : key = 'deezer:playlist:$id';
}

Future<List<OnlineItem>> searchTracks(String q, {int limit = 25}) async {
  final d = await _deezer('/search', {'q': q, 'limit': limit});
  return [
    for (final t in (d['data'] as List? ?? []))
      if ((t['type'] ?? 'track') == 'track' && (t['readable'] ?? true) == true) OnlineItem.deezer(t as Map)
  ];
}

Future<List<OnlinePlaylist>> searchPlaylists(String q, {int limit = 8}) async {
  final d = await _deezer('/search/playlist', {'q': q, 'limit': limit});
  return [
    for (final p in (d['data'] as List? ?? []))
      if (((p['nb_tracks'] ?? 0) as num) > 0)
        OnlinePlaylist(p['id'] as int, (p['title'] ?? '') as String,
            (((p['user'] ?? p['creator'] ?? {}) as Map)['name'] ?? '') as String, (p['nb_tracks'] as num).toInt(),
            (p['link'] ?? 'https://www.deezer.com/playlist/${p['id']}') as String,
            (p['picture_medium'] ?? p['picture_small'] ?? '') as String)
  ];
}

Future<List<OnlineItem>> playlistTracks(int id, {int limit = 100}) async {
  final d = await _deezer('/playlist/$id/tracks', {'limit': limit});
  return [for (final t in (d['data'] as List? ?? [])) if ((t['readable'] ?? true) == true) OnlineItem.deezer(t as Map)];
}

/// L'artiste Deezer qui porte EXACTEMENT ce nom (le plus suivi en cas d'homonymes), sinon null.
Future<Map<String, dynamic>?> findArtistExact(String name) async {
  final d = await _deezer('/search/artist', {'q': name, 'limit': 10});
  final same = [for (final a in (d['data'] as List? ?? [])) if (norm(a['name'] as String?) == norm(name)) a as Map];
  if (same.isEmpty) return null;
  same.sort((a, b) => ((b['nb_fan'] ?? 0) as num).compareTo((a['nb_fan'] ?? 0) as num));
  return Map<String, dynamic>.from(same.first);
}

class ArtistInfo {
  final String name, picture;
  final int fans;
  final List<OnlineItem> top;
  ArtistInfo(this.name, this.picture, this.fans, this.top);
}

Future<ArtistInfo?> artistTop(String name, {int limit = 20}) async {
  final a = await findArtistExact(name);
  if (a == null) return null;
  final d = await _deezer('/artist/${a['id']}/top', {'limit': limit});
  var pic = (a['picture_xl'] ?? a['picture_big'] ?? '') as String;
  if (pic.contains('/artist//')) pic = '';
  return ArtistInfo(a['name'] as String, pic, ((a['nb_fan'] ?? 0) as num).toInt(),
      [for (final t in (d['data'] as List? ?? [])) if ((t['readable'] ?? true) == true) OnlineItem.deezer(t as Map)]);
}

/// Sorties récentes d'un artiste (albums / singles des `days` derniers jours) : 3 sons par sortie.
Future<List<OnlineItem>> recentReleases(String name, {int days = 60}) async {
  final a = await findArtistExact(name);
  if (a == null) return [];
  final since = DateTime.now().subtract(Duration(days: days));
  final today = DateTime.now();
  final out = <OnlineItem>[];
  final albums = await _deezer('/artist/${a['id']}/albums', {'limit': 12});
  for (final al in (albums['data'] as List? ?? [])) {
    final rel = DateTime.tryParse((al['release_date'] ?? '') as String);
    if (rel == null || rel.isBefore(since) || rel.isAfter(today)) continue;
    final tr = await _deezer('/album/${al['id']}/tracks', {'limit': 3});
    for (final t in (tr['data'] as List? ?? [])) {
      if ((t['readable'] ?? true) != true) continue;
      final it = OnlineItem(
        key: 'deezer:track:${t['id']}', title: (t['title'] ?? '') as String,
        artist: ((t['artist'] ?? {}) as Map)['name'] as String? ?? name, album: (al['title'] ?? '') as String,
        duration: ((t['duration'] ?? 0) as num).toDouble(),
        cover: (al['cover_xl'] ?? al['cover_big'] ?? '') as String,
        thumb: (al['cover_medium'] ?? al['cover_small'] ?? '') as String,
        forArtist: name, released: (al['release_date'] ?? '') as String);
      out.add(it);
    }
  }
  return out;
}

/// « Radio » Deezer d'un artiste : sons proches (Découvertes).
Future<List<OnlineItem>> artistRadio(String name, {int limit = 50}) async {
  final d0 = await _deezer('/search/artist', {'q': name, 'limit': 5});
  final list = (d0['data'] as List? ?? []);
  if (list.isEmpty) return [];
  final a = list.firstWhere((x) => norm(x['name'] as String?) == norm(name), orElse: () => list.first);
  final d = await _deezer('/artist/${a['id']}/radio', {'limit': limit});
  return [for (final t in (d['data'] as List? ?? [])) OnlineItem.deezer(t as Map)];
}

/// Lien Deezer (playlist / album / titre, liens courts compris) → {name, cover, tracks}.
Future<Map<String, dynamic>> deezerCollection(String url) async {
  if (url.contains('deezer.page.link') || url.contains('link.deezer.com')) {
    final r = await client.get(Uri.parse(url));
    url = r.request?.url.toString() ?? url;
  }
  final m = RegExp(r'deezer\.com/(?:[a-z]{2}/)?(playlist|album|track)/(\d+)').firstMatch(url);
  if (m == null) throw Exception('Lien Deezer non reconnu');
  final kind = m.group(1)!, id = m.group(2)!;
  if (kind == 'track') {
    final t = await _deezer('/track/$id');
    final it = OnlineItem.deezer(t);
    return {'name': it.title, 'cover': it.cover, 'tracks': [it], 'kind': kind};
  }
  final info = await _deezer('/$kind/$id');
  final tracks = <OnlineItem>[];
  String? next = '$_api/$kind/$id/tracks?limit=100';
  var guard = 0;
  while (next != null && guard++ < 30) {     // Deezer donne lui-même le lien de la page suivante
    final page = Map<String, dynamic>.from(await getJson(next) as Map);
    for (final t in (page['data'] as List? ?? [])) {
      final m2 = Map<String, dynamic>.from(t as Map);
      if (kind == 'album') {
        m2['album'] = {'title': info['title'], 'cover_xl': info['cover_xl'], 'cover_medium': info['cover_medium']};
      }
      if ((m2['readable'] ?? true) == true) tracks.add(OnlineItem.deezer(m2));
    }
    next = page['next'] as String?;
  }
  return {
    'name': (info['title'] ?? 'Deezer') as String,
    'cover': (info['picture_xl'] ?? info['cover_xl'] ?? '') as String,
    'tracks': tracks,
    'kind': kind,
  };
}

/// Recherche par nom pour les sorties (« il y a 3 jours »).
String when(String iso) {
  final d = DateTime.tryParse(iso);
  if (d == null) return '';
  final days = DateTime.now().difference(d).inDays;
  if (days <= 0) return tr("aujourd'hui");
  if (days == 1) return tr('hier');
  if (days < 7) return trf('il y a {} jours', [days]);
  if (days < 14) return tr('il y a 1 semaine');
  return trf('il y a {} semaines', [days ~/ 7]);
}
