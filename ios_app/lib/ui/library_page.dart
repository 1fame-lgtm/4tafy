// Bibliothèque : titres likés, tous les titres, artistes, playlists (réordonnables), import de fichiers.
import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../core/library.dart';
import '../core/norm.dart';
import 'add_menu.dart';
import 'artist.dart';
import 'look.dart';
import 'share_playlist.dart';
import 'widgets.dart';

class LibraryPage extends StatelessWidget {
  const LibraryPage({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      bottom: false,
      child: ListenableBuilder(
        listenable: Listenable.merge([library, settings]),
        builder: (context, _) {
          final liked = library.likedTracks().length, all = library.allTracks().length;
          void open(Widget page) => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page));
          final tracks = library.allTracks();
          final grid = settings['playlist_grid'] == true;
          return CustomScrollView(slivers: [
            SliverToBoxAdapter(child: Padding(
              padding: const EdgeInsets.fromLTRB(gap, 12, 6, 10),
              child: Row(children: [
                Expanded(child: FittedBox(fit: BoxFit.scaleDown, alignment: Alignment.centerLeft,
                    child: Text(tr('Bibliothèque'), maxLines: 1, style: titleStyle(32, w: FontWeight.w800)))),
                const SizedBox(width: 10),
                RoundIcon(Icons.computer_rounded, tooltip: tr('Recevoir des playlists du PC'), onTap: () => openReceive(null)),
                RoundIcon(Icons.file_download_outlined, tooltip: tr('Importer des fichiers'), onTap: () => importFiles()),
                RoundIcon(Icons.add_rounded, tooltip: tr('Nouvelle playlist'), onTap: () => newPlaylist(context)),
              ]),
            )),
            // tous les titres : un aperçu du mur de pochettes ; à droite, likés et artistes
            SliverToBoxAdapter(child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: gap),
              child: SizedBox(height: 176, child: Row(children: [
                Expanded(flex: 11, child: _Block(tr('Tous les titres'), plural(all, '{} titre', '{} titres'),
                    back: _MiniWall(tracks.take(9).toList()), onTap: () => open(const AllTracksPage()))),
                const SizedBox(width: 10),
                Expanded(flex: 10, child: Column(children: [
                  Expanded(child: _Block(tr('Titres likés'), plural(liked, '{} titre', '{} titres'),
                      icon: Icons.favorite_rounded, onTap: () => open(const LikedPage()))),
                  const SizedBox(height: 10),
                  Expanded(child: _Block(tr('Artistes'), '', icon: Icons.person_rounded, onTap: () => open(const ArtistsPage()))),
                ])),
              ])),
            )),
            SliverToBoxAdapter(child: Row(children: [
              Expanded(child: SectionTitle(tr('Playlists'))),
              if (library.playlists.isNotEmpty)
                Padding(padding: const EdgeInsets.fromLTRB(0, 18, 8, 0), child: RoundIcon(
                    grid ? Icons.view_list_rounded : Icons.grid_view_rounded, size: 22, color: pal.subtext,
                    tooltip: grid ? tr('Afficher en liste (pour changer l\'ordre)') : tr('Afficher en grille'),
                    onTap: () => settings['playlist_grid'] = !grid)),
            ])),
            if (library.playlists.isEmpty)
              SliverToBoxAdapter(child: EmptyNote(Icons.queue_music_rounded, tr('Aucune playlist pour l\'instant.'),
                  action: PillButton(tr('Créer une playlist'), icon: Icons.add_rounded, onTap: () => newPlaylist(context))))
            else if (grid)
              SliverPadding(
                padding: const EdgeInsets.symmetric(horizontal: gap),
                sliver: SliverLayoutBuilder(builder: (context, c) {
                  final n = c.crossAxisExtent >= 560 ? 3 : 2, w = (c.crossAxisExtent - 14 * (n - 1)) / n;
                  final text = 48 * MediaQuery.textScalerOf(context).scale(1);
                  return SliverGrid.builder(
                    gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: n, crossAxisSpacing: 14,
                        mainAxisSpacing: 12, mainAxisExtent: w + 8 + text),
                    itemCount: library.playlists.length,
                    itemBuilder: (context, i) {
                      final p = library.playlists[i];
                      return CoverCard(cover: playlistCover(p, w, radius: 18), width: w, title: p.name,
                          subtitle: plural(p.trackIds.length, '{} titre', '{} titres'), onTap: () => open(PlaylistPage(p.id)));
                    },
                  );
                }),
              )
            else
              SliverReorderableList(
                itemCount: library.playlists.length,
                onReorderItem: library.movePlaylist,
                itemBuilder: (context, i) {
                  final p = library.playlists[i];
                  return ReorderableDelayedDragStartListener(
                    key: ValueKey(p.id),
                    index: i,
                    child: Material(
                      color: Colors.transparent,
                      child: _Row(playlistCover(p, 56, radius: 12), p.name, plural(p.trackIds.length, '{} titre', '{} titres'),
                          () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => PlaylistPage(p.id)))),
                    ),
                  );
                },
              ),
            SliverToBoxAdapter(child: SizedBox(height: endPad(context))),
          ]);
        },
      ),
    ),
  );
}

