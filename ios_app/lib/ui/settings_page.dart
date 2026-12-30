// Réglages : apparence, langue, lecture, qualité du son, outils (minuteur, statistiques, doublons, pochettes HD),
// artistes suivis, mises à jour.
import 'dart:io';

import 'package:material_ui/material_ui.dart';
import 'package:package_info_plus/package_info_plus.dart';
import 'package:url_launcher/url_launcher.dart';

import '../app.dart';
import '../core/i18n.dart';
import '../core/library.dart';
import '../core/paths.dart';
import '../core/store.dart';
import '../core/theme.dart';
import '../services/extras.dart';
import 'add_menu.dart';
import 'artist.dart';
import 'home.dart';
import 'look.dart';
import 'sound.dart';
import 'sync_page.dart';
import 'widgets.dart';
import 'wrapped.dart';

class SettingsPage extends StatefulWidget {
  const SettingsPage({super.key});
  @override
  State<SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends State<SettingsPage> {
  late final Future<PackageInfo> info = PackageInfo.fromPlatform();
  bool checking = false;

  Widget _group(String title, List<Widget> rows) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
    Padding(padding: const EdgeInsets.fromLTRB(gap + 4, 22, gap, 8),
        child: Text(title.toUpperCase(), style: TextStyle(fontSize: 12, letterSpacing: 0.8, color: pal.subtext,
            fontWeight: FontWeight.w600))),
    Padding(
      padding: const EdgeInsets.symmetric(horizontal: gap),
      child: Material(
      color: pal.card,
      borderRadius: BorderRadius.circular(20),
      clipBehavior: Clip.antiAlias,
      child: Column(children: [
        for (var i = 0; i < rows.length; i++) ...[
          rows[i],
          if (i < rows.length - 1) Divider(height: 1, indent: 52, color: pal.border.withValues(alpha: 0.5)),
        ],
      ]),
    )),
  ]);

  Widget _toggle(IconData icon, String label, String key, {String? sub}) => SwitchListTile(
    secondary: Icon(icon, color: pal.text),
    title: Text(label, style: TextStyle(color: pal.text, fontSize: 15.5)),
    subtitle: sub == null ? null : Text(sub, style: subStyle(12.5)),
    value: settings[key] == true,
    onChanged: (v) => settings[key] = v,
  );

  Widget _link(IconData icon, String label, VoidCallback onTap, {String? value}) => ListTile(
    leading: Icon(icon, color: pal.text),
    title: Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(color: pal.text, fontSize: 15.5)),
    trailing: Row(mainAxisSize: MainAxisSize.min, children: [
      if (value != null) ConstrainedBox(constraints: const BoxConstraints(maxWidth: 130),
          child: Text(value, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle(14))),
      Icon(Icons.chevron_right_rounded, color: pal.subtext),
    ]),
    onTap: onTap,
  );

  void _push(Widget page) => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page));

  Future<void> _checkUpdate() async {
    setState(() => checking = true);
    try {
      final u = await checkUpdate();
      update.value = u;
      if (!mounted) return;
      if (u == null) {
        toast(tr('4tafy est à jour'));
      } else {
        await showUpdate(context, u);
      }
    } catch (_) {
      toast(tr('Pas de connexion'));
    }
    if (mounted) setState(() => checking = false);
  }

  Future<void> _hdAll() async {
    final all = library.allTracks();
    toast(trf('Pochettes HD : {} sons à vérifier…', [all.length]));
    var n = 0;
    for (final t in all) {
      try {
        if (await hdCover(library, t)) n++;
      } catch (_) {}
    }
    imageCache.clear();
    toast(plural(n, '{} pochette HD ajoutée', '{} pochettes HD ajoutées'));
  }

  String _storage() {
    var size = 0;
    try {
      for (final f in Paths.music.listSync()) {
        if (f is File) size += f.lengthSync();
      }
    } catch (_) {}
    return '${(size / 1e6).toStringAsFixed(0)} Mo';
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(tr('Réglages'), style: titleStyle(18))),
    body: ListenableBuilder(
      listenable: settings,
      builder: (context, _) => ListView(padding: EdgeInsets.only(bottom: endPad(context)), children: [
        _group(tr('Apparence'), [
          _link(Icons.palette_outlined, tr('Thème'), () => _push(const ThemePage()), value: settings['preset'] as String),
          _link(Icons.language_rounded, tr('Langue'), () => showActions(context, actions: [
            SheetAction(Icons.check_rounded, 'Français', () => _setLang('fr')),
            SheetAction(Icons.check_rounded, 'English', () => _setLang('en')),
          ]), value: settings['language'] == 'en' ? 'English' : 'Français'),
        ]),
        _group(tr('Lecture'), [
          _toggle(Icons.history_rounded, tr('Reprendre où je m\'étais arrêté'), 'resume'),
          _toggle(Icons.explore_outlined, tr('Découvertes en fin de playlist'), 'discover',
              sub: tr('Des sons proches de tes goûts, gardés seulement si tu les likes ou les ranges')),
          _toggle(Icons.looks_one_outlined, tr('Une découverte à la fois'), 'discover_single'),
          _toggle(Icons.bedtime_outlined, tr('Fondu du minuteur de sommeil'), 'sleep_fade'),
        ]),
        _group(tr('Son'), [
          _link(Icons.tune_rounded, tr('Égaliseur'), () => showEq(context),
              value: (settings['eq'] as Map)['on'] == true ? tr((settings['eq'] as Map)['preset'] as String? ?? '') : tr('Désactivé')),
          _link(Icons.stadium_rounded, tr('Mode scène'), () => showStage(context),
              value: (settings['stage'] as Map)['on'] == true ? tr((settings['stage'] as Map)['venue'] as String? ?? '') : tr('Désactivé')),
          ListTile(
            leading: Icon(Icons.graphic_eq_rounded, color: pal.text),
            title: Text(tr('Qualité audio'), style: TextStyle(color: pal.text, fontSize: 15.5)),
            subtitle: Text(tr('Moteur audio d\'Apple en 32 bits flottants, préampli automatique et limiteur final : '
                'pas de saturation, même avec les basses à fond. Sons téléchargés en AAC, la meilleure qualité proposée.'),
                style: subStyle(12.5)),
          ),
        ]),
        _group(tr('Mes appareils'), [
          ListenableBuilder(listenable: deviceSync, builder: (_, _) => _link(Icons.devices_rounded, tr('Synchro'),
              () => _push(const SyncPage()), value: deviceSync.on ? tr('Activée') : tr('Désactivée'))),
        ]),
        _group(tr('Import'), [
          _link(Icons.computer_rounded, tr('Recevoir des playlists du PC'), () => openReceive(null)),
          _link(Icons.key_rounded, tr('Clé Spotify'), _spotifyKey,
              value: (settings['spotify_id'] as String? ?? '').isEmpty ? tr('Aucune') : tr('Ajoutée')),
        ]),
        _group(tr('Outils'), [
          _link(Icons.bedtime_rounded, tr('Minuteur de sommeil'), () => showSleep(context),
              value: player.sleepAt == null ? null : trf('{} min', [player.sleepAt!.difference(DateTime.now()).inMinutes + 1])),
          _link(Icons.auto_graph_rounded, tr('Wrapped'), () => _push(const WrappedPage())),
          _link(Icons.bar_chart_rounded, tr('Statistiques d\'écoute'), () => _push(const StatsPage())),
          _link(Icons.content_copy_rounded, tr('Doublons'), () => _push(const DuplicatesPage())),
          _link(Icons.image_search_rounded, tr('Pochettes HD pour toute la bibliothèque'), _hdAll),
        ]),
        _group(tr('Artistes suivis'), [
          if (follow.names.isEmpty)
            ListTile(title: Text(tr('Suis un artiste depuis sa page pour être prévenu de ses sorties.'), style: subStyle(13.5)))
          else
            for (final n in follow.names)
              ListTile(
                leading: ArtistAvatar(n, size: 36),
                title: Text(n, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(color: pal.text, fontSize: 15.5)),
                trailing: TextButton(onPressed: () => follow.toggle(n),
                    child: Text(tr('Ne plus suivre'), style: TextStyle(color: pal.subtext))),
                onTap: () => _push(ArtistPage(n)),
              ),
        ]),
        _group(tr('À propos'), [
          FutureBuilder<PackageInfo>(future: info, builder: (_, s) => _link(Icons.info_outline_rounded, '4tafy',
              () {}, value: s.data == null ? '' : 'v${s.data!.version}')),
          ListTile(
            leading: Icon(Icons.system_update_rounded, color: pal.text),
            title: Text(tr('Vérifier les mises à jour'), style: TextStyle(color: pal.text, fontSize: 15.5)),
            trailing: checking ? SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: pal.accent))
                : Icon(Icons.chevron_right_rounded, color: pal.subtext),
            onTap: checking ? null : _checkUpdate,
          ),
          _link(Icons.code_rounded, tr('Page GitHub'), () => launchUrl(Uri.parse('https://github.com/$repo'),
              mode: LaunchMode.externalApplication)),
          _link(Icons.sd_storage_outlined, tr('Stockage des sons'), () {}, value: _storage()),
        ]),
      ]),
    ),
  );

  /// Identifiants Spotify de l'utilisateur : sans eux, Spotify ne montre que les 100 premiers titres d'une playlist.
  Future<void> _spotifyKey() async {
    final id = TextEditingController(text: settings['spotify_id'] as String? ?? '');
    final secret = TextEditingController(text: settings['spotify_secret'] as String? ?? '');
    final ok = await showDialog<bool>(
      context: context,
      useRootNavigator: true,
      builder: (ctx) => AlertDialog(
        backgroundColor: pal.panel,
        title: Text(tr('Clé Spotify'), style: titleStyle(18)),
        content: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, children: [
          Text(tr('Sans clé, Spotify ne donne que les 100 premiers titres d\'une playlist. Crée une app gratuite sur '
              'developer.spotify.com (Dashboard → Create app), puis colle ici son Client ID et son Client secret. '
              'Ils restent sur ton iPhone.'), style: subStyle(13.5)),
          const SizedBox(height: 12),
          TextField(controller: id, decoration: const InputDecoration(hintText: 'Client ID')),
          const SizedBox(height: 8),
          TextField(controller: secret, obscureText: true, decoration: const InputDecoration(hintText: 'Client secret')),
        ])),
        actions: [
          TextButton(onPressed: () => launchUrl(Uri.parse('https://developer.spotify.com/dashboard'),
              mode: LaunchMode.externalApplication), child: Text(tr('Ouvrir le site'), style: TextStyle(color: pal.subtext))),
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Annuler'), style: TextStyle(color: pal.subtext))),
          TextButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Enregistrer'), style: TextStyle(color: pal.accent))),
        ],
      ),
    );
    if (ok != true) return;
    settings.set('spotify_secret', secret.text.trim(), save: false);
    settings['spotify_id'] = id.text.trim();
  }

  void _setLang(String l) {
    lang = l;
    settings['language'] = l;
  }
}

