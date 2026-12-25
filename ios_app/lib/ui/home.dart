// Accueil : raccourcis, nouveautés des artistes, ajoutés récemment, les plus écoutés, artistes suivis, Wrapped.
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../core/library.dart';
import '../services/deezer.dart';
import '../services/extras.dart';
import 'add_menu.dart';
import 'artist.dart';
import 'library_page.dart';
import 'look.dart';
import 'now_playing.dart';
import 'settings_page.dart';
import 'widgets.dart';
import 'wrapped.dart';

class HomePage extends StatelessWidget {
  const HomePage({super.key});

  String _hello() {
    final h = DateTime.now().hour;
    return h < 5 ? tr('Bonne nuit') : h < 18 ? tr('Bonjour') : tr('Bonsoir');
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      bottom: false,
      child: ListenableBuilder(
        listenable: Listenable.merge([library, settings, releases, update]),
        builder: (context, _) {
          final all = library.allTracks();
          final recent = all.take(12).toList();
          final top = (List.of(all)..sort((a, b) => b.plays.compareTo(a.plays))).where((t) => t.plays > 0).take(12).toList();
          final followed = follow.names;
          return ListView(padding: EdgeInsets.only(bottom: endPad(context)), children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(gap, 12, 6, 4),
              child: Row(children: [
                Expanded(child: Text(_hello(), maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(32, w: FontWeight.w800))),
                RoundIcon(Icons.auto_graph_rounded, tooltip: tr('Wrapped'),
                    onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const WrappedPage()))),
                RoundIcon(Icons.settings_rounded, tooltip: tr('Réglages'),
                    onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const SettingsPage()))),
              ]),
            ),
            if (update.value != null) _UpdateBanner(update.value!),
            if (all.isEmpty)
              EmptyNote(Icons.library_music_rounded,
                  tr('Ta bibliothèque est vide. Cherche un son, colle un lien YouTube, Spotify ou Deezer, ou importe tes fichiers.'),
                  action: PillButton(tr('Recevoir mes playlists du PC'), icon: Icons.computer_rounded,
                      onTap: () => openReceive(null)))
            else ...[
              const _NowCard(),
              _Shortcuts(),
            ],
            if (releases.value.isNotEmpty) ...[
              SectionTitle(tr('Nouveautés de tes artistes')),
              Shelf(count: releases.value.length, builder: (_, i) => _ReleaseCard(releases.value[i])),
            ],
            if (recent.isNotEmpty) ...[
              SectionTitle(tr('Ajoutés récemment'), action: tr('Tout voir'), onAction: () => Navigator.of(context).push(
                  MaterialPageRoute<void>(builder: (_) => const AllTracksPage()))),
              Shelf(count: recent.length, builder: (_, i) => _TrackCard(recent, i)),
            ],
            if (top.length >= 3) ...[
              SectionTitle(tr('Tes plus écoutés')),
              _TopSongs(top),
            ],
            if (followed.isNotEmpty) ...[
              SectionTitle(tr('Artistes suivis')),
              Shelf(count: followed.length, height: 150, builder: (_, i) => ArtistBubble(followed[i])),
            ],
          ]);
        },
      ),
    ),
  );
}

