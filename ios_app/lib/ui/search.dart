// Recherche : ta bibliothèque, les paroles, le catalogue (Deezer) ou YouTube, les playlists, et les liens collés.
import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../core/norm.dart';
import '../services/deezer.dart';
import '../services/importer.dart';
import '../services/youtube.dart';
import 'artist.dart';
import 'widgets.dart';

class SearchPage extends StatefulWidget {
  const SearchPage({super.key});
  @override
  State<SearchPage> createState() => _SearchPageState();
}

class _SearchPageState extends State<SearchPage> {
  final _c = TextEditingController();
  Timer? _debounce;
  String q = '';
  bool youtube = false;
  bool loading = false;
  String? error;
  List<OnlineItem> online = [];
  List<OnlinePlaylist> lists = [];
  int _seq = 0;

  bool get isLink => RegExp(r'^(https?|fourtafy)://|(youtu\.be|youtube\.com|spotify\.com|deezer\.com|deezer\.page)', caseSensitive: false)
      .hasMatch(q.trim());

  void _changed(String v) {
    setState(() => q = v);
    _debounce?.cancel();
    if (isLink || v.trim().length < 2) {
      setState(() {
        online = [];
        lists = [];
        error = null;
      });
      return;
    }
    _debounce = Timer(const Duration(milliseconds: 450), _search);
  }

  Future<void> _search() async {
    final text = q.trim();
    if (text.length < 2 || isLink) return;
    final seq = ++_seq;
    setState(() {
      loading = true;
      error = null;
    });
    try {
      List<OnlineItem> items;
      var pls = <OnlinePlaylist>[];
      if (youtube) {
        items = [
          for (final c in await searchVideos(text, n: 20))
            () {
              final (title, artist) = splitVideoTitle(c.title, c.channel);
              return OnlineItem(key: 'Youtube:${c.id}', title: title, artist: artist, kind: 'youtube',
                  duration: c.duration ?? 0, thumb: videoThumb(c.id), url: c.url);
            }(),
        ];
      } else {
        final r = await Future.wait([searchTracks(text), searchPlaylists(text).catchError((_) => <OnlinePlaylist>[])]);
        items = r[0] as List<OnlineItem>;
        pls = r[1] as List<OnlinePlaylist>;
      }
      if (seq != _seq) return;
      setState(() {
        online = items;
        lists = pls;
        loading = false;
      });
    } catch (e) {
      if (seq != _seq) return;
      setState(() {
        loading = false;
        error = tr('Pas de connexion, ou le service ne répond pas.');
      });
    }
  }

  Future<void> _addLink() async {
    final url = q.trim();
    try {
      toast(await importer.addLink(url));
      _c.clear();
      setState(() => q = '');
    } catch (e) {
      toast(e.toString().replaceFirst('Exception: ', ''), duration: const Duration(seconds: 6));
    }
  }

