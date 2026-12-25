"""Page ARTISTE : on y arrive en cliquant sur un nom d'artiste (liste des titres, lecteur, paroles, recherche en
ligne, clic droit → Voir l'artiste).
En haut, un bandeau aux couleurs de l'artiste (sa photo, son nom, tes écoutes) ; quand on défile, le nom se range dans
la barre du haut. Ensuite : tes sons les plus écoutés de cet artiste et ses albums, tous ses sons de la bibliothèque
(featurings compris), puis ses titres populaires sur Deezer, avec « Ajouter » pour ceux qu'on n'a pas encore."""
import re

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout,
                               QWidget)

from . import graphics as gfx
from .matcher import norm
from .i18n import tr
from .online_search import Searcher
from .pages import OnlineAdder, OnlineRow
from .fx import CoverView
from .stage_view import motion, soft_shadow
from .widgets import Card, Clickable, ElidedLabel, FlowLayout, TrackTable, artist_names, clear_layout, fmt_total

PHOTO = 216                        # photo de l'artiste, penchée dans le bandeau
TOP_SHOWN = 10                     # titres populaires visibles avant « Afficher plus »
_FEAT = re.compile(r"[(\[]\s*(?:feat\.?|ft\.?|with)\s+([^)\]]+)[)\]]", re.I)   # « Titre (feat. X) »


def _keys(text):
    """Noms (normalisés) cités dans un champ artiste ; un duo « A & B » compte aussi pour A et pour B."""
    keys = set()
    for name in artist_names(text):
        keys.add(norm(name))
        keys.update(norm(part) for part in name.split("&") if norm(part))
    return keys


def artist_tracks(lib, name):
    """Sons de la bibliothèque où l'artiste apparaît (champ Artiste, duo, ou « feat. » dans le titre)."""
    key = norm(name)
    out = []
    for t in lib.all_tracks():
        keys = _keys(t["artist"])
        for m in _FEAT.finditer(t["title"]):
            keys |= _keys(m.group(1))
        if key in keys:
            out.append(t)
    return out


def _label(text, name, wrap=False):
    lb = QLabel(text)
    lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb


class Banner(QWidget):
    """Bandeau aux couleurs de l'artiste, avec sa photo penchée à droite (elle arrive en glissant)."""

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(268)
        self._cols, self._mesh, self._pm, self._shadow = None, None, None, None
        self._k = 1.0
        self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=520)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._step)

    def _step(self, v):
        self._k = float(v)
        self.update()

    def set_look(self, cols, pm, animate):
        self._cols, self._pm, self._mesh = cols, pm, None
        if animate and motion() and self.isVisible():
            self._anim.stop()
            self._anim.start()
        self.update()

    def roomy(self):
        """Assez large pour la photo à côté du nom."""
        return self.width() >= 640

    def resizeEvent(self, e):
        self._mesh = None
        super().resizeEvent(e)

    def paintEvent(self, _e):
        if not self._cols:
            return
        from .karaoke import mesh_image
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 18, 18)
        p.setClipPath(path)
        if self._mesh is None:
            self._mesh = mesh_image(self._cols, self.width(), self.height(), 4.0)
        p.drawImage(QRectF(self.rect()), self._mesh)
        if self._pm is not None and self.roomy():
            if self._shadow is None:
                self._shadow = soft_shadow(PHOTO, 20, 30, 14, 160)
            sh, pad = self._shadow
            p.translate(self.width() - 40 - PHOTO / 2 + 70 * (1 - self._k), self.height() / 2)
            p.rotate(6 + 10 * (1 - self._k))
            p.setOpacity(self._k)
            r = QRectF(-PHOTO / 2, -PHOTO / 2, PHOTO, PHOTO)
            p.drawPixmap(QRectF(r.x() - pad, r.y() - pad, PHOTO + 2 * pad, PHOTO + 2 * pad + 14), sh, QRectF(sh.rect()))
            p.drawPixmap(r, self._pm, QRectF(self._pm.rect()))
        p.end()


