// 4tafy pour iPhone : même lecteur que la version PC (bibliothèque, playlists, recherche en ligne, paroles karaoké,
// égaliseur, mode scène, Studio, Wrapped), mis à jour depuis GitHub.
import 'dart:async';
import 'dart:io';
import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:media_kit/media_kit.dart';

import 'app.dart';
import 'audio/player.dart';
import 'core/i18n.dart';
import 'core/library.dart';
import 'core/paths.dart';
import 'core/store.dart';
import 'core/theme.dart';
import 'services/extras.dart';
import 'services/importer.dart';
import 'services/bg_download.dart';
import 'services/pc_sync.dart';
import 'services/share_link.dart';
import 'services/spotify.dart';
import 'services/sync.dart';
import 'services/sync_core.dart';
import 'ui/add_menu.dart';
import 'ui/home.dart';
import 'ui/library_page.dart';
import 'ui/look.dart';
import 'ui/now_playing.dart';
import 'ui/search.dart';
import 'ui/sync_page.dart';
import 'ui/widgets.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (!Platform.isIOS) MediaKit.ensureInitialized();
  await Paths.init();
  settings = Settings()..load();
  lang = settings['language'] as String? ?? 'fr';
  library = Library()..load();
  discover = Discover(library, settings)..cleanup();
  player = PlayerController(library, settings);
  importer = Importer(library);
  follow = Follow(settings);
  deviceSync = SyncService(library, importer, toast)..load();
  lyricsIndex = LyricsIndex(library);
  watchQueueEnd();
  importer.finished.listen((r) {
    if (r.$3 != null) toast(r.$3!);
  });
  // téléchargements confiés à iOS : ceux finis pendant que l'app était fermée entrent dans la bibliothèque
  unawaited(initBackgroundDownloads(importer.finishBackground));
  spotifyKeys = () => ((settings['spotify_id'] as String? ?? '').trim(), (settings['spotify_secret'] as String? ?? '').trim());
  WidgetsBinding.instance.addObserver(_links);
  runApp(const FourtafyApp());
  // app ouverte par le QR code du PC (lien « fourtafy://recevoir?… »)
  final first = WidgetsBinding.instance.platformDispatcher.defaultRouteName;
  if (parseSyncCode(first.contains('://') ? first : '').isNotEmpty) {
    WidgetsBinding.instance.addPostFrameCallback((_) => openSync(parseSyncCode(first)));
  } else if (PcLink.parse(first) != null) {
    WidgetsBinding.instance.addPostFrameCallback((_) => openReceive(PcLink.parse(first)));
  } else if (SharedPlaylist.isShare(first)) {
    WidgetsBinding.instance.addPostFrameCallback((_) => unawaited(_openShared(first)));
  }
  unawaited(player.restoreSession());
  unawaited(backgroundChecks());
}

final _links = _LinkObserver();

/// Lien de partage d'une playlist ouvert (envoyé par un ami ou scanné) : la playlist s'ajoute à la bibliothèque.
Future<void> _openShared(String link) async {
  try {
    toast(await importer.addLink(link));
    selectTab?.call(2);
  } catch (e) {
    toast(e.toString().replaceFirst('Exception: ', ''));
  }
}

/// Liens ouverts pendant que l'app tourne (QR code du PC scanné avec l'appareil photo).
class _LinkObserver with WidgetsBindingObserver {
  @override
  Future<bool> didPushRouteInformation(RouteInformation routeInformation) async {
    final text = routeInformation.uri.toString();
    if (SharedPlaylist.isShare(text)) {
      unawaited(_openShared(text));
      return true;
    }
    if (text.contains('://') && parseSyncCode(text).isNotEmpty) {
      openSync(parseSyncCode(text));
      return true;
    }
    final link = PcLink.parse(text);
    if (link == null) return false;
    openReceive(link);
    return true;
  }
}

