"""Widgets réutilisables de l'interface."""
import re
import time

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QDrag, QFont, QFontMetrics, QPainter, QPen, QPixmap
from PySide6.QtCore import QMimeData
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QApplication, QComboBox, QFrame, QHBoxLayout, QHeaderView,
                               QLabel, QLayout, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSizePolicy,
                               QSlider, QStyle, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from . import graphics as gfx
from .importer import SOURCE_LABELS
from .fx import STATE, CoverView, HoverGlow
from .i18n import tr
from .themes import on_color, qcolor


def fmt_time(seconds):
    seconds = int(seconds or 0)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def fmt_total(seconds):
    seconds = int(seconds or 0)
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    return f"{h} h {m} min" if h else f"{m} min"


# --------------------------------------------------------------------------- noms d'artistes cliquables
# « A feat. B, C x D » → A, B, C, D. « & » reste dans le nom : c'est souvent un duo (« Djadja & Dinaz »,
# « Simon & Garfunkel ») ; la page de « Djadja » retrouve quand même ses sons en duo (voir artist_page).
_ARTIST_SEP = re.compile(r"(\s*(?:,|\bfeat\.|\bfeat\b|\bft\.|\bft\b|\bx\b|\bwith\b)\s*)", re.I)


def artist_names(text):
    """Les artistes d'un champ « Artiste », dans l'ordre (« A feat. B » → ["A", "B"] ; « A & B » reste entier)."""
    return [p.strip() for i, p in enumerate(_ARTIST_SEP.split(text or "")) if i % 2 == 0 and p.strip()]


def artist_layout(fm, text, x, width):
    """Morceaux de « A feat. B » placés sur une ligne : [(texte affiché, nom de l'artiste ou None, x, largeur)].
    Ce qui ne rentre pas est raccourci avec « … » (jamais de débordement)."""
    out, cur, end = [], x, x + width
    for i, piece in enumerate(_ARTIST_SEP.split(text or "")):
        if not piece:
            continue
        name = piece.strip() if i % 2 == 0 and piece.strip() else None
        w = fm.horizontalAdvance(piece)
        if cur + w > end:
            shown = fm.elidedText(piece, Qt.ElideRight, max(0, end - cur))
            if shown:
                out.append((shown, name, cur, fm.horizontalAdvance(shown)))
            break
        out.append((piece, name, cur, w))
        cur += w
    return out


# --------------------------------------------------------------------------- slider cliquable
class ClickSlider(QSlider):
    """Slider qui saute directement à l'endroit cliqué."""
    def __init__(self, *a):
        super().__init__(Qt.Horizontal, *a)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            val = QStyle.sliderValueFromPosition(self.minimum(), self.maximum(),
                                                 int(e.position().x()), self.width())
            self.setValue(val)
            self.sliderMoved.emit(val)
        super().mousePressEvent(e)


class VolumeSlider(QSlider):
    """Curseur de volume dessiné à la main : la poignée reste TOUJOURS entière et ronde (avec la feuille de style
    Qt, elle était rognée en bout de course). Rainure arrondie, partie remplie à la couleur d'accent de la barre."""
    PAD = 8                 # marge de chaque côté = rayon de la poignée agrandie + 1

    def __init__(self, colors_fn, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.colors_fn = colors_fn
        self.accent = None          # couleur de la partie remplie (None = accent du thème)
        self._drag = False
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        self.setMinimumHeight(18)
        self.setStyleSheet("QSlider { background: transparent; }")

    def set_accent(self, color):
        self.accent = color
        self.update()

    def _value_at(self, x):
        span = max(1, self.width() - 2 * self.PAD)
        f = min(1.0, max(0.0, (x - self.PAD) / span))
        return round(self.minimum() + f * (self.maximum() - self.minimum()))

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return super().mousePressEvent(e)
        self._drag = True
        self.setSliderDown(True)
        v = self._value_at(e.position().x())
        self.setValue(v)
        self.sliderMoved.emit(v)
        e.accept()

    def mouseMoveEvent(self, e):
        if self._drag:
            v = self._value_at(e.position().x())
            self.setValue(v)
            self.sliderMoved.emit(v)
        e.accept()

    def mouseReleaseEvent(self, e):
        if self._drag:
            self._drag = False
            self.setSliderDown(False)
        e.accept()

    def paintEvent(self, _e):
        c = self.colors_fn()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cy = h / 2
        x0, x1 = self.PAD, w - self.PAD
        rng = max(1, self.maximum() - self.minimum())
        f = (self.value() - self.minimum()) / rng
        x = x0 + f * (x1 - x0)
        hot = self.underMouse() or self._drag
        p.setPen(Qt.NoPen)
        p.setBrush(qcolor(c["text"], 0.16))
        p.drawRoundedRect(QRectF(x0, cy - 2, x1 - x0, 4), 2, 2)
        acc = QColor(self.accent or c["accent"])
        if not hot and not self.accent:
            acc = qcolor(c["text"], 0.75)
        p.setBrush(acc)
        if x > x0:
            p.drawRoundedRect(QRectF(x0, cy - 2, x - x0, 4), 2, 2)
        r = 7.0 if hot else 6.0
        p.setBrush(QColor(0, 0, 0, 50))                 # petite ombre
        p.drawEllipse(QPointF(x, cy + 0.7), r, r)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QPointF(x, cy), r, r)
        p.end()


# --------------------------------------------------------------------------- flow layout
class FlowLayout(QLayout):
    """Layout qui passe à la ligne automatiquement (grille de cartes)."""
    def __init__(self, parent=None, spacing=16):
        super().__init__(parent)
        self._items = []
        self._sp = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _do(self, rect, test):
        x, y, line_h = rect.x(), rect.y(), 0
        for it in self._items:
            hint = it.sizeHint()
            nx = x + hint.width() + self._sp
            if nx - self._sp > rect.right() and line_h > 0:
                x = rect.x()
                y += line_h + self._sp
                nx = x + hint.width() + self._sp
                line_h = 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x = nx
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y()


