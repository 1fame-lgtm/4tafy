"""Page ARTISTE : on y arrive en cliquant sur un nom d'artiste (liste des titres, lecteur, paroles, recherche en
ligne, clic droit → Voir l'artiste).
En haut : ses sons de la bibliothèque (y compris ceux où il est en featuring). En dessous : ses titres les plus
écoutés sur Deezer, avec « Ajouter » pour ceux qu'on n'a pas encore (même circuit que la recherche de l'accueil)."""
import re

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from . import graphics as gfx
from .matcher import norm
from .online_search import Searcher
from .pages import OnlineAdder, OnlineRow
from .widgets import ElidedLabel, TrackTable, artist_names, clear_layout, fmt_total

AVATAR = 180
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

        # en-tête : photo ronde + nom
        head = QHBoxLayout()
        head.setSpacing(24)
        self.avatar = QLabel()
        self.avatar.setFixedSize(AVATAR, AVATAR)
        head.addWidget(self.avatar, 0, Qt.AlignBottom)
        info = QVBoxLayout()
        info.setSpacing(4)
        info.addStretch()
        info.addWidget(_label("ARTISTE", "section"))
        self.title = _label("", "h1", wrap=True)
        info.addWidget(self.title)
        self.meta = _label("", "small")
        info.addWidget(self.meta)
        self.fans = _label("", "small")
        info.addWidget(self.fans)
        head.addLayout(info, 1)
        lay.addLayout(head)

        # lecture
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
        self.shuffle_btn.clicked.connect(self._shuffle)
        bar.addWidget(self.play_btn)
        bar.addWidget(self.shuffle_btn)
        self.follow_btn = QPushButton("Suivre")
        self.follow_btn.setObjectName("ghost")
        self.follow_btn.setCursor(Qt.PointingHandCursor)
        self.follow_btn.setToolTip("Ses nouveaux sons passent en premier dans « Nouvelles sorties », et 4tafy te "
                                   "prévient quand il en sort un")
        self.follow_btn.clicked.connect(self._toggle_follow)
        bar.addSpacing(6)
        bar.addWidget(self.follow_btn)
        bar.addStretch()
        lay.addLayout(bar)
        main.bind_icon(self.play_btn, "play", "on_accent")
        main.bind_icon(self.shuffle_btn, "shuffle", "subtext")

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
        if name != self.name:
            self.verticalScrollBar().setValue(0)
        self.name = name
        self.refresh()
        if self._loaded_for != norm(name):
            self._load_online()

    def _toggle_follow(self):
        from . import follow
        on = follow.toggle(self.m.settings, self.name)
        self._sync_follow()
        self.m.toast(f"Tu suis {self.name}" if on else f"Tu ne suis plus {self.name}")

    def _sync_follow(self):
        from . import follow
        on = follow.is_followed(self.m.settings, self.name)
        self.follow_btn.setText("Suivi" if on else "Suivre")
        self.follow_btn.setObjectName("accent" if on else "ghost")
        self.follow_btn.style().unpolish(self.follow_btn)
        self.follow_btn.style().polish(self.follow_btn)

    def refresh(self):
        """Partie bibliothèque (rappelée quand la bibliothèque change : un son ajouté apparaît tout de suite)."""
        m = self.m
        tracks = artist_tracks(m.lib, self.name)
        n = len(tracks)
        self.title.setText(self.name)
        self._sync_follow()
        self.meta.setText(f"{n} titre{'s' * (n > 1)} • {fmt_total(sum(t['duration'] for t in tracks))}")
        self._set_fans()
        self._set_avatar(tracks)
        self.table.colors = m.settings.colors
        self.table.set_tracks(tracks)
        self.table.playing_id = m.player.current_id
        header = self.table.horizontalHeader().sizeHint().height()
        self.table.setFixedHeight(header + n * self.table.verticalHeader().defaultSectionSize() + 6)
        self.table.setVisible(bool(tracks))
        self.lib_empty.setText("" if tracks else "Aucun son de cet artiste dans ta bibliothèque pour l'instant : "
                                                  "ajoute-en depuis ses titres populaires ci-dessous.")
        self.lib_empty.setVisible(not tracks)
        self.play_btn.setEnabled(bool(tracks))
        self.shuffle_btn.setEnabled(bool(tracks))
        self._refresh_rows()

    def _set_avatar(self, tracks):
        pm = self._pictures.get(norm(self.name))
        if pm is None:
            pm = gfx.track_cover(tracks[0], AVATAR, AVATAR // 2) if tracks else \
                gfx.cover("", AVATAR, AVATAR // 2, self.name)
        self.avatar.setPixmap(pm)
        img = pm.toImage().scaled(1, 1, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        h, s, v, _ = QColor(img.pixel(0, 0)).getHsv()
        self.m.set_tint(QColor.fromHsv(max(0, h), min(255, s + 40), max(110, min(200, v + 30))))

    def _set_fans(self):
        fans = self._fans.get(norm(self.name))
        self.fans.setText(f"{fans:,} fans sur Deezer".replace(",", " ") if fans else "")
        self.fans.setVisible(bool(fans))

    # ------------------------------------------------------------------ titres populaires
    def _clear_rows(self):
        clear_layout(self.top_list)
        self.rows = {}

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
        self._set_fans()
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

    def _show_all(self):
        for row in self.rows.values():
            row.show()
        self.more_btn.hide()

    def _on_thumb(self, token, key, data):
        if token != self._token:
            return
        if key == "artist:picture":
            pm = gfx.square_from_bytes(data, AVATAR, AVATAR // 2)
            if pm:
                self._pictures[norm(self.name)] = pm
                self._set_avatar([])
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
