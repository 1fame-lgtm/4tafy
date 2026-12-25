// Composants partagés : pochettes, lignes de sons, feuilles d'actions, boutons. Un seul accent, pas de contours.
import 'dart:async';
import 'dart:io';

import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../core/library.dart';
import '../core/norm.dart';
import '../services/deezer.dart';
import '../services/extras.dart';
import 'artist.dart';
import 'look.dart';
import 'studio.dart';

const gap = 16.0;

TextStyle titleStyle(double size, {FontWeight w = FontWeight.w700}) =>
    TextStyle(fontSize: size, fontWeight: w, color: pal.text, letterSpacing: -0.3, height: 1.2);
TextStyle subStyle([double size = 13]) => TextStyle(fontSize: size, color: pal.subtext, height: 1.25);

// ============================================================================ pochettes
/// Pochette d'un son (fichier local, sinon image en ligne, sinon icône).
class Cover extends StatelessWidget {
  final String path, url;
  final double size, radius;
  final IconData icon;
  final bool round;
  const Cover({super.key, this.path = '', this.url = '', this.size = 48, this.radius = 6, this.icon = Icons.music_note_rounded,
      this.round = false});

  @override
  Widget build(BuildContext context) {
    final px = (size * MediaQuery.devicePixelRatioOf(context)).round();
    Widget fallback() => Container(color: pal.card, alignment: Alignment.center,
        child: Icon(icon, size: size * 0.42, color: pal.subtext));
    Widget img;
    if (path.isNotEmpty && File(path).existsSync()) {
      img = Image.file(File(path), width: size, height: size, fit: BoxFit.cover, cacheWidth: px, gaplessPlayback: true,
          errorBuilder: (_, _, _) => fallback());
    } else if (url.isNotEmpty) {
      img = Image.network(url, width: size, height: size, fit: BoxFit.cover, cacheWidth: px, gaplessPlayback: true,
          errorBuilder: (_, _, _) => fallback());
    } else {
      img = fallback();
    }
    return SizedBox(width: size, height: size,
        child: round ? ClipOval(child: img) : ClipRRect(borderRadius: BorderRadius.circular(radius), child: img));
  }
}

Widget trackCover(Track? t, double size, {double radius = 6}) => Cover(path: t?.cover ?? '', size: size, radius: radius);

Widget playlistCover(Playlist p, double size, {double radius = 6}) {
  if (p.cover.isNotEmpty && File(p.cover).existsSync()) return Cover(path: p.cover, size: size, radius: radius);
  final t = library.playlistCoverTrack(p.id);
  return Cover(path: t?.cover ?? '', size: size, radius: radius, icon: Icons.queue_music_rounded);
}

// ============================================================================ boutons
class PillButton extends StatelessWidget {
  final String label;
  final IconData? icon;
  final VoidCallback? onTap;
  final bool filled;
  const PillButton(this.label, {super.key, this.icon, this.onTap, this.filled = false});

  @override
  Widget build(BuildContext context) {
    final fg = filled ? pal.onAccent : pal.text;
    return Material(
      color: filled ? pal.accent : pal.text.withValues(alpha: 0.08),
      borderRadius: BorderRadius.circular(22),
      child: InkWell(
        borderRadius: BorderRadius.circular(22),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 9),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            if (icon != null) ...[Icon(icon, size: 18, color: fg), const SizedBox(width: 6)],
            Flexible(child: Text(label, maxLines: 1, overflow: TextOverflow.ellipsis,
                style: TextStyle(color: fg, fontWeight: FontWeight.w600, fontSize: 14))),
          ]),
        ),
      ),
    );
  }
}

class RoundIcon extends StatelessWidget {
  final IconData icon;
  final VoidCallback? onTap;
  final double size;
  final Color? color;
  final String? tooltip;
  const RoundIcon(this.icon, {super.key, this.onTap, this.size = 24, this.color, this.tooltip});

  @override
  Widget build(BuildContext context) => IconButton(
      onPressed: onTap, tooltip: tooltip, iconSize: size, visualDensity: VisualDensity.compact,
      icon: Icon(icon, color: color ?? pal.text));
}

