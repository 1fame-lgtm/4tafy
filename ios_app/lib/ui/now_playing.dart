// Lecteur plein écran : pochette / paroles karaoké / file d'attente, barre de lecture, commandes, outils du son.
import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../audio/player.dart';
import '../core/i18n.dart';
import '../core/library.dart';
import '../core/norm.dart';
import '../services/lyrics.dart';
import 'artist.dart';
import 'look.dart';
import 'lyrics_view.dart';
import 'sound.dart';
import 'studio.dart';
import 'widgets.dart';

void openNowPlaying(BuildContext context) => Navigator.of(context, rootNavigator: true).push(PageRouteBuilder<void>(
  transitionDuration: const Duration(milliseconds: 320),
  reverseTransitionDuration: const Duration(milliseconds: 260),
  pageBuilder: (_, _, _) => const NowPlayingPage(),
  transitionsBuilder: (_, a, _, child) => SlideTransition(
    position: Tween(begin: const Offset(0, 1), end: Offset.zero).animate(CurvedAnimation(parent: a, curve: Curves.easeOutCubic)),
    child: child,
  ),
));

enum _Mode { cover, lyrics, queue }

class NowPlayingPage extends StatefulWidget {
  const NowPlayingPage({super.key});
  @override
  State<NowPlayingPage> createState() => _NowPlayingPageState();
}

class _NowPlayingPageState extends State<NowPlayingPage> {
  _Mode mode = _Mode.cover;
  double? drag;   // position pendant qu'on glisse la barre

  String _contextName() {
    final c = player.context;
    if (c == null) return '';
    if (c == 'liked') return tr('Titres likés');
    if (c == 'all') return tr('Tous les titres');
    return library.playlist(c)?.name ?? '';
  }

