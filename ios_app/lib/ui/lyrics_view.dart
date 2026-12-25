// Paroles karaoké : la ligne en cours suit la musique, mot par mot. Toucher une ligne = y aller.
// Décalage réglable, « Caler » pour synchroniser soi-même des paroles non minutées, « Coller » pour les ajouter.
import 'package:flutter/scheduler.dart';
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../core/library.dart';
import '../services/lyrics.dart';
import 'widgets.dart';

class LyricsView extends StatefulWidget {
  final Track track;
  const LyricsView(this.track, {super.key});
  @override
  State<LyricsView> createState() => _LyricsViewState();
}

class _LyricsViewState extends State<LyricsView> with SingleTickerProviderStateMixin {
  Map<String, dynamic> data = {};
  bool loading = true, failed = false;
  List<LyricLine> lines = [];
  bool synced = false;
  double offset = 0;

  // position « lissée » : la dernière position reçue + le temps écoulé depuis (60 images/s)
  final smooth = ValueNotifier<double>(0);
  double _lastPos = 0;
  Duration _lastAt = Duration.zero, _now = Duration.zero;
  late final Ticker _ticker;
  int current = -1;
  List<GlobalKey> keys = [];
  DateTime _manualUntil = DateTime(0);
  final _scroll = ScrollController();

  // caler (synchroniser soi-même)
  bool tapping = false;
  List<double> stamps = [];

  Track get t => widget.track;

  @override
  void initState() {
    super.initState();
    _ticker = createTicker(_tick)..start();
    player.position.addListener(_onPos);
    _onPos();
    _load();
  }

  @override
  void dispose() {
    _ticker.dispose();
    player.position.removeListener(_onPos);
    _scroll.dispose();
    smooth.dispose();
    super.dispose();
  }

  void _onPos() {
    _lastPos = player.position.value;
    _lastAt = _now;
  }

  void _tick(Duration now) {
    _now = now;
    final est = player.playing ? _lastPos + (now - _lastAt).inMicroseconds / 1e6 : _lastPos;
    final v = est - offset;
    smooth.value = v;
    if (!synced || tapping) return;
    var i = -1;
    for (var k = 0; k < lines.length; k++) {
      if (lines[k].start <= v + 0.05) {
        i = k;
      } else {
        break;
      }
    }
    if (i != current) {
      setState(() => current = i);
      _follow();
    }
  }

  void _follow() {
    if (DateTime.now().isBefore(_manualUntil) || current < 0 || current >= keys.length) return;
    final ctx = keys[current].currentContext;
    if (ctx != null) {
      Scrollable.ensureVisible(ctx, alignment: 0.32, duration: const Duration(milliseconds: 420), curve: Curves.easeOutCubic);
    } else if (_scroll.hasClients) {
      // ligne pas encore construite : on s'en approche, la suite se cale à l'image suivante
      final frac = current / (lines.length.clamp(1, 1 << 30));
      _scroll.jumpTo((_scroll.position.maxScrollExtent * frac).clamp(0, _scroll.position.maxScrollExtent));
    }
  }

  Future<void> _load({bool force = false}) async {
    setState(() {
      loading = true;
      failed = false;
    });
    try {
      data = await loadLyrics(t, library, force: force);
    } catch (_) {
      data = cachedLyrics(t.id) ?? {};
      failed = data.isEmpty;
    }
    if (!mounted) return;
    _parse();
    setState(() => loading = false);
  }

  void _parse() {
    offset = ((data['_offset'] ?? 0) as num).toDouble();
    final s = data['syncedLyrics'] as String?;
    if (s != null && s.trim().isNotEmpty) {
      lines = parseLrc(s, trackDuration: player.duration > 0 ? player.duration : t.duration,
          lyricsDuration: ((data['duration'] ?? 0) as num).toDouble(), title: t.title, rescale: data['_rescale'] == true);
      synced = lines.isNotEmpty;
    } else {
      lines = plainLines(data['plainLyrics'] as String?);
      synced = false;
    }
    keys = List.generate(lines.length, (_) => GlobalKey());
    current = -1;
  }

