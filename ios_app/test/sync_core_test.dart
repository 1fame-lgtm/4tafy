// La synchro de l'iPhone donne exactement les mêmes résultats que celle du PC (exemples produits par sync_core.py).
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:fourtafy/core/norm.dart';
import 'package:fourtafy/services/sync_core.dart';

void main() {
  final v = jsonDecode(File('test/sync_vectors.json').readAsStringSync()) as Json;

  test('code et chiffrement communs avec le PC', () {
    final code = v['code'] as String, k = SyncKeys(code), hex = v['blob'] as String;
    expect(k.room, v['room']);
    expect(k.token, v['token']);
    final blob = Uint8List.fromList([for (var i = 0; i < hex.length; i += 2) int.parse(hex.substring(i, i + 2), radix: 16)]);
    expect(k.open(blob), v['doc']);
    expect(k.open(k.seal({'a': 'é'})), {'a': 'é'});
    blob[blob.length - 1] ^= 1;
    expect(() => k.open(blob), throwsFormatException);
    expect(parseSyncCode('fourtafy://sync?c=$code'), code);
    expect(parseSyncCode(showSyncCode(code).toLowerCase()), code);
    expect(parseSyncCode('https://x.y/?c=$code'), '');
    expect(parseSyncCode(newSyncCode()).length, syncLength);
  });

  test('même son reconnu pareil', () {
    for (final n in v['norm'] as List) {
      expect(trackKey(n[0] as String, n[1] as String), n[2]);
    }
  });

  test('mêmes fusions', () {
    for (final m in v['m3'] as List) {
      List<String> l(int i) => List<String>.from(m[i] as List);
      expect(merge3(l(0), l(1), l(2)), l(3));
    }
    for (final m in v['merge'] as List) {
      expect(mergeDocs(m[0] as Json, m[1] as Json, m[2] as Json), m[3]);
    }
  });

  test('mêmes changements sur l\'appareil', () {
    for (final steps in v['dev'] as List) {
      final st = newSyncState('me');
      for (final s in steps as List) {
        final t = (s['T'] as List).cast<Json>(), p = (s['P'] as List).cast<Json>(), rem = s['rem'] as Json;
        final m = mergeDocs(collectChanges(st, rem, t, p, s['now'] as int), rem, st['base'] as Json);
        final plan = planChanges(st, m, t, p);
        st['base'] = m;
        final want = s['plan'] as Json;
        expect(plan.tracks, want['tracks']);
        expect(plan.playlists, want['playlists']);
        expect(plan.delete, want['delete']);
        expect([for (final (k, r) in plan.missing) [k, r]], want['missing']);
        expect(st, s['state']);
      }
    }
  });
}
