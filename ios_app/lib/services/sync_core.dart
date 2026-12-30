// Synchro entre appareils : la logique, sans interface ni réseau. Même algorithme que fourtafy/sync_core.py (PC et
// Linux), où le format du document et les règles de fusion sont expliqués. Les deux sont comparés par
// test/sync_core_test.dart : changer l'un = changer l'autre.
import 'dart:convert';
import 'dart:io';
import 'dart:math';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';

import '../core/norm.dart';

typedef Json = Map<String, dynamic>;

const syncAlphabet = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';
const syncLength = 20;

// ------------------------------------------------------------------ code et chiffrement
String newSyncCode() {
  final r = Random.secure();
  return [for (var i = 0; i < syncLength; i++) syncAlphabet[r.nextInt(syncAlphabet.length)]].join();
}

String showSyncCode(String code) =>
    [for (var i = 0; i < code.length; i += 4) code.substring(i, min(i + 4, code.length))].join('-');

/// Code tapé, collé ou scanné (« fourtafy://sync?c=… ») → 20 caractères, ou '' si ce n'en est pas un.
String parseSyncCode(String? text) {
  var s = (text ?? '').trim();
  if (s.contains('://')) {
    final u = Uri.tryParse(s);
    if (u == null || u.scheme != 'fourtafy' || u.host != 'sync') return '';
    s = u.queryParameters['c'] ?? '';
  }
  s = s.replaceAll(RegExp(r'[\s\-]'), '').toUpperCase().replaceAll('O', '0').replaceAll('I', '1').replaceAll('L', '1');
  return s.length == syncLength && s.split('').every(syncAlphabet.contains) ? s : '';
}

/// Tout vient du code : l'adresse sur le serveur, le droit d'y écrire, et les deux clés que le serveur ignore.
class SyncKeys {
  late final String room, token;
  late final List<int> _enc, _mac;

  SyncKeys(String code) {
    List<int> k(String label) => Hmac(sha256, utf8.encode(code)).convert(utf8.encode('4tafy-sync/$label')).bytes;
    String hex(List<int> b) => [for (final x in b) x.toRadixString(16).padLeft(2, '0')].join();
    room = hex(k('room')).substring(0, 40);
    token = hex(k('token'));
    _enc = k('enc');
    _mac = k('mac');
  }

  Uint8List _stream(List<int> nonce, List<int> data) {
    final out = Uint8List(data.length);
    final h = Hmac(sha256, _enc);
    for (var i = 0; i * 32 < data.length; i++) {
      final ctr = ByteData(8)..setUint64(0, i);
      final block = h.convert([...nonce, ...ctr.buffer.asUint8List()]).bytes;
      for (var j = 0; j < 32 && i * 32 + j < data.length; j++) {
        out[i * 32 + j] = data[i * 32 + j] ^ block[j];
      }
    }
    return out;
  }

  Uint8List seal(Json doc) {
    final r = Random.secure();
    final nonce = [for (var i = 0; i < 16; i++) r.nextInt(256)];
    final body = _stream(nonce, ZLibCodec(level: 9).encode(utf8.encode(jsonEncode(doc))));
    return Uint8List.fromList([
      ...ascii.encode('4T1'), ...nonce, ...Hmac(sha256, _mac).convert([...nonce, ...body]).bytes, ...body,
    ]);
  }

  Json open(Uint8List blob) {
    if (blob.length < 51 || ascii.decode(blob.sublist(0, 3), allowInvalid: true) != '4T1') throw const FormatException();
    final nonce = blob.sublist(3, 19), tag = blob.sublist(19, 51), body = blob.sublist(51);
    final want = Hmac(sha256, _mac).convert([...nonce, ...body]).bytes;
    var diff = 0;
    for (var i = 0; i < 32; i++) {
      diff |= tag[i] ^ want[i];
    }
    if (diff != 0) throw const FormatException('synchro');
    return jsonDecode(utf8.decode(zlib.decode(_stream(nonce, body)))) as Json;
  }
}

// ------------------------------------------------------------------ fusion
Json emptyDoc() => {'v': 1, 'tracks': <String, dynamic>{}, 'playlists': <String, dynamic>{}};

/// doc : dernier document appliqué ici ; base : dernier document connu du serveur (point de départ des fusions).
Json newSyncState(String dev) => {
  'dev': dev, 'rev': 0, 'doc': emptyDoc(), 'base': emptyDoc(), 'ids': <String, dynamic>{},
  'pls': <String, dynamic>{}, 'applied': <String, dynamic>{}, 'tried': <String, dynamic>{},
};

Json copyJson(Object v) => jsonDecode(jsonEncode(v)) as Json;