  void _save() {
    saveLyrics(t.id, data);
    _parse();
    setState(() {});
  }

  void _shift(double d) {
    data['_offset'] = double.parse((offset + d).toStringAsFixed(2));
    _save();
  }

  Future<void> _paste() async {
    final text = await askText(context, tr('Coller les paroles'), lines: 8, ok: 'Enregistrer',
        hint: tr('Paroles (avec ou sans minutage [00:12.34])'));
    if (text == null || text.trim().isEmpty) return;
    final timed = RegExp(r'\[\d+:\d+').hasMatch(text);
    data = {
      if (timed) 'syncedLyrics': text.trim(),
      'plainLyrics': text.replaceAll(RegExp(r'\[[^\]]*\]'), '').trim(),
      'duration': t.duration,
      'source': 'manuel',
    };
    _save();
  }

  // ---------------------------------------------------------------- caler
  void _startTapping() {
    if (lines.isEmpty) return;
    setState(() {
      tapping = true;
      stamps = [];
    });
    player.seek(0);
    if (!player.playing) player.toggle();
  }

  void _stamp() {
    stamps.add(double.parse(smooth.value.toStringAsFixed(2)));
    if (stamps.length >= lines.length) {
      _finishTapping();
    } else {
      setState(() {});
      final ctx = keys[stamps.length].currentContext;
      if (ctx != null) Scrollable.ensureVisible(ctx, alignment: 0.32, duration: const Duration(milliseconds: 300));
    }
  }

  void _finishTapping() {
    final buf = StringBuffer();
    for (var i = 0; i < stamps.length; i++) {
      buf.writeln('${lrcStamp(stamps[i])}${lines[i].text}');
    }
    data = {
      'syncedLyrics': buf.toString().trim(),
      'plainLyrics': lines.map((l) => l.text).join('\n'),
      'duration': player.duration > 0 ? player.duration : t.duration,
      'source': 'calé à la main',
    };
    tapping = false;
    _save();
    toast(tr('Paroles calées et enregistrées'));
  }

