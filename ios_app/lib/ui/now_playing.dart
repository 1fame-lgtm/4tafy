// Lecteur plein écran : pochette / paroles karaoké / file d'attente, barre de lecture, commandes, outils du son.
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../audio/player.dart';
import '../core/i18n.dart';
import '../core/norm.dart';
import 'artist.dart';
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
      return Scaffold(
        body: DecoratedBox(
          decoration: BoxDecoration(gradient: LinearGradient(
            begin: Alignment.topCenter, end: Alignment.center,
            colors: [Color.alphaBlend(p.accent.withValues(alpha: 0.16), p.bg), p.bg],
          )),
          child: SafeArea(
            child: Column(children: [
              // ------------------------------------------------ barre du haut (glisser vers le bas = fermer)
              GestureDetector(
                behavior: HitTestBehavior.opaque,
                onVerticalDragEnd: (d) {
                  if ((d.primaryVelocity ?? 0) > 300) Navigator.of(context).pop();
                },
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(6, 2, 6, 0),
                  child: Row(children: [
                    RoundIcon(Icons.keyboard_arrow_down_rounded, size: 30, onTap: () => Navigator.of(context).pop()),
                    Expanded(child: Column(children: [
                      Text(tr('EN LECTURE'), style: TextStyle(fontSize: 11, letterSpacing: 1.2, color: p.subtext,
                          fontWeight: FontWeight.w600)),
                      if (ctx.isNotEmpty)
                        Text(ctx, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(13.5, w: FontWeight.w600)),
                    ])),
                    RoundIcon(Icons.more_horiz_rounded, onTap: () => showTrackMenu(context, t)),
                  ]),
                ),
              ),
              // ------------------------------------------------ pochette / paroles / file
              Expanded(child: AnimatedSwitcher(
                duration: const Duration(milliseconds: 220),
                child: switch (mode) {
                  _Mode.lyrics => LyricsView(t, key: ValueKey('ly${t.id}')),
                  _Mode.queue => const QueueView(key: ValueKey('queue')),
                  _Mode.cover => GestureDetector(
                    key: const ValueKey('cover'),
                    behavior: HitTestBehavior.opaque,
                    onVerticalDragEnd: (d) {
                      if ((d.primaryVelocity ?? 0) > 300) Navigator.of(context).pop();
                    },
                    onHorizontalDragEnd: (d) {
                      final v = d.primaryVelocity ?? 0;
                      if (v < -300) player.next();
                      if (v > 300) player.prev();
                    },
                    child: Center(child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 16),
                      child: LayoutBuilder(builder: (context, c) {
                        final s = c.biggest.shortestSide;
                        return AnimatedScale(
                          scale: player.playing ? 1 : 0.9,
                          duration: const Duration(milliseconds: 300),
                          curve: Curves.easeOutCubic,
                          child: Container(
                            decoration: BoxDecoration(borderRadius: BorderRadius.circular(12), boxShadow: [
                              BoxShadow(color: Colors.black.withValues(alpha: 0.35), blurRadius: 30, offset: const Offset(0, 12)),
                            ]),
                            child: trackCover(t, s, radius: 12),
                          ),
                        );
                      }),
                    )),
                  ),
                },
              )),
              // ------------------------------------------------ titre
              Padding(
                padding: const EdgeInsets.fromLTRB(24, 8, 12, 0),
                child: Row(children: [
                  Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(t.title, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(21)),
                    const SizedBox(height: 2),
                    GestureDetector(
                      onTap: mainArtist.isEmpty ? null : () {
                        Navigator.of(context).pop();
                        rootNavigatorTabPush(ArtistPage(mainArtist));
                      },
                      child: Text(t.artist.isEmpty ? tr('Artiste inconnu') : t.artist, maxLines: 1,
                          overflow: TextOverflow.ellipsis, style: subStyle(16)),
                    ),
                  ])),
                  RoundIcon(t.liked ? Icons.favorite_rounded : Icons.favorite_border_rounded, size: 26,
                      color: t.liked ? p.accent : p.text, onTap: () => library.toggleLike(t.id)),
                ]),
              ),
              if (player.error != null)
                Padding(padding: const EdgeInsets.fromLTRB(24, 4, 24, 0),
                    child: Text(player.error!, maxLines: 2, overflow: TextOverflow.ellipsis,
                        style: const TextStyle(color: Color(0xFFFF453A), fontSize: 13))),
              // ------------------------------------------------ barre de lecture
              ValueListenableBuilder<double>(
                valueListenable: player.position,
                builder: (context, pos, _) {
                  final dur = player.duration > 0 ? player.duration : t.duration;
                  final v = (drag ?? pos).clamp(0.0, dur > 0 ? dur : 1.0);
                  return Padding(
                    padding: const EdgeInsets.fromLTRB(10, 4, 10, 0),
                    child: Column(children: [
                      SliderTheme(
                        data: SliderTheme.of(context).copyWith(
                          trackHeight: 4,
                          thumbShape: RoundSliderThumbShape(enabledThumbRadius: drag != null ? 8 : 5),
                          overlayShape: SliderComponentShape.noOverlay,
                        ),
                        child: Slider(
                          value: v.toDouble(),
                          max: dur > 0 ? dur : 1,
                          onChanged: dur > 0 ? (x) => setState(() => drag = x) : null,
                          onChangeEnd: (x) async {
                            await player.seek(x);
                            setState(() => drag = null);
                          },
                        ),
                      ),
                      Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 14),
                        child: Row(children: [
                          Text(fmtTime(v), style: subStyle(12)),
                          const Spacer(),
                          Text('-${fmtTime((dur - v).clamp(0, dur))}', style: subStyle(12)),
                        ]),
                      ),
                    ]),
                  );
                },
              ),
              // ------------------------------------------------ commandes
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 4),
                child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                  RoundIcon(Icons.shuffle_rounded, color: player.shuffle ? p.accent : p.text,
                      onTap: () => player.setShuffle(!player.shuffle), tooltip: tr('Aléatoire')),
                  RoundIcon(Icons.skip_previous_rounded, size: 40, onTap: player.prev),
                  SizedBox(
                    width: 68, height: 68,
                    child: Material(
                      color: p.accent,
                      shape: const CircleBorder(),
                      child: InkWell(
                        customBorder: const CircleBorder(),
                        onTap: player.toggle,
                        child: Icon(player.playing ? Icons.pause_rounded : Icons.play_arrow_rounded, size: 40, color: p.onAccent),
                      ),
                    ),
                  ),
                  RoundIcon(Icons.skip_next_rounded, size: 40, onTap: player.next),
                  RoundIcon(player.repeat == repeatOne ? Icons.repeat_one_rounded : Icons.repeat_rounded,
                      color: player.repeat == repeatOff ? p.text : p.accent, onTap: player.cycleRepeat, tooltip: tr('Répéter')),
                ]),
              ),
              // ------------------------------------------------ outils
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 2, 12, 6),
                child: Row(mainAxisAlignment: MainAxisAlignment.spaceAround, children: [
                  _Tool(Icons.tune_rounded, tr('Égaliseur'), eqOn, () => showEq(context)),
                  _Tool(Icons.stadium_rounded, tr('Scène'), stageOn, () => showStage(context)),
                  _Tool(Icons.auto_awesome_rounded, tr('Studio'), t.version != null, () => openStudio(context, t)),
                  _Tool(Icons.lyrics_rounded, tr('Paroles'), mode == _Mode.lyrics, () => _toggle(_Mode.lyrics)),
                  _Tool(Icons.queue_music_rounded, tr('File'), mode == _Mode.queue, () => _toggle(_Mode.queue)),
                  _Tool(Icons.bedtime_rounded, tr('Minuteur'), player.sleepAt != null, () => showSleep(context)),
                ]),
              ),
            ]),
          ),
        ),
      );
    },
  );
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
