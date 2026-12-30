// État global de l'app : un seul lecteur, une seule bibliothèque, partagés par tous les écrans.
// Tâches de fond au lancement : reprise, paroles manquantes, nouvelles sorties, mise à jour.
import 'dart:async';

import 'package:material_ui/material_ui.dart';

import 'audio/player.dart';
import 'core/i18n.dart';
import 'core/library.dart';
import 'core/store.dart';
import 'core/theme.dart';
import 'services/deezer.dart';
import 'services/extras.dart';
import 'services/importer.dart';
import 'services/sync.dart';

late Settings settings;
late Library library;
late PlayerController player;
late Importer importer;
late SyncService deviceSync;
late Follow follow;
late Discover discover;
late LyricsIndex lyricsIndex;
final notifier = Notifier();

final messengerKey = GlobalKey<ScaffoldMessengerState>();
final rootNav = GlobalKey<NavigatorState>();

/// Change d'onglet (0 Accueil, 1 Rechercher, 2 Bibliothèque).
void Function(int tab)? selectTab;

/// Sorties récentes des artistes écoutés / suivis (page d'accueil).
final releases = ValueNotifier<List<OnlineItem>>([]);
/// Mise à jour disponible (bandeau de la page d'accueil).
final update = ValueNotifier<UpdateInfo?>(null);

Palette get pal => palette(settings['preset'] as String? ?? '', settings['accent'] as String? ?? '');

void toast(String msg, {String? action, VoidCallback? onAction, Duration duration = const Duration(seconds: 3)}) {
  final m = messengerKey.currentState;
  if (m == null) return;
  m.hideCurrentSnackBar();
  m.showSnackBar(SnackBar(content: Text(msg), duration: duration, persist: false,
      action: action == null ? null : SnackBarAction(label: action, onPressed: onAction ?? () {})));
}

/// Supprimer des sons : retirés tout de suite, fichiers effacés seulement si on n'a pas appuyé sur « Annuler ».
void deleteTracks(List<String> ids) {
  final saved = [for (final id in ids) if (library.get(id) != null) Map<String, dynamic>.from(library.get(id)!.data)];
  final where = <String, List<(String, int)>>{};
  for (final p in library.playlists) {
    for (var i = 0; i < p.trackIds.length; i++) {
      if (ids.contains(p.trackIds[i])) where.putIfAbsent(p.trackIds[i], () => []).add((p.id, i));
    }
  }
  player.forget(ids);
  library.removeTracks(ids, deleteFiles: false);
  var undone = false;
  final m = messengerKey.currentState;
  m?.hideCurrentSnackBar();
  m?.showSnackBar(SnackBar(persist: false, duration: const Duration(seconds: 4),
    content: Text(plural(ids.length, '{} son supprimé', '{} sons supprimés')),
    action: SnackBarAction(label: tr('Annuler'), onPressed: () {
      undone = true;
      for (final d in saved) {
        library.tracks[d['id'] as String] = Track(d);
      }
      for (final e in where.entries) {
        for (final (pid, i) in e.value) {
          final p = library.playlist(pid);
          if (p != null && !p.trackIds.contains(e.key)) p.trackIds.insert(i.clamp(0, p.trackIds.length), e.key);
        }
      }
      library.save();
    }),
  )).closed.then((_) {
    if (undone) return;
    for (final d in saved) {
      library.tracks[d['id'] as String] = Track(d);
    }
    library.removeTracks([for (final d in saved) d['id'] as String]);
  });
}

// ------------------------------------------------------------------ Découvertes en fin de playlist
Future<List<Track>>? _nextDiscoveries;

void watchQueueEnd() {
  player.addListener(() {
    final last = player.queue.isNotEmpty && player.index == player.queue.length - 1;
    if (last && player.playing && _nextDiscoveries == null && _discoverWanted()) {
      _nextDiscoveries = discover.suggest(player.queue.reversed.take(10).toList(),
          n: settings['discover_single'] == true ? 1 : 3);
    }
  });
  player.onQueueEnd = () async {
    if (!_discoverWanted()) return false;
    final f = _nextDiscoveries ?? discover.suggest(player.queue.reversed.take(10).toList(),
        n: settings['discover_single'] == true ? 1 : 3);
    _nextDiscoveries = null;
    final found = await f;
    if (found.isEmpty) return false;
    final ids = [for (final t in found) t.id];
    player.queue.addAll(ids);
    player.original.addAll(ids);
    toast(plural(ids.length, 'Découverte : {} son ajouté à la suite', 'Découvertes : {} sons ajoutés à la suite'));
    return true;
  };
}

bool _discoverWanted() => settings['discover'] == true && player.repeat == repeatOff;

// ------------------------------------------------------------------ au lancement
Future<void> backgroundChecks() async {
  unawaited(lyricsIndex.prefetch());
  await Future<void>.delayed(const Duration(seconds: 6));
  try {
    final items = await loadReleases(releaseArtists(library, follow));
    releases.value = items;
    final fresh = follow.newReleases(items);
    for (final it in fresh.take(3)) {
      await notifier.show(tr('Nouvelle sortie'), '${it.artist} · ${it.title}');
    }
  } catch (_) {}
  try {
    final now = DateTime.now().millisecondsSinceEpoch ~/ 1000;
    update.value = await checkUpdate();
    settings['last_update_check'] = now;
  } catch (_) {}
}
