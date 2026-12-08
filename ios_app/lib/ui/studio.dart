// Studio : versions « Slowed + Reverb », « Nightcore », « 8D »… appliquées EN DIRECT au son d'origine (aucun fichier
// en plus). On entend le réglage pendant qu'on le change, puis « Créer la version » l'ajoute à la bibliothèque.
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../audio/effects.dart';
import '../core/i18n.dart';
import '../core/library.dart';
import 'widgets.dart';

Future<void> openStudio(BuildContext context, Track t) async {
  // une version Studio se règle à partir de son original
  final base = t.version != null ? (library.get(t.version!['base'] as String?) ?? t) : t;
  if (player.currentId != t.id) await player.playIds([t.id], 0);
  if (!context.mounted) return;
  await showModalBottomSheet<void>(
    context: context, useRootNavigator: true, isScrollControlled: true, showDragHandle: true,
    builder: (_) => _StudioSheet(t, base),
  );
  player.previewFx = null;
  await player.applyEffects();
}

class _StudioSheet extends StatefulWidget {
  final Track track, base;
  const _StudioSheet(this.track, this.base);
  @override
  State<_StudioSheet> createState() => _StudioSheetState();
}

class _StudioSheetState extends State<_StudioSheet> {
  late StudioFx fx = StudioFx.fromJson(widget.track.version?['fx'] as Map?);
  String preset = '';

  bool get editing => widget.track.version != null;

  void _set(StudioFx f) {
    setState(() => fx = f);
    player.previewFx = f;
    player.applyEffects();
  }

  StudioFx _copy({double? rate, double? tempo, double? pitch, double? reverb, double? bass, bool? eightD, double? period}) =>
      StudioFx(rate: rate ?? fx.rate, tempo: tempo ?? fx.tempo, pitch: pitch ?? fx.pitch, reverb: reverb ?? fx.reverb,
          bass: bass ?? fx.bass, eightD: eightD ?? fx.eightD, eightDPeriod: period ?? fx.eightDPeriod);

  void _create() {
    if (fx.neutral) {
      toast(tr('Choisis au moins un effet'));
      return;
    }
    final b = widget.base;
    if (editing) {
      library.update(widget.track.id, {'version': {'base': b.id, 'fx': fx.toJson()}, 'title': '${b.title} (${fx.label()})'});
      toast(tr('Version mise à jour'));
    } else {
      final t = library.addTrack({
        'title': '${b.title} (${fx.label()})', 'artist': b.artist, 'album': b.album, 'duration': b.duration / (fx.rate * fx.tempo),
        'path': b.data['path'], 'cover': b.data['cover'], 'source': 'studio', 'url': b.url,
        'version': {'base': b.id, 'fx': fx.toJson()},
        if (b.data['query'] != null) 'query': b.data['query'],
      });
      player.previewFx = null;
      player.enqueue([t.id], playNext: true);
      toast(trf('« {} » ajouté à ta bibliothèque', [t.title]));
    }
    Navigator.of(context).pop();
  }

  Widget _slider(String label, String value, double v, double min, double max, ValueChanged<double> onChanged) => Padding(
    padding: const EdgeInsets.only(top: 4),
    child: Row(children: [
      SizedBox(width: 96, child: Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(14, w: FontWeight.w500))),
      Expanded(child: Slider(value: v.clamp(min, max), min: min, max: max, onChanged: onChanged)),
      SizedBox(width: 62, child: Text(value, textAlign: TextAlign.right, maxLines: 1, style: subStyle(13))),
    ]),
  );

  @override
  Widget build(BuildContext context) {
    final semis = fx.pitch / 100;
    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(gap, 0, gap, 12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(tr('Studio'), style: titleStyle(20)),
          Text(widget.base.title, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle(13.5)),
          if (!player.engine.supportsEffects)
            Text(tr('Effets audibles sur iPhone seulement (aperçu PC)'), style: subStyle(12.5)),
          const SizedBox(height: 12),
          SizedBox(
            height: 36,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: studioPresets.length,
              separatorBuilder: (_, _) => const SizedBox(width: 8),
              itemBuilder: (_, i) {
                final name = studioPresets.keys.elementAt(i);
                final on = name == preset;
                return Material(
                  color: on ? pal.accent : pal.text.withValues(alpha: 0.08),
                  borderRadius: BorderRadius.circular(18),
                  child: InkWell(
                    borderRadius: BorderRadius.circular(18),
                    onTap: () {
                      preset = name;
                      _set(studioPresets[name]!);
                    },
                    child: Padding(padding: const EdgeInsets.symmetric(horizontal: 14),
                        child: Center(child: Text(name, style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600,
                            color: on ? pal.onAccent : pal.text)))),
                  ),
                );
              },
            ),
          ),
          const SizedBox(height: 10),
          _slider(tr('Vitesse'), '×${fx.rate.toStringAsFixed(2)}', fx.rate, 0.6, 1.4,
              (v) => _set(_copy(rate: double.parse(v.toStringAsFixed(2))))),
          _slider(tr('Tempo seul'), '×${fx.tempo.toStringAsFixed(2)}', fx.tempo, 0.6, 1.4,
              (v) => _set(_copy(tempo: double.parse(v.toStringAsFixed(2))))),
          _slider(tr('Hauteur'), '${semis > 0 ? '+' : ''}${semis.toStringAsFixed(1)} dt', fx.pitch, -1200, 1200,
              (v) => _set(_copy(pitch: (v / 50).round() * 50.0))),
          _slider(tr('Réverbe'), '${fx.reverb.round()} %', fx.reverb, 0, 100, (v) => _set(_copy(reverb: v.roundToDouble()))),
          _slider(tr('Basses'), '+${fx.bass.toStringAsFixed(1)} dB', fx.bass, 0, 12,
              (v) => _set(_copy(bass: double.parse(v.toStringAsFixed(1))))),
          Row(children: [
            SizedBox(width: 96, child: Text('8D', style: titleStyle(14, w: FontWeight.w500))),
            Switch(value: fx.eightD, onChanged: (v) => _set(_copy(eightD: v))),
            if (fx.eightD) Expanded(child: Slider(value: fx.eightDPeriod.clamp(2, 20), min: 2, max: 20,
                onChanged: (v) => _set(_copy(period: v.roundToDouble())))),
            if (fx.eightD) SizedBox(width: 62, child: Text(trf('{} s / tour', [fx.eightDPeriod.round()]), textAlign: TextAlign.right,
                maxLines: 1, style: subStyle(13))),
          ]),
          const SizedBox(height: 12),
          Row(children: [
            Expanded(child: Text(fx.neutral ? tr('Aucun effet') : fx.label(), maxLines: 2, overflow: TextOverflow.ellipsis,
                style: titleStyle(15, w: FontWeight.w600))),
            TextButton(onPressed: () {
              preset = '';
              _set(const StudioFx());
            }, child: Text(tr('Réinitialiser'), style: TextStyle(color: pal.subtext))),
          ]),
          const SizedBox(height: 6),
          SizedBox(width: double.infinity, height: 46, child: FilledButton(
            style: FilledButton.styleFrom(backgroundColor: pal.accent, foregroundColor: pal.onAccent,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(23))),
            onPressed: _create,
            child: Text(editing ? tr('Mettre à jour la version') : tr('Créer la version'),
                style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
          )),
        ]),
      ),
    );
  }
}
