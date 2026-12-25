// Captures du partage d'une playlist (menu, envoi, erreur, playlist trop grosse) aux tailles iPhone, FR et EN.
// Lancer : flutter test test/share_screens_test.dart   → images dans test/screens/
@Tags(['screens'])
library;

import 'dart:async';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:fourtafy/app.dart';
import 'package:fourtafy/core/i18n.dart' as i18n;
import 'package:fourtafy/main.dart';
import 'package:fourtafy/services/online_share.dart';
import 'package:fourtafy/ui/library_page.dart';
import 'package:fourtafy/ui/share_playlist.dart';
import 'package:fourtafy/ui/now_playing.dart';
import 'package:material_ui/material_ui.dart';

import 'screens_test.dart' show fakeData, loadFonts, sizes;

class _StuckShare extends OnlineShare {
  final bool fail;
  _StuckShare({this.fail = false});
  @override
  Future<SharedLink> upload(SharePack pack, {void Function(double part, int songs)? progress}) {
    if (fail) return Future.error(const ShareException('Site 4tafy injoignable : vérifie ta connexion internet.'));
    Future<void>.delayed(const Duration(milliseconds: 50), () => progress?.call(0.42, 3));
    return Completer<SharedLink>().future;
  }
}

void main() {
  autoUpdateGoldenFiles = true;
  setUpAll(loadFonts);
  for (final (size, lang) in [('petit_375x667', 'fr'), ('grand_430x932', 'en')]) {
    testWidgets('partage $size $lang', (t) async {
      t.view.physicalSize = sizes[size]! * 3;
      t.view.devicePixelRatio = 3;
      t.view.padding = const FakeViewPadding(top: 47 * 3, bottom: 34 * 3);
      await t.runAsync(fakeData);
      i18n.lang = lang;
      final errors = <String>[];
      final old = FlutterError.onError;
      FlutterError.onError = (d) => errors.add(d.exceptionAsString());
      Future<void> wait() async {
        for (var i = 0; i < 6; i++) {
          await t.pump(const Duration(milliseconds: 120));
        }
      }

      Future<void> shot(String name) async {
        await wait();
        await expectLater(find.byType(MaterialApp), matchesGoldenFile('screens/$size/$name.png'));
      }

      Future<void> back() async {
        rootNav.currentState!.popUntil((r) => r.isFirst);
        await t.pump(const Duration(milliseconds: 500));
      }

      await t.pumpWidget(const FourtafyApp());
      await wait();
      final p = library.playlists[1], ctx = rootNav.currentContext!;
      final share = find.text(i18n.tr('Partager')), unshare = find.text(i18n.tr('Supprimer le lien de partage'));
      pushInTab!(PlaylistPage(p.id));
      await wait();
      await t.tap(find.descendant(of: find.byType(SliverPersistentHeader), matching: find.byIcon(Icons.more_horiz_rounded)).last);
      await wait();
      expect(share, findsOneWidget);
      expect(unshare, findsNothing);
      await back();
      settings.data['online_shares'] = {p.id: {'code': 'a', 'token': 'b', 'url': 'https://x.y/s/a',
        'expires': DateTime.now().millisecondsSinceEpoch + 86400000}};
      await t.tap(find.descendant(of: find.byType(SliverPersistentHeader), matching: find.byIcon(Icons.more_horiz_rounded)).last);
      await shot('21_menu_playlist');
      expect(unshare, findsOneWidget);
      await back();
      final pack = SharePack.of(library, p);
      Future<void> dialog(OnlineShare s, String name) async {
        unawaited(showDialog<void>(context: ctx, builder: (_) => ShareProgress(pack, s)));
        await shot(name);
        await back();
      }

      await dialog(_StuckShare(), '22_partage_envoi');
      await dialog(_StuckShare(fail: true), '23_partage_erreur');
      final big = SharePack(pack.name, pack.manifest, [ShareFile('audio', 'x', File('x.m4a'), 412 * 1048576)]);
      unawaited(confirmListOnly(ctx, big));
      await shot('24_partage_trop_gros');
      await back();
      FlutterError.onError = old;
      player.dispose();
      await t.pump(const Duration(seconds: 1));
      i18n.lang = 'fr';
      expect(errors, isEmpty, reason: errors.join('\n\n'));
    });
  }
}