bool sameJson(dynamic a, dynamic b) {
  if (a is Map && b is Map) {
    return a.length == b.length && a.keys.every((k) => b.containsKey(k) && sameJson(a[k], b[k]));
  }
  if (a is List && b is List) {
    if (a.length != b.length) return false;
    for (var i = 0; i < a.length; i++) {
      if (!sameJson(a[i], b[i])) return false;
    }
    return true;
  }
  return a == b;
}

void _insert(List<String> out, String item, List<String> order) {
  for (var i = order.indexOf(item) - 1; i >= 0; i--) {
    final at = out.indexOf(order[i]);
    if (at >= 0) {
      out.insert(at + 1, item);
      return;
    }
  }
  out.insert(0, item);
}

/// Liste de sons changée des deux côtés depuis [base] : ajouts et retraits des deux, ordre de celui qui a trié.
List<String> merge3(List<String> base, List<String> ours, List<String> theirs) {
  final b = base.toSet(), o = ours.toSet(), t = theirs.toSet();
  if (sameJson([for (final k in ours) if (b.contains(k)) k], [for (final k in base) if (o.contains(k)) k])) {
    final out = [for (final k in theirs) if (o.contains(k) || !b.contains(k)) k];
    for (final k in ours) {
      if (!b.contains(k) && !t.contains(k)) _insert(out, k, ours);
    }
    return out;
  }
  final out = [for (final k in ours) if (t.contains(k) || !b.contains(k)) k];
  for (final k in theirs) {
    if (!b.contains(k) && !o.contains(k)) _insert(out, k, theirs);
  }
  return out;
}

List<String> _keys(dynamic v) => List<String>.from(v as List);
int _i(dynamic v) => ((v ?? 0) as num).toInt();
bool _set(dynamic v) => !(v == null || v == '' || v == 0);

Json _mergeTrack(Json a, Json b) {
  final r = Json.from(b);
  for (final f in const ['d', 's', 'u', 'q']) {
    r[f] = _set(b[f]) ? b[f] : a[f];
  }
  final aa = _i(a['a']) != 0 ? _i(a['a']) : _i(b['a']), ab = _i(b['a']) != 0 ? _i(b['a']) : _i(a['a']);
  r['a'] = min(aa, ab);
  final mt = _i(a['mt']).compareTo(_i(b['mt']));
  final ours = mt != 0 ? mt > 0 : (a['m'] as List).join('\n').compareTo((b['m'] as List).join('\n')) > 0;
  r['m'] = ours ? a['m'] : b['m'];
  r['mt'] = ours ? a['mt'] : b['mt'];
  final lt = _i(a['lt']).compareTo(_i(b['lt']));
  final like = lt != 0 ? lt > 0 : _i(a['l']) > _i(b['l']);
  r['l'] = like ? a['l'] : b['l'];
  r['lt'] = like ? a['lt'] : b['lt'];
  final pa = a['p'] as Map, pb = b['p'] as Map;
  final devs = {...pa.keys.cast<String>(), ...pb.keys.cast<String>()}.toList()..sort();
  r['p'] = <String, dynamic>{for (final d in devs) d: max(_i(pa[d]), _i(pb[d]))};
  return r;
}

Json _mergePlaylist(Json a, Json b, Json? base) {
  if (sameJson(a, b)) return b;
  final ta = _i(a['t']), tb = _i(b['t']);
  final best = ta != tb ? (ta > tb ? a : b) : (_i(a['del']) < _i(b['del']) ? a : b);
  if (_i(a['del']) != 0 || _i(b['del']) != 0 || sameJson(a['k'], b['k'])) return best;
  final alive = base != null && _i(base['del']) == 0;
  if (alive && (ta <= _i(base['t']) || tb <= _i(base['t']))) return best;   // un seul côté a changé
  final k = merge3(alive ? _keys(base['k']) : const [], _keys(a['k']), _keys(b['k']));
  return {...best, 'k': k, 't': _i(best['t']) + 1};
}

Json mergeDocs(Json ours, Json theirs, Json base) {
  final out = emptyDoc();
  for (final kind in const ['tracks', 'playlists']) {
    final a = ours[kind] as Map, b = theirs[kind] as Map;
    for (final k in <String>[...b.keys.cast<String>(), for (final k in a.keys.cast<String>()) if (!b.containsKey(k)) k]) {
      (out[kind] as Map)[k] = !a.containsKey(k) ? b[k] : !b.containsKey(k) ? a[k]
          : kind == 'tracks' ? _mergeTrack(a[k] as Json, b[k] as Json)
          : _mergePlaylist(a[k] as Json, b[k] as Json, (base[kind] as Map)[k] as Json?);
    }
  }
  return out;
}

