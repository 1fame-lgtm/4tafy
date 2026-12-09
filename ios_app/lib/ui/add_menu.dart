// Page « Recevoir depuis le PC » (QR code affiché par 4tafy sur PC) et création de playlist.
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../services/pc_sync.dart';
import 'now_playing.dart';
import 'widgets.dart';

Future<void> newPlaylist(BuildContext context) async {
  final name = await askText(context, tr('Nouvelle playlist'), hint: tr('Nom'));
  if (name == null || name.trim().isEmpty) return;
  library.createPlaylist(name.trim());
  toast(trf('Playlist « {} » créée', [name.trim()]));
}

/// Ouvre la page de réception (dans l'onglet courant).
void openReceive(PcLink? link) => pushInTabOrRoot(ReceivePage(link: link));

void pushInTabOrRoot(Widget page) {
  if (pushInTab != null) {
    pushInTab!(page);
  } else {
    rootNav.currentState?.push(MaterialPageRoute<void>(builder: (_) => page));
  }
}

// ============================================================================ recevoir du PC
class ReceivePage extends StatefulWidget {
  final PcLink? link;
  final PcOffer? offer;     // déjà chargée (captures d'écran)
  const ReceivePage({super.key, this.link, this.offer});
  @override
  State<ReceivePage> createState() => _ReceivePageState();
}

class _ReceivePageState extends State<ReceivePage> {
  PcOffer? offer;
  String? error;
  bool loading = false;
  final chosen = <String>{};

  @override
  void initState() {
    super.initState();
    if (widget.offer != null) {
      offer = widget.offer;
      chosen.addAll(widget.offer!.playlists.map((p) => p.id));
    } else if (widget.link != null) {
      _load(widget.link!);
    }
  }

  Future<void> _load(PcLink link) async {
    setState(() {
      loading = true;
      error = null;
    });
    try {
      final o = await fetchOffer(link);
      if (!mounted) return;
      setState(() {
        offer = o;
        chosen
          ..clear()
          ..addAll(o.playlists.map((p) => p.id));
        loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        error = e.toString().replaceFirst('Exception: ', '');
        loading = false;
      });
    }
  }

  Future<void> _pasteLink() async {
    final d = await Clipboard.getData(Clipboard.kTextPlain);
    var link = PcLink.parse(d?.text ?? '');
    if (link == null && mounted) {
      final t = await askText(context, tr('Lien affiché sur le PC'), hint: 'http://192.168.…');
      link = PcLink.parse(t ?? '');
      if (t != null && link == null) toast(tr('Ce lien ne vient pas de 4tafy sur PC'));
    }
    if (link != null) await _load(link);
  }

  void _receive() {
    final o = offer!;
    final list = [for (final p in o.playlists) if (chosen.contains(p.id)) p];
    if (list.isEmpty) return;
    HapticFeedback.mediumImpact();
    final n = receive(o, list, library, importer);
    toast(plural(n, '{} son en cours de réception', '{} sons en cours de réception'));
    Navigator.of(context).maybePop();
  }

  int get _count {
    final o = offer;
    if (o == null) return 0;
    return o.playlists.where((p) => chosen.contains(p.id)).fold(0, (a, p) => a + p.trackIds.length);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(tr('Recevoir du PC'), style: titleStyle(18))),
    body: AnimatedSwitcher(
      duration: const Duration(milliseconds: 220),
      child: loading
          ? Center(key: const ValueKey('load'), child: CircularProgressIndicator(color: pal.accent))
          : offer == null
              ? _howTo()
              : _choose(offer!),
    ),
  );

  Widget _step(int n, String text) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 8),
    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Container(
        width: 28, height: 28, alignment: Alignment.center,
        decoration: BoxDecoration(color: pal.accent.withValues(alpha: 0.16), shape: BoxShape.circle),
        child: Text('$n', style: TextStyle(color: pal.accent, fontWeight: FontWeight.w700)),
      ),
      const SizedBox(width: 12),
      Expanded(child: Padding(padding: const EdgeInsets.only(top: 4), child: Text(text, style: TextStyle(
          color: pal.text, fontSize: 15, height: 1.3)))),
    ]),
  );

  Widget _howTo() => ListView(key: const ValueKey('how'), padding: const EdgeInsets.all(gap), children: [
    Icon(Icons.qr_code_scanner_rounded, size: 56, color: pal.accent),
    const SizedBox(height: 12),
    Text(tr('Copie tes playlists du PC sur ton iPhone, sans compte ni serveur.'), textAlign: TextAlign.center,
        style: titleStyle(17, w: FontWeight.w600)),
    const SizedBox(height: 20),
    _step(1, tr('Sur le PC, fais un clic droit sur une playlist, puis « Envoyer vers l\'iPhone ».')),
    _step(2, tr('Scanne le QR code avec l\'appareil photo de l\'iPhone (même Wi-Fi que le PC).')),
    _step(3, tr('Touche « Ouvrir dans 4tafy », choisis les playlists, c\'est tout.')),
    if (error != null) ...[
      const SizedBox(height: 12),
      Text(error!, textAlign: TextAlign.center, style: const TextStyle(color: Color(0xFFFF453A), fontSize: 14)),
    ],
    const SizedBox(height: 24),
    Center(child: PillButton(tr('J\'ai copié le lien du PC'), icon: Icons.content_paste_rounded, onTap: _pasteLink)),
  ]);

  Widget _choose(PcOffer o) => Column(key: const ValueKey('choose'), children: [
    Padding(
      padding: const EdgeInsets.fromLTRB(gap, 4, gap, 8),
      child: Row(children: [
        Icon(Icons.computer_rounded, color: pal.subtext, size: 20),
        const SizedBox(width: 8),
        Expanded(child: Text(trf('Connecté à {}', [o.pcName]), maxLines: 1, overflow: TextOverflow.ellipsis,
            style: subStyle(14))),
        TextButton(
          onPressed: () => setState(() => chosen.length == o.playlists.length
              ? chosen.clear()
              : chosen.addAll(o.playlists.map((p) => p.id))),
          child: Text(chosen.length == o.playlists.length ? tr('Tout décocher') : tr('Tout cocher'),
              style: TextStyle(color: pal.accent)),
        ),
      ]),
    ),
    Expanded(
      child: o.playlists.isEmpty
          ? EmptyNote(Icons.queue_music_rounded, tr('Aucune playlist choisie sur le PC.'))
          : ListView.builder(
              itemCount: o.playlists.length,
              itemBuilder: (context, i) {
                final p = o.playlists[i];
                final on = chosen.contains(p.id);
                return CheckboxListTile(
                  value: on,
                  activeColor: pal.accent,
                  checkColor: pal.onAccent,
                  controlAffinity: ListTileControlAffinity.leading,
                  onChanged: (v) => setState(() => v == true ? chosen.add(p.id) : chosen.remove(p.id)),
                  title: Text(p.name, maxLines: 1, overflow: TextOverflow.ellipsis,
                      style: titleStyle(15.5, w: FontWeight.w600)),
                  subtitle: Text(plural(p.trackIds.length, '{} titre', '{} titres'), style: subStyle()),
                );
              },
            ),
    ),
    SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(gap, 8, gap, 12),
        child: SizedBox(
          width: double.infinity,
          child: PillButton(plural(_count, 'Recevoir {} son', 'Recevoir {} sons'), icon: Icons.download_rounded,
              filled: true, onTap: _count == 0 ? null : _receive),
        ),
      ),
    ),
  ]);
}