/// Grande case de la bibliothèque : une icône ou un mur de pochettes, le nom en bas.
class _Block extends StatelessWidget {
  final String title, subtitle;
  final IconData? icon;
  final Widget? back;
  final VoidCallback onTap;
  const _Block(this.title, this.subtitle, {this.icon, this.back, required this.onTap});

  @override
  Widget build(BuildContext context) => Press(
    onTap: onTap,
    child: ClipRRect(
      borderRadius: BorderRadius.circular(20),
      child: ColoredBox(color: pal.card, child: Stack(fit: StackFit.expand, children: [
        ?back,
        if (back != null)
          DecoratedBox(decoration: BoxDecoration(gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
              colors: [pal.bg.withValues(alpha: 0.05), pal.bg.withValues(alpha: 0.92)], stops: const [0.25, 0.92]))),
        Padding(
          padding: const EdgeInsets.fromLTRB(14, 12, 12, 12),
          child: Row(crossAxisAlignment: back != null ? CrossAxisAlignment.end : CrossAxisAlignment.center, children: [
            if (icon != null) ...[Icon(icon, color: pal.accent, size: 24), const SizedBox(width: 11)],
            Expanded(child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(title, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(back != null ? 18 : 15.5)),
              if (subtitle.isNotEmpty) Text(subtitle, maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: TextStyle(fontSize: 12.5, height: 1.25, color: pal.text.withValues(alpha: 0.7))),
            ])),
          ]),
        ),
      ])),
    ),
  );
}

/// Neuf pochettes en damier, sur toute la case.
class _MiniWall extends StatelessWidget {
  final List<Track> tracks;
  const _MiniWall(this.tracks);

  @override
  Widget build(BuildContext context) => tracks.length < 4 ? const SizedBox.shrink() : LayoutBuilder(builder: (context, c) {
    final n = tracks.length >= 9 ? 3 : 2, s = c.biggest.longestSide / n;
    return ClipRect(child: OverflowBox(
      alignment: Alignment.topCenter, maxWidth: s * n, maxHeight: s * n, minWidth: s * n, minHeight: s * n,
      child: Wrap(children: [for (final t in tracks.take(n * n)) trackCover(t, s, radius: 0)]),
    ));
  });
}

class _Row extends StatelessWidget {
  final Widget leading;
  final String title, subtitle;
  final VoidCallback onTap;
  const _Row(this.leading, this.title, this.subtitle, this.onTap);

  @override
  Widget build(BuildContext context) => InkWell(
    onTap: onTap,
    child: Padding(
      padding: const EdgeInsets.symmetric(horizontal: gap, vertical: 6),
      child: Row(children: [
        leading,
        const SizedBox(width: 12),
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(title, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(16, w: FontWeight.w600)),
          if (subtitle.isNotEmpty) Text(subtitle, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle()),
        ])),
        Icon(Icons.chevron_right_rounded, color: pal.subtext),
      ]),
    ),
  );
}