/// Titre de section : « Ajoutés récemment », avec une action à droite.
class SectionTitle extends StatelessWidget {
  final String text;
  final String? action;
  final VoidCallback? onAction;
  const SectionTitle(this.text, {super.key, this.action, this.onAction});

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(gap, 26, gap - 4, 10),
    child: Row(children: [
      Expanded(child: Text(text, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(20))),
      if (action != null)
        TextButton(onPressed: onAction, child: Text(action!, style: TextStyle(color: pal.accent, fontSize: 14))),
    ]),
  );
}

/// Barre de défilement horizontale de cartes.
class Shelf extends StatelessWidget {
  final int count;
  final double height;
  final Widget Function(BuildContext, int) builder;
  const Shelf({super.key, required this.count, required this.builder, this.height = 210});

  @override
  Widget build(BuildContext context) => SizedBox(
    height: height,
    child: ListView.separated(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(horizontal: gap),
      itemCount: count,
      separatorBuilder: (_, _) => const SizedBox(width: 12),
      itemBuilder: builder,
    ),
  );
}

/// Carte « pochette + 2 lignes » (accueil).
class CoverCard extends StatelessWidget {
  final Widget cover;
  final String title, subtitle;
  final VoidCallback? onTap, onLong;
  final double width;
  final Widget? badge;
  const CoverCard({super.key, required this.cover, required this.title, required this.subtitle, this.onTap, this.onLong,
      this.width = 152, this.badge});

  @override
  Widget build(BuildContext context) => SizedBox(
    width: width,
    child: Press(
      onTap: onTap,
      onLong: onLong,
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Stack(children: [cover, if (badge != null) Positioned(right: 6, bottom: 6, child: badge!)]),
        const SizedBox(height: 8),
        Text(title, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(14, w: FontWeight.w600)),
        const SizedBox(height: 2),
        Text(subtitle, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle(12.5)),
      ]),
    ),
  );
}

// ============================================================================ lignes de sons
/// Un son de la bibliothèque. [ids] + [index] : la liste lue quand on touche la ligne.
class TrackTile extends StatelessWidget {
  final Track track;
  final List<String> ids;
  final int index;
  final String? playlistId, context_;
  final Widget? trailing;
  final String? subtitle;
  const TrackTile(this.track, {super.key, required this.ids, required this.index, this.playlistId, this.trailing,
      this.subtitle, String? playContext}) : context_ = playContext;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: player,
    builder: (context, _) {
      final current = player.currentId == track.id;
      final missing = !track.exists;
      final sub = subtitle ?? [if (track.artist.isNotEmpty) track.artist, if (track.duration > 0) fmtTime(track.duration)].join(' · ');
      return InkWell(
        onTap: missing ? () => toast(tr('Fichier introuvable')) : () => player.playIds(ids, index, context: context_ ?? playlistId),
        onLongPress: () => showTrackMenu(context, track, playlistId: playlistId),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(gap, 6, 4, 6),
          child: Row(children: [
            Opacity(opacity: missing ? 0.4 : 1, child: trackCover(track, 50, radius: 9)),
            const SizedBox(width: 12),
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(track.title, maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w500,
                      color: current ? pal.accent : (missing ? pal.subtext : pal.text))),
              const SizedBox(height: 2),
              Row(children: [
                if (track.liked) Padding(padding: const EdgeInsets.only(right: 4),
                    child: Icon(Icons.favorite_rounded, size: 12, color: pal.accent)),
                if (track.version != null) Padding(padding: const EdgeInsets.only(right: 4),
                    child: Icon(Icons.auto_awesome_rounded, size: 12, color: pal.subtext)),
                Expanded(child: Text(sub, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle())),
              ]),
            ])),
            ?trailing,
            RoundIcon(Icons.more_horiz_rounded, size: 22, color: pal.subtext,
                onTap: () => showTrackMenu(context, track, playlistId: playlistId)),
          ]),
        ),
      );
    },
  );
}

