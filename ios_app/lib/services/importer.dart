// Import de sons : liens (YouTube, Spotify, Deezer), résultats de recherche, playlists, fichiers, envoi depuis le PC.
// Une file d'attente, 4 téléchargements à la fois, sans limite de nombre. Pour Spotify / Deezer, la bonne version est
// retrouvée sur YouTube (titre, artiste, durée exacte), comme sur la version PC.
import 'dart:async';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import '../core/i18n.dart';
import '../core/library.dart';
import '../core/norm.dart';
import '../core/paths.dart';
import 'deezer.dart';
import 'bg_download.dart';
import 'net.dart';
import 'share_link.dart';
import 'spotify.dart';
import 'youtube.dart';

/// Ce qu'il faut importer : un son du catalogue (titre/artiste/durée, la vidéo est cherchée sur YouTube) ou une
/// vidéo YouTube précise.
class ImportJob {
  final String title, artist, album, cover, sourceId, source;
  final double duration;
  final String? videoId;      // vidéo YouTube précise (lien YouTube)
  final String? playlistId;   // playlist où ranger le son
  final String key;           // clé de l'élément en ligne (pour l'état des boutons « Ajouter »)
  final String? fileUrl;      // fichier audio envoyé par le PC (copié tel quel, sans passer par YouTube)
  final String fileExt;
  final Map<String, dynamic> extra;   // champs repris du PC (j'aime, écoutes, titre d'origine…)
  final bool direct;          // téléchargé par l'app elle-même (pas confié à iOS), ex. nouvel essai après un échec
  ImportJob({required this.title, required this.artist, this.album = '', this.cover = '', this.duration = 0,
      this.sourceId = '', this.source = 'search', this.videoId, this.playlistId, this.key = '', this.fileUrl,
      this.fileExt = 'm4a', this.extra = const {}, this.direct = false});
}

/// Téléchargements en même temps (YouTube supporte bien 4 ; au-delà, il bloque plus souvent).
const parallelDownloads = 4;

class Importer extends ChangeNotifier {
  final Library lib;
  Importer(this.lib);

  final _queue = <ImportJob>[];
  int running = 0, done = 0, total = 0;
  int downloading = 0;                             // sons confiés à iOS, pas encore arrivés
  String status = '';
  final Set<String> pending = {};                  // clés en cours
  final _doneCtrl = StreamController<(String, Track?, String?)>.broadcast();
  /// (clé, son ajouté ou null, erreur)
  Stream<(String, Track?, String?)> get finished => _doneCtrl.stream;

  bool get busy => running > 0 || _queue.isNotEmpty || downloading > 0;

  void add(ImportJob j) {
    _queue.add(j);
    if (j.key.isNotEmpty) pending.add(j.key);
    total++;
    notifyListeners();
    _pump();
  }

  void _pump() {
    while (running < parallelDownloads && _queue.isNotEmpty) {
      final j = _queue.removeAt(0);
      running++;
      // délai max par son : jamais d'ajout qui tourne à l'infini (YouTube qui ne répond plus…)
      _run(j).timeout(const Duration(minutes: 4), onTimeout: () {
        _finish(j, null, tr('YouTube ne répond pas, réessaie plus tard'));
        return false;
      }).then((handedOff) {
        running--;
        if (handedOff) {
          downloading++;           // compté comme fini quand iOS aura livré le fichier
        } else {
          done++;
        }
        if (_queue.isEmpty && running == 0 && downloading > 0) {
          status = trf('Téléchargement de {} sons (continue même app fermée)', [downloading]);
        }
        if (!busy) {
          status = '';
          done = total = 0;
        }
        notifyListeners();
        _pump();
      });
    }
  }

