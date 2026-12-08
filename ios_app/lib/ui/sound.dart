// Réglages du son : égaliseur (faders verticaux + préréglages), mode scène (plan de la salle, ta place),
// minuteur de sommeil. Tout s'entend en direct.
import 'dart:async';
import 'dart:math';

import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../audio/effects.dart';
import '../core/i18n.dart';
import 'widgets.dart';

Timer? _applyTimer;

/// Applique les effets au plus toutes les 40 ms pendant un glissement.
void _applySoon() {
  if (_applyTimer?.isActive ?? false) return;
  _applyTimer = Timer(const Duration(milliseconds: 40), player.applyEffects);
}

Widget _sheet(BuildContext context, String title, Widget? trailing, List<Widget> children) => SafeArea(
  child: Padding(
    padding: const EdgeInsets.fromLTRB(gap, 0, gap, 12),
    child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [
        Expanded(child: Text(title, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(20))),
        ?trailing,
      ]),
      if (!player.engine.supportsEffects)
        Padding(padding: const EdgeInsets.only(top: 4),
            child: Text(tr('Effets audibles sur iPhone seulement (aperçu PC)'), style: subStyle(12.5))),
      const SizedBox(height: 10),
      ...children,
    ]),
  ),
);

class _Chips extends StatelessWidget {
  final List<String> items;
  final String selected;
  final ValueChanged<String> onTap;
  const _Chips(this.items, this.selected, this.onTap);

  @override
  Widget build(BuildContext context) => SizedBox(
    height: 36,
    child: ListView.separated(
      scrollDirection: Axis.horizontal,
      itemCount: items.length,
      separatorBuilder: (_, _) => const SizedBox(width: 8),
      itemBuilder: (_, i) {
        final on = items[i] == selected;
        return Material(
          color: on ? pal.accent : pal.text.withValues(alpha: 0.08),
          borderRadius: BorderRadius.circular(18),
          child: InkWell(
            borderRadius: BorderRadius.circular(18),
            onTap: () => onTap(items[i]),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14),
              child: Center(child: Text(tr(items[i]), style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600,
                  color: on ? pal.onAccent : pal.text))),
            ),
          ),
        );
      },
    ),
  );
}

// ============================================================================ égaliseur
Future<void> showEq(BuildContext context) => showModalBottomSheet<void>(
  context: context, useRootNavigator: true, isScrollControlled: true, showDragHandle: true,
  builder: (_) => const _EqSheet(),
);

class _EqSheet extends StatefulWidget {
  const _EqSheet();
  @override
  State<_EqSheet> createState() => _EqSheetState();
}

class _EqSheetState extends State<_EqSheet> {
  Map<String, dynamic> get eq => Map<String, dynamic>.from(settings['eq'] as Map);
  List<double> get gains => (eq['gains'] as List).map((e) => (e as num).toDouble()).toList();

  void _set(Map<String, dynamic> v, {bool save = true}) {
    settings.set('eq', v, save: save);
    _applySoon();
    setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final e = eq, g = gains;
    final on = e['on'] == true;
    return _sheet(context, tr('Égaliseur'), Switch(value: on, onChanged: (v) => _set({...e, 'on': v})), [
      _Chips([...eqPresets.keys, customPreset], e['preset'] as String? ?? customPreset, (name) {
        if (name == customPreset) return;
        _set({...e, 'on': true, 'preset': name, 'gains': List<double>.from(eqPresets[name]!)});
      }),
      const SizedBox(height: 14),
      AnimatedOpacity(
        opacity: on ? 1 : 0.45,
        duration: const Duration(milliseconds: 200),
        child: SizedBox(
          height: 250,
          child: Row(children: [
            for (var i = 0; i < eqBands.length; i++)
              Expanded(child: _Fader(
                value: g[i],
                label: _hz(eqBands[i].$1),
                onChanged: (v) {
                  final ng = List<double>.from(g)..[i] = double.parse(v.toStringAsFixed(1));
                  _set({...e, 'on': true, 'gains': ng, 'preset': customPreset}, save: false);
                },
                onEnd: () => settings.save(),
              )),
          ]),
        ),
      ),
      const SizedBox(height: 8),
      Text(tr('Un préampli automatique et un limiteur évitent la saturation quand on monte les basses.'),
          style: subStyle(12.5)),
    ]);
  }
}

