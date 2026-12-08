// Paroles pour le karaoké : LRCLIB (synchronisées), sinon Genius (texte seul) — même logique que la version PC.
// Cache : lyrics/<id>.json. Une version Studio reprend les paroles de son original (temps mis à l'échelle).
import 'dart:convert';
import 'dart:io';

import 'package:html/parser.dart' as html;

import '../core/library.dart';
import '../core/norm.dart';
import '../core/paths.dart';
import 'net.dart';

final speedWords = RegExp(r'sped\s*up|speed\s*up|spedup|slowed|nightcore|daycore|\bslow\b|\bfast\b', caseSensitive: false);
final _paren = RegExp(
    r'\s*[\(\[][^\)\]]*(feat|ft\.|remaster|version|edit|mix|live|official|audio|video|lyrics|sped|speed|slowed|'
    r'nightcore|reverb|8d|bass|boost|studio|visuali[sz]er|clip|clean|explicit)[^\)\]]*[\)\]]', caseSensitive: false);
final _tail = RegExp(r'\s[-–|]\s(?:\d{4}\s)?(?:[a-z]+\s)?(remaster|live|version|edit|sped|speed|slowed|nightcore|reverb|'
    r'super|ultra|8d|bass)', caseSensitive: false);
final _artistSplit = RegExp(r',|&| feat\.? | ft\.? | x | with ', caseSensitive: false);

/// « J'suis QLF (8D 21 %) (Studio) », « FUNK OSCURO - Ultra Slowed » → le vrai titre.
String cleanTitle(String title) {
  var t = title.replaceAll(_paren, '');
  final m = _tail.firstMatch(t);
  if (m != null) t = t.substring(0, m.start);
  t = t.replaceFirst(RegExp(r'^\s*song\s*:\s*-?\s*', caseSensitive: false), '');
  t = t.split(RegExp(r'\s(?:feat|ft|featuring)\.?\s', caseSensitive: false)).first;
  t = t.replaceAll(RegExp(r'^[\s\-–|]+|[\s\-–|]+$'), '');
  return t.isEmpty ? title.trim() : t;
}

bool _sameTitle(String a, String b) {
  a = norm(cleanTitle(a));
  b = norm(cleanTitle(b));
  if (a.isEmpty || b.isEmpty) return false;
  final short = a.length <= b.length ? a : b, long = a.length <= b.length ? b : a;
  return a == b || similarity(a, b) >= 0.82 || (short.length >= 4 && long.contains(short) && short.length >= 0.6 * long.length);
}

const _weak = {'mc', 'dj', 'lil', 'the', 'los', 'las', 'les', 'del', 'and', 'big', 'young', 'yung', 'feat', 'ft',
  'official', 'music', 'band', 'crew', 'gang', 'fra', 'remix'};

bool _sameArtist(List<String> ours, String theirs) {
  final th = norm(theirs);
  final words = th.split(' ').where((w) => w.length >= 3 && !_weak.contains(w)).toSet();
  for (final raw in ours) {
    final a = norm(raw);
    if (a.isEmpty) continue;
    if ((a.length >= 3 && th.contains(a)) || (th.length >= 3 && a.contains(th))) return true;
    if (a.split(' ').where((w) => w.length >= 3 && !_weak.contains(w)).toSet().intersection(words).isNotEmpty) return true;
  }
  return false;
}

bool _good(Map d) {
  final text = (d['syncedLyrics'] ?? d['plainLyrics'] ?? '') as String;
  return d['instrumental'] == true || (text.length > 80 && text.split('\n').length >= 4);
}

const _ua = '4tafy/1.0 (lecteur de musique open source)';