  /// Renvoie vrai si le téléchargement a été confié à iOS (il se termine plus tard, même app fermée).
  Future<bool> _run(ImportJob j) async {
    status = trf('Ajout : {}', [j.title]);
    notifyListeners();
    try {
      // déjà là ? (même source, ou même titre + artiste)
      final existing = lib.findBySource(j.sourceId) ?? (j.videoId == null ? lib.findByKey(j.title, j.artist) : null);
      if (existing != null && existing.exists) {
        if (j.playlistId != null) lib.addToPlaylist(j.playlistId!, [existing.id]);
        _finish(j, existing, null);
        return false;
      }
      if (j.fileUrl != null) {
        await _fromPc(j);
        return false;
      }
      var vid = j.videoId;
      var match = 'ok';
      var ytTitle = '';
      var title = j.title, artist = j.artist, duration = j.duration;
      if (vid == null) {
        final (best, sure) = await bestMatch(j.title, j.artist, j.duration);
        if (best == null) throw Exception(tr('introuvable sur YouTube'));
        vid = best.id;
        ytTitle = best.title;
        if (!sure) match = 'uncertain';
      } else if (title.isEmpty) {
        final v = await videoInfo(vid);
        (title, artist) = splitVideoTitle(v.title, v.author);
        duration = v.duration?.inSeconds.toDouble() ?? 0;
        ytTitle = v.title;
      }
      if (backgroundDownloads && !j.direct) {
        final (url, ext, _) = await audioStream(vid);
        final handed = await downloadInBackground(url: url, filename: 'Youtube_$vid.$ext',
            title: title.isEmpty ? vid : title, info: {
          'key': j.key, 'title': title, 'artist': artist, 'album': j.album, 'duration': duration, 'source': j.source,
          'source_id': j.sourceId.isNotEmpty ? j.sourceId : 'Youtube:$vid', 'vid': vid, 'match': match,
          'yt_title': ytTitle, 'playlist': j.playlistId, 'cover': j.cover, 'extra': j.extra,
          if (j.source == 'spotify' || j.source == 'deezer') 'query': {'title': j.title, 'artist': j.artist},
        });
        if (handed) {
          status = trf('Ajout : {}', [title]);
          return true;
        }
      }
      final file = await downloadAudio(vid, Paths.music);
      final t = lib.addTrack({
        'title': title, 'artist': artist, 'album': j.album, 'duration': duration,
        'path': Paths.relative(file.path), 'source': j.source,
        'source_id': j.sourceId.isNotEmpty ? j.sourceId : 'Youtube:$vid',
        'url': 'https://www.youtube.com/watch?v=$vid', 'match': match, 'yt_title': ytTitle,
        if (j.source == 'spotify' || j.source == 'deezer') 'query': {'title': j.title, 'artist': j.artist},
        ...j.extra,
      });
      await _saveCover(t, j.cover.isNotEmpty ? j.cover : videoThumb(vid));
      if (j.playlistId != null) lib.addToPlaylist(j.playlistId!, [t.id]);
      _finish(j, t, null);
    } catch (e) {
      _finish(j, null, e.toString().replaceFirst('Exception: ', ''));
    }
    return false;
  }

  /// Un téléchargement confié à iOS est fini (app ouverte, ou au retour dans l'app s'il a fini pendant qu'elle était
  /// fermée) : le son entre dans la bibliothèque. En cas d'échec, nouvel essai en téléchargement direct.
  Future<void> finishBackground(Map<String, dynamic> info, String? path, String? error) async {
    final key = info['key'] as String? ?? '';
    final vid = info['vid'] as String? ?? '';
    if (downloading > 0) {
      downloading--;
      done++;
    }
    try {
      if (path == null || !File(path).existsSync()) {
        if (vid.isEmpty) return;
        add(ImportJob(title: info['title'] as String? ?? '', artist: info['artist'] as String? ?? '',
            album: info['album'] as String? ?? '', cover: info['cover'] as String? ?? '',
            duration: (info['duration'] as num? ?? 0).toDouble(), videoId: vid, source: info['source'] as String? ?? 'youtube',
            sourceId: info['source_id'] as String? ?? 'Youtube:$vid', playlistId: info['playlist'] as String?, key: key,
            extra: (info['extra'] as Map?)?.cast<String, dynamic>() ?? const {}, direct: true));
        return;
      }
      final sid = info['source_id'] as String? ?? 'Youtube:$vid';
      final pid = info['playlist'] as String?;
      var t = lib.findBySource(sid);
      if (t == null || !t.exists) {
        final name = path.split(Platform.pathSeparator).last;
        t = lib.addTrack({
          'title': info['title'], 'artist': info['artist'], 'album': info['album'] ?? '', 'duration': info['duration'] ?? 0,
          'path': 'music/$name', 'source': info['source'] ?? 'youtube', 'source_id': sid,
          'url': 'https://www.youtube.com/watch?v=$vid', 'match': info['match'] ?? 'ok', 'yt_title': info['yt_title'] ?? '',
          if (info['query'] != null) 'query': info['query'],
          ...?(info['extra'] as Map?)?.cast<String, dynamic>(),
        });
        final cover = info['cover'] as String? ?? '';
        await _saveCover(t, cover.isNotEmpty ? cover : videoThumb(vid));
      }
      if (pid != null && lib.playlists.any((p) => p.id == pid)) lib.addToPlaylist(pid, [t.id]);
      pending.remove(key);
      _doneCtrl.add((key, t, null));
    } finally {
      if (!busy) {
        status = '';
        done = total = 0;
      }
      notifyListeners();
    }
  }