class FourtafyApp extends StatelessWidget {
  const FourtafyApp({super.key});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: settings,
    builder: (context, _) {
      final p = pal;
      SystemChrome.setSystemUIOverlayStyle(p.dark ? SystemUiOverlayStyle.light : SystemUiOverlayStyle.dark);
      return MaterialApp(
        title: '4tafy',
        debugShowCheckedModeBanner: false,
        theme: buildTheme(p),
        // textes agrandis dans les réglages de l'iPhone : suivis jusqu'à +35 %, au-delà rien ne tiendrait
        builder: (_, child) => MediaQuery.withClampedTextScaling(maxScaleFactor: 1.35, child: child!),
        navigatorKey: rootNav,
        scaffoldMessengerKey: messengerKey,
        // l'app peut être ouverte par un lien (QR code du PC) : on démarre toujours sur l'écran principal
        // (pas de « home » : Flutter refuse home + onGenerateInitialRoutes ; onGenerateRoute ne sert que de secours)
        onGenerateInitialRoutes: (_) => [MaterialPageRoute<void>(builder: (_) => const Shell())],
        onGenerateRoute: (_) => MaterialPageRoute<void>(builder: (_) => const Shell()),
      );
    },
  );
}

/// Trois onglets (chacun garde sa navigation), le mini-lecteur au-dessus de la barre d'onglets.
class Shell extends StatefulWidget {
  const Shell({super.key});
  @override
  State<Shell> createState() => _ShellState();
}

class _ShellState extends State<Shell> {
  int tab = 0;
  final _navs = List.generate(3, (_) => GlobalKey<NavigatorState>());

  @override
  void initState() {
    super.initState();
    pushInTab = (page) => _navs[tab].currentState?.push(MaterialPageRoute<void>(builder: (_) => page));
    selectTab = (i) {
      if (i != tab && mounted) setState(() => tab = i);
    };
  }

  Widget _tabRoot(int i) => switch (i) { 0 => const HomePage(), 1 => const SearchPage(), _ => const LibraryPage() };

  void _select(int i) {
    if (i == tab) {
      _navs[i].currentState?.popUntil((r) => r.isFirst);
    } else {
      setState(() => tab = i);
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = pal;
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) _navs[tab].currentState?.maybePop();
      },
      child: Scaffold(
        backgroundColor: p.bg,
        body: IndexedStack(index: tab, children: [
          for (var i = 0; i < 3; i++)
            Navigator(key: _navs[i], onGenerateRoute: (_) => MaterialPageRoute<void>(builder: (_) => _tabRoot(i))),
        ]),
        extendBody: true,
        bottomNavigationBar: Container(
          // la page s'efface sous la barre : rien ne dépasse autour
          decoration: BoxDecoration(gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
              colors: [p.bg.withValues(alpha: 0), p.bg.withValues(alpha: 0.9), p.bg], stops: const [0, 0.55, 1])),
          padding: EdgeInsets.fromLTRB(10, 14, 10, math.max(10, MediaQuery.paddingOf(context).bottom - 14)),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            const ImportBar(),
            // une seule plaque de verre : le son en cours, puis les onglets
            DecoratedBox(
              decoration: BoxDecoration(borderRadius: BorderRadius.circular(26), boxShadow: [
                BoxShadow(color: Colors.black.withValues(alpha: p.dark ? 0.35 : 0.14), blurRadius: 24, offset: const Offset(0, 8)),
              ]),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(26),
                child: BackdropFilter(
                  filter: ui.ImageFilter.blur(sigmaX: 24, sigmaY: 24),
                  child: ColoredBox(
                    color: p.panel.withValues(alpha: 0.80),
                    child: Column(mainAxisSize: MainAxisSize.min, children: [
                      const MiniPlayer(),
                      SizedBox(
                        height: 56,
                        child: Row(children: [
                          _TabButton(Icons.home_rounded, tr('Accueil'), tab == 0, () => _select(0)),
                          _TabButton(Icons.search_rounded, tr('Rechercher'), tab == 1, () => _select(1)),
                          _TabButton(Icons.library_music_rounded, tr('Bibliothèque'), tab == 2, () => _select(2)),
                        ]),
                      ),
                    ]),
                  ),
                ),
              ),
            ),
          ]),
        ),
      ),
    );
  }
}

