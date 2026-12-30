// Captures de tous les écrans aux tailles iPhone (petit, moyen, grand), avec une fausse bibliothèque.
// Sert à vérifier l'affichage (aucun texte qui déborde ou se chevauche) sans iPhone.
// Lancer : flutter test test/screens_test.dart   → images dans test/screens/
@Tags(['screens'])
library;

import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';
import 'dart:ui' as ui;

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:fourtafy/app.dart';
import 'package:fourtafy/audio/engine.dart';
import 'package:fourtafy/audio/player.dart';
import 'package:fourtafy/core/i18n.dart';
import 'package:fourtafy/core/library.dart';
import 'package:fourtafy/core/paths.dart';
import 'package:fourtafy/core/store.dart';
import 'package:fourtafy/main.dart';
import 'package:fourtafy/services/extras.dart';
import 'package:fourtafy/services/importer.dart';
import 'package:fourtafy/services/sync.dart';
import 'package:fourtafy/services/lyrics.dart';
import 'package:fourtafy/services/pc_sync.dart';
import 'package:fourtafy/ui/add_menu.dart';
import 'package:fourtafy/ui/artist.dart';
import 'package:fourtafy/ui/library_page.dart';
import 'package:fourtafy/ui/look.dart';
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

final demoCovers = <List<int>>[];
List<(String, String)> demoNames(String dir) {
  final tracks = (jsonDecode(File('$dir/library.json').readAsStringSync()) as Map)['tracks'];
  final list = [for (final t in tracks is Map ? tracks.values : tracks as List) t as Map];
  demoCovers.addAll([for (final t in list) File(t['cover'] as String).readAsBytesSync()]);
  return [for (final t in list) (t['title'] as String, t['artist'] as String)];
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
  final demo = Platform.environment['DEMO'];   // bibliothèque de démo (dossier de 4tafy PC) pour les images du site
  final List<(String, String)> names = demo != null ? demoNames(demo) : const [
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
    final cv = File('${Paths.covers.path}/c$i.jpg')..writeAsBytesSync(demo != null ? demoCovers[i] : await coverPng(i));
    final t = library.addTrack({'title': names[i].$1, 'artist': names[i].$2, 'album': 'Album', 'duration': 150 + i * 7,
      'path': Paths.relative(f.path), 'cover': Paths.relative(cv.path), 'source': 'deezer', 'liked': i % 3 == 0,
      'plays': (20 - i) * 2, 'added': 1700000000 + i * 1000});
    ids.add(t.id);
    await coverColors(cv.path);   // couleurs prêtes : le faux temps des tests ne laisse pas lire les fichiers
  }
  for (final (name, n) in [('Rap FR', 12), (demo != null ? 'Soirée' : 'Soirée d\'été entre amis au bord de la piscine', 8), ('Chill', 5), ('Sport', 9)]) {
    final p = library.createPlaylist(name, description: name == 'Chill' ? 'Pour se poser le soir' : '');
    library.addToPlaylist(p.id, ids.take(n).toList());
  }
  if (demo != null) {
    for (final (i, p) in library.playlists.indexed) {
      final f = File('${Paths.covers.path}/p$i.jpg')..writeAsBytesSync(demoCovers[names.length - 1 - i]);
      p.data['cover'] = Paths.relative(f.path);
    }
  }
  saveLyrics(ids[demo != null ? 3 : 1], {
    'syncedLyrics': demo != null ? '[00:01.00]On marche sans savoir l\'heure\n[00:05.00]la ville respire encore\n[00:08.00]et les néons s\'éteignent\n[00:12.00]un par un dans le décor\n[00:16.00]Garde ma main dans la tienne' : '[00:01.00]Première ligne des paroles qui commence\n[00:04.50]Deuxième ligne un peu plus longue que la première pour voir\n'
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
  deviceSync = SyncService(library, importer, (_) {});
  discover = Discover(library, settings);
  lyricsIndex = LyricsIndex(library);
  await player.playIds(ids, demo != null ? 3 : 1);
  player.position.value = 9.2;
}

Future<void> settle(WidgetTester t) async {
  for (var i = 0; i < 6; i++) {
    await t.pump(const Duration(milliseconds: 120));
  }
  // les pochettes (fichiers) se lisent en vrai temps, par étapes : on laisse avancer puis on redessine
  for (var i = 0; i < 8; i++) {
    await t.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 40)));
    await t.pump(const Duration(milliseconds: 60));
  }
}

