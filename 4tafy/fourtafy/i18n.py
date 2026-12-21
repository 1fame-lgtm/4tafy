"""Langue de l'interface (Paramètres → Langue). 4tafy est écrit en français ; en anglais, chaque texte AFFICHÉ
passe par tr() qui le traduit avec le dictionnaire de lang_en.py :

- textes fixes : traduction exacte ;
- textes avec une partie variable (« 12 titres ajoutés ») : modèles « F:{} titres ajoutés » → « {} tracks added » ;
- les textes posés directement par Qt (QLabel("…"), QPushButton("…")…) sont traduits quand le widget s'affiche
  la première fois ; ceux posés ensuite (setText, setToolTip, menus, listes…) au moment où ils sont posés.

Changer de langue demande un redémarrage de 4tafy (fait par un bouton dans Paramètres).
FOURTAFY_I18N_LOG=1 : les textes restés en français sont notés dans ~/4tafy/i18n_manquants.txt.
"""
import os
import re

LANG = "fr"
LANGUAGES = [("fr", "Français"), ("en", "English")]
_EN = {}
_PATTERNS = []
_missing = set()
_LETTERS = re.compile(r"[A-Za-zÀ-ÿ]")
_FRENCHY = re.compile(r"[àâçéèêëîïôûùœ]|\b(le|la|les|un|une|des|du|de|ton|ta|tes|son|sons|titre|titres|et|à|pour|"
                      r"dans|avec|sur|pas|est|ce|cette|aucun|aucune|choisis|ajouter|lecture|musique)\b", re.I)


def _build():
    from .lang_en import EN, EXTRA_PATTERNS
    _EN.clear()
    _PATTERNS.clear()
    for fr, en in EN.items():
        if fr.startswith("F:"):
            tpl = fr[2:]
            parts = tpl.split("{}")
            rx = "".join(re.escape(p) + ("(.*?)" if i < len(parts) - 1 else "") for i, p in enumerate(parts))
            # morceaux fixes du modèle : vérifiés très vite (str.find) AVANT d'essayer l'expression régulière
            _PATTERNS.append((len(tpl.replace("{}", "")), re.compile(rx, re.S), en, parts))
        else:
            _EN[fr] = en
    for rx, en in EXTRA_PATTERNS:
        _PATTERNS.append((len(rx), re.compile(rx, re.S), en, None))
    _PATTERNS.sort(key=lambda x: -x[0])   # les modèles les plus précis d'abord


def _may_match(text, parts):
    """Les morceaux fixes du modèle sont-ils dans le texte, dans l'ordre (début et fin compris) ?"""
    if parts is None:
        return True
    if not text.startswith(parts[0]) or not text.endswith(parts[-1]):
        return False
    pos = len(parts[0])
    for lit in parts[1:-1]:
        if lit:
            i = text.find(lit, pos)
            if i < 0:
                return False
            pos = i + len(lit)
    return len(text) - len(parts[-1]) >= pos


_cache = {}


def tr(text):
    """Le texte dans la langue choisie (inchangé en français, ou si aucune traduction n'est connue)."""
    if LANG == "fr" or not isinstance(text, str) or not text or not _LETTERS.search(text):
        return text
    hit = _EN.get(text)
    if hit is not None:
        return hit
    hit = _cache.get(text)
    if hit is not None:
        return hit
    out = _translate(text)
    if len(_cache) > 20000:
        _cache.clear()
    _cache[text] = out
    return out


def _translate(text):
    core = text.strip()
    if core != text and core in _EN:   # espaces autour (« ␣␣Importer ») gardés
        lead = text[: len(text) - len(text.lstrip())]
        trail = text[len(text.rstrip()):]
        return lead + _EN[core] + trail
    if len(text) < 600:
        for _n, rx, en, parts in _PATTERNS:
            if _may_match(text, parts):
                m = rx.fullmatch(text)
                if m:
                    return en.format(*[tr(g) for g in m.groups()])
    if "\n" in text:
        parts = text.split("\n")
        out = [tr(p) for p in parts]
        if out != parts:
            return "\n".join(out)
    log = os.environ.get("FOURTAFY_I18N_LOG")
    if log and (log == "2" or _FRENCHY.search(text)) and len(text) < 400:
        _missing.add(text)
    return text


def missing():
    return sorted(_missing)


def save_missing(path):
    if _missing:
        from pathlib import Path
        Path(path).write_text("\n".join(repr(s) for s in sorted(_missing)), encoding="utf-8")


