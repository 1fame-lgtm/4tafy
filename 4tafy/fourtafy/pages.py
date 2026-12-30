"""Pages principales : Accueil, Liste de titres (bibliothèque / likés / playlist / recherche),
Import et File d'attente."""
import datetime
import time

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QProgressBar,
                               QPushButton, QScrollArea, QSizePolicy, QTextEdit, QToolButton, QVBoxLayout, QWidget)

from . import graphics as gfx
from .online_search import album_tracks, Searcher, playlist_tracks, search_all, track_key
from .widgets import ArtistLabel, Card, Clickable, ElidedLabel as _Elided, EvenFlow, FlowLayout, Tile, TrackTable, \
    clear_layout, fmt_time, fmt_total


def _label(text, name=None, wrap=False):
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb


# =========================================================================== Accueil : recherche en ligne
class OnlineRow(Clickable):
    """Un son trouvé en ligne : pochette, titre / artiste, album, durée, bouton Ajouter (ou Lire s'il est déjà là)."""
    NEW, PENDING, OWNED = range(3)

    def __init__(self, page, item):
        super().__init__("card")
        self.page, self.item = page, item
        self.tid = None
        self.state = self.NEW
        self.setFixedHeight(60)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 10, 6)
        lay.setSpacing(12)
        self.cover = QLabel()
        self.cover.setFixedSize(46, 46)
        self.cover.setPixmap(gfx.cover("", 46, 6, item["title"] + item["artist"]))
        lay.addWidget(self.cover)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addStretch()
        col.addWidget(_Elided(item["title"], "h3"))
        artist = ArtistLabel("", "small")
        artist.set_artist(item["artist"] or "Artiste inconnu", bool(item["artist"]))
        artist.artist_clicked.connect(page.m.show_artist)
        col.addWidget(artist)
        col.addStretch()
        lay.addLayout(col, 3)
        album = _Elided(item.get("note") or item.get("album", ""), "sub")
        lay.addWidget(album, 2)
        dur = _label(fmt_time(item["duration"]) if item.get("duration") else "", "small")
        dur.setFixedWidth(46)
        dur.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addWidget(dur)
        self.btn = QPushButton()
        self.btn.setObjectName("rowbtn")
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setIconSize(QSize(14, 14))
        self.btn.clicked.connect(self._main_action)
        lay.addWidget(self.btn)
        self.more = QToolButton()
        self.more.setObjectName("rowmore")
        self.more.setToolTip("Ajouter ailleurs…")
        self.more.setCursor(Qt.PointingHandCursor)
        self.more.setPopupMode(QToolButton.InstantPopup)
        self.more.setIconSize(QSize(16, 16))
        self.more.setFixedSize(28, 28)
        keep = self.more.sizePolicy()
        keep.setRetainSizeWhenHidden(True)  # caché ou pas, les colonnes restent alignées
        self.more.setSizePolicy(keep)
        self.menu = page.m._new_menu()
        self.menu.aboutToShow.connect(lambda: self.page.fill_add_menu(self.menu, self.item))
        self.more.setMenu(self.menu)
        lay.addWidget(self.more)
        self.clicked.connect(self._row_click)
        self.right_clicked.connect(self._context)
        self.apply_theme()

    def apply_theme(self):
        c = self.page.m.settings.colors
        self.more.setIcon(gfx.icon("dots", c["subtext"]))
        self.btn.setIcon(gfx.icon("play" if self.state == self.OWNED else "plus", c["text"]))
        # largeur mesurée par le bouton lui-même (police ET marges du thème : les thèmes « pilule » coupaient
        # « Ajouter »), la même pour tous les états pour que les colonnes restent alignées
        self.btn.ensurePolished()
        current = self.btn.text()
        self.btn.setMinimumWidth(0)
        self.btn.setMaximumWidth(16777215)
        widest = 0
        for text in (" Ajouter", "Ajout…", " Lire"):
            self.btn.setText(text)
            widest = max(widest, self.btn.sizeHint().width())
        self.btn.setText(current)
        self.btn.setFixedWidth(widest + 8)

    def set_cover(self, pm):
        self.cover.setPixmap(pm)

    def set_state(self, state, tid=None):
        self.state, self.tid = state, tid
        self.btn.setEnabled(state != self.PENDING)
        self.btn.setText({self.NEW: " Ajouter", self.PENDING: "Ajout…", self.OWNED: " Lire"}[state])
        self.btn.setToolTip({self.NEW: "Télécharger ce son dans ta bibliothèque 4tafy",
                             self.PENDING: "4tafy cherche et télécharge ce son…",
                             self.OWNED: "Déjà dans ta bibliothèque : lire"}[state])
        self.more.setVisible(state == self.NEW)
        self.setCursor(Qt.ArrowCursor if state == self.PENDING else Qt.PointingHandCursor)
        self.setToolTip({self.NEW: "Clic : ajouter et écouter", self.PENDING: "", self.OWNED: "Clic : écouter"}[state])
        self.apply_theme()

    def _row_click(self):
        """Un clic sur la ligne : déjà là → lecture ; sinon ajout, puis lecture dès qu'il est téléchargé."""
        if self.state == self.OWNED:
            self.page.play_owned(self.tid)
        elif self.state == self.NEW:
            self.page.add_online(self.item, "none", play=True)

    def _main_action(self):
        if self.state == self.OWNED:
            self.page.play_owned(self.tid)
        elif self.state == self.NEW:
            self.page.add_online(self.item, "none")

    def _context(self, pos):
        if self.state == self.OWNED:
            self.page.m.track_menu([self.tid], pos)
        elif self.state == self.NEW:
            menu = self.page.m._new_menu()
            menu.addAction("Ajouter à la bibliothèque", lambda: self.page.add_online(self.item, "none"))
            self.page.fill_add_menu(menu, self.item)
            menu.exec(pos)


class PlaylistCard(Clickable):
    """Playlist trouvée en ligne (Deezer) : pochette, nom, nombre de titres. Clic = voir ses sons."""
    SIZE = 132

    def __init__(self, page, pl):
        super().__init__("card")
        self.pl = pl
        self.setFixedWidth(self.SIZE + 20)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 12)
        lay.setSpacing(2)
        self.cover = QLabel()
        self.cover.setFixedSize(self.SIZE, self.SIZE)
        self.cover.setPixmap(gfx.cover("", self.SIZE, 8, pl["title"]))
        lay.addWidget(self.cover)
        lay.addSpacing(6)
        lay.addWidget(_Elided(pl["title"], "h3"))
        n = pl["count"]
        lay.addWidget(_Elided(f"{n} titre{'s' * (n > 1)} • {pl['creator']}" if pl["creator"] else
                              f"{n} titre{'s' * (n > 1)}", "small"))
        self.setToolTip(pl["title"])
        self.clicked.connect(lambda: page.open_online_playlist(pl))
        self.right_clicked.connect(self._menu)
        self.page = page

    def set_cover(self, pm):
        self.cover.setPixmap(pm)

    def _menu(self, pos):
        menu = self.page.m._new_menu()
        menu.addAction("Voir les sons", lambda: self.page.open_online_playlist(self.pl))
        menu.addAction("Importer la playlist", lambda: self.page.import_online_playlist(self.pl))
        menu.exec(pos)


