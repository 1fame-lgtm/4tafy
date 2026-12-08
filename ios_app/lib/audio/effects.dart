// Effets : égaliseur (6 bandes + préréglages), mode scène (lieu + place dans la salle, même géométrie que la
// version PC) et effets du Studio (versions « slowed », « nightcore », « 8D »… appliquées EN DIRECT, sans fichier).
import 'dart:math';

import '../core/i18n.dart';

const eqBands = [(40, 'Sub-basses'), (120, 'Basses'), (400, 'Bas-médiums'), (1500, 'Médiums'), (5000, 'Présence'),
  (12000, 'Aigus')];
const eqRange = 12.0;

const eqPresets = <String, List<double>>{
  'Neutre': [0, 0, 0, 0, 0, 0],
  'Bass boost': [7, 5, 1, 0, 0, 1],
  'Graves + aigus (V)': [5, 3, -1, -1, 3, 5],
  'Voix claire': [-2, -1, 0, 3, 4, 2],
  'Rap / trap': [6, 4, 0, 1, 2, 2],
  'Électro / club': [6, 4, 0, -1, 2, 4],
  'Casque doux': [2, 1, 0, -1, -2, -3],
  'Petit haut-parleur': [-4, 2, 2, 2, 1, 0],
};
const customPreset = 'Personnalisé';

/// Lieu du mode scène : largeur, profondeur (m), écart des sonos, 1er rang, distance critique, écho des tribunes,
/// basses de la sono, réverbe d'Apple utilisée, plein air.
class Venue {
  final double w, d, pa, front, rc, echo, bass;
  final int reverb;
  final bool outdoor;
  const Venue(this.w, this.d, this.pa, this.front, this.rc, this.echo, this.bass, this.reverb, {this.outdoor = false});
}

// réverbes d'Apple : 0 petite pièce, 1 pièce moyenne, 3 hall moyen, 4 grand hall, 12 grand hall 2, 8 cathédrale
const venues = <String, Venue>{
  'Petite salle / bar': Venue(10, 14, 3, 1.5, 3, 0, 3, 0),
  'Club': Venue(16, 22, 5, 2, 6, 0, 6, 1),
  'Salle de concert': Venue(26, 36, 8, 2.5, 9, 0.10, 4, 3),
  'Arena': Venue(50, 70, 13, 3, 15, 0.16, 5, 4),
  'Stade': Venue(90, 130, 18, 4, 25, 0.30, 5, 12),
  'Festival en plein air': Venue(70, 110, 16, 4, 40, 0.14, 6, 0, outdoor: true),
};
const defaultVenue = 'Salle de concert';

/// Ta place en mètres : (x, y), x < 0 à gauche, y = distance à la scène.
(double, double) spot(Venue v, double u, double depth) => (u * v.w / 2, v.front + depth * (v.d - v.front));

String describeSpot(Venue v, double u, double depth) {
  final (x, y) = spot(v, u, depth);
  String side;
  if (x.abs() < max(1.0, v.w * 0.08)) {
    side = tr('au centre');
  } else if (x.abs() < v.w * 0.25) {
    side = x < 0 ? tr('un peu à gauche') : tr('un peu à droite');
  } else {
    side = x < 0 ? tr('à gauche') : tr('à droite');
  }
  return depth < 0.04 ? trf('Au premier rang, {}', [side]) : trf('À {} m de la scène, {}', [y.round(), side]);
}

/// Effets d'une version Studio.
class StudioFx {
  final double rate;      // vitesse vinyle (tempo + hauteur) : 0,8 = slowed, 1,25 = nightcore
  final double tempo;     // tempo seul (hauteur gardée)
  final double pitch;     // hauteur seule, en centièmes de demi-ton
  final double reverb;    // 0-100
  final double bass;      // dB
  final bool eightD;
  final double eightDPeriod;
  const StudioFx({this.rate = 1, this.tempo = 1, this.pitch = 0, this.reverb = 0, this.bass = 0, this.eightD = false,
      this.eightDPeriod = 8});

  factory StudioFx.fromJson(Map? m) => m == null ? const StudioFx() : StudioFx(
      rate: (m['rate'] as num?)?.toDouble() ?? 1, tempo: (m['tempo'] as num?)?.toDouble() ?? 1,
      pitch: (m['pitch'] as num?)?.toDouble() ?? 0, reverb: (m['reverb'] as num?)?.toDouble() ?? 0,
      bass: (m['bass'] as num?)?.toDouble() ?? 0, eightD: m['eightD'] == true,
      eightDPeriod: (m['eightDPeriod'] as num?)?.toDouble() ?? 8);

