"""Petite bannière « 4tafy sur iPhone » de l'Accueil + tuto d'installation pas à pas (AltStore, avec ce PC)."""
from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from . import graphics as gfx
from .i18n import tr

SOURCE_URL = "https://raw.githubusercontent.com/1fame-lgtm/4tafy/main/altstore/source.json"
ALTSTORE_URL = "https://altstore.io"
ITUNES_URL = "ms-windows-store://pdp/?productid=9PB2MZ1ZMB1S"


class IphoneBanner(QFrame):
    """Bannière discrète : un clic ouvre le tuto, la croix la cache pour de bon."""
    clicked = Signal()
    closed = Signal()

    def __init__(self, colors):
        super().__init__()
        self.setObjectName("iphonebanner")
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        self.setMaximumWidth(620)
        acc, text, sub = colors["accent"], colors["text"], colors["subtext"]
        self.setStyleSheet(
            f"QFrame#iphonebanner {{ background: rgba(255,255,255,0.05); border-radius: 12px; }}"
            f"QFrame#iphonebanner:hover {{ background: rgba(255,255,255,0.09); }}"
            f"QLabel {{ background: transparent; }}")
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 9, 8, 9)
        h.setSpacing(12)
        ic = QLabel()
        ic.setFixedSize(36, 36)
        ic.setAlignment(Qt.AlignCenter)
        ic.setPixmap(gfx.icon("phone", acc).pixmap(20, 20))
        ic.setStyleSheet(f"background: {_rgba(acc, 0.16)}; border-radius: 10px;")
        h.addWidget(ic)
        txt = QVBoxLayout()
        txt.setSpacing(1)
        t = QLabel("4tafy sur iPhone")
        t.setStyleSheet(f"color: {text}; font-weight: 600;")
        s = QLabel("Installe l'app sur ton iPhone : le tuto pas à pas")
        s.setStyleSheet(f"color: {sub};")
        txt.addWidget(t)
        txt.addWidget(s)
        h.addLayout(txt, 1)
        go = QLabel()
        go.setPixmap(gfx.icon("chevron_right", sub).pixmap(16, 16))
        h.addWidget(go)
        x = QPushButton()
        x.setObjectName("icon")
        x.setToolTip("Masquer")
        x.setCursor(Qt.PointingHandCursor)
        x.setIcon(gfx.icon("close", sub))
        x.setFixedSize(26, 26)
        x.clicked.connect(self.closed.emit)
        h.addWidget(x)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


def _rgba(hex_color, a):
    c = hex_color.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    return f"rgba({r},{g},{b},{a})"


STEPS = [
    ("Installe iTunes et AltServer sur ce PC",
     "iTunes sert à parler à l'iPhone, AltServer à y installer des apps avec ton identifiant Apple (gratuit).",
     [("Ouvrir iTunes (Microsoft Store)", ITUNES_URL), ("Ouvrir altstore.io", ALTSTORE_URL)]),
    ("Lance AltServer en administrateur",
     "Clic droit sur AltServer → « Exécuter en tant qu'administrateur ». Son icône apparaît près de l'horloge. "
     "Un seul AltServer à la fois.", []),
    ("Branche l'iPhone en USB",
     "Déverrouille-le et touche « Se fier à cet ordinateur ». Dans iTunes : connecte-toi avec ton identifiant Apple, "
     "ouvre l'iPhone, coche « Synchroniser avec cet iPhone en Wi-Fi », puis Appliquer.", []),
    ("Installe AltStore",
     "Icône AltServer près de l'horloge → Install AltStore → ton iPhone. Entre ton identifiant Apple : il n'est "
     "envoyé qu'à Apple.", []),
    ("Autorise l'app sur l'iPhone",
     "Réglages → Général → VPN et gestion de l'appareil → ton identifiant → Faire confiance. Puis Réglages → "
     "Confidentialité et sécurité → Mode développeur → Activé (l'iPhone redémarre).", []),
    ("Ajoute 4tafy dans AltStore",
     "Ouvre AltStore → Sources → + → colle l'adresse de la source 4tafy, puis installe 4tafy.",
     [("Copier l'adresse de la source", "copy:" + SOURCE_URL)]),
    ("C'est fini",
     "Les nouvelles versions arrivent dans AltStore → My Apps. Tous les 7 jours, AltStore renouvelle l'app tout "
     "seul si ce PC (AltServer ouvert) est sur le même Wi-Fi. Pour copier tes playlists : clic droit sur une "
     "playlist → « Envoyer vers l'iPhone ».", []),
]

