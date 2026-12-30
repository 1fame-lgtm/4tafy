"""Thèmes prédéfinis + génération de la feuille de style Qt (QSS).

Pour ajouter ton propre thème intégré, ajoute simplement une entrée dans PRESETS.
"""
from PySide6.QtGui import QColor

COLOR_LABELS = {
    "bg": "Fond",
    "panel": "Panneaux",
    "card": "Cartes / champs",
    "hover": "Survol",
    "accent": "Accent",
    "text": "Texte",
    "subtext": "Texte secondaire",
    "border": "Bordures",
}

PRESETS = {
    "macOS Sombre": dict(bg="#1c1c1e", panel="#28282b", card="#2c2c2e", hover="#3a3a3c",
                         accent="#fa2d48", text="#f5f5f7", subtext="#98989d", border="#3a3a3c"),
    "macOS Clair": dict(bg="#ffffff", panel="#f2f2f5", card="#f5f5f7", hover="#e8e8ed",
                        accent="#fa2d48", text="#1d1d1f", subtext="#86868b", border="#d2d2d7"),
    "macOS Bleu": dict(bg="#1e1e20", panel="#2a2a2d", card="#2c2c2e", hover="#3a3a3c",
                       accent="#0a84ff", text="#f5f5f7", subtext="#98989d", border="#3a3a3c"),
    "4tafy": dict(bg="#0b0b10", panel="#15151d", card="#1f1f2b", hover="#2a2a3a",
                  accent="#a855f7", text="#ffffff", subtext="#a7a7b3", border="#2e2e3e"),
    "Spotify Classic": dict(bg="#000000", panel="#121212", card="#1f1f1f", hover="#2a2a2a",
                            accent="#1db954", text="#ffffff", subtext="#b3b3b3", border="#2a2a2a"),
    "Minuit": dict(bg="#070b14", panel="#0f1626", card="#18223a", hover="#22304f",
                   accent="#3b82f6", text="#e6edf7", subtext="#8fa0bd", border="#22304f"),
    "Océan": dict(bg="#031a1f", panel="#062a31", card="#0b3a43", hover="#0f4b57",
                  accent="#22d3ee", text="#e0fbff", subtext="#8cc4cc", border="#11505c"),
    "Coucher de soleil": dict(bg="#1a0b0b", panel="#241010", card="#331716", hover="#42201d",
                              accent="#fb923c", text="#fff4ec", subtext="#d0a594", border="#4a2622"),
    "Dracula": dict(bg="#1e1f29", panel="#282a36", card="#343746", hover="#44475a",
                    accent="#ff79c6", text="#f8f8f2", subtext="#a4a8c7", border="#44475a"),
    "Matrix": dict(bg="#000000", panel="#050f05", card="#0a1a0a", hover="#0f2a0f",
                   accent="#00ff66", text="#c8ffd8", subtext="#5fae78", border="#0f3a1a"),
    "Or & Noir": dict(bg="#0a0906", panel="#14120c", card="#1f1b12", hover="#2b2618",
                      accent="#eab308", text="#fff8e1", subtext="#b9ab83", border="#3a321c"),
    "Sakura": dict(bg="#fff1f5", panel="#ffffff", card="#ffe4ec", hover="#ffd6e3",
                   accent="#e8457a", text="#3a1f2b", subtext="#8a6574", border="#f6c6d6"),
}


def rgba(hex_color, alpha=1.0):
    c = QColor(hex_color)
    return f"rgba({c.red()},{c.green()},{c.blue()},{max(0, min(255, int(alpha * 255)))})"


def qcolor(hex_color, alpha=1.0):
    c = QColor(hex_color)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def on_color(hex_color):
    """Noir ou blanc selon ce qui est le plus lisible sur la couleur donnée."""
    c = QColor(hex_color)
    lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
    return "#000000" if lum > 160 else "#ffffff"


def lighten(hex_color, factor=115):
    return QColor(hex_color).lighter(factor).name()


