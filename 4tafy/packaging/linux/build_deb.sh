#!/usr/bin/env bash
# Construit le paquet Debian/Ubuntu de 4tafy (x86-64) : packaging/dist/4tafy_<version>_amd64.deb
# À lancer SOUS LINUX depuis la racine du code : bash packaging/linux/build_deb.sh
# (la compilation GitHub « Linux » le fait toute seule à chaque nouvelle version)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
VERSION="$(python3 -c 'import re;print(re.search(r"VERSION = \"([^\"]+)\"", open("fourtafy/config.py", encoding="utf-8").read()).group(1))')"

# moteur JavaScript pour yt-dlp (YouTube), vérifié avec la somme publiée par Deno
mkdir -p packaging/vendor
if [ ! -x packaging/vendor/deno ]; then
  base=https://github.com/denoland/deno/releases/latest/download/deno-x86_64-unknown-linux-gnu.zip
  curl -fsSL -o /tmp/deno.zip "$base"
  curl -fsSL -o /tmp/deno.sha "$base.sha256sum"
  echo "$(awk '{print $1}' /tmp/deno.sha)  /tmp/deno.zip" | sha256sum -c -
  unzip -o -q /tmp/deno.zip -d packaging/vendor && chmod +x packaging/vendor/deno
fi

python3 -m PyInstaller --noconfirm --clean --distpath packaging/dist --workpath packaging/build packaging/4tafy.spec

PKG=packaging/build/deb
rm -rf "$PKG"
mkdir -p "$PKG/DEBIAN" "$PKG/opt" "$PKG/usr/bin" "$PKG/usr/share/applications" "$PKG/usr/share/icons/hicolor/256x256/apps"
cp -a packaging/dist/4tafy "$PKG/opt/4tafy"
ln -s /opt/4tafy/4tafy "$PKG/usr/bin/4tafy"
python3 - "$PKG/usr/share/icons/hicolor/256x256/apps/4tafy.png" <<'PY'
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, ".")
from PySide6.QtWidgets import QApplication
app = QApplication([])
from fourtafy import graphics
graphics.app_icon().pixmap(256, 256).save(sys.argv[1], "PNG")
PY
# mise à jour automatique : l'aide lancée en administrateur, et le texte de la fenêtre de mot de passe
mkdir -p "$PKG/usr/lib/4tafy" "$PKG/usr/share/polkit-1/actions"
tr -d '\r' < packaging/linux/installer-maj > "$PKG/usr/lib/4tafy/installer-maj"
chmod 755 "$PKG/usr/lib/4tafy/installer-maj"
tr -d '\r' < packaging/linux/app.fourtafy.maj.policy > "$PKG/usr/share/polkit-1/actions/app.fourtafy.maj.policy"
chmod 644 "$PKG/usr/share/polkit-1/actions/app.fourtafy.maj.policy"
cat > "$PKG/usr/share/applications/4tafy.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=4tafy
Comment=Ta musique, sans pub ni abonnement
Exec=/opt/4tafy/4tafy
Icon=4tafy
Terminal=false
Categories=AudioVideo;Audio;Player;
StartupWMClass=4tafy
DESK
SIZE="$(du -sk "$PKG/opt" | cut -f1)"
cat > "$PKG/DEBIAN/control" <<CTRL
Package: 4tafy
Version: $VERSION
Architecture: amd64
Maintainer: 4tafy <1fame-lgtm@users.noreply.github.com>
Installed-Size: $SIZE
Depends: libc6 (>= 2.35), libegl1, libgl1, libxkbcommon-x11-0, libxcb-cursor0, libpulse0, libfontconfig1, libdbus-1-3, libva2, libva-drm2, libva-x11-2, libvdpau1, libasound2 | libasound2t64, libxrandr2
Recommends: pkexec | policykit-1
Section: sound
Priority: optional
Homepage: https://4tafy.1fame.workers.dev
Description: Lecteur de musique sans pub ni abonnement
 4tafy importe des sons depuis un lien ou des fichiers, les garde sur l'ordinateur,
 affiche les paroles mot à mot et se synchronise avec l'iPhone.
CTRL
dpkg-deb --root-owner-group --build "$PKG" "packaging/dist/4tafy_${VERSION}_amd64.deb"
ls -la packaging/dist/*.deb
