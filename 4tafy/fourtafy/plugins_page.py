"""Page « Effets & outils » : effets à appliquer à un son, outils pour la bibliothèque et fonctions en direct
(pendant l'écoute). Liste fixe de modules intégrés (voir plugins.KEPT) : plus d'installation de plugins."""
import os
import tempfile
import threading
import uuid
from pathlib import Path

from PySide6.QtCore import QTimer, QSize, Qt, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QProgressBar, QSizePolicy, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from . import graphics as gfx
from . import plugins as plug
from . import studio_dsp as dsp
from .config import COVERS_DIR, MUSIC_DIR
from .i18n import tr
from .studio_page import AudioLoader, ParamSlider
from .widgets import Clickable, FlowLayout, Switch, TrackPicker, clear_layout, fmt_time

PREVIEW_SECONDS = 30
CATEGORY_ICON = {"style": "wand", "outil": "gear", "direct": "volume"}


class PluginCard(Clickable):
    def __init__(self, page, pl, selected):
        super().__init__("pcard")
        self.setProperty("selected", selected)
        self.setFixedWidth(272)      # 2 cartes par ligne dans une petite fenêtre, 4 dans une grande
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(4)
        top = QHBoxLayout()
        ic = QLabel()
        ic.setPixmap(gfx.icon(CATEGORY_ICON.get(pl.category, "wand"),
                              page.m.settings.colors["accent"]).pixmap(QSize(26, 26)))
        top.addWidget(ic)
        name = QLabel(pl.name)
        name.setObjectName("h3")
        name.setWordWrap(True)
        top.addWidget(name, 1)
        live = getattr(page.panel_widgets.get(pl.id), "enabled", None)
        if live is not None:       # tourne pendant l'écoute : l'interrupteur EST celui de la fonction (même état)
            self.switch = Switch(lambda: page.m.settings.colors)
            self.switch.setToolTip("Allumer ou éteindre")
            self.switch.setChecked(live.isChecked())
            live.toggled.connect(self.switch.setChecked)
            self.switch.clicked.connect(lambda on: page.set_enabled(pl.id, on))
            top.addWidget(self.switch, 0, Qt.AlignTop)
        lay.addLayout(top)
        if pl.category == "direct":
            info = QHBoxLayout()
            chip = QLabel("en direct")
            chip.setObjectName("chip")
            info.addWidget(chip)
            info.addStretch()
            lay.addLayout(info)
        desc = QLabel(pl.error if pl.error else pl.description)
        desc.setObjectName("sub")
        desc.setWordWrap(True)
        if pl.error:
            desc.setStyleSheet("color:#ff453a;")
        desc.setFixedWidth(236)
        desc.setText(tr(desc.text()))
        desc.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        desc.setMinimumHeight(desc.heightForWidth(236))      # texte entier, jamais coupé en bas de la carte
        lay.addWidget(desc)
        lay.addStretch()
        self.clicked.connect(lambda: page.select(pl.id))