void main() {
  autoUpdateGoldenFiles = true;   // ce sont des captures à regarder, pas des références à comparer
  setUpAll(loadFonts);

  final only = Platform.environment['SCREENS'];
  // LOOK=_clair : thème clair, anglais, mur de pochettes ; LOOK=_gros : textes agrandis dans les réglages de l'iPhone
  final look = Platform.environment['LOOK'] ?? '';
  for (final entry in sizes.entries.where((e) => only == null || e.key.startsWith(only))) {
    testWidgets('écrans ${entry.key}', timeout: const Timeout(Duration(minutes: 10)), (t) async {
      t.view.physicalSize = entry.value * 3;
      t.view.devicePixelRatio = 3;
      t.view.padding = const FakeViewPadding(top: 47 * 3, bottom: 34 * 3);
      t.view.viewPadding = const FakeViewPadding(top: 47 * 3, bottom: 34 * 3);
      await t.runAsync(fakeData);
      if (look == '_gros') t.platformDispatcher.textScaleFactorTestValue = 1.35;
      if (look == '_clair') {
        settings['preset'] = 'macOS Clair';
        settings['track_wall'] = true;
        lang = settings['language'] = 'en';
      } else {
        lang = 'fr';
      }
      final errors = <String>[];
      final old = FlutterError.onError;
      FlutterError.onError = (d) {
        errors.add(d.exceptionAsString());
        debugPrint('ERREUR ${d.exceptionAsString()} ${d.toString()}');
      };

      Future<void> shot(String name) async {
        await settle(t);
        await expectLater(find.byType(MaterialApp), matchesGoldenFile('screens/${entry.key}$look/$name.png'));
      }

      Future<void> back() async {
        rootNav.currentState!.popUntil((r) => r.isFirst);
        await t.pump(const Duration(milliseconds: 500));
      }

      await t.pumpWidget(const FourtafyApp());
      await shot('01_accueil');
      await t.tap(find.text(tr('Rechercher')).last);
      await shot('02_recherche');
      await t.tap(find.text(tr('Bibliothèque')).last);
      await shot('03_bibliotheque');
      pushInTab!(PlaylistPage(library.playlists[1].id));
      await shot('04_playlist');
      await t.drag(find.byType(CustomScrollView).last, const Offset(0, -330));
      await shot('04b_playlist_defilee');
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
      await t.tap(find.byTooltip(tr('Paroles')));
      await shot('12_paroles');
      await t.tap(find.byTooltip(tr('File')));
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
      await t.tap(find.text(tr('Accueil')).last);
      await shot('20_bibliotheque_vide');

      FlutterError.onError = old;
      player.dispose();
      await t.pump(const Duration(seconds: 1));
      expect(errors, isEmpty, reason: errors.join('\n\n'));
    });
  }

  testWidgets('gestes du lecteur', skip: only != null && only != 'gestes', (t) async {
    t.view.physicalSize = const Size(390, 844) * 3;
    t.view.devicePixelRatio = 3;
    await t.runAsync(fakeData);
    lang = 'fr';
    await t.pumpWidget(const FourtafyApp());
    await settle(t);
    expect(player.index, 1);
    // mini-lecteur : glisser de côté = son suivant, toucher = plein écran
    await t.fling(find.byType(MiniPlayer), const Offset(-200, 0), 900);
    await settle(t);
    expect(player.index, 2);
    await t.tap(find.descendant(of: find.byType(MiniPlayer), matching: find.text(player.current!.title)));
    await settle(t);
    expect(find.byType(CoverPager), findsOneWidget);
    // glisser les pochettes change de son, dans les deux sens
    await t.fling(find.byType(CoverPager), const Offset(-250, 0), 1200);
    for (var i = 0; i < 12; i++) {
      await t.pump(const Duration(milliseconds: 100));
    }
    expect(player.index, 3);
    await t.fling(find.byType(CoverPager), const Offset(250, 0), 1200);
    for (var i = 0; i < 12; i++) {
      await t.pump(const Duration(milliseconds: 100));
    }
    expect(player.index, 2);
    // boutons et saut lointain : la pochette au centre suit
    PageController pages() => t.widget<PageView>(find.byType(PageView)).controller!;
    await player.next();
    await settle(t);
    expect(player.index, 3);
    expect(pages().page, closeTo(3, 0.01));
    await player.jumpTo(12);
    await settle(t);
    expect(player.index, 12);
    expect(pages().page, closeTo(12, 0.01));
    // barre de lecture : toucher le milieu, puis glisser
    await t.tapAt(t.getCenter(find.byType(WaveBar)));
    await t.pump(const Duration(milliseconds: 100));
    expect(player.position.value, closeTo(player.duration / 2, 3));
    await t.dragFrom(t.getCenter(find.byType(WaveBar)), const Offset(90, 0));
    await t.pump(const Duration(milliseconds: 100));
    expect(player.position.value, greaterThan(player.duration * 0.7));
    // pause : la barre s'aplatit et plus rien ne tourne
    await player.toggle();
    for (var i = 0; i < 10; i++) {
      await t.pump(const Duration(milliseconds: 200));
    }
    expect(t.hasRunningAnimations, isFalse);
    // glisser vers le bas ferme le lecteur
    await t.flingFrom(const Offset(195, 25), const Offset(0, 300), 1500);
    await settle(t);
    expect(find.byType(CoverPager), findsNothing);
    player.dispose();
    await t.pump(const Duration(seconds: 1));
  });
}