Future<Map<String, dynamic>?> _lrclib(List<String> artists, String title, double duration, bool speed) async {
  final main = artists.isEmpty ? '' : artists.first, name = cleanTitle(title);
  final cands = <Map<String, dynamic>>[];
  Future<void> ask(String path, Map<String, String> params) async {
    try {
      final q = params.entries.map((e) => '${e.key}=${Uri.encodeQueryComponent(e.value)}').join('&');
      final r = await getJson('https://lrclib.net/api/$path?$q', headers: {'User-Agent': _ua});
      if (r is List) {
        cands.addAll(r.cast<Map>().map((e) => Map<String, dynamic>.from(e)));
      } else if (r is Map) {
        cands.add(Map<String, dynamic>.from(r));
      }
    } catch (_) {}
  }

  Map<String, dynamic>? best() {
    final ok = cands.where((d) => _good(d) && _sameTitle((d['trackName'] ?? '') as String, name) &&
        (artists.isEmpty || _sameArtist(artists, (d['artistName'] ?? '') as String))).toList();
    final ref = speed ? 0 : duration;
    ok.sort((a, b) {
      int rank(Map d) => (d['syncedLyrics'] == null && d['instrumental'] != true) ? 1 : 0;
      final r = rank(a).compareTo(rank(b));
      if (r != 0 || ref == 0) return r;
      return (((a['duration'] ?? 0) as num) - ref).abs().compareTo((((b['duration'] ?? 0) as num) - ref).abs());
    });
    return ok.isEmpty ? null : ok.first;
  }

  bool synced(Map? b) => b != null && (b['syncedLyrics'] != null || b['instrumental'] == true);
  await ask('get', {'artist_name': main, 'track_name': name, if (duration > 0 && !speed) 'duration': '${duration.round()}'});
  await ask('search', {'track_name': name, 'artist_name': main});
  var b = best();
  if (synced(b)) return b;
  await ask('search', {'q': '$main $name'});
  b = best();
  if (synced(b)) return b;
  await ask('search', {'q': name});
  return best();
}

Future<Map<String, dynamic>?> _genius(List<String> artists, String title) async {
  final name = cleanTitle(title);
  final q = '${artists.isEmpty ? '' : artists.first} $name'.trim();
  final r = await getJson('https://genius.com/api/search/song?q=${Uri.encodeQueryComponent(q)}&per_page=5');
  final hits = <Map>[];
  for (final sec in ((r['response'] ?? {})['sections'] as List? ?? [])) {
    for (final h in (sec['hits'] as List? ?? [])) {
      hits.add(h['result'] as Map);
    }
  }
  Map? hit;
  for (final h in hits) {
    final who = (h['artist_names'] ?? (h['primary_artist'] ?? {})['name'] ?? '') as String;
    if (_sameTitle((h['title'] ?? '') as String, name) && (artists.isEmpty || _sameArtist(artists, who))) {
      hit = h;
      break;
    }
  }
  if (hit == null) return null;
  final page = await getText(hit['url'] as String);
  final doc = html.parse(page);
  final lines = <String>[];
  for (final block in doc.querySelectorAll('div[data-lyrics-container="true"]')) {
    for (final ex in block.querySelectorAll('[data-exclude-from-selection="true"]')) {
      ex.remove();
    }
    final htmlText = block.innerHtml.replaceAll(RegExp(r'<br\s*/?>'), '\n');
    final text = html.parse(htmlText).documentElement?.text ?? '';
    for (final l in text.split('\n')) {
      final t = l.trim();
      if (t.isNotEmpty && !(t.startsWith('[') && t.endsWith(']'))) lines.add(t);
    }
  }
  if (lines.isEmpty) {
    if (page.contains('This song is an instrumental')) {
      return {'instrumental': true, 'source': 'genius', 'trackName': hit['title'], 'artistName': hit['artist_names']};
    }
    return null;
  }
  return {'plainLyrics': lines.join('\n'), 'source': 'genius', 'trackName': hit['title'],
    'artistName': hit['artist_names'], 'url': hit['url']};
}