class PluginsPage(QScrollArea):
    progress_sig = Signal(float, str)
    done_sig = Signal(object, object)    # (son, mode) mode = "preview" | "save"
    failed_sig = Signal(str)

    def __init__(self, main):
        super().__init__()
        self.m = main
        self.plugins = []
        self.current = None
        self.track = None
        self.audio = None
        self.audio_tid = None
        self._pending = None
        self._busy = False
        self.widgets = {}
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        root = QVBoxLayout(body)
        root.setContentsMargins(28, 6, 28, 28)
        root.setSpacing(14)
        self.setWidget(body)

        self.loader = AudioLoader(self)
        self.loader.loaded.connect(self._on_loaded)
        self.loader.failed.connect(self._on_load_failed)
        self.extra_loader = AudioLoader(self)
        self.extra_loader.loaded.connect(self._on_extra_loaded)
        self.extra_loader.failed.connect(lambda msg: self._fail(f"Impossible de lire le 2e son : {msg}"))
        self._job = None
        self.progress_sig.connect(self._on_progress)
        self.done_sig.connect(self._on_done)
        self.failed_sig.connect(self._on_failed)
        self.player = QMediaPlayer(self)
        self.out = QAudioOutput(self)
        self.player.setAudioOutput(self.out)
        from .audio_out import bind
        bind(self.out)
        self.player.playbackStateChanged.connect(lambda _s: self._sync_preview_btn())
        self._preview_file = Path(tempfile.gettempdir()) / f"4tafy_plugin_{os.getpid()}.wav"

        h1 = QLabel("Effets & outils")
        h1.setObjectName("h1")
        root.addWidget(h1)
        sub = QLabel("Transforme un son (slowed, sped up…), range ta bibliothèque, et active ce qui tourne pendant "
                     "l'écoute (radio, minuteur, retour Discord…).")
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        root.addWidget(sub)
        panel_index = root.count()   # le panneau d'utilisation se place ici, en haut (au-dessus des cartes)

        nav = QHBoxLayout()
        nav.setSpacing(6)
        self.tab_btns = {}
        for key, label in (("all", "Tous"), ("style", "Effets"), ("outil", "Outils"), ("direct", "En direct")):
            b = QPushButton(label)
            b.setObjectName("preset")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._set_tab(k))
            self.tab_btns[key] = b
            nav.addWidget(b)
        nav.addStretch()
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText("Chercher…")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(240)
        self.search.textChanged.connect(lambda _t: self._goto(0))
        nav.addWidget(self.search)
        root.addLayout(nav)
        self.tab = "all"
        self.page = 0
        self.tab_btns["all"].setChecked(True)
        holder = QWidget()
        self.cards = FlowLayout(holder, spacing=14)
        root.addWidget(holder)
        pager = QHBoxLayout()
        pager.addStretch()
        self.prev_btn = QPushButton("‹ Précédent")
        self.prev_btn.setObjectName("ghost")
        self.prev_btn.clicked.connect(lambda: self._goto(self.page - 1))
        pager.addWidget(self.prev_btn)
        self.page_btns = QHBoxLayout()
        self.page_btns.setSpacing(4)
        pager.addLayout(self.page_btns)
        self.next_btn = QPushButton("Suivant ›")
        self.next_btn.setObjectName("ghost")
        self.next_btn.clicked.connect(lambda: self._goto(self.page + 1))
        pager.addWidget(self.next_btn)
        self.page_info = QLabel("")
        self.page_info.setObjectName("small")
        pager.addSpacing(10)
        pager.addWidget(self.page_info)
        pager.addStretch()
        root.addLayout(pager)

        # ---------------------------------------------------------------- utilisation
        self.panel = QFrame()
        self.panel.setObjectName("studiocard")
        pl = QVBoxLayout(self.panel)
        pl.setContentsMargins(20, 16, 20, 18)
        pl.setSpacing(12)
        self.p_title = QLabel("")
        self.p_title.setObjectName("h2")
        self.p_desc = QLabel("")
        self.p_desc.setObjectName("sub")
        self.p_desc.setWordWrap(True)
        pl.addWidget(self.p_title)
        pl.addWidget(self.p_desc)
        self.custom_holder = QWidget()         # interface des plugins « panel »
        self.custom_lay = QVBoxLayout(self.custom_holder)
        self.custom_lay.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(self.custom_holder)
        self.panel_widgets = {}
        self.transform_box = QWidget()         # interface des plugins « transformation »
        tl = QVBoxLayout(self.transform_box)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(12)
        pl.addWidget(self.transform_box)

        self.picker = TrackPicker(self.m.lib, multi=True, rows=6)
        self.picker.current_changed.connect(self.set_track)
        self.picker.checked_changed.connect(self._on_checked)
        tl.addWidget(self.picker)

        self.params_holder = QWidget()
        self.params_grid = QGridLayout(self.params_holder)
        self.params_grid.setContentsMargins(0, 4, 0, 4)
        self.params_grid.setHorizontalSpacing(28)
        self.params_grid.setVerticalSpacing(10)
        self.params_grid.setColumnStretch(0, 1)
        self.params_grid.setColumnStretch(1, 1)
        tl.addWidget(self.params_holder)

        prog = QHBoxLayout()
        self.preview_btn = QPushButton(f"  Écouter un aperçu ({PREVIEW_SECONDS} s)")
        self.preview_btn.setObjectName("ghost")
        self.preview_btn.setCursor(Qt.PointingHandCursor)
        self.preview_btn.clicked.connect(self.preview)
        self.reset_btn = QPushButton("Réglages par défaut")
        self.reset_btn.setObjectName("ghost")
        self.reset_btn.clicked.connect(self._reset_params)
        self.status = QLabel("")
        self.status.setObjectName("small")
        self.status.setMinimumWidth(10)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # long titre : élidé, jamais dessous
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setMinimumWidth(90)
        self.bar.setMaximumWidth(220)
        self.bar.hide()
        prog.addWidget(self.preview_btn)
        prog.addWidget(self.reset_btn)
        prog.addSpacing(10)
        prog.addWidget(self.status, 1)
        prog.addWidget(self.bar)
        tl.addLayout(prog)

        scope = QHBoxLayout()
        scope.addWidget(QLabel("Pour les sons cochés"))
        self.mode_box = QComboBox()
        self.mode_box.addItem("Créer de nouveaux titres (copies)", "copy")
        self.mode_box.addItem("Remplacer les originaux", "replace")
        self.mode_box.currentIndexChanged.connect(lambda _i: self._update_mode())
        scope.addWidget(self.mode_box, 1)
        tl.addLayout(scope)

        save = QHBoxLayout()
        save.addWidget(QLabel("Nom"))
        self.name_edit = QLineEdit()
        save.addWidget(self.name_edit, 1)
        self.same_pl = QCheckBox("Ajouter aux mêmes playlists")
        self.same_pl.setChecked(True)
        save.addWidget(self.same_pl)
        self.apply_btn = QPushButton("Appliquer et enregistrer")
        self.apply_btn.setObjectName("accent")
        self.apply_btn.setCursor(Qt.PointingHandCursor)
        self.apply_btn.clicked.connect(self.apply)
        save.addWidget(self.apply_btn)
        tl.addLayout(save)
        root.insertWidget(panel_index, self.panel)
        root.addStretch()
        self.reload()

    # ------------------------------------------------------------------ liste des plugins
    def enabled_plugins(self):
        return [p for p in self.plugins if p.ok]

    def _migrate(self):
        """Avant la 1.36, une fonction en direct avait DEUX interrupteurs (« Activé » sur la carte et le vrai dans son
        panneau). Il n'en reste qu'un : ce qui était éteint sur la carte l'est maintenant dans la fonction."""
        data = self.m.settings.data
        off = data.get("plugins_disabled") or []
        if off:
            for pid in off:
                data.setdefault("plugin_params", {}).setdefault(pid, {})["enabled"] = False
            data["plugins_disabled"] = []
            self.m.settings.save()

    def reload(self):
        for pid in list(getattr(self, "panel_widgets", {})):
            self._stop_panel(pid)
        self.plugins = plug.discover()
        if self.current not in [p.id for p in self.plugins]:
            ok = self.enabled_plugins()
            self.current = ok[0].id if ok else None
        self._migrate()
        self._start_live_plugins()
        self._render_cards()
        self._build_panel()

    def _start_live_plugins(self):
        """Les fonctions « en direct » sont prêtes dès le lancement (sans ouvrir cette page) ;
        les outils ne s'ouvrent qu'à la demande."""
        for pl in self.enabled_plugins():
            if pl.category == "direct" and pl.kind == "panel" and pl.id not in self.panel_widgets:
                try:
                    w = pl.panel(plug.PluginAPI(self.m, pl.id))
                except Exception as e:
                    w = QLabel(f"Cette fonction n'a pas pu démarrer : {e}")
                self.panel_widgets[pl.id] = w
                self.custom_lay.addWidget(w)
                w.setVisible(pl.id == self.current)
        from . import live_tap
        live_tap.route()     # le Mode DJ (fondu enchaîné) a besoin du lecteur principal

    PER_PAGE = 12

    def _filtered(self):
        q = self.search.text().strip().lower()
        out = []
        for p in sorted(self.plugins, key=lambda x: x.name.lower()):
            if self.tab != "all" and p.category != self.tab:
                continue
            if q and q not in f"{p.name} {p.description}".lower():
                continue
            out.append(p)
        return out

    def _set_tab(self, key):
        self.tab = key
        for k, b in self.tab_btns.items():
            b.setChecked(k == key)
        self._goto(0)

    def _goto(self, page):
        self.page = page
        self._render_cards()

    def _render_cards(self):
        clear_layout(self.cards)
        clear_layout(self.page_btns)
        items = self._filtered()
        pages = max(1, -(-len(items) // self.PER_PAGE))
        self.page = max(0, min(self.page, pages - 1))
        for p in items[self.page * self.PER_PAGE: (self.page + 1) * self.PER_PAGE]:
            self.cards.addWidget(PluginCard(self, p, p.id == self.current))
        for i in range(pages):
            b = QPushButton(str(i + 1))
            b.setObjectName("preset")
            b.setCheckable(True)
            b.setChecked(i == self.page)
            b.setFixedWidth(40)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, i=i: self._goto(i))
            self.page_btns.addWidget(b)
        self.prev_btn.setEnabled(self.page > 0)
        self.next_btn.setEnabled(self.page < pages - 1)
        self.page_info.setText("" if items else "Aucun résultat.")

    def set_enabled(self, pid, on):
        """Interrupteur d'une carte. Si la fonction refuse de démarrer (réglage à faire avant), on ouvre son
        panneau, où elle dit pourquoi."""
        live = getattr(self.panel_widgets.get(pid), "enabled", None)
        if live is None:
            return
        live.setChecked(on)
        if live.isChecked() != on:
            self.select(pid)
            self._render_cards()

    def _stop_panel(self, pid):
        pl = next((p for p in self.plugins if p.id == pid), None)
        if pl and pl.kind == "panel":
            plug.stop_panel(pl)
        w = self.panel_widgets.pop(pid, None)
        if w is not None:
            w.setParent(None)
            w.deleteLater()
        from . import live_tap
        live_tap.route()

    def transform_plugins(self):
        """Effets et outils applicables à un son (menu clic droit → Effets)."""
        return [p for p in self.enabled_plugins() if p.kind != "panel"]

    def select(self, pid):
        if pid != self.current:
            self.current = pid
            self._render_cards()
            self._build_panel()
        # on remonte jusqu'au panneau du plugin choisi (en haut de la page)
        QTimer.singleShot(50, lambda: self.verticalScrollBar().setValue(max(0, self.panel.y() - 20)))

    def plugin(self):
        return next((p for p in self.plugins if p.id == self.current), None)

    # ------------------------------------------------------------------ panneau d'utilisation
    def _build_panel(self):
        pl = self.plugin()
        usable = pl is not None and pl.ok
        self.panel.setVisible(pl is not None)
        if pl is None:
            return
        self.p_title.setText(pl.name)
        self.p_desc.setText(pl.description if usable else pl.error)
        is_panel = pl.kind == "panel"
        self.transform_box.setVisible(not is_panel)
        self.custom_holder.setVisible(is_panel)
        for pid, w in self.panel_widgets.items():
            w.setVisible(pid == pl.id)
        if is_panel:
            if usable and pl.id not in self.panel_widgets:
                try:
                    w = pl.panel(plug.PluginAPI(self.m, pl.id))
                except Exception as e:
                    w = QLabel(f"Cette fonction n'a pas pu démarrer : {e}")
                    w.setWordWrap(True)
                self.panel_widgets[pl.id] = w
                self.custom_lay.addWidget(w)
                from . import live_tap
                live_tap.route()
            return
        clear_layout(self.params_grid)
        self.widgets = {}
        for i, prm in enumerate(pl.params):
            w = self._make_param(prm)
            self.params_grid.addWidget(w, i // 2, i % 2)
        for w in (self.params_holder, self.preview_btn, self.apply_btn, self.reset_btn, self.picker,
                  self.name_edit):
            w.setEnabled(usable)
        self._update_name()

    def _make_param(self, prm):
        key, kind, label = prm["key"], prm["type"], prm["label"]
        saved = self.m.settings.data.get("plugin_params", {}).get(self.current, {})
        value = saved.get(key, prm.get("default"))
        if kind == "slider":
            unit = prm.get("unit", "")
            step = prm.get("step", 1)
            fmt = (lambda v, u=unit: f"{v:.0f}{u}") if float(step).is_integer() else (lambda v, u=unit: f"{v:.1f}{u}")
            w = ParamSlider(label, prm.get("min", 0), prm.get("max", 100), step, fmt)
            w.default = prm.get("default", prm.get("min", 0))
            w.set_value(value)
            w.changed.connect(lambda v, k=key: self._remember(k, v))
            self.widgets[key] = ("slider", w)
        elif kind == "bool":
            w = QCheckBox(label)
            w.setChecked(bool(value))
            w.toggled.connect(lambda v, k=key: self._remember(k, v))
            self.widgets[key] = ("bool", w)
        elif kind == "track":
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(QLabel(label))
            box = QComboBox()
            box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            box.setMinimumContentsLength(16)
            box.addItem("— choisis un son —", None)
            for t in self.m.lib.all_tracks():
                box.addItem(gfx.track_cover(t, 24, 3), f"{t['artist']} — {t['title']}" if t["artist"] else t["title"],
                            t["id"])
            box.setCurrentIndex(max(0, box.findData(value)))
            box.currentIndexChanged.connect(lambda _i, b=box, k=key: self._remember(k, b.currentData()))
            h.addWidget(box, 1)
            self.widgets[key] = ("track", box)
        else:
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(QLabel(label))
            box = QComboBox()
            box.addItems([str(c) for c in prm.get("choices", [])])
            box.setCurrentText(str(value))
            box.currentTextChanged.connect(lambda v, k=key: self._remember(k, v))
            h.addWidget(box, 1)
            self.widgets[key] = ("choice", box)
        return w

    def _remember(self, key, value):
        allp = self.m.settings.data.setdefault("plugin_params", {})
        allp.setdefault(self.current, {})[key] = value
        self.m.settings.save()

    def _reset_params(self):
        self.m.settings.data.setdefault("plugin_params", {}).pop(self.current, None)
        self.m.settings.save()
        self._build_panel()

    def values(self):
        out = {}
        for key, (kind, w) in self.widgets.items():
            out[key] = (w.value() if kind == "slider" else w.isChecked() if kind == "bool"
                        else w.currentData() if kind == "track" else w.currentText())
        return out

    # ------------------------------------------------------------------ choix du son
    def refresh_sources(self):
        self.picker.refresh()

    def set_track(self, tid):
        """Son cliqué en dernier : c'est lui qu'on entend dans l'aperçu."""
        t = self.m.lib.get(tid)
        if not t:
            return
        self.track = t
        self._update_name()
        self.status.setText(f"{t['title']} • {fmt_time(t['duration'])}")

    def _on_checked(self):
        ids = self.picker.checked_ids()
        if ids and (not self.track or self.track["id"] not in ids):
            self.track = self.m.lib.get(ids[-1])
        self._update_name()
        self._update_mode()

    def _update_name(self):
        pl = self.plugin()
        ids = self.picker.checked_ids() if hasattr(self, "picker") else []
        t = self.m.lib.get(ids[0]) if len(ids) == 1 else self.track
        if t and pl:
            self.name_edit.setText(f"{t['title']} ({pl.suffix})")

    def open_with(self, pid, tid):
        self.select(pid)
        self.picker.refresh()
        self.picker.set_current(tid, check_only=True)
        self.set_track(tid)

    # ------------------------------------------------------------------ exécution
    def _update_mode(self):
        n = len(self.picker.checked_ids())
        single_copy = n <= 1 and self.mode_box.currentData() == "copy"
        self.name_edit.setEnabled(single_copy and not self._busy)
        replace = self.mode_box.currentData() == "replace"
        self.same_pl.setEnabled(not replace)
        if not (self._busy and self._job and len(self._job["ids"]) > 1):
            what = "Remplacer" if replace else "Appliquer"
            self.apply_btn.setText(f"{what} ({n} sons)" if n > 1 else
                                   ("Appliquer et remplacer" if replace else "Appliquer et enregistrer"))

    def preview(self):
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.stop()
            return
        self._start("preview")

    def apply(self):
        if self._busy and self._job and self._job["mode"] == "save" and len(self._job["ids"]) > 1:
            self._job["cancel"] = True  # le bouton sert d'« Arrêter » pendant un lot
            self.status.setText("Arrêt après le son en cours…")
            return
        self._start("save")

    def _start(self, mode):
        if self._busy:
            return
        pl = self.plugin()
        params = self.values()
        replace = mode == "save" and self.mode_box.currentData() == "replace"
        checked = [i for i in self.picker.checked_ids()
                   if Path(self.m.lib.get(i).get("path") or "").exists()]
        batch = mode == "save" and len(checked) > 1
        if mode == "save" and not checked:
            return self.m.toast("Coche au moins un son dans la liste")
        if batch:
            ids = checked
            what = "remplacer les originaux" if replace else "créer une copie de chacun"
            if QMessageBox.question(self, pl.name, f"Appliquer « {pl.name} » à {len(ids)} sons cochés et "
                                    f"{what} ?") != QMessageBox.Yes:
                return
        else:
            if mode == "save":
                self.track = self.m.lib.get(checked[0])
            if not self.track:
                return self.m.toast("Clique d'abord sur un son de la liste")
            if not Path(self.track.get("path", "")).exists():
                return self._fail("Fichier introuvable pour ce son")
            if replace and QMessageBox.question(
                    self, pl.name, f"Remplacer « {self.track['title']} » par sa version « {pl.suffix} » ?") \
                    != QMessageBox.Yes:
                return
            ids = [self.track["id"]]
        extra = {k: v for k, (kind, _w) in self.widgets.items() if kind == "track" for v in [params.get(k)]}
        for k, tid in extra.items():
            prm = next(x for x in pl.params if x["key"] == k)
            if not tid and prm.get("required", True):
                return self.m.toast(f"Choisis « {prm['label']} »")
        self._job = {"mode": mode, "pl": pl, "params": params, "ids": ids, "i": 0, "ok": 0, "fail": 0,
                     "replace": replace, "extra": extra, "extra_audio": {}, "cancel": False, "last": None}
        self._busy = True
        self._set_busy(True, "Chargement…")
        if batch:
            self.apply_btn.setEnabled(True)
            self.apply_btn.setText("Arrêter")
        self._load_extras()

    def _load_extras(self):
        job = self._job
        todo = [(k, tid) for k, tid in job["extra"].items() if tid and k not in job["extra_audio"]]
        if todo:
            self._extra_key, tid = todo[0]
            t = self.m.lib.get(tid)
            self.status.setText(f"Chargement de « {t['title']} »…")
            self.extra_loader.load(t["path"])
        else:
            self._next_item()

    def _on_extra_loaded(self, audio):
        self._job["extra_audio"][self._extra_key] = audio
        self._load_extras()

    def _next_item(self):
        job = self._job
        if job["cancel"] or job["i"] >= len(job["ids"]):
            return self._finish_job()
        t = self.m.lib.get(job["ids"][job["i"]])
        self._cur = t
        if len(job["ids"]) > 1:
            self.status.setText(f"{job['i'] + 1}/{len(job['ids'])} — {t['title'][:60]}")
        if self.audio is not None and self.audio_tid == t["id"]:
            self._run_item(self.audio)
        else:
            self._waiting = t["id"]
            self.loader.load(t["path"])

    def _on_loaded(self, audio):
        self.audio = audio
        self.audio_tid = getattr(self, "_waiting", None)
        if self._job and self._busy:
            self._run_item(audio)

    def _on_load_failed(self, msg):
        if self._job and len(self._job["ids"]) > 1:
            self._item_failed(f"illisible : {msg}")
        else:
            self._fail(f"Impossible de lire ce son : {msg}")

    def _run_item(self, full):
        job = self._job
        pl, mode, t = job["pl"], job["mode"], self._cur
        params = dict(job["params"])
        for k in job["extra"]:
            params[k] = job["extra_audio"].get(k)
        audio = full
        if mode == "preview":  # extrait pris vers le premier tiers (souvent le refrain)
            start = int(len(full) * 0.3)
            audio = full[start: start + dsp.SR * int(PREVIEW_SECONDS * 1.6)]

        def work():
            try:
                bpm = dsp.estimate_bpm(full)
                y = plug.run(pl, audio, params, bpm=bpm, progress=lambda f, m: self.progress_sig.emit(f, m))
                out = dict(pl.last_output)
                if mode == "preview":
                    dsp.write_wav(self._preview_file, y[: dsp.SR * PREVIEW_SECONDS])
                    self.done_sig.emit(None, "preview")
                else:
                    self.progress_sig.emit(1.0, "Enregistrement du fichier…")
                    res = self._replace(y, t, pl, out) if job["replace"] else self._store(y, t, pl, out)
                    self.done_sig.emit(res, "item")
            except Exception as e:
                self.failed_sig.emit(str(e))

        threading.Thread(target=work, daemon=True).start()

    def _new_file(self, pl, out, y):
        fmt = out.get("format") or dsp.created_ext()[1:]   # FLAC sans perte, sauf si le plugin choisit
        dest = MUSIC_DIR / f"Effet_{pl.id}_{uuid.uuid4().hex[:8]}.{fmt}"
        dsp.write_audio(dest, y, fmt, out.get("bitrate", 256))
        return dest

    def _store(self, y, t, pl, out):
        dest = self._new_file(pl, out, y)
        cover = ""
        if t.get("cover") and Path(t["cover"]).exists():
            cover = str(COVERS_DIR / f"plugin_{dest.stem}{Path(t['cover']).suffix}")
            Path(cover).write_bytes(Path(t["cover"]).read_bytes())
        suffix = out.get("suffix") or pl.suffix
        single = len(self._job["ids"]) == 1
        typed = self.name_edit.text().strip() if single else ""
        if typed == f"{t['title']} ({pl.suffix})":
            typed = ""  # nom proposé par défaut : on prend le libellé réel du plugin (ex. « FLAC »)
        name = typed or f"{t['title']} ({suffix})"
        new = self.m.lib.add_track(title=name, artist=t["artist"], album=t["album"], duration=len(y) / dsp.SR,
                                   path=str(dest), cover=cover, source="studio", source_id="", url="")
        n = 0
        if self.same_pl.isChecked():
            for p in self.m.lib.playlists:
                if t["id"] in p["tracks"]:
                    self.m.lib.add_to_playlist(p["id"], [new["id"]])
                    n += 1
        return new, n

    def _replace(self, y, t, pl, out):
        """Remplace le fichier du titre (même titre, mêmes playlists, mêmes likes)."""
        dest = self._new_file(pl, out, y)
        old = t.get("path", "")
        self.m.lib.update_track(t["id"], path=str(dest), duration=len(y) / dsp.SR)
        try:  # on ne supprime que les fichiers gérés par 4tafy (jamais tes fichiers personnels)
            if old and Path(old).resolve() != dest.resolve() and Path(old).resolve().is_relative_to(MUSIC_DIR.resolve()):
                Path(old).unlink(missing_ok=True)
        except OSError:
            pass  # fichier en cours de lecture : il sera simplement laissé de côté
        if self.audio_tid == t["id"]:
            self.audio, self.audio_tid = None, None
        return self.m.lib.get(t["id"]), -1

    def _on_progress(self, frac, msg):
        self.bar.setValue(int(frac * 1000))
        if msg and len(self._job["ids"]) == 1 if self._job else msg:
            self.status.setText(msg)

    def _on_done(self, result, kind):
        if kind == "preview":
            self._busy = False
            self._set_busy(False)
            self.status.setText("Aperçu prêt")
            if self.m.player.is_playing():
                self.m.player.toggle()
            self.out.setVolume(self.m.player.effective_volume())
            self.player.setSource(QUrl())
            self.player.setSource(QUrl.fromLocalFile(str(self._preview_file)))
            self.player.play()
            return
        job = self._job
        job["ok"] += 1
        job["last"] = result
        job["i"] += 1
        self.m.schedule_refresh()
        self._next_item()

    def _item_failed(self, msg):
        job = self._job
        job["fail"] += 1
        job["i"] += 1
        self.m.toast(f"Son ignoré ({self._cur['title'][:30]}) : {msg[:70]}")
        self._next_item()

    def _on_failed(self, msg):
        if self._job and len(self._job["ids"]) > 1:
            self._item_failed(msg)
        else:
            self._fail(f"L'effet n'a pas pu être appliqué : {msg}")

    def _finish_job(self):
        job = self._job
        self._busy = False
        self._set_busy(False)
        self._update_mode()
        n = len(job["ids"])
        if n == 1 and job["last"]:
            new, k = job["last"]
            if k == -1:
                msg = f"« {new['title']} » remplacé par sa version {job['pl'].suffix}"
            else:
                msg = f"« {new['title']} » ajouté" + (f" (et à {k} playlist(s))" if k else "")
        else:
            verb = "remplacé(s)" if job["replace"] else "créé(s)"
            msg = f"{job['pl'].name} : {job['ok']} son(s) {verb}" + (f", {job['fail']} ignoré(s)" if job["fail"] else "") \
                + (" — arrêté en cours de route" if job["cancel"] else "")
        self.status.setText(msg)
        self.m.toast(msg)
        self.m.schedule_refresh()

    def _fail(self, msg):
        self._busy = False
        self._set_busy(False)
        self._update_mode()
        self.status.setText(msg)
        self.m.toast(msg)

    def _set_busy(self, on, text=""):
        self.bar.setVisible(on)
        self.bar.setValue(0)
        for w in (self.preview_btn, self.apply_btn, self.reset_btn):
            w.setEnabled(not on)
        if text:
            self.status.setText(text)

    def _sync_preview_btn(self):
        playing = self.player.playbackState() == QMediaPlayer.PlayingState
        self.preview_btn.setText("  Arrêter l'aperçu" if playing else f"  Écouter un aperçu ({PREVIEW_SECONDS} s)")
        c = self.m.settings.colors
        self.preview_btn.setIcon(gfx.icon("pause" if playing else "play", c["text"]))

    def pause(self):
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()

    def apply_theme(self):
        self._sync_preview_btn()
        self._render_cards()

    def shutdown(self):
        for pid in list(self.panel_widgets):
            self._stop_panel(pid)
        self.player.stop()
        self.player.setSource(QUrl())
        try:
            self._preview_file.unlink(missing_ok=True)
        except OSError:
            pass

