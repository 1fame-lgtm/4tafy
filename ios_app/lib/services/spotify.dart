// Liens Spotify (titre, album, playlist) sans clé API : page « embed » publique (comme la version PC).
// Cette page ne donne que les 100 premiers titres d'une playlist. Avec une clé Spotify gratuite (ses propres
// identifiants « Client ID » / « Client secret », dans les Réglages), toute la playlist est lue via l'API officielle.
import 'dart:convert';

import 'net.dart';

class SpotifyTrack {
  final String title, artist, uri;
  final double duration;
  SpotifyTrack(this.title, this.artist, this.duration, this.uri);
}

/// Identifiants Spotify de l'utilisateur (Client ID, Client secret), lus dans les réglages. Vides = pas de clé.
(String, String) Function() spotifyKeys = () => ('', '');

/// Nombre maximum de titres donnés par la page publique de Spotify.
const spotifyEmbedLimit = 100;

/// (nom, pochette, titres, liste coupée à 100 faute de clé ?)
Future<(String, String, List<SpotifyTrack>, bool)> spotifyFetch(String url) async {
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
  var tracks = <SpotifyTrack>[];
  if (kind == 'track') {
    final artists = [for (final a in (entity['artists'] as List? ?? [])) a['name']].join(', ');
    tracks.add(SpotifyTrack(name, artists, ((entity['duration'] ?? 0) as num) / 1000, (entity['uri'] ?? '') as String));
  } else {
    for (final t in (entity['trackList'] as List? ?? [])) {
      tracks.add(SpotifyTrack((t['title'] ?? '') as String, ((t['subtitle'] ?? '') as String).replaceAll(' ', ' '),
          ((t['duration'] ?? 0) as num) / 1000, (t['uri'] ?? '') as String));
    }
  }
  var cut = false;
  if ((kind == 'playlist' || kind == 'album') && tracks.length >= spotifyEmbedLimit) {
    final (id, secret) = spotifyKeys();
    if (id.isNotEmpty && secret.isNotEmpty) {
      final full = await _apiTracks(kind, sid, id, secret);
      if (full.length > tracks.length) tracks = full;
    } else {
      cut = true;
    }
  }
  return (name, cover, tracks, cut);
}

/// Toute la playlist / tout l'album via l'API officielle de Spotify (identifiants de l'utilisateur).
Future<List<SpotifyTrack>> _apiTracks(String kind, String sid, String id, String secret) async {
  final auth = await client.post(Uri.parse('https://accounts.spotify.com/api/token'),
      headers: {'Authorization': 'Basic ${base64.encode(utf8.encode('$id:$secret'))}',
        'Content-Type': 'application/x-www-form-urlencoded'},
      body: 'grant_type=client_credentials').timeout(const Duration(seconds: 15));
  if (auth.statusCode != 200) {
    throw Exception('Clé Spotify refusée : vérifie le Client ID et le Client secret dans les Réglages.');
  }
  final token = (jsonDecode(auth.body) as Map)['access_token'] as String;
  final out = <SpotifyTrack>[];
  String? next = kind == 'album'
      ? 'https://api.spotify.com/v1/albums/$sid/tracks?limit=50'
      : 'https://api.spotify.com/v1/playlists/$sid/tracks?limit=100'
          '&fields=next,items(track(name,uri,duration_ms,artists(name)))';
  var guard = 0;
  while (next != null && guard++ < 200) {
    final page = await getJson(next, headers: {'Authorization': 'Bearer $token'}) as Map;
    for (final it in (page['items'] as List? ?? [])) {
      final t = (kind == 'album' ? it : (it as Map)['track']) as Map?;
      if (t == null || t['name'] == null) continue;
      out.add(SpotifyTrack(t['name'] as String,
          [for (final a in (t['artists'] as List? ?? [])) a['name']].join(', '),
          ((t['duration_ms'] ?? 0) as num) / 1000, (t['uri'] ?? '') as String));
    }
    next = page['next'] as String?;
  }
  return out;
}