  void _toggle(_Mode m) => setState(() => mode = mode == m ? _Mode.cover : m);

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: Listenable.merge([player, library, settings]),
    builder: (context, _) {
      final p = pal;
      final t = player.current;
      if (t == null) {
        return Scaffold(body: SafeArea(child: Column(children: [
          Align(alignment: Alignment.centerLeft, child: RoundIcon(Icons.keyboard_arrow_down_rounded, size: 30,
              onTap: () => Navigator.of(context).pop())),
          Expanded(child: Center(child: EmptyNote(Icons.music_note_rounded, tr('Rien en lecture')))),
        ])));
      }
      final eqOn = (settings['eq'] as Map)['on'] == true, stageOn = (settings['stage'] as Map)['on'] == true;
      final ctx = _contextName();
      final mainArtist = artistNames(t.artist).isEmpty ? t.artist : artistNames(t.artist).first;
      final soft = p.text.withValues(alpha: 0.72);
      return Scaffold(
        body: CoverMesh(t.cover, live: true, child: SafeArea(
          child: Column(children: [
            // ------------------------------------------------ barre du haut (glisser vers le bas = fermer)
            GestureDetector(
              behavior: HitTestBehavior.opaque,
              onVerticalDragEnd: _closeDrag,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(6, 2, 6, 0),
                child: Row(children: [
                  RoundIcon(Icons.keyboard_arrow_down_rounded, size: 30, onTap: () => Navigator.of(context).pop()),
                  Expanded(child: Column(children: [
                    if (mode != _Mode.cover) ...[
                      // paroles et file : le titre monte ici pour leur laisser la place
                      Text(t.title, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(14.5)),
                      Text(t.artist, maxLines: 1, overflow: TextOverflow.ellipsis,
                          style: TextStyle(fontSize: 12.5, height: 1.25, color: soft)),
                    ] else
                      Text(tr('EN LECTURE'), style: TextStyle(fontSize: 11, letterSpacing: 1.2, color: soft,
                          fontWeight: FontWeight.w700)),
                    if (mode == _Mode.cover && ctx.isNotEmpty)
                      Text(ctx, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(13.5, w: FontWeight.w600)),
                  ])),
                  RoundIcon(Icons.more_horiz_rounded, onTap: () => showTrackMenu(context, t)),
                ]),
              ),
            ),
            // ------------------------------------------------ pochettes / paroles / file
            Expanded(child: AnimatedSwitcher(
              duration: const Duration(milliseconds: 260),
              switchInCurve: Curves.easeOutCubic,
              transitionBuilder: (child, a) => FadeTransition(opacity: a,
                  child: ScaleTransition(scale: Tween(begin: 0.96, end: 1.0).animate(a), child: child)),
              child: switch (mode) {
                _Mode.lyrics => LyricsView(t, key: ValueKey('ly${t.id}')),
                _Mode.queue => const QueueView(key: ValueKey('queue')),
                _Mode.cover => GestureDetector(
                  key: const ValueKey('cover'),
                  behavior: HitTestBehavior.opaque,
                  onVerticalDragEnd: _closeDrag,
                  child: LayoutBuilder(builder: (context, c) => Column(children: [
                    const Expanded(child: CoverPager()),
                    if (c.maxHeight > 300)
                      SizedBox(height: 44, child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 28),
                        child: Center(child: GestureDetector(onTap: () => _toggle(_Mode.lyrics),
                            child: LyricPeek(t, size: 15.5, lines: 2, align: TextAlign.center))),
                      )),
                  ])),
                ),
              },
            )),
            // ------------------------------------------------ titre
            if (mode == _Mode.cover) Padding(
              padding: const EdgeInsets.fromLTRB(26, 8, 14, 0),
              child: Row(children: [
                Expanded(child: AnimatedSwitcher(
                  duration: const Duration(milliseconds: 300),
                  layoutBuilder: (cur, old) => Stack(alignment: Alignment.centerLeft, children: [...old, ?cur]),
                  child: Column(key: ValueKey(t.id), crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(t.title, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(24, w: FontWeight.w800)),
                    const SizedBox(height: 2),
                    GestureDetector(
                      onTap: mainArtist.isEmpty ? null : () {
                        Navigator.of(context).pop();
                        rootNavigatorTabPush(ArtistPage(mainArtist));
                      },
                      child: Text(t.artist.isEmpty ? tr('Artiste inconnu') : t.artist, maxLines: 1,
                          overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 16.5, height: 1.25, color: soft)),
                    ),
                  ]),
                )),
                AnimatedSwitcher(
                  duration: const Duration(milliseconds: 260),
                  transitionBuilder: (child, a) => ScaleTransition(
                      scale: CurvedAnimation(parent: a, curve: Curves.easeOutBack), child: child),
                  child: RoundIcon(t.liked ? Icons.favorite_rounded : Icons.favorite_border_rounded, key: ValueKey(t.liked),
                      size: 28, color: t.liked ? p.accent : p.text, onTap: () => library.toggleLike(t.id)),
                ),
              ]),
            ),
            if (player.error != null)
              Padding(padding: const EdgeInsets.fromLTRB(26, 4, 26, 0),
                  child: Text(player.error!, maxLines: 2, overflow: TextOverflow.ellipsis,
                      style: const TextStyle(color: Color(0xFFFF453A), fontSize: 13))),
            // ------------------------------------------------ barre de lecture
            ValueListenableBuilder<double>(
              valueListenable: player.position,
              builder: (context, pos, _) {
                final dur = player.duration > 0 ? player.duration : t.duration;
                final v = (drag ?? pos).clamp(0.0, dur > 0 ? dur : 1.0).toDouble();
                final small = TextStyle(fontSize: 12, color: soft, fontFeatures: const [ui.FontFeature.tabularFigures()]);
                return Padding(
                  padding: const EdgeInsets.fromLTRB(18, 4, 18, 0),
                  child: Column(children: [
                    WaveBar(
                      value: v, max: dur > 0 ? dur : 1, playing: player.playing,
                      onChanged: dur > 0 ? (x) => setState(() => drag = x) : null,
                      onEnd: dur > 0 ? (x) async {
                        setState(() => drag = x);
                        await player.seek(x);
                        if (mounted) setState(() => drag = null);
                      } : null,
                    ),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 8),
                      child: Row(children: [
                        Text(fmtTime(v), style: small),
                        const Spacer(),
                        Text('-${fmtTime((dur - v).clamp(0, dur))}', style: small),
                      ]),
                    ),
                  ]),
                );
              },
            ),
            // ------------------------------------------------ commandes
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 4),
              child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                RoundIcon(Icons.shuffle_rounded, color: player.shuffle ? p.accent : p.text,
                    onTap: () => player.setShuffle(!player.shuffle), tooltip: tr('Aléatoire')),
                RoundIcon(Icons.skip_previous_rounded, size: 42, onTap: player.prev),
                Press(
                  label: player.playing ? tr('Pause') : tr('Lecture'),
                  onTap: player.toggle,
                  child: Container(
                    width: 70, height: 70,
                    decoration: BoxDecoration(color: p.text, shape: BoxShape.circle, boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.25), blurRadius: 18, offset: const Offset(0, 6)),
                    ]),
                    child: AnimatedSwitcher(
                      duration: const Duration(milliseconds: 200),
                      transitionBuilder: (child, a) => ScaleTransition(scale: a, child: child),
                      child: Icon(player.playing ? Icons.pause_rounded : Icons.play_arrow_rounded,
                          key: ValueKey(player.playing), size: 42, color: p.bg),
                    ),
                  ),
                ),
                RoundIcon(Icons.skip_next_rounded, size: 42, onTap: player.next),
                RoundIcon(player.repeat == repeatOne ? Icons.repeat_one_rounded : Icons.repeat_rounded,
                    color: player.repeat == repeatOff ? p.text : p.accent, onTap: player.cycleRepeat, tooltip: tr('Répéter')),
              ]),
            ),
            // ------------------------------------------------ outils
            Container(
              margin: const EdgeInsets.fromLTRB(18, 6, 18, 8),
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              decoration: BoxDecoration(color: p.text.withValues(alpha: 0.08), borderRadius: BorderRadius.circular(24)),
              child: Row(mainAxisAlignment: MainAxisAlignment.spaceAround, children: [
                _Tool(Icons.lyrics_rounded, tr('Paroles'), mode == _Mode.lyrics, () => _toggle(_Mode.lyrics)),
                _Tool(Icons.queue_music_rounded, tr('File'), mode == _Mode.queue, () => _toggle(_Mode.queue)),
                _Tool(Icons.tune_rounded, tr('Égaliseur'), eqOn, () => showEq(context)),
                _Tool(Icons.stadium_rounded, tr('Scène'), stageOn, () => showStage(context)),
                _Tool(Icons.auto_awesome_rounded, tr('Studio'), t.version != null, () => openStudio(context, t)),
                _Tool(Icons.bedtime_rounded, tr('Minuteur'), player.sleepAt != null, () => showSleep(context)),
              ]),
            ),
          ]),
        )),
      );
    },
  );

  void _closeDrag(DragEndDetails d) {
    if ((d.primaryVelocity ?? 0) > 300) Navigator.of(context).pop();
  }
}

