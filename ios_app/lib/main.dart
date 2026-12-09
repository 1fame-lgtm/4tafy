// 4tafy pour iPhone : même lecteur que la version PC (bibliothèque, playlists, recherche en ligne, paroles karaoké,
// égaliseur, mode scène, Studio, Wrapped), mis à jour depuis GitHub.
import 'dart:async';
import 'dart:io';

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
import 'ui/add_menu.dart';
import 'ui/home.dart';
import 'ui/library_page.dart';
import 'ui/now_playing.dart';
import 'ui/search.dart';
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
  if (PcLink.parse(first) != null) {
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
        bottomNavigationBar: Column(mainAxisSize: MainAxisSize.min, children: [
          const MiniPlayer(),
          const ImportBar(),
          DecoratedBox(
            decoration: BoxDecoration(color: p.panel.withValues(alpha: 0.97)),
            child: SafeArea(
              top: false,
              child: SizedBox(
                height: 54,
                child: Row(children: [
                  _TabButton(Icons.home_rounded, tr('Accueil'), tab == 0, () => _select(0)),
                  _TabButton(Icons.search_rounded, tr('Rechercher'), tab == 1, () => _select(1)),
                  _TabButton(Icons.library_music_rounded, tr('Bibliothèque'), tab == 2, () => _select(2)),
                ]),
              ),
            ),
          ),
        ]),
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
        Icon(icon, size: 25, color: on ? pal.accent : pal.subtext),
        const SizedBox(height: 2),
        Text(label, maxLines: 1, overflow: TextOverflow.ellipsis,
            style: TextStyle(fontSize: 10.5, fontWeight: FontWeight.w500, color: on ? pal.accent : pal.subtext)),
      ]),
    ),
  );
}

/// Mini-lecteur : pochette, titre, lecture / suivant, fine barre de progression. Toucher = plein écran.
class MiniPlayer extends StatelessWidget {
  const MiniPlayer({super.key});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: Listenable.merge([player, library]),
    builder: (context, _) {
      final t = player.current;
      if (t == null) return const SizedBox.shrink();
      final p = pal;
      return Padding(
        padding: const EdgeInsets.fromLTRB(8, 0, 8, 6),
        child: Material(
          color: p.card,
          borderRadius: BorderRadius.circular(12),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: () => openNowPlaying(context),
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(8, 7, 4, 6),
                child: Row(children: [
                  trackCover(t, 42, radius: 6),
                  const SizedBox(width: 10),
                  Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(t.title, maxLines: 1, overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w600, color: p.text)),
                    Text(player.error ?? t.artist, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle(12.5)),
                  ])),
                  RoundIcon(t.liked ? Icons.favorite_rounded : Icons.favorite_border_rounded,
                      color: t.liked ? p.accent : p.text, size: 22, onTap: () => library.toggleLike(t.id)),
                  RoundIcon(player.playing ? Icons.pause_rounded : Icons.play_arrow_rounded, size: 30,
                      onTap: player.toggle),
                  RoundIcon(Icons.skip_next_rounded, size: 28, onTap: player.next),
                ]),
              ),
              ValueListenableBuilder<double>(
                valueListenable: player.position,
                builder: (_, pos, _) => LinearProgressIndicator(
                  value: player.duration > 0 ? (pos / player.duration).clamp(0, 1) : 0,
                  minHeight: 2, backgroundColor: p.text.withValues(alpha: 0.1), color: p.accent),
              ),
            ]),
          ),
        ),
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
        margin: const EdgeInsets.fromLTRB(8, 0, 8, 6),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(color: p.card.withValues(alpha: 0.8), borderRadius: BorderRadius.circular(10)),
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