/// Un son trouvé en ligne : bouton « Ajouter » (attente, ajouté). Toucher la ligne l'ajoute et le lit.
class OnlineTile extends StatelessWidget {
  final OnlineItem item;
  final String? playlistId;
  const OnlineTile(this.item, {super.key, this.playlistId});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: Listenable.merge([importer, library]),
    builder: (context, _) {
      final have = library.findBySource(item.key) ?? library.findByKey(item.title, item.artist);
      final busy = importer.pending.contains(item.key);
      Widget action;
      if (busy) {
        action = Padding(padding: const EdgeInsets.all(12),
            child: SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: pal.accent)));
      } else if (have != null) {
        action = RoundIcon(Icons.check_circle_rounded, color: pal.accent, onTap: () => player.playIds([have.id], 0));
      } else {
        action = RoundIcon(Icons.add_circle_outline_rounded, color: pal.text,
            onTap: () => importer.addOnline(item, playlistId: playlistId), tooltip: tr('Ajouter'));
      }
      final sub = [
        item.artist,
        if (item.note.isNotEmpty) item.note,
        if (item.note.isEmpty && item.duration > 0) fmtTime(item.duration),
      ].where((s) => s.isNotEmpty).join(' · ');
      return InkWell(
        onTap: () {
          if (have != null) {
            player.playIds([have.id], 0);
          } else if (!busy) {
            addAndPlay(item, playlistId: playlistId);
          }
        },
        child: Padding(
          padding: const EdgeInsets.fromLTRB(gap, 6, 4, 6),
          child: Row(children: [
            Cover(url: item.thumb.isNotEmpty ? item.thumb : item.cover, size: 50, radius: 9),
            const SizedBox(width: 12),
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(item.title, maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w500, color: pal.text)),
              const SizedBox(height: 2),
              Text(sub, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle()),
            ])),
            action,
          ]),
        ),
      );
    },
  );
}

/// Ajoute un son en ligne et le lance dès qu'il est téléchargé.
void addAndPlay(OnlineItem item, {String? playlistId}) {
  late final StreamSubscription sub;
  sub = importer.finished.listen((r) {
    if (r.$1 != item.key) return;
    sub.cancel();
    if (r.$2 != null) {
      player.playIds([r.$2!.id], 0);
    } else {
      toast(trf('Impossible d\'ajouter « {} » : {}', [item.title, r.$3 ?? '']));
    }
  });
  importer.addOnline(item, playlistId: playlistId);
  toast(trf('Ajout de « {} »…', [item.title]));
}

// ============================================================================ feuilles d'actions
class SheetAction {
  final IconData icon;
  final String label;
  final VoidCallback onTap;
  final bool danger;
  const SheetAction(this.icon, this.label, this.onTap, {this.danger = false});
}

Future<void> showActions(BuildContext context, {Widget? header, required List<SheetAction> actions}) =>
    showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (ctx) => SafeArea(
        child: ConstrainedBox(
          constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(ctx).height * 0.8),
          child: SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              if (header != null) ...[Padding(padding: const EdgeInsets.fromLTRB(gap, 0, gap, 8), child: header),
                Divider(height: 1, color: pal.border.withValues(alpha: 0.5))],
              for (final a in actions)
                ListTile(
                  leading: Icon(a.icon, color: a.danger ? const Color(0xFFFF453A) : pal.text),
                  title: Text(a.label, style: TextStyle(color: a.danger ? const Color(0xFFFF453A) : pal.text, fontSize: 16)),
                  onTap: () {
                    Navigator.of(ctx).pop();
                    a.onTap();
                  },
                ),
              const SizedBox(height: 8),
            ]),
          ),
        ),
      ),
    );

Widget sheetHeader(Widget cover, String title, String subtitle) => Row(children: [
  cover,
  const SizedBox(width: 12),
  Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
    Text(title, maxLines: 2, overflow: TextOverflow.ellipsis, style: titleStyle(16, w: FontWeight.w600)),
    if (subtitle.isNotEmpty) Text(subtitle, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle()),
  ])),
]);

