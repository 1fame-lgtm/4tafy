// Page Artiste : photo, bouton Suivre, ses sons dans la bibliothèque, ses titres populaires, ses sorties récentes.
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../core/norm.dart';
import '../services/deezer.dart';
import 'widgets.dart';

final _pictures = <String, Future<ArtistInfo?>>{};

/// Infos Deezer d'un artiste (gardées pendant la session).
Future<ArtistInfo?> artistInfo(String name) => _pictures.putIfAbsent(norm(name), () => artistTop(name).catchError((_) {
  _pictures.remove(norm(name));
  return null;
}));

class ArtistAvatar extends StatelessWidget {
  final String name;
  final double size;
  const ArtistAvatar(this.name, {super.key, this.size = 56});

  @override
  Widget build(BuildContext context) => FutureBuilder<ArtistInfo?>(
    future: artistInfo(name),
    builder: (context, s) => Cover(url: s.data?.picture ?? '', size: size, round: true, icon: Icons.person_rounded),
  );
}

/// Bulle ronde « photo + nom » (accueil).
class ArtistBubble extends StatelessWidget {
  final String name;
  const ArtistBubble(this.name, {super.key});

  @override
  Widget build(BuildContext context) => SizedBox(
    width: 108,
    child: GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => ArtistPage(name))),
      child: Column(children: [
        ArtistAvatar(name, size: 104),
        const SizedBox(height: 8),
        Text(name, maxLines: 1, overflow: TextOverflow.ellipsis, textAlign: TextAlign.center,
            style: titleStyle(13.5, w: FontWeight.w600)),
      ]),
    ),
  );
}

class ArtistPage extends StatefulWidget {
  final String name;
  const ArtistPage(this.name, {super.key});
  @override
  State<ArtistPage> createState() => _ArtistPageState();
}

class _ArtistPageState extends State<ArtistPage> {
  late final Future<ArtistInfo?> info = artistInfo(widget.name);
  late final Future<List<OnlineItem>> recent = recentReleases(widget.name, days: 365).catchError((_) => <OnlineItem>[]);

  @override
  Widget build(BuildContext context) {
    final k = norm(widget.name);
    return Scaffold(
      appBar: AppBar(),
      body: ListenableBuilder(
        listenable: Listenable.merge([library, settings]),
        builder: (context, _) {
          final mine = library.allTracks().where((t) => artistNames(t.artist).any((a) => norm(a) == k)).toList();
          final ids = [for (final t in mine) t.id];
          final on = follow.isFollowed(widget.name);
          return FutureBuilder<ArtistInfo?>(
            future: info,
            builder: (context, s) {
              final a = s.data;
              return ListView(padding: const EdgeInsets.only(bottom: 24), children: [
                Column(children: [
                  Cover(url: a?.picture ?? '', size: 170, round: true, icon: Icons.person_rounded),
                  const SizedBox(height: 14),
                  Padding(padding: const EdgeInsets.symmetric(horizontal: gap),
                      child: Text(a?.name ?? widget.name, textAlign: TextAlign.center, maxLines: 2,
                          overflow: TextOverflow.ellipsis, style: titleStyle(26))),
                  if (a != null && a.fans > 0) ...[
                    const SizedBox(height: 4),
                    Text(trf('{} fans', [_compact(a.fans)]), style: subStyle(13.5)),
                  ],
                  const SizedBox(height: 14),
                  Wrap(spacing: 10, runSpacing: 10, alignment: WrapAlignment.center, children: [
                    PillButton(on ? tr('Suivi') : tr('Suivre'), icon: on ? Icons.check_rounded : Icons.person_add_alt_rounded,
                        filled: !on, onTap: () {
                          final now = follow.toggle(a?.name ?? widget.name);
                          toast(now ? trf('Tu suis {} : ses nouvelles sorties seront signalées', [a?.name ?? widget.name])
                              : trf('Tu ne suis plus {}', [a?.name ?? widget.name]));
                        }),
                    if (ids.isNotEmpty)
                      PillButton(tr('Aléatoire'), icon: Icons.shuffle_rounded, onTap: () => player.playShuffled(ids)),
                  ]),
                ]),
                if (mine.isNotEmpty) ...[
                  SectionTitle(tr('Dans ta bibliothèque')),
                  for (var i = 0; i < mine.length; i++) TrackTile(mine[i], ids: ids, index: i),
                ],
                if (s.connectionState == ConnectionState.waiting)
                  Padding(padding: const EdgeInsets.all(32),
                      child: Center(child: CircularProgressIndicator(strokeWidth: 2, color: pal.accent))),
                if (a != null && a.top.isNotEmpty) ...[
                  SectionTitle(tr('Populaires')),
                  for (final it in a.top.take(10)) OnlineTile(it),
                ],
                FutureBuilder<List<OnlineItem>>(
                  future: recent,
                  builder: (context, r) {
                    final items = r.data ?? const <OnlineItem>[];
                    if (items.isEmpty) return const SizedBox.shrink();
                    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      SectionTitle(tr('Sorties récentes')),
                      for (final it in items.take(12))
                        OnlineTile(OnlineItem(key: it.key, title: it.title, artist: it.artist, album: it.album,
                            cover: it.cover, thumb: it.thumb, duration: it.duration, note: when(it.released))),
                    ]);
                  },
                ),
                if (s.connectionState == ConnectionState.done && a == null && mine.isEmpty)
                  EmptyNote(Icons.wifi_off_rounded, tr('Artiste introuvable en ligne.')),
              ]);
            },
          );
        },
      ),
    );
  }
}

String _compact(int n) => n >= 1000000
    ? '${(n / 1e6).toStringAsFixed(n >= 1e7 ? 0 : 1)} M'
    : n >= 1000 ? '${(n / 1000).round()} k' : '$n';
