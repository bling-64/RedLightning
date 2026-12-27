"""USB-Zugriff unter Windows ueber hid.dll (gleiche Funktionen wie usb_linux.py)."""
import ctypes as C
import time
from ctypes import wintypes as W

hid = C.WinDLL("hid", use_last_error=True)
setup = C.WinDLL("setupapi", use_last_error=True)
kernel = C.WinDLL("kernel32", use_last_error=True)

UNGUELTIG = C.c_void_p(-1).value
IO_LAEUFT = 997


class GUID(C.Structure):
    _fields_ = [("a", W.DWORD), ("b", W.WORD), ("c", W.WORD), ("d", C.c_ubyte * 8)]


class Schnittstelle(C.Structure):
    _fields_ = [("groesse", W.DWORD), ("guid", GUID), ("flags", W.DWORD), ("res", C.c_void_p)]


class Detail(C.Structure):
    _fields_ = [("groesse", W.DWORD), ("pfad", W.WCHAR * 512)]


class Caps(C.Structure):
    _fields_ = [("usage", W.USHORT), ("seite", W.USHORT), ("ein", W.USHORT), ("aus", W.USHORT),
                ("feature", W.USHORT), ("res", W.USHORT * 17), ("rest", W.USHORT * 10)]


class Overlapped(C.Structure):
    _fields_ = [("a", C.c_void_p), ("b", C.c_void_p), ("c", W.DWORD), ("d", W.DWORD), ("ereignis", C.c_void_p)]


P = C.c_void_p
hid.HidD_GetHidGuid.argtypes = [P]
hid.HidD_GetPreparsedData.argtypes = [P, P]
hid.HidD_FreePreparsedData.argtypes = [P]
hid.HidP_GetCaps.argtypes = [P, P]
hid.HidD_SetFeature.argtypes = [P, P, W.ULONG]
hid.HidD_GetFeature.argtypes = [P, P, W.ULONG]
setup.SetupDiGetClassDevsW.restype = P
setup.SetupDiGetClassDevsW.argtypes = [P, P, P, W.DWORD]
setup.SetupDiEnumDeviceInterfaces.argtypes = [P, P, P, W.DWORD, P]
setup.SetupDiGetDeviceInterfaceDetailW.argtypes = [P, P, P, W.DWORD, P, P]
setup.SetupDiDestroyDeviceInfoList.argtypes = [P]
kernel.CreateFileW.restype = P
kernel.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, P, W.DWORD, W.DWORD, P]
kernel.CreateEventW.restype = P
kernel.CreateEventW.argtypes = [P, W.BOOL, W.BOOL, W.LPCWSTR]
kernel.CloseHandle.argtypes = [P]
kernel.CancelIo.argtypes = [P]
kernel.WaitForSingleObject.argtypes = [P, W.DWORD]
kernel.GetOverlappedResult.argtypes = [P, P, P, W.BOOL]
kernel.ReadFile.argtypes = [P, P, W.DWORD, P, P]
kernel.WriteFile.argtypes = [P, P, W.DWORD, P, P]


def _oeffnen(pfad):
    return kernel.CreateFileW(pfad, 0xC0000000, 3, None, 3, 0x40000000, None)


def _alle_pfade():
    guid = GUID()
    hid.HidD_GetHidGuid(C.byref(guid))
    liste = setup.SetupDiGetClassDevsW(C.byref(guid), None, None, 0x12)
    pfade = []
    s = Schnittstelle()
    s.groesse = C.sizeof(s)
    while setup.SetupDiEnumDeviceInterfaces(liste, None, C.byref(guid), len(pfade), C.byref(s)):
        d = Detail()
        d.groesse = 8 if C.sizeof(P) == 8 else 6
        setup.SetupDiGetDeviceInterfaceDetailW(liste, C.byref(s), C.byref(d), C.sizeof(d), None, None)
        pfade.append(d.pfad)
    setup.SetupDiDestroyDeviceInfoList(liste)
    return pfade


def finde(vid, pid, report_id):
    """Sucht den Hersteller-Kanal (Bereich 0xFF02, Usage 2). Rueckgabe: Pfad oder None."""
    for pfad in _alle_pfade():
        if f"vid_{vid:04x}&pid_{pid:04x}" not in pfad.lower():
            continue
        handle = _oeffnen(pfad)
        if handle == UNGUELTIG:
            continue
        daten = P()
        caps = Caps()
        if hid.HidD_GetPreparsedData(handle, C.byref(daten)):
            hid.HidP_GetCaps(daten, C.byref(caps))
            hid.HidD_FreePreparsedData(daten)
        kernel.CloseHandle(handle)
        if caps.seite == 0xFF02 and caps.usage == 2:
            return pfad
    return None


class Geraet:
    def __init__(self, pfad):
        self.handle = _oeffnen(pfad)
        if self.handle == UNGUELTIG:
            raise C.WinError(C.get_last_error())

    def schliessen(self):
        kernel.CloseHandle(self.handle)

    def _uebertragen(self, funktion, puffer, timeout):
        """Startet Lesen/Schreiben und wartet hoechstens timeout Sekunden."""
        o = Overlapped()
        o.ereignis = kernel.CreateEventW(None, True, False, None)
        anzahl = W.DWORD()
        try:
            if not funktion(self.handle, puffer, len(puffer), None, C.byref(o)):
                if C.get_last_error() != IO_LAEUFT:
                    raise C.WinError(C.get_last_error())
            if kernel.WaitForSingleObject(o.ereignis, int(timeout * 1000)) != 0:
                kernel.CancelIo(self.handle)
                # abwarten, bis Windows den Puffer wirklich losgelassen hat
                kernel.GetOverlappedResult(self.handle, C.byref(o), C.byref(anzahl), True)
                return None
            if not kernel.GetOverlappedResult(self.handle, C.byref(o), C.byref(anzahl), False):
                raise C.WinError(C.get_last_error())
            return bytes(puffer)
        finally:
            kernel.CloseHandle(o.ereignis)

    def schreiben(self, daten):
        puffer = (C.c_ubyte * len(daten))(*daten)
        if self._uebertragen(kernel.WriteFile, puffer, 1) is None:
            raise OSError("Schreiben hat zu lange gedauert")

    def lesen(self, report_id, laenge, timeout):
        ende = time.monotonic() + timeout
        while True:
            rest = ende - time.monotonic()
            if rest <= 0:
                return None
            paket = self._uebertragen(kernel.ReadFile, (C.c_ubyte * laenge)(), rest)
            if paket is None:
                return None
            if paket[0] == report_id:
                return paket

    def feature_setzen(self, daten):
        puffer = (C.c_ubyte * len(daten))(*daten)
        if not hid.HidD_SetFeature(self.handle, puffer, len(daten)):
            raise C.WinError(C.get_last_error())

    def feature_holen(self, report_id, laenge):
        puffer = (C.c_ubyte * laenge)()
        puffer[0] = report_id
        if not hid.HidD_GetFeature(self.handle, puffer, laenge):
            raise C.WinError(C.get_last_error())
        return bytes(puffer)