/// Menu d'un son : file d'attente, j'aime, playlist, artiste, Studio, pochette HD, modifier, supprimer…
Future<void> showTrackMenu(BuildContext context, Track t, {String? playlistId}) {
  final nav = Navigator.of(context);
  final info = fileInfo(t);
  return showActions(context,
    header: sheetHeader(trackCover(t, 52), t.title, [t.artist, if (info.isNotEmpty) info].join(' · ')),
    actions: [
      SheetAction(Icons.playlist_play_rounded, tr('Lire ensuite'), () {
        player.enqueue([t.id], playNext: true);
        toast(tr('Lu juste après'));
      }),
      SheetAction(Icons.queue_music_rounded, tr('Ajouter à la file d\'attente'), () {
        player.enqueue([t.id]);
        toast(tr('Ajouté à la file d\'attente'));
      }),
      SheetAction(t.liked ? Icons.favorite_rounded : Icons.favorite_border_rounded,
          t.liked ? tr('Retirer des titres likés') : tr('J\'aime'), () => library.toggleLike(t.id)),
      SheetAction(Icons.playlist_add_rounded, tr('Ajouter à une playlist'), () => pickPlaylist(nav.context, [t.id])),
      if (t.artist.isNotEmpty)
        SheetAction(Icons.person_rounded, tr('Voir l\'artiste'), () => nav.push(MaterialPageRoute<void>(
            builder: (_) => ArtistPage(artistNames(t.artist).isEmpty ? t.artist : artistNames(t.artist).first)))),
      SheetAction(Icons.auto_awesome_rounded, tr('Studio : créer une version'), () => openStudio(nav.context, t)),
      SheetAction(Icons.image_search_rounded, tr('Pochette HD'), () async {
        try {
          final ok = await hdCover(library, t);
          imageCache.clear();
          toast(ok ? tr('Pochette HD ajoutée') : tr('Pas de pochette HD trouvée'));
        } catch (_) {
          toast(tr('Pas de connexion'));
        }
      }),
      SheetAction(Icons.edit_rounded, tr('Modifier le titre et l\'artiste'), () => editTrack(nav.context, t)),
      if (playlistId != null)
        SheetAction(Icons.remove_circle_outline_rounded, tr('Retirer de cette playlist'),
            () => library.removeFromPlaylist(playlistId, [t.id])),
      SheetAction(Icons.delete_outline_rounded, tr('Supprimer de la bibliothèque'), () => deleteTracks([t.id]),
          danger: true),
    ],
  );
}

/// Choisir une playlist (ou en créer une) pour y ranger des sons.
Future<void> pickPlaylist(BuildContext context, List<String> ids) => showActions(context,
  header: Text(tr('Ajouter à une playlist'), style: titleStyle(17)),
  actions: [
    SheetAction(Icons.add_rounded, tr('Nouvelle playlist'), () async {
      final name = await askText(context, tr('Nouvelle playlist'), hint: tr('Nom'));
      if (name == null || name.trim().isEmpty) return;
      final p = library.createPlaylist(name.trim());
      library.addToPlaylist(p.id, ids);
      toast(trf('Ajouté à « {} »', [p.name]));
    }),
    for (final p in library.playlists)
      SheetAction(Icons.queue_music_rounded, p.name, () {
        final n = library.addToPlaylist(p.id, ids);
        toast(n == 0 ? tr('Déjà dans cette playlist') : trf('Ajouté à « {} »', [p.name]));
      }),
  ],
);

/// Petite fenêtre avec un champ texte. null si annulé.
Future<String?> askText(BuildContext context, String title, {String initial = '', String hint = '', int lines = 1,
    String ok = 'OK'}) {
  final c = TextEditingController(text: initial);
  return showDialog<String>(
    context: context,
    useRootNavigator: true,
    builder: (ctx) => AlertDialog(
      backgroundColor: pal.panel,
      title: Text(title, style: titleStyle(18)),
      content: TextField(controller: c, autofocus: true, minLines: lines, maxLines: lines == 1 ? 1 : 12,
          decoration: InputDecoration(hintText: hint), onSubmitted: lines == 1 ? (v) => Navigator.pop(ctx, v) : null),
      actions: [
        TextButton(onPressed: () => Navigator.pop(ctx), child: Text(tr('Annuler'), style: TextStyle(color: pal.subtext))),
        TextButton(onPressed: () => Navigator.pop(ctx, c.text), child: Text(tr(ok), style: TextStyle(color: pal.accent))),
      ],
    ),
  );
}