# =========================================================================== ajout de sons trouvés en ligne
class OnlineAdder:
    """Partagé par l'accueil (recherche) et la page Artiste (titres populaires) : état des lignes OnlineRow
    (Ajouter / Ajout… / Lire) et ajout dans la bibliothèque, les likés ou une playlist.
    La page doit avoir self.m, self.rows (clé → OnlineRow) et self.pending (clé → destination)."""

    def _owned_index(self):
        """Sons déjà dans la bibliothèque : par identifiant de source et par (titre, artiste)."""
        by_src, by_key = {}, {}
        for t in self.m.lib.all_tracks():
            if t.get("source_id"):
                by_src[t["source_id"]] = t["id"]
            by_key.setdefault(track_key(t["title"], t["artist"]), t["id"])
            q = t.get("query") or {}
            if q.get("title"):
                by_key.setdefault(track_key(q["title"], q.get("artist", "")), t["id"])
        return by_src, by_key

    def _refresh_rows(self):
        if not self.rows:
            return
        by_src, by_key = self._owned_index()
        for key, row in self.rows.items():
            it = row.item
            tid = by_src.get(key) or by_key.get(track_key(it["title"], it["artist"]))
            if key in self.pending:
                row.set_state(OnlineRow.PENDING)
            elif tid:
                row.set_state(OnlineRow.OWNED, tid)
            else:
                row.set_state(OnlineRow.NEW)

    def fill_add_menu(self, menu, item):
        menu.clear()
        menu.addAction("Ajouter à la bibliothèque", lambda: self.add_online(item, "none"))
        menu.addAction("Ajouter aux titres likés", lambda: self.add_online(item, "liked"))
        if self.m.lib.playlists:
            menu.addSeparator()
        for pl in self.m.lib.playlists:
            menu.addAction(f"Ajouter à « {pl['name']} »", lambda pid=pl["id"]: self.add_online(item, pid))

    def add_online(self, item, target, play=False):
        if item["key"] in self.pending:
            return
        if play:   # clic sur la ligne : on l'écoute dès qu'il est arrivé
            if not hasattr(self, "_play_after"):
                self._play_after = set()
            self._play_after.add(item["key"])
            self.m.toast(f"{item['title']} : téléchargement, il se lance dès qu'il est prêt")
        self.pending[item["key"]] = target
        row = self.rows.get(item["key"])
        if row:
            row.set_state(OnlineRow.PENDING)
        self.m.worker.add_search(item, target)

    def _on_item_done(self, key, track):
        mine = key in self.pending   # ajouté depuis CETTE page (l'autre page reçoit aussi le signal)
        target = self.pending.pop(key, None)
        if track and mine:
            pl = self.m.lib.get_playlist(target) if target not in (None, "none", "liked") else None
            where = f"« {pl['name']} »" if pl else ("tes titres likés" if target == "liked" else "ta bibliothèque")
            self.m.toast(f"{track['title']} : ajouté à {where}")
        if track and mine and key in getattr(self, "_play_after", ()):
            self._play_after.discard(key)
            self.play_owned(track["id"])
        row = self.rows.get(key)
        if row:
            if track:
                row.set_state(OnlineRow.OWNED, track["id"])
            elif mine:
                self._refresh_rows()

    def play_owned(self, tid):
        if tid and self.m.lib.get(tid):
            self.m.play_ids([tid], 0)


# =========================================================================== Accueil : nouvelles sorties
class ReleasesSection(QWidget, OnlineAdder):
    """« Nouvelles sorties de tes artistes » : sons sortis ces dernières semaines par tes artistes (releases.py).
    Cachée tant qu'il n'y a rien à montrer (pas d'internet, aucune sortie récente)."""
    SHOWN = 6

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.rows, self.pending = {}, {}
        self._token = 0
        self._artists = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(2)
        lay.addWidget(_label("Nouvelles sorties de tes artistes", "h2"))
        lay.addWidget(_Elided("Sortis ces deux derniers mois chez les artistes que tu suis et ceux que tu écoutes le "
                              "plus, d'après Deezer • « Ajouter » le télécharge dans ta bibliothèque", "small"))
        lay.addSpacing(8)
        self.list = QVBoxLayout()
        self.list.setSpacing(2)
        lay.addLayout(self.list)
        more = QHBoxLayout()
        more.setContentsMargins(0, 6, 0, 0)
        self.more_btn = QPushButton("Afficher plus")
        self.more_btn.setObjectName("ghost")
        self.more_btn.setCursor(Qt.PointingHandCursor)
        self.more_btn.clicked.connect(self._show_all)
        more.addWidget(self.more_btn)
        more.addStretch()
        lay.addLayout(more)
        self.hide()
        self.searcher = Searcher(self)
        self.searcher.results.connect(self._on_results)
        self.searcher.thumb.connect(self._on_thumb)
        main.worker.item_done.connect(self._on_item_done)

    def refresh(self):
        """À chaque affichage de l'accueil : ne redemande à Deezer que si tes artistes principaux ont changé."""
        from . import releases
        names = releases.artists(self.m.lib, self.m.settings)
        key = sorted(names)
        if not names:
            self._artists = None
            self.hide()
            return
        if key == self._artists:
            self._refresh_rows()
            return
        self._artists = key

        def job():
            items = releases.load(names)
            for it in items:
                it["note"] = f"{it['album']} • {releases.when(it['released'])}"
            return {"items": items, "thumbs": [(it["key"], it["thumb"]) for it in items if it["thumb"]]}, "Deezer"
        self._token = self.searcher.run(job)

    def _on_results(self, token, res, _source, error):
        if token != self._token:
            return
        clear_layout(self.list)
        self.rows = {}
        if error or not res["items"]:
            self._artists = None if error else self._artists   # pas d'internet : on réessaiera
            self.hide()
            return
        self.m.announce_releases(res["items"])     # nouveau son d'un artiste suivi → notification
        for i, it in enumerate(res["items"]):
            row = OnlineRow(self, it)
            self.rows[it["key"]] = row
            self.list.addWidget(row)          # rangée D'ABORD : sinon elle s'affiche un instant comme une fenêtre
            row.setVisible(i < self.SHOWN)    # à part (et ferme le panneau ouvert : égaliseur, scène…)
        self.more_btn.setVisible(len(self.rows) > self.SHOWN)
        self._refresh_rows()
        self.show()

    def _on_thumb(self, token, key, data):
        row = self.rows.get(key) if token == self._token else None
        pm = gfx.square_from_bytes(data, 46, 6) if row else None
        if pm:
            row.set_cover(pm)

    def _show_all(self):
        for row in self.rows.values():
            row.show()
        self.more_btn.hide()


