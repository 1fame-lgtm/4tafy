// Couleurs de la pochette et mouvement : fond vivant, barre de lecture liquide, appui qui s'enfonce, en-têtes qui se
// replient. Tout s'arrête quand la musique est en pause ou si l'iPhone demande de réduire les animations.
import 'dart:io';
import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../core/norm.dart';
import 'widgets.dart';

// ============================================================================ couleurs
final _colors = <String, List<Color>>{};
final _pending = <String, Future<List<Color>>>{};

const _grey = [Color(0xFF3A3F4B), Color(0xFF5B6272), Color(0xFF2B2F39), Color(0xFF454B58)];

/// Quatre couleurs dominantes de la pochette, un peu avivées (gardées en mémoire).
Future<List<Color>> coverColors(String path) {
  final got = _colors[path];
  if (got != null) return Future.value(got);
  return _pending.putIfAbsent(path, () async {
    var out = _grey;
    try {
      final codec = await ui.instantiateImageCodec(await File(path).readAsBytes(), targetWidth: 24, targetHeight: 24);
      final img = (await codec.getNextFrame()).image;
      final px = (await img.toByteData())!.buffer.asUint8List();
      final w = List.filled(18, 0.0), s = List.filled(18, 0.0), v = List.filled(18, 0.0), h = List.filled(18, 0.0);
      for (var i = 0; i + 3 < px.length; i += 4) {
        final c = HSVColor.fromColor(Color.fromARGB(255, px[i], px[i + 1], px[i + 2]));
        if (c.saturation < 0.14 || c.value < 0.12) continue;
        final k = (c.hue / 20).floor() % 18, p = c.saturation * c.value;
        w[k] += p;
        h[k] += c.hue * p;
        s[k] += c.saturation * p;
        v[k] += c.value * p;
      }
      final keys = [for (var k = 0; k < 18; k++) if (w[k] > 3) k]..sort((a, b) => w[b].compareTo(w[a]));
      if (keys.isNotEmpty) {
        out = [
          for (final k in keys.take(4))
            HSVColor.fromAHSV(1, h[k] / w[k], (s[k] / w[k] * 1.2).clamp(0.35, 0.92), (v[k] / w[k]).clamp(0.45, 0.82)).toColor(),
        ];
        for (var i = 0; out.length < 4; i++) {        // pochette d'une seule couleur : ses teintes voisines
          final c = HSVColor.fromColor(out[i]);
          out.add(c.withHue((c.hue + 24) % 360).withValue(c.value * 0.72).toColor());
        }
      }
    } catch (_) {}
    _pending.remove(path);
    return _colors[path] = out;
  });
}

bool stillMotion(BuildContext context) => MediaQuery.maybeDisableAnimationsOf(context) ?? false;

/// Fond aux couleurs d'une pochette : quatre taches douces. Sombre avec un thème sombre, pastel avec un thème clair,
/// pour que le texte du thème reste toujours lisible. [live] : les taches dérivent pendant la lecture.
class CoverMesh extends StatefulWidget {
  final String path;
  final Widget? child;
  final bool live;
  final double strength;
  const CoverMesh(this.path, {super.key, this.child, this.live = false, this.strength = 1});
  @override
  State<CoverMesh> createState() => _CoverMeshState();
}

class _CoverMeshState extends State<CoverMesh> with TickerProviderStateMixin {
  late final _mix = AnimationController(vsync: this, duration: const Duration(milliseconds: 900), value: 1);
  late final _drift = AnimationController(vsync: this, duration: const Duration(seconds: 48));
  List<Color> _from = _grey, _to = _grey;

  @override
  void initState() {
    super.initState();
    _from = _to = _colors[widget.path] ?? _grey;
    _load(first: true);
    player.addListener(_sync);
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _sync();
  }

  @override
  void didUpdateWidget(CoverMesh old) {
    super.didUpdateWidget(old);
    if (old.path != widget.path) _load();
    _sync();
  }

  Future<void> _load({bool first = false}) async {
    if (widget.path.isEmpty) return;
    final path = widget.path, known = _colors.containsKey(path);
    final c = await coverColors(path);
    if (!mounted || path != widget.path || identical(c, _to)) return;
    setState(() {
      _from = _now();
      _to = c;
    });
    if (first && known) {
      _mix.value = 1;
    } else {
      _mix.forward(from: 0);
    }
  }

