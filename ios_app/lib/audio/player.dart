// Lecteur : file d'attente (aléatoire, répétition), reprise au lancement, effets, statistiques d'écoute,
// minuteur de sommeil, écran verrouillé. Même comportement que la version PC.
import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:flutter/foundation.dart';

import '../core/library.dart';
import '../core/paths.dart';
import '../core/store.dart';
import 'effects.dart';
import 'engine.dart';

const repeatOff = 0, repeatAll = 1, repeatOne = 2;

class PlayerController extends ChangeNotifier {
  final Library lib;
  final Settings settings;
  final AudioEngine engine;

  List<String> queue = [];
  List<String> original = [];
  int index = -1;
  bool shuffle = false;
  int repeat = repeatOff;
  String? context;               // playlist d'où vient la file (Découvertes de fin de playlist)
  bool playing = false;
  double duration = 0;
  final ValueNotifier<double> position = ValueNotifier(0);
  String? error;
  /// Appelé quand la file se termine (Découvertes) : renvoie true si de nouveaux sons ont été ajoutés.
  Future<bool> Function()? onQueueEnd;

  /// Réglages du Studio en cours d'essai (on entend le résultat avant de créer la version).
  StudioFx? previewFx;

  Timer? _saveTimer, _statsTimer, _sleepTimer;
  DateTime? sleepAt;
  int _token = 0;

  PlayerController(this.lib, this.settings, {AudioEngine? engine}) : engine = engine ?? AudioEngine.create() {
    shuffle = settings['shuffle'] == true;
    repeat = (settings['repeat'] as num?)?.toInt() ?? 0;
    this.engine.events.listen(_onEvent);
    this.engine.setVolume((settings['volume'] as num?)?.toDouble() ?? 1);
    _saveTimer = Timer.periodic(const Duration(seconds: 15), (_) => saveSession());
    _statsTimer = Timer.periodic(const Duration(seconds: 5), (_) => _countListening());
  }

  Track? get current => index >= 0 && index < queue.length ? lib.get(queue[index]) : null;
  String? get currentId => current?.id;
  List<String> get upcoming => index >= 0 && index + 1 <= queue.length ? queue.sublist(index + 1) : [];

  // ------------------------------------------------------------------ commandes
  Future<void> playIds(List<String> ids, int start, {String? context}) async {
    ids = ids.where((i) => lib.get(i) != null).toList();
    if (ids.isEmpty) return;
    this.context = context;
    start = start.clamp(0, ids.length - 1);
    original = List.of(ids);
    if (shuffle) {
      final first = ids[start];
      final rest = [...ids.sublist(0, start), ...ids.sublist(start + 1)]..shuffle(Random());
      queue = [first, ...rest];
      await _playIndex(0);
    } else {
      queue = List.of(ids);
      await _playIndex(start);
    }
  }

  Future<void> playShuffled(List<String> ids, {String? context}) async {
    setShuffle(true);
    if (ids.isNotEmpty) await playIds(ids, Random().nextInt(ids.length), context: context);
  }

  Future<void> _playIndex(int i, {double start = 0, bool autoplay = true}) async {
    if (i < 0 || i >= queue.length) return;
    index = i;
    final t = current;
    if (t == null || !t.exists) {
      error = 'Fichier introuvable : ${t?.title ?? '?'}';
      notifyListeners();
      return;
    }
    final tok = ++_token;
    error = null;
    position.value = start;
    try {
      duration = await engine.open(t.path, start: start, autoplay: autoplay);
      if (tok != _token) return;
      if (duration <= 0) duration = t.duration;
      playing = autoplay;
      if (autoplay) {
        t.data['plays'] = t.plays + 1;
        lib.save(notify: false);
      }
      await applyEffects();
      await engine.setNowPlaying(title: t.title, artist: t.artist, album: t.album, art: t.cover, duration: duration);
    } catch (e) {
      error = 'Lecture impossible : $e';
      playing = false;
    }
    notifyListeners();
    saveSession();
  }