// ============================================================================ pochettes qui glissent
/// La file en pochettes : glisser de côté change de son, comme on feuillette des disques.
class CoverPager extends StatefulWidget {
  const CoverPager({super.key});
  @override
  State<CoverPager> createState() => _CoverPagerState();
}

class _CoverPagerState extends State<CoverPager> {
  static const _part = 0.86;
  late final _c = PageController(viewportFraction: _part, initialPage: math.max(0, player.index));
  bool _byHand = false;

  @override
  void initState() {
    super.initState();
    player.addListener(_follow);
  }

  @override
  void dispose() {
    player.removeListener(_follow);
    _c.dispose();
    super.dispose();
  }

  /// Le son a changé autrement qu'en glissant (bouton, fin du son) : la bonne pochette vient au centre.
  void _follow() {
    if (!mounted || !_c.hasClients || _byHand || player.index < 0) return;
    final at = _c.page ?? player.index.toDouble(), d = (at - player.index).abs();
    if (d < 0.01) return;
    if (d > 1.5 || stillMotion(context)) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted && _c.hasClients) _c.jumpToPage(player.index);
      });
    } else {
      _c.animateToPage(player.index, duration: const Duration(milliseconds: 380), curve: Curves.easeOutCubic);
    }
  }

  bool _onScroll(ScrollNotification n) {
    if (n is ScrollStartNotification && n.dragDetails != null) _byHand = true;
    if (n is ScrollEndNotification && _byHand) {
      _byHand = false;
      final i = (_c.page ?? 0).round();
      if (i != player.index && i < player.queue.length) {
        WidgetsBinding.instance.addPostFrameCallback((_) => player.jumpTo(i));
      }
    }
    return false;
  }

  @override
  Widget build(BuildContext context) => LayoutBuilder(builder: (context, box) {
    final s = math.max(80.0, math.min(box.maxWidth * _part - 18, box.maxHeight - 34));
    return NotificationListener<ScrollNotification>(
      onNotification: _onScroll,
      child: ListenableBuilder(listenable: player, builder: (context, _) => PageView.builder(
        controller: _c,
        clipBehavior: Clip.none,
        itemCount: player.queue.length,
        itemBuilder: (context, i) {
          final t = library.get(player.queue[i]);
          Widget cover = trackCover(t, s, radius: 22);
          if (i == player.index) cover = Hero(tag: 'now-cover', child: cover);
          return AnimatedBuilder(
            animation: _c,
            builder: (_, child) {
              final page = _c.hasClients && _c.position.haveDimensions ? _c.page! : _c.initialPage.toDouble();
              final d = (page - i).clamp(-1.0, 1.0);
              return Center(child: Opacity(opacity: 1 - 0.55 * d.abs(), child: Transform(
                alignment: Alignment.center,
                transform: Matrix4.identity()
                  ..setEntry(3, 2, 0.0011)
                  ..translateByDouble(box.maxWidth * _part * 0.12 * d + (box.maxWidth * _part - s) * 0.5 * d, 0, 0, 1)   // les voisines dépassent un peu
                  ..rotateY(-0.42 * d)
                  ..scaleByDouble(1 - 0.10 * d.abs(), 1 - 0.10 * d.abs(), 1, 1),
                child: child,
              )));
            },
            child: AnimatedScale(
              scale: player.playing ? 1 : 0.90,
              duration: const Duration(milliseconds: 380),
              curve: Curves.easeOutBack,
              child: DecoratedBox(
                decoration: BoxDecoration(borderRadius: BorderRadius.circular(22), boxShadow: [
                  BoxShadow(color: Colors.black.withValues(alpha: 0.36), blurRadius: 34, offset: const Offset(0, 16)),
                ]),
                child: cover,
              ),
            ),
          );
        },
      )),
    );
  });
}