/// Meilleures paroles : LRCLIB (synchronisées), sinon Genius (texte seul).
Future<Map<String, dynamic>?> fetchLyrics(String artist, String title, double duration) async {
  final artists = artist.split(_artistSplit).map((a) => a.trim()).where((a) => a.isNotEmpty).toList();
  final speed = speedWords.hasMatch(title);
  final found = await _lrclib(artists, title, duration, speed);
  if (found != null && (found['syncedLyrics'] != null || found['instrumental'] == true)) return found;
  Map<String, dynamic>? g;
  try {
    g = await _genius(artists, title);
  } catch (_) {}
  if (found != null) {
    if (g != null && ((g['plainLyrics'] ?? '') as String).length > 1.5 * ((found['plainLyrics'] ?? '') as String).length) {
      return g;
    }
    return found;
  }
  return g;
}

File _cacheFile(String id) => File('${Paths.lyrics.path}${Platform.pathSeparator}$id.json');

Map<String, dynamic>? cachedLyrics(String id) {
  final f = _cacheFile(id);
  if (!f.existsSync()) return null;
  try {
    return Map<String, dynamic>.from(jsonDecode(f.readAsStringSync()) as Map);
  } catch (_) {
    return null;
  }
}

void saveLyrics(String id, Map<String, dynamic> d) => _cacheFile(id).writeAsStringSync(jsonEncode(d));

/// Version Studio d'un son de la bibliothèque : on reprend les paroles de l'original.
Map<String, dynamic>? _fromOriginal(Track t, Library lib) {
  final base = t.version?['base'] as String?;
  final orig = base != null ? lib.get(base) : null;
  final candidates = orig != null ? [orig] : lib.allTracks().where((o) =>
      o.id != t.id && o.version == null && norm(cleanTitle(o.title)) == norm(cleanTitle(t.title)) &&
      _sameArtist(artistNames(t.artist), o.artist));
  for (final o in candidates) {
    final d = cachedLyrics(o.id);
    if (d != null && (d['syncedLyrics'] != null || d['plainLyrics'] != null || d['instrumental'] == true)) {
      return Map<String, dynamic>.from(d)
        ..remove('_offset')
        ..['_rescale'] = true
        ..['duration'] = d['duration'] ?? o.duration
        ..['_from'] = o.id;
    }
  }
  return null;
}

/// Paroles d'un son (cache, sinon internet). {} si rien.
Future<Map<String, dynamic>> loadLyrics(Track t, Library lib, {bool force = false}) async {
  if (!force) {
    final c = cachedLyrics(t.id);
    if (c != null) return c;
  }
  var d = force ? null : _fromOriginal(t, lib);
  d ??= await fetchLyrics(t.queryArtist, t.queryTitle, t.duration) ?? {};
  if (d['syncedLyrics'] != null || d['plainLyrics'] != null || d['instrumental'] == true) saveLyrics(t.id, d);
  return d;
}

// --------------------------------------------------------------------------- analyse (karaoké)
class LyricWord {
  final double start, end;
  final String text;
  const LyricWord(this.start, this.end, this.text);
}

class LyricLine {
  final double start, end;
  final String text;
  final List<LyricWord> words;
  final bool dots;
  const LyricLine(this.start, this.end, this.text, this.words, {this.dots = false});
}

const dotsText = '•  •  •';
final _stamp = RegExp(r'\[(\d+):(\d+(?:[.:]\d+)?)\]');
final _wordStamp = RegExp(r'<(\d+):(\d+(?:[.:]\d+)?)>');

double _secs(String m, String s) => int.parse(m) * 60 + double.parse(s.replaceAll(':', '.'));

List<String> _splitWords(String text) => RegExp(r'\S+\s*').allMatches(text).map((m) => m.group(0)!).toList();

double _estimate(String text) => 0.45 + 0.085 * text.length;