class TopRow(Clickable):
    """Un de tes sons les plus écoutés : pochette, titre, barre et nombre d'écoutes."""

    def __init__(self, page, t, i, best):
        super().__init__("card")
        self.t, self.i, self.k = t, i, t.get("plays", 0) / max(1, best)
        self.page = page
        self.setFixedHeight(54)
        h = QHBoxLayout(self)
        h.setContentsMargins(8, 6, 12, 6)
        h.setSpacing(12)
        self.cov = CoverView(gfx.track_cover(t, 40, 6), 40, 6)
        h.addWidget(self.cov)
        h.addWidget(ElidedLabel(t["title"], "h3"), 3)
        self.bar = QWidget()
        self.bar.setMinimumWidth(50)
        self.bar.paintEvent = self._bar
        h.addWidget(self.bar, 2)
        n = t.get("plays", 0)
        lab = _label(f"{n} écoute{'s' * (n > 1)}", "small")
        lab.setMinimumWidth(76)
        lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        h.addWidget(lab)

    def glow_changed(self, k):
        self.cov.set_zoom(k)

    def _bar(self, _e):
        p = QPainter(self.bar)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        c = QColor(self.page.m.settings.colors["text"])
        c.setAlphaF(0.10)
        r = QRectF(0, self.bar.height() / 2 - 2, self.bar.width(), 4)
        p.setBrush(c)
        p.drawRoundedRect(r, 2, 2)
        p.setBrush(QColor(self.page.color))
        r.setWidth(max(4.0, r.width() * self.k))
        p.drawRoundedRect(r, 2, 2)
        p.end()


