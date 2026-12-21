"""4TAFY DANS WINDOWS : le son en cours apparaît dans le panneau multimédia de Windows (au-dessus du volume, quand
on appuie sur une touche de volume, et sur l'écran de verrouillage) avec pochette, titre, artiste et progression.
Les touches multimédia du clavier (lecture / pause, suivant, précédent) et les boutons d'un casque Bluetooth
pilotent 4tafy même quand sa fenêtre est cachée ou réduite.

API Windows « System Media Transport Controls » (SMTC) appelée directement avec ctypes : aucun paquet en plus.
Ordre des méthodes et identifiants (IID) relevés dans le SDK Windows 10.0.26100 (winrt/windows.media.h,
um/systemmediatransportcontrolsinterop.h). Index 0-5 de chaque vtable = IUnknown + IInspectable."""
import ctypes
from ctypes import wintypes as wt

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, Signal

from . import graphics as gfx
from .taskbar import GUID

_combase = ctypes.windll.combase
_shlwapi = ctypes.windll.shlwapi
_shcore = ctypes.windll.shcore

IID_IUNKNOWN = GUID.of("00000000-0000-0000-c000-000000000046")
IID_IAGILE = GUID.of("94ea2b94-e9cc-49e0-c0ff-ee64ca8f5b90")
IID_INTEROP = GUID.of("ddb0472d-c911-4a1f-86d9-dc3d71a95f5a")        # ISystemMediaTransportControlsInterop
IID_SMTC = GUID.of("99fa3ff4-1742-42a6-902e-087d41f965ec")           # ISystemMediaTransportControls
IID_SMTC2 = GUID.of("ea98d2f6-7f3c-4af2-a586-72889808efb1")          # ISystemMediaTransportControls2
IID_MUSIC2 = GUID.of("00368462-97d3-44b9-b00f-008afcefaf18")         # IMusicDisplayProperties2
IID_TIMELINE = GUID.of("5125316a-c3a2-475b-8507-93534dc88f15")       # ISystemMediaTransportControlsTimelineProperties
IID_STREAM = GUID.of("905a0fe1-bc53-11df-8c49-001e4fc686da")         # IRandomAccessStream
IID_STREAMREF_STATICS = GUID.of("857309dc-3fbf-4e7d-986f-ef3b1a07a964")
IID_ON_BUTTON = GUID.of("0557e996-7b23-5bae-aa81-ea0d671143a4")      # TypedEventHandler<SMTC, ButtonPressedEventArgs>
IID_ON_SEEK = GUID.of("44e34f15-bdc0-50a7-ace4-39e91fb753f1")        # TypedEventHandler<SMTC, PositionChangeRequested…>

# index dans les vtables
SMTC_PUT_STATUS, SMTC_GET_UPDATER, SMTC_PUT_ENABLED = 7, 8, 11
SMTC_PUT_PLAY, SMTC_PUT_PAUSE, SMTC_PUT_PREV, SMTC_PUT_NEXT = 13, 17, 25, 27
SMTC_ADD_BUTTON, SMTC_REMOVE_BUTTON = 32, 33
SMTC2_UPDATE_TIMELINE, SMTC2_ADD_SEEK, SMTC2_REMOVE_SEEK = 12, 13, 14
UPD_PUT_TYPE, UPD_PUT_THUMB, UPD_GET_MUSIC, UPD_CLEAR, UPD_UPDATE = 7, 11, 12, 16, 17
MUSIC_PUT_TITLE, MUSIC_PUT_ARTIST, MUSIC2_PUT_ALBUM = 7, 11, 7
TL_PUT_START, TL_PUT_END, TL_PUT_MINSEEK, TL_PUT_MAXSEEK, TL_PUT_POS = 7, 9, 11, 13, 15
ARGS_GET = 6                         # get_Button / get_RequestedPlaybackPosition
STREAMREF_FROM_STREAM = 8