  /// Son envoyé par le PC : le fichier est copié directement (réseau local, bien plus rapide que YouTube).
  Future<void> _fromPc(ImportJob j) async {
    final file = File('${Paths.music.path}${Platform.pathSeparator}pc_${newId()}.${j.fileExt}');
    final tmp = File('${file.path}.part');
    // le PC peut d'abord convertir le son en MP3 (WebM / Opus de YouTube) : on lui laisse le temps
    final r = await client.send(http.Request('GET', Uri.parse(j.fileUrl!))).timeout(const Duration(minutes: 4));
    if (r.statusCode != 200) throw Exception(trf('Le PC a refusé le fichier (HTTP {})', [r.statusCode]));
    final sink = tmp.openWrite();
    try {
      await r.stream.pipe(sink);
    } finally {
      await sink.close().catchError((_) {});
    }
    tmp.renameSync(file.path);
    final t = lib.addTrack({
      'title': j.title, 'artist': j.artist, 'album': j.album, 'duration': j.duration,
      'path': Paths.relative(file.path), 'source': j.source, 'source_id': j.sourceId,
      ...j.extra,
    });
    if (j.cover.isNotEmpty) await _saveCover(t, j.cover);
    if (j.playlistId != null) lib.addToPlaylist(j.playlistId!, [t.id]);
    _finish(j, t, null);
  }

  void _finish(ImportJob j, Track? t, String? err) {
    pending.remove(j.key);
    _doneCtrl.add((j.key, t, err));
  }

  Future<void> _saveCover(Track t, String url) async {
    try {
      final bytes = await getBytes(url);
      final f = File('${Paths.covers.path}${Platform.pathSeparator}${t.id}.jpg');
      f.writeAsBytesSync(bytes);
      lib.update(t.id, {'cover': Paths.relative(f.path)});
    } catch (_) {}
  }

  // ------------------------------------------------------------------ entrées
  /// Un son trouvé en ligne (recherche, page Artiste, nouvelles sorties…).
  void addOnline(OnlineItem it, {String? playlistId}) => add(ImportJob(
      title: it.title, artist: it.artist, album: it.album, cover: it.cover, duration: it.duration,
      sourceId: it.key, source: it.kind == 'youtube' ? 'youtube' : 'deezer', playlistId: playlistId, key: it.key,
      videoId: it.kind == 'youtube' ? it.key.split(':').last : null));

  /// Un lien collé : YouTube (vidéo / playlist), Spotify, Deezer. Renvoie un message pour l'utilisateur.
  Future<String> addLink(String url, {String? playlistId, bool newPlaylist = true}) async {
    url = url.trim();
    final shared = SharedPlaylist.parse(url);
    if (shared != null) {   // lien de partage 4tafy : la playlist est dans le lien
      final first = shared.tracks.where((t) => t.videoId.isNotEmpty).firstOrNull;
      final pid = newPlaylist ? _playlistFor(shared.name, first == null ? '' : videoThumb(first.videoId)) : playlistId;
      for (final t in shared.tracks) {
        final vid = t.videoId.isEmpty ? null : t.videoId;
        add(ImportJob(title: t.title, artist: t.artist, duration: t.duration, videoId: vid, source: 'youtube',
            sourceId: vid == null ? '' : 'Youtube:$vid', playlistId: pid,
            key: vid == null ? '${t.artist} - ${t.title}' : 'Youtube:$vid'));
      }
      return trf('« {} » : {} sons en cours d\'ajout', [shared.name, shared.tracks.length]);
    }
    if (url.contains('spotify')) {
      final (name, cover, tracks, cut) = await spotifyFetch(url);
      final pid = tracks.length > 1 && newPlaylist ? _playlistFor(name, cover) : playlistId;
      for (final t in tracks) {
        add(ImportJob(title: t.title, artist: t.artist, duration: t.duration, sourceId: t.uri, source: 'spotify',
            playlistId: pid, key: t.uri));
      }
      if (cut) {
        return trf('{} sons Spotify en cours d\'ajout. Spotify ne montre que les 100 premiers : ajoute ta clé '
            'Spotify dans les Réglages pour avoir toute la playlist.', [tracks.length]);
      }
      return trf('{} sons Spotify en cours d\'ajout', [tracks.length]);
    }
    if (url.contains('deezer')) {
      final c = await deezerCollection(url);
      final tracks = (c['tracks'] as List).cast<OnlineItem>();
      final pid = tracks.length > 1 && newPlaylist ? _playlistFor(c['name'] as String, c['cover'] as String) : playlistId;
      for (final it in tracks) {
        addOnline(it, playlistId: pid);
      }
      return trf('{} sons Deezer en cours d\'ajout', [tracks.length]);
    }
    if (url.contains('list=') && (url.contains('youtube.com') || url.contains('youtu.be'))) {
      final (name, vids) = await playlistVideos(url);
      final pid = newPlaylist ? _playlistFor(name, vids.isEmpty ? '' : videoThumb(vids.first.id.value)) : playlistId;
      for (final v in vids) {
        final (title, artist) = splitVideoTitle(v.title, v.author);
        add(ImportJob(title: title, artist: artist, duration: v.duration?.inSeconds.toDouble() ?? 0,
            videoId: v.id.value, source: 'youtube', sourceId: 'Youtube:${v.id.value}', playlistId: pid,
            key: 'Youtube:${v.id.value}'));
      }
      return trf('{} sons YouTube en cours d\'ajout', [vids.length]);
    }
    final id = RegExp(r'(?:v=|youtu\.be/|shorts/|music\.youtube\.com/watch\?v=)([A-Za-z0-9_-]{11})').firstMatch(url);
    if (id != null) {
      add(ImportJob(title: '', artist: '', videoId: id.group(1), source: 'youtube',
          sourceId: 'Youtube:${id.group(1)}', playlistId: playlistId, key: 'Youtube:${id.group(1)}'));
      return tr('Son YouTube en cours d\'ajout');
    }
    throw Exception(tr('Lien non reconnu (YouTube, Spotify ou Deezer)'));
  }

