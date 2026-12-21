"""Crée packaging/4tafy.ico (icône de 4tafy.exe et de l'installateur) avec le dessin de l'appli."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication  # noqa: E402

app = QGuiApplication(sys.argv)
from fourtafy import graphics as gfx  # noqa: E402
from fourtafy.config import DEFAULT_SETTINGS  # noqa: E402

dest = os.path.join(ROOT, "packaging", "4tafy.ico")
gfx.save_ico(gfx.app_icon(DEFAULT_SETTINGS["colors"]["accent"]), dest)
print("icône :", dest)