# =========================================================================== Accueil
class HomePage(QScrollArea, OnlineAdder):
    def __init__(self, main):
        super().__init__()
        self.m = main
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.body = QWidget()
        outer = QVBoxLayout(self.body)
        outer.setContentsMargins(28, 6, 28, 28)
        outer.setSpacing(14)
        self.setWidget(self.body)

        # barre de recherche en ligne : trouver un son qu'on n'a pas encore et l'ajouter à 4tafy
        self.online = QLineEdit()
        self.online.setObjectName("homesearch")
        self.online.setPlaceholderText("Rechercher un son ou une playlist…")
        self.online.setToolTip("Titre, artiste, playlist… : trouve des sons et des playlists que tu n'as pas encore "
                               "et ajoute-les à 4tafy.\nTu peux aussi coller un lien (YouTube, Spotify, Deezer…) "
                               "puis appuyer sur Entrée.")
        self.online.setClearButtonEnabled(True)
        self.online.setMaximumWidth(620)
        self._search_icon = self.online.addAction(gfx.icon("search", "#888888"), QLineEdit.LeadingPosition)
        self.online.textChanged.connect(self._on_text)
        self.online.returnPressed.connect(self._on_enter)
        outer.addWidget(self.online)
        from .stage_view import NowStage
        self.stage = NowStage(main)          # refonte : le son en cours en grand, en haut de l'Accueil
        outer.addWidget(self.stage)

        self.results = QWidget()
        rl = QVBoxLayout(self.results)
        rl.setContentsMargins(0, 4, 0, 0)
        rl.setSpacing(2)
        head = QVBoxLayout()
        head.setSpacing(2)
        self.res_title = _Elided("", "h2")
        self.res_info = _Elided("", "small")
        head.addWidget(self.res_title)
        head.addWidget(self.res_info)
        rl.addLayout(head)
        rl.addSpacing(8)
        # playlist ouverte : retour aux résultats + import de toute la playlist
        self.pl_bar = QWidget()
        pb = QHBoxLayout(self.pl_bar)
        pb.setContentsMargins(0, 0, 0, 8)
        pb.setSpacing(10)
        self.pl_back = QPushButton("‹ Résultats")
        self.pl_back.setObjectName("ghost")
        self.pl_back.setCursor(Qt.PointingHandCursor)
        self.pl_back.clicked.connect(self._back_from_online)
        self.pl_import = QPushButton("  Importer la playlist")
        self.pl_import.setObjectName("accent")
        self.pl_import.setCursor(Qt.PointingHandCursor)
        self.pl_import.clicked.connect(lambda: self.import_online_playlist(self._pl))
        pb.addWidget(self.pl_back)
        pb.addWidget(self.pl_import)
        pb.addStretch()
        self.pl_bar.hide()
        rl.addWidget(self.pl_bar)
        # playlists trouvées (au-dessus des sons)
        self.pl_section = QWidget()
        ps = QVBoxLayout(self.pl_section)
        ps.setContentsMargins(0, 0, 0, 12)
        ps.setSpacing(6)
        ps.addWidget(_label("Playlists", "h3"))
        holder = QWidget()
        self.pl_flow = FlowLayout(holder, spacing=10)
        ps.addWidget(holder)
        ps.addWidget(_label("Sons", "h3"))
        self.pl_section.hide()
        rl.addWidget(self.pl_section)
        self.pl_cards = {}
        self._pl = None          # playlist en ligne ouverte (sinon : résultats de recherche)
        self.res_list = QVBoxLayout()
        self.res_list.setSpacing(2)
        rl.addLayout(self.res_list)
        self.res_status = _label("", "sub", wrap=True)
        self.res_status.setContentsMargins(8, 10, 0, 0)
        rl.addWidget(self.res_status)
        self.results.hide()
        outer.addWidget(self.results)

        self.content = QWidget()
        self.lay = QVBoxLayout(self.content)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(14)
        outer.addWidget(self.content)
        outer.addStretch(1)

        self.rows = {}          # clé du résultat → OnlineRow
        self.pending = {}       # clé → destination, sons en cours d'ajout
        self.releases = ReleasesSection(main)   # gardée d'un affichage à l'autre (pas reconstruite)
        self._query = ""
        self._token = 0
        self._debounce = QTimer(self, singleShot=True, interval=450, timeout=self._run_search)
        self.searcher = Searcher(self)
        self.searcher.results.connect(self._on_results)
        self.searcher.thumb.connect(self._on_thumb)
        main.worker.item_done.connect(self._on_item_done)

    # ------------------------------------------------------------------ recherche en ligne
    def _on_text(self, text):
        if text.strip():
            self._debounce.start()
            return
        self._debounce.stop()
        self.searcher.cancel()
        self._query = ""
        self.results.hide()
        self.content.show()

    def _on_enter(self):
        q = self.online.text().strip()
        if q.startswith(("http://", "https://", "spotify:")):
            self.m.worker.add_urls([q], "auto")
            self.m.toast("Lien ajouté à la file d'import")
            self.online.clear()
            return
        self._debounce.stop()
        self._run_search(force=True)

    def _run_search(self, force=False):
        q = self.online.text().strip()
        if len(q) < 2 or (q == self._query and not force):
            return
        self._query = q
        self._pl = None
        self.pl_bar.hide()
        self.content.hide()
        self.results.show()
        self.verticalScrollBar().setValue(0)
        self.res_title.set_full(f"Résultats pour « {q} »")
        if q.startswith(("http://", "https://", "spotify:")):
            self._clear_rows()
            self.res_info.set_full("")
            self.res_status.setText("Appuie sur Entrée pour importer ce lien.")
            return
        self.res_info.set_full("Recherche en ligne…")
        self.res_status.setText("")
        self._token = self.searcher.run(lambda: search_all(q))

    def _clear_rows(self):
        clear_layout(self.res_list)
        self.rows = {}
        clear_layout(self.pl_flow)
        self.pl_cards = {}
        self.pl_section.hide()

    # ------------------------------------------------------------------ playlists trouvées en ligne
    PLAYLIST_ROWS = 100   # sons affichés pour une playlist ouverte (l'import prend tout)

    def _back_from_online(self):
        """Retour aux résultats, ou à la page de l'artiste pour un album."""
        artist = (self._pl or {}).get("artist")
        if artist:
            self._pl = None
            self._on_text("")
            self.m.show_artist(artist)
        else:
            self._run_search(force=True)

    def open_online_playlist(self, pl):
        """Une playlist en ligne, ou un album (« artist » : l'artiste dont on vient)."""
        album = pl.get("artist")
        self._pl = pl
        self._clear_rows()
        self.content.hide()
        self.results.show()
        self.pl_bar.show()
        self.pl_back.setText(f"‹ {album}" if album else "‹ Résultats")
        self.pl_import.setEnabled(True)
        self.pl_import.setText("  Importer l'album" if album else "  Importer la playlist")
        self.pl_import.setIcon(gfx.icon("download", "#ffffff"))
        n = pl["count"]
        self.verticalScrollBar().setValue(0)
        self.res_title.set_full(f"Album « {pl['title']} »" if album else f"Playlist « {pl['title']} »")
        self.res_info.set_full(pl["creator"] if not n else f"{n} titre{'s' * (n > 1)} • {pl['creator']}" if pl["creator"] else
                               f"{n} titre{'s' * (n > 1)}")
        self.res_status.setText("Chargement des sons de l'album…" if album else "Chargement des sons de la playlist…")
        self.verticalScrollBar().setValue(0)

        def job():
            items = album_tracks(pl) if album else playlist_tracks(pl["id"])[: self.PLAYLIST_ROWS]
            return {"items": items, "playlists": [],
                    "thumbs": [(it["key"], it["thumb"]) for it in items if it["thumb"]]}, "Deezer"
        self._token = self.searcher.run(job)

    def import_online_playlist(self, pl):
        """Toute la playlist → une nouvelle playlist 4tafy (même nom, même pochette), sons retrouvés sur YouTube."""
        self.m.worker.add_urls([pl["link"]], "auto")
        self.m.toast(f"Import de « {pl['title']} » lancé : {pl['count']} sons dans une nouvelle playlist" if pl["count"]
                     else f"Import de « {pl['title']} » lancé")
        if self._pl is pl:
            self.pl_import.setEnabled(False)
            self.pl_import.setText("  Import lancé")

    def _on_results(self, token, res, source, error):
        if token != self._token:
            return
        self._clear_rows()
        if error:
            self.res_info.set_full("")
            self.res_status.setText(f"Recherche impossible : {error}")
            return
        items, playlists = res["items"], res["playlists"]
        if not items and not playlists:
            self.res_info.set_full("")
            self.res_status.setText("Aucun son trouvé. Essaie avec le titre et l'artiste.")
            return
        if self._pl is None:
            n = len(items)
            self.res_info.set_full(f"{n} son{'s' * (n > 1)} trouvé{'s' * (n > 1)} via {source} • « Ajouter » le "
                                   "télécharge dans ta bibliothèque")
        self.res_status.setText("")
        for pl in playlists:
            card = PlaylistCard(self, pl)
            self.pl_cards[pl["key"]] = card
            self.pl_flow.addWidget(card)
        self.pl_section.setVisible(bool(playlists))
        for it in items:
            if it["key"] in self.rows:
                continue
            row = OnlineRow(self, it)
            self.rows[it["key"]] = row
            self.res_list.addWidget(row)
        self._refresh_rows()

    def _on_thumb(self, token, key, data):
        if token != self._token:
            return
        card = self.pl_cards.get(key)
        if card:
            pm = gfx.square_from_bytes(data, PlaylistCard.SIZE, 8)
            if pm:
                card.set_cover(pm)
            return
        row = self.rows.get(key)
        pm = gfx.square_from_bytes(data, 46, 6) if row else None
        if pm:
            row.set_cover(pm)

    # ------------------------------------------------------------------ contenu de l'accueil
    def _flow(self, widgets):
        holder = QWidget()
        fl = FlowLayout(holder, spacing=14)
        for w in widgets:
            fl.addWidget(w)
        return holder

    def _hide_iphone_banner(self):
        self.m.settings.data["iphone_banner_hidden"] = True
        self.m.settings.save()
        self.m.toast("Bannière masquée. Le tuto reste dans Paramètres → Mises à jour de 4tafy.")
        self.rebuild()

    def _mix_card(self, mix, size=150):
        from . import mixes
        m = self.m
        c = Card(m.mix_cover(mix, size, 10), mix["name"], mixes.subtitle(mix), play_icon=m.card_play_icon())
        c.setToolTip(mixes.description(mix))
        c.clicked.connect(lambda k=mix["key"]: m.show_mix(k))
        c.play_clicked.connect(lambda k=mix["key"]: m.play_mix(k))
        c.right_clicked.connect(lambda pos, k=mix["key"]: m.mix_menu(k, pos))
        return c

    def _add_mixes(self):
        """Daily Mix (renouvelés chaque jour) + « Faits pour toi » (En boucle, Souvenirs, Jamais écoutés)."""
        from . import mixes
        data = mixes.get(self.m.lib)
        daily = [x for x in data["daily"] if x["ids"]]
        special = [x for x in data["special"] if x["ids"]]
        if daily:
            self.lay.addSpacing(6)
            self.lay.addWidget(_label("Tes Daily Mix", "h2"))
            self.lay.addWidget(_label("Renouvelés chaque jour, à partir de ce que tu écoutes.", "sub"))
            self.lay.addWidget(self._flow([self._mix_card(x) for x in daily]))
        if special:
            self.lay.addSpacing(6)
            self.lay.addWidget(_label("Faits pour toi", "h2"))
            self.lay.addWidget(self._flow([self._mix_card(x) for x in special]))

    def rebuild(self):
        self._search_icon.setIcon(gfx.icon("search", self.m.settings.colors["subtext"]))
        self._refresh_rows()
        self.lay.removeWidget(self.releases)   # la section des sorties survit à la reconstruction
        clear_layout(self.lay)
        lib, m = self.m.lib, self.m
        from .player import day_slot
        slot = day_slot()
        greet = {"matin": "Bonjour", "aprem": "Bon après-midi", "soir": "Bonsoir", "nuit": "Bonne nuit"}[slot]
        from . import i18n, profiles
        who = profiles.current()["name"]           # « Moi » : le nom d'un profil jamais renommé
        self.lay.addWidget(_label(greet if who == "Moi" else f"{i18n.tr(greet)} {who}", "h1"))
        if not m.settings.data.get("iphone_banner_hidden"):    # petite bannière : installer 4tafy sur iPhone
            from .iphone_guide import IphoneBanner, IphoneGuideDialog
            ban = IphoneBanner(m.settings.colors)
            ban.clicked.connect(lambda: IphoneGuideDialog(m).exec())
            ban.closed.connect(self._hide_iphone_banner)
            self.lay.addWidget(ban)

        tracks = lib.all_tracks()
        if not tracks:
            box = QWidget()
            bl = QVBoxLayout(box)
            bl.setContentsMargins(0, 30, 0, 0)
            bl.setSpacing(10)
            bl.addWidget(_label("Ta bibliothèque est vide", "h2"))
            bl.addWidget(_label("Importe des sons depuis YouTube, Spotify, TikTok, SoundCloud ou tes fichiers MP3 "
                                "(tu peux aussi glisser-déposer des fichiers ou des liens sur la fenêtre).",
                                "sub", wrap=True))
            btn = QPushButton("  Importer de la musique")
            btn.setObjectName("accent")
            btn.setIcon(gfx.icon("download", "#ffffff"))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(m.show_import)
            row = QHBoxLayout()
            row.addWidget(btn)
            row.addStretch()
            bl.addLayout(row)
            self.lay.addWidget(box)
            self.lay.addWidget(self.releases)
            self.releases.refresh()
            self.lay.addStretch()
            return

        # raccourcis
        tiles = []
        liked = lib.liked_tracks()
        t = Tile(gfx.cover("", 64, 6, kind="liked"), f"Titres likés ({len(liked)})")
        t.clicked.connect(m.show_liked)
        tiles.append(t)
        t = Tile(gfx.track_cover(tracks[0], 64, 6), "Toute la bibliothèque")
        t.clicked.connect(m.show_library)
        tiles.append(t)
        from .wrapped import tile_pixmap
        t = Tile(tile_pixmap(m.settings.colors["accent"]), f"Ton bilan {datetime.date.today().year}")
        t.setToolTip("4tafy Wrapped : ton année en musique, en une image à partager")
        t.clicked.connect(m.show_wrapped)
        tiles.append(t)
        from .blindtest import tile_pixmap as tile
        t = Tile(tile("quiz", "#6366f1", "#312e81"), "Blind test")
        t.setToolTip("Reconnais tes sons, seul ou à plusieurs")
        t.clicked.connect(m.show_blindtest)
        tiles.append(t)
        t = Tile(tile("trophy", "#f59e0b", "#7c2d12"), "Succès et niveau")
        t.clicked.connect(m.show_success)
        tiles.append(t)
        for pl in lib.playlists[:6]:
            t = Tile(m.playlist_cover(pl, 64, 6), pl["name"])
            t.clicked.connect(lambda pid=pl["id"]: m.open_playlist(pid))
            tiles.append(t)
        holder = QWidget()
        fl = EvenFlow(holder, spacing=12)
        for t in tiles:
            fl.addWidget(t)
        self.lay.addWidget(holder)
        self._add_mixes()

        # selon le moment de la journée : ce que tu écoutes d'habitude à cette heure-ci
        moment = sorted([t for t in tracks if t.get("slots", {}).get(slot, 0) >= 2],
                        key=lambda t: t["slots"][slot], reverse=True)[:8]
        if len(moment) >= 3:
            self.lay.addSpacing(6)
            self.lay.addWidget(_label({"matin": "Pour ton matin", "aprem": "Pour ton après-midi",
                                       "soir": "Pour ta soirée", "nuit": "Pour ta nuit"}[slot], "h2"))
            self.lay.addWidget(_label("Ce que tu écoutes le plus à cette heure-ci.", "sub"))
            cards = []
            for i, tr in enumerate(moment):
                c = Card(gfx.track_cover(tr, 150, 10), tr["title"], tr["artist"] or "Artiste inconnu",
                         play_icon=m.card_play_icon())
                c.clicked.connect(lambda i=i, ids=[x["id"] for x in moment]: m.play_ids(ids, i))
                c.play_clicked.connect(lambda i=i, ids=[x["id"] for x in moment]: m.play_ids(ids, i))
                c.right_clicked.connect(lambda pos, tid=tr["id"]: m.track_menu([tid], pos))
                cards.append(c)
            self.lay.addWidget(self._flow(cards))

        # artistes suivis (bouton « Suivre » de la page Artiste)
        from .follow import names as followed
        fol = followed(m.settings)
        if fol:
            self.lay.addSpacing(6)
            self.lay.addWidget(_label("Tes artistes suivis", "h2"))
            chips = []
            for name in fol:
                b = QPushButton(f"  {name}")
                b.setObjectName("ghost")
                b.setCursor(Qt.PointingHandCursor)
                b.setIcon(gfx.icon("person", m.settings.colors["subtext"]))
                b.clicked.connect(lambda _c=False, n=name: m.show_artist(n))
                chips.append(b)
            self.lay.addWidget(self._flow(chips))

        # nouvelles sorties de tes artistes (Deezer)
        self.lay.addWidget(self.releases)
        self.releases.refresh()

        # récemment ajoutés
        self.lay.addSpacing(10)
        self.lay.addWidget(_label("Ajoutés récemment", "h2"))
        cards = []
        recent = tracks[:12]
        for i, tr in enumerate(recent):
            c = Card(gfx.track_cover(tr, 150, 10), tr["title"], tr["artist"] or "Artiste inconnu",
                     play_icon=m.card_play_icon())
            c.clicked.connect(lambda i=i, ids=[x["id"] for x in recent]: m.play_ids(ids, i))
            c.play_clicked.connect(lambda i=i, ids=[x["id"] for x in recent]: m.play_ids(ids, i))
            c.right_clicked.connect(lambda pos, tid=tr["id"]: m.track_menu([tid], pos))
            cards.append(c)
        self.lay.addWidget(self._flow(cards))

        if lib.playlists:
            self.lay.addSpacing(10)
            self.lay.addWidget(_label("Tes playlists", "h2"))
            from .fan import FanHover
            cards = []
            for pl in lib.playlists:
                n = len(pl["tracks"])
                c = Card(m.playlist_cover(pl, 150, 10), pl["name"], f"Playlist • {n} titre{'s' * (n > 1)}",
                         play_icon=m.card_play_icon())
                c.clicked.connect(lambda pid=pl["id"]: m.open_playlist(pid))
                c.play_clicked.connect(lambda pid=pl["id"]: m.play_playlist(pid))
                c.right_clicked.connect(lambda pos, pid=pl["id"]: m.playlist_menu(pid, pos))
                FanHover(m, c, pl["id"])             # au survol, ses pochettes se déplient
                cards.append(c)
            self.lay.addWidget(self._flow(cards))

        top = sorted([t for t in tracks if t.get("plays")], key=lambda t: t["plays"], reverse=True)[:6]
        if top:
            self.lay.addSpacing(10)
            self.lay.addWidget(_label("Tes plus écoutés", "h2"))
            cards = []
            for i, tr in enumerate(top):
                c = Card(gfx.track_cover(tr, 150, 75), tr["title"], f"{tr['plays']} écoute(s)",
                         play_icon=m.card_play_icon())
                c.clicked.connect(lambda i=i, ids=[x["id"] for x in top]: m.play_ids(ids, i))
                c.play_clicked.connect(lambda i=i, ids=[x["id"] for x in top]: m.play_ids(ids, i))
                cards.append(c)
            self.lay.addWidget(self._flow(cards))
        self.lay.addStretch()
        self._cascade()

    def _cascade(self):
        """Les tuiles et les cartes apparaissent l'une après l'autre, dans l'ordre de la page (une fois par
        ouverture de l'accueil, pas à chaque petite mise à jour)."""
        if not getattr(self, "_cascade_next", False):
            return
        self._cascade_next = False
        from . import fx
        fx.stagger(self.content.findChildren(Clickable))