  List<Color> _now() => [for (var i = 0; i < 4; i++) Color.lerp(_from[i], _to[i], Curves.easeInOut.transform(_mix.value))!];

  void _sync() {
    if (!mounted) return;
    final run = widget.live && player.playing && !stillMotion(context);
    if (run && !_drift.isAnimating) _drift.repeat();
    if (!run && _drift.isAnimating) _drift.stop();
  }

  @override
  void dispose() {
    player.removeListener(_sync);
    _mix.dispose();
    _drift.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => RepaintBoundary(
    child: AnimatedBuilder(
      animation: Listenable.merge([_mix, _drift]),
      builder: (_, child) => CustomPaint(painter: _MeshPainter(_now(), _drift.value, pal.bg, pal.dark, widget.strength),
          child: child),
      child: widget.child,
    ),
  );
}

class _MeshPainter extends CustomPainter {
  final List<Color> cols;
  final double phase, strength;
  final Color bg;
  final bool dark;
  _MeshPainter(this.cols, this.phase, this.bg, this.dark, this.strength);

  static const _spots = [(0.15, 0.12, 0.85), (0.92, 0.22, 0.75), (0.80, 0.95, 0.85), (0.10, 0.90, 0.70)];

  @override
  void paint(Canvas canvas, Size size) {
    final r = Offset.zero & size;
    canvas.clipRect(r);
    canvas.drawRect(r, Paint()..color = bg);
    canvas.drawRect(r, Paint()..color = cols[0].withValues(alpha: 0.45 * strength));
    final a = phase * 2 * math.pi, reach = math.max(size.width, size.height);
    for (var i = 0; i < 4; i++) {
      final (x, y, k) = _spots[i];
      final c = Offset(size.width * (x + 0.10 * math.sin(a * (1 + i % 2) + i * 1.9)),
          size.height * (y + 0.08 * math.cos(a * (2 - i % 2) + i * 1.3)));
      final col = cols[(i + 1) % 4];
      canvas.drawRect(r, Paint()..shader = ui.Gradient.radial(c, reach * k, [
        col.withValues(alpha: 0.78 * strength), col.withValues(alpha: 0.28 * strength), col.withValues(alpha: 0),
      ], [0, 0.45, 1]));
    }
    canvas.drawRect(r, Paint()..color = dark ? Colors.black.withValues(alpha: 0.42) : Colors.white.withValues(alpha: 0.66));
  }

  @override
  bool shouldRepaint(_MeshPainter o) => o.phase != phase || o.bg != bg || o.cols.indexed.any((e) => e.$2 != cols[e.$1]);
}

// ============================================================================ appui
/// Le contenu s'enfonce un peu sous le doigt.
class Press extends StatefulWidget {
  final Widget child;
  final VoidCallback? onTap, onLong;
  final String? label;
  const Press({super.key, required this.child, this.onTap, this.onLong, this.label});
  @override
  State<Press> createState() => _PressState();
}

class _PressState extends State<Press> {
  bool down = false;

  void _set(bool v) {
    if (down != v && mounted) setState(() => down = v);
  }

  @override
  Widget build(BuildContext context) => Semantics(
    button: widget.onTap != null,
    label: widget.label,
    child: GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: widget.onTap,
      onLongPress: widget.onLong,
      onTapDown: (_) => _set(true),
      onTapUp: (_) => _set(false),
      onTapCancel: () => _set(false),
      child: AnimatedScale(scale: down ? 0.95 : 1, duration: const Duration(milliseconds: 130), curve: Curves.easeOut,
          child: widget.child),
    ),
  );
}

// ============================================================================ barre de lecture liquide
/// La partie écoutée ondule pendant la lecture et s'aplatit en pause ou sous le doigt.
class WaveBar extends StatefulWidget {
  final double value, max;
  final bool playing;
  final ValueChanged<double>? onChanged, onEnd;
  const WaveBar({super.key, required this.value, required this.max, required this.playing, this.onChanged, this.onEnd});
  @override
  State<WaveBar> createState() => _WaveBarState();
}

class _WaveBarState extends State<WaveBar> with TickerProviderStateMixin {
  late final _amp = AnimationController(vsync: this, duration: const Duration(milliseconds: 450));
  late final _flow = AnimationController(vsync: this, duration: const Duration(milliseconds: 1900));
  bool drag = false;
  double _last = 0;                 // dernier point touché (la barre n'est pas toujours redessinée avant le lever du doigt)

