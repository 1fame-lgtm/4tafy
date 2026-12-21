"""Boutons dans l'aperçu de la barre des tâches Windows (comme Spotify) :
quand on survole l'icône de 4tafy, on peut liker, revenir, lire/mettre en pause et passer au suivant.

Utilise l'interface Windows ITaskbarList3 (ThumbBarAddButtons) via ctypes — aucune dépendance.
Sous macOS / Linux, ce module ne fait rien.
"""
import ctypes
import sys
import uuid
from ctypes import wintypes as wt

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter

from . import graphics as gfx

LIKE, PREV, PLAY, NEXT = 1, 2, 3, 4
WM_COMMAND = 0x0111
THBN_CLICKED = 0x1800
THB_ICON, THB_TOOLTIP, THB_FLAGS = 0x2, 0x4, 0x8
THBF_ENABLED, THBF_DISABLED = 0x0, 0x1


class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort), ("Data3", ctypes.c_ushort),
                ("Data4", ctypes.c_ubyte * 8)]

    @classmethod
    def of(cls, text):
        u = uuid.UUID(text)
        g = cls()
        g.Data1, g.Data2, g.Data3 = u.fields[0], u.fields[1], u.fields[2]
        for i, b in enumerate(u.bytes[8:]):
            g.Data4[i] = b
        return g


class THUMBBUTTON(ctypes.Structure):
    _fields_ = [("dwMask", wt.DWORD), ("iId", wt.UINT), ("iBitmap", wt.UINT), ("hIcon", wt.HICON),
                ("szTip", wt.WCHAR * 260), ("dwFlags", wt.DWORD)]


CLSID_TaskbarList = "56FDF344-FD6D-11d0-958A-006097C9A090"
IID_ITaskbarList3 = "ea1afb91-9e28-4b86-90e9-9e9f8a5eefaf"
# position des méthodes dans la table virtuelle d'ITaskbarList3
HR_INIT, THUMB_ADD, THUMB_UPDATE, SET_TOOLTIP = 3, 15, 16, 19


class TaskbarButtons:
    def __init__(self, window, on_click):
        self.ok = sys.platform == "win32"
        self.window = window
        self.on_click = on_click
        self.added = False
        self.ptr = None
        self.state = {"playing": False, "liked": False, "enabled": False}
        self._icons = {}
        if not self.ok:
            return
        self.user32 = ctypes.windll.user32
        self.msg_created = self.user32.RegisterWindowMessageW("TaskbarButtonCreated")
        try:
            ole32 = ctypes.windll.ole32
            ole32.CoInitialize(None)  # déjà fait par Qt en général : sans effet dans ce cas
            ptr = ctypes.c_void_p()
            hr = ole32.CoCreateInstance(ctypes.byref(GUID.of(CLSID_TaskbarList)), None, 1,
                                        ctypes.byref(GUID.of(IID_ITaskbarList3)), ctypes.byref(ptr))
            if hr != 0 or not ptr.value:
                raise OSError(f"CoCreateInstance 0x{hr & 0xFFFFFFFF:08x}")
            self.ptr = ptr
            self._call(HR_INIT, [])
        except Exception:
            self.ok = False

    # ------------------------------------------------------------------ COM
    def _call(self, index, args, argtypes=()):
        vtbl = ctypes.cast(self.ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtbl[index])
        return fn(self.ptr, *args)

    @property
    def hwnd(self):
        return int(self.window.winId())

    # ------------------------------------------------------------------ icônes
    def _hicon(self, name, color="#ffffff"):
        key = (name, color)
        if key not in self._icons:
            size = 32  # Windows réduit proprement à 16/20/24 px selon l'échelle d'affichage
            img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
            img.fill(Qt.transparent)
            p = QPainter(img)
            gfx.icon(name, color, size).paint(p, 0, 0, size, size)
            p.end()
            self._icons[key] = img.toHICON()
        return self._icons[key]

    def _buttons(self):
        s = self.state
        enabled = THBF_ENABLED if s["enabled"] else THBF_DISABLED
        spec = [
            (LIKE, "heart_full" if s["liked"] else "heart", "Retirer des titres likés" if s["liked"] else "J'aime"),
            (PREV, "prev", "Précédent"),
            (PLAY, "pause" if s["playing"] else "play", "Pause" if s["playing"] else "Lecture"),
            (NEXT, "next", "Suivant"),
        ]
        arr = (THUMBBUTTON * len(spec))()
        for b, (bid, icon, tip) in zip(arr, spec):
            b.dwMask = THB_ICON | THB_TOOLTIP | THB_FLAGS
            b.iId = bid
            b.hIcon = self._hicon(icon, "#ff6b81" if (bid == LIKE and s["liked"]) else "#ffffff")
            b.szTip = tip
            b.dwFlags = THBF_ENABLED if bid == PLAY else enabled
        return arr

    # ------------------------------------------------------------------ API
    def native_event(self, msg):
        """À appeler depuis nativeEvent de la fenêtre. Renvoie True si le message a été traité."""
        if not self.ok:
            return False
        if msg.message == self.msg_created:
            self.added = False
            self._add()
            return False
        if msg.message == WM_COMMAND and (msg.wParam >> 16) & 0xFFFF == THBN_CLICKED:
            self.on_click(msg.wParam & 0xFFFF)
            return True
        return False

    def _add(self):
        if not self.ok or self.added:
            return
        arr = self._buttons()
        hr = self._call(THUMB_ADD, [wt.HWND(self.hwnd), wt.UINT(len(arr)), arr],
                        (wt.HWND, wt.UINT, ctypes.POINTER(THUMBBUTTON)))
        self.added = hr == 0

    def update(self, playing=None, liked=None, enabled=None):
        changed = False
        for k, v in (("playing", playing), ("liked", liked), ("enabled", enabled)):
            if v is not None and self.state[k] != v:
                self.state[k] = v
                changed = True
        if self.ok and self.added and changed:
            arr = self._buttons()
            self._call(THUMB_UPDATE, [wt.HWND(self.hwnd), wt.UINT(len(arr)), arr],
                       (wt.HWND, wt.UINT, ctypes.POINTER(THUMBBUTTON)))

    def set_tooltip(self, text):
        """Texte affiché au survol de l'aperçu (titre en cours)."""
        if self.ok:
            self._call(SET_TOOLTIP, [wt.HWND(self.hwnd), ctypes.c_wchar_p(text)], (wt.HWND, ctypes.c_wchar_p))