class EvenFlow(FlowLayout):
    """Comme FlowLayout, mais les éléments s'élargissent ensemble pour remplir toute la ligne."""
    def __init__(self, parent=None, spacing=16, least=240):
        super().__init__(parent, spacing)
        self._least = least

    def _do(self, rect, test):
        if not self._items:
            return 0
        n = max(1, int((rect.width() + self._sp) // (self._least + self._sp)))
        w = (rect.width() - self._sp * (n - 1)) / n
        h = max(it.sizeHint().height() for it in self._items)
        for i, it in enumerate(self._items):
            if not test:
                x = round(rect.x() + (i % n) * (w + self._sp))
                it.setGeometry(QRect(x, rect.y() + (i // n) * (h + self._sp), int(w), h))
        rows = (len(self._items) + n - 1) // n
        return rows * h + (rows - 1) * self._sp


class ElidedLabel(QLabel):
    """Texte sur une ligne, raccourci avec « … » selon la place disponible (jamais de chevauchement)."""

    def __init__(self, text="", name=None):
        super().__init__()
        self.full = tr(text or "")
        if name:
            self.setObjectName(name)
        self.setToolTip(self.full)
        self.setMinimumWidth(30)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def set_full(self, text):
        self.full = tr(text or "")
        self.setToolTip(self.full)
        self._elide()

    def _elide(self):
        self.setText(self.fontMetrics().elidedText(self.full, Qt.ElideRight, self.width()))

    def resizeEvent(self, e):
        self._elide()
        super().resizeEvent(e)


class ArtistLabel(ElidedLabel):
    """Nom(s) d'artiste : chaque artiste est cliquable (souligné au survol) et ouvre sa page.
    set_artist(texte, False) = simple texte (« Rien en lecture »…)."""
    artist_clicked = Signal(str)

    def __init__(self, text="", name=None):
        super().__init__(text, name)
        self.clickable = False
        self.hover = None
        self.setMouseTracking(True)

    def set_artist(self, text, clickable=True):
        self.clickable = clickable and bool(artist_names(text))
        self.hover = None
        self.setCursor(Qt.ArrowCursor)
        self.set_full(text)
        if self.clickable:
            self.setToolTip(tr("Voir l'artiste"))

    def _pieces(self):
        r = self.contentsRect()
        pieces = artist_layout(self.fontMetrics(), self.full, r.x(), r.width())
        if pieces and self.alignment() & Qt.AlignHCenter:
            used = pieces[-1][2] + pieces[-1][3] - r.x()
            shift = max(0, (r.width() - used) // 2)
            pieces = [(t, n, x + shift, w) for t, n, x, w in pieces]
        return pieces

    def _hit(self, pos):
        if not self.clickable:
            return None
        for _text, name, x, w in self._pieces():
            if name and x <= pos.x() <= x + w:
                return name
        return None

    def mouseMoveEvent(self, e):
        hit = self._hit(e.position().toPoint())
        if hit != self.hover:
            self.hover = hit
            self.setCursor(Qt.PointingHandCursor if hit else Qt.ArrowCursor)
            self.update()
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        if self.hover:
            self.hover = None
            self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        hit = self._hit(e.position().toPoint()) if e.button() == Qt.LeftButton else None
        if hit:
            self.artist_clicked.emit(hit)
            e.accept()
            return
        super().mousePressEvent(e)

    def paintEvent(self, e):
        if not self.clickable:
            return super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setPen(self.palette().color(self.foregroundRole()))
        r = self.contentsRect()
        for text, name, x, w in self._pieces():
            f = QFont(self.font())
            f.setUnderline(bool(name) and name == self.hover)
            p.setFont(f)
            p.drawText(QRectF(x, r.y(), w + 2, r.height()), Qt.AlignLeft | Qt.AlignVCenter, text)
        p.end()


def clear_layout(layout):
    while layout.count():
        it = layout.takeAt(0)
        w = it.widget()
        if w:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        elif it.layout():
            clear_layout(it.layout())


# --------------------------------------------------------------------------- cartes
class Clickable(QFrame, HoverGlow):
    """Carte / ligne cliquable. Effets (fx.py) : lueur qui suit la souris, contour lumineux, onde au clic."""
    clicked = Signal()
    right_clicked = Signal(QPoint)

    def __init__(self, name="card", parent=None):
        super().__init__(parent)
        self.setObjectName(name)
        self.setAttribute(Qt.WA_Hover)
        self.setCursor(Qt.PointingHandCursor)
        self._glow_init()

    def enterEvent(self, e):
        self._glow_enter(e.position())
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._glow_leave()
        super().leaveEvent(e)

    def mouseMoveEvent(self, e):
        self._glow_move(e.position())
        super().mouseMoveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._glow_press(e.position())
        super().mousePressEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._g_k > 0.003 or self._g_ripples:
            p = QPainter(self)
            self._glow_paint(p)
            p.end()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        elif e.button() == Qt.RightButton:
            self.right_clicked.emit(e.globalPosition().toPoint())


class Card(Clickable):
    """Grande carte : pochette + titre + sous-titre ; un bouton lecture apparaît au survol."""
    play_clicked = Signal()

    def __init__(self, pixmap, title, subtitle, size=150, play_icon=None, parent=None):
        super().__init__("card", parent)
        self.setFixedWidth(size + 20)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 12)
        lay.setSpacing(2)
        img = CoverView(pixmap, size, 10, pad=8)       # 8 px autour : la place de s'incliner
        self.cover = img
        lay.addWidget(img)
        lay.addSpacing(0)
        fm = QFontMetrics(self.font())
        title, subtitle = tr(title), tr(subtitle)
        big = QFont(self.font())                   # le titre est plus gros et plus gras que le texte courant
        big.setPointSizeF(big.pointSizeF() + 1)
        big.setWeight(QFont.Bold)
        t = QLabel(QFontMetrics(big).elidedText(title, Qt.ElideRight, size))
        t.setObjectName("h3")
        t.setToolTip(title)
        s = QLabel(fm.elidedText(subtitle, Qt.ElideRight, size))
        s.setObjectName("small")
        for x in (t, s):
            x.setContentsMargins(8, 0, 8, 0)
            lay.addWidget(x)
        self.play = None
        if play_icon is not None:
            self.play = QPushButton(self)          # posé sur la pochette (la pochette laisse passer la souris)
            self.play.setObjectName("cardplay")
            self.play.setIcon(play_icon)
            self.play.setIconSize(QSize(18, 18))
            self.play.setFixedSize(40, 40)
            self.play.setCursor(Qt.PointingHandCursor)
            self.play.move(10 + size - 48, 10 + size - 48)
            self.play.clicked.connect(self.play_clicked)
            self.play.hide()

    def glow_changed(self, k):
        self.cover.set_zoom(k)

    def mouseMoveEvent(self, e):
        self.cover.set_mouse(e.position())
        super().mouseMoveEvent(e)

    def enterEvent(self, e):
        self.cover.set_mouse(e.position())
        if self.play:
            from .fx import glow_button
            glow_button(self.play, 0.8)
            self.play.raise_()
            self.play.show()
            from .anim import slide_in
            slide_in(self.play, 0, 10, 170)        # le bouton lecture monte en douceur
        super().enterEvent(e)

    def leaveEvent(self, e):
        if self.play:
            self.play.hide()
        super().leaveEvent(e)


class Tile(Clickable):
    """Raccourci horizontal (pochette + nom), comme en haut de l'accueil Spotify."""
    def __init__(self, pixmap, title, parent=None):
        super().__init__("tile", parent)
        self.setFixedHeight(64)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 12, 0)
        lay.setSpacing(14)
        img = CoverView(pixmap, 64, 6)
        self.cover = img
        lay.addWidget(img)
        t = ElidedLabel(title, "h3")
        lay.addWidget(t, 1)

    def glow_changed(self, k):
        self.cover.set_zoom(k)


# --------------------------------------------------------------------------- table des titres
SORT_ROLE = Qt.UserRole + 1
COL_NUM, COL_TITLE, COL_ALBUM, COL_SOURCE, COL_ADDED, COL_LIKE, COL_DUR = range(7)
LYRIC_ROLE = Qt.UserRole + 7   # colonne Album : la case montre une ligne de paroles trouvée par la recherche


class SortItem(QTableWidgetItem):
    def __lt__(self, other):
        a, b = self.data(SORT_ROLE), other.data(SORT_ROLE)
        try:
            return a < b
        except TypeError:
            return str(a) < str(b)


class RowDelegate(QStyledItemDelegate):
    def __init__(self, table):
        super().__init__(table)
        self.t = table

    def paint(self, p, opt, idx):
        t = self.t
        c = t.colors
        row, col = idx.row(), idx.column()
        tid = t.row_id(row)
        track = t.lib.get(tid)
        r = opt.rect
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        fade, dy = t.reveal.progress(row)
        if fade < 1.0:                     # ligne qui vient d'entrer à l'écran : fondu + petit glissement
            p.setOpacity(fade)
        selected = bool(opt.state & QStyle.State_Selected)
        row_rect = QRect(0, r.y(), t.viewport().width(), r.height()).adjusted(4, 1, -4, -1)
        p.setClipRect(r)                   # (avant le décalage : la ligne qui glisse ne déborde pas sur sa voisine)
        if dy:
            p.translate(0, dy)
        p.setPen(Qt.NoPen)
        if selected:
            # sélection douce : verre teinté de l'accent (plus fort à gauche), fin contour et petite barre d'accent ;
            # le texte garde ses couleurs (plus de ligne toute rouge avec un accent très vif)
            from PySide6.QtGui import QLinearGradient
            g = QLinearGradient(row_rect.left(), 0, row_rect.right(), 0)
            g.setColorAt(0, qcolor(c["accent"], 0.30))
            g.setColorAt(0.45, qcolor(c["accent"], 0.16))
            g.setColorAt(1, qcolor(c["accent"], 0.10))
            p.setBrush(g)
        elif row == t.hover_row:
            p.setBrush(qcolor(c["text"], 0.08))
        elif row % 2 == 1:
            p.setBrush(qcolor(c["text"], 0.025))
        else:
            p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(row_rect, 6, 6)
        if selected:
            p.setPen(QPen(qcolor(c["accent"], 0.45), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(row_rect).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
            p.setPen(Qt.NoPen)
            if col == COL_NUM:
                p.setBrush(QColor(c["accent"]))
                p.drawRoundedRect(QRectF(row_rect.left() + 4, row_rect.center().y() - 11, 3, 22), 1.5, 1.5)
        if row == t.hover_row and STATE["hover"] and t.hover_x is not None:
            # lueur d'accent qui suit la souris le long de la ligne (fx.py)
            from PySide6.QtGui import QRadialGradient
            g = QRadialGradient(QPointF(t.hover_x, row_rect.center().y()), 240)
            g.setColorAt(0, qcolor(c["accent"], 0.20))
            g.setColorAt(0.5, qcolor(c["accent"], 0.06))
            g.setColorAt(1, qcolor(c["accent"], 0.0))
            p.setBrush(g)
            p.drawRoundedRect(row_rect, 6, 6)
        p.setClipping(False)
        playing = tid is not None and tid == t.playing_id
        sub = QColor(c["subtext"])
        txt = QColor(c["text"])
        acc = QColor(c["accent"])
        if selected:
            sub = qcolor(c["text"], 0.72)          # sur la sélection teintée, le sous-texte reste bien lisible
        if not track:
            p.restore()
            return
        if col == COL_NUM:
            if playing and t.is_playing:
                gfx.equalizer_bars(p, r, acc, t.phase)
            elif row == t.hover_row:
                gfx.icon("play", txt.name(), 32).paint(p, QRect(r.center().x() - 8, r.center().y() - 8, 16, 16))
            else:
                p.setPen(acc if playing else sub)
                p.drawText(r, Qt.AlignCenter, str(idx.data(Qt.DisplayRole)))
        elif col == COL_TITLE:
            pm = gfx.track_cover(track, 40, 5)
            p.drawPixmap(r.x() + 4, r.y() + (r.height() - 40) // 2, pm)
            x = r.x() + 56
            w = r.width() - 60
            f = QFont(opt.font)
            f.setWeight(QFont.DemiBold)
            p.setFont(f)
            p.setPen(acc if playing else txt)
            fm = QFontMetrics(f)
            p.drawText(QRect(x, r.y() + 7, w, r.height() // 2 - 4), Qt.AlignLeft | Qt.AlignBottom,
                       fm.elidedText(track["title"], Qt.ElideRight, w))
            p.setFont(opt.font)
            p.setPen(sub)
            ay, ah = r.y() + r.height() // 2 + 2, r.height() // 2 - 6
            if not track["artist"]:
                p.drawText(QRect(x, ay, w, ah), Qt.AlignLeft | Qt.AlignTop,
                           QFontMetrics(opt.font).elidedText(tr("Artiste inconnu"), Qt.ElideRight, w))
            else:  # chaque artiste est cliquable : souligné au survol
                hov = t.hover_artist[1] if t.hover_artist and t.hover_artist[0] == row else None
                for piece, name, px, pw in artist_layout(QFontMetrics(opt.font), track["artist"], x, w):
                    on = name is not None and name == hov
                    f = QFont(opt.font)
                    f.setUnderline(on)
                    p.setFont(f)
                    p.setPen(txt if on else sub)
                    p.drawText(QRect(px, ay, pw + 2, ah), Qt.AlignLeft | Qt.AlignTop, piece)
        elif col == COL_LIKE:
            if track["liked"] or row == t.hover_row or selected:
                name = "heart_full" if track["liked"] else "heart"
                color = (acc.name() if track["liked"] else sub.name()) if selected else \
                    (c["accent"] if track["liked"] else c["subtext"])
                gfx.icon(name, color, 36).paint(p, QRect(r.center().x() - 9, r.center().y() - 9, 18, 18))
        else:
            lyric = col == COL_ALBUM and bool(idx.data(LYRIC_ROLE))   # ligne de paroles : couleur d'accent
            f = QFont(opt.font)
            p.setFont(f)
            p.setPen(acc if lyric else sub)
            align = (Qt.AlignRight if col == COL_DUR else Qt.AlignLeft) | Qt.AlignVCenter
            text = str(idx.data(Qt.DisplayRole) or "")
            rr = r.adjusted(8, 0, -12, 0)
            p.drawText(rr, align, QFontMetrics(f).elidedText(text, Qt.ElideRight, rr.width()))
        p.restore()


class DragReorder:
    """Glisser-déposer pour RÉORDONNER les lignes d'une liste ou d'un tableau : on attrape une ligne (ou la
    sélection), une ligne de couleur montre où elle va tomber, la liste défile seule près des bords, Échap annule.
    À la fin : rows_moved(lignes déplacées, ligne devant laquelle les poser ; nombre de lignes = à la fin)."""

    def _dr_init(self):
        self._dr_on = False
        self._dr_press = None      # (position, lignes à déplacer si on glisse)
        self._dr_rows = None       # lignes en cours de déplacement
        self._dr_to = None
        self._dr_pos = None
        self._dr_scroll = QTimer(self, interval=40, timeout=self._dr_autoscroll)

    def set_reorderable(self, on):
        self._dr_on = bool(on)
        if not on:
            self._dr_cancel()

    def _dr_selected_rows(self):
        return sorted({i.row() for i in self.selectionModel().selectedRows()} |
                      {i.row() for i in self.selectedIndexes()})

    def _dr_before_press(self, e):
        """Avant le clic normal : retient la sélection (on peut glisser plusieurs lignes sélectionnées)."""
        self._dr_press = None
        if not self._dr_on or e.button() != Qt.LeftButton or e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier):
            return
        pos = e.position().toPoint()
        row = self.indexAt(QPoint(4, pos.y())).row()
        if row < 0:
            return
        sel = self._dr_selected_rows()
        self._dr_press = (pos, sel if row in sel else [row])

    def _dr_move(self, e):
        """True si le mouvement sert au glisser-déposer (le reste de la souris est alors ignoré)."""
        if self._dr_press is None or not (e.buttons() & Qt.LeftButton):
            return False
        pos = e.position().toPoint()
        if self._dr_rows is None:
            if (pos - self._dr_press[0]).manhattanLength() < QApplication.startDragDistance():
                return True
            self._dr_rows = self._dr_press[1]
            self.viewport().setCursor(Qt.ClosedHandCursor)
            self._dr_scroll.start()
        self._dr_pos = pos
        self._dr_to = self._dr_insert_at(pos.y())
        self.viewport().update()
        return True

    def _dr_release(self, e):
        """True si le relâchement termine un glisser-déposer (pas de clic sur la ligne dans ce cas)."""
        rows, to = self._dr_rows, self._dr_to
        self._dr_press = None
        if rows is None:
            return False
        self._dr_cancel()
        if to is not None and not self._dr_noop(rows, to):
            self.rows_moved.emit(list(rows), int(to))
        return True

    def _dr_cancel(self):
        self._dr_press = self._dr_rows = self._dr_to = self._dr_pos = None
        self._dr_scroll.stop()
        self.viewport().unsetCursor()
        self.viewport().update()

    def _dr_noop(self, rows, to):
        """Poser un bloc de lignes qui se suivent juste avant ou juste après lui-même ne change rien."""
        shown = [r for r in range(rows[0], rows[-1] + 1) if not self.isRowHidden(r)]
        return shown == [r for r in rows if not self.isRowHidden(r)] and rows[0] <= to <= rows[-1] + 1

    def _dr_visible(self):
        return [r for r in range(self.model().rowCount()) if not self.isRowHidden(r)]

    def _dr_insert_at(self, y):
        n = self.model().rowCount()
        r = self.indexAt(QPoint(4, int(y))).row()
        if r < 0:
            vis = self._dr_visible()
            if not vis:
                return 0
            return vis[0] if y < self.visualRect(self.model().index(vis[0], 0)).top() else n
        if y < self.visualRect(self.model().index(r, 0)).center().y():
            return r
        return next((i for i in range(r + 1, n) if not self.isRowHidden(i)), n)

    def _dr_autoscroll(self):
        if self._dr_pos is None:
            return
        y, h, sb = self._dr_pos.y(), self.viewport().height(), self.verticalScrollBar()
        step = -18 if y < 28 else 18 if y > h - 28 else 0
        if step:
            sb.setValue(sb.value() + step)
            self._dr_to = self._dr_insert_at(y)
            self.viewport().update()

    def _dr_paint(self, colors):
        """Par-dessus la liste : lignes déplacées voilées + ligne d'arrivée (couleur d'accent)."""
        if self._dr_rows is None or self._dr_to is None:
            return
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        w = self.viewport().width()
        for r in self._dr_rows:
            if not self.isRowHidden(r):
                rect = self.visualRect(self.model().index(r, 0))
                p.fillRect(QRect(0, rect.top(), w, rect.height()), qcolor(colors["accent"], 0.12))
        n = self.model().rowCount()
        if self._dr_to < n:
            y = self.visualRect(self.model().index(self._dr_to, 0)).top()
        else:
            vis = self._dr_visible()
            y = self.visualRect(self.model().index(vis[-1], 0)).bottom() + 1 if vis else 0
        y = max(1, min(self.viewport().height() - 2, y))
        accent = QColor(colors["accent"])
        p.setPen(Qt.NoPen)
        p.setBrush(accent)
        p.drawRoundedRect(QRectF(10, y - 1, w - 20, 2), 1, 1)
        p.drawEllipse(QPointF(10, y), 3.5, 3.5)
        p.end()


TRACKS_MIME = "application/x-4tafy-tracks"     # sons glissés depuis une liste (ids, un par ligne)


def tracks_in(mime):
    if not mime.hasFormat(TRACKS_MIME):
        return []
    return [t for t in bytes(mime.data(TRACKS_MIME)).decode("utf-8").split("\n") if t]


class ReorderList(QListWidget, DragReorder):
    """QListWidget dont on réordonne les lignes à la souris (playlists de la barre de gauche).
    On peut aussi y lâcher des sons glissés depuis une liste : tracks_dropped(ligne, ids)."""
    rows_moved = Signal(list, int)
    tracks_dropped = Signal(int, list)

    def __init__(self, colors, parent=None):
        super().__init__(parent)
        self.colors = colors
        self._dr_init()
        self._drop_row = None
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)

    # sons lâchés sur une playlist
    def dragEnterEvent(self, e):
        if tracks_in(e.mimeData()):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if not tracks_in(e.mimeData()):
            return e.ignore()
        r = self.indexAt(e.position().toPoint()).row()
        if r != self._drop_row:
            self._drop_row = r if r >= 0 else None
            self.viewport().update()
        if r >= 0:
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self._drop_row = None
        self.viewport().update()

    def dropEvent(self, e):
        ids, r = tracks_in(e.mimeData()), self.indexAt(e.position().toPoint()).row()
        self._drop_row = None
        self.viewport().update()
        if ids and r >= 0:
            e.acceptProposedAction()
            self.tracks_dropped.emit(r, ids)
        else:
            e.ignore()

    def mousePressEvent(self, e):
        self._dr_before_press(e)
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not self._dr_move(e):
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if not self._dr_release(e):
            super().mouseReleaseEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self._dr_rows is not None:
            self._dr_cancel()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        self._dr_paint(self.colors)
        if self._drop_row is not None and self._drop_row < self.count():
            p = QPainter(self.viewport())
            p.setRenderHint(QPainter.Antialiasing)
            r = QRectF(self.visualRect(self.model().index(self._drop_row, 0))).adjusted(1.5, 1.5, -1.5, -1.5)
            p.setBrush(qcolor(self.colors["accent"], 0.16))
            pen = p.pen(); pen.setColor(QColor(self.colors["accent"])); pen.setWidthF(1.5); p.setPen(pen)
            p.drawRoundedRect(r, 7, 7)
            p.end()


class TrackTable(QTableWidget, DragReorder):
    play_row = Signal(int)
    like_toggled = Signal(str)
    menu_requested = Signal(list, QPoint)
    artist_clicked = Signal(str)
    rows_moved = Signal(list, int)      # glisser-déposer (playlist, file d'attente) : voir DragReorder

    HEADERS = ["#", "Titre", "Album", "Source", "Ajouté le", "", "Durée"]

    def __init__(self, lib, colors, parent=None):
        super().__init__(0, len(self.HEADERS), parent)
        self.lib = lib
        self.colors = colors
        self.hover_x = None
        self.hover_row = -1
        self.hover_artist = None   # (ligne, artiste) sous la souris
        self.playing_id = None
        self.is_playing = False
        self.phase = 0.0
        self._dr_init()
        from .fx import RowReveal
        self.reveal = RowReveal(self)      # lignes qui apparaissent en glissant pendant le défilement
        self.setHorizontalHeaderLabels(self.HEADERS)
        self.setItemDelegate(RowDelegate(self))
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(54)
        self.setShowGrid(False)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setWordWrap(False)
        self.viewport().setAutoFillBackground(False)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        h = self.horizontalHeader()
        h.setHighlightSections(False)
        h.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.setSectionResizeMode(COL_TITLE, QHeaderView.Stretch)
        for col, w in ((COL_NUM, 52), (COL_ALBUM, 190), (COL_SOURCE, 110), (COL_ADDED, 110),
                       (COL_LIKE, 40), (COL_DUR, 72)):
            self.setColumnWidth(col, w)
        h.setSectionResizeMode(COL_NUM, QHeaderView.Fixed)
        h.setSectionResizeMode(COL_LIKE, QHeaderView.Fixed)
        h.setSortIndicator(COL_NUM, Qt.AscendingOrder)

    def resizeEvent(self, e):
        """Fenêtre étroite : les colonnes « Ajouté le » puis « Source » laissent la place au titre."""
        super().resizeEvent(e)
        w = self.viewport().width()
        self.setColumnHidden(COL_ADDED, w < 820)
        self.setColumnHidden(COL_SOURCE, w < 700)

    def set_tracks(self, tracks, sortable=True):
        self._dr_cancel()
        self.reveal.reset()
        self.setSortingEnabled(False)
        self.clearContents()
        self.setRowCount(len(tracks))
        for i, t in enumerate(tracks):
            vals = [
                (str(i + 1), i),
                (t["title"], t["title"].lower()),
                (t["album"], t["album"].lower()),
                (tr(SOURCE_LABELS.get(t["source"], t["source"].title()))
                 + (tr("  à vérifier") if t.get("match") == "uncertain" else ""), t["source"]),
                (time.strftime("%d/%m/%Y", time.localtime(t["added"])), t["added"]),
                ("", int(t["liked"])),
                (fmt_time(t["duration"]), t["duration"]),
            ]
            for col, (text, key) in enumerate(vals):
                it = SortItem(text)
                it.setData(SORT_ROLE, key)
                if col == 0:
                    it.setData(Qt.UserRole, t["id"])
                self.setItem(i, col, it)
        h = self.horizontalHeader()
        if sortable:
            self.setSortingEnabled(True)
            self.sortItems(h.sortIndicatorSection(), h.sortIndicatorOrder())
        else:
            h.setSortIndicator(COL_NUM, Qt.AscendingOrder)
        h.setSortIndicatorShown(sortable)

    def row_id(self, row):
        it = self.item(row, 0)
        return it.data(Qt.UserRole) if it else None

    def visible_ids(self):
        return [self.row_id(r) for r in range(self.rowCount()) if not self.isRowHidden(r)]

    def selected_ids(self):
        rows = sorted({i.row() for i in self.selectedIndexes()})
        return [self.row_id(r) for r in rows]

    def apply_filter(self, text, lyric_hits=None):
        """lyric_hits : {id du son: ligne de paroles} ; ces sons restent visibles, la ligne s'affiche dans la
        colonne Album (recherche par paroles)."""
        text = text.lower().strip()
        hits = lyric_hits or {}
        for r in range(self.rowCount()):
            tid = self.row_id(r)
            t = self.lib.get(tid)
            hay = f"{t['title']} {t['artist']} {t['album']} {t['source']}".lower() if t else ""
            by_info = not text or text in hay
            line = None if by_info else hits.get(tid)
            self.setRowHidden(r, not by_info and line is None)
            cell = self.item(r, COL_ALBUM)
            want = f"« {line} »" if line else (t["album"] if t else "")
            if cell and cell.text() != want:
                cell.setText(want)
                cell.setData(LYRIC_ROLE, bool(line))

    def visible_index_of_row(self, row):
        ids = self.visible_ids()
        tid = self.row_id(row)
        return ids.index(tid) if tid in ids else 0

    def artist_at(self, pos):
        """Nom de l'artiste sous la souris (ligne « artiste » sous le titre), sinon None."""
        row, col = self.rowAt(pos.y()), self.columnAt(pos.x())
        track = self.lib.get(self.row_id(row)) if row >= 0 and col == COL_TITLE else None
        if not track or not track["artist"]:
            return None
        r = self.visualRect(self.model().index(row, COL_TITLE))
        fm = QFontMetrics(self.font())
        top = r.y() + r.height() // 2 + 2
        if not top - 2 <= pos.y() <= top + fm.height() + 2:
            return None
        for _piece, name, px, pw in artist_layout(fm, track["artist"], r.x() + 56, r.width() - 60):
            if name and px <= pos.x() <= px + pw:
                return name
        return None

    # glisser des sons hors de la liste (sur une playlist du menu de gauche)
    def _ext_drag(self, rows):
        ids = [self.row_id(r) for r in rows if self.row_id(r)]
        self._ext_press = None
        if not ids:
            return
        mime = QMimeData()
        mime.setData(TRACKS_MIME, "\n".join(ids).encode("utf-8"))
        t = self.lib.tracks.get(ids[0]) or {}
        label = t.get("title", "") if len(ids) == 1 else tr("{} titres").replace("{}", str(len(ids)))
        f = QFont(self.font()); f.setBold(True)
        fm = QFontMetrics(f)
        label = fm.elidedText(label, Qt.ElideRight, 260)
        w, h = fm.horizontalAdvance(label) + 28, fm.height() + 14
        dpr = self.devicePixelRatioF()
        pm = QPixmap(int(w * dpr), int(h * dpr)); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor(self.colors["accent"]))
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        p.setFont(f); p.setPen(QColor(on_color(self.colors["accent"])))
        p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, label)
        p.end()
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.setPixmap(pm)
        drag.setHotSpot(QPoint(-12, h // 2))
        drag.exec(Qt.CopyAction)

    # interactions
    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        rs = getattr(self, "_rsel", None)
        if rs is not None and e.buttons() & Qt.RightButton:     # clic droit maintenu + glisser = sélection
            vh = self.viewport().height()
            sb = self.verticalScrollBar()
            if pos.y() < 24:
                sb.setValue(sb.value() - 14)
            elif pos.y() > vh - 24:
                sb.setValue(sb.value() + 14)
            row = self.rowAt(min(max(pos.y(), 0), vh - 1))
            if row < 0:
                row = self.rowCount() - 1 if pos.y() > 0 else 0
            if row != rs[1]:
                self._rsel = (rs[0], row, True)
                lo, hi = sorted((rs[0], row))
                self.select_rows(range(lo, hi + 1))
            return
        if self._dr_rows is not None and pos.x() < 0:      # on sort de la liste par la gauche : vers les playlists
            rows = list(self._dr_rows)
            self._dr_cancel()
            return self._ext_drag(rows)
        if self._dr_move(e):
            return
        press = getattr(self, "_ext_press", None)
        if press is not None and e.buttons() & Qt.LeftButton:
            if (pos - press[0]).manhattanLength() >= QApplication.startDragDistance():
                return self._ext_drag(press[1])
            return
        row = self.rowAt(pos.y())
        artist = self.artist_at(pos)
        hover_artist = (row, artist) if artist else None
        if row != self.hover_row or hover_artist != self.hover_artist:
            self.hover_row = row
            self.hover_artist = hover_artist
            self.hover_x = pos.x()
            self.viewport().update()
        elif STATE["hover"] and row >= 0 and pos.x() != self.hover_x:
            self.hover_x = pos.x()                     # la lueur suit la souris : seule la ligne est redessinée
            ry = self.rowViewportPosition(row)
            self.viewport().update(QRect(0, ry, self.viewport().width(), self.rowHeight(row)))
        col = self.columnAt(pos.x())
        self.viewport().setCursor(Qt.PointingHandCursor if (col in (COL_NUM, COL_LIKE) and row >= 0) or artist
                                  else Qt.ArrowCursor)
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        self.hover_row = -1
        self.hover_artist = None
        self.hover_x = None
        self.viewport().update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        pos = e.position().toPoint()
        row, col = self.rowAt(pos.y()), self.columnAt(pos.x())
        if e.button() == Qt.RightButton:
            self._rsel = (row, row, False) if row >= 0 else None      # (départ, ligne actuelle, a glissé)
            self._menu_pending = None
            if row >= 0 and row not in {i.row() for i in self.selectedIndexes()}:
                self.selectRow(row)
            return
        if e.button() == Qt.LeftButton and row >= 0:
            artist = self.artist_at(pos)
            if artist:
                self.artist_clicked.emit(artist)
                return
            if col == COL_LIKE:
                self.like_toggled.emit(self.row_id(row))
                self.viewport().update()
                return
            if col == COL_NUM:
                self.play_row.emit(row)
                return
        self._dr_before_press(e)
        self._ext_press = None
        if (not self._dr_on and e.button() == Qt.LeftButton and row >= 0
                and not e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier)):
            sel = self._dr_selected_rows()
            self._ext_press = (pos, sel if row in sel else [row])
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._ext_press = None
        if e.button() == Qt.RightButton:
            pending, self._menu_pending = getattr(self, "_menu_pending", None), None
            if pending is not None:          # menu demandé pendant que le bouton était encore enfoncé
                self._rsel = None
                self._menu(pending)
            return
        if not self._dr_release(e):
            super().mouseReleaseEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        self._dr_paint(self.colors)

    def mouseDoubleClickEvent(self, e):
        row = self.rowAt(int(e.position().y()))
        if row >= 0:
            self.play_row.emit(row)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self._dr_rows is not None:
            self._dr_cancel()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) and self.currentRow() >= 0:
            self.play_row.emit(self.currentRow())
        else:
            super().keyPressEvent(e)

    def select_ids(self, ids):
        """Re-sélectionne des sons après un réordonnancement."""
        ids = set(ids)
        self.select_rows([r for r in range(self.rowCount()) if self.row_id(r) in ids])

    def select_rows(self, rows):
        self.clearSelection()
        mode = self.selectionMode()
        self.setSelectionMode(QAbstractItemView.MultiSelection)
        for r in rows:
            self.selectRow(r)
        self.setSelectionMode(mode)

    def _menu(self, pos):
        if QApplication.mouseButtons() & Qt.RightButton:   # bouton encore enfoncé : on attend qu'il soit relâché
            self._menu_pending = pos
            return
        rs, self._rsel = getattr(self, "_rsel", None), None
        if rs is not None and rs[2]:                       # sélection faite en glissant : menu pour toute la sélection
            ids = self.selected_ids()
            if ids:
                return self.menu_requested.emit(ids, self.viewport().mapToGlobal(pos))
        row = self.rowAt(pos.y())
        if row < 0:
            return
        if row not in {i.row() for i in self.selectedIndexes()}:
            self.selectRow(row)
        self.menu_requested.emit(self.selected_ids(), self.viewport().mapToGlobal(pos))


def hline():
    f = QFrame()
    f.setObjectName("sep")
    f.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    return f


class Switch(QCheckBox):
    """Interrupteur façon macOS (même API qu'une case à cocher : setChecked, toggled…), à la couleur d'accent."""

    def __init__(self, colors, parent=None):
        super().__init__(parent)
        self._colors = colors            # fonction → couleurs du thème actuel
        self._pos = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(38, 22)
        self._anim = QVariantAnimation(self, duration=160, easingCurve=QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._moved)
        self.toggled.connect(self._animate)

    def _moved(self, v):
        self._pos = float(v)
        self.update()

    def _animate(self, on):
        self._anim.stop()
        if not self.isVisible():
            self._moved(1.0 if on else 0.0)
            return
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def showEvent(self, e):
        self._pos = 1.0 if self.isChecked() else 0.0
        super().showEvent(e)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def sizeHint(self):
        return QSize(38, 22)

    def paintEvent(self, _e):
        c = self._colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        off, on = qcolor(c["text"], 0.18), QColor(c["accent"])
        k = self._pos   # mélange de la couleur « éteint » vers l'accent selon la position du bouton
        track = QColor.fromRgbF(*[a + (b - a) * k for a, b in zip(off.getRgbF(), on.getRgbF())])
        if not self.isEnabled():
            track.setAlphaF(track.alphaF() * 0.4)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setBrush(track)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 4
        x = r.left() + 2 + (r.width() - d - 4) * self._pos
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(x, r.top() + 2, d, d))
        p.end()


class TrackPicker(QWidget):
    """Choix des sons (Effets & outils, Studio) : source + recherche en haut, liste avec pochettes et durées.
    multi=True : une case par son (clic n'importe où sur la ligne), « Tout cocher / Tout décocher » et le compte.
    multi=False : un clic choisit le son (Studio).
    current_changed(id) : son cliqué en dernier ; checked_changed() : les cases ont changé."""
    current_changed = Signal(str)
    checked_changed = Signal()
    ROW = 40

    def __init__(self, lib, multi=True, rows=6, mark=None, parent=None):
        super().__init__(parent)
        self.lib, self.multi, self.mark = lib, multi, mark
        self.current = None
        self._checked = []                    # ids cochés, dans l'ordre où ils ont été cochés
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.source = QComboBox()
        self.source.setMinimumWidth(220)
        self.source.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.source.setMinimumContentsLength(18)
        self.source.currentIndexChanged.connect(lambda _i: self._fill())
        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher un son…")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(220)
        self.search.setMaximumWidth(320)
        self.search.textChanged.connect(self._filter)
        top.addWidget(self.source)
        top.addStretch()
        top.addWidget(self.search)
        lay.addLayout(top)
        self.list = QListWidget()
        self.list.setObjectName("trackpick")
        self.list.setIconSize(QSize(30, 30))
        self.list.setUniformItemSizes(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.setFixedHeight(rows * self.ROW + 10)
        self.list.itemClicked.connect(self._clicked)
        lay.addWidget(self.list)
        self.foot = QWidget()
        fl = QHBoxLayout(self.foot)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(8)
        self.count = QLabel("")
        self.count.setObjectName("small")
        self.count.setMinimumWidth(10)
        self.count.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # long titre : élidé, jamais dessous
        self.all_btn = QPushButton("Tout cocher")
        self.none_btn = QPushButton("Tout décocher")
        for b in (self.all_btn, self.none_btn):
            b.setObjectName("ghost")
            b.setCursor(Qt.PointingHandCursor)
        self.all_btn.clicked.connect(lambda: self._set_visible_checked(True))
        self.none_btn.clicked.connect(self.uncheck_all)
        fl.addWidget(self.count, 1)
        fl.addWidget(self.all_btn)
        fl.addWidget(self.none_btn)
        lay.addWidget(self.foot)
        self.foot.setVisible(multi)
        self.refresh()

    # ------------------------------------------------------------------ remplissage
    def _label(self, t):
        name = f"{t['artist']} — {t['title']}" if t.get("artist") else t["title"]
        extra = self.mark(t) if self.mark else ""
        return f"{name}   ({fmt_time(t.get('duration'))}){extra}"

    def refresh(self):
        """Relit les playlists et les sons (après un ajout, une suppression…)."""
        cur = self.source.currentData()
        self.source.blockSignals(True)
        self.source.clear()
        self.source.addItem("Toute la bibliothèque", None)
        for pl in self.lib.playlists:
            self.source.addItem(f"Playlist : {pl['name']}", pl["id"])
        self.source.setCurrentIndex(max(0, self.source.findData(cur)))
        self.source.blockSignals(False)
        alive = {t["id"] for t in self.lib.all_tracks()}
        self._checked = [i for i in self._checked if i in alive]
        self._fill()

    def source_id(self):
        return self.source.currentData()

    def source_name(self):
        return self.source.currentText()

    def _fill(self):
        pid = self.source.currentData()
        tracks = self.lib.playlist_tracks(pid) if pid else self.lib.all_tracks()
        checked = set(self._checked)
        self.list.setUpdatesEnabled(False)
        self.list.clear()
        for t in tracks:
            it = QListWidgetItem(gfx.track_cover(t, 30, 5), self._label(t))
            it.setData(Qt.UserRole, t["id"])
            it.setSizeHint(QSize(0, self.ROW))
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)   # la case se coche d'un clic sur toute la ligne
            if self.multi:
                it.setCheckState(Qt.Checked if t["id"] in checked else Qt.Unchecked)
            self.list.addItem(it)
            if t["id"] == self.current:
                it.setSelected(True)
        self.list.setUpdatesEnabled(True)
        self._filter(self.search.text())
        self._update_count()

    def _filter(self, text):
        words = text.casefold().split()
        for i in range(self.list.count()):
            it = self.list.item(i)
            low = it.text().casefold()
            it.setHidden(not all(w in low for w in words))

    def _item(self, tid):
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) == tid:
                return self.list.item(i)
        return None

    def update_label(self, tid):
        it, t = self._item(tid), self.lib.get(tid)
        if it and t:
            it.setText(self._label(t))

    # ------------------------------------------------------------------ choix
    def _clicked(self, it):
        tid = it.data(Qt.UserRole)
        if self.multi:
            on = it.checkState() != Qt.Checked
            it.setCheckState(Qt.Checked if on else Qt.Unchecked)
            if on:
                self._checked.append(tid)
            elif tid in self._checked:
                self._checked.remove(tid)
            self._update_count()
            self.checked_changed.emit()
        self.current = tid
        self.current_changed.emit(tid)

    def set_current(self, tid, check_only=False):
        """Montre et sélectionne ce son (passe sur « Toute la bibliothèque » s'il n'est pas dans la source).
        check_only : ce son devient le seul coché (ouverture depuis le clic droit d'un son)."""
        if not self.lib.get(tid):
            return
        self.current = tid
        if check_only and self.multi:
            self._checked = [tid]
        if self._item(tid) is None:
            self.source.blockSignals(True)
            self.source.setCurrentIndex(0)
            self.source.blockSignals(False)
        if self.search.text():
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
        self._fill()
        it = self._item(tid)
        if it:
            self.list.setCurrentItem(it)
            self.list.scrollToItem(it, QAbstractItemView.PositionAtCenter)
        if check_only:
            self.checked_changed.emit()

    def checked_ids(self):
        alive = [i for i in self._checked if self.lib.get(i)]
        return alive

    def _set_visible_checked(self, on):
        have = set(self._checked)
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.isHidden():
                continue
            tid = it.data(Qt.UserRole)
            it.setCheckState(Qt.Checked if on else Qt.Unchecked)
            if on and tid not in have:
                self._checked.append(tid)
                have.add(tid)
        self._update_count()
        self.checked_changed.emit()

    def uncheck_all(self):
        self._checked = []
        for i in range(self.list.count()):
            self.list.item(i).setCheckState(Qt.Unchecked)
        self._update_count()
        self.checked_changed.emit()

    def _update_count(self):
        if not self.multi:
            return
        ids = self.checked_ids()
        if not ids:
            txt = "Clique sur les sons à cocher"
        elif len(ids) == 1:
            txt = f"1 son coché : « {self.lib.get(ids[0])['title']} »"
        else:
            txt = f"{len(ids)} sons cochés"
        self.count.setText(txt)
        visible = [self.list.item(i) for i in range(self.list.count()) if not self.list.item(i).isHidden()]
        self.all_btn.setEnabled(any(it.checkState() != Qt.Checked for it in visible))
        self.none_btn.setEnabled(bool(ids))



class TwoLineDelegate(QStyledItemDelegate):
    """Ligne de la colonne « Ma musique » : pochette, titre, petite ligne grise dessous (texte « titre\\nsous-titre »).
    Sélection / survol : fond doux arrondi ; l'élément en cours (sélectionné) a son titre à la couleur d'accent."""

    def __init__(self, colors, parent=None):
        super().__init__(parent)
        self.colors = colors                 # fonction → couleurs du thème

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), 56)

    def paint(self, p, option, index):
        from PySide6.QtWidgets import QStyle
        c = self.colors()
        r = option.rect
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        sel = bool(option.state & QStyle.State_Selected)
        hov = bool(option.state & QStyle.State_MouseOver)
        if sel or hov:
            bg = QColor(c["text"])
            bg.setAlpha(26 if sel else 14)
            p.setPen(Qt.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(QRectF(r).adjusted(0, 2, -2, -2), 9, 9)
        icon = index.data(Qt.DecorationRole)
        x = r.left() + 8
        if icon is not None:
            pm = icon.pixmap(QSize(42, 42)) if hasattr(icon, "pixmap") else icon
            p.drawPixmap(QRect(x, r.top() + (r.height() - 42) // 2, 42, 42), pm)
            x += 42 + 12
        text = (index.data(Qt.DisplayRole) or "").split("\n", 1)
        title, sub = text[0], (text[1] if len(text) > 1 else "")
        w = r.right() - x - 8
        f = QFont(option.font)
        f.setWeight(QFont.DemiBold if sel else QFont.Medium)
        p.setFont(f)
        fm = QFontMetrics(f)
        p.setPen(QColor(c["accent"] if sel else c["text"]))
        cy = r.top() + r.height() // 2
        p.drawText(QRect(x, cy - fm.height() - (0 if sub else -fm.height() // 2), w, fm.height()),
                   Qt.AlignLeft | Qt.AlignVCenter, fm.elidedText(title, Qt.ElideRight, w))
        if sub:
            f2 = QFont(option.font)
            f2.setPointSizeF(max(7.0, f.pointSizeF() - 1.5) if f.pointSizeF() > 0 else 8.0)
            p.setFont(f2)
            fm2 = QFontMetrics(f2)
            p.setPen(QColor(c["subtext"]))
            p.drawText(QRect(x, cy + 1, w, fm2.height()), Qt.AlignLeft | Qt.AlignVCenter,
                       fm2.elidedText(sub, Qt.ElideRight, w))
        p.restore()