/// La phrase chantée en ce moment (paroles déjà sur l'iPhone), ou rien.
class LyricPeek extends StatefulWidget {
  final Track track;
  final double size;
  final int lines;
  final TextAlign align;
  const LyricPeek(this.track, {super.key, this.size = 15, this.lines = 1, this.align = TextAlign.center});
  @override
  State<LyricPeek> createState() => _LyricPeekState();
}

class _LyricPeekState extends State<LyricPeek> {
  List<LyricLine> _lines = [];
  double _offset = 0;

  @override
  void initState() {
    super.initState();
    _read();
  }

  @override
  void didUpdateWidget(LyricPeek old) {
    super.didUpdateWidget(old);
    if (old.track.id != widget.track.id) _read();
  }

  void _read() {
    final t = widget.track, d = cachedLyrics(t.id) ?? const <String, dynamic>{};
    _offset = ((d['_offset'] ?? 0) as num).toDouble();
    _lines = parseLrc(d['syncedLyrics'] as String?, trackDuration: t.duration,
        lyricsDuration: ((d['duration'] ?? 0) as num).toDouble(), title: t.title, rescale: d['_rescale'] == true);
  }

  @override
  Widget build(BuildContext context) {
    if (_lines.isEmpty) return const SizedBox.shrink();
    return ValueListenableBuilder<double>(
      valueListenable: player.position,
      builder: (_, pos, _) {
        var i = -1;
        for (var k = 0; k < _lines.length && _lines[k].start <= pos - _offset + 0.05; k++) {
          i = k;
        }
        final text = i < 0 || _lines[i].dots ? '' : _lines[i].text;
        return AnimatedSwitcher(
          duration: const Duration(milliseconds: 320),
          layoutBuilder: (cur, old) => Stack(
              alignment: widget.align == TextAlign.center ? Alignment.center : Alignment.centerLeft, children: [...old, ?cur]),
          child: Text(text, key: ValueKey(i), maxLines: widget.lines, overflow: TextOverflow.ellipsis, textAlign: widget.align,
              style: TextStyle(fontSize: widget.size, height: 1.25, fontWeight: FontWeight.w700, color: pal.text,
                  shadows: pal.dark ? const [Shadow(color: Color(0x99FFFFFF), blurRadius: 14)] : null)),
        );
      },
    );
  }
}