  Future<void> _paste() async {
    final d = await Clipboard.getData(Clipboard.kTextPlain);
    final text = d?.text?.trim() ?? '';
    if (text.isEmpty) {
      toast(tr('Le presse-papiers est vide'));
      return;
    }
    _c.text = text;
    _changed(text);
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      bottom: false,
      child: Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(gap, 12, gap, 4),
          child: Align(alignment: Alignment.centerLeft, child: Text(tr('Rechercher'), style: titleStyle(28))),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(gap, 8, gap, 6),
          child: TextField(
            controller: _c,
            onChanged: _changed,
            onSubmitted: (_) => isLink ? _addLink() : _search(),
            textInputAction: TextInputAction.search,
            decoration: InputDecoration(
              hintText: tr('Titre, artiste, paroles ou lien'),
              prefixIcon: Icon(Icons.search_rounded, color: pal.subtext),
              suffixIcon: q.isEmpty
                  ? IconButton(icon: Icon(Icons.content_paste_rounded, color: pal.subtext), tooltip: tr('Coller un lien'),
                      onPressed: _paste)
                  : IconButton(icon: Icon(Icons.close_rounded, color: pal.subtext), onPressed: () {
                      _c.clear();
                      _changed('');
                    }),
            ),
          ),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(gap, 2, gap, 4),
          child: Row(children: [
            _Seg(tr('Catalogue'), !youtube, () {
              setState(() => youtube = false);
              _search();
            }),
            const SizedBox(width: 8),
            _Seg('YouTube', youtube, () {
              setState(() => youtube = true);
              _search();
            }),
          ]),
        ),
        Expanded(child: _results()),
      ]),
    ),
  );

  Widget _results() {
    final text = q.trim();
    if (text.isEmpty) {
      return ListView(children: [
        EmptyNote(Icons.add_link_rounded,
            tr('Cherche un son pour l\'ajouter, ou colle un lien : vidéo ou playlist YouTube, playlist ou album Spotify, Deezer.'),
            action: PillButton(tr('Coller un lien'), icon: Icons.content_paste_rounded, onTap: _paste)),
      ]);
    }
    if (isLink) {
      return ListView(padding: const EdgeInsets.all(gap), children: [
        Material(
          color: pal.card,
          borderRadius: BorderRadius.circular(12),
          child: InkWell(
            borderRadius: BorderRadius.circular(12),
            onTap: _addLink,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(children: [
                Icon(Icons.add_link_rounded, color: pal.accent),
                const SizedBox(width: 12),
                Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(tr('Ajouter ce lien'), style: titleStyle(16, w: FontWeight.w600)),
                  Text(text, maxLines: 2, overflow: TextOverflow.ellipsis, style: subStyle()),
                ])),
              ]),
            ),
          ),
        ),
      ]);
    }
    return ListenableBuilder(
      listenable: library,
      builder: (context, _) {
        final f = norm(text);
        final mine = library.allTracks().where((t) => norm('${t.title} ${t.artist}').contains(f)).take(5).toList();
        final inLyrics = f.length >= 4 ? lyricsIndex.find(text) : <String, String>{};
        final lyricTracks = [for (final id in inLyrics.keys) if (library.get(id) != null && !mine.any((m) => m.id == id)) library.get(id)!]
            .take(5).toList();
        final artists = <String>[];
        for (final it in online) {
          if (norm(it.artist).contains(f) || f.contains(norm(it.artist))) {
            if (!artists.any((a) => norm(a) == norm(it.artist)) && it.artist.isNotEmpty) artists.add(it.artist);
          }
        }
        final mineIds = [for (final t in mine) t.id];
        return ListView(padding: const EdgeInsets.only(bottom: 24), children: [
          if (mine.isNotEmpty) ...[
            SectionTitle(tr('Dans ta bibliothèque')),
            for (var i = 0; i < mine.length; i++) TrackTile(mine[i], ids: mineIds, index: i),
          ],
          if (lyricTracks.isNotEmpty) ...[
            SectionTitle(tr('Dans les paroles')),
            for (final t in lyricTracks)
              TrackTile(t, ids: [t.id], index: 0, subtitle: '« ${inLyrics[t.id]} »'),
          ],
          if (!youtube && artists.isNotEmpty) ...[
            SectionTitle(tr('Artistes')),
            for (final a in artists.take(3))
              ListTile(
                contentPadding: const EdgeInsets.symmetric(horizontal: gap),
                leading: ArtistAvatar(a, size: 48),
                title: Text(a, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(15.5, w: FontWeight.w600)),
                subtitle: Text(tr('Artiste'), style: subStyle()),
                trailing: Icon(Icons.chevron_right_rounded, color: pal.subtext),
                onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => ArtistPage(a))),
              ),
          ],
          if (loading && online.isEmpty)
            Padding(padding: const EdgeInsets.all(32),
                child: Center(child: CircularProgressIndicator(strokeWidth: 2, color: pal.accent))),
          if (error != null) EmptyNote(Icons.wifi_off_rounded, error!),
          if (online.isNotEmpty) ...[
            SectionTitle(youtube ? tr('Vidéos') : tr('Titres')),
            for (final it in online) OnlineTile(it),
          ],
          if (!youtube && lists.isNotEmpty) ...[
            SectionTitle(tr('Playlists')),
            for (final p in lists)
              ListTile(
                contentPadding: const EdgeInsets.symmetric(horizontal: gap),
                leading: Cover(url: p.thumb, size: 48, icon: Icons.queue_music_rounded),
                title: Text(p.title, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(15.5, w: FontWeight.w500)),
                subtitle: Text([p.creator, plural(p.count, '{} titre', '{} titres')].where((s) => s.isNotEmpty).join(' · '),
                    maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle()),
                trailing: Icon(Icons.chevron_right_rounded, color: pal.subtext),
                onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => OnlinePlaylistPage(p))),
              ),
          ],
        ]);
      },
    );
  }
}

