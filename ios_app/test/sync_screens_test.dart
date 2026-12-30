// La page « Mes appareils » (synchro) aux tailles iPhone, FR et EN, puis deux iPhone reliés par un faux serveur.
// Lancer : flutter test test/sync_screens_test.dart   → images dans test/screens/
@Tags(['screens'])
library;

import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:fourtafy/app.dart';
import 'package:fourtafy/core/i18n.dart' as i18n;
import 'package:fourtafy/main.dart';
import 'package:fourtafy/services/sync.dart';
import 'package:fourtafy/services/sync_core.dart';
import 'package:fourtafy/ui/sync_page.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

import 'screens_test.dart' show fakeData, loadFonts, sizes;

/// Même règle que le site : on n'écrit que si on connaît la dernière version.
class FakeSite {
  int rev = 0;
  bool lost = false, stopped = false;
  Uint8List data = Uint8List(0);
  late final client = MockClient((q) async {
    final known = int.tryParse(q.headers['X-Rev'] ?? '') ?? -1;
    if (q.method == 'GET') {
      if (lost) return http.Response('', 404);
      if (stopped) return http.Response('', 410);
      if (rev == 0) return http.Response('', 404, headers: {'x-sync': '1'});
      return known == rev ? http.Response('', 204) : http.Response.bytes(data, 200, headers: {'x-rev': '$rev'});
    }
    if (q.method == 'DELETE') {
      rev = 0;
      return http.Response('', 200);
    }
    if (known != rev) return http.Response('', 409);
    data = q.bodyBytes;
    return http.Response('', 200, headers: {'x-rev': '${++rev}'});
  });
}

void main() {
  autoUpdateGoldenFiles = true;
  setUpAll(loadFonts);
  for (final (size, lang) in [('petit_375x667', 'fr'), ('petit_375x667', 'en'), ('grand_430x932', 'en')]) {
    testWidgets('synchro $size $lang', (t) async {
      t.view.physicalSize = sizes[size]! * 3;
      t.view.devicePixelRatio = 3;
      t.view.padding = const FakeViewPadding(top: 47 * 3, bottom: 34 * 3);
      await t.runAsync(fakeData);
      i18n.lang = lang;
      final errors = <String>[];
      final old = FlutterError.onError;
      FlutterError.onError = (d) => errors.add(d.exceptionAsString());
      final site = FakeSite();
      deviceSync = SyncService(library, importer, (_) {}, web: site.client, site: () async => 'https://x.y');
      Future<void> shot(String name) async {
        for (var i = 0; i < 6; i++) {
          await t.pump(const Duration(milliseconds: 120));
        }
        await expectLater(find.byType(MaterialApp), matchesGoldenFile('screens/$size/$name$lang.png'));
      }

      await t.pumpWidget(const FourtafyApp());
      await t.pump(const Duration(milliseconds: 500));
      openSync();
      await shot('30_synchro_');
      deviceSync.start('4T2K9QW7ERXYZ0123ABC');
      await t.pump(const Duration(milliseconds: 50));
      await t.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 400)));
      expect(site.rev, 1);
      expect(deviceSync.error, '');
      // un autre appareil aime un son, ajoute un son à une playlist et en crée une
      final k = SyncKeys(deviceSync.code), doc = k.open(site.data), liked = library.allTracks().first;
      final key = ((deviceSync.d['state'] as Json)['ids'] as Map).entries.firstWhere((e) => e.value == liked.id).key;
      final was = liked.liked, now = DateTime.now().millisecondsSinceEpoch + 5000;
      final r = (doc['tracks'] as Json)[key] as Json;
      r['l'] = was ? 0 : 1;
      r['lt'] = now;
      (doc['tracks'] as Json)['Youtube:abcdefghijk'] = {...r, 'm': ['Neuf', 'Ailleurs', ''], 's': 'youtube', 'u': ''};
      (doc['playlists'] as Json)['autre'] = {'n': 'Venue du PC', 'x': '', 'k': [key], 't': now, 'del': 0, 'c': now};
      site.data = k.seal(doc);
      site.rev++;
      deviceSync.d['auto'] = false;
      await t.runAsync(deviceSync.sync);
      expect(library.get(liked.id)!.liked, !was);
      expect(library.playlists.firstWhere((p) => p.name == 'Venue du PC').trackIds, [liked.id]);
      expect(deviceSync.toFetch.length, 1);
      await shot('31_synchro_active_');
      await t.drag(find.byType(ListView).last, const Offset(0, -900));
      await shot('32_synchro_bas_');
      // la liste des appareils reste la même après un essai sans rien de neuf
      final before = site.rev;
      await t.runAsync(deviceSync.sync);
      expect(site.rev, before);
      site.lost = true;                      // site qui répond « introuvable » par erreur : la synchro reste en place
      await t.runAsync(deviceSync.sync);
      expect(deviceSync.on, true);
      expect(deviceSync.error, isNotEmpty);
      site
        ..lost = false
        ..rev = 0;                           // bloc effacé après 6 mois : recréé avec tout son contenu
      await t.runAsync(deviceSync.sync);
      expect(site.rev, 1);
      expect(k.open(site.data)['playlists'], contains('autre'));
      expect(library.playlists.any((p) => p.name == 'Venue du PC'), true);
      site.stopped = true;                   // arrêtée « partout » ailleurs
      await t.runAsync(deviceSync.sync);
      expect(deviceSync.on, false);
      FlutterError.onError = old;
      expect(errors, isEmpty, reason: errors.join('\n'));
      await t.pumpWidget(const SizedBox());
      await t.pump(const Duration(seconds: 5));
    });
  }
}