/// Ouvre une page dans l'onglet en cours (depuis le plein écran, qui est au-dessus des onglets).
void rootNavigatorTabPush(Widget page) => pushInTab?.call(page);

/// Fourni par l'écran principal : ouvre une page dans l'onglet affiché.
void Function(Widget page)? pushInTab;

class _Tool extends StatelessWidget {
  final IconData icon;
  final String label;
  final bool on;
  final VoidCallback onTap;
  const _Tool(this.icon, this.label, this.on, this.onTap);

  @override
  Widget build(BuildContext context) => Tooltip(
    message: label,
    child: InkResponse(
      onTap: onTap,
      radius: 26,
      child: Padding(
        padding: const EdgeInsets.all(8),
        child: Stack(clipBehavior: Clip.none, children: [
          Icon(icon, size: 24, color: on ? pal.accent : pal.text.withValues(alpha: 0.85)),
          if (on) Positioned(left: 9, right: 9, bottom: -7,
              child: Container(height: 3, decoration: BoxDecoration(color: pal.accent, shape: BoxShape.circle))),
        ]),
      ),
    ),
  );
}

// ============================================================================ file d'attente
class QueueView extends StatelessWidget {
  const QueueView({super.key});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: player,
    builder: (context, _) {
      final cur = player.current;
      final up = player.upcoming;
      return CustomScrollView(slivers: [
        if (cur != null) ...[
          SliverToBoxAdapter(child: SectionTitle(tr('En cours'))),
          SliverToBoxAdapter(child: TrackTile(cur, ids: [cur.id], index: 0)),
        ],
        SliverToBoxAdapter(child: SectionTitle(up.isEmpty ? tr('Rien à suivre') : trf('À suivre · {}', [up.length]))),
        SliverReorderableList(
          itemCount: up.length,
          onReorderItem: player.moveUpcoming,
          itemBuilder: (context, i) {
            final t = library.get(up[i]);
            return Dismissible(
              key: ValueKey('q$i-${up[i]}'),
              direction: DismissDirection.endToStart,
              background: Container(color: const Color(0xFFFF453A), alignment: Alignment.centerRight,
                  padding: const EdgeInsets.only(right: 20), child: const Icon(Icons.delete_outline_rounded, color: Colors.white)),
              onDismissed: (_) => player.removeFromQueue(player.index + 1 + i),
              child: Material(
                color: Colors.transparent,
                child: InkWell(
                  onTap: () => player.jumpTo(player.index + 1 + i),
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(gap, 6, 8, 6),
                    child: Row(children: [
                      trackCover(t, 44),
                      const SizedBox(width: 12),
                      Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(t?.title ?? '?', maxLines: 1, overflow: TextOverflow.ellipsis,
                            style: TextStyle(fontSize: 15, fontWeight: FontWeight.w500, color: pal.text)),
                        Text(t?.artist ?? '', maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle()),
                      ])),
                      ReorderableDragStartListener(index: i, child: Padding(padding: const EdgeInsets.all(8),
                          child: Icon(Icons.drag_handle_rounded, color: pal.subtext))),
                    ]),
                  ),
                ),
              ),
            );
          },
        ),
        const SliverToBoxAdapter(child: SizedBox(height: 16)),
      ]);
    },
  );
}
