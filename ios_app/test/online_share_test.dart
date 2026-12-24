// Partage d'une playlist depuis l'iPhone, avec un faux site qui répond comme worker.js.
// FOURTAFY_SITE=http://localhost:8799 : même test sur un site local (vrai worker.js).
import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:fourtafy/core/library.dart';
import 'package:fourtafy/core/paths.dart';
import 'package:fourtafy/services/online_share.dart';
import 'package:fourtafy/services/pc_sync.dart';
import 'package:fourtafy/services/share_link.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const site = 'https://site.test';

class FakeSite {
  final files = <String, List<int>>{};
  String? manifest;
  int failures = 0, deleted = 0;
  late final client = MockClient((q) async {
    http.Response j(Object o, [int s = 200]) => http.Response.bytes(utf8.encode(jsonEncode(o)), s);
    final p = q.url.pathSegments;
    if (q.method == 'POST') {
      return j({'code': 'AbCdEfGh12', 'token': 'jeton', 'url': '$site/s/AbCdEfGh12',
        'expires': DateTime.now().millisecondsSinceEpoch + 7 * 86400000}, 201);
    }
    if (q.headers['Authorization'] != 'Bearer jeton') return j({'error': 'Non autorisé'}, 403);
    if (q.method == 'DELETE') {
      deleted++;
      files.clear();
      return j({'ok': true});
    }
    if (failures > 0) {
      failures--;
      return http.Response('panne', 502);
    }
    if (p.last == 'manifest') {
      manifest = q.body;
    } else {
      expect(q.bodyBytes.length, lessThanOrEqualTo(shareChunk));
      files['${p[3]}/${p[4]}/${q.url.queryParameters['part']}'] = q.bodyBytes;
    }
    return j({'ok': true});
  });
}

void main() {
  late Library lib;
  late Playlist p;
  setUp(() {
    Paths.root = Directory.systemTemp.createTempSync('4tafy_partage');
    for (final d in [Paths.music, Paths.covers]) {
      d.createSync();
    }
    lib = Library();
    File('${Paths.music.path}/gros.mp3').writeAsBytesSync(List.generate(shareChunk + 1234, (i) => i % 251));
    File('${Paths.music.path}/a.m4a').writeAsBytesSync([1, 2, 3]);
    File('${Paths.music.path}/w.webm').writeAsBytesSync([9]);
    File('${Paths.covers.path}/a.jpg').writeAsBytesSync([4, 5]);
    final a = lib.addTrack({'title': 'Été', 'artist': 'Zoé', 'path': 'music/a.m4a', 'cover': 'covers/a.jpg',
      'duration': 61.6, 'liked': true, 'url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'});
    final g = lib.addTrack({'title': 'Gros', 'path': 'music/gros.mp3'});
    final w = lib.addTrack({'title': 'WebM', 'path': 'music/w.webm', 'source_id': 'Youtube:abcdefghijk'});
    final v = lib.addTrack({'title': 'Été (ralenti)', 'version': {'base': a.id, 'fx': <String, dynamic>{}}});
    p = lib.createPlaylist('Soirée d\'été');
    lib.addToPlaylist(p.id, [a.id, g.id, w.id, v.id]);
  });
  tearDown(() => Paths.root.deleteSync(recursive: true));

  test('envoi complet, morceaux, nouvel essai, lien lisible par 4tafy', () async {
    final s = FakeSite()..failures = 2;
    final pack = SharePack.of(lib, p);
    expect(pack.songs, 3);          // le WebM n'est pas envoyé, la version Studio envoie son son d'origine
    final parts = <double>[];
    final l = await OnlineShare(httpClient: s.client, fixedSite: site, pause: Duration.zero)
        .upload(pack, progress: (x, _) => parts.add(x));
    expect(parts.last, 1.0);
    final ids = p.trackIds;
    expect([...s.files['audio/${ids[1]}/0']!, ...s.files['audio/${ids[1]}/1']!],
        File('${Paths.music.path}/gros.mp3').readAsBytesSync());
    expect(s.files['cover/${ids[0]}/0'], [4, 5]);
    expect(s.files['audio/${ids[3]}/0'], [1, 2, 3]);
    final m = jsonDecode(s.manifest!) as Map;
    expect(m['playlists'][0]['name'], 'Soirée d\'été');
    expect(m['tracks'][ids[0]]['audio'], 'm4a');
    expect(m['tracks'][ids[0]].containsKey('liked'), isFalse);   // mes « j'aime » restent à moi
    expect(m['tracks'][ids[2]]['audio'], isNull);
    expect(PcLink.parse(l.url)!.isOnline, isTrue);
    expect(l.alive, isTrue);
  });

  test('panne ou annulation : le lien à moitié envoyé est effacé', () async {
    var s = FakeSite()..failures = 99;
    await expectLater(OnlineShare(httpClient: s.client, fixedSite: site, pause: Duration.zero).upload(SharePack.of(lib, p)),
        throwsA(isA<ShareException>()));
    expect(s.deleted, 1);
    s = FakeSite();
    final o = OnlineShare(httpClient: s.client, fixedSite: site, pause: Duration.zero);
    await expectLater(o.upload(SharePack.of(lib, p), progress: (_, _) => o.cancel()), throwsA(isA<ShareException>()));
    expect(s.deleted, 1);
    expect(s.manifest, isNull);
  });

  test('la playlist change : nouvelle empreinte', () {
    final a = shareSignature(lib, p);
    expect(shareSignature(lib, p), a);
    lib.removeFromPlaylist(p.id, [p.trackIds.last]);
    expect(shareSignature(lib, p), isNot(a));
  });

  test('lien léger : aller et retour', () {
    final d = SharedPlaylist.parse(SharedPlaylist.encode(p.name, lib.playlistTracks(p.id)))!;
    expect(d.name, 'Soirée d\'été');
    expect([for (final t in d.tracks) t.videoId], ['dQw4w9WgXcQ', '', 'abcdefghijk', '']);
    expect(d.tracks[0].duration, 62);
  });

  final local = Platform.environment['FOURTAFY_SITE'];
  test('vrai worker.js en local', skip: local == null, () async {
    final o = OnlineShare(fixedSite: local, pause: const Duration(milliseconds: 100));
    final l = await o.upload(SharePack.of(lib, p));
    final offer = await fetchOffer(PcLink('x', l.code, '$local/s/${l.code}'));
    expect(offer.playlists.single.trackIds, p.trackIds);
    final got = await http.get(Uri.parse('$local/s/${l.code}/audio/${p.trackIds[1]}'));
    expect(got.bodyBytes, File('${Paths.music.path}/gros.mp3').readAsBytesSync());
    await o.delete(l);
    expect((await http.get(Uri.parse('$local/s/${l.code}/manifest'))).statusCode, 404);
  });
}
