// Synchro entre appareils : mêmes playlists, titres likés et écoutes que sur le PC (fourtafy/sync.py, même serveur).
// Le site ne garde qu'un bloc chiffré ; le code, seul à pouvoir l'ouvrir, reste sur les appareils (sync.json).
import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/widgets.dart';
import 'package:http/http.dart' as http;

import '../core/i18n.dart';
import '../core/library.dart';
import '../core/paths.dart';
import '../core/store.dart';
import 'importer.dart';
import 'net.dart';
import 'online_share.dart' show shareSite;
import 'sync_core.dart';

class SyncService extends ChangeNotifier with WidgetsBindingObserver {
  static const every = Duration(minutes: 5), quiet = Duration(seconds: 12);
  static const autoMax = 30, tries = 2;

  final Library lib;
  final Importer importer;
  final void Function(String) say;
  final http.Client _http;
  final Future<String> Function() _site;
  SyncService(this.lib, this.importer, this.say, {http.Client? web, Future<String> Function()? site})
      : _http = web ?? client, _site = site ?? shareSite;

  Json d = {};
  bool busy = false;
  String error = '';
  List<(String, Json)> missing = [];
  Timer? _timer;
  int _seen = 0;
  DateTime? _seenAt;
  DateTime _last = DateTime(2000), _wait = DateTime(2000);

  String get code => d['code'] as String? ?? '';
  bool get on => code.isNotEmpty;
  bool get auto => d['auto'] != false;
  Json get _state => d['state'] as Json;

  void load() {
    d = readJson(Paths.file('sync.json'));
    if (on && d['state'] is! Map) d = {};
    _seen = lib.rev;
    WidgetsBinding.instance.addObserver(this);
    if (on) _arm(const Duration(seconds: 4));
  }