  /// Importer une playlist Deezer trouvée par la recherche (même nom et pochette).
  Future<int> addDeezerPlaylist(OnlinePlaylist p) async {
    final c = await deezerCollection(p.link);
    final tracks = (c['tracks'] as List).cast<OnlineItem>();
    final pid = _playlistFor(p.title, p.thumb);
    for (final it in tracks) {
      addOnline(it, playlistId: pid);
    }
    return tracks.length;
  }

  String _playlistFor(String name, String coverUrl) {
    final p = lib.createPlaylist(name.isEmpty ? tr('Nouvelle playlist') : name);
    playlistCoverFrom(p.id, coverUrl);
    return p.id;
  }

  /// Pochette d'une playlist téléchargée en arrière-plan.
  void playlistCoverFrom(String pid, String coverUrl) {
    if (coverUrl.isEmpty) return;
    getBytes(coverUrl).then((b) {
      final f = File('${Paths.covers.path}${Platform.pathSeparator}pl_$pid.jpg')..writeAsBytesSync(b);
      lib.updatePlaylist(pid, {'cover': Paths.relative(f.path)});
    }).catchError((_) {});
  }

  /// Fichiers audio choisis dans l'app Fichiers : copiés dans 4tafy.
  int addFiles(List<File> files, {String? playlistId}) {
    var n = 0;
    final ids = <String>[];
    for (final f in files) {
      try {
        final name = f.uri.pathSegments.last;
        final dest = File('${Paths.music.path}${Platform.pathSeparator}local_${newId()}_$name');
        f.copySync(dest.path);
        var base = name.replaceAll(RegExp(r'\.[A-Za-z0-9]+$'), '');
        var artist = '';
        if (base.contains(' - ')) {
          final i = base.indexOf(' - ');
          artist = base.substring(0, i).trim();
          base = base.substring(i + 3).trim();
        }
        final t = lib.addTrack({'title': base, 'artist': artist, 'path': Paths.relative(dest.path), 'source': 'local'});
        ids.add(t.id);
        n++;
      } catch (_) {}
    }
    if (playlistId != null) lib.addToPlaylist(playlistId, ids);
    return n;
  }
}

/// « Artiste - Titre (Official Video) » → (titre, artiste), sinon (titre, chaîne).
(String, String) splitVideoTitle(String title, String channel) {
  var t = title.replaceAll(RegExp(r'\s*[\(\[](?:official|clip|audio|video|lyrics?|paroles|visuali[sz]er|hd|hq|4k)[^\)\]]*[\)\]]',
      caseSensitive: false), '').trim();
  var a = channel.replaceAll(' - Topic', '').trim();
  if (t.contains(' - ')) {
    final i = t.indexOf(' - ');
    final left = t.substring(0, i).trim(), right = t.substring(i + 3).trim();
    final ch = norm(a);
    final swap = ch.isNotEmpty && norm(right).contains(ch) && !norm(left).contains(ch);
    (a, t) = swap ? (right, left) : (left, right);
  }
  return (t, a);
}