  void _move(double v) => widget.onChanged?.call(_last = v);

  void _sync() {
    final on = widget.playing && !drag && !stillMotion(context);
    if (on) {
      if (!_flow.isAnimating) _flow.repeat();
      _amp.forward();
    } else {
      _amp.reverse().whenComplete(() {
        if (mounted && _amp.value == 0) _flow.stop();
      });
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _sync();
  }

  @override
  void didUpdateWidget(WaveBar old) {
    super.didUpdateWidget(old);
    if (old.playing != widget.playing) _sync();
  }

  @override
  void dispose() {
    _amp.dispose();
    _flow.dispose();
    super.dispose();
  }

  double _at(double x, double w) => ((x - 8) / (w - 16)).clamp(0.0, 1.0) * widget.max;

  void _end(double v) {
    setState(() => drag = false);
    _sync();
    widget.onEnd?.call(v);
  }

  @override
  Widget build(BuildContext context) => Semantics(
    slider: true,
    value: fmtTime(widget.value),
    increasedValue: fmtTime(math.min(widget.max, widget.value + 10)),
    decreasedValue: fmtTime(math.max(0, widget.value - 10)),
    onIncrease: widget.onEnd == null ? null : () => widget.onEnd!(math.min(widget.max, widget.value + 10)),
    onDecrease: widget.onEnd == null ? null : () => widget.onEnd!(math.max(0, widget.value - 10)),
    child: LayoutBuilder(builder: (context, c) => GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTapUp: widget.onEnd == null ? null : (d) => _end(_at(d.localPosition.dx, c.maxWidth)),
      onHorizontalDragStart: widget.onEnd == null ? null : (d) {
        setState(() => drag = true);
        _sync();
        _move(_at(d.localPosition.dx, c.maxWidth));
      },
      onHorizontalDragUpdate: widget.onEnd == null ? null : (d) => _move(_at(d.localPosition.dx, c.maxWidth)),
      onHorizontalDragEnd: widget.onEnd == null ? null : (_) => _end(_last),
      onHorizontalDragCancel: () {
        if (drag) _end(_last);
      },
      child: RepaintBoundary(child: AnimatedBuilder(
        animation: Listenable.merge([_amp, _flow]),
        builder: (_, _) => CustomPaint(
          size: Size(c.maxWidth, 34),
          painter: _WavePainter(widget.max > 0 ? (widget.value / widget.max).clamp(0.0, 1.0) : 0, _amp.value, _flow.value,
              pal.text, drag),
        ),
      )),
    )),
  );
}

class _WavePainter extends CustomPainter {
  final double frac, amp, phase;
  final Color color;
  final bool drag;
  _WavePainter(this.frac, this.amp, this.phase, this.color, this.drag);

  @override
  void paint(Canvas canvas, Size size) {
    const x0 = 8.0;
    final w = size.width - 16, y = size.height / 2, px = x0 + w * frac;
    final line = Paint()
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round
      ..strokeWidth = 4;
    canvas.drawLine(Offset(px, y), Offset(x0 + w, y), line..color = color.withValues(alpha: 0.20));
    final path = Path()..moveTo(x0, y);
    for (var x = x0; x < px;) {
      x = math.min(px, x + 2);
      var e = math.min(1.0, math.min((x - x0) / 26, (px - x) / 26));
      e = e * e * (3 - 2 * e);                      // plat aux deux bouts, pour rejoindre la barre
      path.lineTo(x, y + 4.5 * amp * e * math.sin(x * 0.17 - phase * 2 * math.pi));
    }
    canvas.drawPath(path, line..color = color.withValues(alpha: 0.95));
    canvas.drawCircle(Offset(px, y), drag ? 9 : 6, Paint()..color = color);
  }

  @override
  bool shouldRepaint(_WavePainter o) =>
      o.frac != frac || o.amp != amp || o.phase != phase || o.color != color || o.drag != drag;
}

// ============================================================================ en-tête qui se replie
/// Haut d'une page : la pochette sur un fond à ses couleurs. En défilant, elle rétrécit et le titre se range en haut.
class HeroHeader extends SliverPersistentHeaderDelegate {
  final double top;
  final String title, colorsOf;
  final Widget Function(double size)? cover;
  final Widget? photo;                  // photo sur toute la largeur (page Artiste)
  final List<Widget> actions;
  final double height;
  HeroHeader({required this.top, required this.title, this.colorsOf = '', this.cover, this.photo, this.actions = const [],
      this.height = 236});