  void _arm([Duration first = Duration.zero]) {
    _timer?.cancel();
    _timer = Timer.periodic(const Duration(seconds: 4), (_) => _tick());
    Timer(first, sync);
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed && on) unawaited(sync());
  }

  void _save() {
    try {
      writeJson(Paths.file('sync.json'), d);
    } catch (_) {}
  }

  set auto(bool v) {
    d['auto'] = v;
    _save();
    notifyListeners();
    if (v) fetchMissing(autoMax);
  }

  void start(String code) {
    d = {'code': code, 'auto': auto, 'state': newSyncState(newId().substring(0, 8))};
    _save();
    error = '';
    missing = [];
    _arm();
    notifyListeners();
  }

  /// Coupe la synchro ici ; [everywhere] efface aussi le bloc du serveur. La bibliothèque ne change pas.
  void stop({bool everywhere = false}) {
    final old = code;
    d = {'auto': auto};
    _save();
    _timer?.cancel();
    error = '';
    missing = [];
    busy = false;
    if (everywhere && old.isNotEmpty) unawaited(_call('DELETE', SyncKeys(old)).then((_) {}, onError: (_) {}));
    notifyListeners();
  }

  void _tick() {
    final now = DateTime.now();
    if (lib.rev != _seen) {
      _seen = lib.rev;
      _seenAt = now;
      return;
    }
    if (busy || now.isBefore(_wait)) return;
    if ((_seenAt != null && now.difference(_seenAt!) >= quiet) || now.difference(_last) >= every) unawaited(sync());
  }

  Future<(int, Uint8List, int)> _call(String method, SyncKeys k, {int? rev, Uint8List? body}) async {
    final q = http.Request(method, Uri.parse('${await _site()}/api/sync/${k.room}'))
      ..headers['Authorization'] = 'Bearer ${k.token}';
    if (rev != null) q.headers['X-Rev'] = '$rev';
    if (body != null) {
      q.headers['Content-Type'] = 'application/octet-stream';
      q.bodyBytes = body;
    }
    final r = await http.Response.fromStream(await _http.send(q).timeout(const Duration(seconds: 40)));
    // un 404 sans X-Sync ne vient pas de la synchro : simple erreur, on réessaie
    final known = r.statusCode == 409 || r.statusCode == 410 || r.statusCode == 404 && r.headers['x-sync'] != null;
    if (r.statusCode >= 400 && !known) throw HttpError(r.statusCode, '');
    return (r.statusCode, r.bodyBytes, int.tryParse(r.headers['x-rev'] ?? '') ?? 0);
  }

  Future<void> sync() async {
    if (!on || busy) return;
    busy = true;
    _seenAt = null;
    _last = DateTime.now();
    notifyListeners();
    final mine = code, k = SyncKeys(mine), st = _state;
    var err = '';
    try {
      for (var round = 0;; round++) {
        final (status, data, rev) = await _call('GET', k, rev: st['rev'] as int);
        if (code != mine) return;
        final Json remote;
        if (status == 410) {                                // arrêtée « partout » depuis un autre appareil
          stop();
          say(tr('Synchro arrêtée depuis un autre appareil'));
          return;
        } else if (status == 404) {
          remote = copyJson(st['doc'] as Map);              // jamais créée, ou effacée après 6 mois : (re)créer
          st['rev'] = 0;
        } else if (status == 204) {
          remote = copyJson(st['doc'] as Map);
        } else {
          remote = k.open(data);
          st['rev'] = rev;
        }
        final merged = _merge(st, remote);
        if (status != 404 && sameJson(merged, remote)) {
          st['base'] = merged;
          break;
        }
        _save();
        final (put, _, next) = await _call('PUT', k, rev: st['rev'] as int, body: k.seal(merged));
        if (code != mine) return;
        if (put == 200) {
          st['rev'] = next;
          st['base'] = merged;
          break;
        }
        st['rev'] = -1;                                      // quelqu'un est passé avant : relire puis refusionner
        if (round >= 4) {
          err = tr('Un autre appareil synchronise en même temps, nouvel essai bientôt.');
          break;
        }
      }
    } on HttpError catch (e) {
      err = trf('Le site 4tafy a répondu une erreur (HTTP {})', [e.code]);
    } on FormatException {
      err = tr('Données de synchro illisibles.');
    } catch (_) {
      err = tr('Pas de connexion : la synchro reprendra toute seule.');
    } finally {
      if (code == mine) {
        busy = false;
        error = err;
        if (err.isEmpty) d['at'] = DateTime.now().millisecondsSinceEpoch;
        _wait = err.isEmpty ? DateTime(2000) : DateTime.now().add(const Duration(minutes: 1));
        _save();
      }
      notifyListeners();
    }
    if (error.isEmpty && on && auto && missing.length <= autoMax) fetchMissing(autoMax);
  }

  List<Json> _tracks() => [
    for (final t in lib.allTracks())       // version Studio : elle n'existe que sur cet iPhone
      t.version == null ? t.data : {...t.data, 'source': 'studio', 'source_id': '', 'url': ''},
  ];

  Json _merge(Json st, Json remote) {
    final tracks = _tracks(), pls = [for (final p in lib.playlists) p.data];
    final ours = collectChanges(st, remote, tracks, pls, DateTime.now().millisecondsSinceEpoch);
    final merged = mergeDocs(ours, remote, st['base'] as Json);
    final todo = planChanges(st, merged, tracks, pls);
    todo.tracks.forEach((id, f) => lib.tracks[id]!.data.addAll(f));
    for (final p in todo.playlists) {
      var pl = lib.playlist(p['id'] as String?);
      if (pl == null) {
        final want = p['doc'] as String;
        pl = Playlist({'id': lib.playlist(want) == null ? want : newId(), 'name': '', 'description': '',
          'tracks': <String>[], 'created': DateTime.now().millisecondsSinceEpoch / 1000});
        lib.playlists.add(pl);
        (st['pls'] as Map)[want] = pl.id;
      }
      pl.data.addAll({'name': p['name'], 'description': p['description'], 'tracks': List<String>.from(p['tracks'] as List)});
    }
    lib.playlists.removeWhere((p) => todo.delete.contains(p.id));
    missing = todo.missing;
    if (todo.tracks.isNotEmpty || todo.playlists.isNotEmpty || todo.delete.isNotEmpty) lib.save();
    _seen = lib.rev;                                          // ces changements-là viennent d'ici
    _seenAt = null;
    return merged;
  }

  // ---------------------------------------------------------------- sons à reprendre
  List<(String, Json)> get toFetch {
    if (!on) return const [];
    final tried = _state['tried'] as Map;
    return [for (final (k, r) in missing) if (fetchable(k, r) && ((tried[k] ?? 0) as int) < tries) (k, r)];
  }

  int fetchMissing([int? limit]) {
    if (!on || importer.busy) return 0;
    final todo = toFetch.take(limit ?? 100000).toList(), tried = _state['tried'] as Map;
    for (final (k, r) in todo) {
      tried[k] = ((tried[k] ?? 0) as int) + 1;
      final m = (r['m'] as List).cast<String>();
      final vid = RegExp(r'(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})').firstMatch(r['u'] as String? ?? '')?.group(1) ??
          (k.startsWith('Youtube:') ? k.substring(8) : null);
      importer.add(ImportJob(
        title: m[0], artist: m[1], album: m[2], duration: ((r['d'] ?? 0) as num).toDouble(), sourceId: k,
        source: r['s'] as String? ?? 'youtube', videoId: vid, key: k,
        extra: {if (r['q'] is Map) 'query': r['q']},
      ));
    }
    if (todo.isNotEmpty) {
      _save();
      notifyListeners();
    }
    return todo.length;
  }

  String get summary {
    if (!on) return tr('Désactivée');
    if (busy) return tr('Synchronisation…');
    if (error.isNotEmpty) return error;
    final at = d['at'] as int?;
    if (at == null) return tr('Prête');
    final mn = DateTime.now().difference(DateTime.fromMillisecondsSinceEpoch(at)).inMinutes;
    return mn < 1 ? tr('À jour, à l\'instant') : mn < 60 ? trf('À jour, il y a {} min', [mn])
        : trf('À jour, il y a {} h', [mn ~/ 60]);
  }
}