/// Fichiers audio depuis l'app Fichiers (iCloud Drive, sur l'iPhone…).
Future<void> importFiles({String? playlistId}) async {
  try {
    // sélecteur de l'app Fichiers (le type « audio » ouvrirait la bibliothèque Apple Music, protégée)
    final files = await FilePicker.pickFiles(type: FileType.custom,
        allowedExtensions: ['mp3', 'm4a', 'aac', 'wav', 'flac', 'aif', 'aiff', 'caf']);
    final real = [for (final f in files) if (f.path != null) File(f.path!)];
    if (real.isEmpty) return;
    final n = importer.addFiles(real, playlistId: playlistId);
    toast(plural(n, '{} fichier ajouté', '{} fichiers ajoutés'));
  } catch (e) {
    toast(trf('Import impossible : {}', [e]));
  }
}

// ============================================================================ listes de sons
class LikedPage extends StatelessWidget {
  const LikedPage({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
    body: ListenableBuilder(
      listenable: library,
      builder: (context, _) {
        final tracks = library.likedTracks();
        final ids = [for (final t in tracks) t.id];
        return CustomScrollView(slivers: [
          SliverPersistentHeader(pinned: true, delegate: heroHeader(context,
            title: tr('Titres likés'),
            colorsOf: tracks.isEmpty ? '' : tracks.first.cover,
            cover: (s) => Container(width: s, height: s, decoration: BoxDecoration(
                color: Color.alphaBlend(pal.accent.withValues(alpha: 0.22), pal.card), borderRadius: BorderRadius.circular(16)),
                child: Icon(Icons.favorite_rounded, color: pal.accent, size: s * 0.42)),
          )),
          SliverToBoxAdapter(child: ListIntro(title: tr('Titres likés'), subtitle: countLine(tracks), ids: ids,
              playContext: 'liked')),
          SliverList.builder(itemCount: tracks.length,
              itemBuilder: (context, i) => TrackTile(tracks[i], ids: ids, index: i, playContext: 'liked')),
          SliverToBoxAdapter(child: SizedBox(height: endPad(context))),
        ]);
      },
    ),
  );
}

enum _Sort { added, title, artist, plays }

class AllTracksPage extends StatefulWidget {
  const AllTracksPage({super.key});
  @override
  State<AllTracksPage> createState() => _AllTracksPageState();
}

class _AllTracksPageState extends State<AllTracksPage> {
  _Sort sort = _Sort.added;
  String filter = '';
  bool wall = settings['track_wall'] == true;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(tr('Tous les titres'), style: titleStyle(18)), actions: [
      RoundIcon(wall ? Icons.view_list_rounded : Icons.grid_view_rounded, size: 22,
          tooltip: wall ? tr('Afficher en liste') : tr('Mur de pochettes'),
          onTap: () => setState(() => settings['track_wall'] = wall = !wall)),
      PopupMenuButton<_Sort>(
        icon: Icon(Icons.sort_rounded, color: pal.text),
        color: pal.panel,
        onSelected: (s) => setState(() => sort = s),
        itemBuilder: (_) => [
          for (final (s, label) in [(_Sort.added, 'Ajout récent'), (_Sort.title, 'Titre'), (_Sort.artist, 'Artiste'),
            (_Sort.plays, 'Plus écoutés')])
            PopupMenuItem(value: s, child: Text(tr(label), style: TextStyle(color: s == sort ? pal.accent : pal.text))),
        ],
      ),
    ]),
    body: ListenableBuilder(
      listenable: library,
      builder: (context, _) {
        var tracks = library.allTracks();
        final f = norm(filter);
        if (f.isNotEmpty) tracks = tracks.where((t) => norm('${t.title} ${t.artist} ${t.album}').contains(f)).toList();
        switch (sort) {
          case _Sort.title:
            tracks.sort((a, b) => norm(a.title).compareTo(norm(b.title)));
          case _Sort.artist:
            tracks.sort((a, b) => norm(a.artist).compareTo(norm(b.artist)));
          case _Sort.plays:
            tracks.sort((a, b) => b.plays.compareTo(a.plays));
          case _Sort.added:
            break;
        }
        final ids = [for (final t in tracks) t.id];
        return CustomScrollView(slivers: [
          SliverToBoxAdapter(child: Padding(
            padding: const EdgeInsets.fromLTRB(gap, 4, gap, 8),
            child: Column(children: [
              TextField(
                onChanged: (v) => setState(() => filter = v),
                decoration: InputDecoration(hintText: tr('Filtrer'), prefixIcon: Icon(Icons.search_rounded, color: pal.subtext)),
              ),
              const SizedBox(height: 10),
              Row(children: [
                Expanded(child: Text(countLine(tracks), maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle())),
                PillButton(tr('Aléatoire'), icon: Icons.shuffle_rounded,
                    onTap: ids.isEmpty ? null : () => player.playShuffled(ids, context: 'all')),
              ]),
            ]),
          )),
          if (wall)
            SliverPadding(
              padding: const EdgeInsets.symmetric(horizontal: 8),
              sliver: SliverLayoutBuilder(builder: (context, c) {
                final n = (c.crossAxisExtent / 118).ceil(), w = (c.crossAxisExtent - 6 * (n - 1)) / n;
                return SliverGrid.builder(
                  gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: n, crossAxisSpacing: 6,
                      mainAxisSpacing: 6),
                  itemCount: tracks.length,
                  itemBuilder: (context, i) => WallCover(tracks[i], w, () => player.playIds(ids, i, context: 'all')),
                );
              }),
            )
          else
            SliverList.builder(itemCount: tracks.length,
                itemBuilder: (context, i) => TrackTile(tracks[i], ids: ids, index: i, playContext: 'all')),
          SliverToBoxAdapter(child: SizedBox(height: endPad(context))),
        ]);
      },
    ),
  );
}

