// ignore_for_file: avoid_print
// Test rapide (sur PC) : recherche, meilleure version, téléchargement AAC.
import 'dart:io';
import 'package:fourtafy/services/youtube.dart';

Future<void> main() async {
  final (best, sure) = await bestMatch('Au DD', 'PNL', 227);
  print('meilleure version : ${best?.title} | ${best?.channel} | score ${best?.score} | sûr : $sure');
  final dir = Directory('${Directory.systemTemp.path}/yt_test')..createSync(recursive: true);
  final sw = Stopwatch()..start();
  final f = await downloadAudio(best!.id, dir);
  print('fichier : ${f.path.split(Platform.pathSeparator).last} | ${(f.lengthSync() / 1e6).toStringAsFixed(1)} Mo '
      '| ${sw.elapsed.inMilliseconds} ms');
  f.deleteSync();
  yt.close();
  exit(0);
}