/// Le son en cours en grand, aux couleurs de sa pochette, avec la phrase chantée. Sans lecture : « Reprendre ».
class _NowCard extends StatelessWidget {
  const _NowCard();

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: Listenable.merge([player, library]),
    builder: (context, _) {
      final t = player.current;
      if (t == null) return const SizedBox.shrink();
      final p = pal, soft = p.text.withValues(alpha: 0.72);
      return Padding(
        padding: const EdgeInsets.fromLTRB(gap, 8, gap, 4),
        child: Press(
          onTap: () => openNowPlaying(context),
          onLong: () => showTrackMenu(context, t),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(24),
            child: CoverMesh(t.cover, live: true, child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(children: [
                DecoratedBox(
                  decoration: BoxDecoration(borderRadius: BorderRadius.circular(16), boxShadow: [
                    BoxShadow(color: Colors.black.withValues(alpha: 0.32), blurRadius: 20, offset: const Offset(0, 8)),
                  ]),
                  child: trackCover(t, 116, radius: 16),
                ),
                const SizedBox(width: 16),
                Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(player.playing ? tr('EN LECTURE') : tr('EN PAUSE'), maxLines: 1, overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 10.5, letterSpacing: 1.1, fontWeight: FontWeight.w700, color: soft)),
                  const SizedBox(height: 3),
                  Text(t.title, maxLines: 2, overflow: TextOverflow.ellipsis, style: titleStyle(20, w: FontWeight.w800)),
                  const SizedBox(height: 2),
                  Text(t.artist, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 13.5, color: soft)),
                  const SizedBox(height: 10),
                  Row(children: [
                    Press(
                      label: player.playing ? tr('Pause') : tr('Reprendre'),
                      onTap: player.toggle,
                      child: Container(width: 38, height: 38, decoration: BoxDecoration(color: p.text, shape: BoxShape.circle),
                          child: Icon(player.playing ? Icons.pause_rounded : Icons.play_arrow_rounded, color: p.bg, size: 24)),
                    ),
                    const SizedBox(width: 10),
                    Expanded(child: LyricPeek(t, size: 13, lines: 2, align: TextAlign.left)),
                  ]),
                ])),
              ]),
            )),
          ),
        ),
      );
    },
  );
}

/// Les plus écoutés : trois par colonne, numérotés, à faire glisser de côté.
class _TopSongs extends StatelessWidget {
  final List<Track> top;
  const _TopSongs(this.top);

  @override
  Widget build(BuildContext context) {
    final ids = [for (final t in top) t.id];
    final rowH = 50.0 + 14 * MediaQuery.textScalerOf(context).scale(1);
    return LayoutBuilder(builder: (context, c) => SizedBox(
      height: rowH * 3,
      child: ListView.builder(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: gap),
        physics: const BouncingScrollPhysics(),
        itemExtent: c.maxWidth - 2 * gap - 26,
        itemCount: (top.length / 3).ceil(),
        itemBuilder: (context, k) => Column(children: [
          for (var i = k * 3; i < (k * 3 + 3).clamp(0, top.length); i++)
            SizedBox(height: rowH, child: Press(
              onTap: () => player.playIds(ids, i),
              onLong: () => showTrackMenu(context, top[i]),
              child: Row(children: [
                trackCover(top[i], 52, radius: 10),
                SizedBox(width: 34, child: Text('${i + 1}', textAlign: TextAlign.center, maxLines: 1,
                    style: titleStyle(17, w: FontWeight.w800))),
                Expanded(child: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(top[i].title, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(15, w: FontWeight.w600)),
                  Text(top[i].artist, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle()),
                ])),
                const SizedBox(width: 14),
              ]),
            )),
        ]),
      ),
    ));
  }
}

/// Raccourcis : titres likés + playlists récentes, en grille de 2.
class _Shortcuts extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    final items = <(Widget, String, VoidCallback)>[
      (Container(width: 58, height: 58, color: pal.accent.withValues(alpha: 0.18),
          child: Icon(Icons.favorite_rounded, color: pal.accent, size: 24)),
        tr('Titres likés'), () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const LikedPage()))),
      for (final p in library.playlists.take(5))
        (playlistCover(p, 58, radius: 0), p.name,
          () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => PlaylistPage(p.id)))),
    ];
    return Padding(
      padding: const EdgeInsets.fromLTRB(gap, 10, gap, 0),
      child: LayoutBuilder(builder: (context, c) {
        final w = (c.maxWidth - 10) / 2;
        return Wrap(spacing: 10, runSpacing: 10, children: [
          for (final (cover, name, onTap) in items)
            Press(
              onTap: onTap,
              child: ClipRRect(
                borderRadius: BorderRadius.circular(14),
                child: Container(
                  width: w, height: 58, color: pal.card,
                  child: Row(children: [
                    cover,
                    const SizedBox(width: 10),
                    Expanded(child: Text(name, maxLines: 2, overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700, color: pal.text, height: 1.15))),
                    const SizedBox(width: 8),
                  ]),
                ),
              ),
            ),
        ]);
      }),
    );
  }
}

