// Accès réseau commun (même identité de navigateur partout, délais raisonnables).
import 'dart:convert';

import 'package:http/http.dart' as http;

const browserUA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 '
    'Safari/537.36';

final http.Client client = http.Client();

Future<String> getText(String url, {Map<String, String>? headers, Duration timeout = const Duration(seconds: 15)})
    async {
  final r = await client.get(Uri.parse(url), headers: {'User-Agent': browserUA, ...?headers}).timeout(timeout);
  if (r.statusCode >= 400) throw HttpError(r.statusCode, url);
  return utf8.decode(r.bodyBytes, allowMalformed: true);
}

Future<dynamic> getJson(String url, {Map<String, String>? headers}) async => jsonDecode(await getText(url,
    headers: headers));

Future<List<int>> getBytes(String url) async {
  final r = await client.get(Uri.parse(url), headers: {'User-Agent': browserUA}).timeout(const Duration(seconds: 20));
  if (r.statusCode >= 400) throw HttpError(r.statusCode, url);
  return r.bodyBytes;
}

class HttpError implements Exception {
  final int code;
  final String url;
  HttpError(this.code, this.url);
  @override
  String toString() => 'HTTP $code';
}
