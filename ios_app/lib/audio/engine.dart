// Moteur audio : AVAudioEngine sur iPhone (AppDelegate.swift, avec tous les effets), mpv sur PC (tests, sans
// effets). Le reste de l'app ne voit que cette interface.
import 'dart:async';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:media_kit/media_kit.dart' as mk;

/// Événement du moteur : position, fin du son, commande de l'écran verrouillé / du casque, interruption.
class EngineEvent {
  final String type;     // pos | ended | remote | interrupted | error
  final double pos;
  final bool playing;
  final String cmd;      // play | pause | toggle | next | prev | seek
  final String msg;
  const EngineEvent(this.type, {this.pos = 0, this.playing = false, this.cmd = '', this.msg = ''});
}

/// iPhone : garde l'écran allumé (pendant un envoi : iOS met l'app en pause quand l'écran se verrouille).
Future<void> keepAwake(bool on) async {
  if (!Platform.isIOS) return;
  try {
    await const MethodChannel('fourtafy/audio').invokeMethod<void>('keepAwake', {'on': on});
  } catch (_) {}
}

abstract class AudioEngine {
  Stream<EngineEvent> get events;
  /// Ouvre un fichier ; renvoie sa durée (s).
  Future<double> open(String path, {double start = 0, bool autoplay = true});
  Future<void> play();
  Future<void> pause();
  Future<void> stop();
  Future<void> seek(double seconds);
  Future<void> setVolume(double v);
  /// Réglages des effets (voir effects.dart → EffectsState.toEngine()).
  Future<void> setEffects(Map<String, Object?> fx);
  Future<void> setNowPlaying({required String title, required String artist, required String album,
      required String art, required double duration});
  bool get supportsEffects;

  static AudioEngine create() => Platform.isIOS ? IosEngine() : MpvEngine();
}

class IosEngine implements AudioEngine {
  static const _ch = MethodChannel('fourtafy/audio');
  static const _ev = EventChannel('fourtafy/audio/events');
  late final Stream<EngineEvent> _events = _ev.receiveBroadcastStream().map((e) {
    final m = Map<String, Object?>.from(e as Map);
    return EngineEvent(m['type'] as String? ?? '', pos: (m['pos'] as num?)?.toDouble() ?? 0,
        playing: m['playing'] == true, cmd: m['cmd'] as String? ?? '', msg: m['msg'] as String? ?? '');
  }).asBroadcastStream();

  @override
  Stream<EngineEvent> get events => _events;
  @override
  bool get supportsEffects => true;

  @override
  Future<double> open(String path, {double start = 0, bool autoplay = true}) async {
    final r = await _ch.invokeMethod('open', {'path': path, 'start': start, 'autoplay': autoplay});
    return ((r as Map?)?['duration'] as num?)?.toDouble() ?? 0;
  }

  @override
  Future<void> play() => _ch.invokeMethod('play');
  @override
  Future<void> pause() => _ch.invokeMethod('pause');
  @override
  Future<void> stop() => _ch.invokeMethod('stop');
  @override
  Future<void> seek(double seconds) => _ch.invokeMethod('seek', {'pos': seconds});
  @override
  Future<void> setVolume(double v) => _ch.invokeMethod('volume', {'v': v});
  @override
  Future<void> setEffects(Map<String, Object?> fx) => _ch.invokeMethod('effects', fx);
  @override
  Future<void> setNowPlaying({required String title, required String artist, required String album,
      required String art, required double duration}) =>
      _ch.invokeMethod('nowPlaying', {'title': title, 'artist': artist, 'album': album, 'art': art,
        'duration': duration});
}

/// PC (tests) : mpv via media_kit, sans effets.
class MpvEngine implements AudioEngine {
  final mk.Player _p = mk.Player();
  final _ctrl = StreamController<EngineEvent>.broadcast();
  bool _playing = false;
  double _pos = 0;
  Completer<double>? _dur;

  MpvEngine() {
    _p.stream.position.listen((d) {
      _pos = d.inMilliseconds / 1000;
      _ctrl.add(EngineEvent('pos', pos: _pos, playing: _playing));
    });
    _p.stream.playing.listen((v) => _playing = v);
    _p.stream.completed.listen((done) {
      if (done) _ctrl.add(const EngineEvent('ended'));
    });
    _p.stream.duration.listen((d) {
      if (d > Duration.zero && _dur != null && !_dur!.isCompleted) _dur!.complete(d.inMilliseconds / 1000);
    });
    _p.stream.error.listen((e) => _ctrl.add(EngineEvent('error', msg: e)));
  }

  @override
  Stream<EngineEvent> get events => _ctrl.stream;
  @override
  bool get supportsEffects => false;

  @override
  Future<double> open(String path, {double start = 0, bool autoplay = true}) async {
    _dur = Completer<double>();
    await _p.open(mk.Media(path, start: Duration(milliseconds: (start * 1000).round())), play: autoplay);
    _playing = autoplay;
    return _dur!.future.timeout(const Duration(seconds: 5), onTimeout: () => 0);
  }

  @override
  Future<void> play() async {
    _playing = true;
    await _p.play();
  }

  @override
  Future<void> pause() async {
    _playing = false;
    await _p.pause();
  }

  @override
  Future<void> stop() => _p.stop();
  @override
  Future<void> seek(double seconds) => _p.seek(Duration(milliseconds: (seconds * 1000).round()));
  @override
  Future<void> setVolume(double v) => _p.setVolume(v * 100);
  @override
  Future<void> setEffects(Map<String, Object?> fx) async {}
  @override
  Future<void> setNowPlaying({required String title, required String artist, required String album,
      required String art, required double duration}) async {}
}
