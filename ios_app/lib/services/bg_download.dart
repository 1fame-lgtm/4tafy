// Téléchargements confiés à iOS (session d'arrière-plan d'Apple) : une fois lancés, ils continuent quand l'app est
// fermée ou l'iPhone verrouillé. Les sons trouvés sont rangés dans la bibliothèque dès que l'app revient (ou tout de
// suite si elle est ouverte). Seulement sur iPhone : sur PC (tests), l'ancien téléchargement direct est utilisé.
import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:background_downloader/background_downloader.dart';

import '../core/i18n.dart';

const _group = 'fourtafy';
bool _ready = false;

/// Vrai quand les téléchargements d'arrière-plan sont disponibles (iPhone, après [initBackgroundDownloads]).
bool get backgroundDownloads => _ready;

/// Appelé quand un téléchargement se termine : informations du son, chemin du fichier (ou null) et erreur.
typedef BackgroundDone = Future<void> Function(Map<String, dynamic> info, String? path, String? error);
BackgroundDone? _onDone;

Future<void> initBackgroundDownloads(BackgroundDone onDone) async {
  if (!Platform.isIOS) return;
  _onDone = onDone;
  try {
    final d = FileDownloader();
    d.registerCallbacks(group: _group, taskStatusCallback: _status);
    d.configureNotificationForGroup(_group,
        running: TaskNotification('4tafy', tr('Ajout de sons : {numFinished} sur {numTotal}')),
        complete: TaskNotification('4tafy', tr('Sons ajoutés à ta bibliothèque')),
        groupNotificationId: 'fourtafy-ajouts');
    // les sons finis pendant que l'app était fermée arrivent ici (via _status)
    await d.start(autoCleanDatabase: true);
    _ready = true;
  } catch (_) {
    _ready = false;                      // on garde le téléchargement direct
  }
}

Future<void> _status(TaskStatusUpdate u) async {
  final s = u.status;
  if (s != TaskStatus.complete && s != TaskStatus.failed && s != TaskStatus.notFound && s != TaskStatus.canceled) {
    return;
  }
  Map<String, dynamic> info;
  try {
    info = jsonDecode(u.task.metaData) as Map<String, dynamic>;
  } catch (_) {
    return;
  }
  String? path, err;
  if (s == TaskStatus.complete) {
    path = await u.task.filePath();
  } else {
    err = u.exception?.description ?? s.name;
  }
  await _onDone?.call(info, path, err);
}

/// Confie le téléchargement à iOS. Renvoie false si iOS l'a refusé (on télécharge alors directement).
Future<bool> downloadInBackground({required String url, required String filename, required String title,
    required Map<String, dynamic> info}) async {
  if (!_ready) return false;
  try {
    final task = DownloadTask(
      url: url, filename: filename, baseDirectory: BaseDirectory.applicationDocuments, directory: '4tafy/music',
      group: _group, updates: Updates.status, retries: 2, metaData: jsonEncode(info), displayName: title,
    );
    return await FileDownloader().enqueue(task);
  } catch (_) {
    return false;
  }
}