CLOSED, STOPPED, PLAYING, PAUSED = 0, 2, 3, 4                          # MediaPlaybackStatus
MUSIC = 1                                                             # MediaPlaybackType
BTN_PLAY, BTN_PAUSE, BTN_STOP, BTN_NEXT, BTN_PREVIOUS = 0, 1, 2, 6, 7  # SystemMediaTransportControlsButton
TICKS_PER_MS = 10_000                                                 # TimeSpan = unités de 100 ns
S_OK, E_NOINTERFACE = 0, -2147467262
RPC_E_CHANGED_MODE = -2147417850


def _method(ptr, index, *argtypes):
    """Méthode n° index de l'objet COM ptr ; lève OSError si Windows renvoie une erreur (HRESULT)."""
    vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)(vtbl[index])
    return lambda *args: fn(ptr, *args)


def _release(ptr):
    if ptr:
        vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])(ptr)


def _query(ptr, iid):
    out = ctypes.c_void_p()
    _method(ptr, 0, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(iid), ctypes.byref(out))
    return out.value


class _HString:
    """Chaîne Windows Runtime (HSTRING), libérée à la sortie du bloc « with »."""

    def __init__(self, text):
        self.h = ctypes.c_void_p()
        units = len(text.encode("utf-16-le")) // 2      # longueur en UTF-16 (emojis = 2 unités)
        _combase.WindowsCreateString(ctypes.c_wchar_p(text), ctypes.c_uint32(units), ctypes.byref(self.h))

    def __enter__(self):
        return self.h

    def __exit__(self, *_):
        _combase.WindowsDeleteString(self.h)


def _factory(class_name, iid):
    out = ctypes.c_void_p()
    with _HString(class_name) as h:
        hr = _combase.RoGetActivationFactory(h, ctypes.byref(iid), ctypes.byref(out))
    if hr != S_OK:
        raise ctypes.WinError(hr)
    return out.value


def _activate(class_name, iid):
    inspectable = ctypes.c_void_p()
    with _HString(class_name) as h:
        hr = _combase.RoActivateInstance(h, ctypes.byref(inspectable))
    if hr != S_OK:
        raise ctypes.WinError(hr)
    try:
        return _query(inspectable.value, iid)
    finally:
        _release(inspectable.value)


def _put_text(ptr, index, text):
    with _HString(text or "") as h:
        _method(ptr, index, ctypes.c_void_p)(h)


class _EventHandler:
    """Petit objet COM (IUnknown + Invoke) que Windows appelle à chaque événement. Déclaré « agile » : Windows
    l'appelle directement depuis son propre fil ; on ne fait qu'y émettre un signal Qt (rejoué dans l'interface)."""

    def __init__(self, iid, on_invoke):
        self.iid_bytes = bytes(iid)
        self.on_invoke = on_invoke
        qi = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))
        ref = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)
        inv = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
        self._fns = (qi(self._qi), ref(lambda _this: 1), ref(lambda _this: 1), inv(self._invoke))
        self._vtbl = (ctypes.c_void_p * 4)(*[ctypes.cast(f, ctypes.c_void_p) for f in self._fns])
        self._obj = (ctypes.c_void_p * 1)(ctypes.cast(self._vtbl, ctypes.c_void_p))
        self.ptr = ctypes.cast(self._obj, ctypes.c_void_p).value   # vit aussi longtemps que cet objet Python

    def _qi(self, _this, riid, out):
        if bytes(riid.contents) in (self.iid_bytes, bytes(IID_IUNKNOWN), bytes(IID_IAGILE)):
            out[0] = self.ptr
            return S_OK
        out[0] = None
        return E_NOINTERFACE

    def _invoke(self, _this, _sender, args):
        self.on_invoke(args)
        return S_OK