/// Texte LRC → lignes avec les mots minutés (exacts si LRC « enrichi », sinon estimés).
List<LyricLine> parseLrc(String? lrc, {double trackDuration = 0, double lyricsDuration = 0, String title = '',
    bool rescale = false}) {
  final raw = <(double, String)>[];
  for (final row in (lrc ?? '').split('\n')) {
    final stamps = _stamp.allMatches(row).toList();
    if (stamps.isEmpty) continue;
    final body = row.replaceAll(_stamp, '');
    for (final m in stamps) {
      raw.add((_secs(m.group(1)!, m.group(2)!), body));
    }
  }
  raw.sort((a, b) => a.$1.compareTo(b.$1));
  var scale = 1.0;
  if (trackDuration > 0 && lyricsDuration > 0 && (rescale || speedWords.hasMatch(title))) {
    final r = trackDuration / lyricsDuration;
    if (r > 0.5 && r < 1.9 && (r - 1).abs() > 0.03) scale = r;
  }
  final lines = <LyricLine>[];
  for (var i = 0; i < raw.length; i++) {
    final start = raw[i].$1 * scale;
    final next = i + 1 < raw.length ? raw[i + 1].$1 * scale : null;
    final body = raw[i].$2;
    var text = body.replaceAll(_wordStamp, '').replaceAll(RegExp(r'\s+'), ' ').trim();
    if (text.isEmpty) continue;
    final words = <LyricWord>[];
    final stamped = _wordStamp.allMatches(body).toList();
    if (stamped.isNotEmpty) {
      final parts = body.split(RegExp(r'<\d+:\d+(?:[.:]\d+)?>')).skip(1).toList();
      final times = [for (final m in stamped) _secs(m.group(1)!, m.group(2)!) * scale];
      for (var k = 0; k < times.length && k < parts.length; k++) {
        final w = parts[k].replaceAll(RegExp(r'\s+'), ' ');
        if (w.trim().isEmpty) continue;
        final t1 = k + 1 < times.length ? times[k + 1] : (next != null ? (next - 0.1).clamp(times[k], times[k] + 0.6) : times[k] + 0.6);
        words.add(LyricWord(times[k], t1.toDouble(), w));
      }
      text = words.map((w) => w.text).join().trim();
    }
    double end;
    if (words.isNotEmpty) {
      end = words.last.end;
    } else {
      final est = _estimate(text);
      var dur = next == null ? est * 1.2 : (next - start) * 0.92;
      if (next != null && dur > est * 1.6) dur = est * 1.35;
      dur = dur < 0.35 ? 0.35 : dur;
      end = start + dur;
      final pieces = _splitWords(text);
      final weights = [for (final p in pieces) p.trim().length + 1.5];
      final total = weights.fold<double>(0, (a, b) => a + b);
      var t = start;
      for (var k = 0; k < pieces.length; k++) {
        final d = dur * weights[k] / total;
        words.add(LyricWord(t, t + d, pieces[k]));
        t += d;
      }
    }
    lines.add(LyricLine(start, end, text, words));
  }
  // « • • • » à l'intro et pendant les longues pauses instrumentales
  final out = <LyricLine>[];
  var prevEnd = 0.0;
  for (final ln in lines) {
    if (ln.start - prevEnd >= 5.0) {
      final s = prevEnd + (out.isEmpty ? 0.8 : 0.4), e = ln.start - 0.25;
      final pieces = _splitWords(dotsText);
      final step = (e - s) / pieces.length;
      out.add(LyricLine(s, e, dotsText,
          [for (var k = 0; k < pieces.length; k++) LyricWord(s + k * step, s + (k + 1) * step, pieces[k])], dots: true));
    }
    out.add(ln);
    prevEnd = ln.end;
  }
  return out;
}

List<LyricLine> plainLines(String? text) => [
  for (final l in (text ?? '').split('\n'))
    if (l.trim().isNotEmpty) LyricLine(0, 0, l.trim(), const [])
];

String lrcStamp(double t) {
  final m = (t ~/ 60).toString().padLeft(2, '0');
  final s = (t % 60).toStringAsFixed(2).padLeft(5, '0');
  return '[$m:$s]';
}