class _TrackCard extends StatelessWidget {
  final List<Track> list;
  final int i;
  const _TrackCard(this.list, this.i);

  @override
  Widget build(BuildContext context) {
    final t = list[i];
    return CoverCard(
      cover: trackCover(t, 152, radius: 14),
      title: t.title,
      subtitle: t.artist,
      onTap: () => player.playIds([for (final x in list) x.id], i),
      onLong: () => showTrackMenu(context, t),
    );
  }
}

class _ReleaseCard extends StatelessWidget {
  final OnlineItem it;
  const _ReleaseCard(this.it);

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: Listenable.merge([importer, library]),
    builder: (context, _) {
      final have = library.findBySource(it.key) ?? library.findByKey(it.title, it.artist);
      final busy = importer.pending.contains(it.key);
      final badge = busy
          ? Container(padding: const EdgeInsets.all(6), decoration: BoxDecoration(color: pal.bg.withValues(alpha: 0.8),
              shape: BoxShape.circle), child: SizedBox(width: 14, height: 14,
              child: CircularProgressIndicator(strokeWidth: 2, color: pal.accent)))
          : have != null
              ? Icon(Icons.check_circle_rounded, color: pal.accent, size: 24)
              : null;
      return CoverCard(
        cover: Cover(url: it.cover.isNotEmpty ? it.cover : it.thumb, size: 152, radius: 14),
        title: it.title,
        subtitle: '${it.artist} · ${when(it.released)}',
        badge: badge,
        onTap: () {
          if (have != null) {
            player.playIds([have.id], 0);
          } else if (!busy) {
            addAndPlay(it);
          }
        },
      );
    },
  );
}

class _UpdateBanner extends StatelessWidget {
  final UpdateInfo u;
  const _UpdateBanner(this.u);

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(gap, 10, gap, 0),
    child: Material(
      color: pal.accent.withValues(alpha: 0.14),
      borderRadius: BorderRadius.circular(12),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: () => showUpdate(context, u),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Row(children: [
            Icon(Icons.system_update_rounded, color: pal.accent),
            const SizedBox(width: 12),
            Expanded(child: Text(trf('4tafy {} est disponible', [u.version]), style: titleStyle(15, w: FontWeight.w600))),
            Text(tr('Installer'), style: TextStyle(color: pal.accent, fontWeight: FontWeight.w600)),
          ]),
        ),
      ),
    ),
  );
}

/// Mise à jour : SideStore / AltStore l'installent depuis la source 4tafy (même app, données gardées).
Future<void> showUpdate(BuildContext context, UpdateInfo u) => showActions(context,
  header: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
    Text(trf('4tafy {}', [u.version]), style: titleStyle(18)),
    if (u.notes.trim().isNotEmpty) ...[
      const SizedBox(height: 6),
      Text(u.notes.trim(), maxLines: 8, overflow: TextOverflow.ellipsis, style: subStyle(13.5)),
    ],
  ]),
  actions: [
    SheetAction(Icons.open_in_new_rounded, tr('Mettre à jour avec SideStore'),
        () => _open('sidestore://source?url=${Uri.encodeComponent(sourceUrl)}')),
    SheetAction(Icons.open_in_new_rounded, tr('Mettre à jour avec AltStore'),
        () => _open('altstore://source?url=${Uri.encodeComponent(sourceUrl)}')),
    SheetAction(Icons.download_rounded, tr('Télécharger le fichier .ipa'), () => _open(u.ipaUrl)),
  ],
);

Future<void> _open(String url) async {
  try {
    if (!await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication)) toast(tr('Application introuvable'));
  } catch (_) {
    toast(tr('Application introuvable'));
  }
}
