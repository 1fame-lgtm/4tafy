// Captures de tous les écrans aux tailles iPhone (petit, moyen, grand), avec une fausse bibliothèque.
// Sert à vérifier l'affichage (aucun texte qui déborde ou se chevauche) sans iPhone.
// Lancer : flutter test test/screens_test.dart   → images dans test/screens/
@Tags(['screens'])
library;

import 'dart:async';
import 'dart:io';
import 'dart:math';
import 'dart:ui' as ui;

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:fourtafy/app.dart';
import 'package:fourtafy/audio/engine.dart';
import 'package:fourtafy/audio/player.dart';
import 'package:fourtafy/core/library.dart';
import 'package:fourtafy/core/paths.dart';
import 'package:fourtafy/core/store.dart';
import 'package:fourtafy/main.dart';
import 'package:fourtafy/services/extras.dart';
import 'package:fourtafy/services/importer.dart';
import 'package:fourtafy/services/lyrics.dart';
import 'package:fourtafy/services/pc_sync.dart';
import 'package:fourtafy/ui/add_menu.dart';
import 'package:fourtafy/ui/artist.dart';
import 'package:fourtafy/ui/library_page.dart';
import 'package:fourtafy/ui/now_playing.dart';
import 'package:fourtafy/ui/settings_page.dart';
import 'package:fourtafy/ui/sound.dart';
import 'package:fourtafy/ui/studio.dart';
import 'package:fourtafy/ui/widgets.dart';
import 'package:fourtafy/ui/wrapped.dart';
import 'package:material_ui/material_ui.dart';
import 'package:package_info_plus/package_info_plus.dart';

class FakeEngine implements AudioEngine {
  final _c = StreamController<EngineEvent>.broadcast();
  @override
  Stream<EngineEvent> get events => _c.stream;
  @override
  bool get supportsEffects => true;
  @override
  Future<double> open(String path, {double start = 0, bool autoplay = true}) async => 214;
  @override
  Future<void> play() async {}
  @override
  Future<void> pause() async {}
  @override
  Future<void> stop() async {}
  @override
  Future<void> seek(double seconds) async {}
  @override
  Future<void> setVolume(double v) async {}
  @override
  Future<void> setEffects(Map<String, Object?> fx) async {}
  @override
  Future<void> setNowPlaying({required String title, required String artist, required String album, required String art,
      required double duration}) async {}
}

const sizes = {'petit_375x667': Size(375, 667), 'moyen_390x844': Size(390, 844), 'grand_430x932': Size(430, 932)};

Future<void> loadFonts() async {
  final dir = '${Platform.environment['FLUTTER_ROOT'] ?? 'G:/dev/flutter'}/bin/cache/artifacts/material_fonts';
  final roboto = FontLoader('Roboto');
  for (final w in ['regular', 'medium', 'bold', 'black', 'light']) {
    roboto.addFont(Future.value(ByteData.sublistView(File('$dir/roboto-$w.ttf').readAsBytesSync())));
  }
  await roboto.load();
  final icons = FontLoader('MaterialIcons')
    ..addFont(Future.value(ByteData.sublistView(File('$dir/materialicons-regular.otf').readAsBytesSync())));
  await icons.load();
}

Future<List<int>> coverPng(int seed) async {
  final r = Random(seed);
  final rec = ui.PictureRecorder();
  final c = Canvas(rec);
  final a = Color.fromARGB(255, 40 + r.nextInt(200), 40 + r.nextInt(200), 40 + r.nextInt(200));
  final b = Color.fromARGB(255, r.nextInt(120), r.nextInt(120), r.nextInt(160));
  c.drawRect(const Rect.fromLTWH(0, 0, 300, 300),
      Paint()..shader = ui.Gradient.linear(Offset.zero, const Offset(300, 300), [a, b]));
  c.drawCircle(Offset(80 + r.nextDouble() * 140, 80 + r.nextDouble() * 140), 60, Paint()..color = Colors.white24);
  final img = await rec.endRecording().toImage(300, 300);
  return (await img.toByteData(format: ui.ImageByteFormat.png))!.buffer.asUint8List();
}