# =========================================================================== Liste de titres
class TrackListPage(QWidget):
    KINDS = {"library": "BIBLIOTHÈQUE", "liked": "PLAYLIST", "playlist": "PLAYLIST", "search": "RECHERCHE",
             "mix": "MIX"}
    def _set_tint(self, pixmap):
        """Couleur dominante de la pochette → dégradé en haut de la page."""
        tint = None
        if pixmap is not None and self.mode != "search":
            from .nowplaying import pixmap_tint
            tint = pixmap_tint(pixmap, self.m.settings.colors, value=0.78)   # couleur vive dominante
            if tint is None:                    # pochette grise : moyenne douce, comme avant
                img = pixmap.toImage().scaled(1, 1, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                h, sat, v, _ = QColor(img.pixel(0, 0)).getHsv()
                tint = QColor.fromHsv(max(0, h), min(255, sat + 40), max(110, min(200, v + 30)))
        self.m.set_tint(tint)

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.mode = "library"
        self.pid = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 6, 28, 8)
        lay.setSpacing(14)

        # en-tête
        self.header = QWidget()
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(24)
        self.cover = QLabel()
        self.cover.setFixedSize(190, 190)
        self.cover.setCursor(Qt.PointingHandCursor)
        self.cover.mousePressEvent = lambda e: self._cover_clicked()
        hl.addWidget(self.cover, 0, Qt.AlignBottom)
        info = QVBoxLayout()
        info.setSpacing(4)
        info.addStretch()
        self.kind = _label("", "section")
        self.title = _label("", "h1")
        self.title.setWordWrap(True)
        self.desc = _label("", "sub", wrap=True)
        self.meta = _label("", "small")
        for w in (self.kind, self.title, self.desc, self.meta):
            info.addWidget(w)
        hl.addLayout(info, 1)
        lay.addWidget(self.header)

        # barre d'actions
        bar = QHBoxLayout()
        bar.setSpacing(10)
        self.play_btn = QPushButton()
        self.play_btn.setObjectName("playbig")
        self.play_btn.setFixedSize(56, 56)
        self.play_btn.setIconSize(QSize(26, 26))
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.setToolTip("Lire")
        self.play_btn.clicked.connect(self._play_all)
        self.shuffle_btn = QPushButton()
        self.shuffle_btn.setObjectName("icon")
        self.shuffle_btn.setIconSize(QSize(30, 30))
        self.shuffle_btn.setToolTip("Lecture aléatoire")
        self.shuffle_btn.setCursor(Qt.PointingHandCursor)
        self.shuffle_btn.clicked.connect(lambda: self.m.player.play_shuffled(self._shown_ids())
                                         or self.m.sync_player_buttons())
        self.more_btn = QPushButton()
        self.more_btn.setObjectName("icon")
        self.more_btn.setIconSize(QSize(28, 28))
        self.more_btn.setToolTip("Options de la playlist")
        self.more_btn.setCursor(Qt.PointingHandCursor)
        self.more_btn.clicked.connect(lambda: (self.m.mix_menu if self.mode == "mix" else self.m.playlist_menu)(
            self.pid, self.more_btn.mapToGlobal(self.more_btn.rect().bottomLeft())))
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText("Filtrer…")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(220)
        self.search.textChanged.connect(lambda s: self._filter())
        bar.addWidget(self.play_btn)
        bar.addWidget(self.shuffle_btn)
        bar.addWidget(self.more_btn)
        # bibliothèque : tout sur une ligne (titre, choix de la vue), le mur prend le reste de la page
        from .wall import CoverWall, Segments
        self.libtitle = _label("Ta bibliothèque", "h2")
        self.libmeta = _label("", "small")
        bar.addSpacing(6)
        bar.addWidget(self.libtitle)
        bar.addWidget(self.libmeta)
        bar.addStretch()
        self.segs = Segments([("color", "Couleur"), ("plays", "Écoutes"), ("recent", "Récents"), ("list", "Liste")],
                             lambda: self.m.settings.colors)
        self.segs.changed.connect(self._set_library_view)
        bar.addWidget(self.segs)
        # liste ou grille de pochettes
        self.view_btns = {}
        for key, tip in (("list", "Vue en liste"), ("grid", "Vue en grille")):
            b = QPushButton()
            b.setObjectName("viewtoggle")
            b.setCheckable(True)
            b.setFixedSize(32, 30)
            b.setIconSize(QSize(17, 17))
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, k=key: self.set_view(k == "grid"))
            self.view_btns[key] = b
            bar.addWidget(b)
        bar.addSpacing(6)
        bar.addWidget(self.search)
        lay.addLayout(bar)

        self.table = TrackTable(main.lib, main.settings.colors)
        self.table.play_row.connect(self._play_row)
        self.table.like_toggled.connect(self.m.toggle_like)
        self.table.artist_clicked.connect(self.m.show_artist)
        self.table.menu_requested.connect(
            lambda ids, pos: self.m.track_menu(ids, pos, pid=self.pid if self.mode == "playlist" else None))
        self.table.rows_moved.connect(self._rows_moved)
        lay.addWidget(self.table, 1)
        self.grid = QScrollArea()
        self.grid.setWidgetResizable(True)
        self.grid.setFrameShape(QFrame.NoFrame)
        self.grid.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.grid.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        self.grid.verticalScrollBar().valueChanged.connect(self._grid_more)
        self.grid.hide()
        self._grid_ids, self._grid_n, self._grid_flow = [], 0, None
        lay.addWidget(self.grid, 1)
        self.wall = CoverWall(main)
        self.wall.hide()
        lay.addWidget(self.wall, 1)
        self.empty = _label("", "sub", wrap=True)
        self.empty.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.empty, 1)

        main.bind_icon(self.play_btn, "play", "on_accent")
        main.bind_icon(self.shuffle_btn, "shuffle", "subtext")
        main.bind_icon(self.more_btn, "dots", "subtext")
        main.bind_icon(self.view_btns["list"], "list", "text")
        main.bind_icon(self.view_btns["grid"], "grid", "text")

    # ------------------------------------------------------------------ vue en grille
    GRID_BATCH = 60

    def grid_on(self):
        return bool(self.m.settings["library_grid"]) and self.mode not in ("search", "library")

    def wall_on(self):
        """Bibliothèque : mur de pochettes (Couleur, Écoutes, Récents) ou liste."""
        return self.mode == "library" and self.m.settings["library_view"] != "list"

    def _fit_library(self):
        """Fenêtre étroite : le titre s'efface (la barre du haut dit déjà « Bibliothèque »), le filtre se resserre."""
        lib = self.mode == "library"
        wide = self.width() >= 960
        self.segs.setVisible(lib)
        self.libtitle.setVisible(lib and wide)
        self.libmeta.setVisible(lib and wide)
        self.search.setFixedWidth(220 if wide or not lib else 150)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit_library()

    def _set_library_view(self, key):
        self.m.settings["library_view"] = key
        self.m.settings.save()
        self.refresh()

    def _shown_ids(self):
        """Les sons affichés, dans l'ordre où on les voit."""
        return self.wall.ids if self.wall_on() else self.table.visible_ids()

    def set_view(self, grid):
        self.m.settings["library_grid"] = bool(grid)
        self.m.settings.save()
        self.refresh()

    def _build_grid(self):
        """Pochettes des sons visibles (filtre et tri de la liste respectés), construites par paquets."""
        self._grid_ids = self.table.visible_ids()
        self._grid_n = 0
        holder = QWidget()
        self._grid_flow = FlowLayout(holder, spacing=6)
        self.grid.setWidget(holder)
        self._grid_more()

    def _grid_more(self, *_):
        sb = self.grid.verticalScrollBar()
        if self._grid_flow is None or self._grid_n >= len(self._grid_ids):
            return
        if self._grid_n and sb.value() < sb.maximum() - 400:
            return
        play = self.m.card_play_icon()
        ids = self._grid_ids
        for i in range(self._grid_n, min(len(ids), self._grid_n + self.GRID_BATCH)):
            t = self.m.lib.get(ids[i])
            if not t:
                continue
            c = Card(gfx.track_cover(t, 150, 8), t["title"], t["artist"] or "Artiste inconnu", 150, play)
            c.clicked.connect(lambda k=i: self.m.play_ids(self._grid_ids, k))
            c.play_clicked.connect(lambda k=i: self.m.play_ids(self._grid_ids, k))
            c.right_clicked.connect(lambda gp, tid=t["id"]: self.m.track_menu(
                [tid], gp, pid=self.pid if self.mode == "playlist" else None))
            self._grid_flow.addWidget(c)
        self._grid_n = min(len(ids), self._grid_n + self.GRID_BATCH)
        QTimer.singleShot(0, self._grid_more)     # page pas encore pleine : un paquet de plus

    def show_mode(self, mode, pid=None):
        if (mode, pid) != (self.mode, self.pid):
            self.search.clear()
        self.mode, self.pid = mode, pid
        self.search.setVisible(mode != "search")
        self.refresh()

    def set_filter(self, text):
        """Utilisé par le champ de recherche de la barre d'outils."""
        if self.search.text() != text:
            self.search.setText(text)
        if self.mode == "search":
            q = text.strip()
            self.title.setText(f"Résultats pour « {q} »" if q else "Rechercher")
            n = len(self.table.visible_ids())
            self.meta.setText(f"{n} résultat{'s' * (n > 1)}")

    def tracks(self):
        lib = self.m.lib
        if self.mode == "liked":
            return lib.liked_tracks()
        if self.mode == "playlist":
            return lib.playlist_tracks(self.pid)
        if self.mode == "mix":
            from . import mixes
            mix = mixes.find(lib, self.pid)
            return [lib.get(i) for i in mix["ids"]] if mix else []
        return lib.all_tracks()

    def refresh(self):
        lib, m = self.m.lib, self.m
        tracks = self.tracks()
        total = sum(t["duration"] for t in tracks)
        n = len(tracks)
        meta = f"{n} titre{'s' * (n > 1)} • {fmt_total(total)}"
        self.kind.setText(self.KINDS[self.mode])
        self.more_btn.setVisible(self.mode in ("playlist", "mix"))
        self.more_btn.setToolTip("Options du mix" if self.mode == "mix" else "Options de la playlist")
        self.cover.setVisible(self.mode != "search")
        wall = self.wall_on()
        self.header.setVisible(self.mode != "library")
        self.libmeta.setText(meta)
        self.segs.set_key(self.m.settings["library_view"])
        self._fit_library()
        self.desc.setText("")
        if self.mode == "liked":
            self.title.setText("Titres likés")
            self.cover.setPixmap(gfx.cover("", 190, 10, kind="liked"))
        elif self.mode == "playlist":
            pl = lib.get_playlist(self.pid)
            if not pl:
                return m.show_home()
            self.title.setText(pl["name"])
            self.desc.setText(pl.get("description", ""))
            self.cover.setPixmap(m.playlist_cover(pl, 190, 10))
            self.cover.setToolTip("Cliquer pour changer la pochette")
        elif self.mode == "mix":
            from . import mixes
            mix = mixes.find(lib, self.pid)
            if not mix:
                return m.show_home()
            self.title.setText(mix["name"])
            self.desc.setText(mixes.description(mix))
            self.cover.setPixmap(m.mix_cover(mix, 190, 10))
            self.cover.setToolTip("")
        elif self.mode == "search":
            q = self.search.text().strip()
            self.title.setText(f"Résultats pour « {q} »" if q else "Rechercher")
        else:
            self.title.setText("Ta bibliothèque")
            self.cover.setPixmap(gfx.track_cover(tracks[0] if tracks else None, 190, 10))
            self.cover.setToolTip("")
        self.desc.setVisible(bool(self.desc.text()))
        self.meta.setText(meta)
        self._set_tint(self.cover.pixmap() if self.mode not in ("search", "library") else None)
        self.table.colors = m.settings.colors
        scroll = self.table.verticalScrollBar().value()
        self.table.set_tracks(tracks, sortable=self.mode not in ("playlist", "mix"))
        self.table.set_reorderable(self.mode == "playlist")   # glisser-déposer pour changer l'ordre
        self._filter()
        self.table.verticalScrollBar().setValue(scroll)
        self.table.playing_id = m.player.current_id
        empty = not tracks
        grid = self.grid_on()
        self.view_btns["list"].setChecked(not grid)
        self.view_btns["grid"].setChecked(grid)
        for b in self.view_btns.values():
            b.setVisible(self.mode not in ("search", "library"))
        self.table.setVisible(not empty and not grid and not wall)
        self.wall.setVisible(not empty and wall)
        self.grid.setVisible(not empty and grid)
        if not grid:
            self._grid_flow = None
        self.empty.setVisible(empty)
        self.empty.setText({
            "liked": "Les titres que tu likes (♥) apparaîtront ici.",
            "playlist": "Cette playlist est vide.\nClic droit sur un titre → « Ajouter à la playlist ».",
        }.get(self.mode, "Aucun titre pour l'instant. Va dans « Importer » pour ajouter de la musique."))

    def _filter(self):
        """Filtre la liste ; en mode Recherche, les paroles comptent aussi (lyrics_index.py)."""
        text = self.search.text()
        hits = self.m.lyrics_index.find(text) if self.mode == "search" else None
        self.table.apply_filter(text, hits)
        if self.grid_on() and self.table.rowCount():
            self._build_grid()
        elif self.wall_on():
            keep = set(self.table.visible_ids())
            self.wall.set_tracks([t for t in self.tracks() if t["id"] in keep], self.m.settings["library_view"])

    def _rows_moved(self, rows, to):
        """Glisser-déposer dans une playlist : nouvel ordre enregistré tout de suite."""
        if self.mode != "playlist":
            return
        tbl = self.table
        ids = [tbl.row_id(r) for r in rows]
        before = next((tbl.row_id(r) for r in range(to, tbl.rowCount()) if r not in rows), None)
        self.m.lib.reorder_in_playlist(self.pid, ids, before)
        self.m.refresh_all()
        tbl.select_ids(ids)

    def _cover_clicked(self):
        if self.mode == "playlist":
            self.m.change_playlist_cover(self.pid)

    def _play_all(self):
        ids = self._shown_ids()
        cur = self.m.player.current_id
        if cur in ids and self.m.player.original[:len(ids)] == ids:
            self.m.player.toggle()
        else:
            self.m.play_ids(ids, 0)

    def _play_row(self, row):
        self.m.play_ids(self.table.visible_ids(), self.table.visible_index_of_row(row))


