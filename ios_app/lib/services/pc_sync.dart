// Recevoir des playlists depuis 4tafy sur PC, sans serveur en ligne : le PC affiche un QR code, l'iPhone le scanne
// (appareil photo), ouvre 4tafy et lit les playlists directement sur le PC, sur le même Wi-Fi.
// Les sons dans un format lisible par l'iPhone (m4a, mp3…) sont copiés depuis le PC ; les autres (WebM / Opus de
// YouTube) sont retéléchargés depuis la même vidéo YouTube.
import '../core/i18n.dart';
import '../core/library.dart';
import 'importer.dart';
import 'net.dart';

/// Lien envoyé par le PC : « fourtafy://recevoir?h=192.168.1.20:8766&k=clé » (ou l'adresse http de la page du PC).
/// Partage en ligne (site 4tafy, depuis la 1.28) : « fourtafy://recevoir?u=https://…/s/<code>&k=<code> » ou
/// directement l'adresse https du partage : mêmes adresses (manifest, audio…), sans être sur le même Wi-Fi.
class PcLink {
  final String host, key;
  final String? online;      // adresse https du partage en ligne
  const PcLink(this.host, this.key, [this.online]);

  String get base => online ?? 'http://$host';
  bool get isOnline => online != null;

  static PcLink? parse(String text) {
    final s = text.trim();
    final u = Uri.tryParse(s);
    if (u == null) return null;
    final online = _online(u);
    if (online != null) return online;
    final k = u.queryParameters['k'] ?? '';
    if (k.isEmpty) return null;
    var h = u.queryParameters['h'] ?? '';
    if (h.isEmpty && u.scheme == 'http' && u.host.isNotEmpty) h = '${u.host}:${u.hasPort ? u.port : 80}';
    if (!RegExp(r'^[0-9A-Za-z.\-]+:\d+$').hasMatch(h)) return null;
    return PcLink(h, k);
  }

  static final _share = RegExp(r'^(https://[0-9A-Za-z.\-]+)/s/([A-Za-z0-9]{10})/?$');

  static PcLink? _online(Uri u) {
    var addr = '';
    if (u.scheme == 'fourtafy' && (u.queryParameters['u'] ?? '').isNotEmpty) {
      addr = u.queryParameters['u']!;
    } else if (u.scheme == 'https') {
      addr = 'https://${u.host}${u.path}';
    }
    final m = _share.firstMatch(addr);
    if (m == null) return null;
    return PcLink(Uri.parse(m.group(1)!).host, m.group(2)!, '${m.group(1)}/s/${m.group(2)}');
  }
}

class PcPlaylist {
  final String id, name;
  final List<String> trackIds;
  final bool hasCover;
  PcPlaylist(this.id, this.name, this.trackIds, this.hasCover);
}

class PcOffer {
  final PcLink link;
  final String pcName;
  final List<PcPlaylist> playlists;
  final Map<String, Map<String, dynamic>> tracks;
  PcOffer(this.link, this.pcName, this.playlists, this.tracks);
}

/// Liste des playlists proposées par le PC.
Future<PcOffer> fetchOffer(PcLink link) async {
  final Map d;
  try {
    d = await getJson('${link.base}/manifest?k=${Uri.encodeQueryComponent(link.key)}') as Map;
  } on HttpError catch (e) {
    if (link.isOnline) {
      throw Exception(e.code == 409
          ? tr('Le PC envoie encore les sons : réessaie dans un instant.')
          : e.code == 404
              ? tr('Lien expiré : ce partage a été supprimé ou a dépassé 7 jours.')
              : trf('Le site 4tafy a répondu une erreur (HTTP {})', [e.code]));
    }
    throw Exception(e.code == 403
        ? tr('Le PC a refusé : le QR code a changé. Rescanne celui affiché sur le PC.')
        : trf('Le PC a répondu une erreur (HTTP {})', [e.code]));
  } catch (_) {
    if (link.isOnline) throw Exception(tr('Site 4tafy injoignable : vérifie ta connexion internet.'));
    throw Exception(tr('PC introuvable. Vérifie que l\'iPhone et le PC sont sur le même Wi-Fi et que la fenêtre '
        '« Envoyer vers l\'iPhone » est ouverte sur le PC.'));
  }
  final tracks = <String, Map<String, dynamic>>{
    for (final e in ((d['tracks'] ?? {}) as Map).entries) e.key as String: Map<String, dynamic>.from(e.value as Map)
  };
  return PcOffer(link, (d['pc'] ?? 'PC') as String, [
    for (final p in (d['playlists'] as List? ?? []))
      PcPlaylist(p['id'] as String, (p['name'] ?? '') as String, List<String>.from(p['tracks'] as List? ?? []),
          p['cover'] == true),
  ], tracks);
}

/// Range les playlists choisies dans la bibliothèque. Une playlist du même nom est complétée (pas de doublon).
/// Renvoie le nombre de sons à récupérer.
int receive(PcOffer offer, List<PcPlaylist> chosen, Library lib, Importer importer) {
  final k = Uri.encodeQueryComponent(offer.link.key);
  var n = 0;
  for (final pl in chosen) {
    final existing = lib.playlists.where((p) => p.name == pl.name).firstOrNull;
    final p = existing ?? lib.createPlaylist(pl.name.isEmpty ? tr('Nouvelle playlist') : pl.name);
    if (existing == null && pl.hasCover) importer.playlistCoverFrom(p.id, '${offer.link.base}/plcover/${pl.id}?k=$k');
    for (final tid in pl.trackIds) {
      final t = offer.tracks[tid];
      if (t == null) continue;
      n++;
      final title = (t['title'] ?? '') as String, artist = (t['artist'] ?? '') as String;
      final sourceId = (t['source_id'] ?? '') as String;
      final url = (t['url'] ?? '') as String;
      final vid = RegExp(r'(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})').firstMatch(url)?.group(1) ??
          RegExp(r'^Youtube:([A-Za-z0-9_-]{11})$').firstMatch(sourceId)?.group(1);
      // sans pochette sur le PC, l'image de la vidéo YouTube est prise au téléchargement
      final cover = t['cover'] == true ? '${offer.link.base}/cover/$tid?k=$k' : '';
      final extra = <String, dynamic>{
        if (t['liked'] == true) 'liked': true,
        if (t['query'] is Map) 'query': t['query'],
        if (url.isNotEmpty) 'url': url,
      };
      final playable = t['audio'] as String?;      // extension si le fichier est lisible par l'iPhone
      importer.add(ImportJob(
        title: title, artist: artist, album: (t['album'] ?? '') as String,
        duration: ((t['duration'] ?? 0) as num).toDouble(),
        cover: cover, source: (t['source'] ?? 'pc') as String,
        sourceId: sourceId.isNotEmpty ? sourceId : 'pc:$tid',
        playlistId: p.id, key: 'pc:$tid', extra: extra,
        fileUrl: playable != null ? '${offer.link.base}/audio/$tid?k=$k' : null,
        fileExt: playable ?? 'm4a',
        videoId: playable == null ? vid : null,
      ));
    }
  }
  return n;
}