  @override
  double get minExtent => top + 50;
  @override
  double get maxExtent => top + height;

  @override
  Widget build(BuildContext context, double shrink, bool overlaps) {
    final p = pal;
    final t = (shrink / (maxExtent - minExtent)).clamp(0.0, 1.0);
    final folded = ((t - 0.72) / 0.28).clamp(0.0, 1.0);
    final size = height - 60;
    return ClipRect(child: Stack(fit: StackFit.expand, children: [
      ColoredBox(color: p.bg),
      if (photo != null)
        Positioned(left: 0, right: 0, top: -shrink * 0.35, height: maxExtent, child: photo!)
      else
        Positioned(left: 0, right: 0, top: -shrink * 0.5, height: maxExtent, child: CoverMesh(colorsOf)),
      DecoratedBox(decoration: BoxDecoration(gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
          colors: [p.bg.withValues(alpha: photo != null ? 0.35 : 0), p.bg.withValues(alpha: 0), p.bg.withValues(alpha: 0.55), p.bg],
          stops: const [0, 0.35, 0.78, 1]))),
      if (cover != null)
        Positioned(left: 0, right: 0, bottom: 6, child: Center(child: Opacity(
          opacity: (1 - t * 1.35).clamp(0.0, 1.0),
          child: Transform.scale(scale: 1 - 0.35 * t, alignment: Alignment.bottomCenter, child: DecoratedBox(
            decoration: BoxDecoration(borderRadius: BorderRadius.circular(16), boxShadow: [
              BoxShadow(color: Colors.black.withValues(alpha: 0.38), blurRadius: 34, offset: const Offset(0, 14)),
            ]),
            child: cover!(size),
          )),
        ))),
      if (photo != null)
        Positioned(left: gap, right: gap, bottom: 4, child: Opacity(
          opacity: (1 - t * 1.6).clamp(0.0, 1.0),
          child: FittedBox(fit: BoxFit.scaleDown, alignment: Alignment.bottomLeft,
              child: Text(title, maxLines: 1, style: titleStyle(44, w: FontWeight.w800))),
        )),
      Opacity(opacity: folded, child: ColoredBox(color: p.bg)),
      Positioned(left: 4, right: 4, top: top, height: 50, child: Row(children: [
        _Round(Icons.arrow_back_ios_new_rounded, 1 - folded, () => Navigator.of(context).maybePop(),
            MaterialLocalizations.of(context).backButtonTooltip),
        const SizedBox(width: 4),
        Expanded(child: Opacity(opacity: folded, child: Text(title, maxLines: 1, overflow: TextOverflow.ellipsis,
            textAlign: TextAlign.center, style: titleStyle(17)))),
        const SizedBox(width: 4),
        if (actions.isEmpty) const SizedBox(width: 44) else ...actions,
      ])),
    ]));
  }

  @override
  bool shouldRebuild(HeroHeader old) => true;
}

/// Bouton rond posé sur une image : son fond s'efface quand l'en-tête est replié.
class _Round extends StatelessWidget {
  final IconData icon;
  final double back;
  final VoidCallback onTap;
  final String tip;
  const _Round(this.icon, this.back, this.onTap, this.tip);

  @override
  Widget build(BuildContext context) => SizedBox(width: 44, height: 44, child: Center(child: DecoratedBox(
    decoration: BoxDecoration(color: pal.bg.withValues(alpha: 0.42 * back), shape: BoxShape.circle),
    child: IconButton(onPressed: onTap, tooltip: tip, iconSize: 19, constraints: const BoxConstraints.tightFor(width: 38, height: 38),
        padding: EdgeInsets.zero, icon: Icon(icon, color: pal.text)),
  )));
}

HeroHeader heroHeader(BuildContext context, {required String title, String colorsOf = '', Widget Function(double)? cover,
    Widget? photo, List<Widget> actions = const [], double height = 236}) =>
    HeroHeader(top: MediaQuery.paddingOf(context).top, title: title, colorsOf: colorsOf, cover: cover, photo: photo,
        actions: actions, height: height);

/// Place à laisser en bas d'une page, sous la barre flottante.
double endPad(BuildContext context) => MediaQuery.paddingOf(context).bottom + 20;
