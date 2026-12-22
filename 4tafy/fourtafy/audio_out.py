"""Sortie du son : l'appareil choisi dans Personnaliser (casque, enceintes, câble virtuel…).

Le lecteur principal, le Studio et les plugins « en direct » passent tous par output_device().
"" = la sortie par défaut de Windows (on suit ses changements)."""
from PySide6.QtCore import QObject, Signal
from PySide6.QtMultimedia import QMediaDevices


class _Notifier(QObject):
    changed = Signal()          # l'appareil de sortie à utiliser a changé
    unplugged = Signal(str)     # l'appareil utilisé a disparu (casque débranché…)


notifier = _Notifier()
_wanted = ""                    # identifiant (hex) de l'appareil choisi, "" = défaut
_devices = None                 # QMediaDevices (surveille les branchements)
_last_used = ""


def device_id(dev):
    return bytes(dev.id()).hex()


def outputs():
    return list(QMediaDevices.audioOutputs())


def output_device():
    """Appareil à utiliser maintenant (l'appareil choisi s'il est branché, sinon la sortie par défaut)."""
    if _wanted:
        for d in QMediaDevices.audioOutputs():
            if device_id(d) == _wanted:
                return d
    return QMediaDevices.defaultAudioOutput()


def set_wanted(dev_id):
    global _wanted
    _wanted = dev_id or ""
    _remember()
    notifier.changed.emit()


def _remember():
    global _last_used
    _last_used = device_id(output_device())


def bind(audio_output):
    """Branche un QAudioOutput (lecteur Qt) sur la sortie choisie, et le garde à jour."""
    audio_output.setDevice(output_device())

    def update():
        try:
            audio_output.setDevice(output_device())
        except RuntimeError:  # objet Qt déjà détruit (plugin arrêté…)
            notifier.changed.disconnect(update)

    notifier.changed.connect(update)


def watch():
    """À appeler une fois l'application Qt créée : suit les branchements / débranchements."""
    global _devices
    if _devices is not None:
        return
    _devices = QMediaDevices()
    _remember()

    def on_change():
        global _last_used
        before = _last_used
        still_there = any(device_id(d) == before for d in QMediaDevices.audioOutputs())
        now = device_id(output_device())
        if not still_there:
            notifier.unplugged.emit(before)
        if now != before:
            _last_used = now
            notifier.changed.emit()

    _devices.audioOutputsChanged.connect(on_change)


def read_pcm(decoder):
    """Octets du prochain bloc décodé (vides si Qt annonce un bloc puis n'en donne pas, ce qui arrive en fin de fichier)."""
    data = decoder.read().constData()
    return bytes(data) if data is not None else b""
