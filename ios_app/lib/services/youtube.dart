// YouTube : recherche, choix de la bonne version (même score que matcher.py de la version PC) et téléchargement.
// Sur iPhone, l'audio est pris en AAC (m4a) : c'est le format que le lecteur natif d'Apple lit (l'Opus en WebM,
// non). Sur PC (tests), le meilleur flux disponible.
import 'dart:io';
import 'dart:math';

import 'package:youtube_explode_dart/youtube_explode_dart.dart';

import '../core/norm.dart';
import 'js_solver.dart';
import 'net.dart';

/// Recherche (pas besoin de déchiffrement).
final yt = YoutubeExplode();

YoutubeExplode? _dl;

/// Client de téléchargement : avec le déchiffrement des liens (moteur JavaScript de l'appareil).
Future<YoutubeExplode> _downloader() async {
  if (_dl != null) return _dl!;
  try {
    _dl = YoutubeExplode(jsSolver: await EmbeddedEJSSolver.init());
  } catch (_) {
    _dl = YoutubeExplode();          // sans déchiffrement : certains sons passeront quand même
  }
  return _dl!;
}

const _variants = [
  'remix', 'rmx', 'live', 'acoustic', 'acoustique', 'cover', 'reprise', 'karaoke', 'instrumental', 'sped up',
  'speed up', 'spedup', 'slowed', 'nightcore', '8d', 'reverb', 'bass boosted', 'boosted', 'extended', 'radio edit',
  'edit', 'mashup', 'piano', 'guitar', 'violin', '1 hour', '10 hours', '1h', 'reaction', 'tutorial', 'lesson',
  'fan made', 'fanmade', 'tribute', 'originally performed', 'parody', 'chipmunk', 'lofi', 'lo fi', 'remastered',
  'remaster', 'demo', 'acapella', 'a cappella', 'concert', 'version', 'vip', 'bootleg', 'tiktok', 'loop', 'mix',
  'clean', 'dirty', 'unplugged', 'orchestral',
];

bool _hasWord(String hay, String phrase) => RegExp('(^| )${RegExp.escape(phrase)}( |\$)').hasMatch(hay);

class Candidate {
  final String id, title, channel;
  final double? duration;
  final int views;
  double score = 0;
  double? diff;
  Candidate(this.id, this.title, this.channel, this.duration, this.views);
  String get url => 'https://www.youtube.com/watch?v=$id';
}

/// Note un candidat : titre, artiste, chaîne officielle (« Artiste - Topic »), autres versions, durée.
void score(Candidate c, String title, String artist, double duration) {
  final ct = norm(c.title), ch = norm(c.channel), full = norm(title), core = coreTitle(title);
  final artists = splitArtists(artist);
  final main = artists.isEmpty ? '' : artists.first;
  var s = 0.0;
  final words = core.split(' ').where((w) => w.isNotEmpty).toList();
  final found = words.where((w) => _hasWord(ct, w)).length;
  s += 45 * found / max(1, words.length);
  var rest = ct;
  for (final a in artists) {
    rest = rest.replaceAll(a, ' ');
  }
  s += 10 * similarity(core, norm(rest));
  if (main.isNotEmpty && (ct.contains(main) || ch.contains(main))) {
    s += 20;
  } else if (main.isNotEmpty) {
    s -= 15;
  }
  if (artists.length > 1 && artists.skip(1).any((a) => ct.contains(a) || ch.contains(a))) s += 4;
  if (ch.endsWith(' topic') && main.isNotEmpty && ch.contains(main)) {
    s += 18;                          // « Artiste - Topic » = audio officiel du label
  } else if (ch.replaceAll(' ', '').contains('vevo') || (main.isNotEmpty && ch == main)) {
    s += 8;
  }
  if (ct.contains('official audio') || ct.contains('audio officiel')) s += 5;
  for (final v in _variants) {
    if (_hasWord(ct, v) && !_hasWord(full, v)) {
      s -= 30;
      break;
    }
  }
  if (duration > 0 && c.duration != null && c.duration! > 0) {
    final d = (c.duration! - duration).abs();
    c.diff = d;
    s += d <= 2 ? 30 : d <= 5 ? 22 : d <= 10 ? 10 : d <= 20 ? -5 : d <= 45 ? -25 : -50;
  }
  s += min(6.0, log(c.views + 1) / ln10);
  c.score = (s * 10).round() / 10;
}

