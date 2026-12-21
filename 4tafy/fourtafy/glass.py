"""Thème « Liquid Glass » : copié sur un modèle envoyé par l'auteur.

Fond sombre uni, menu de gauche du même ton, boutons du haut en petits ronds de verre (fin liseré clair),
recherche en pilule, et le lecteur en CAPSULE de verre qui flotte en bas de la fenêtre (coins très arrondis,
liseré clair, ombre douce). La forme est donnée par la feuille de style (themes.glass_qss) ; la capsule est
placée par chrome.CapsuleWrap et son ombre peinte par le fond de la fenêtre.
"""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

NAME = "Liquid Glass"
CAPSULE_H = 72          # hauteur de la capsule du lecteur
CAPSULE_R = 22          # arrondi de la capsule
CAPSULE_MAX = 1120      # largeur maximale de la capsule (centrée)
CAPSULE_SIDE = 12       # marge minimale à gauche / à droite
CAPSULE_BOTTOM = 12     # marge sous la capsule

COLORS = dict(bg="#1f1f1f", panel="#1f1f1f", card="#2a2a2a", hover="#2f2f2f",
              accent="#f43f5e", text="#ffffff", subtext="#a3a3a3", border="#3a3a3a")

STYLE = {"glass": True, "buttons": "pill", "borders": "soft", "nav": "soft", "cards": "flat",
         "scrollbar": "thin", "title_weight": 800, "window_outline": "default"}


def theme_data():
    """Le thème complet, au format des thèmes de pack (theme_pack.apply_theme)."""
    return {"app": "4tafy", "format": 2, "name": NAME, "colors": dict(COLORS), "style": dict(STYLE),
            "wallpaper": "", "wallpaper_dim": 0, "wallpaper_blur": 0, "panel_opacity": 100,
            "radius": 12, "accent_glow": False, "window_shadow": True}


def preset_icon(size=44):
    """Vignette : fond sombre, petite capsule de verre et point d'accent."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(COLORS["bg"]))
    p.drawRoundedRect(QRectF(0, 0, size, size), 8, 8)
    p.setBrush(QColor(255, 255, 255, 18))
    p.setPen(QPen(QColor(255, 255, 255, 70), 1))
    cap = QRectF(size * 0.12, size * 0.62, size * 0.76, size * 0.22)
    p.drawRoundedRect(cap, cap.height() / 2, cap.height() / 2)
    p.drawEllipse(QRectF(size * 0.12, size * 0.14, size * 0.2, size * 0.2))
    p.drawRoundedRect(QRectF(size * 0.38, size * 0.14, size * 0.5, size * 0.2), size * 0.1, size * 0.1)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(COLORS["accent"]))
    p.drawEllipse(QRectF(size * 0.2, size * 0.665, size * 0.13, size * 0.13))
    p.end()
    return QIcon(pm)


def is_on(settings):
    from .themes import style_of
    return bool(style_of(settings).get("glass"))
