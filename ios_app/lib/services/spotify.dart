// Liens Spotify (titre, album, playlist) sans clé API : page « embed » publique (comme la version PC).
import 'dart:convert';

import 'net.dart';

class SpotifyTrack {
  final String title, artist, uri;
  final double duration;
  SpotifyTrack(this.title, this.artist, this.duration, this.uri);
}

Future<(String, String, List<SpotifyTrack>)> spotifyFetch(String url) async {
  if (url.contains('spotify.link') || url.contains('spotify.app.link')) {
    final r = await client.get(Uri.parse(url), headers: {'User-Agent': browserUA});
    url = r.request?.url.toString() ?? url;
  }
  var m = RegExp(r'spotify:(track|album|playlist|artist):([A-Za-z0-9]+)').firstMatch(url) ??
      RegExp(r'open\.spotify\.com/(?:intl-[a-z]+/)?(?:embed/)?(track|album|playlist|artist)/([A-Za-z0-9]+)')
          .firstMatch(url);
  if (m == null) throw Exception('Lien Spotify non reconnu');
  final kind = m.group(1)!, sid = m.group(2)!;
  final page = await getText('https://open.spotify.com/embed/$kind/$sid');
  final nd = RegExp(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', dotAll: true)
      .firstMatch(page);
  if (nd == null) throw Exception('Impossible de lire la page Spotify (lien privé ?)');
  final props = (jsonDecode(nd.group(1)!) as Map)['props']?['pageProps'] as Map? ?? {};
  final entity = ((props['state'] ?? {})['data'] ?? {})['entity'] as Map?;
  if (entity == null) {
    final status = props['status'];
    if (status == 404) {
      throw Exception("Spotify ne trouve pas ce lien : la playlist est sûrement PRIVÉE. Sur Spotify : … → "
          "« Rendre public », puis recopie le lien.");
    }
    throw Exception('Spotify a renvoyé une page inattendue (statut ${status ?? 'inconnu'})');
  }
  var cover = '';
  try {
    final o = await getJson('https://open.spotify.com/oembed?url=${Uri.encodeComponent('spotify:$kind:$sid')}');
    cover = (o['thumbnail_url'] ?? '') as String;
  } catch (_) {
    cover = RegExp(r'https://i\.scdn\.co/image/[A-Za-z0-9]+').firstMatch(page)?.group(0) ?? '';
  }
  final name = (entity['name'] ?? entity['title'] ?? 'Spotify') as String;
  final tracks = <SpotifyTrack>[];
  if (kind == 'track') {
    final artists = [for (final a in (entity['artists'] as List? ?? [])) a['name']].join(', ');
    tracks.add(SpotifyTrack(name, artists, ((entity['duration'] ?? 0) as num) / 1000, (entity['uri'] ?? '') as String));
  } else {
    for (final t in (entity['trackList'] as List? ?? [])) {
      tracks.add(SpotifyTrack((t['title'] ?? '') as String, ((t['subtitle'] ?? '') as String).replaceAll(' ', ' '),
          ((t['duration'] ?? 0) as num) / 1000, (t['uri'] ?? '') as String));
    }
  }
  return (name, cover, tracks);
}
