// Partager une playlist depuis l'iPhone : les sons et les pochettes partent sur le site 4tafy, qui donne un lien.
// Celui qui l'ouvre écoute ou télécharge dans son navigateur, ou récupère tout dans 4tafy (pc_sync.dart).
// Même format que « online_share.py » sur PC. Le lien s'efface tout seul au bout de 7 jours.
// Playlist trop grosse pour le site : lien léger (share_link.dart), qui ne contient que la liste des sons.
import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:http/http.dart' as http;

import '../core/i18n.dart';
import '../core/library.dart';
import 'net.dart';

const _siteFile = 'https://raw.githubusercontent.com/1fame-lgtm/4tafy/main/site/url.txt';
const _defaultSite = 'https://4tafy.1fame.workers.dev';
const shareChunk = 20 * 1024 * 1024;       // même taille de morceau que le site
const shareMaxBytes = 300 * 1024 * 1024;   // le site refuse au-delà
const _coverMax = 3 * 1024 * 1024;
const _audioExt = {'m4a', 'mp3', 'aac', 'wav', 'flac', 'aif', 'aiff', 'caf'};
const _coverExt = {'jpg', 'jpeg', 'png', 'webp'};

/// Adresse du site 4tafy (partage et synchro) : elle peut changer sans mettre l'app à jour.
Future<String> shareSite() async {
  try {
    final u = (await getText(_siteFile, timeout: const Duration(seconds: 8))).trim().replaceAll(RegExp(r'/+$'), '');
    if (RegExp(r'^https://[0-9A-Za-z.\-]+$').hasMatch(u)) return u;
  } catch (_) {}
  return _defaultSite;
}

class ShareException implements Exception {
  final String message;
  const ShareException(this.message);
  @override
  String toString() => message;
}

class ShareFile {
  final String kind, id, ext;
  final File file;
  final int size;
  ShareFile(this.kind, this.id, this.file, this.size) : ext = _ext(file.path);
}

String _ext(String path) {
  final name = path.split(RegExp(r'[/\\]')).last;
  final i = name.lastIndexOf('.');
  return i < 0 ? '' : name.substring(i + 1).toLowerCase();
}

/// Ce qui part sur le site : la liste (manifest) et les fichiers.
class SharePack {
  final String name;
  final Map<String, dynamic> manifest;
  final List<ShareFile> files;
  SharePack(this.name, this.manifest, this.files);

  int get bytes => files.fold(0, (n, f) => n + f.size);
  int get songs => files.where((f) => f.kind == 'audio').length;
  bool get tooBig => bytes * 1.02 > shareMaxBytes;

  static SharePack of(Library lib, Playlist p) {
    final files = <ShareFile>[];
    bool add(String kind, String id, String path, Set<String> ok, [int? max]) {
      if (path.isEmpty || !ok.contains(_ext(path))) return false;
      final f = File(path);
      if (!f.existsSync()) return false;
      final size = f.lengthSync();
      if (size == 0 || (max != null && size > max)) return false;
      files.add(ShareFile(kind, id, f, size));
      return true;
    }

    final cover = add('plcover', p.id, p.cover, _coverExt, _coverMax);
    final tracks = <String, dynamic>{}, ids = <String>[];
    for (final t in lib.playlistTracks(p.id)) {
      if (tracks.containsKey(t.id)) continue;
      // version Studio : pas de fichier à elle, on envoie le son d'origine
      final src = t.version == null ? t : (lib.get(t.version!['base'] as String?) ?? t);
      ids.add(t.id);
      tracks[t.id] = {
        'title': t.title, 'artist': t.artist, 'album': t.album, 'duration': src.duration, 'source': src.source,
        'source_id': src.data['source_id'] ?? '', 'url': src.url,
        'query': src.data['query'] is Map ? src.data['query'] : null,
        'cover': add('cover', t.id, t.cover.isNotEmpty ? t.cover : src.cover, _coverExt, _coverMax),
        'audio': add('audio', t.id, src.path, _audioExt) ? _ext(src.path) : null,
      };
    }
    return SharePack(p.name, {
      'pc': '4tafy',
      'playlists': [{'id': p.id, 'name': p.name, 'tracks': ids, 'cover': cover}],
      'tracks': tracks,
    }, files);
  }
}

/// Lien créé, gardé dans les réglages : il est réutilisé tant que la playlist n'a pas changé, et peut être supprimé.
class SharedLink {
  final Map<String, dynamic> data;
  SharedLink(this.data);
  String get code => data['code'] as String;
  String get token => data['token'] as String;
  String get url => data['url'] as String;
  String get site => Uri.parse(url).origin;
  bool get alive => ((data['expires'] ?? 0) as num) > DateTime.now().millisecondsSinceEpoch + 3600000;
}