// ============================================================================ thème
class ThemePage extends StatelessWidget {
  const ThemePage({super.key});

  static const accents = ['', '#34f5c5', '#fa2d48', '#0a84ff', '#a855f7', '#1db954', '#fb923c', '#eab308', '#ff79c6'];

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(tr('Thème'), style: titleStyle(18))),
    body: ListenableBuilder(
      listenable: settings,
      builder: (context, _) => ListView(padding: EdgeInsets.fromLTRB(gap, gap, gap, endPad(context)), children: [
        Text(tr('Couleur d\'accent'), style: titleStyle(15, w: FontWeight.w600)),
        const SizedBox(height: 10),
        Wrap(spacing: 12, runSpacing: 12, children: [
          for (final a in accents)
            GestureDetector(
              onTap: () => settings['accent'] = a,
              child: Container(
                width: 38, height: 38,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: a.isEmpty ? palette(settings['preset'] as String).accent : palette('', a).accent,
                  border: settings['accent'] == a ? Border.all(color: pal.text, width: 2.5) : null,
                ),
                child: a.isEmpty ? Icon(Icons.auto_awesome_rounded, size: 16, color: pal.onAccent) : null,
              ),
            ),
        ]),
        const SizedBox(height: 22),
        LayoutBuilder(builder: (context, c) {
          final w = (c.maxWidth - 12) / 2;
          return Wrap(spacing: 12, runSpacing: 12, children: [
            for (final name in presetNames)
              _ThemeCard(name, width: w, on: settings['preset'] == name, onTap: () => settings['preset'] = name),
          ]);
        }),
      ]),
    ),
  );
}