/// Une pochette du mur : toucher la lance, appui long ouvre le menu. Le son en cours a son titre dessus.
class WallCover extends StatelessWidget {
  final Track t;
  final double size;
  final VoidCallback onTap;
  const WallCover(this.t, this.size, this.onTap, {super.key});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: player,
    builder: (context, _) {
      final on = player.currentId == t.id;
      return Press(
        label: '${t.title}, ${t.artist}',
        onTap: on ? player.toggle : onTap,
        onLong: () => showTrackMenu(context, t),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(12),
          child: Stack(children: [
            trackCover(t, size, radius: 0),
            if (on)
              Positioned.fill(child: DecoratedBox(
                decoration: const BoxDecoration(gradient: LinearGradient(begin: Alignment.topCenter,
                    end: Alignment.bottomCenter, colors: [Color(0x33000000), Color(0xD9000000)])),
                child: Padding(padding: const EdgeInsets.all(8), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  const Spacer(),
                  Icon(player.playing ? Icons.graphic_eq_rounded : Icons.play_arrow_rounded, color: Colors.white, size: 20),
                  Text(t.title, maxLines: 1, overflow: TextOverflow.ellipsis,
                      style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w700)),
                ])),
              )),
          ]),
        ),
      );
    },
  );
}

/// Artistes de la bibliothèque (le plus présent en premier).
class ArtistsPage extends StatelessWidget {
  const ArtistsPage({super.key});

  @override
  Widget build(BuildContext context) {
    final count = <String, int>{}, shown = <String, String>{};
    for (final t in library.allTracks()) {
      for (final a in artistNames(t.artist)) {
        final k = norm(a);
        if (k.isEmpty) continue;
        count[k] = (count[k] ?? 0) + 1;
        shown.putIfAbsent(k, () => a);
      }
    }
    final keys = count.keys.toList()..sort((a, b) => count[b]!.compareTo(count[a]!));
    return Scaffold(
      appBar: AppBar(title: Text(tr('Artistes'), style: titleStyle(18))),
      body: keys.isEmpty
          ? EmptyNote(Icons.person_rounded, tr('Aucun artiste pour l\'instant.'))
          : ListView.builder(
              padding: EdgeInsets.only(bottom: endPad(context)),
              itemCount: keys.length,
              itemBuilder: (context, i) => _Row(ArtistAvatar(shown[keys[i]]!, size: 56), shown[keys[i]]!,
                  plural(count[keys[i]]!, '{} titre', '{} titres'),
                  () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => ArtistPage(shown[keys[i]]!)))),
            ),
    );
  }
}

// ============================================================================ playlist
class PlaylistPage extends StatelessWidget {
  final String id;
  const PlaylistPage(this.id, {super.key});