  Map<String, Object> toJson() => {'rate': rate, 'tempo': tempo, 'pitch': pitch, 'reverb': reverb, 'bass': bass,
    'eightD': eightD, 'eightDPeriod': eightDPeriod};

  bool get neutral => rate == 1 && tempo == 1 && pitch == 0 && reverb == 0 && bass == 0 && !eightD;

  /// Nom court pour le titre de la version : « Slowed + Reverb », « 8D »…
  String label() {
    final parts = <String>[];
    if (rate < 0.97) parts.add(rate <= 0.75 ? 'Super Slowed' : 'Slowed');
    if (rate > 1.03) parts.add(rate >= 1.2 ? 'Nightcore' : 'Sped Up');
    if (tempo < 0.97) parts.add('Slowed');
    if (tempo > 1.03) parts.add('Sped Up');
    if (pitch.abs() >= 50) parts.add('${pitch > 0 ? '+' : ''}${(pitch / 100).toStringAsFixed(1)} demi-tons');
    if (reverb > 0) parts.add('Reverb');
    if (bass > 0) parts.add('Bass Boost');
    if (eightD) parts.add('8D');
    return parts.isEmpty ? 'Studio' : parts.join(' + ');
  }
}

const studioPresets = <String, StudioFx>{
  'Slowed + Reverb': StudioFx(rate: 0.85, reverb: 35),
  'Super Slowed': StudioFx(rate: 0.72, reverb: 45),
  'Nightcore': StudioFx(rate: 1.25),
  'Sped Up': StudioFx(rate: 1.15),
  '8D': StudioFx(eightD: true, reverb: 18),
  'Bass Boost': StudioFx(bass: 6),
  'Daycore': StudioFx(rate: 0.8, reverb: 25),
};

/// Tout ce que le moteur doit appliquer : égaliseur + mode scène + effets de la version Studio en cours.
Map<String, Object?> engineEffects({required bool eqOn, required List<double> gains, required bool stageOn,
    required String venue, required double u, required double depth, StudioFx fx = const StudioFx()}) {
  final g = [for (var i = 0; i < 6; i++) (i < gains.length ? gains[i] : 0.0) + (i == 0 ? fx.bass : 0.0)];
  final anyEq = eqOn || fx.bass != 0;
  // préampli automatique : la moitié du plus fort boost (au plus -4 dB) ; le limiteur fait le reste
  final peak = g.fold<double>(0, max);
  final preamp = -min(4.0, peak / 2);
  var reverbMix = 0.0, reverbPreset = 4, echoMix = 0.0, echoTime = 0.4, pan = 0.0, stageBass = 0.0, stageAir = 0.0;
  if (stageOn) {
    final v = venues[venue] ?? venues[defaultVenue]!;
    final (x, y) = spot(v, u, depth);
    final rL = sqrt(pow(x + v.pa, 2) + y * y), rR = sqrt(pow(x - v.pa, 2) + y * y);
    final r = min(rL, rR);
    reverbPreset = v.reverb;
    reverbMix = (100 * r * r / (r * r + v.rc * v.rc)).clamp(6, v.outdoor ? 30 : 75).toDouble();
    if (v.echo > 0) {
      final back = v.d + 6;
      echoTime = ((2 * back - y - r) / 343).clamp(0.05, 1.1).toDouble();
      final ge = v.echo / max(r, v.rc), gd = 1 / r;
      echoMix = (100 * ge / (gd + ge)).clamp(0, 35).toDouble();
    }
    pan = (-u * 0.6).clamp(-1, 1).toDouble();   // à gauche dans la salle : la scène est sur ta droite
    stageBass = v.bass;
    stageAir = -min(10.0, r * 0.12);
  }
  if (fx.reverb > 0 && fx.reverb > reverbMix) {
    reverbMix = fx.reverb;
    if (!stageOn) reverbPreset = 4;
  }
  return {
    'eqOn': anyEq, 'eqGains': g, 'eqPreamp': anyEq ? preamp : 0.0,
    'stageBass': stageBass, 'stageAir': stageAir,
    'reverbMix': reverbMix, 'reverbPreset': reverbPreset,
    'echoMix': echoMix, 'echoTime': echoTime, 'echoFeedback': 6.0,
    'rate': fx.rate, 'tempo': fx.tempo, 'pitch': fx.pitch,
    'pan': pan, 'eightD': fx.eightD, 'eightDPeriod': fx.eightDPeriod,
  };
}
