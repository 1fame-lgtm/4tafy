// Page Artiste : photo, bouton Suivre, ses sons dans la bibliothèque, ses titres populaires, ses sorties récentes.
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../core/norm.dart';
import '../services/deezer.dart';
import 'look.dart';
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
              final name = a?.name ?? widget.name;
              final loved = List.of(mine)..sort((x, y) => y.plays.compareTo(x.plays));
              final plays = mine.fold<int>(0, (n, t) => n + t.plays);
              final info = [if (a != null && a.fans > 0) trf('{} fans', [_compact(a.fans)]),
                if (plays > 0) plural(plays, '{} écoute', '{} écoutes')].join(' · ');
              final pic = a?.picture ?? '', first = loved.isEmpty ? '' : loved.first.cover;
              return CustomScrollView(slivers: [
                SliverPersistentHeader(pinned: true, delegate: heroHeader(context, title: name, height: 330,
                  photo: pic.isEmpty ? _NoPhoto(first) : Image.network(pic, fit: BoxFit.cover,
                      alignment: const Alignment(0, -0.4), errorBuilder: (_, _, _) => _NoPhoto(first)),
                )),
                SliverList.list(children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(gap, 4, gap, 4),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    if (info.isNotEmpty) Padding(padding: const EdgeInsets.only(bottom: 14),
                        child: Text(info, maxLines: 2, overflow: TextOverflow.ellipsis, style: subStyle(14))),
                    Row(children: [
                      if (ids.isNotEmpty) ...[
                        Expanded(child: BigButton(tr('Aléatoire'), Icons.shuffle_rounded, filled: true,
                            onTap: () => player.playShuffled(ids))),
                        const SizedBox(width: 10),
                      ],
                      Expanded(child: BigButton(on ? tr('Suivi') : tr('Suivre'),
                          on ? Icons.check_rounded : Icons.person_add_alt_rounded, filled: ids.isEmpty && !on, onTap: () {
                            final now = follow.toggle(name);
                            toast(now ? trf('Tu suis {} : ses nouvelles sorties seront signalées', [name])
                                : trf('Tu ne suis plus {}', [name]));
                          })),
                    ]),
                  ]),
                ),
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
                SizedBox(height: endPad(context)),
                ]),
              ]);
            },
          );
        },
      ),
    );
  }
}

/// Sans photo en ligne : les couleurs de sa pochette la plus écoutée, et cette pochette.
class _NoPhoto extends StatelessWidget {
  final String cover;
  const _NoPhoto(this.cover);

  @override
  Widget build(BuildContext context) => CoverMesh(cover, child: Align(
    alignment: const Alignment(0, -0.12),
    child: Cover(path: cover, size: 150, radius: 20, icon: Icons.person_rounded),
  ));
}

String _compact(int n) => n >= 1000000
    ? '${(n / 1e6).toStringAsFixed(n >= 1e7 ? 0 : 1)} M'
    : n >= 1000 ? '${(n / 1000).round()} k' : '$n';
