// Déchiffrement des liens YouTube (défis « n » / signature), comme yt-dlp : les modules EJS de yt-dlp tournent dans
// le moteur JavaScript de l'appareil — JavaScriptCore (fourni par Apple) sur iPhone, QuickJS sur PC.
// ignore_for_file: implementation_imports
import 'package:flutter_js/flutter_js.dart';
import 'package:youtube_explode_dart/src/reverse_engineering/challenges/ejs/base_ejs_solver.dart';
import 'package:youtube_explode_dart/src/reverse_engineering/challenges/ejs/ejs.dart';

class EmbeddedEJSSolver extends BaseEJSSolver {
  final JavascriptRuntime _rt;
  EmbeddedEJSSolver._(this._rt);

  static Future<EmbeddedEJSSolver> init() async {
    final rt = getJavascriptRuntime(xhr: false);
    final modules = await EJSBuilder.getJSModules();   // modules de yt-dlp, empreinte vérifiée par le paquet
    final r = rt.evaluate(modules);
    if (r.isError) throw Exception('moteur JavaScript : ${r.stringResult}');
    return EmbeddedEJSSolver._(rt);
  }

  @override
  Future<String> executeJavaScript(String jsCode) async {
    var r = _rt.evaluate(jsCode);
    if (r.isPromise) r = await _rt.handlePromise(r);
    if (r.isError) throw Exception('déchiffrement YouTube : ${r.stringResult}');
    return r.stringResult;
  }

  @override
  void dispose() => _rt.dispose();
}