Future<void> fakeData() async {
  PackageInfo.setMockInitialValues(appName: '4tafy', packageName: 'app.fourtafy', version: '1.0.0', buildNumber: '1',
      buildSignature: '');
  final root = Directory('${Directory.systemTemp.path}/4tafy_screens_${DateTime.now().microsecondsSinceEpoch}');
  Paths.root = root;
  for (final d in [root, Paths.music, Paths.covers, Paths.lyrics]) {
    d.createSync(recursive: true);
  }
  settings = Settings()..load();
  library = Library()..load();
  const names = [
    ('Nuit blanche', 'Aya Nakamura'), ('Une chanson avec un titre extrêmement long pour tester l\'affichage (Remix 2026)', 'Orelsan, Stromae feat. Angèle'),
    ('Solo', 'Ninho'), ('Bande organisée', 'Jul, SCH, Naps'), ('Tout va bien', 'Alonzo'), ('Désolé', 'Gims'),
    ('La kiffance', 'Naps'), ('Pookie', 'Aya Nakamura'), ('Djadja', 'Aya Nakamura'), ('Ciel', 'Gims'),
    ('Jefe', 'Ninho'), ('Au DD', 'PNL'), ('Bené', 'Ninho'), ('Mélrose Place', 'Keblack'), ('Tchikita', 'Jul'),
    ('Laisse-moi', 'Kaaris'), ('Petit génie', 'Jungeli'), ('Dernière danse', 'Indila'), ('Bella', 'Maître Gims'),
    ('Sapés comme jamais', 'Gims, Niska'),
  ];
  final ids = <String>[];
  for (var i = 0; i < names.length; i++) {
    final f = File('${Paths.music.path}/t$i.m4a')..writeAsBytesSync([0]);
    final cv = File('${Paths.covers.path}/c$i.jpg')..writeAsBytesSync(await coverPng(i));
    final t = library.addTrack({'title': names[i].$1, 'artist': names[i].$2, 'album': 'Album', 'duration': 150 + i * 7,
      'path': Paths.relative(f.path), 'cover': Paths.relative(cv.path), 'source': 'deezer', 'liked': i % 3 == 0,
      'plays': (20 - i) * 2, 'added': 1700000000 + i * 1000});
    ids.add(t.id);
  }
  for (final (name, n) in [('Rap FR', 12), ('Soirée d\'été entre amis au bord de la piscine', 8), ('Chill', 5), ('Sport', 9)]) {
    final p = library.createPlaylist(name, description: name == 'Chill' ? 'Pour se poser le soir' : '');
    library.addToPlaylist(p.id, ids.take(n).toList());
  }
  saveLyrics(ids[1], {
    'syncedLyrics': '[00:01.00]Première ligne des paroles qui commence\n[00:04.50]Deuxième ligne un peu plus longue que la première pour voir\n'
        '[00:08.00]Troisième ligne\n[00:11.00]Quatrième ligne du refrain\n[00:14.00]Cinquième ligne\n[00:17.00]Sixième ligne',
    'duration': 214,
  });
  final now = DateTime.now();
  final days = <String, dynamic>{};
  for (var d = 0; d < 30; d++) {
    days[now.subtract(Duration(days: d)).toIso8601String().substring(0, 10)] = {
      for (var k = 0; k < 6; k++) ids[(d + k) % ids.length]: 300 + (d * 37 + k * 91) % 900,
    };
  }
  writeJson(Paths.file('stats.json'), {'days': days});
  settings['followed'] = [{'name': 'Aya Nakamura', 'since': '2026-01-01'}, {'name': 'Ninho', 'since': '2026-01-01'}];
  player = PlayerController(library, settings, engine: FakeEngine());
  importer = Importer(library);
  follow = Follow(settings);
  discover = Discover(library, settings);
  lyricsIndex = LyricsIndex(library);
  await player.playIds(ids, 1);
  player.position.value = 9.2;
}

Future<void> settle(WidgetTester t) async {
  for (var i = 0; i < 6; i++) {
    await t.pump(const Duration(milliseconds: 120));
  }
  // les pochettes (fichiers) se chargent en vrai asynchrone
  await t.runAsync(() async {
    for (final e in find.byType(Image).evaluate()) {
      final img = e.widget as Image;
      final prov = img.image is ResizeImage ? (img.image as ResizeImage).imageProvider : img.image;
      if (prov is! FileImage) continue;
      try {
        await precacheImage(img.image, e).timeout(const Duration(seconds: 3));
      } catch (_) {}
    }
  });
  for (var i = 0; i < 4; i++) {
    await t.pump(const Duration(milliseconds: 120));
  }
}