// ------------------------------------------------------------------ appareil ↔ document
String _str(dynamic v) => (v ?? '') as String;
List<String> _meta(Json t) => [_str(t['title']), _str(t['artist']), _str(t['album'])];

/// Ce qui a changé sur cet appareil depuis la dernière synchro → document à fusionner avec [remote].
Json collectChanges(Json state, Json remote, List<Json> tracks, List<Json> playlists, int now, {String prefix = 'ios'}) {
  final doc = copyJson(state['doc'] as Map);
  final ids = state['ids'] as Map, recs = doc['tracks'] as Map, far = remote['tracks'] as Map;
  final me = state['dev'] as String;
  final local = {for (final t in tracks) t['id'] as String: t};
  var rid = <String, String>{};
  void index_() {
    rid = {};
    ids.forEach((k, tid) => rid.putIfAbsent(tid as String, () => k as String));
  }

  index_();
  final index = <String, String>{};              // même son connu sous un autre identifiant ailleurs
  for (final m in [far, recs]) {
    m.forEach((k, r) {
      if (!local.containsKey(ids[k])) {
        index.putIfAbsent(trackKey(((r as Map)['m'] as List)[0] as String, (r['m'] as List)[1] as String), () => k as String);
      }
    });
  }
  for (final t in tracks) {
    final id = t['id'] as String;
    final k = rid[id];
    final plays = _i(t['plays']), liked = t['liked'] == true ? 1 : 0;
    if (k == null || !recs.containsKey(k)) {
      var sid = k ?? (_str(t['source_id']).isNotEmpty ? _str(t['source_id']) : '$prefix:$id');
      if (local.containsKey(ids[sid]) && ids[sid] != id) sid = '$prefix:$id';
      var r = (recs[sid] ?? far[sid]) as Map?;
      if (r == null) {
        final near = index[trackKey(_str(t['title']), _str(t['artist']))];
        final c = near == null ? null : (recs[near] ?? far[near]) as Map?;
        final dur = ((t['duration'] ?? 0) as num).toDouble();
        if (c != null && !local.containsKey(ids[near]) &&
            (!_set(c['d']) || dur == 0 || ((c['d'] as num) - dur).abs() <= 4)) {
          sid = near!;
          r = c;
        }
      }
      r ??= {'m': _meta(t), 'mt': 0, 'l': 0, 'lt': 0, 'p': <String, dynamic>{},
        'd': (((t['duration'] ?? 0) as num) * 100).round() / 100, 's': _str(t['source']), 'u': _str(t['url']),
        'q': t['query'] is Map && (t['query'] as Map).isNotEmpty ? t['query'] : null,
        'a': (((t['added'] ?? 0) as num) * 1000).toInt()};
      final n = <String, dynamic>{...r.cast<String, dynamic>(), 'p': Json.from(r['p'] as Map)};
      recs[sid] = n;
      ids[sid] = id;
      if (liked == 1 && _i(n['l']) == 0) {
        n['l'] = 1;
        n['lt'] = max(now, _i(n['lt']) + 1);
      }
      if (plays > _i((n['p'] as Map)[me])) (n['p'] as Map)[me] = plays;
      continue;
    }
    final r = recs[k] as Map;
    if (liked != _i(r['l'])) {
      r['l'] = liked;
      r['lt'] = max(now, _i(r['lt']) + 1);
    }
    if (!sameJson(_meta(t), r['m'])) {
      r['m'] = _meta(t);
      r['mt'] = max(now, _i(r['mt']) + 1);
    }
    final p = r['p'] as Map;
    var others = 0;
    p.forEach((d, v) => others += d == me ? 0 : _i(v));
    if (plays - others > _i(p[me])) p[me] = plays - others;
  }

  index_();
  final pls = state['pls'] as Map, applied = state['applied'] as Map, dpl = doc['playlists'] as Map;
  final back = {for (final e in pls.entries) e.value as String: e.key as String};
  final here = {for (final p in playlists) p['id'] as String};
  for (final p in playlists) {
    final id = p['id'] as String, name = _str(p['name']), text = _str(p['description']);
    final ours = {for (final t in p['tracks'] as List) if (rid.containsKey(t)) rid[t]!}.toList();
    var d = back[id];
    if (d == null || !dpl.containsKey(d)) {
      final known = <String, Map>{for (final e in dpl.entries) e.key as String: e.value as Map};
      (remote['playlists'] as Map).forEach((k, v) => known[k as String] = v as Map);
      bool free(String i) => _i(known[i]!['del']) == 0 && !here.contains(pls[i]);
      d = known.containsKey(id) && free(id) ? id
          : known.keys.where((i) => free(i) && norm(name).isNotEmpty && norm(known[i]!['n'] as String) == norm(name)).firstOrNull;
      if (d == null) {
        d = known.containsKey(id) ? '$prefix-$id' : id;
        dpl[d] = <String, dynamic>{'n': name, 'x': text, 'k': ours, 't': now, 'del': 0,
          'c': (((p['created'] ?? 0) as num) * 1000).toInt()};
      } else {                                     // la même playlist existe déjà ailleurs : on les réunit
        final r = Json.from(known[d]!);
        dpl[d] = r;
        final k = merge3(const [], ours, _keys(r['k']));
        if (!sameJson(k, r['k'])) {
          r['k'] = k;
          r['t'] = max(now, _i(r['t']) + 1);
        }
      }
      pls[d] = id;
      applied[d] = ours;
      continue;
    }
    final r = dpl[d] as Map;
    final base = [for (final k in _keys(applied[d] ?? const [])) if (local.containsKey(ids[k])) k];
    final k = sameJson(ours, base) ? _keys(r['k']) : merge3(base, ours, _keys(r['k']));
    if (!sameJson(k, r['k']) || name != r['n'] || text != r['x']) {
      dpl[d] = <String, dynamic>{...r.cast<String, dynamic>(), 'n': name, 'x': text, 'k': k, 't': max(now, _i(r['t']) + 1)};
    }
  }
  for (final e in pls.entries.toList()) {
    final r = dpl[e.key] as Map?;
    if (!here.contains(e.value) && r != null && _i(r['del']) == 0) {
      dpl[e.key] = <String, dynamic>{...r.cast<String, dynamic>(), 'k': <String>[], 't': max(now, _i(r['t']) + 1), 'del': 1};
    }
  }
  return doc;
}

