import 'dart:convert';
import 'dart:io';

import '../core/i18n.dart';
import '../core/library.dart';

/// Lien de partage d'une playlist (créé par 4tafy sur PC) : toute la playlist tient dans le lien.
/// https://1fame-lgtm.github.io/4tafy/p/?s=(données) ou fourtafy://playlist?s=(données)
/// Données : JSON {"v":1,"n":nom,"t":[[id YouTube, titre, artiste, durée], …]} → zlib → base64 « url ».
class SharedPlaylist {
  final String name;
  final List<SharedTrack> tracks;
  const SharedPlaylist(this.name, this.tracks);

  /// Lien léger créé sur l'iPhone : mêmes données que share_link.py sur PC.
  static String encode(String name, List<Track> tracks) {
    String cut(String s, int n) => String.fromCharCodes(s.runes.take(n));
    final rows = [
      for (final t in tracks) [videoId(t), cut(t.title, 80), cut(t.artist, 60), t.duration.round()],
    ];
    final data = zlib.encode(utf8.encode(jsonEncode({'v': 1, 'n': cut(name, 80), 't': rows})));
    return 'https://1fame-lgtm.github.io/4tafy/p/?s=${base64Url.encode(data).replaceAll('=', '')}';
  }

  static String videoId(Track t) =>
      RegExp(r'(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})').firstMatch(t.url)?.group(1) ??
      RegExp(r'^Youtube:([A-Za-z0-9_-]{11})$').firstMatch('${t.data['source_id'] ?? ''}')?.group(1) ?? '';

  static bool isShare(String text) {
    final t = text.trim();
    return t.contains('s=') && (t.startsWith('https://1fame-lgtm.github.io/4tafy/p') || t.startsWith('fourtafy://playlist'));
  }

  static SharedPlaylist? parse(String text) {
    if (!isShare(text)) return null;
    final uri = Uri.tryParse(text.trim());
    var s = uri?.queryParameters['s'] ?? '';
    if (s.isEmpty) return null;
    s = s.padRight(s.length + (4 - s.length % 4) % 4, '=');
    final Map<String, dynamic> d;
    try {
      d = jsonDecode(utf8.decode(zlib.decode(base64Url.decode(s)))) as Map<String, dynamic>;
    } catch (_) {
      throw Exception(tr('Lien de partage abîmé (incomplet ?) : recopie-le en entier'));
    }
    final rows = (d['t'] as List? ?? const []).cast<List>();
    return SharedPlaylist(
      (d['n'] as String?)?.trim().isNotEmpty == true ? d['n'] as String : tr('Playlist partagée'),
      [
        for (final r in rows)
          SharedTrack(
            r.isNotEmpty ? '${r[0]}' : '',
            r.length > 1 ? '${r[1]}' : '',
            r.length > 2 ? '${r[2]}' : '',
            r.length > 3 ? (r[3] as num).toDouble() : 0,
          ),
      ],
    );
  }
}

class SharedTrack {
  final String videoId, title, artist;
  final double duration;
  const SharedTrack(this.videoId, this.title, this.artist, this.duration);
}