class _ThemeCard extends StatelessWidget {
  final String name;
  final double width;
  final bool on;
  final VoidCallback onTap;
  const _ThemeCard(this.name, {required this.width, required this.on, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final p = palette(name);
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: width,
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(color: p.bg, borderRadius: BorderRadius.circular(12),
            border: Border.all(color: on ? pal.accent : p.border, width: on ? 2 : 1)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Container(width: 22, height: 22, decoration: BoxDecoration(color: p.accent, shape: BoxShape.circle)),
            const SizedBox(width: 6),
            Expanded(child: Container(height: 8, decoration: BoxDecoration(color: p.card, borderRadius: BorderRadius.circular(4)))),
          ]),
          const SizedBox(height: 10),
          Text(name, maxLines: 1, overflow: TextOverflow.ellipsis,
              style: TextStyle(color: p.text, fontWeight: FontWeight.w600, fontSize: 13.5)),
        ]),
      ),
    );
  }
}

// ============================================================================ statistiques
class StatsPage extends StatelessWidget {
  const StatsPage({super.key});

  @override
  Widget build(BuildContext context) {
    final days = Map<String, dynamic>.from((readJson(Paths.file('stats.json'))['days'] as Map?) ?? {});
    final now = DateTime.now();
    final last = <(String, double)>[];
    for (var i = 13; i >= 0; i--) {
      final d = now.subtract(Duration(days: i)).toIso8601String().substring(0, 10);
      final rec = (days[d] as Map?) ?? {};
      last.add((d, rec.values.fold<double>(0, (a, b) => a + (b as num).toDouble())));
    }
    final maxV = last.fold<double>(1, (a, b) => b.$2 > a ? b.$2 : a);
    final week = last.skip(7).fold<double>(0, (a, b) => a + b.$2);
    final total = days.values.fold<double>(0, (a, r) => a + (r as Map).values.fold<double>(0, (x, y) => x + (y as num).toDouble()));
    final top = (library.allTracks()..sort((a, b) => b.plays.compareTo(a.plays))).where((t) => t.plays > 0).take(10).toList();
    final ids = [for (final t in top) t.id];
    return Scaffold(
      appBar: AppBar(title: Text(tr('Statistiques d\'écoute'), style: titleStyle(18))),
      body: ListView(padding: EdgeInsets.only(bottom: endPad(context)), children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(gap, 8, gap, 0),
          child: Row(children: [
            Expanded(child: _Stat(tr('7 derniers jours'), fmtHours(week))),
            const SizedBox(width: 10),
            Expanded(child: _Stat(tr('Depuis le début'), fmtHours(total))),
          ]),
        ),
        SectionTitle(tr('14 derniers jours')),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: gap),
          child: SizedBox(
            height: 140,
            child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
              for (final (d, v) in last)
                Expanded(child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 2.5),
                  child: Column(mainAxisAlignment: MainAxisAlignment.end, children: [
                    Container(height: 4 + 104 * v / maxV, decoration: BoxDecoration(
                        color: d == last.last.$1 ? pal.accent : pal.accent.withValues(alpha: 0.45),
                        borderRadius: BorderRadius.circular(4))),
                    const SizedBox(height: 6),
                    SizedBox(height: 14, child: FittedBox(child: Text(d.substring(8), style: subStyle(11)))),
                  ]),
                )),
            ]),
          ),
        ),
        if (top.isNotEmpty) ...[
          SectionTitle(tr('Les plus écoutés')),
          for (var i = 0; i < top.length; i++)
            TrackTile(top[i], ids: ids, index: i, subtitle: '${top[i].artist} · ${plural(top[i].plays, '{} écoute', '{} écoutes')}'),
        ],
      ]),
    );
  }
}