Future<List<Candidate>> searchVideos(String q, {int n = 10}) async {
  final res = await yt.search.search(q);
  return [
    for (final v in res.take(n))
      Candidate(v.id.value, v.title, v.author, v.duration?.inSeconds.toDouble(), v.engagement.viewCount)
  ];
}

/// Meilleure version YouTube d'un son (titre, artiste, durée exacte du catalogue). (candidat, sûr ?)
Future<(Candidate?, bool)> bestMatch(String title, String artist, double duration) async {
  final q = artist.isEmpty ? title : '$artist - $title';
  final cands = <String, Candidate>{for (final c in await searchVideos(q)) c.id: c};
  void rank() {
    for (final c in cands.values) {
      score(c, title, artist, duration);
    }
  }

  rank();
  var best = cands.values.fold<Candidate?>(null, (b, c) => b == null || c.score > b.score ? c : b);
  if (best == null || best.score < 70 || (best.diff != null && best.diff! > 6)) {
    final main = splitArtists(artist).isEmpty ? '' : artistNames(artist).first;
    for (final c in await searchVideos('$main ${coreTitle(title)} audio')) {
      cands.putIfAbsent(c.id, () => c);
    }
    rank();
    best = cands.values.fold<Candidate?>(null, (b, c) => b == null || c.score > b.score ? c : b);
  }
  if (best == null) return (null, false);
  return (best, best.score >= 70 && (best.diff == null || best.diff! <= 10));
}

/// Infos d'une vidéo (titre, chaîne, durée).
Future<Video> videoInfo(String url) => yt.videos.get(url);

/// Vidéos d'une playlist YouTube (toute la playlist, sans limite).
Future<(String, List<Video>)> playlistVideos(String url) async {
  final p = await yt.playlists.get(url);
  final vids = await yt.playlists.getVideos(p.id).toList();
  return (p.title, vids);
}

/// Flux audio d'une vidéo : on essaie plusieurs « clients » YouTube (le premier refusé, on passe au suivant).
/// Le dernier client qui a marché est essayé en premier la fois suivante (pas d'essais ratés à chaque son).
const _clientOrder = <List<YoutubeApiClient>?>[
  null,
  [YoutubeApiClient.androidVr],
  [YoutubeApiClient.tv],
  [YoutubeApiClient.safari],
];
var _goodClient = 0;

Future<StreamManifest> _manifest(YoutubeExplode y, String videoId) async {
  Object? last;
  final order = [_goodClient, for (var i = 0; i < _clientOrder.length; i++) if (i != _goodClient) i];
  for (final i in order) {
    try {
      final m = await y.videos.streamsClient.getManifest(videoId, ytClients: _clientOrder[i]);
      if (m.audioOnly.any((a) => a.url.host.isNotEmpty)) {
        _goodClient = i;
        return m;
      }
    } catch (e) {
      last = e;
    }
  }
  throw Exception('YouTube refuse ce son pour le moment (${last ?? 'aucun flux audio'})');
}

/// Téléchargement par morceaux (vrai par défaut) : YouTube bride un long téléchargement à peu près à la vitesse de
/// lecture, pas les petits morceaux. 4 morceaux de 1 Mo à la fois = plusieurs fois plus rapide.
var chunkedDownloads = true;
const _chunk = 1 << 20;
const _chunkWorkers = 4;

