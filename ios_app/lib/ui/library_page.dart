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
import 'share_playlist.dart';
import 'widgets.dart';

class LibraryPage extends StatelessWidget {
  const LibraryPage({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      bottom: false,
      child: ListenableBuilder(
        listenable: library,
        builder: (context, _) {
          final liked = library.likedTracks().length, all = library.allTracks().length;
          final rows = <Widget>[
            _Row(Container(width: 56, height: 56, decoration: BoxDecoration(color: pal.accent.withValues(alpha: 0.18),
                borderRadius: BorderRadius.circular(6)), child: Icon(Icons.favorite_rounded, color: pal.accent)),
                tr('Titres likés'), plural(liked, '{} titre', '{} titres'),
                () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const LikedPage()))),
            _Row(Container(width: 56, height: 56, decoration: BoxDecoration(color: pal.card, borderRadius: BorderRadius.circular(6)),
                child: Icon(Icons.music_note_rounded, color: pal.text)),
                tr('Tous les titres'), plural(all, '{} titre', '{} titres'),
                () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const AllTracksPage()))),
            _Row(Container(width: 56, height: 56, decoration: BoxDecoration(color: pal.card, borderRadius: BorderRadius.circular(28)),
                child: Icon(Icons.person_rounded, color: pal.text)),
                tr('Artistes'), '',
                () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const ArtistsPage()))),
          ];
          return CustomScrollView(slivers: [
            SliverToBoxAdapter(child: Padding(
              padding: const EdgeInsets.fromLTRB(gap, 12, 6, 8),
              child: Row(children: [
                Expanded(child: Text(tr('Bibliothèque'), maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(28))),
                RoundIcon(Icons.computer_rounded, tooltip: tr('Recevoir des playlists du PC'), onTap: () => openReceive(null)),
                RoundIcon(Icons.file_download_outlined, tooltip: tr('Importer des fichiers'), onTap: () => importFiles()),
                RoundIcon(Icons.add_rounded, tooltip: tr('Nouvelle playlist'), onTap: () => newPlaylist(context)),
              ]),
            )),
            SliverList.list(children: rows),
            SliverToBoxAdapter(child: SectionTitle(tr('Playlists'))),
            if (library.playlists.isEmpty)
              SliverToBoxAdapter(child: EmptyNote(Icons.queue_music_rounded, tr('Aucune playlist pour l\'instant.'),
                  action: PillButton(tr('Créer une playlist'), icon: Icons.add_rounded, onTap: () => newPlaylist(context))))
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
                      child: _Row(playlistCover(p, 56), p.name, plural(p.trackIds.length, '{} titre', '{} titres'),
                          () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => PlaylistPage(p.id)))),
                    ),
                  );
                },
              ),
            const SliverToBoxAdapter(child: SizedBox(height: 24)),
          ]);
        },
      ),
    ),
  );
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
    appBar: AppBar(),
    body: ListenableBuilder(
      listenable: library,
      builder: (context, _) {
        final tracks = library.likedTracks();
        final ids = [for (final t in tracks) t.id];
        return ListView.builder(
          padding: const EdgeInsets.only(bottom: 24),
          itemCount: tracks.length + 1,
          itemBuilder: (context, i) => i == 0
              ? ListHeader(
                  cover: Container(width: 160, height: 160, decoration: BoxDecoration(
                      color: pal.accent.withValues(alpha: 0.18), borderRadius: BorderRadius.circular(10)),
                      child: Icon(Icons.favorite_rounded, color: pal.accent, size: 64)),
                  title: tr('Titres likés'), subtitle: countLine(tracks), ids: ids, playContext: 'liked')
              : TrackTile(tracks[i - 1], ids: ids, index: i - 1, playContext: 'liked'),
        );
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

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(tr('Tous les titres'), style: titleStyle(18)), actions: [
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
        return ListView.builder(
          padding: const EdgeInsets.only(bottom: 24),
          itemCount: tracks.length + 1,
          itemBuilder: (context, i) {
            if (i == 0) {
              return Padding(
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
              );
            }
            return TrackTile(tracks[i - 1], ids: ids, index: i - 1, playContext: 'all');
          },
        );
      },
    ),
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
              padding: const EdgeInsets.only(bottom: 24),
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
        appBar: AppBar(actions: [RoundIcon(Icons.more_horiz_rounded, onTap: () => _menu(context, p))]),
        body: CustomScrollView(slivers: [
          SliverToBoxAdapter(child: ListHeader(
            cover: playlistCover(p, 180, radius: 10),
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
          const SliverToBoxAdapter(child: SizedBox(height: 24)),
        ]),
      );
    },
  );
}