def _glyph(kind, color):
    """Petit dessin (coche, chevrons) pour les feuilles de style, qui n'acceptent que des fichiers image."""
    import tempfile
    from pathlib import Path
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
    f = Path(tempfile.gettempdir()) / f"4tafy_{kind}_{QColor(color).name()[1:]}.png"
    if not f.exists():
        pts = {"tick": ((14, 33), (27, 46), (50, 19)), "up": ((16, 40), (32, 24), (48, 40)),
               "down": ((16, 24), (32, 40), (48, 24))}[kind]
        img = QImage(64, 64, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(color), 8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline(QPolygonF([QPointF(*q) for q in pts]))
        p.end()
        img.save(str(f))
    return f.as_posix()


def build_qss(settings):
    c = settings.colors
    op = settings["panel_opacity"] / 100
    R = settings["radius"]
    r = max(4, min(settings["radius"], 10))
    fs = settings["font_size"]
    font = settings["font_family"]
    t = c["text"]
    hair = rgba(t, 0.09)
    soft = rgba(t, 0.06)
    soft2 = rgba(t, 0.10)
    on_acc = on_color(c["accent"])
    return f"""
* {{ outline: 0; }}
QWidget {{ color: {t}; font-family: "{font}"; font-size: {fs}pt; }}
QMainWindow {{ background: transparent; }}

/* ---- structure de la fenêtre (style macOS) ---- */
QFrame#side {{ background: {rgba(c['panel'], op)}; border-top-left-radius: {R}px; border-right: 1px solid {hair}; }}
QFrame#content {{ background: {rgba(c['bg'], op)}; border-top-right-radius: {R}px; }}
QFrame#rail {{ background: transparent; border-right: 1px solid {hair}; }}
QFrame#libcol {{ background: transparent; }}
QLabel#coltitle {{ font-size: {fs + 6}pt; font-weight: 800; }}
QPushButton#chip {{ background: {soft2}; color: {t}; border: none; border-radius: 13px; padding: 5px 12px;
    font-weight: 500; }}
QPushButton#chip:hover {{ background: {rgba(t, 0.16)}; }}
QPushButton#chip:checked {{ background: {t}; color: {c['bg']}; font-weight: 600; }}
QPushButton#avatar {{ background: transparent; border: none; border-radius: 20px; padding: 0; }}
QLabel#stagekicker {{ color: rgba(255,255,255,0.62); font-size: {fs - 2}pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#stagetitle {{ color: #ffffff; font-size: {fs + 18}pt; font-weight: 800; }}
QLabel#stageartist {{ color: rgba(255,255,255,0.74); font-size: {fs + 2}pt; }}
QLabel#artistname {{ color: #ffffff; font-size: {fs + 36}pt; font-weight: 800; }}
QLabel#artistnamesmall {{ color: #ffffff; font-size: {fs + 20}pt; font-weight: 800; }}
QPushButton#stageghost {{ background: rgba(255,255,255,0.14); color: #ffffff; border: none; border-radius: 18px;
    padding: 0 18px; font-weight: 600; }}
QPushButton#stageghost:hover {{ background: rgba(255,255,255,0.24); }}
QFrame#stagesep {{ background: rgba(255,255,255,0.13); border: none; }}
QFrame#stagenext {{ background: transparent; border: none; border-radius: 9px; }}
QFrame#stagenext:hover {{ background: rgba(255,255,255,0.08); }}
QLabel#stagenexttitle {{ color: #ffffff; font-weight: 600; }}
QLabel#stagenextsub {{ color: rgba(255,255,255,0.62); font-size: {fs - 1}pt; }}
QPushButton#stageresume {{ background: #ffffff; color: #111111; border: none; border-radius: 18px;
    padding: 0 20px 0 16px; font-weight: 700; }}
QPushButton#stageresume:hover {{ background: #ececee; }}
QPushButton#chip:checked {{ font-weight: 500; }}
QPushButton#avatar:hover {{ background: {soft}; }}
QFrame#bar {{ background: {rgba(c['panel'], min(1, op + 0.04))}; border-top: 1px solid {hair};
             border-bottom-left-radius: {R}px; border-bottom-right-radius: {R}px; }}
QFrame#card {{ background: transparent; border-radius: {r + 2}px; }}
QFrame#card:hover {{ background: {soft}; }}
QFrame#tile {{ background: {soft}; border-radius: {r}px; }}
QFrame#tile:hover {{ background: {soft2}; }}
QFrame#studiocard {{ background: {soft}; border-radius: {r + 4}px; }}
QFrame#setcard {{ background: {soft}; border-radius: {r + 6}px; }}
QLabel#cardtitle {{ font-size: {fs + 2}pt; font-weight: 700; }}
QLabel#rowtitle {{ font-weight: 600; }}
QPushButton#segL, QPushButton#segR {{ background: {soft2}; color: {c['subtext']}; padding: 6px 14px; font-weight: 600;
    border-radius: 0; }}
QPushButton#segL {{ border-top-left-radius: 7px; border-bottom-left-radius: 7px; }}
QPushButton#segR {{ border-top-right-radius: 7px; border-bottom-right-radius: 7px; }}
QPushButton#segL:checked, QPushButton#segR:checked {{ background: {c['accent']}; color: {on_acc}; }}
QFrame#pcard {{ background: {soft}; border: 2px solid transparent; border-radius: {r + 4}px; }}
QFrame#pcard:hover {{ background: {soft2}; }}
QFrame#pcard[selected="true"] {{ border-color: {c['accent']}; }}
QFrame#sep {{ background: {hair}; max-height: 1px; min-height: 1px; }}
QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}

QLabel {{ background: transparent; }}
QLabel#logo {{ color: {t}; font-size: {fs + 4}pt; font-weight: 800; }}
QLabel#version {{ color: {rgba(c['subtext'], 0.75)}; font-size: {max(7, fs - 2)}pt; font-weight: 500; }}
QLabel#h1 {{ font-size: {fs + 18}pt; font-weight: 800; }}
QLabel#h2 {{ font-size: {fs + 5}pt; font-weight: 700; }}
QLabel#h3 {{ font-size: {fs + 1}pt; font-weight: 600; }}
QLabel#toolbartitle {{ font-size: {fs + 2}pt; font-weight: 700; }}
QLabel#sub, QLabel#small {{ color: {c['subtext']}; }}
QLabel#small {{ font-size: {max(7, fs - 1)}pt; }}
QLabel#section {{ color: {c['subtext']}; font-weight: 700; font-size: {max(7, fs - 1)}pt; }}
QLabel#chip {{ background: {soft}; border-radius: 11px; padding: 4px 12px; color: {c['subtext']}; }}
QLabel#nowtitle {{ font-weight: 600; }}
QLabel#nowartist {{ color: {c['subtext']}; font-size: {max(7, fs - 1)}pt; }}

/* ---- boutons ---- */
QPushButton {{ background: transparent; border: none; color: {c['subtext']}; padding: 6px 10px; border-radius: 6px; }}
QPushButton:hover {{ color: {t}; background: {soft}; }}
QPushButton:disabled {{ color: {rgba(c['subtext'], 0.4)}; }}
QPushButton#nav {{ text-align: left; padding: 6px 10px; color: {t}; font-weight: 500; border-radius: 6px; }}
QPushButton#nav:hover {{ background: {soft}; }}
QPushButton#nav:checked {{ background: {soft2}; font-weight: 600; }}
QPushButton#accent {{ background: {c['accent']}; color: {on_acc}; border-radius: 8px; padding: 7px 18px; font-weight: 600; }}
QPushButton#accent:hover {{ background: {lighten(c['accent'])}; color: {on_acc}; }}
QPushButton#ghost {{ background: {soft2}; color: {t}; border-radius: 8px; padding: 7px 16px; font-weight: 500; }}
QPushButton#ghost:hover {{ background: {rgba(t, 0.16)}; }}
QPushButton#icon {{ padding: 4px; border-radius: 6px; }}
QPushButton#icon:hover {{ background: {soft}; }}
QPushButton#icon:disabled {{ background: transparent; }}
QPushButton#playmain {{ background: {t}; border-radius: 21px; padding: 0; }}
QPushButton#playmain:hover {{ background: {t}; }}
QPushButton#playbig {{ background: {c['accent']}; border-radius: 26px; padding: 0; }}
QPushButton#cardplay {{ background: {c['accent']}; border-radius: 20px; padding: 0; }}
QPushButton#playbig:hover, QPushButton#cardplay:hover {{ background: {lighten(c['accent'])}; }}
QPushButton#swatch {{ border: 1px solid {hair}; border-radius: 8px; padding: 0; background: transparent; }}
QPushButton#swatch:hover {{ border-color: {t}; }}
QPushButton#preset {{ background: {soft}; border: 2px solid transparent; border-radius: 10px; padding: 8px;
                     color: {t}; font-weight: 600; }}
QPushButton#preset:hover {{ background: {soft2}; }}
QPushButton#preset:checked {{ border-color: {c['accent']}; }}

/* ---- champs ---- */
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QTimeEdit, QFontComboBox {{
    background: {soft}; border: 1px solid {hair}; border-radius: 7px; padding: 6px 9px;
    selection-background-color: {rgba(c['accent'], 0.40)}; selection-color: {t}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {rgba(c['accent'], 0.70)}; }}
QLineEdit#search {{ padding: 5px 8px; border-radius: 7px; }}
QLineEdit#homesearch {{ padding: 8px 10px; border-radius: 10px; font-size: {fs + 1}pt; }}
QPushButton#tophome {{ background: {soft2}; border: none; border-radius: 20px; }}
QPushButton#tophome:hover {{ background: {rgba(t, 0.18)}; }}
QPushButton#topgear {{ background: {soft2}; border: none; border-radius: 18px; }}
QPushButton#topgear:hover {{ background: {rgba(t, 0.18)}; }}
QPushButton#topgear:checked {{ background: {rgba(t, 0.24)}; }}
QPushButton#viewtoggle {{ background: transparent; border: none; border-radius: 7px; }}
QPushButton#viewtoggle:hover {{ background: {rgba(t, 0.08)}; }}
QPushButton#viewtoggle:checked {{ background: {rgba(t, 0.16)}; }}
QMenu#toolsmenu::item {{ padding: 8px 22px 8px 12px; font-weight: 600; }}
QMenu#toolsmenu::item:selected {{ background: {rgba(t, 0.12)}; color: {t}; }}
QLineEdit#topsearch {{ background: {soft2}; border: 1px solid transparent; border-radius: 20px; padding: 0 10px;
    font-size: {fs + 1}pt; }}
QLineEdit#topsearch:hover {{ background: {rgba(t, 0.15)}; }}
QLineEdit#topsearch:focus {{ background: {rgba(t, 0.15)}; border: 1px solid {rgba(c['accent'], 0.65)}; }}
QPushButton#rowbtn {{ background: {soft2}; color: {t}; border-radius: 7px; padding: 5px 10px; font-weight: 600; }}
QPushButton#rowbtn:hover {{ background: {rgba(t, 0.18)}; }}
QPushButton#rowbtn:disabled {{ background: {soft}; color: {c['subtext']}; }}
QToolButton#rowmore {{ border: none; border-radius: 7px; padding: 0; background: transparent; }}
QToolButton#rowmore:hover {{ background: {soft2}; }}
QToolButton#rowmore::menu-indicator {{ image: none; width: 0; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {c['panel']}; border: 1px solid {hair};
    selection-background-color: {rgba(c['accent'], 0.28)}; selection-color: {t}; padding: 4px; outline: 0; }}

QListWidget {{ background: transparent; border: none; }}
QListWidget::item {{ padding: 4px 6px; border-radius: 6px; color: {t}; }}
QListWidget::item:hover {{ background: {soft}; }}
QListWidget::item:selected {{ background: {soft2}; color: {t}; }}
QListWidget#trackpick {{ background: {soft}; border: 1px solid {hair}; border-radius: 10px; padding: 4px; outline: 0; }}
QListWidget#trackpick::item {{ padding: 2px 8px; margin: 1px 0; }}
QListWidget#trackpick::indicator {{ width: 15px; height: 15px; border-radius: 4px; border: 1px solid {rgba(t, 0.3)};
    background: transparent; margin-right: 4px; }}
QListWidget#trackpick::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}

QTreeWidget {{ background: transparent; border: none; color: {t}; selection-background-color: transparent;
    selection-color: {t}; alternate-background-color: transparent; }}
QTreeWidget::item {{ padding: 4px 2px; }}
QTreeWidget::item:selected, QTreeWidget::item:hover {{ background: {soft}; color: {t}; }}
QTableWidget {{ background: transparent; border: none; gridline-color: transparent;
    selection-background-color: transparent; selection-color: {t}; }}
QTableWidget::item {{ background: transparent; border: none; }}
QTableWidget::item:selected {{ background: transparent; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {c['subtext']}; border: none;
    border-bottom: 1px solid {hair}; padding: 5px 8px; font-weight: 600; font-size: {max(7, fs - 1)}pt; }}
QTableCornerButton::section {{ background: transparent; border: none; }}

QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px 1px; }}
QScrollBar::handle:vertical {{ background: {rgba(t, 0.22)}; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {rgba(c['accent'], 0.65)}; }}
QScrollBar::handle:horizontal:hover {{ background: {rgba(c['accent'], 0.65)}; }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 1px 2px; }}
QScrollBar::handle:horizontal {{ background: {rgba(t, 0.22)}; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

QSlider {{ min-height: 16px; }}
QSlider::groove:horizontal {{ height: 4px; background: {rgba(t, 0.16)}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {rgba(t, 0.75)}; border-radius: 2px; }}
QSlider::sub-page:horizontal:hover {{ background: {c['accent']}; }}
QSlider::groove:vertical {{ width: 4px; background: {rgba(t, 0.16)}; border-radius: 2px; }}
QSlider::add-page:vertical, QSlider::sub-page:vertical {{ background: {rgba(t, 0.16)}; border-radius: 2px; }}
QSlider::handle:vertical {{ background: #ffffff; width: 14px; height: 14px; margin: 0 -5px; border-radius: 7px;
                            border: 1px solid rgba(0,0,0,40); }}
QSlider::handle:horizontal {{ background: #ffffff; width: 12px; height: 12px; margin: -4px 0; border-radius: 6px;
                              border: 1px solid rgba(0,0,0,40); }}

QProgressBar {{ background: {soft2}; border: none; border-radius: 3px; max-height: 6px; color: transparent; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 3px; }}

QCheckBox {{ spacing: 8px; }}
QRadioButton {{ spacing: 8px; }}
QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 8px; border: 1px solid {rgba(t, 0.35)};
                           background: {soft}; }}
QRadioButton::indicator:checked {{ border: 4px solid {c['accent']}; background: #ffffff; width: 8px; height: 8px; }}
QCheckBox::indicator {{ width: 15px; height: 15px; border-radius: 4px; border: 1px solid {rgba(t, 0.3)}; background: {soft}; }}
QCheckBox::indicator:checked, QTreeWidget::indicator:checked, QTableWidget::indicator:checked,
QListWidget#trackpick::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']};
    image: url("{_glyph('tick', '#ffffff' if QColor(c['accent']).lightnessF() < 0.72 else '#101012')}"); }}
QTreeWidget::indicator, QTableWidget::indicator {{ width: 15px; height: 15px; border-radius: 4px;
    border: 1px solid {rgba(t, 0.3)}; background: {soft}; }}
QSpinBox QLineEdit, QTimeEdit QLineEdit {{ padding: 0 0 0 8px; background: transparent; border: none; }}
QSpinBox::up-button, QTimeEdit::up-button, QSpinBox::down-button, QTimeEdit::down-button {{ width: 20px; border: none;
    background: transparent; }}
QSpinBox::up-arrow, QTimeEdit::up-arrow {{ image: url("{_glyph('up', c['subtext'])}"); width: 12px; height: 12px; }}
QSpinBox::down-arrow, QTimeEdit::down-arrow {{ image: url("{_glyph('down', c['subtext'])}"); width: 12px; height: 12px; }}

/* ---- menus (popups arrondis, surbrillance accent comme sur Mac) ---- */
QMenu {{ background: {rgba(c['panel'], 0.97)}; border: 1px solid {rgba(t, 0.13)}; border-radius: 10px; padding: 5px; }}
QMenu::item {{ padding: 5px 22px 5px 12px; border-radius: 5px; color: {t}; }}
QMenu::item:selected {{ background: {rgba(c['accent'], 0.26)}; color: {t}; }}
QMenu::item:disabled {{ color: {c['subtext']}; }}
QMenu::separator {{ height: 1px; background: {hair}; margin: 4px 8px; }}
QToolTip {{ background: {c['panel']}; color: {t}; border: 1px solid {hair}; padding: 4px 8px; border-radius: 6px; }}
QDialog, QMessageBox, QInputDialog, QColorDialog {{ background: {c['panel']}; }}
QMessageBox QPushButton, QInputDialog QPushButton, QDialog QPushButton#dlg {{
    background: {soft2}; color: {t}; padding: 6px 18px; min-width: 70px; border-radius: 7px; }}
""" + square_qss(settings) + style_qss(settings)


# =========================================================================== styles de thème (la FORME)
# Un thème peut changer bien plus que les couleurs : forme des boutons, contours, menu de gauche, curseurs,
# cartes, police des titres… Ces réglages vivent dans settings["style"] (vide = look 4tafy normal).
STYLE_DEFAULTS = {
    "buttons": "rounded",     # rounded / pill / square / sharp
    "borders": "soft",        # soft (fins liserés) / none / neon (accent) / bold (gros traits, style néo-brutal)
    "nav": "soft",            # menu de gauche : soft / accent (pastille pleine) / bar (barre d'accent à gauche)
    "slider": "default",      # default / thick / line
    "scrollbar": "default",   # default / thin / bold
    "cards": "flat",          # flat (fond au survol) / filled / outlined
    "title_font": "",         # police des titres ("" = celle du texte)
    "title_weight": 800,
    "title_size": 18,         # titres = taille du texte + ce nombre (pt)
    "title_italic": False,
    "density": "normal",      # compact / normal / comfy
    "window_outline": "default",  # default / accent / none / bold
    "sidebar": "panel",       # panel / clear (transparent) / accent (teinté)
    "player_bar": "panel",    # panel / clear / accent
    "glass": False,           # verre liquide (thème « Liquid Glass ») : plaques de verre qui flottent, voir glass.py
}


def style_of(settings):
    st = settings.data.get("style") if hasattr(settings, "data") else None
    st = st if isinstance(st, dict) else {}
    return dict(STYLE_DEFAULTS, **{k: v for k, v in st.items() if k in STYLE_DEFAULTS})


def square_qss(settings):
    """Coins droits quand la fenêtre touche les bords de l'écran : MainWindow met la propriété « edge » sur ces trois
    panneaux et ne restyle qu'eux (changer toute la feuille figeait 4tafy plusieurs secondes)."""
    out = ['QFrame#side[edge="true"] { border-top-left-radius: 0px; }',
           'QFrame#content[edge="true"] { border-top-right-radius: 0px; }']
    if not style_of(settings)["glass"]:         # la capsule Liquid Glass reste ronde
        out.append('QFrame#bar[edge="true"] { border-bottom-left-radius: 0px; border-bottom-right-radius: 0px; }')
    return "\n".join(out) + "\n"


def style_qss(settings):
    """Règles ajoutées APRÈS la feuille de base : elles la remplacent là où le thème change la forme."""
    st = style_of(settings)
    if st == STYLE_DEFAULTS:
        return ""
    c = settings.colors
    t, acc = c["text"], c["accent"]
    on_acc = on_color(acc)
    fs = settings["font_size"]
    op = settings["panel_opacity"] / 100
    hair = rgba(t, 0.09)
    soft = rgba(t, 0.06)
    soft2 = rgba(t, 0.10)
    br = {"rounded": 8, "pill": 18, "square": 3, "sharp": 0}.get(st["buttons"], 8)
    fr = {"rounded": 7, "pill": 16, "square": 2, "sharp": 0}.get(st["buttons"], 7)
    pad = {"compact": (4, 12), "comfy": (10, 22)}.get(st["density"], (7, 18))
    nav_pad = {"compact": "4px 10px", "comfy": "9px 12px"}.get(st["density"], "6px 10px")
    out = []
    add = out.append

    # --- boutons, champs, menus : la forme
    add(f"QPushButton#accent, QPushButton#ghost, QPushButton#rowbtn, QPushButton#kbtn {{ border-radius: {br}px; "
        f"padding: {pad[0]}px {pad[1]}px; }}")
    add(f"QPushButton#icon {{ border-radius: {min(br, 8) if st['buttons'] != 'pill' else 14}px; }}")
    add(f"QPushButton#nav {{ border-radius: {min(br, 10)}px; padding: {nav_pad}; }}")
    add(f"QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QTimeEdit, QFontComboBox {{ border-radius: {fr}px; }}")
    add(f"QLineEdit#search, QLineEdit#homesearch {{ border-radius: {fr if st['buttons'] != 'pill' else 18}px; }}")
    add(f"QMenu {{ border-radius: {min(br + 2, 12)}px; }} QMenu::item {{ border-radius: {min(br, 6)}px; }}")
    add(f"QLabel#chip {{ border-radius: {11 if st['buttons'] in ('rounded', 'pill') else br}px; }}")
    add(f"QCheckBox::indicator {{ border-radius: {4 if br >= 6 else br}px; }}")
    add(f"QPushButton#playbig {{ border-radius: {26 if st['buttons'] in ('rounded', 'pill') else br + 2}px; }}")
    add(f"QPushButton#cardplay {{ border-radius: {20 if st['buttons'] in ('rounded', 'pill') else br + 2}px; }}")
    add(f"QPushButton#playmain {{ border-radius: {21 if st['buttons'] in ('rounded', 'pill') else br + 1}px; }}")
    add(f"QPushButton#preset {{ border-radius: {min(br + 2, 14)}px; }}")

    # --- contours
    if st["borders"] == "none":
        add("QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QTimeEdit, QFontComboBox { border: 1px solid transparent; }")
        add("QFrame#side { border-right: none; } QFrame#bar { border-top: none; }")
        add("QHeaderView::section { border-bottom: none; }")
    elif st["borders"] == "neon":
        add(f"QPushButton#accent {{ border: 1px solid {lighten(acc, 135)}; }}")
        add(f"QPushButton#ghost, QPushButton#rowbtn {{ border: 1px solid {rgba(acc, 0.55)}; background: {rgba(acc, 0.08)}; }}")
        add(f"QPushButton#ghost:hover, QPushButton#rowbtn:hover {{ background: {rgba(acc, 0.20)}; border-color: {acc}; }}")
        add(f"QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QTimeEdit, QFontComboBox {{ border: 1px solid {rgba(acc, 0.45)}; }}")
        add(f"QFrame#side {{ border-right: 1px solid {rgba(acc, 0.35)}; }} QFrame#bar {{ border-top: 1px solid {rgba(acc, 0.35)}; }}")
        add(f"QFrame#tile {{ border: 1px solid {rgba(acc, 0.30)}; }} QFrame#tile:hover {{ border-color: {acc}; }}")
        add(f"QFrame#card:hover {{ border: 1px solid {rgba(acc, 0.45)}; }}")
        add(f"QMenu {{ border: 1px solid {rgba(acc, 0.6)}; }}")
        add(f"QHeaderView::section {{ border-bottom: 1px solid {rgba(acc, 0.35)}; }}")
    elif st["borders"] == "bold":
        add(f"QPushButton#accent, QPushButton#ghost, QPushButton#rowbtn {{ border: 2px solid {t}; }}")
        add(f"QPushButton#accent:hover {{ background: {acc}; }}")
        add(f"QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QTimeEdit, QFontComboBox {{ border: 2px solid {t}; }}")
        add(f"QLineEdit:focus, QComboBox:focus {{ border: 2px solid {acc}; }}")
        add(f"QFrame#side {{ border-right: 2px solid {t}; }} QFrame#bar {{ border-top: 2px solid {t}; }}")
        add(f"QFrame#tile {{ border: 2px solid {t}; }} QFrame#card:hover {{ border: 2px solid {t}; }}")
        add(f"QPushButton#preset {{ border: 2px solid {t}; }} QPushButton#preset:checked {{ border-color: {acc}; }}")
        add(f"QMenu {{ border: 2px solid {t}; }} QHeaderView::section {{ border-bottom: 2px solid {t}; }}")
        add(f"QCheckBox::indicator {{ border: 2px solid {t}; }}")

    # --- menu de gauche
    if st["nav"] == "accent":
        add(f"QPushButton#nav:checked {{ background: {acc}; color: {on_acc}; font-weight: 700; }}")
    elif st["nav"] == "bar":
        add(f"QPushButton#nav {{ border-radius: 0; border-left: 3px solid transparent; }}")
        add(f"QPushButton#nav:checked {{ background: {rgba(acc, 0.12)}; border-left: 3px solid {acc}; color: {acc}; "
            "font-weight: 700; }")

    # --- curseurs
    if st["slider"] == "thick":
        add(f"QSlider::groove:horizontal {{ height: 8px; border-radius: {min(4, br)}px; background: {rgba(t, 0.14)}; }}")
        add(f"QSlider::sub-page:horizontal {{ background: {acc}; border-radius: {min(4, br)}px; }}")
        add(f"QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -4px 0; border-radius: {min(8, br)}px; "
            f"background: {t}; border: 2px solid {acc}; }}")
    elif st["slider"] == "line":
        add(f"QSlider::groove:horizontal {{ height: 2px; background: {rgba(t, 0.22)}; border-radius: 0; }}")
        add(f"QSlider::sub-page:horizontal {{ background: {acc}; border-radius: 0; }}")
        add(f"QSlider::handle:horizontal {{ width: 10px; height: 10px; margin: -4px 0; border-radius: 5px; "
            f"background: {acc}; border: none; }}")

    # --- barres de défilement
    if st["scrollbar"] == "thin":
        add(f"QScrollBar:vertical {{ width: 5px; }} QScrollBar::handle:vertical {{ border-radius: 2px; }}")
    elif st["scrollbar"] == "bold":
        add(f"QScrollBar:vertical {{ width: 12px; }} QScrollBar::handle:vertical {{ background: {acc}; "
            f"border-radius: {min(5, br)}px; }} QScrollBar::handle:vertical:hover {{ background: {lighten(acc)}; }}")

    # --- cartes
    if st["cards"] == "filled":
        add(f"QFrame#card {{ background: {soft}; }} QFrame#card:hover {{ background: {soft2}; }}")
    elif st["cards"] == "outlined":
        add(f"QFrame#card {{ border: 1px solid {hair}; }} QFrame#card:hover {{ border: 1px solid {acc}; "
            f"background: {soft}; }}")
    add(f"QFrame#card, QFrame#tile {{ border-radius: {min(br + 2, 16)}px; }}")

    # --- titres
    tf = f'font-family: "{st["title_font"]}";' if st["title_font"] else ""
    it = "font-style: italic;" if st["title_italic"] else ""
    w = int(st["title_weight"])
    add(f"QLabel#h1 {{ {tf} font-size: {fs + int(st['title_size'])}pt; font-weight: {w}; {it} }}")
    add(f"QLabel#h2 {{ {tf} font-weight: {min(900, w)}; {it} }}")
    add(f"QLabel#logo, QLabel#toolbartitle {{ {tf} {it} }}")

    # --- barre latérale / barre de lecture
    if st["sidebar"] == "clear":
        add(f"QFrame#side {{ background: {rgba(c['panel'], op * 0.35)}; }}")
    elif st["sidebar"] == "accent":
        add(f"QFrame#side {{ background: {rgba(acc, 0.10 + op * 0.08)}; }}")
    if st["player_bar"] == "clear":
        add(f"QFrame#bar {{ background: {rgba(c['panel'], op * 0.45)}; }}")
    elif st["player_bar"] == "accent":
        add(f"QFrame#bar {{ background: {rgba(acc, 0.16)}; }}")
    if st["glass"]:
        out.extend(glass_qss(c, fs))
    return "\n".join(out) + "\n"


def glass_qss(c, fs):
    """Liquid Glass (copié sur un modèle envoyé par l'auteur) : fond sombre uni, petits ronds et pilules de verre au fin
    liseré clair, et la barre de lecture en capsule flottante (placée par chrome.CapsuleWrap).
    (Qt ignore un arrondi plus grand que la moitié de la hauteur : rayons choisis en conséquence.)"""
    t, acc = c["text"], c["accent"]
    W = lambda a: rgba("#ffffff", a)                                   # noqa: E731
    glass = f"background: {W(0.045)}; border: 1px solid {W(0.13)};"
    glass_hi = f"background: {W(0.10)}; border: 1px solid {W(0.22)};"
    return [
        f"QFrame#side {{ background: {c['bg']}; border: none; }}",
        f"QFrame#content {{ background: {c['bg']}; border: none; }}",
        # la capsule du lecteur
        f"QFrame#bar {{ background: rgba(46,46,48,245); border: 1px solid {W(0.13)}; border-radius: 22px; }}",
        # menu de gauche : pastille grise discrète
        "QPushButton#nav { border-radius: 8px; border: none; padding: 6px 10px; font-weight: 600; }",
        f"QPushButton#nav:hover {{ background: {W(0.06)}; }}",
        f"QPushButton#nav:checked {{ background: {W(0.10)}; font-weight: 700; }}",
        f"QLabel#section {{ color: {c['subtext']}; }}",
        # barre du haut : petits ronds de verre, recherche en pilule
        f"QPushButton[tb=\"true\"] {{ {glass} border-radius: 16px; min-width: 22px; min-height: 22px; "
        f"padding: 4px; }}",
        f"QPushButton[tb=\"true\"]:hover {{ {glass_hi} }}",
        f"QPushButton#tophome, QPushButton#topgear {{ {glass} }}",
        f"QPushButton#tophome:hover, QPushButton#topgear:hover {{ {glass_hi} }}",
        f"QPushButton#topgear:checked {{ background: {W(0.16)}; }}",
        f"QLineEdit#topsearch {{ {glass} border-radius: 20px; }}",
        f"QLineEdit#topsearch:hover {{ background: {W(0.07)}; }}",
        f"QLineEdit#topsearch:focus {{ background: {W(0.08)}; border: 1px solid {W(0.30)}; }}",
        f"QPushButton#ghost, QPushButton#rowbtn, QPushButton#kbtn {{ {glass} color: {t}; border-radius: 14px; }}",
        f"QPushButton#ghost:hover, QPushButton#rowbtn:hover, QPushButton#kbtn:hover {{ {glass_hi} }}",
        f"QPushButton#accent {{ background: {acc}; color: {on_color(acc)}; border: none; border-radius: 14px; "
        "font-weight: 700; }",
        f"QPushButton#icon:hover, QPushButton#viewtoggle:hover {{ background: {W(0.07)}; }}",
        f"QPushButton#viewtoggle {{ border-radius: 14px; }}",
        f"QPushButton#viewtoggle:checked {{ {glass_hi} }}",
        # champs, puces, tuiles, encadrés
        f"QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QTimeEdit, QFontComboBox {{ {glass} border-radius: 12px; }}",
        f"QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {W(0.30)}; }}",
        "QLineEdit#search, QLineEdit#homesearch { border-radius: 14px; }",
        f"QLabel#chip {{ {glass} border-radius: 12px; }}",
        f"QFrame#tile {{ background: {W(0.05)}; border: none; border-radius: 8px; }}",
        f"QFrame#tile:hover {{ background: {W(0.09)}; }}",
        "QFrame#card { border-radius: 10px; }",
        f"QFrame#card:hover {{ background: {W(0.05)}; }}",
        f"QFrame#studiocard, QFrame#setcard, QFrame#pcard {{ {glass} border-radius: 14px; }}",
        f"QFrame#pcard[selected=\"true\"] {{ border: 2px solid {acc}; }}",
        f"QPushButton#preset {{ {glass} border-radius: 12px; }}",
        f"QPushButton#preset:hover {{ {glass_hi} }}",
        f"QPushButton#preset:checked {{ border: 2px solid {acc}; }}",
        # menus, bulles
        f"QMenu {{ background: rgba(44,44,46,250); border: 1px solid {W(0.14)}; border-radius: 12px; padding: 5px; }}",
        f"QMenu::item {{ border-radius: 7px; padding: 6px 22px 6px 12px; }}",
        f"QMenu::item:selected {{ background: {W(0.10)}; color: {t}; }}",
        f"QToolTip {{ background: rgba(44,44,46,250); border: 1px solid {W(0.14)}; border-radius: 8px; }}",
        f"QComboBox QAbstractItemView {{ background: #2c2c2e; border: 1px solid {W(0.14)}; }}",
        # curseurs blancs, fins
        f"QSlider::groove:horizontal {{ height: 4px; background: {W(0.20)}; border-radius: 2px; }}",
        "QSlider::sub-page:horizontal { background: #ffffff; border-radius: 2px; }",
        f"QSlider::sub-page:horizontal:hover {{ background: {acc}; }}",
        "QSlider::handle:horizontal { background: #ffffff; width: 12px; height: 12px; margin: -4px 0; "
        "border-radius: 6px; border: none; }",
        f"QCheckBox::indicator {{ border-radius: 5px; border: 1px solid {W(0.30)}; background: {W(0.05)}; }}",
        f"QCheckBox::indicator:checked {{ background: {acc}; border: 1px solid {acc}; }}",
        f"QScrollBar::handle:vertical {{ background: {W(0.22)}; border-radius: 3px; }}",
        f"QScrollBar::handle:vertical:hover {{ background: {W(0.40)}; }}",
        f"QHeaderView::section {{ border-bottom: 1px solid {W(0.08)}; }}",
        f"QFrame#sep {{ background: {W(0.08)}; }}",
    ]
