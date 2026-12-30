// Page « Synchroniser mes appareils » : créer une synchro, en rejoindre une avec un code, voir où elle en est.
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../services/sync_core.dart';
import 'add_menu.dart';
import 'look.dart';
import 'widgets.dart';

void openSync([String code = '']) => pushInTabOrRoot(SyncPage(code: code));

class SyncPage extends StatefulWidget {
  final String code;            // lu dans le QR code du PC
  const SyncPage({super.key, this.code = ''});
  @override
  State<SyncPage> createState() => _SyncPageState();
}

class _SyncPageState extends State<SyncPage> {
  @override
  void initState() {
    super.initState();
    if (widget.code.isNotEmpty && widget.code != deviceSync.code) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _join(widget.code));
    }
  }

  Future<bool> _ask(String title, String text, String yes) async => await showDialog<bool>(
    context: context,
    useRootNavigator: true,
    builder: (ctx) => AlertDialog(
      backgroundColor: pal.panel,
      title: Text(title, style: titleStyle(18)),
      content: Text(text, style: subStyle(14)),
      actions: [
        TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Annuler'), style: TextStyle(color: pal.subtext))),
        TextButton(onPressed: () => Navigator.pop(ctx, true), child: Text(yes, style: TextStyle(color: pal.accent))),
      ],
    ),
  ) == true;

  Future<void> _join(String code) async {
    if (await _ask(tr('Relier cet iPhone ?'), tr('Tes playlists, tes titres likés et tes écoutes deviennent les mêmes '
        'sur tous tes appareils. Rien n\'est supprimé : ce qu\'il y a ici et ailleurs est réuni.'), tr('Relier'))) {
      deviceSync.start(code);
    }
  }

  Future<void> _type() async {
    final t = await askText(context, tr('Code affiché sur l\'autre appareil'), hint: 'XXXX-XXXX-XXXX-XXXX-XXXX');
    if (t == null) return;
    final code = parseSyncCode(t);
    if (code.isEmpty) return toast(tr('Ce code n\'est pas bon : il fait 20 lettres et chiffres.'));
    deviceSync.start(code);
  }

  void _stop() => showActions(context, header: Text(tr('Arrêter la synchro'), style: titleStyle(17)), actions: [
    SheetAction(Icons.phone_iphone_rounded, tr('Seulement sur cet iPhone'), () => deviceSync.stop()),
    SheetAction(Icons.devices_rounded, tr('Sur tous mes appareils'), () => deviceSync.stop(everywhere: true), danger: true),
  ]);

  Widget _box(List<Widget> children) => Container(
    margin: const EdgeInsets.fromLTRB(gap, 14, gap, 0),
    padding: const EdgeInsets.all(18),
    decoration: BoxDecoration(color: pal.card, borderRadius: BorderRadius.circular(20)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: children),
  );

  Widget _button(String text, VoidCallback? onTap) => SizedBox(width: double.infinity, child: FilledButton(
    style: FilledButton.styleFrom(backgroundColor: pal.text, foregroundColor: pal.bg,
        minimumSize: const Size.fromHeight(46), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14))),
    onPressed: onTap,
    child: Text(text, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600)),
  ));

  List<Widget> _off() => [
    _box([
      Text(tr('Les mêmes playlists partout'), style: titleStyle(19)),
      const SizedBox(height: 8),
      Text(tr('Playlists, titres likés et écoutes : ton iPhone, ton PC et ton Linux restent à jour entre eux. '
          'Tout est chiffré ici avant de partir, le site 4tafy ne peut rien lire.'), style: subStyle(14.5)),
    ]),
    _box([
      Text(tr('4tafy est déjà sur ton PC'), style: titleStyle(16, w: FontWeight.w600)),
      const SizedBox(height: 6),
      Text(tr('Sur le PC : Paramètres, puis « Synchroniser mes appareils ». Scanne le QR code avec l\'appareil photo, '
          'ou tape le code ici.'), style: subStyle(14)),
      const SizedBox(height: 14),
      _button(tr('J\'ai un code'), _type),
    ]),
    _box([
      Text(tr('Commencer par cet iPhone'), style: titleStyle(16, w: FontWeight.w600)),
      const SizedBox(height: 6),
      Text(tr('4tafy crée un code, à taper ensuite sur tes autres appareils.'), style: subStyle(14)),
      const SizedBox(height: 14),
      _button(tr('Créer ma synchro'), () => deviceSync.start(newSyncCode())),
    ]),
  ];

  List<Widget> _on() {
    final s = deviceSync, get = s.toFetch.length, other = s.missing.length - get;
    return [
      _box([
        Row(children: [
          Icon(s.error.isEmpty ? Icons.cloud_done_outlined : Icons.cloud_off_outlined, color: pal.text),
          const SizedBox(width: 12),
          Expanded(child: Text(s.summary, style: TextStyle(color: pal.text, fontSize: 15.5, fontWeight: FontWeight.w600))),
        ]),
        const SizedBox(height: 14),
        _button(tr('Synchroniser'), s.busy ? null : s.sync),
      ]),
      _box([
        Text(tr('Ajouter un appareil'), style: titleStyle(16, w: FontWeight.w600)),
        const SizedBox(height: 6),
        Text(tr('Tape ce code dans 4tafy sur l\'autre appareil. Garde-le pour toi : il donne accès à tes playlists.'),
            style: subStyle(14)),
        const SizedBox(height: 12),
        FittedBox(fit: BoxFit.scaleDown, child: Text(showSyncCode(s.code), style: TextStyle(color: pal.text, fontSize: 19,
            fontWeight: FontWeight.w700, letterSpacing: 0.6))),
        const SizedBox(height: 14),
        _button(tr('Copier le code'), () {
          Clipboard.setData(ClipboardData(text: showSyncCode(s.code)));
          toast(tr('Code copié'));
        }),
      ]),
      _box([
        Row(children: [
          Expanded(child: Text(tr('Télécharger ici les sons ajoutés ailleurs'), style: TextStyle(color: pal.text, fontSize: 15.5))),
          const SizedBox(width: 8),
          Switch(value: s.auto, onChanged: (v) => s.auto = v),
        ]),
        if (get > 0) ...[
          const SizedBox(height: 10),
          Text(plural(get, '{} son à télécharger ici', '{} sons à télécharger ici'), style: subStyle(14)),
          const SizedBox(height: 10),
          _button(tr('Télécharger'), () {
            final n = s.fetchMissing();
            toast(n == 0 ? tr('Un ajout est déjà en cours, réessaie après.')
                : plural(n, '{} son en téléchargement', '{} sons en téléchargement'));
          }),
        ],
        if (other > 0) ...[
          const SizedBox(height: 10),
          Text(plural(other, '{} son seulement sur un autre appareil (fichier perso ou introuvable)',
              '{} sons seulement sur un autre appareil (fichiers perso ou introuvables)'), style: subStyle(13.5)),
        ],
      ]),
      Padding(padding: const EdgeInsets.only(top: 14), child: Center(child: TextButton(onPressed: _stop,
          child: Text(tr('Arrêter la synchro'), style: TextStyle(color: pal.subtext))))),
    ];
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(tr('Mes appareils'), style: titleStyle(18))),
    body: ListenableBuilder(
      listenable: deviceSync,
      builder: (context, _) => ListView(padding: EdgeInsets.only(bottom: endPad(context)),
          children: deviceSync.on ? _on() : _off()),
    ),
  );
}