class _Seg extends StatelessWidget {
  final String label;
  final bool on;
  final VoidCallback onTap;
  const _Seg(this.label, this.on, this.onTap);

  @override
  Widget build(BuildContext context) => Material(
    color: on ? pal.accent : pal.text.withValues(alpha: 0.08),
    borderRadius: BorderRadius.circular(16),
    child: InkWell(
      borderRadius: BorderRadius.circular(16),
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
        child: Text(label, style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600, color: on ? pal.onAccent : pal.text)),
      ),
    ),
  );
}

/// Playlist trouvée en ligne : aperçu des sons, « Tout ajouter » crée la même playlist dans 4tafy.
class OnlinePlaylistPage extends StatefulWidget {
  final OnlinePlaylist p;
  const OnlinePlaylistPage(this.p, {super.key});
  @override
  State<OnlinePlaylistPage> createState() => _OnlinePlaylistPageState();
}

class _OnlinePlaylistPageState extends State<OnlinePlaylistPage> {
  late final Future<List<OnlineItem>> tracks = playlistTracks(widget.p.id);
  bool added = false;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(),
    body: FutureBuilder<List<OnlineItem>>(
      future: tracks,
      builder: (context, s) {
        final items = s.data ?? const <OnlineItem>[];
        return ListView(padding: const EdgeInsets.only(bottom: 24), children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(gap, 8, gap, 8),
            child: Column(children: [
              Cover(url: widget.p.thumb, size: 180, radius: 10, icon: Icons.queue_music_rounded),
              const SizedBox(height: 14),
              Text(widget.p.title, textAlign: TextAlign.center, maxLines: 2, overflow: TextOverflow.ellipsis, style: titleStyle(22)),
              const SizedBox(height: 4),
              Text([widget.p.creator, plural(widget.p.count, '{} titre', '{} titres')].where((x) => x.isNotEmpty).join(' · '),
                  style: subStyle(13.5)),
              const SizedBox(height: 14),
              PillButton(added ? tr('Ajout en cours') : tr('Tout ajouter'), icon: added ? Icons.check_rounded : Icons.add_rounded,
                  filled: !added, onTap: added ? null : () async {
                    setState(() => added = true);
                    try {
                      final n = await importer.addDeezerPlaylist(widget.p);
                      toast(plural(n, '{} son en cours d\'ajout', '{} sons en cours d\'ajout'));
                    } catch (_) {
                      setState(() => added = false);
                      toast(tr('Pas de connexion'));
                    }
                  }),
            ]),
          ),
          if (s.connectionState == ConnectionState.waiting)
            Padding(padding: const EdgeInsets.all(32),
                child: Center(child: CircularProgressIndicator(strokeWidth: 2, color: pal.accent))),
          if (s.hasError) EmptyNote(Icons.wifi_off_rounded, tr('Pas de connexion')),
          for (final it in items) OnlineTile(it),
        ]);
      },
    ),
  );
}