  void _menu(BuildContext context, Playlist p) => showActions(context,
    header: sheetHeader(playlistCover(p, 52), p.name, plural(p.trackIds.length, '{} titre', '{} titres')),
    actions: [
      SheetAction(Icons.edit_rounded, tr('Renommer'), () async {
        final name = await askText(context, tr('Renommer'), initial: p.name);
        if (name != null && name.trim().isNotEmpty) library.updatePlaylist(p.id, {'name': name.trim()});
      }),
      SheetAction(Icons.notes_rounded, tr('Modifier la description'), () async {
        final d = await askText(context, tr('Description'), initial: p.description, lines: 3);
        if (d != null) library.updatePlaylist(p.id, {'description': d.trim()});
      }),
      SheetAction(Icons.add_link_rounded, tr('Ajouter un lien dans cette playlist'), () async {
        final url = await askText(context, tr('Lien YouTube, Spotify ou Deezer'), hint: 'https://…');
        if (url == null || url.trim().isEmpty) return;
        try {
          toast(await importer.addLink(url, playlistId: p.id, newPlaylist: false));
        } catch (e) {
          toast(e.toString().replaceFirst('Exception: ', ''));
        }
      }),
      SheetAction(Icons.file_download_outlined, tr('Importer des fichiers ici'), () => importFiles(playlistId: p.id)),
      SheetAction(Icons.queue_music_rounded, tr('Ajouter à la file d\'attente'), () => player.enqueue(p.trackIds)),
      if (p.trackIds.isNotEmpty) SheetAction(Icons.ios_share_rounded, tr('Partager'), () => sharePlaylist(context, p)),
      if (sharedLinkOf(p) != null)
        SheetAction(Icons.link_off_rounded, tr('Supprimer le lien de partage'), () => deleteSharedLink(p)),
      SheetAction(Icons.delete_outline_rounded, tr('Supprimer la playlist'), () {
        final saved = Map<String, dynamic>.from(p.data)..['tracks'] = List<String>.from(p.trackIds);
        final at = library.playlists.indexOf(p);
        library.deletePlaylist(p.id);
        Navigator.of(context).maybePop();
        toast(tr('Playlist supprimée'), action: tr('Annuler'), onAction: () {
          library.playlists.insert(at.clamp(0, library.playlists.length), Playlist(saved));
          library.save();
        });
      }, danger: true),
    ],
  );

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: library,
    builder: (context, _) {
      final p = library.playlist(id);
      if (p == null) return Scaffold(appBar: AppBar());
      final tracks = library.playlistTracks(id);
      final ids = [for (final t in tracks) t.id];
      return Scaffold(
        body: CustomScrollView(slivers: [
          SliverPersistentHeader(pinned: true, delegate: heroHeader(context,
            title: p.name,
            colorsOf: p.cover.isNotEmpty ? p.cover : (tracks.isEmpty ? '' : tracks.first.cover),
            cover: (s) => playlistCover(p, s, radius: 16),
            actions: [SizedBox(width: 44, child: RoundIcon(Icons.more_horiz_rounded, onTap: () => _menu(context, p)))],
          )),
          SliverToBoxAdapter(child: ListIntro(
            title: p.name,
            subtitle: [if (p.description.isNotEmpty) p.description, countLine(tracks)].join('\n'),
            ids: ids,
            playContext: p.id,
          )),
          if (tracks.isEmpty)
            SliverToBoxAdapter(child: EmptyNote(Icons.music_note_rounded,
                tr('Playlist vide : ajoute des sons depuis la recherche ou le menu d\'un son.')))
          else
            SliverReorderableList(
              itemCount: tracks.length,
              onReorderItem: (a, b) => library.moveInPlaylist(id, a, b),
              itemBuilder: (context, i) => Material(
                key: ValueKey('${tracks[i].id}-$i'),
                color: Colors.transparent,
                child: TrackTile(tracks[i], ids: ids, index: i, playlistId: id,
                    trailing: ReorderableDragStartListener(index: i,
                        child: Padding(padding: const EdgeInsets.symmetric(horizontal: 6),
                            child: Icon(Icons.drag_handle_rounded, color: pal.subtext)))),
              ),
            ),
          SliverToBoxAdapter(child: SizedBox(height: endPad(context))),
        ]),
      );
    },
  );
}
