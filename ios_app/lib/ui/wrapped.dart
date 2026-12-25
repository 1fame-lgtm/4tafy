// 4tafy Wrapped : ton année en musique (temps d'écoute, top sons, top artistes, meilleur jour), partageable en image.
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/rendering.dart';
import 'package:material_ui/material_ui.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../services/extras.dart';
import 'look.dart';
import 'widgets.dart';

class WrappedPage extends StatefulWidget {
  const WrappedPage({super.key});
  @override
  State<WrappedPage> createState() => _WrappedPageState();
}

class _WrappedPageState extends State<WrappedPage> {
  final years = wrappedYears();
  late int year = years.first;
  final _card = GlobalKey();
  bool sharing = false;

  Future<void> _share() async {
    setState(() => sharing = true);
    try {
      final box = _card.currentContext!.findRenderObject() as RenderRepaintBoundary;
      final img = await box.toImage(pixelRatio: 3);
      final bytes = await img.toByteData(format: ui.ImageByteFormat.png);
      final dir = await getTemporaryDirectory();
      final f = File('${dir.path}${Platform.pathSeparator}4tafy_wrapped_$year.png')..writeAsBytesSync(bytes!.buffer.asUint8List());
      if (!mounted) return;
      final origin = context.findRenderObject() as RenderBox?;
      await SharePlus.instance.share(ShareParams(files: [XFile(f.path)], text: trf('Mon 4tafy Wrapped {}', [year]),
          sharePositionOrigin: origin == null ? null : origin.localToGlobal(Offset.zero) & origin.size));
    } catch (e) {
      toast(trf('Partage impossible : {}', [e]));
    }
    if (mounted) setState(() => sharing = false);
  }

  @override
  Widget build(BuildContext context) {
    final w = computeWrapped(library, year);
    return Scaffold(
      appBar: AppBar(title: Text(tr('Wrapped'), style: titleStyle(18))),
      body: ListView(padding: EdgeInsets.fromLTRB(gap, 4, gap, endPad(context)), children: [
        if (years.length > 1)
          SizedBox(
            height: 36,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: years.length,
              separatorBuilder: (_, _) => const SizedBox(width: 8),
              itemBuilder: (_, i) => PillButton('${years[i]}', filled: years[i] == year,
                  onTap: () => setState(() => year = years[i])),
            ),
          ),
        const SizedBox(height: 14),
        if (w.topTracks.isEmpty)
          EmptyNote(Icons.auto_graph_rounded, trf('Pas encore d\'écoutes en {}. Reviens après quelques sons !', [year]))
        else ...[
          LayoutBuilder(builder: (context, c) {
            final width = c.maxWidth.clamp(0.0, 420.0);
            return Center(child: SizedBox(
              width: width,
              child: FittedBox(child: RepaintBoundary(key: _card, child: _StoryCard(w))),
            ));
          }),
          const SizedBox(height: 16),
          Center(child: PillButton(sharing ? tr('Préparation…') : tr('Partager l\'image'), icon: Icons.ios_share_rounded,
              filled: true, onTap: sharing ? null : _share)),
          if (w.source == 'plays')
            Padding(padding: const EdgeInsets.only(top: 12),
                child: Text(tr('Calculé avec le nombre d\'écoutes (le temps exact est compté depuis cette version).'),
                    textAlign: TextAlign.center, style: subStyle(12.5))),
        ],
      ]),
    );
  }
}

/// La carte partagée, au format story (9:16) : 360 × 640, exportée en 1080 × 1920.
class _StoryCard extends StatelessWidget {
  final WrappedData w;
  const _StoryCard(this.w);

  @override
  Widget build(BuildContext context) {
    final p = pal;
    final on = p.onAccent;
    const white = Colors.white;
    final months = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre',
      'novembre', 'décembre'];
    String day(String iso) {
      final d = DateTime.tryParse(iso);
      return d == null ? iso : '${d.day} ${tr(months[d.month - 1])}';
    }
    // image à partager, de taille fixe : elle ne suit pas la taille du texte de l'iPhone
    return MediaQuery.withNoTextScaling(child: Container(
      width: 360,
      height: 640,
      padding: const EdgeInsets.fromLTRB(26, 30, 26, 24),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(18),
        gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [
          Color.alphaBlend(p.accent.withValues(alpha: 0.55), const Color(0xFF0B0B12)),
          const Color(0xFF0B0B12),
        ]),
      ),
      child: DefaultTextStyle.merge(
        style: const TextStyle(color: white),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Container(padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                decoration: BoxDecoration(color: p.accent, borderRadius: BorderRadius.circular(6)),
                child: Text('4tafy', style: TextStyle(color: on, fontWeight: FontWeight.w800, fontSize: 13))),
            const SizedBox(width: 8),
            Text('Wrapped ${w.year}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
          ]),
          const SizedBox(height: 26),
          Text('${w.minutes}', style: const TextStyle(fontSize: 58, fontWeight: FontWeight.w900, height: 1, letterSpacing: -2)),
          Text(tr('minutes d\'écoute'), style: TextStyle(fontSize: 15, color: white.withValues(alpha: 0.75))),
          const SizedBox(height: 22),
          Text(tr('Top sons'), style: TextStyle(fontSize: 12, letterSpacing: 1, color: white.withValues(alpha: 0.6),
              fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          for (var i = 0; i < w.topTracks.length; i++)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Row(children: [
                SizedBox(width: 18, child: Text('${i + 1}', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 14))),
                trackCover(w.topTracks[i].$1, 36, radius: 4),
                const SizedBox(width: 10),
                Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(w.topTracks[i].$1.title, maxLines: 1, overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5)),
                  Text(w.topTracks[i].$1.artist, maxLines: 1, overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 12, color: white.withValues(alpha: 0.65))),
                ])),
              ]),
            ),
          const SizedBox(height: 10),
          Text(tr('Top artistes'), style: TextStyle(fontSize: 12, letterSpacing: 1, color: white.withValues(alpha: 0.6),
              fontWeight: FontWeight.w700)),
          const SizedBox(height: 6),
          for (var i = 0; i < w.topArtists.length; i++)
            Padding(
              padding: const EdgeInsets.only(bottom: 3),
              child: Text('${i + 1}. ${w.topArtists[i].$1}', maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: TextStyle(fontSize: 14, fontWeight: i == 0 ? FontWeight.w800 : FontWeight.w600)),
            ),
          const Spacer(),
          Row(children: [
            Expanded(child: _mini(plural(w.nTracks, '{} son', '{} sons'), tr('écoutés'))),
            Expanded(child: _mini(plural(w.nArtists, '{} artiste', '{} artistes'), tr('différents'))),
            if (w.bestDay != null) Expanded(child: _mini(day(w.bestDay!.$1), tr('ton plus gros jour'))),
          ]),
        ]),
      ),
    ));
  }

  Widget _mini(String big, String small) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
    Text(big, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w800)),
    Text(small, maxLines: 1, overflow: TextOverflow.ellipsis,
        style: TextStyle(fontSize: 11, color: Colors.white.withValues(alpha: 0.6))),
  ]);
}
