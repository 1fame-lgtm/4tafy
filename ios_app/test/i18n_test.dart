// Chaque texte de l'interface passé à tr() / trf() / plural() a sa traduction anglaise.
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:fourtafy/core/en.dart';

void main() {
  test('toutes les chaînes ont une traduction anglaise', () {
    final s = "'((?:[^'\\\\]|\\\\.)*)'";
    final adjacent = RegExp("'\\s*\\n\\s*'");   // 'abc ' 'def' sur deux lignes = une seule chaîne
    final pats = [
      RegExp('\\b(?:tr|trf)\\(\\s*$s'),
      RegExp('\\bplural\\([^,]+,\\s*$s,\\s*$s'),
    ];
    final missing = <String>{};
    for (final f in Directory('lib').listSync(recursive: true).whereType<File>().where((f) => f.path.endsWith('.dart'))) {
      final text = f.readAsStringSync().replaceAll(adjacent, '');
      for (final p in pats) {
        for (final m in p.allMatches(text)) {
          for (var g = 1; g <= m.groupCount; g++) {
            final k = m.group(g)!.replaceAll("\\'", "'");
            if (!en.containsKey(k)) missing.add(k);
          }
        }
      }
    }
    expect(missing, isEmpty, reason: missing.join('\n'));
  });
}
