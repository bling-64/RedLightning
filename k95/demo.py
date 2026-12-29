"""Nachgebaute Tastatur im Speicher: fuer --demo und fuer die Tests."""
from .tastatur import Funk, Kabel, Tastatur


def _start_konfig():
    k = bytearray(128)
    k[10] = 11
    k[0x03] = 1         # Entprellung
    k[0x18] = 4         # Schlafzeit: 2 Minuten
    k[0x38] = k[0x39] = 0xFF
    for i in range(0x3A, 0x60, 2):
        k[i] = 0x14
        k[i + 1] = 0x47
    k[126], k[127] = 0x5A, 0xA5
    return k


class DemoGeraet:
    """Verhaelt sich wie Geraet aus usb_linux.py, spricht Funk und Kabel."""

    def __init__(self):
        self.konfig = _start_konfig()
        self.farben = bytearray(378)
        self.uhr = None
        self.bilder = {}
        self.bild_befehle = []
        self.antworten = []
        self.feature = bytes(520)
        self.teile = {}

    def schliessen(self):
        pass

    def lesen(self, report_id, laenge, timeout):
        return self.antworten.pop(0) if self.antworten else None

    def _speichern(self, befehl, daten, farb_befehl):
        if befehl == 0x04:
            self.konfig = bytearray(daten)
        elif befehl == farb_befehl:
            self.farben = bytearray(daten)
        elif befehl == 0x0B:
            self.uhr = bytes(daten)

    # Funk
    def schreiben(self, p):
        assert len(p) == 20 and p[19] == sum(p[:19]) % 256
        funk = Funk(self)
        if p[1] == 0x44:
            for i in range(10):
                self.antworten.append(funk.paket(0x44, 10, i, self.konfig[i * 14:(i + 1) * 14]))
            return
        self.teile[p[3]] = p[5:5 + p[4]]
        self.antworten.append(funk.paket(p[1], p[2], p[3]))
        if len(self.teile) == p[2]:
            self._speichern(p[1], b"".join(self.teile[i] for i in range(p[2])), 0x02)
            self.teile = {}

    # Kabel
    def feature_setzen(self, p):
        assert len(p) == 520 and p[0] == 0x09
        daten = p[8:8 + p[6] + p[7] * 256]
        nummer = 0
        if p[1] == 0x84:
            self.feature = p[:8] + bytes(self.konfig) + bytes(384)
            return
        if p[1] == 0x0C:
            nummer = p[4]
            self.bilder[p[3], nummer] = daten
        elif p[1] == 0x0D:
            self.bild_befehle.append(daten)
        else:
            self._speichern(p[1], daten, 0x06)
            return
        self.antworten.append(bytes([0x09, 0x0A, 0x06, 1, nummer, 0, 0, 0]))

    def feature_holen(self, report_id, laenge):
        return self.feature


def verbinden_funk():
    return Tastatur(Funk(DemoGeraet()))


def verbinden_kabel():
    return Tastatur(Kabel(DemoGeraet()))
