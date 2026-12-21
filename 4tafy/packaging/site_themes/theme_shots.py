import os, sys, time, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["FOURTAFY_HOME"] = str(Path("demo_home").resolve())
from fourtafy import i18n
i18n.install("fr")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
app = QApplication(sys.argv); i18n.install_filter(app); app.setStyle("Fusion")
from fourtafy.main_window import MainWindow
from fourtafy import theme_pack
w = MainWindow(); w.resize(1567, 695); w.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(0.005)
pump(1.5)
OUT = Path("theme_shots"); OUT.mkdir(exist_ok=True)
only = sys.argv[1:]
for pack in ("Pack de thèmes", "4tafy-themes-2"):
    for f in sorted(Path("packs", pack).glob("*.json")):
        if only and f.stem not in only: continue
        data = theme_pack.read_theme(f)
        if not data: continue
        theme_pack.apply_theme(w.settings, data, f.parent)
        w.apply_theme(); pump(0.2)
        w.show_home() if hasattr(w, "show_home") else None
        pump(1.2)
        img = w.grab().toImage().scaledToWidth(1200, Qt.SmoothTransformation)
        img.save(str(OUT / f"{f.stem}.jpg"), "JPG", 84)
        print("ok", pack, f.stem, data["name"])
w._really_quit = True; w.close()