void main() {
  autoUpdateGoldenFiles = true;   // ce sont des captures à regarder, pas des références à comparer
  setUpAll(loadFonts);

  final only = Platform.environment['SCREENS'];
  for (final entry in sizes.entries.where((e) => only == null || e.key.startsWith(only))) {
    testWidgets('écrans ${entry.key}', timeout: const Timeout(Duration(minutes: 10)), (t) async {
      t.view.physicalSize = entry.value * 3;
      t.view.devicePixelRatio = 3;
      t.view.padding = const FakeViewPadding(top: 47 * 3, bottom: 34 * 3);
      t.view.viewPadding = const FakeViewPadding(top: 47 * 3, bottom: 34 * 3);
      await t.runAsync(fakeData);
      final errors = <String>[];
      final old = FlutterError.onError;
      FlutterError.onError = (d) {
        errors.add(d.exceptionAsString());
        debugPrint('ERREUR ${d.exceptionAsString()} ${d.stack}');
      };

      Future<void> shot(String name) async {
        await settle(t);
        await expectLater(find.byType(MaterialApp), matchesGoldenFile('screens/${entry.key}/$name.png'));
      }

      Future<void> back() async {
        rootNav.currentState!.popUntil((r) => r.isFirst);
        await t.pump(const Duration(milliseconds: 500));
      }

      await t.pumpWidget(const FourtafyApp());
      await shot('01_accueil');
      await t.tap(find.text('Rechercher').last);
      await shot('02_recherche');
      await t.tap(find.text('Bibliothèque').last);
      await shot('03_bibliotheque');
      pushInTab!(PlaylistPage(library.playlists[1].id));
      await shot('04_playlist');
      pushInTab!(const AllTracksPage());
      await shot('05_tous_les_titres');
      pushInTab!(const ArtistPage('Aya Nakamura'));
      await shot('06_artiste');
      pushInTab!(const SettingsPage());
      await shot('07_reglages');
      pushInTab!(const ThemePage());
      await shot('08_theme');
      pushInTab!(const WrappedPage());
      await shot('09_wrapped');
      pushInTab!(const StatsPage());
      await shot('10_stats');
      openNowPlaying(rootNav.currentContext!);
      await shot('11_lecteur');
      await t.tap(find.byTooltip('Paroles'));
      await shot('12_paroles');
      await t.tap(find.byTooltip('File'));
      await shot('13_file');
      unawaited(showEq(rootNav.currentContext!));
      await shot('14_egaliseur');
      await back();
      openNowPlaying(rootNav.currentContext!);
      await t.pump(const Duration(milliseconds: 400));
      unawaited(showStage(rootNav.currentContext!));
      await shot('15_scene');
      await back();
      unawaited(openStudio(rootNav.currentContext!, player.current!));
      await shot('16_studio');
      await back();
      unawaited(showTrackMenu(rootNav.currentContext!, player.current!));
      await shot('17_menu_son');
      await back();
      pushInTab!(const ReceivePage());
      await shot('18_recevoir');
      pushInTab!(ReceivePage(offer: PcOffer(const PcLink('192.168.1.20:8766', 'k'), 'DESKTOP-4TAFY', [
        PcPlaylist('a', 'Rap FR', List.generate(142, (i) => 't$i'), false),
        PcPlaylist('b', 'Soirée d\'été entre amis au bord de la piscine, version longue', List.generate(38, (i) => 't$i'), false),
        PcPlaylist('c', 'Chill', ['t1'], false),
      ], {})));
      await shot('19_recevoir_choix');
      await back();
      // premier lancement : bibliothèque vide
      player.forget(library.tracks.keys.toList());
      library.removeTracks(library.tracks.keys.toList());
      await t.tap(find.text('Accueil').last);
      await shot('20_bibliotheque_vide');

      FlutterError.onError = old;
      player.dispose();
      await t.pump(const Duration(seconds: 1));
      expect(errors, isEmpty, reason: errors.join('\n\n'));
    });
  }
}