# =========================================================================== Import
class ImportPage(QScrollArea):
    def __init__(self, main):
        super().__init__()
        self.m = main
        self.setWidgetResizable(True)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 6, 28, 28)
        lay.setSpacing(12)
        self.setWidget(body)

        lay.addWidget(_label("Importer de la musique", "h1"))
        lay.addWidget(_label("Colle un ou plusieurs liens (un par ligne). Titres seuls, playlists, albums, "
                             "profils TikTok… tout est téléchargé dans ta bibliothèque pour écouter hors-ligne.",
                             "sub", wrap=True))
        chips = QHBoxLayout()
        chips.setSpacing(8)
        for s in ("YouTube", "YouTube Music", "Spotify", "TikTok", "SoundCloud", "Bandcamp", "MP3 / FLAC / WAV…",
                  "+ 1000 sites"):
            chips.addWidget(_label(s, "chip"))
        chips.addStretch()
        lay.addLayout(chips)

        self.links = QPlainTextEdit()
        self.links.setPlaceholderText(
            "https://www.youtube.com/watch?v=…\n"
            "https://open.spotify.com/playlist/…\n"
            "https://www.tiktok.com/@artiste/video/…\n"
            "https://soundcloud.com/…")
        self.links.setFixedHeight(150)
        lay.addWidget(self.links)

        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(_label("Ajouter à :", "sub"))
        self.target = QComboBox()
        self.target.setMinimumWidth(280)
        row.addWidget(self.target)
        row.addStretch()
        self.go = QPushButton("  Importer")
        self.go.setObjectName("accent")
        self.go.setCursor(Qt.PointingHandCursor)
        self.go.clicked.connect(self._import_links)
        row.addWidget(self.go)
        lay.addLayout(row)

        row2 = QHBoxLayout()
        row2.setSpacing(10)
        self.files_btn = QPushButton("  Fichiers audio…")
        self.folder_btn = QPushButton("  Dossier entier…")
        for b in (self.files_btn, self.folder_btn):
            b.setObjectName("ghost")
            b.setCursor(Qt.PointingHandCursor)
            row2.addWidget(b)
        self.files_btn.clicked.connect(lambda: self.m.import_files_dialog(self.current_target()))
        self.folder_btn.clicked.connect(lambda: self.m.import_folder_dialog(self.current_target()))
        row2.addWidget(_label("Astuce : glisse-dépose des fichiers, des dossiers ou des liens n'importe où "
                              "sur la fenêtre.", "small", wrap=True), 1)
        lay.addLayout(row2)

        lay.addSpacing(12)
        lay.addWidget(_label("Progression", "h2"))
        self.status = _label("Aucun import en cours.", "sub")
        lay.addWidget(self.status)
        prow = QHBoxLayout()
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.overall = _label("", "small")
        self.cancel = QPushButton("Annuler")
        self.cancel.setObjectName("ghost")
        self.cancel.setEnabled(False)
        self.cancel.clicked.connect(self.m.worker.cancel)
        prow.addWidget(self.bar, 1)
        prow.addWidget(self.overall)
        prow.addWidget(self.cancel)
        lay.addLayout(prow)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(220)
        self.log.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        lay.addWidget(self.log, 1)

        main.bind_icon(self.go, "download", "on_accent")
        main.bind_icon(self.files_btn, "note", "text")
        main.bind_icon(self.folder_btn, "folder", "text")

        w = main.worker
        w.status.connect(lambda s: self.status.setText(s or "Terminé."))
        w.progress.connect(lambda v: self.bar.setValue(int(v * 10)))
        w.overall.connect(lambda d, t: self.overall.setText(f"{d}/{t}" if t else ""))
        w.busy.connect(self.cancel.setEnabled)
        w.log.connect(self.add_log)

    def refresh_targets(self):
        cur = self.target.currentData()
        self.target.clear()
        self.target.addItem("Automatique (les playlists deviennent des playlists 4tafy)", "auto")
        self.target.addItem("Bibliothèque uniquement", "none")
        for pl in self.m.lib.playlists:
            self.target.addItem(f"Playlist : {pl['name']}", pl["id"])
        i = self.target.findData(cur)
        self.target.setCurrentIndex(max(0, i))

    def current_target(self):
        return self.target.currentData() or "auto"

    def _import_links(self):
        urls = [u.strip() for u in self.links.toPlainText().split() if u.strip().startswith(("http", "spotify:"))]
        if not urls:
            self.m.toast("Colle au moins un lien valide.")
            return
        self.m.worker.add_urls(urls, self.current_target())
        self.links.clear()
        self.m.toast(f"{len(urls)} lien(s) ajouté(s) à la file d'import")

    def add_log(self, msg, level):
        c = self.m.settings.colors
        color = {"ok": c["accent"], "err": "#ef4444"}.get(level, c["subtext"])
        stamp = time.strftime("%H:%M:%S")
        safe = msg.replace("&", "&amp;").replace("<", "&lt;")
        self.log.append(f'<span style="color:{c["subtext"]}">{stamp}</span>&nbsp; '
                        f'<span style="color:{color}">{safe}</span>')


