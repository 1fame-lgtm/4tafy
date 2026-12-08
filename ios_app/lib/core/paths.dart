// Dossiers de l'app. Sur iPhone, le dossier de l'app CHANGE à chaque mise à jour : la bibliothèque garde donc des
// chemins RELATIFS (« music/abc.m4a »), résolus ici au lancement.
import 'dart:io';

import 'package:path_provider/path_provider.dart';

class Paths {
  static late Directory root;

  static Future<void> init() async {
    final docs = await getApplicationDocumentsDirectory();
    root = Directory('${docs.path}${Platform.pathSeparator}4tafy');
    for (final d in [root, music, covers, lyrics]) {
      if (!d.existsSync()) d.createSync(recursive: true);
    }
  }

  static Directory _sub(String name) => Directory('${root.path}${Platform.pathSeparator}$name');
  static Directory get music => _sub('music');
  static Directory get covers => _sub('covers');
  static Directory get lyrics => _sub('lyrics');
  static File file(String name) => File('${root.path}${Platform.pathSeparator}$name');

  /// « music/abc.m4a » → chemin complet (et l'inverse avec [relative]).
  static String absolute(String rel) {
    if (rel.isEmpty) return rel;
    if (File(rel).isAbsolute) return rel;
    return '${root.path}${Platform.pathSeparator}${rel.replaceAll('/', Platform.pathSeparator)}';
  }

  static String relative(String path) {
    final base = root.path + Platform.pathSeparator;
    return path.startsWith(base) ? path.substring(base.length).replaceAll('\\', '/') : path;
  }
}
