"""USB-Zugriff unter Linux ueber /dev/hidraw* (im Kernel eingebaut, keine Zusatzpakete)."""
import fcntl
import glob
import os
import select
import time


def _ioctl_nummer(befehl, laenge):
    # entspricht _IOC(READ|WRITE, 'H', befehl, laenge) aus <linux/hidraw.h>
    return (3 << 30) | (laenge << 16) | (ord("H") << 8) | befehl


def finde(vid, pid, report_id):
    """Sucht die Schnittstelle, die unsere Report-ID kennt. Rueckgabe: Pfad oder None."""
    gesucht = f":{vid:08X}:{pid:08X}"
    for ordner in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        try:
            with open(ordner + "/device/uevent") as datei:
                uevent = datei.read().upper()
            with open(ordner + "/device/report_descriptor", "rb") as datei:
                beschreibung = datei.read()
        except OSError:
            continue
        # 06 02 FF = Hersteller-Bereich 0xFF02, 85 xx = Report-ID xx
        passt = b"\x06\x02\xff" in beschreibung and bytes([0x85, report_id]) in beschreibung
        if gesucht in uevent and passt:
            return "/dev/" + os.path.basename(ordner)
    return None


class Geraet:
    def __init__(self, pfad):
        self.fd = os.open(pfad, os.O_RDWR | os.O_NONBLOCK)

    def schliessen(self):
        os.close(self.fd)

    def schreiben(self, daten):
        os.write(self.fd, daten)

    def lesen(self, report_id, laenge, timeout):
        """Wartet auf ein Paket mit unserer Report-ID. None = Zeit abgelaufen."""
        ende = time.monotonic() + timeout
        while True:
            rest = ende - time.monotonic()
            if rest <= 0:
                return None
            bereit, _, _ = select.select([self.fd], [], [], rest)
            if not bereit:
                return None
            paket = os.read(self.fd, 1024)
            # Ueber dieselbe Datei kommen auch Tasten/Mausrad - die ignorieren wir
            if len(paket) >= laenge and paket[0] == report_id:
                return paket[:laenge]

    def feature_setzen(self, daten):
        fcntl.ioctl(self.fd, _ioctl_nummer(0x06, len(daten)), bytearray(daten))

    def feature_holen(self, report_id, laenge):
        puffer = bytearray(laenge)
        puffer[0] = report_id
        fcntl.ioctl(self.fd, _ioctl_nummer(0x07, laenge), puffer)
        return bytes(puffer)