class _TabButton extends StatelessWidget {
  final IconData icon;
  final String label;
  final bool on;
  final VoidCallback onTap;
  const _TabButton(this.icon, this.label, this.on, this.onTap);

  @override
  Widget build(BuildContext context) => Expanded(
    child: InkResponse(
      onTap: onTap,
      radius: 40,
      child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
        AnimatedScale(scale: on ? 1.08 : 1, duration: const Duration(milliseconds: 220), curve: Curves.easeOutBack,
            child: Icon(icon, size: 25, color: on ? pal.accent : pal.subtext)),
        const SizedBox(height: 2),
        Text(label, maxLines: 1, overflow: TextOverflow.ellipsis,
            style: TextStyle(fontSize: 10.5, fontWeight: FontWeight.w500, color: on ? pal.accent : pal.subtext)),
      ]),
    ),
  );
}

/// Mini-lecteur aux couleurs de la pochette. Toucher ou glisser vers le haut = plein écran, glisser de côté = changer.
class MiniPlayer extends StatelessWidget {
  const MiniPlayer({super.key});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: Listenable.merge([player, library]),
    builder: (context, _) {
      final t = player.current;
      if (t == null) return const SizedBox.shrink();
      final p = pal;
      return GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: () => openNowPlaying(context),
        onVerticalDragEnd: (d) {
          if ((d.primaryVelocity ?? 0) < -200) openNowPlaying(context);
        },
        onHorizontalDragEnd: (d) {
          final v = d.primaryVelocity ?? 0;
          if (v < -250) player.next();
          if (v > 250) player.prev();
        },
        child: CoverMesh(t.cover, live: true, strength: 0.9, child: Column(mainAxisSize: MainAxisSize.min, children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(10, 9, 6, 7),
            child: Row(children: [
              Hero(tag: 'now-cover', child: trackCover(t, 42, radius: 10)),
              const SizedBox(width: 11),
              Expanded(child: AnimatedSwitcher(
                duration: const Duration(milliseconds: 260),
                layoutBuilder: (cur, old) => Stack(alignment: Alignment.centerLeft, children: [...old, ?cur]),
                child: Column(key: ValueKey(t.id), crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(t.title, maxLines: 1, overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700, color: p.text)),
                  Text(player.error ?? t.artist, maxLines: 1, overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 12.5, height: 1.25, color: p.text.withValues(alpha: 0.72))),
                ]),
              )),
              RoundIcon(t.liked ? Icons.favorite_rounded : Icons.favorite_border_rounded,
                  color: t.liked ? p.accent : p.text, size: 22, onTap: () => library.toggleLike(t.id)),
              RoundIcon(player.playing ? Icons.pause_rounded : Icons.play_arrow_rounded, size: 30, onTap: player.toggle),
              RoundIcon(Icons.skip_next_rounded, size: 28, onTap: player.next),
            ]),
          ),
          ValueListenableBuilder<double>(
            valueListenable: player.position,
            builder: (_, pos, _) => LinearProgressIndicator(
              value: player.duration > 0 ? (pos / player.duration).clamp(0, 1) : 0,
              minHeight: 2, backgroundColor: p.text.withValues(alpha: 0.12), color: p.text.withValues(alpha: 0.85)),
          ),
        ])),
      );
    },
  );
}

/// Téléchargements en cours (au-dessus des onglets).
class ImportBar extends StatelessWidget {
  const ImportBar({super.key});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: importer,
    builder: (context, _) {
      if (!importer.busy) return const SizedBox.shrink();
      final p = pal;
      return Container(
        margin: const EdgeInsets.fromLTRB(4, 0, 4, 8),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(color: p.card, borderRadius: BorderRadius.circular(16)),
        child: Row(children: [
          SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2, color: p.accent)),
          const SizedBox(width: 10),
          Expanded(child: Text(importer.status, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle(12.5))),
          if (importer.total > 1)
            Text('${importer.done}/${importer.total}', style: subStyle(12.5)),
        ]),
      );
    },
  );
}