TROUBLES = [
    ("« AltServer could not be found »",
     "L'iPhone et le PC doivent être sur le même Wi-Fi. Sous Windows, passe ton réseau en « Privé » (Paramètres → "
     "Réseau et Internet → ton réseau → Privé) et autorise AltServer quand le pare-feu le demande."),
    ("Erreur HTTP 503 ou serveurs Apple",
     "Panne passagère chez Apple : réessaie quelques minutes plus tard."),
    ("Ça bloque sans message",
     "Ferme tous les AltServer (icône près de l'horloge → Quit), puis relance-en un seul, en administrateur."),
    ("Limite d'apps",
     "Avec un identifiant Apple gratuit : 3 apps installées de cette façon au maximum (AltStore compte pour une)."),
]


class IphoneGuideDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.m = main
        self.setWindowTitle("Installer 4tafy sur iPhone")
        c = main.settings.colors
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setSizeConstraint(QLayout.SetMinAndMaxSize)
        lay.setContentsMargins(28, 24, 28, 12)
        lay.setSpacing(14)
        area.setWidget(body)
        root.addWidget(area, 1)

        h = QLabel("Installer 4tafy sur iPhone")
        h.setObjectName("h2")
        lay.addWidget(h)
        sub = QLabel("4tafy n'est pas sur l'App Store : on l'installe soi-même, gratuitement, avec ce PC et un "
                     "identifiant Apple. Compte 10 minutes la première fois.")
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        lay.addWidget(sub)
        for n, (title, text, links) in enumerate(STEPS, 1):
            lay.addWidget(self._step(n, title, text, links, c))
        lay.addSpacing(6)
        t = QLabel("Si ça bloque")
        t.setObjectName("h2")
        lay.addWidget(t)
        for title, text in TROUBLES:
            lb = QLabel(f"<b>{tr(title)}</b><br>{tr(text)}")   # texte riche : traduit morceau par morceau
            lb.setObjectName("sub")
            lb.setWordWrap(True)
            lb.setTextFormat(Qt.RichText)
            lay.addWidget(lb)
        lay.addStretch()

        foot = QHBoxLayout()
        foot.setContentsMargins(28, 8, 28, 18)
        self.status = QLabel("")
        self.status.setObjectName("sub")
        foot.addWidget(self.status, 1)
        ok = QPushButton("Fermer")
        ok.setObjectName("dlg")
        ok.clicked.connect(self.accept)
        foot.addWidget(ok)
        root.addLayout(foot)
        self.resize(640, 640)

    def _step(self, n, title, text, links, c):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(14)
        num = QLabel(str(n))
        num.setFixedSize(28, 28)
        num.setAlignment(Qt.AlignCenter)
        num.setStyleSheet(f"background: {_rgba(c['accent'], 0.18)}; color: {c['accent']}; border-radius: 14px; "
                          "font-weight: 700;")
        h.addWidget(num, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(4)
        tl = QLabel(title)
        tl.setStyleSheet(f"color: {c['text']}; font-weight: 600;")
        tl.setWordWrap(True)
        col.addWidget(tl)
        tx = QLabel(text)
        tx.setObjectName("sub")
        tx.setWordWrap(True)
        col.addWidget(tx)
        if links:
            row = QHBoxLayout()
            row.setSpacing(8)
            for label, target in links:
                b = QPushButton(label)
                b.setObjectName("ghost")
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _c=False, t=target: self._open(t))
                row.addWidget(b)
            row.addStretch()
            col.addSpacing(2)
            col.addLayout(row)
        h.addLayout(col, 1)
        return w

    def _open(self, target):
        if target.startswith("copy:"):
            QGuiApplication.clipboard().setText(target[5:])
            self.status.setText("Adresse copiée : colle-la dans AltStore → Sources → +")
        else:
            QDesktopServices.openUrl(QUrl(target))