# --------------------------------------------------------------------------- branchement sur Qt
def install(lang):
    """À appeler AVANT de créer la moindre fenêtre."""
    global LANG
    LANG = lang if lang in dict(LANGUAGES) else "fr"
    if LANG == "fr":
        return
    _build()
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import (QAbstractButton, QComboBox, QFileDialog, QGroupBox, QHeaderView, QInputDialog,
                                   QLabel, QLineEdit, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit,
                                   QTableWidget, QTableWidgetItem, QTabWidget, QTreeWidgetItem, QWidget)

    def wrap(cls, name, idx=(0,)):
        orig = getattr(cls, name)

        def f(self, *a, **k):
            a = list(a)
            for i in idx:
                if i < len(a) and isinstance(a[i], str):
                    a[i] = tr(a[i])
            return orig(self, *a, **k)
        setattr(cls, name, f)

    for cls, name in ((QLabel, "setText"), (QAbstractButton, "setText"), (QWidget, "setToolTip"),
                      (QWidget, "setWindowTitle"), (QLineEdit, "setPlaceholderText"),
                      (QPlainTextEdit, "setPlaceholderText"), (QAction, "setText"), (QAction, "setToolTip"),
                      (QMenu, "setTitle"), (QGroupBox, "setTitle"), (QListWidgetItem, "setText"),
                      (QTableWidgetItem, "setText"), (QListWidgetItem, "setToolTip"),
                      (QTableWidgetItem, "setToolTip"), (QMessageBox, "setText"),
                      (QMessageBox, "setInformativeText")):
        wrap(cls, name)
    # listes déroulantes : leur CONTENU reste en français (le code et les plugins lisent currentText(), et les
    # signaux envoient ce texte) ; seul l'AFFICHAGE est traduit (voir install_filter)
    _ = QComboBox
    wrap(QTabWidget, "addTab", (1, 2))
    wrap(QTabWidget, "setTabText", (1,))
    wrap(QMenu, "addMenu", (0, 1))
    wrap(QMenu, "addSection", (0, 1))
    wrap(QTreeWidgetItem, "setText", (1,))
    wrap(QMessageBox, "addButton", (0,))

    orig_add = QMenu.addAction

    def add_action(self, *a, **k):
        a = [tr(x) if isinstance(x, str) else x for x in a]
        return orig_add(self, *a, **k)
    QMenu.addAction = add_action

    orig_labels = QTableWidget.setHorizontalHeaderLabels
    QTableWidget.setHorizontalHeaderLabels = lambda self, labels: orig_labels(self, [tr(x) for x in labels])

    for name in ("question", "warning", "information", "critical"):   # fenêtres de message toutes faites
        orig = getattr(QMessageBox, name)

        def msg(*a, _o=orig, **k):
            return _o(*[tr(x) if isinstance(x, str) else x for x in a], **k)
        setattr(QMessageBox, name, staticmethod(msg))
    for name in ("getOpenFileName", "getOpenFileNames", "getSaveFileName", "getExistingDirectory"):
        orig = getattr(QFileDialog, name)

        def dlg(*a, _o=orig, **k):
            a = list(a)
            for i in (1, 3):   # titre, filtre (l'argument 2 est un chemin : on n'y touche pas)
                if i < len(a) and isinstance(a[i], str):
                    a[i] = tr(a[i])
            return _o(*a, **k)
        setattr(QFileDialog, name, staticmethod(dlg))
    for name in ("getText", "getItem", "getInt", "getDouble"):
        orig = getattr(QInputDialog, name)

        def inp(*a, _o=orig, **k):
            a = list(a)
            for i in (1, 2):
                if i < len(a) and isinstance(a[i], str):
                    a[i] = tr(a[i])
            return _o(*a, **k)
        setattr(QInputDialog, name, staticmethod(inp))
    _ = QHeaderView  # (en-têtes : via setHorizontalHeaderLabels)


def install_filter(app):
    """Traduit les textes donnés directement au constructeur (QLabel("…"), QPushButton("…")…) quand le widget
    s'affiche pour la première fois."""
    if LANG == "fr":
        return
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtWidgets import (QAbstractButton, QComboBox, QLabel, QLineEdit, QMenu, QPlainTextEdit, QStyle,
                                   QStyledItemDelegate, QStyleOptionComboBox, QStylePainter)

    class ComboDelegate(QStyledItemDelegate):
        """Menu déroulant : chaque choix affiché traduit (le texte stocké ne change pas)."""

        def initStyleOption(self, opt, index):
            super().initStyleOption(opt, index)
            opt.text = tr(opt.text)

    def paint_combo(box):
        """Liste fermée : on la dessine nous-mêmes avec le texte traduit."""
        p = QStylePainter(box)
        opt = QStyleOptionComboBox()
        box.initStyleOption(opt)
        opt.currentText = tr(opt.currentText)
        p.drawComplexControl(QStyle.CC_ComboBox, opt)
        p.drawControl(QStyle.CE_ComboBoxLabel, opt)
        p.end()

    class Filter(QObject):
        def eventFilter(self, obj, e):
            t = e.type()
            if t == QEvent.Paint and isinstance(obj, QComboBox) and not obj.isEditable():
                try:
                    paint_combo(obj)
                    return True
                except Exception:
                    return False
            if t == QEvent.Polish and not obj.property("_i18n"):
                obj.setProperty("_i18n", True)
                try:
                    if isinstance(obj, (QLabel, QAbstractButton)):
                        t = obj.text()
                        if t:
                            obj.setText(t)        # setText est déjà branché sur tr()
                    tip = obj.toolTip()
                    if tip:
                        obj.setToolTip(tip)
                    if isinstance(obj, (QLineEdit, QPlainTextEdit)) and obj.placeholderText():
                        obj.setPlaceholderText(obj.placeholderText())
                    if isinstance(obj, QMenu) and obj.title():
                        obj.setTitle(obj.title())
                    if isinstance(obj, QComboBox) and type(obj.itemDelegate()).__name__ in (
                            "QStyledItemDelegate", "QItemDelegate", "QComboMenuDelegate", "QComboBoxDelegate"):
                        obj.setItemDelegate(ComboDelegate(obj))
                    if obj.isWindow() and obj.windowTitle():
                        obj.setWindowTitle(obj.windowTitle())
                except RuntimeError:
                    pass
            return False

    app._i18n_filter = Filter(app)
    app.installEventFilter(app._i18n_filter)