Future<List<int>> _range(Uri url, int a, int b) async {
  Object? last;
  for (var attempt = 0; attempt < 3; attempt++) {
    try {
      final r = await client.get(Uri.parse('$url&range=$a-$b'), headers: {'User-Agent': browserUA})
          .timeout(const Duration(seconds: 30));
      if ((r.statusCode == 200 || r.statusCode == 206) && r.bodyBytes.length == b - a + 1) return r.bodyBytes;
      last = 'HTTP ${r.statusCode}';
    } catch (e) {
      last = e;
    }
  }
  throw Exception('morceau refusé ($last)');
}

Future<void> _chunked(Uri url, int total, File tmp, void Function(double)? progress) async {
  final n = (total + _chunk - 1) ~/ _chunk;
  final ready = <int, List<int>>{};
  var next = 0, flushed = 0, got = 0;
  final sink = tmp.openWrite();
  try {
    Future<void> worker() async {
      while (next < n) {
        final i = next++;
        final a = i * _chunk, b = min(total, a + _chunk) - 1;
        ready[i] = await _range(url, a, b);
        got += b - a + 1;
        if (progress != null) progress(got / total);
        while (ready.containsKey(flushed)) {        // écrit dans l'ordre, au fur et à mesure
          sink.add(ready.remove(flushed)!);
          flushed++;
        }
      }
    }

    await Future.wait([for (var k = 0; k < min(_chunkWorkers, n); k++) worker()]);
  } finally {
    await sink.close();
  }
  if (flushed != n) throw Exception('téléchargement incomplet');
}

/// Télécharge l'audio d'une vidéo dans [folder], en AAC (m4a) : le format que le lecteur d'Apple lit
/// nativement (le même sur PC pendant les tests). Renvoie le fichier écrit.
Future<AudioOnlyStreamInfo> _pickAudio(YoutubeExplode y, String videoId) async {
  final manifest = await _manifest(y, videoId);
  final audios = manifest.audioOnly.where((a) => a.url.host.isNotEmpty).toList()
    ..sort((a, b) => b.bitrate.bitsPerSecond.compareTo(a.bitrate.bitsPerSecond));
  final mp4 = audios.where((a) => a.container == StreamContainer.mp4).toList();
  return mp4.isNotEmpty ? mp4.first : audios.first;
}

String _extOf(AudioOnlyStreamInfo a) => a.container == StreamContainer.mp4 ? 'm4a' : a.container.name;

/// Adresse directe du fichier audio d'une vidéo (pour un téléchargement confié à iOS) : adresse, extension, taille.
/// « range » couvre tout le fichier : c'est ainsi que YouTube sert les flux sans les ralentir.
Future<(String, String, int)> audioStream(String videoId) async {
  final pick = await _pickAudio(await _downloader(), videoId);
  final total = pick.size.totalBytes;
  final url = total > 0 ? '${pick.url}&range=0-${total - 1}' : pick.url.toString();
  return (url, _extOf(pick), total);
}

Future<File> downloadAudio(String videoId, Directory folder, {void Function(double)? progress}) async {
  final y = await _downloader();
  final pick = await _pickAudio(y, videoId);
  final ext = _extOf(pick);
  final file = File('${folder.path}${Platform.pathSeparator}Youtube_$videoId.$ext');
  final tmp = File('${file.path}.part');
  final total = pick.size.totalBytes;
  var fast = false;
  if (chunkedDownloads && total > 0) {
    try {
      await _chunked(pick.url, total, tmp, progress);
      fast = true;
    } catch (_) {}                       // refusé par morceaux : on reprend en un seul flux, comme avant
  }
  if (!fast) {
    var got = 0;
    final sink = tmp.openWrite();
    try {
      await for (final chunk in y.videos.streamsClient.get(pick)) {
        sink.add(chunk);
        got += chunk.length;
        if (progress != null && total > 0) progress(got / total);
      }
    } finally {
      await sink.close();
    }
  }
  if (file.existsSync()) file.deleteSync();
  tmp.renameSync(file.path);
  return file;
}

String videoThumb(String id) => 'https://i.ytimg.com/vi/$id/hqdefault.jpg';
