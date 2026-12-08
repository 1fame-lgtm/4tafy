// Comparaison souple des titres et artistes (même logique que matcher.py de la version PC).

const Map<String, String> _accents = {
  'à': 'a', 'á': 'a', 'â': 'a', 'ã': 'a', 'ä': 'a', 'å': 'a', 'ç': 'c', 'è': 'e', 'é': 'e', 'ê': 'e', 'ë': 'e',
  'ì': 'i', 'í': 'i', 'î': 'i', 'ï': 'i', 'ñ': 'n', 'ò': 'o', 'ó': 'o', 'ô': 'o', 'õ': 'o', 'ö': 'o', 'ù': 'u',
  'ú': 'u', 'û': 'u', 'ü': 'u', 'ý': 'y', 'ÿ': 'y', 'œ': 'oe', 'æ': 'ae', 'ß': 'ss', '’': "'",
};

/// Sans accents, en minuscules, sans ponctuation : « Ma Cité ! » → « ma cite ».
String norm(String? s) {
  var t = (s ?? '').toLowerCase();
  final b = StringBuffer();
  for (final ch in t.split('')) {
    b.write(_accents[ch] ?? ch);
  }
  t = b.toString().replaceAll('&', ' and ').replaceAll(r'$', 's');
  t = t.replaceAll(RegExp(r'[^a-z0-9]+'), ' ');
  return t.replaceAll(RegExp(r'\s+'), ' ').trim();
}

final _artistSep = RegExp(r'(\s*(?:,|\bfeat\.|\bfeat\b|\bft\.|\bft\b|\bx\b|\bwith\b)\s*)', caseSensitive: false);

/// « A feat. B, C » → [A, B, C] (« A & B » reste entier : c'est souvent un duo).
List<String> artistNames(String? text) {
  final parts = <String>[];
  for (final p in (text ?? '').split(_artistSep)) {
    final t = p.trim();
    if (t.isNotEmpty && !_artistSep.hasMatch(p) && t.toLowerCase() != 'feat.' && t.toLowerCase() != 'ft.') {
      parts.add(t);
    }
  }
  return parts.isEmpty && (text ?? '').trim().isNotEmpty ? [text!.trim()] : parts;
}

/// Artistes normalisés (pour comparer).
List<String> splitArtists(String? text) =>
    (text ?? '').split(RegExp(r',|&| feat\.? | ft\.? | x | with ', caseSensitive: false))
        .map(norm).where((e) => e.isNotEmpty).toList();

/// « Titre (feat. X) - Remastered 2011 » → « titre ».
String coreTitle(String? title) {
  var t = (title ?? '').replaceAll(RegExp(r'[\(\[][^\)\]]*[\)\]]'), ' ');
  t = t.split(RegExp(r'\s[-–—]\s')).first;
  t = t.split(RegExp(r'\s(feat|ft|featuring)\.?\s', caseSensitive: false)).first;
  return norm(t);
}

/// Clé qui dit si un son est déjà dans la bibliothèque : le titre COMPLET compte.
String trackKey(String? title, String? artist) {
  final a = splitArtists(artist);
  return '${norm(title)}|${a.isEmpty ? '' : a.first}';
}

/// Similarité 0..1 (ratio de Ratcliff/Obershelp, comme difflib.SequenceMatcher).
double similarity(String a, String b) {
  if (a.isEmpty && b.isEmpty) return 1;
  if (a.isEmpty || b.isEmpty) return 0;
  int matches(String s1, String s2) {
    if (s1.isEmpty || s2.isEmpty) return 0;
    var best = 0, bi = 0, bj = 0;
    final m = List.generate(s1.length + 1, (_) => List.filled(s2.length + 1, 0));
    for (var i = 1; i <= s1.length; i++) {
      for (var j = 1; j <= s2.length; j++) {
        if (s1[i - 1] == s2[j - 1]) {
          m[i][j] = m[i - 1][j - 1] + 1;
          if (m[i][j] > best) {
            best = m[i][j];
            bi = i;
            bj = j;
          }
        }
      }
    }
    if (best == 0) return 0;
    return best +
        matches(s1.substring(0, bi - best), s2.substring(0, bj - best)) +
        matches(s1.substring(bi), s2.substring(bj));
  }

  return 2.0 * matches(a, b) / (a.length + b.length);
}

/// Durée « 3:07 » / « 1:02:03 ».
String fmtTime(num seconds) {
  final s = seconds.isFinite ? seconds.round() : 0;
  final h = s ~/ 3600, m = (s % 3600) ~/ 60, sec = s % 60;
  String two(int v) => v.toString().padLeft(2, '0');
  return h > 0 ? '$h:${two(m)}:${two(sec)}' : '$m:${two(sec)}';
}

/// Durée totale « 1 h 54 min » / « 12 min ».
String fmtTotal(num seconds) {
  final s = seconds.round();
  final h = s ~/ 3600, m = (s % 3600) ~/ 60;
  return h > 0 ? '$h h $m min' : '$m min';
}
