"""Lien de partage d'une playlist : toute la playlist tient dans le lien (aucun serveur ne la garde).

Lien : https://1fame-lgtm.github.io/4tafy/p/?s=<données>  (la page ouvre 4tafy sur iPhone : fourtafy://playlist?s=…)
Données : {"v": 1, "n": nom, "t": [[id YouTube, titre, artiste, durée], …]} → JSON → zlib → base64 « url ».
Celui qui ouvre le lien retrouve chaque son sur YouTube (par son identifiant, sinon par titre + artiste) : ça marche
pour un ami, à distance, sans le PC d'origine.
"""
import base64
import json
import re
import urllib.parse
import zlib

SHARE_PAGE = "https://1fame-lgtm.github.io/4tafy/p/"
QR_MAX = 1000          # au-delà, le QR code devient trop dense pour être scanné sur un écran

_VID = re.compile(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})")


def video_id(track):
    m = _VID.search(track.get("url") or "")
    if m:
        return m.group(1)
    m = re.fullmatch(r"Youtube:([A-Za-z0-9_-]{11})", track.get("source_id") or "")
    return m.group(1) if m else ""


def encode(name, tracks):
    rows = [[video_id(t), (t.get("title") or "")[:80], (t.get("artist") or "")[:60], int(t.get("duration") or 0)]
            for t in tracks]
    raw = json.dumps({"v": 1, "n": name[:80], "t": rows}, ensure_ascii=False, separators=(",", ":"))
    data = base64.urlsafe_b64encode(zlib.compress(raw.encode("utf-8"), 9)).decode().rstrip("=")
    return f"{SHARE_PAGE}?s={data}"


def decode(text):
    """Lien de partage → {"name", "tracks": [{"vid", "title", "artist", "duration", "uri"}]} ; None si ce n'en est
    pas un."""
    text = (text or "").strip()
    if "s=" not in text or not (text.startswith(SHARE_PAGE) or text.startswith("fourtafy://")):
        return None
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(text).query).get("s", [""])[0]
    if not q:
        return None
    try:
        raw = zlib.decompress(base64.urlsafe_b64decode(q + "=" * (-len(q) % 4)))
        d = json.loads(raw.decode("utf-8"))
    except (ValueError, zlib.error):
        raise RuntimeError("lien de partage abîmé (incomplet ?) : recopie-le en entier")
    tracks = []
    for row in d.get("t") or []:
        vid, title, artist, dur = (list(row) + ["", "", "", 0])[:4]
        tracks.append({"vid": vid, "title": title, "artist": artist, "duration": float(dur or 0),
                       "uri": f"Youtube:{vid}" if vid else ""})
    return {"kind": "playlist", "name": d.get("n") or "Playlist partagée", "cover": "", "tracks": tracks}


def is_share(text):
    t = (text or "").strip()
    return "s=" in t and (t.startswith(SHARE_PAGE) or t.startswith("fourtafy://playlist"))


# --------------------------------------------------------------------------- fenêtre « Partager la playlist »
def share_dialog(main, pid):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLayout, QLineEdit, QPushButton, QVBoxLayout
    from .phone_sync import QrView

    pl = main.lib.get_playlist(pid)
    tracks = [t for t in (main.lib.get(x) for x in pl["tracks"]) if t]
    if not tracks:
        return main.toast("Cette playlist est vide.")
    url = encode(pl["name"], tracks)

    d = QDialog(main)
    d.setWindowTitle("Partager la playlist")
    root = QVBoxLayout(d)
    root.setSizeConstraint(QLayout.SetMinimumSize)
    root.setContentsMargins(24, 22, 24, 18)
    root.setSpacing(10)
    h = QLabel(f"Partager « {pl['name']} »")
    h.setObjectName("h2")
    root.addWidget(h)
    sub = QLabel("Envoie ce lien à qui tu veux (WhatsApp, SMS, Discord…). Sur iPhone, il ouvre 4tafy et ajoute la "
                 "playlist ; sur PC, colle-le dans 4tafy (Ctrl+V). Les sons sont retrouvés sur YouTube : pas besoin "
                 "que ce PC soit allumé.")
    sub.setObjectName("sub")
    sub.setWordWrap(True)
    sub.setFixedWidth(512)
    sub.setMinimumHeight(sub.heightForWidth(512))   # texte sur plusieurs lignes : hauteur réelle réservée
    root.addWidget(sub)
    row = QHBoxLayout()
    field = QLineEdit(url)
    field.setReadOnly(True)
    field.setCursorPosition(0)
    row.addWidget(field, 1)
    copy = QPushButton("Copier le lien")
    copy.setObjectName("accent")
    copy.setCursor(Qt.PointingHandCursor)
    row.addWidget(copy)
    root.addLayout(row)
    info = QLabel(f"{len(tracks)} sons")
    info.setObjectName("sub")
    root.addWidget(info)
    if len(url) <= QR_MAX:
        qr = QrView(250)
        qr.set_text(url)
        root.addWidget(qr, 0, Qt.AlignHCenter)
        cap = QLabel("Ou scanne ce QR code avec l'appareil photo de l'iPhone.")
        cap.setObjectName("sub")
        root.addSpacing(4)
        root.addWidget(cap, 0, Qt.AlignHCenter)
    else:
        cap = QLabel("Playlist trop longue pour un QR code : envoie le lien.")
        cap.setObjectName("sub")
        root.addWidget(cap)

    def do_copy():
        QGuiApplication.clipboard().setText(url)
        copy.setText("Lien copié")
    copy.clicked.connect(do_copy)
    foot = QHBoxLayout()
    foot.addStretch()
    ok = QPushButton("Fermer")
    ok.setObjectName("dlg")
    ok.clicked.connect(d.accept)
    foot.addWidget(ok)
    root.addLayout(foot)
    d.resize(560, 10)
    d.exec()
