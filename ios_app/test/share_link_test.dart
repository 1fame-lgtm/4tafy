import 'package:flutter_test/flutter_test.dart';
import 'package:fourtafy/services/share_link.dart';

void main() {
  test('lien de partage créé par le PC', () {
    const link = 'https://1fame-lgtm.github.io/4tafy/p/?s=eNqrVipTsjLUUcpTslIKzs8sOrwyVSFF_fDKksMrlXSUSpSsoqOVUgLLTcotw9MjkgOBYiGZJUWpCmBpx6KSzOKSVCUdI0OjWJ1oJaBQcGJesUJmCpAVoaRjEBtbCwApFx7a';
    final p = SharedPlaylist.parse(link)!;
    expect(p.name, "Soirée d'été");
    expect(p.tracks.length, 2);
    expect(p.tracks[0].videoId, 'dQw4w9WgXcQ');
    expect(p.tracks[0].title, 'Titre é');
    expect(p.tracks[0].duration, 212);
    expect(p.tracks[1].videoId, '');
    expect(SharedPlaylist.parse(link.replaceFirst('https://1fame-lgtm.github.io/4tafy/p/', 'fourtafy://playlist'))!.tracks.length, 2);
    expect(SharedPlaylist.parse('https://youtube.com/watch?v=x'), isNull);
  });
}