class WindowsMedia(QObject):
    """Relie le lecteur de 4tafy aux contrôles multimédia de Windows. À créer une fois la fenêtre affichée."""
    _button = Signal(int)
    _seek = Signal(int)          # ms
    TIMELINE_EVERY_MS = 5000     # Windows fait avancer la barre tout seul entre deux mises à jour

    def __init__(self, main):
        super().__init__(main)
        self.m = main
        hr = _combase.RoInitialize(0)
        if hr < 0 and hr != RPC_E_CHANGED_MODE:
            raise ctypes.WinError(hr)
        interop = _factory("Windows.Media.SystemMediaTransportControls", IID_INTEROP)
        smtc = ctypes.c_void_p()
        try:
            _method(interop, 6, wt.HWND, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(
                wt.HWND(int(main.winId())), ctypes.byref(IID_SMTC), ctypes.byref(smtc))
        finally:
            _release(interop)
        self.smtc = smtc.value
        self.smtc2 = _query(self.smtc, IID_SMTC2)
        updater = ctypes.c_void_p()
        _method(self.smtc, SMTC_GET_UPDATER, ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(updater))
        self.updater = updater.value
        self.streamref = _factory("Windows.Storage.Streams.RandomAccessStreamReference", IID_STREAMREF_STATICS)
        for index in (SMTC_PUT_ENABLED, SMTC_PUT_PLAY, SMTC_PUT_PAUSE, SMTC_PUT_PREV, SMTC_PUT_NEXT):
            _method(self.smtc, index, ctypes.c_ubyte)(1)

        self._on_button = _EventHandler(IID_ON_BUTTON, self._button_native)
        self._on_seek = _EventHandler(IID_ON_SEEK, self._seek_native)
        self._button_token, self._seek_token = ctypes.c_int64(), ctypes.c_int64()
        _method(self.smtc, SMTC_ADD_BUTTON, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int64))(
            self._on_button.ptr, ctypes.byref(self._button_token))
        _method(self.smtc2, SMTC2_ADD_SEEK, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int64))(
            self._on_seek.ptr, ctypes.byref(self._seek_token))
        self._button.connect(self._do_button)
        self._seek.connect(self._do_seek)

        self._last_pos = 0
        self._last_sent = -10 ** 9
        p = main.player
        p.track_changed.connect(self._show_track)
        p.playing_changed.connect(self._show_status)
        p.duration_changed.connect(lambda _ms: self._send_timeline())
        p.position_changed.connect(self._on_position)
        self._show_track(p.current)
        self._show_status(p.is_playing())

    # ------------------------------------------------------------------ événements Windows (autre fil)
    def _button_native(self, args):
        button = ctypes.c_int()
        _method(args, ARGS_GET, ctypes.POINTER(ctypes.c_int))(ctypes.byref(button))
        self._button.emit(button.value)

    def _seek_native(self, args):
        ticks = ctypes.c_int64()
        _method(args, ARGS_GET, ctypes.POINTER(ctypes.c_int64))(ctypes.byref(ticks))
        self._seek.emit(int(ticks.value // TICKS_PER_MS))

    # ------------------------------------------------------------------ actions dans 4tafy
    def _do_button(self, button):
        m, p = self.m, self.m.player
        if button == BTN_PLAY and not p.is_playing():
            m.toggle_play()
        elif button in (BTN_PAUSE, BTN_STOP) and p.is_playing():
            p.toggle()
        elif button == BTN_NEXT:
            p.next()
        elif button == BTN_PREVIOUS:
            p.prev()

    def _do_seek(self, ms):
        self.m.player.seek(ms)
        self._send_timeline()

    # ------------------------------------------------------------------ ce que Windows affiche
    def _show_track(self, track):
        upd = self.updater
        if not track:
            _method(upd, UPD_CLEAR)()
            _method(upd, UPD_UPDATE)()
            return
        _method(upd, UPD_PUT_TYPE, ctypes.c_int)(MUSIC)
        music = ctypes.c_void_p()
        _method(upd, UPD_GET_MUSIC, ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(music))
        try:
            _put_text(music.value, MUSIC_PUT_TITLE, track["title"])
            _put_text(music.value, MUSIC_PUT_ARTIST, track["artist"])
            music2 = _query(music.value, IID_MUSIC2)
            try:
                _put_text(music2, MUSIC2_PUT_ALBUM, track.get("album", ""))
            finally:
                _release(music2)
        finally:
            _release(music.value)
        self._set_thumbnail(track)
        _method(upd, UPD_UPDATE)()
        self._last_pos = 0
        self._send_timeline()

    def _set_thumbnail(self, track):
        """Pochette (ou pochette générée) → PNG en mémoire → flux Windows Runtime."""
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QIODevice.WriteOnly)
        gfx.track_cover(track, 300, 0).save(buf, "PNG")
        buf.close()
        raw = bytes(data)
        _shlwapi.SHCreateMemStream.restype = ctypes.c_void_p
        istream = _shlwapi.SHCreateMemStream(ctypes.c_char_p(raw), ctypes.c_uint(len(raw)))
        if not istream:
            raise MemoryError("SHCreateMemStream")
        stream, ref = ctypes.c_void_p(), ctypes.c_void_p()
        try:
            hr = _shcore.CreateRandomAccessStreamOverStream(ctypes.c_void_p(istream), 0, ctypes.byref(IID_STREAM),
                                                            ctypes.byref(stream))
            if hr != S_OK:
                raise ctypes.WinError(hr)
            _method(self.streamref, STREAMREF_FROM_STREAM, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(
                stream, ctypes.byref(ref))
            _method(self.updater, UPD_PUT_THUMB, ctypes.c_void_p)(ref)
        finally:
            _release(ref.value)
            _release(stream.value)
            _release(istream)

    def _show_status(self, playing):
        status = PLAYING if playing else (PAUSED if self.m.player.current else STOPPED)
        _method(self.smtc, SMTC_PUT_STATUS, ctypes.c_int)(status)
        self._send_timeline()

    def _on_position(self, ms):
        jumped = abs(ms - self._last_pos) > 1500        # seek dans 4tafy
        self._last_pos = ms
        if jumped or ms - self._last_sent >= self.TIMELINE_EVERY_MS or ms < self._last_sent:
            self._send_timeline()

    def _send_timeline(self):
        p = self.m.player
        duration = p.mp.duration() if p.current else 0
        pos = p.mp.position() if p.current else 0
        props = _activate("Windows.Media.SystemMediaTransportControlsTimelineProperties", IID_TIMELINE)
        try:
            for index, ms in ((TL_PUT_START, 0), (TL_PUT_END, duration), (TL_PUT_MINSEEK, 0),
                              (TL_PUT_MAXSEEK, duration), (TL_PUT_POS, min(pos, duration))):
                _method(props, index, ctypes.c_int64)(ms * TICKS_PER_MS)
            _method(self.smtc2, SMTC2_UPDATE_TIMELINE, ctypes.c_void_p)(props)
        finally:
            _release(props)
        self._last_sent = pos

    # ------------------------------------------------------------------ fermeture
    def close(self):
        """4tafy se ferme : Windows retire la carte du panneau multimédia."""
        _method(self.smtc, SMTC_REMOVE_BUTTON, ctypes.c_int64)(self._button_token)
        _method(self.smtc2, SMTC2_REMOVE_SEEK, ctypes.c_int64)(self._seek_token)
        _method(self.smtc, SMTC_PUT_STATUS, ctypes.c_int)(CLOSED)
        _method(self.updater, UPD_CLEAR)()
        _method(self.updater, UPD_UPDATE)()
        for ptr in (self.streamref, self.updater, self.smtc2, self.smtc):
            _release(ptr)
        self.smtc = self.smtc2 = self.updater = self.streamref = None