class ArtistPage(QScrollArea, OnlineAdder):
    def __init__(self, main):
        super().__init__()
        self.m = main
        self.name = ""
        self.rows, self.pending = {}, {}
        self._token = 0
        self._loaded_for = None      # artiste dont les titres populaires sont chargés
        self._pictures = {}          # artiste → photo Deezer (ronde)
        self._fans = {}              # artiste → nombre de fans Deezer
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 6, 28, 28)
        lay.setSpacing(14)
        self.setWidget(body)

        self.color = QColor(main.settings.colors["accent"])
        # bandeau : nom, écoutes, boutons ; la photo est dessinée à droite
        self.banner = Banner()
        info = QVBoxLayout(self.banner)
        info.setContentsMargins(30, 24, 30, 26)
        info.setSpacing(2)
        info.addStretch()
        self.kicker = ElidedLabel("", "stagekicker")
        info.addWidget(self.kicker)
        self.title = ElidedLabel("", "artistname")
        info.addWidget(self.title)
        self.meta = ElidedLabel("", "stageartist")
        info.addWidget(self.meta)
        info.addSpacing(16)
        bar = QHBoxLayout()
        bar.setSpacing(12)
        self.play_btn = QPushButton("  Écouter")
        self.play_btn.setObjectName("stageresume")
        self.play_btn.setIcon(gfx.icon("play", "#111111"))
        self.play_btn.setIconSize(QSize(15, 15))
        self.play_btn.clicked.connect(self._play_all)
        self.shuffle_btn = QPushButton()
        self.shuffle_btn.setObjectName("stageghost")
        self.shuffle_btn.setIcon(gfx.icon("shuffle", "#ffffff"))
        self.shuffle_btn.setIconSize(QSize(18, 18))
        self.shuffle_btn.setToolTip("Lecture aléatoire")
        self.shuffle_btn.clicked.connect(self._shuffle)
        self.follow_btn = QPushButton("Suivre")
        self.follow_btn.setObjectName("stageghost")
        self.follow_btn.setToolTip("Ses nouveaux sons passent en premier dans « Nouvelles sorties », et 4tafy te "
                                   "prévient quand il en sort un")
        self.follow_btn.clicked.connect(self._toggle_follow)
        for btn in (self.play_btn, self.shuffle_btn, self.follow_btn):
            btn.setFixedHeight(36)
            btn.setCursor(Qt.PointingHandCursor)
            bar.addWidget(btn)
        bar.addStretch()
        info.addLayout(bar)
        info.addStretch()
        self.info = info
        lay.addWidget(self.banner)

        # les plus écoutés | albums (l'un sous l'autre si la fenêtre est étroite)
        self.duo = QBoxLayout(QBoxLayout.LeftToRight)
        self.duo.setSpacing(28)
        self.best_box = QWidget()
        bl = QVBoxLayout(self.best_box)
        bl.setContentsMargins(0, 10, 0, 0)
        bl.setSpacing(4)
        bl.addWidget(_label("Tes plus écoutés", "h2"))
        self.best_list = QVBoxLayout()
        self.best_list.setSpacing(2)
        bl.addLayout(self.best_list)
        bl.addStretch()
        self.duo.addWidget(self.best_box, 1)
        self.albums_box = QWidget()
        al = QVBoxLayout(self.albums_box)
        al.setContentsMargins(0, 10, 0, 0)
        al.setSpacing(4)
        al.addWidget(_label("Albums", "h2"))
        holder = QWidget()
        self.albums_flow = FlowLayout(holder, spacing=6)
        al.addWidget(holder)
        al.addStretch()
        self.album_cards = {}
        self.duo.addWidget(self.albums_box, 1)
        lay.addLayout(self.duo)
        self.albums_box.hide()
        self.verticalScrollBar().valueChanged.connect(self._scrolled)

        # ses sons dans la bibliothèque
        lay.addWidget(_label("Dans ta bibliothèque", "h2"))
        self.table = TrackTable(main.lib, main.settings.colors)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)   # la page entière défile
        self.table.play_row.connect(lambda r: self.m.play_ids(self.table.visible_ids(),
                                                              self.table.visible_index_of_row(r)))
        self.table.like_toggled.connect(main.toggle_like)
        self.table.artist_clicked.connect(main.show_artist)
        self.table.menu_requested.connect(lambda ids, pos: main.track_menu(ids, pos))
        lay.addWidget(self.table)
        self.lib_empty = _label("", "sub", wrap=True)
        lay.addWidget(self.lib_empty)

        # titres populaires (Deezer)
        lay.addSpacing(12)
        top_head = QVBoxLayout()
        top_head.setSpacing(2)
        top_head.addWidget(_label("Titres populaires", "h2"))
        self.top_info = ElidedLabel("", "small")
        top_head.addWidget(self.top_info)
        lay.addLayout(top_head)
        self.top_list = QVBoxLayout()
        self.top_list.setSpacing(2)
        lay.addLayout(self.top_list)
        more = QHBoxLayout()
        self.more_btn = QPushButton("Afficher plus")
        self.more_btn.setObjectName("ghost")
        self.more_btn.setCursor(Qt.PointingHandCursor)
        self.more_btn.clicked.connect(self._show_all)
        more.addWidget(self.more_btn)
        more.addStretch()
        lay.addLayout(more)
        self.top_status = _label("", "sub", wrap=True)
        lay.addWidget(self.top_status)
        lay.addStretch(1)

        self.searcher = Searcher(self)
        self.searcher.results.connect(self._on_results)
        self.searcher.thumb.connect(self._on_thumb)
        main.worker.item_done.connect(self._on_item_done)

    # ------------------------------------------------------------------ ouverture
    def open(self, name):
        new = name != self.name
        self.name = name
        self.refresh()
        self.verticalScrollBar().setValue(0)
        self._look(animate=True)
        if new:
            self._scrolled(0)
        if self._loaded_for != norm(name):
            self._load_online()

    def _toggle_follow(self):
        from . import follow
        on = follow.toggle(self.m.settings, self.name)
        self._sync_follow()
        self.m.toast(f"Tu suis {self.name}" if on else f"Tu ne suis plus {self.name}")

    def _sync_follow(self):
        from . import follow
        self.follow_btn.setText("Suivi" if follow.is_followed(self.m.settings, self.name) else "Suivre")

    def refresh(self):
        """Partie bibliothèque (rappelée quand la bibliothèque change : un son ajouté apparaît tout de suite)."""
        m = self.m
        tracks = self._tracks = artist_tracks(m.lib, self.name)
        n = len(tracks)
        self.title.set_full(self.name)
        self._sync_follow()
        self._set_meta()
        self._look()
        best = sorted((t for t in tracks if t.get("plays")), key=lambda t: -t["plays"])[:5]
        clear_layout(self.best_list)
        for i, t in enumerate(best):
            row = TopRow(self, t, i, best[0]["plays"])
            row.clicked.connect(lambda i=i, ids=[x["id"] for x in best]: m.play_ids(ids, i))
            row.right_clicked.connect(lambda pos, tid=t["id"]: m.track_menu([tid], pos))
            self.best_list.addWidget(row)
        self.best_box.setVisible(len(best) > 1)
        self.table.colors = m.settings.colors
        self.table.set_tracks(tracks)
        self.table.playing_id = m.player.current_id
        header = self.table.horizontalHeader().sizeHint().height()
        self.table.setFixedHeight(header + n * self.table.verticalHeader().defaultSectionSize() + 6)
        self.table.setVisible(bool(tracks))
        self.lib_empty.setText("" if tracks else "Aucun son de cet artiste dans ta bibliothèque pour l'instant : "
                                                  "ajoute-en depuis ses titres populaires ci-dessous.")
        self.lib_empty.setVisible(not tracks)
        self.play_btn.setVisible(bool(tracks))
        self.shuffle_btn.setVisible(bool(tracks))
        self._refresh_rows()

    def _set_meta(self):
        tracks = self._tracks
        n, plays = len(tracks), sum(t.get("plays", 0) for t in tracks)
        fans = self._fans.get(norm(self.name))
        top = tr("Artiste") + (" · " + tr(f"{plays} écoute{'s' * (plays > 1)}") if plays else "")
        self.kicker.set_full(top.upper())
        parts = [f"{n} titre{'s' * (n > 1)} • {fmt_total(sum(t['duration'] for t in tracks))}"] if n else []
        if fans:
            parts.append(f"{fans:,} fans sur Deezer".replace(",", " "))
        self.meta.set_full(" • ".join(tr(x) for x in parts))

    def _look(self, animate=False):
        """Couleurs du bandeau et photo : celle de Deezer, sinon la pochette de son titre le plus écouté."""
        from .karaoke import cover_color, palette_from_cover
        tracks, accent = self._tracks, self.m.settings.colors["accent"]
        dpr = self.devicePixelRatioF()
        size, key = int(PHOTO * dpr), norm(self.name)
        pic = self._pictures.get(key)
        t = max(tracks, key=lambda t: t.get("plays", 0)) if tracks else {"id": "artiste:" + key, "title": self.name}
        pm = pic or (gfx.track_cover(t, size, int(20 * dpr)) if tracks else gfx.cover("", size, int(20 * dpr), self.name))
        from .nowplaying import pixmap_tint
        self.color = pixmap_tint(pm, self.m.settings.colors) or cover_color(t if tracks else None, accent)
        flat = QPixmap(pm)
        cols = palette_from_cover({"id": f"artiste:{key}:{bool(pic)}"}, self.color, flat)
        now = (key, bool(pic), t.get("id"))
        if animate or now != getattr(self, "_shown", None):
            self._shown = now
            self.banner.set_look(cols, pm, True)

    def _scrolled(self, v):
        """Le nom quitte l'écran avec le bandeau : il se range dans la barre du haut."""
        if self.m.view[0] != "artist":
            return
        want = self.name if v > self.banner.y() + self.title.y() + self.title.height() else ""
        lab = self.m.toolbar_title
        if lab.text() != want:
            lab.setText(want)
            QTimer.singleShot(0, self.m._place_topsearch)      # une fois la largeur du titre recalculée
            if want:
                from .anim import fade_in
                fade_in(lab, 200)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        w = self.viewport().width() - 56
        self.duo.setDirection(QBoxLayout.LeftToRight if w >= 900 else QBoxLayout.TopToBottom)
        self.duo.setSpacing(28 if w >= 900 else 6)
        roomy = w >= 640                           # la photo a sa place réservée : le nom ne passe jamais dessous
        self.info.setContentsMargins(30, 24, PHOTO + 90 if roomy else 30, 26)
        name = "artistname" if roomy else "artistnamesmall"
        if self.title.objectName() != name:
            self.title.setObjectName(name)
            self.title.style().unpolish(self.title)
            self.title.style().polish(self.title)

    # ------------------------------------------------------------------ titres populaires
    def _clear_rows(self):
        clear_layout(self.top_list)
        self.rows = {}
        clear_layout(self.albums_flow)
        self.album_cards = {}
        self.albums_box.hide()

    def _load_online(self):
        self._clear_rows()
        self._loaded_for = norm(self.name)
        self.more_btn.hide()
        self.top_status.setText("")
        self.top_info.set_full("Recherche sur Deezer…")
        self._token = self.searcher.artist(self.name)

    def _on_results(self, token, res, _source, error):
        if token != self._token:
            return
        self._clear_rows()
        self.top_info.set_full("")
        if error:
            self._loaded_for = None   # on réessaiera à la prochaine ouverture
            self.top_status.setText(f"Impossible de charger les titres populaires : {error}")
            return
        artist = res["artist"]
        if not artist or not res["items"]:
            self.top_status.setText(f"« {self.name} » n'a pas été trouvé sur Deezer : seuls tes sons sont affichés.")
            return
        self._fans[norm(self.name)] = artist["fans"]
        self._set_meta()
        for al in res.get("albums", ()):
            c = Card(gfx.cover("", 118, 10, al["title"]), al["title"], al["year"], 118)
            c.clicked.connect(lambda al=al: self._open_album(al))
            self.album_cards[al["key"]] = c
            self.albums_flow.addWidget(c)
        self.albums_box.setVisible(bool(self.album_cards))
        self.top_info.set_full("Les plus écoutés sur Deezer • « Ajouter » télécharge le son dans ta bibliothèque")
        for i, it in enumerate(res["items"]):
            if it["key"] in self.rows:
                continue
            row = OnlineRow(self, it)
            self.rows[it["key"]] = row
            self.top_list.addWidget(row)      # rangée d'abord (sinon : fenêtre à part un instant)
            row.setVisible(i < TOP_SHOWN)
        self.more_btn.setVisible(len(self.rows) > TOP_SHOWN)
        self._refresh_rows()

    def _open_album(self, al):
        self.m.show_home()
        self.m.home.open_online_playlist(al)

    def _show_all(self):
        for row in self.rows.values():
            row.show()
        self.more_btn.hide()

    def _on_thumb(self, token, key, data):
        if token != self._token:
            return
        if key == "artist:picture":
            dpr = self.devicePixelRatioF()
            pm = gfx.square_from_bytes(data, int(PHOTO * dpr), int(20 * dpr))
            if pm:
                self._pictures[norm(self.name)] = pm
                self._look()
            return
        if key in self.album_cards:
            pm = gfx.square_from_bytes(data, 118, 10)
            if pm:
                self.album_cards[key].cover.setPixmap(pm)
            return
        row = self.rows.get(key)
        pm = gfx.square_from_bytes(data, 46, 6) if row else None
        if pm:
            row.set_cover(pm)

    # ------------------------------------------------------------------ lecture
    def _play_all(self):
        ids = self.table.visible_ids()
        if ids:
            self.m.play_ids(ids, 0)

    def _shuffle(self):
        ids = self.table.visible_ids()
        if ids:
            self.m.player.play_shuffled(ids)
            self.m.sync_player_buttons()