  // ---------------------------------------------------------------- affichage
  @override
  Widget build(BuildContext context) {
    final p = pal;
    if (loading) {
      return Center(child: CircularProgressIndicator(strokeWidth: 2, color: p.accent));
    }
    if (data['instrumental'] == true) {
      return Center(child: Text(tr('Instrumental'), style: titleStyle(22)));
    }
    if (lines.isEmpty) {
      return Center(child: SingleChildScrollView(child: EmptyNote(Icons.lyrics_rounded,
          failed ? tr('Pas de connexion pour chercher les paroles.') : tr('Pas de paroles trouvées pour ce son.'),
          action: Wrap(spacing: 10, runSpacing: 10, alignment: WrapAlignment.center, children: [
            PillButton(tr('Chercher encore'), icon: Icons.refresh_rounded, onTap: () => _load(force: true)),
            PillButton(tr('Coller'), icon: Icons.content_paste_rounded, onTap: _paste),
          ]))));
    }
    return Column(children: [
      Expanded(child: NotificationListener<UserScrollNotification>(
        onNotification: (_) {
          _manualUntil = DateTime.now().add(const Duration(seconds: 4));
          return false;
        },
        child: ShaderMask(
          shaderCallback: (r) => const LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
              colors: [Colors.transparent, Colors.black, Colors.black, Colors.transparent], stops: [0, 0.08, 0.88, 1])
              .createShader(r),
          blendMode: BlendMode.dstIn,
          child: ListView.builder(
            controller: _scroll,
            padding: const EdgeInsets.fromLTRB(24, 40, 24, 200),
            itemCount: lines.length,
            itemBuilder: (context, i) => _line(i),
          ),
        ),
      )),
      _bar(),
    ]);
  }

  Widget _line(int i) {
    final p = pal;
    final ln = lines[i];
    final isCur = tapping ? i == stamps.length : (synced && i == current);
    final past = tapping ? i < stamps.length : (synced && i < current);
    final dim = p.text.withValues(alpha: synced || tapping ? 0.32 : 0.85);
    final style = TextStyle(fontSize: ln.dots ? 24 : 28, fontWeight: FontWeight.w800, height: 1.22, letterSpacing: -0.4,
        shadows: isCur && p.dark ? const [Shadow(color: Color(0x80FFFFFF), blurRadius: 18)] : null);
    Widget text;
    if (isCur && synced && !tapping && ln.words.isNotEmpty) {
      text = ValueListenableBuilder<double>(
        valueListenable: smooth,
        builder: (_, v, _) => Text.rich(TextSpan(style: style, children: [
          for (final w in ln.words)
            TextSpan(text: w.text, style: TextStyle(color: Color.lerp(dim, p.text,
                ((v - w.start) / ((w.end - w.start).clamp(0.05, 10))).clamp(0.0, 1.0)))),
        ])),
      );
    } else {
      text = Text(ln.text, style: style.copyWith(color: isCur ? p.text : (past ? p.text.withValues(alpha: 0.45) : dim)));
    }
    return Padding(
      key: keys[i],
      padding: const EdgeInsets.symmetric(vertical: 9),
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: synced && !tapping ? () {
          _manualUntil = DateTime(0);
          player.seek((ln.start + offset).clamp(0, double.infinity));
        } : null,
        child: AnimatedScale(
          scale: isCur ? 1 : 0.92,
          alignment: Alignment.centerLeft,
          duration: const Duration(milliseconds: 320),
          curve: Curves.easeOutCubic,
          child: text,
        ),
      ),
    );
  }

  Widget _bar() {
    final p = pal;
    if (tapping) {
      return Padding(
        padding: const EdgeInsets.fromLTRB(gap, 6, gap, 4),
        child: Row(children: [
          RoundIcon(Icons.close_rounded, tooltip: tr('Annuler'), onTap: () => setState(() {
            tapping = false;
            stamps = [];
          })),
          RoundIcon(Icons.undo_rounded, tooltip: tr('Retour'), onTap: stamps.isEmpty ? null : () {
            setState(() => stamps.removeLast());
            player.seek(stamps.isEmpty ? 0.0 : stamps.last);
          }),
          const SizedBox(width: 8),
          Expanded(child: SizedBox(height: 46, child: FilledButton(
            style: FilledButton.styleFrom(backgroundColor: p.accent, foregroundColor: p.onAccent,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(23))),
            onPressed: _stamp,
            child: Text(trf('Ligne {} / {}', [stamps.length + 1, lines.length]),
                style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
          ))),
        ]),
      );
    }
    return Padding(
      padding: const EdgeInsets.fromLTRB(8, 2, 8, 0),
      child: Row(children: [
        if (synced) ...[
          RoundIcon(Icons.remove_rounded, size: 20, tooltip: tr('Paroles plus tôt'), onTap: () => _shift(-0.25)),
          Text('${offset >= 0 ? '+' : ''}${offset.toStringAsFixed(2)} s', style: subStyle(12.5)),
          RoundIcon(Icons.add_rounded, size: 20, tooltip: tr('Paroles plus tard'), onTap: () => _shift(0.25)),
        ] else
          Expanded(child: Padding(padding: const EdgeInsets.only(left: 10),
              child: Text(tr('Paroles sans minutage'), maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle(12.5)))),
        if (synced) const Spacer(),
        TextButton(onPressed: _startTapping, child: Text(tr('Caler'), style: TextStyle(color: p.accent))),
        PopupMenuButton<int>(
          icon: Icon(Icons.more_horiz_rounded, color: p.text),
          color: p.panel,
          onSelected: (v) {
            if (v == 0) _load(force: true);
            if (v == 1) _paste();
          },
          itemBuilder: (_) => [
            PopupMenuItem(value: 0, child: Text(tr('Chercher d\'autres paroles'), style: TextStyle(color: p.text))),
            PopupMenuItem(value: 1, child: Text(tr('Coller les paroles'), style: TextStyle(color: p.text))),
          ],
        ),
      ]),
    );
  }
}