String _hz(int f) => f >= 1000 ? '${(f / 1000).toStringAsFixed(f % 1000 == 0 ? 0 : 1).replaceAll('.', ',')} k' : '$f';

/// Fader vertical : glisser vers le haut / bas (±12 dB), double-toucher = 0.
class _Fader extends StatelessWidget {
  final double value;
  final String label;
  final ValueChanged<double> onChanged;
  final VoidCallback onEnd;
  const _Fader({required this.value, required this.label, required this.onChanged, required this.onEnd});

  @override
  Widget build(BuildContext context) => Column(children: [
    SizedBox(height: 18, child: FittedBox(child: Text('${value > 0 ? '+' : ''}${value.toStringAsFixed(1)}',
        style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: value == 0 ? pal.subtext : pal.accent)))),
    const SizedBox(height: 6),
    Expanded(child: LayoutBuilder(builder: (context, c) {
      final h = c.maxHeight;
      double toValue(double y) => ((1 - (y / h)) * 2 - 1).clamp(-1.0, 1.0) * eqRange;
      return GestureDetector(
        behavior: HitTestBehavior.opaque,
        onVerticalDragStart: (d) => onChanged(toValue(d.localPosition.dy)),
        onVerticalDragUpdate: (d) => onChanged(toValue(d.localPosition.dy)),
        onVerticalDragEnd: (_) => onEnd(),
        onTapUp: (d) {
          onChanged(toValue(d.localPosition.dy));
          onEnd();
        },
        onDoubleTap: () {
          onChanged(0);
          onEnd();
        },
        child: CustomPaint(size: Size(c.maxWidth, h), painter: _FaderPainter(value / eqRange)),
      );
    })),
    const SizedBox(height: 6),
    SizedBox(height: 16, child: FittedBox(child: Text(label, style: subStyle(12)))),
  ]);
}

class _FaderPainter extends CustomPainter {
  final double v;   // -1..1
  _FaderPainter(this.v);

  @override
  void paint(Canvas canvas, Size s) {
    final p = pal;
    final cx = s.width / 2, mid = s.height / 2;
    final track = Paint()..color = p.text.withValues(alpha: 0.12)..strokeWidth = 4..strokeCap = StrokeCap.round;
    canvas.drawLine(Offset(cx, 6), Offset(cx, s.height - 6), track);
    canvas.drawLine(Offset(cx - 7, mid), Offset(cx + 7, mid), Paint()..color = p.text.withValues(alpha: 0.25)..strokeWidth = 1);
    final y = mid - v * (mid - 6);
    canvas.drawLine(Offset(cx, mid), Offset(cx, y), Paint()..color = p.accent..strokeWidth = 4..strokeCap = StrokeCap.round);
    canvas.drawCircle(Offset(cx, y), 9, Paint()..color = Colors.white);
    canvas.drawCircle(Offset(cx, y), 9, Paint()..color = Colors.black.withValues(alpha: 0.12)..style = PaintingStyle.stroke);
  }

  @override
  bool shouldRepaint(_FaderPainter o) => o.v != v;
}

// ============================================================================ mode scène
Future<void> showStage(BuildContext context) => showModalBottomSheet<void>(
  context: context, useRootNavigator: true, isScrollControlled: true, showDragHandle: true,
  builder: (_) => const _StageSheet(),
);

class _StageSheet extends StatefulWidget {
  const _StageSheet();
  @override
  State<_StageSheet> createState() => _StageSheetState();
}

class _StageSheetState extends State<_StageSheet> {
  Map<String, dynamic> get st => Map<String, dynamic>.from(settings['stage'] as Map);