Future<void> editTrack(BuildContext context, Track t) async {
  final title = TextEditingController(text: t.title), artist = TextEditingController(text: t.artist);
  final ok = await showDialog<bool>(
    context: context,
    useRootNavigator: true,
    builder: (ctx) => AlertDialog(
      backgroundColor: pal.panel,
      title: Text(tr('Modifier'), style: titleStyle(18)),
      content: Column(mainAxisSize: MainAxisSize.min, children: [
        TextField(controller: title, decoration: InputDecoration(hintText: tr('Titre'))),
        const SizedBox(height: 10),
        TextField(controller: artist, decoration: InputDecoration(hintText: tr('Artiste'))),
      ]),
      actions: [
        TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Annuler'), style: TextStyle(color: pal.subtext))),
        TextButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Enregistrer'), style: TextStyle(color: pal.accent))),
      ],
    ),
  );
  if (ok == true) library.update(t.id, {'title': title.text.trim(), 'artist': artist.text.trim()});
}

/// Sous l'en-tête d'une liste de sons : nom, nombre de sons, Lecture / Aléatoire.
class ListIntro extends StatelessWidget {
  final String title, subtitle;
  final List<String> ids;
  final String? playContext;
  const ListIntro({super.key, required this.title, required this.subtitle, required this.ids, this.playContext});

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(gap, 14, gap, 12),
    child: Column(children: [
      Text(title, textAlign: TextAlign.center, maxLines: 2, overflow: TextOverflow.ellipsis,
          style: titleStyle(26, w: FontWeight.w800)),
      const SizedBox(height: 5),
      Text(subtitle, textAlign: TextAlign.center, maxLines: 3, overflow: TextOverflow.ellipsis, style: subStyle(13.5)),
      const SizedBox(height: 16),
      Row(children: [
        Expanded(child: BigButton(tr('Lecture'), Icons.play_arrow_rounded, filled: true,
            onTap: ids.isEmpty ? null : () => player.playIds(ids, 0, context: playContext))),
        const SizedBox(width: 10),
        Expanded(child: BigButton(tr('Aléatoire'), Icons.shuffle_rounded,
            onTap: ids.isEmpty ? null : () => player.playShuffled(ids, context: playContext))),
      ]),
    ]),
  );
}

/// Grand bouton de page : plein (couleur du texte) ou discret.
class BigButton extends StatelessWidget {
  final String label;
  final IconData icon;
  final bool filled;
  final VoidCallback? onTap;
  const BigButton(this.label, this.icon, {super.key, this.filled = false, this.onTap});

  @override
  Widget build(BuildContext context) {
    final fg = filled ? pal.bg : pal.text;
    return Press(
      onTap: onTap,
      child: Opacity(
        opacity: onTap == null ? 0.4 : 1,
        child: Container(
          height: 48,
          padding: const EdgeInsets.symmetric(horizontal: 12),
          decoration: BoxDecoration(color: filled ? pal.text : pal.text.withValues(alpha: 0.10), borderRadius: BorderRadius.circular(24)),
          child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            Icon(icon, size: 22, color: fg),
            const SizedBox(width: 6),
            Flexible(child: Text(label, maxLines: 1, overflow: TextOverflow.ellipsis,
                style: TextStyle(color: fg, fontSize: 15, fontWeight: FontWeight.w700))),
          ]),
        ),
      ),
    );
  }
}

String countLine(List<Track> tracks) {
  final total = tracks.fold<double>(0, (a, t) => a + t.duration);
  return [plural(tracks.length, '{} titre', '{} titres'), if (total > 0) fmtTotal(total)].join(' · ');
}

/// Message centré (liste vide, erreur).
class EmptyNote extends StatelessWidget {
  final IconData icon;
  final String text;
  final Widget? action;
  const EmptyNote(this.icon, this.text, {super.key, this.action});

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 48),
    child: Column(mainAxisSize: MainAxisSize.min, children: [
      Icon(icon, size: 40, color: pal.subtext),
      const SizedBox(height: 12),
      Text(text, textAlign: TextAlign.center, style: subStyle(15)),
      if (action != null) ...[const SizedBox(height: 16), action!],
    ]),
  );
}