class _Stat extends StatelessWidget {
  final String label, value;
  const _Stat(this.label, this.value);

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(14),
    decoration: BoxDecoration(color: pal.card, borderRadius: BorderRadius.circular(12)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(value, maxLines: 1, overflow: TextOverflow.ellipsis, style: titleStyle(22)),
      const SizedBox(height: 2),
      Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: subStyle(12.5)),
    ]),
  );
}

// ============================================================================ doublons
class DuplicatesPage extends StatelessWidget {
  const DuplicatesPage({super.key});

  void _keep(Track keep, List<Track> group) {
    final drop = [for (final t in group) if (t.id != keep.id) t.id];
    for (final p in library.playlists) {
      for (var i = 0; i < p.trackIds.length; i++) {
        if (drop.contains(p.trackIds[i])) {
          if (p.trackIds.contains(keep.id)) {
            p.trackIds[i] = '';
          } else {
            p.trackIds[i] = keep.id;
          }
        }
      }
      p.trackIds.removeWhere((x) => x.isEmpty);
    }
    final plays = group.fold<int>(0, (a, t) => a + t.plays);
    keep.data['plays'] = plays;
    if (group.any((t) => t.liked)) keep.data['liked'] = true;
    library.save(notify: false);
    deleteTracks(drop);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(tr('Doublons'), style: titleStyle(18))),
    body: ListenableBuilder(
      listenable: library,
      builder: (context, _) {
        final groups = findDuplicates(library);
        if (groups.isEmpty) return EmptyNote(Icons.check_circle_outline_rounded, tr('Aucun doublon dans ta bibliothèque.'));
        return ListView(padding: EdgeInsets.only(bottom: endPad(context)), children: [
          Padding(padding: const EdgeInsets.fromLTRB(gap, 4, gap, 4),
              child: Text(tr('Garde une version : les autres sont supprimées, leurs playlists, écoutes et likes sont reportés.'),
                  style: subStyle(13))),
          for (final g in groups) ...[
            SectionTitle('${g.first.title} · ${g.first.artist}'),
            for (final t in g)
              TrackTile(t, ids: [t.id], index: 0,
                  subtitle: [fileInfo(t), plural(t.plays, '{} écoute', '{} écoutes')].where((s) => s.isNotEmpty).join(' · '),
                  trailing: TextButton(onPressed: () => _keep(t, g),
                      child: Text(tr('Garder'), style: TextStyle(color: pal.accent, fontWeight: FontWeight.w600)))),
          ],
        ]);
      },
    ),
  );
}
