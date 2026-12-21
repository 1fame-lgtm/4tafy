"""Bibliothèque de démo neutre (titres inventés, pochettes abstraites) pour les captures publiques."""
import os, sys, json, random, math
from pathlib import Path
HOME = Path("demo_home").resolve()
os.environ["FOURTAFY_HOME"] = str(HOME)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QColor, QLinearGradient, QRadialGradient, QPen
from PySide6.QtCore import QPointF, QRectF, Qt
app = QGuiApplication(sys.argv)
from fourtafy.library import Library
random.seed(7)
PAL = [("#ff5f6d", "#ffc371"), ("#4facfe", "#00f2fe"), ("#a18cd1", "#fbc2eb"), ("#43e97b", "#38f9d7"),
       ("#fa709a", "#fee140"), ("#30cfd0", "#330867"), ("#f83600", "#f9d423"), ("#667eea", "#764ba2"),
       ("#0ba360", "#3cba92"), ("#ff0844", "#ffb199"), ("#13547a", "#80d0c7"), ("#e94057", "#8a2387")]
def cover(i, path):
    a, b = PAL[i % len(PAL)]
    img = QImage(400, 400, QImage.Format_RGB32); p = QPainter(img); p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, 400, 400); g.setColorAt(0, QColor(a)); g.setColorAt(1, QColor(b)); p.fillRect(img.rect(), g)
    k = i % 4
    p.setPen(Qt.NoPen)
    if k == 0:
        for r in range(6):
            p.setBrush(QColor(255, 255, 255, 30 + r * 8)); p.drawEllipse(QPointF(200, 200), 180 - r * 28, 180 - r * 28)
    elif k == 1:
        for j in range(9):
            p.setBrush(QColor(255, 255, 255, 40)); p.drawRect(QRectF(30 + j * 40, 380 - (60 + (j * 53) % 260), 24, 400))
    elif k == 2:
        rg = QRadialGradient(130, 120, 220); rg.setColorAt(0, QColor(255, 255, 255, 150)); rg.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(rg); p.drawEllipse(QPointF(130, 120), 220, 220)
    else:
        pen = QPen(QColor(255, 255, 255, 90), 6); p.setPen(pen)
        for j in range(7):
            y = 60 + j * 46; p.drawLine(QPointF(0, y), QPointF(400, y + 40 * math.sin(j)))
    p.end(); img.save(str(path), "JPG", 90)
lib = Library()
names = [("Nuit blanche", "Lunaire"), ("Horizon", "Les Satellites"), ("Sur la route", "Kael"), ("Ondes", "Mira"),
         ("Lumière froide", "Nova Club"), ("Été 98", "Les Satellites"), ("Rêve éveillé", "Mira"), ("Béton", "Kael"),
         ("Marée haute", "Océane"), ("Minuit", "Lunaire"), ("Néons", "Nova Club"), ("Vertige", "Océane")]
tids = []
for i, (t, a) in enumerate(names):
    c = HOME / "covers" / f"demo{i}.jpg"; cover(i, c)
    tids.append(lib.add_track(title=t, artist=a, duration=150 + i * 13, cover=str(c), liked=i % 3 == 0)["id"])
for i, n in enumerate(("Chill du soir", "Sport", "Road trip", "Focus", "Soirée")):
    pl = lib.create_playlist(n); lib.add_to_playlist(pl["id"], tids[i * 2 % 12:] + tids[:i])
sf = HOME / "settings.json"
s = json.load(open(sf, encoding="utf-8")) if sf.exists() else {}; s["online_shares"] = []
json.dump(s, open(HOME / "settings.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print("démo ok", len(lib.tracks), len(lib.playlists))
