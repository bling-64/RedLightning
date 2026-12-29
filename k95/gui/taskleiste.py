"""Windows-Taskleiste: eigener Name, und was beim Anheften des offenen Fensters gespeichert wird.

Ohne diese Angaben heftet Windows nur Python an, ohne Symbol und ohne den Client.
"""
import ctypes
import os
import sys
import uuid

APP_NAME = "RedLightning.K95Client"      # steht auch in der Verknuepfung
PROJEKT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Nummern der Angaben laut Windows (propkey.h)
STARTBEFEHL, SYMBOL, ANZEIGENAME, KENNUNG = 2, 3, 4, 5
TEXT = 31                                # Art des Werts: Text


def _guid(wort):
    return (ctypes.c_ubyte * 16)(*uuid.UUID(wort).bytes_le)


class Schluessel(ctypes.Structure):
    _fields_ = [("gruppe", ctypes.c_ubyte * 16), ("nummer", ctypes.c_ulong)]


class Wert(ctypes.Structure):
    _fields_ = [("art", ctypes.c_ushort), ("leer", ctypes.c_ushort * 3), ("text", ctypes.c_wchar_p),
                ("rest", ctypes.c_void_p)]


def angaben():
    python = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return {STARTBEFEHL: f'"{python}" "{os.path.join(PROJEKT, "k95-client.pyw")}"',
            SYMBOL: os.path.join(PROJEKT, "k95.ico") + ",0",
            ANZEIGENAME: "K95-Client",
            KENNUNG: APP_NAME}


def anmelden():
    """Vor dem ersten Fenster aufrufen."""
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(APP_NAME))


def fenster_beschreiben(fenster_nummer):
    """Haengt die Angaben an das Fenster. Klappt es nicht, startet der Client trotzdem."""
    ablage = ctypes.c_void_p()
    fehler = ctypes.windll.shell32.SHGetPropertyStoreForWindow(
        ctypes.c_void_p(fenster_nummer), _guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), ctypes.byref(ablage))
    if fehler:
        return False
    # Funktionstabelle von IPropertyStore: 2 = Release, 6 = SetValue
    tabelle = ctypes.cast(ablage, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    setzen = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(tabelle[6])
    freigeben = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(tabelle[2])
    gruppe = _guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3")
    ergebnisse = [setzen(ablage, ctypes.byref(Schluessel(gruppe, nummer)), ctypes.byref(Wert(art=TEXT, text=wort)))
                  for nummer, wort in angaben().items()]
    freigeben(ablage)
    return not any(ergebnisse)
