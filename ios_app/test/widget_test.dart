// Tests rapides des fonctions sans interface (normalisation, versions, effets).
import 'package:flutter_test/flutter_test.dart';
import 'package:fourtafy/audio/effects.dart';
import 'package:fourtafy/core/norm.dart';
import 'package:fourtafy/services/extras.dart';

void main() {
  test('normalisation des titres', () {
    expect(norm('Évidemment !'), 'evidemment');
    expect(trackKey('Titré', 'Artiste feat. X'), trackKey('titre', 'artiste'));
  });

  test('comparaison de versions', () {
    expect(newerVersion('1.0.1', '1.0.0'), isTrue);
    expect(newerVersion('1.0.0', '1.0.0'), isFalse);
    expect(newerVersion('1.10', '1.9'), isTrue);
  });

  test('effets : préampli automatique et scène', () {
    final fx = engineEffects(eqOn: true, gains: [8, 0, 0, 0, 0, 0], stageOn: true, venue: 'Arena', u: -1, depth: 1);
    expect(fx['eqPreamp'], -4.0);
    expect((fx['reverbMix'] as double) > 20, isTrue);
    expect((fx['pan'] as double) > 0, isTrue);
  });
}