class SyncPlan {
  final tracks = <String, Json>{};               // id -> champs à changer
  final playlists = <Json>[];                    // {doc, id (null = à créer), name, description, tracks}
  final delete = <String>[];
  final missing = <(String, Json)>[];            // sons absents d'ici
}

/// Document fusionné → ce que l'appareil doit changer. Met l'état à jour (à enregistrer ensuite).
SyncPlan planChanges(Json state, Json doc, List<Json> tracks, List<Json> playlists) {
  final local = {for (final t in tracks) t['id'] as String: t};
  final ids = state['ids'] as Map, pls = state['pls'] as Map, applied = state['applied'] as Map;
  final out = SyncPlan();
  (doc['tracks'] as Map).forEach((k, v) {
    final r = (v as Map).cast<String, dynamic>(), t = local[ids[k]];
    if (t == null) {
      if (!ids.containsKey(k)) out.missing.add((k as String, r));     // connu mais plus là : supprimé ici exprès
      return;
    }
    final m = r['m'] as List;
    final plays = (r['p'] as Map).values.fold<int>(0, (a, b) => a + _i(b));
    final diff = <String, dynamic>{
      if ((t['liked'] == true) != (_i(r['l']) == 1)) 'liked': _i(r['l']) == 1,
      if (_i(t['plays']) != plays) 'plays': plays,
      if (_str(t['title']) != m[0]) 'title': m[0],
      if (_str(t['artist']) != m[1]) 'artist': m[1],
      if (_str(t['album']) != m[2]) 'album': m[2],
    };
    if (diff.isNotEmpty) out.tracks[t['id'] as String] = diff;
  });
  final have = {for (final p in playlists) p['id'] as String: p};
  (doc['playlists'] as Map).forEach((d, v) {
    final r = v as Map, lid = pls[d] as String?;
    if (_i(r['del']) != 0) {
      if (have.containsKey(lid)) out.delete.add(lid!);
      pls.remove(d);
      applied.remove(d);
      return;
    }
    final keys = [for (final k in _keys(r['k'])) if (local.containsKey(ids[k])) k];
    final tids = [for (final k in keys) ids[k] as String];
    applied[d] = keys;
    final p = have[lid];
    if (p == null || !sameJson(p['tracks'], tids) || _str(p['name']) != r['n'] || _str(p['description']) != r['x']) {
      out.playlists.add({'doc': d, 'id': p == null ? null : lid, 'name': r['n'], 'description': r['x'], 'tracks': tids});
    }
  });
  state['doc'] = doc;
  return out;
}

/// Ce son peut-il être repris d'internet sur un autre appareil ? (sinon il n'existe que sur le sien)
bool fetchable(String key, Json r) =>
    !const ['local', 'studio', 'pc'].contains(r['s']) && (_str(r['u']).startsWith('http') || key.startsWith('Youtube:'));
