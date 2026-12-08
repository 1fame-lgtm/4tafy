// Langue de l'interface : l'app est écrite en français ; en anglais, tr() traduit avec le dictionnaire en.dart.
// Textes avec une partie variable : trf('{} titres', [n]) (le modèle « {} titres » est traduit puis rempli).
import 'en.dart';

String lang = 'fr';

String tr(String fr) => lang == 'fr' ? fr : (en[fr] ?? fr);

String trf(String template, List<Object?> args) {
  var t = tr(template);
  for (final a in args) {
    final i = t.indexOf('{}');
    if (i < 0) break;
    t = t.replaceRange(i, i + 2, '$a');
  }
  return t;
}

/// « 1 titre » / « 3 titres ».
String plural(int n, String one, String many) => trf(n > 1 ? many : one, [n]);