/// Empreinte de la playlist : si elle change, il faut un nouveau lien.
String shareSignature(Library lib, Playlist p) => jsonEncode([p.name, p.data['cover'] ?? '',
  for (final t in lib.playlistTracks(p.id)) [t.id, t.title, t.artist]]).hashCode.toRadixString(16);

class OnlineShare {
  final http.Client _client;
  final String? fixedSite;       // tests
  final Duration pause;          // attente entre deux essais
  bool cancelled = false;
  OnlineShare({http.Client? httpClient, this.fixedSite, this.pause = const Duration(seconds: 2)})
      : _client = httpClient ?? client;

  void cancel() => cancelled = true;

  Future<String> _site() async => fixedSite ?? await shareSite();

  Future<Map<String, dynamic>> _send(String method, String url, {List<int>? body, Map<String, String>? headers,
      Duration timeout = const Duration(minutes: 5)}) async {
    final http.Response r;
    try {
      final q = http.Request(method, Uri.parse(url))..headers.addAll({'User-Agent': '4tafy-iPhone', ...?headers});
      if (body != null) q.bodyBytes = body;
      r = await http.Response.fromStream(await _client.send(q)).timeout(timeout);
    } catch (_) {
      throw ShareException(tr('Site 4tafy injoignable : vérifie ta connexion internet.'));
    }
    Object? d;
    try {
      d = jsonDecode(utf8.decode(r.bodyBytes));
    } catch (_) {}
    final map = d is Map<String, dynamic> ? d : <String, dynamic>{};
    if (r.statusCode >= 400) {
      throw ShareException(tr(map['error'] as String? ?? '').isNotEmpty ? tr(map['error'] as String)
          : trf('Le site 4tafy a répondu une erreur (HTTP {})', [r.statusCode]));
    }
    return map;
  }

  void _check() {
    if (cancelled) throw ShareException(tr('Envoi annulé'));
  }

  /// Une coupure passagère (réseau, app mise de côté un instant) ne fait pas tout échouer.
  Future<void> _retry(Future<void> Function() job) async {
    for (var i = 0;; i++) {
      _check();
      try {
        return await job();
      } on ShareException {
        if (i == 3 || cancelled) rethrow;
        await Future<void>.delayed(pause * (i + 1));
      }
    }
  }

  /// Envoie tout et renvoie le lien. [progress] : part envoyée (0 à 1), sons envoyés.
  Future<SharedLink> upload(SharePack pack, {void Function(double part, int songs)? progress}) async {
    if (pack.songs == 0) throw ShareException(tr('Aucun son de cette playlist n\'a de fichier à envoyer.'));
    final site = await _site();
    _check();
    final total = pack.bytes;
    final made = await _send('POST', '$site/api/shares', headers: {'Content-Type': 'application/json'},
        body: utf8.encode(jsonEncode({'name': pack.name, 'bytes': total})), timeout: const Duration(seconds: 30));
    final link = SharedLink({for (final k in ['code', 'token', 'url', 'expires']) k: made[k]});
    final base = '$site/api/shares/${link.code}';
    final auth = {'Authorization': 'Bearer ${link.token}'};
    try {
      var sent = 0, songs = 0;
      for (final f in pack.files) {
        final parts = max(1, (f.size / shareChunk).ceil());
        final raf = await f.file.open();
        try {
          for (var n = 0; n < parts; n++) {
            final data = await raf.read(shareChunk);
            await _retry(() => _send('PUT', '$base/${f.kind}/${f.id}?part=$n&parts=$parts&ext=${f.ext}', body: data,
                headers: {...auth, 'X-Total-Size': '${f.size}', 'Content-Type': 'application/octet-stream'}));
            sent += data.length;
            progress?.call(total == 0 ? 1 : sent / total, songs);
          }
        } finally {
          await raf.close();
        }
        if (f.kind == 'audio') progress?.call(sent / total, ++songs);
      }
      await _retry(() => _send('PUT', '$base/manifest', body: utf8.encode(jsonEncode(pack.manifest)),
          headers: {...auth, 'Content-Type': 'application/json'}));
      _check();
      return link;
    } catch (_) {
      try {   // lien à moitié envoyé : on l'efface
        await delete(link);
      } catch (_) {}
      rethrow;
    }
  }

  Future<void> delete(SharedLink l) => _send('DELETE', '${l.site}/api/shares/${l.code}',
      headers: {'Authorization': 'Bearer ${l.token}'}, timeout: const Duration(seconds: 30));
}
