// Menu d'une playlist → « Partager » : envoi des sons sur le site 4tafy, puis la feuille de partage de l'iPhone.
import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:share_plus/share_plus.dart';

import '../app.dart';
import '../audio/engine.dart';
import '../core/i18n.dart';
import '../core/library.dart';
import '../services/online_share.dart';
import '../services/share_link.dart';
import 'widgets.dart';

Map<String, dynamic> _saved() => Map<String, dynamic>.from(settings['online_shares'] as Map? ?? const {});

/// Lien encore valable de cette playlist, s'il y en a un.
SharedLink? sharedLinkOf(Playlist p) {
  final d = _saved()[p.id];
  if (d is! Map) return null;
  final l = SharedLink(Map<String, dynamic>.from(d));
  return l.alive ? l : null;
}

Future<void> _openSheet(BuildContext context, String name, String url) async {
  final size = MediaQuery.sizeOf(context);
  await SharePlus.instance.share(ShareParams(uri: Uri.parse(url), subject: name,
      sharePositionOrigin: Rect.fromLTWH(size.width / 2, size.height / 2, 1, 1)));   // iPad : d'où part la bulle
}

/// Plus de 300 Mo : proposer le lien léger (la liste, sans les sons).
Future<bool?> confirmListOnly(BuildContext context, SharePack pack) => showDialog<bool>(
  context: context,
  useRootNavigator: true,
  builder: (ctx) => AlertDialog(
    backgroundColor: pal.panel,
    title: Text(trf('Partager « {} »', [pack.name]), maxLines: 2, overflow: TextOverflow.ellipsis, style: titleStyle(18)),
    content: Text(trf('Playlist trop grosse pour envoyer les sons ({} Mo, 300 au plus). Le lien contiendra la '
        'liste : 4tafy retrouvera les sons.', [pack.bytes ~/ 1048576]), style: subStyle()),
    actions: [
      TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Annuler'), style: TextStyle(color: pal.subtext))),
      TextButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Envoyer la liste'), style: TextStyle(color: pal.accent))),
    ],
  ),
);

Future<void> sharePlaylist(BuildContext context, Playlist p, {OnlineShare? service}) async {
  try {
    final sign = shareSignature(library, p), known = sharedLinkOf(p);
    if (known != null && known.data['sign'] == sign) return await _openSheet(context, p.name, known.url);
    final pack = SharePack.of(library, p);
    if (pack.tooBig) {
      final ok = await confirmListOnly(context, pack);
      if (ok == true && context.mounted) {
        await _openSheet(context, p.name, SharedPlaylist.encode(p.name, library.playlistTracks(p.id)));
      }
      return;
    }
    final link = await showDialog<SharedLink>(
      context: context,
      useRootNavigator: true,
      barrierDismissible: false,
      builder: (_) => ShareProgress(pack, service ?? OnlineShare()),
    );
    if (link == null) return;
    final all = _saved()..removeWhere((_, v) => v is! Map || !SharedLink(Map<String, dynamic>.from(v)).alive);
    settings['online_shares'] = all..[p.id] = {...link.data, 'sign': sign};
    if (context.mounted) await _openSheet(context, p.name, link.url);
  } catch (e) {
    toast(trf('Partage impossible : {}', [e]));
  }
}

Future<void> deleteSharedLink(Playlist p) async {
  final l = sharedLinkOf(p);
  if (l == null) return;
  try {
    await OnlineShare().delete(l);
    settings['online_shares'] = _saved()..remove(p.id);
    toast(tr('Lien supprimé'));
  } catch (e) {
    toast('$e');
  }
}

/// Fenêtre d'envoi : barre d'avancement et « Annuler ». Se ferme avec le lien, ou affiche l'erreur.
class ShareProgress extends StatefulWidget {
  final SharePack pack;
  final OnlineShare service;
  const ShareProgress(this.pack, this.service, {super.key});
  @override
  State<ShareProgress> createState() => _ShareProgressState();
}

class _ShareProgressState extends State<ShareProgress> {
  double part = 0;
  int songs = 0;
  String? error;

  @override
  void initState() {
    super.initState();
    unawaited(_run());
  }

  Future<void> _run() async {
    unawaited(keepAwake(true));
    try {
      final link = await widget.service.upload(widget.pack, progress: (a, b) {
        if (mounted) setState(() { part = a; songs = b; });
      });
      if (mounted) Navigator.of(context).pop(link);
    } catch (e) {
      if (mounted && !widget.service.cancelled) setState(() => error = '$e');
    } finally {
      unawaited(keepAwake(false));
    }
  }

  @override
  Widget build(BuildContext context) => PopScope(
    canPop: false,
    child: AlertDialog(
      backgroundColor: pal.panel,
      title: Text(trf('Partager « {} »', [widget.pack.name]), maxLines: 2, overflow: TextOverflow.ellipsis, style: titleStyle(18)),
      content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
        if (error != null)
          Text(error!, style: TextStyle(color: pal.text))
        else ...[
          Text(part == 0 ? tr('Création du lien…')
              : trf(songs > 1 ? '{} sons envoyés sur {}' : '{} son envoyé sur {}', [songs, widget.pack.songs]),
              style: TextStyle(color: pal.text)),
          const SizedBox(height: 12),
          ClipRRect(borderRadius: BorderRadius.circular(3), child: LinearProgressIndicator(
              value: part == 0 ? null : part, minHeight: 6, color: pal.accent, backgroundColor: pal.card)),
          const SizedBox(height: 12),
          Text(tr('Garde 4tafy ouvert pendant l\'envoi. Le lien marche 7 jours.'), style: subStyle()),
        ],
      ]),
      actions: [
        TextButton(
          onPressed: () {
            widget.service.cancel();
            Navigator.of(context).pop();
          },
          child: Text(tr(error == null ? 'Annuler' : 'Fermer'), style: TextStyle(color: pal.subtext)),
        ),
      ],
    ),
  );
}