  Future<void> toggle() async {
    if (current == null) return;
    if (playing) {
      await engine.pause();
      playing = false;
    } else {
      await engine.play();
      playing = true;
    }
    notifyListeners();
    saveSession();
  }

  Future<void> next({bool auto = false}) async {
    if (queue.isEmpty) return;
    if (auto && repeat == repeatOne) {
      await _playIndex(index);
      return;
    }
    if (index + 1 < queue.length) {
      await _playIndex(index + 1);
    } else if (auto && onQueueEnd != null && await onQueueEnd!()) {
      await _playIndex(index + 1);
    } else if (repeat == repeatAll || !auto) {
      await _playIndex(0);
    } else {
      await engine.stop();
      playing = false;
      position.value = 0;
      notifyListeners();
    }
  }

  Future<void> prev() async {
    if (position.value > 3 || index <= 0) {
      await seek(0);
    } else {
      await _playIndex(index - 1);
    }
  }

  Future<void> seek(double s) async {
    position.value = s;
    await engine.seek(s);
  }

  Future<void> jumpTo(int i) => _playIndex(i);

  void setShuffle(bool on) {
    if (on == shuffle) return;
    shuffle = on;
    final cur = currentId;
    if (on) {
      original = List.of(queue);
      final rest = List.of(upcoming)..shuffle(Random());
      queue = [...queue.sublist(0, index + 1), ...rest];
    } else if (original.isNotEmpty) {
      queue = List.of(original);
      index = cur == null ? -1 : queue.indexOf(cur);
    }
    settings['shuffle'] = on;
    notifyListeners();
  }

  void cycleRepeat() {
    repeat = (repeat + 1) % 3;
    settings['repeat'] = repeat;
    notifyListeners();
  }

  void enqueue(List<String> ids, {bool playNext = false}) {
    ids = ids.where((i) => lib.get(i) != null).toList();
    if (ids.isEmpty) return;
    if (queue.isEmpty) {
      playIds(ids, 0);
      return;
    }
    final pos = playNext ? index + 1 : queue.length;
    queue.insertAll(pos, ids);
    original.addAll(ids);
    notifyListeners();
  }

  void removeFromQueue(int pos) {
    if (pos <= index || pos >= queue.length) return;
    queue.removeAt(pos);
    notifyListeners();
  }

  /// Glisser-déposer dans « À suivre » (positions relatives à la suite).
  void moveUpcoming(int from, int to) {
    final start = index + 1;
    if (from < 0 || start + from >= queue.length) return;
    final id = queue.removeAt(start + from);
    queue.insert(start + to.clamp(0, queue.length - start), id);
    if (!shuffle) original = List.of(queue);
    notifyListeners();
  }

  /// Sons supprimés de la bibliothèque : retirés de la file.
  void forget(List<String> ids) {
    final cur = currentId;
    queue.removeWhere(ids.contains);
    original.removeWhere(ids.contains);
    index = cur == null ? -1 : queue.indexOf(cur);
    if (cur != null && ids.contains(cur)) {
      engine.stop();
      playing = false;
    }
    notifyListeners();
  }

  void setVolume(double v) {
    settings['volume'] = v;
    engine.setVolume(v);
  }

  // ------------------------------------------------------------------ effets
  Future<void> applyEffects() async {
    final eq = Map<String, dynamic>.from(settings['eq'] as Map);
    final st = Map<String, dynamic>.from(settings['stage'] as Map);
    final pos = (st['pos'] as List).cast<num>();
    final fx = previewFx ?? StudioFx.fromJson(current?.version?['fx'] as Map?);
    await engine.setEffects(engineEffects(
      eqOn: eq['on'] == true, gains: (eq['gains'] as List).map((e) => (e as num).toDouble()).toList(),
      stageOn: st['on'] == true, venue: st['venue'] as String? ?? defaultVenue,
      u: pos[0].toDouble(), depth: pos[1].toDouble(), fx: fx));
  }