  void _set(Map<String, dynamic> v, {bool save = true}) {
    settings.set('stage', v, save: save);
    _applySoon();
    setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final s = st;
    final on = s['on'] == true;
    final name = venues.containsKey(s['venue']) ? s['venue'] as String : defaultVenue;
    final v = venues[name]!;
    final pos = (s['pos'] as List).map((e) => (e as num).toDouble()).toList();
    return _sheet(context, tr('Mode scène'), Switch(value: on, onChanged: (x) => _set({...s, 'on': x})), [
      _Chips(venues.keys.toList(), name, (n) => _set({...s, 'on': true, 'venue': n})),
      const SizedBox(height: 14),
      LayoutBuilder(builder: (context, c) {
        final w = c.maxWidth;
        final h = min(300.0, w * (v.d / v.w).clamp(0.9, 1.5));
        void move(Offset o) {
          final u = ((o.dx / w) * 2 - 1).clamp(-1.0, 1.0);
          final depth = ((o.dy - h * 0.16) / (h * 0.8)).clamp(0.0, 1.0);
          _set({...s, 'on': true, 'pos': [double.parse(u.toStringAsFixed(3)), double.parse(depth.toStringAsFixed(3))]},
              save: false);
        }
        return GestureDetector(
          onPanStart: (d) => move(d.localPosition),
          onPanUpdate: (d) => move(d.localPosition),
          onPanEnd: (_) => settings.save(),
          onTapUp: (d) {
            move(d.localPosition);
            settings.save();
          },
          child: AnimatedOpacity(
            opacity: on ? 1 : 0.5,
            duration: const Duration(milliseconds: 200),
            child: CustomPaint(size: Size(w, h), painter: _VenuePainter(v, pos[0], pos[1])),
          ),
        );
      }),
      const SizedBox(height: 10),
      Text(describeSpot(v, pos[0], pos[1]), style: titleStyle(15, w: FontWeight.w600)),
      const SizedBox(height: 2),
      Text(tr('Touche ou glisse dans la salle pour choisir ta place.'), style: subStyle(12.5)),
    ]);
  }
}

class _VenuePainter extends CustomPainter {
  final Venue v;
  final double u, depth;
  _VenuePainter(this.v, this.u, this.depth);

  @override
  void paint(Canvas canvas, Size s) {
    final p = pal;
    final floor = RRect.fromRectAndRadius(Offset.zero & s, const Radius.circular(14));
    canvas.drawRRect(floor, Paint()..color = p.text.withValues(alpha: v.outdoor ? 0.05 : 0.07));
    // scène + sonos
    final stageH = s.height * 0.11;
    final stage = RRect.fromRectAndRadius(Rect.fromLTWH(s.width * 0.18, 6, s.width * 0.64, stageH), const Radius.circular(6));
    canvas.drawRRect(stage, Paint()..color = p.accent.withValues(alpha: 0.85));
    final paX = (v.pa / v.w) * s.width;
    for (final x in [s.width / 2 - paX, s.width / 2 + paX]) {
      canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromCenter(center: Offset(x.clamp(10, s.width - 10), stageH + 14),
          width: 12, height: 16), const Radius.circular(3)), Paint()..color = p.text.withValues(alpha: 0.7));
    }
    // public (points) + rangées
    final dot = Paint()..color = p.text.withValues(alpha: 0.10);
    for (var y = s.height * 0.2; y < s.height - 8; y += 18) {
      for (var x = 12.0; x < s.width - 8; x += 18) {
        canvas.drawCircle(Offset(x, y), 2, dot);
      }
    }
    // toi
    final me = Offset((u + 1) / 2 * s.width, s.height * 0.16 + depth * s.height * 0.8);
    canvas.drawCircle(me, 16, Paint()..color = p.accent.withValues(alpha: 0.22));
    canvas.drawCircle(me, 8, Paint()..color = p.accent);
    canvas.drawCircle(me, 8, Paint()..color = Colors.white..style = PaintingStyle.stroke..strokeWidth = 2);
  }

  @override
  bool shouldRepaint(_VenuePainter o) => o.u != u || o.depth != depth || o.v != v;
}

// ============================================================================ minuteur de sommeil
Future<void> showSleep(BuildContext context) {
  final left = player.sleepAt?.difference(DateTime.now());
  return showActions(context,
    header: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(tr('Minuteur de sommeil'), style: titleStyle(18)),
      if (left != null && !left.isNegative)
        Text(trf('Pause dans {} min', [left.inMinutes + 1]), style: subStyle(13.5)),
    ]),
    actions: [
      for (final m in [10, 15, 30, 45, 60, 90])
        SheetAction(Icons.bedtime_outlined, trf('{} minutes', [m]), () {
          player.setSleep(m);
          toast(trf('Pause dans {} minutes', [m]));
        }),
      if (player.sleepAt != null)
        SheetAction(Icons.close_rounded, tr('Désactiver le minuteur'), () => player.setSleep(null), danger: true),
    ],
  );
}