# =========================================================================== File d'attente
class QueuePage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.m = main
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 6, 28, 8)
        lay.setSpacing(10)
        from .carousel import QueueCarousel
        from .wall import Segments
        top = QHBoxLayout()
        top.addWidget(_label("File d'attente", "h1"))
        top.addStretch()
        self.kind = Segments([("carousel", "Carrousel"), ("list", "Liste")], lambda: main.settings.colors)
        self.kind.set_key("carousel" if main.settings["queue_carousel"] else "list")
        self.kind.changed.connect(self._set_kind)
        top.addWidget(self.kind)
        lay.addLayout(top)
        self.carousel = QueueCarousel(main)
        lay.addWidget(self.carousel)
        self.now_lab = _label("En cours de lecture", "h3")
        lay.addWidget(self.now_lab)
        self.now = TrackTable(main.lib, main.settings.colors)
        self.now.horizontalHeader().hide()
        self.now.setFixedHeight(62)
        self.now.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.now.like_toggled.connect(main.toggle_like)
        self.now.artist_clicked.connect(main.show_artist)
        self.now.play_row.connect(lambda r: main.player.toggle())
        lay.addWidget(self.now)
        lay.addWidget(_label("À suivre", "h3"))
        self.next = TrackTable(main.lib, main.settings.colors)
        self.next.like_toggled.connect(main.toggle_like)
        self.next.artist_clicked.connect(main.show_artist)
        self.next.play_row.connect(lambda r: main.player.jump_to(main.player.index + 1 + r))
        self.next.menu_requested.connect(self._menu)
        self.next.set_reorderable(True)          # glisser-déposer pour changer l'ordre de la suite
        self.next.rows_moved.connect(self._rows_moved)
        lay.addWidget(self.next, 1)

    def _set_kind(self, key):
        self.m.settings["queue_carousel"] = key == "carousel"
        self.m.settings.save()
        self.refresh()

    def resizeEvent(self, e):
        self.carousel.set_cover(176 if self.height() >= 520 else 132)     # fenêtre basse : la liste garde sa place
        super().resizeEvent(e)

    def refresh(self):
        p = self.m.player
        on = bool(self.m.settings["queue_carousel"])
        self.kind.set_key("carousel" if on else "list")
        self.carousel.setVisible(on and bool(p.current))
        self.now_lab.setVisible(not on)
        self.now.setVisible(not on)
        if on:
            self.carousel.refresh()
        for tbl in (self.now, self.next):
            tbl.colors = self.m.settings.colors
            tbl.playing_id = p.current_id
        cur = [p.current] if p.current else []
        self.now.set_tracks(cur, sortable=False)
        self.next.set_tracks([self.m.lib.get(t) for t in p.upcoming() if self.m.lib.get(t)], sortable=False)

    def _rows_moved(self, rows, to):
        p = self.m.player
        start = p.index + 1
        moved = [p.queue[start + r] for r in rows if start + r < len(p.queue)]
        p.move_in_queue([start + r for r in rows], start + to)
        self.refresh()
        # re-sélectionne le bloc déplacé (à sa nouvelle place)
        new = p.queue[start:]
        for i in range(len(new) - len(moved) + 1):
            if new[i:i + len(moved)] == moved:
                self.next.select_rows(range(i, i + len(moved)))
                break

    def _menu(self, ids, pos):
        rows = sorted({i.row() for i in self.next.selectedIndexes()})
        positions = [self.m.player.index + 1 + r for r in rows]
        self.m.track_menu(ids, pos, queue_positions=positions)