  // ------------------------------------------------------------------ moteur
  void _onEvent(EngineEvent e) {
    switch (e.type) {
      case 'pos':
        position.value = e.pos;
        if (e.playing != playing) {
          playing = e.playing;
          notifyListeners();
        }
      case 'ended':
        next(auto: true);
      case 'interrupted':
        playing = false;
        notifyListeners();
      case 'error':
        error = e.msg;
        notifyListeners();
      case 'remote':
        switch (e.cmd) {
          case 'play':
            if (!playing) toggle();
          case 'pause':
            if (playing) toggle();
          case 'toggle':
            toggle();
          case 'next':
            next();
          case 'prev':
            prev();
          case 'seek':
            seek(e.pos);
        }
    }
  }

  // ------------------------------------------------------------------ reprendre où on s'était arrêté
  void saveSession() {
    if (settings['resume'] != true || current == null) return;
    settings.data['resume_state'] = {'queue': queue, 'original': original, 'index': index, 'pos': position.value,
      'context': context};
    settings.save();
  }

  /// Au lancement : la file, le son et le moment d'avant, EN PAUSE.
  Future<void> restoreSession() async {
    final st = settings['resume_state'];
    if (settings['resume'] != true || st is! Map || st['queue'] is! List) return;
    final old = (st['queue'] as List).cast<String>();
    final q = old.where((i) => lib.get(i) != null).toList();
    if (q.isEmpty) return;
    final idx = ((st['index'] ?? 0) as num).toInt();
    final cur = idx >= 0 && idx < old.length ? old[idx] : null;
    var pos = ((st['pos'] ?? 0) as num).toDouble();
    var i = cur == null ? 0 : q.indexOf(cur);
    if (i < 0) {
      i = 0;
      pos = 0;
    }
    queue = q;
    original = ((st['original'] as List?) ?? q).cast<String>().where((x) => lib.get(x) != null).toList();
    context = st['context'] as String?;
    await _playIndex(i, start: pos > 1 ? pos : 0, autoplay: false);
  }

  // ------------------------------------------------------------------ statistiques d'écoute (Wrapped)
  void _countListening() {
    final id = currentId;
    if (!playing || id == null) return;
    final f = Paths.file('stats.json');
    final d = readJson(f, {'days': {}});
    final day = DateTime.now().toIso8601String().substring(0, 10);
    final days = Map<String, dynamic>.from(d['days'] as Map? ?? {});
    final rec = Map<String, dynamic>.from(days[day] as Map? ?? {});
    rec[id] = ((rec[id] ?? 0) as num) + 5;
    days[day] = rec;
    try {
      writeJson(f, {'days': days});
    } catch (_) {}
  }

  // ------------------------------------------------------------------ minuteur de sommeil
  void setSleep(int? minutes) {
    _sleepTimer?.cancel();
    sleepAt = minutes == null ? null : DateTime.now().add(Duration(minutes: minutes));
    if (minutes != null) {
      _sleepTimer = Timer(Duration(minutes: minutes), () async {
        final v = (settings['volume'] as num?)?.toDouble() ?? 1;
        for (var k = 10; k >= 0 && settings['sleep_fade'] != false; k--) {   // fondu de 10 s avant la pause
          await engine.setVolume(v * k / 10);
          await Future<void>.delayed(const Duration(seconds: 1));
        }
        if (playing) await toggle();
        await engine.setVolume(v);
        sleepAt = null;
        notifyListeners();
      });
    }
    notifyListeners();
  }

  @override
  void dispose() {
    _saveTimer?.cancel();
    _statsTimer?.cancel();
    _sleepTimer?.cancel();
    saveSession();
    super.dispose();
  }

  String debugState() => jsonEncode({'queue': queue.length, 'index': index, 'playing': playing});
}
