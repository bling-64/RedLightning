"""Die "Sprache" der K95: baut Befehle und schickt sie ueber USB.

Es gibt zwei Kanaele mit verschiedenen Befehlsnummern:
  Funk  (USB-Empfaenger, PID 0150): Pakete mit 20 Bytes, davon 14 Bytes Nutzdaten
  Kabel (PID 019D):                 Pakete mit 520 Bytes, davon 512 Bytes Nutzdaten

ACHTUNG: 0x06 heisst beim Kabel "Farben schreiben", beim Funk aber "Werksreset"!
Deshalb hat jeder Kanal eine eigene Liste erlaubter Befehle.
"""
import datetime
import json
import os
import sys
import time

from .tasten import MODUS_EIGENE, STANDARD, TASTEN, WEISS

if sys.platform == "win32":
    from . import usb_windows as usb
else:
    from . import usb_linux as usb

VID = 0x258A
PID_FUNK = 0x0150
PID_KABEL = 0x019D

ANZAHL_LEDS = 126
HELLIGKEIT = [1, 5, 10, 15, 20]     # Stufe 0-4 -> Wert in der Tastatur
BILD_BREITE = 240
BILD_HOEHE = 135
MAX_BILDER = 40
MAX_ENTPRELLUNG = 4
# Schlafzeiten wie im Original, in Schritten von 30 Sekunden. 0 = nie
SCHLAFZEITEN = [1, 2, 3, 4, 6, 8, 10, 20, 30, 40, 0]

# Stellen in der Konfiguration
STELLE_ENTPRELLUNG = 0x03
STELLE_SCHLAF = 0x18


class TastaturFehler(Exception):
    pass


def ordner():
    """Ordner fuer Sicherungen und gemerkte Farben."""
    if sys.platform == "win32":
        basis = os.environ["APPDATA"]
    else:
        basis = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    pfad = os.path.join(basis, "k95-client")
    os.makedirs(pfad, exist_ok=True)
    return pfad


# ---------------------------------------------------------------- Kanal Funk

class Funk:
    name = "Funk (2,4 GHz)"
    REPORT = 0x13
    LESEN_ERLAUBT = {0x44}
    SCHREIBEN_ERLAUBT = {0x02, 0x04, 0x0B}      # niemals 0x06 = Werksreset
    KONFIG_LESEN, KONFIG_SCHREIBEN, FARBEN, UHR = 0x44, 0x04, 0x02, 0x0B

    def __init__(self, geraet):
        self.geraet = geraet

    def paket(self, befehl, anzahl, nummer, daten=b""):
        p = bytearray(20)
        p[0] = self.REPORT
        p[1] = befehl
        p[2] = anzahl
        p[3] = nummer
        p[4] = len(daten)
        p[5:5 + len(daten)] = daten
        p[19] = sum(p[:19]) % 256               # Pruefsumme
        return bytes(p)

    def _antwort(self, befehl, timeout):
        """Naechstes Paket zu diesem Befehl (andere Meldungen ueberspringen).

        Die Pruefsumme der Antwort wird nicht geprueft: Die K95 berechnet sie anders
        als bei den gesendeten Paketen. Kontrolliert wird am Ende die Marke 5A A5.
        """
        ende = time.monotonic() + timeout
        while time.monotonic() < ende:
            p = self.geraet.lesen(self.REPORT, 20, ende - time.monotonic())
            if p is None:
                return None
            if p[1] == befehl:
                return p
        return None

    def lesen(self, befehl, laenge):
        if befehl not in self.LESEN_ERLAUBT:
            raise TastaturFehler(f"Lesebefehl {befehl:#x} ist gesperrt")
        anzahl = (laenge + 13) // 14
        for _ in range(3):
            teile = {}
            self.geraet.schreiben(self.paket(befehl, 1, 0))
            while len(teile) < anzahl:
                p = self._antwort(befehl, 0.8)
                if p is None:
                    break
                teile[p[3]] = p[5:5 + (p[4] & 0x0F)]
            if len(teile) == anzahl:
                return b"".join(teile[i] for i in sorted(teile))[:laenge]
        raise TastaturFehler("Die Tastatur antwortet nicht. Drücke eine Taste, um sie aufzuwecken.")

    def schreiben(self, befehl, daten):
        if befehl not in self.SCHREIBEN_ERLAUBT:
            raise TastaturFehler(f"Schreibbefehl {befehl:#x} ist gesperrt")
        anzahl = (len(daten) + 13) // 14
        for nummer in range(anzahl):
            p = self.paket(befehl, anzahl, nummer, daten[nummer * 14:(nummer + 1) * 14])
            if not self._mit_bestaetigung(befehl, nummer, p):
                raise TastaturFehler(f"Paket {nummer + 1} von {anzahl} wurde nicht bestätigt.")

    def _mit_bestaetigung(self, befehl, nummer, p):
        for _ in range(5):
            time.sleep(0.015)
            self.geraet.schreiben(p)
            antwort = self._antwort(befehl, 0.8)
            if antwort is not None and antwort[3] == nummer:
                return True
        return False


# --------------------------------------------------------------- Kanal Kabel

class Kabel:
    name = "USB-Kabel"
    REPORT = 0x09
    LESEN_ERLAUBT = {0x84}
    SCHREIBEN_ERLAUBT = {0x04, 0x06, 0x0B, 0x0C, 0x0D}      # niemals 0x11 = Werksreset
    KONFIG_LESEN, KONFIG_SCHREIBEN, FARBEN, UHR = 0x84, 0x04, 0x06, 0x0B

    def __init__(self, geraet):
        self.geraet = geraet

    def paket(self, befehl, byte3, byte4, byte5, laenge, daten=b""):
        p = bytearray(520)
        p[0] = self.REPORT
        p[1] = befehl
        p[3] = byte3
        p[4] = byte4
        p[5] = byte5
        p[6] = laenge % 256
        p[7] = laenge // 256
        p[8:8 + len(daten)] = daten
        return bytes(p)

    def lesen(self, befehl, laenge):
        if befehl not in self.LESEN_ERLAUBT:
            raise TastaturFehler(f"Lesebefehl {befehl:#x} ist gesperrt")
        time.sleep(0.02)
        self.geraet.feature_setzen(self.paket(befehl, 0, 1, 0, laenge))
        time.sleep(0.02)
        return self.geraet.feature_holen(self.REPORT, 520)[8:8 + laenge]

    def schreiben(self, befehl, daten):
        if befehl not in self.SCHREIBEN_ERLAUBT:
            raise TastaturFehler(f"Schreibbefehl {befehl:#x} ist gesperrt")
        time.sleep(0.02)
        self.geraet.feature_setzen(self.paket(befehl, 0, 1, 0, len(daten), daten))

    def _bestaetigung(self, timeout):
        ende = time.monotonic() + timeout
        while time.monotonic() < ende:
            p = self.geraet.lesen(self.REPORT, 8, ende - time.monotonic())
            if p is not None and p[1] == 0x0A:
                return p
        return None

    def _bild_befehl(self, art, anzahl, pause_ms):
        """art: 1 = Start, 0 = Fertig, 2 = Abbruch"""
        daten = bytes([art << 6]) + anzahl.to_bytes(2, "little") + pause_ms.to_bytes(2, "little")
        self.schreiben(0x0D, daten)
        return self._bestaetigung(5) is not None

    def bilder_senden(self, bilder, pause_ms, fortschritt):
        while self._bestaetigung(0.03):         # alte Meldungen wegwerfen
            pass
        if not self._bild_befehl(1, len(bilder), pause_ms):
            raise TastaturFehler("Das Display hat den Start nicht bestätigt.")
        time.sleep(0.12)
        try:
            for i, bild in enumerate(bilder):
                pakete = (len(bild) + 511) // 512
                for nummer in range(pakete):
                    self._bild_paket(i, nummer, bild[nummer * 512:(nummer + 1) * 512])
                    fortschritt((i + (nummer + 1) / pakete) / len(bilder))
        except Exception:
            self._bild_befehl(2, len(bilder), pause_ms)
            raise
        time.sleep(0.05)
        if not self._bild_befehl(0, len(bilder), pause_ms):
            raise TastaturFehler("Das Display hat das Ende nicht bestätigt.")

    def _bild_paket(self, bild, nummer, daten):
        for _ in range(5):
            self.geraet.feature_setzen(self.paket(0x0C, bild, nummer, 0, len(daten), daten))
            antwort = self._bestaetigung(2)
            if antwort is not None and antwort[3] == 1 and antwort[4] == nummer:
                return
            time.sleep(0.03)
        raise TastaturFehler(f"Bildpaket {nummer} wurde nicht bestätigt.")


# ------------------------------------------------------------------ Tastatur

class Tastatur:
    """Das benutzt die Oberflaeche. Beispiel: Tastatur.verbinden().effekt(1, 4, 0, 6)"""

    def __init__(self, kanal):
        self.kanal = kanal

    @staticmethod
    def verbinden():
        """Probiert erst das Kabel, dann den Funk-Empfaenger."""
        fehler = "Keine K95 gefunden. Ist das Kabel oder der Funk-Empfänger eingesteckt?"
        for pid, art in ((PID_KABEL, Kabel), (PID_FUNK, Funk)):
            pfad = usb.finde(VID, pid, art.REPORT)
            if pfad is None:
                continue
            try:
                geraet = usb.Geraet(pfad)
            except PermissionError:
                fehler = f"Kein Zugriff auf {pfad}. Bitte einmal install.sh ausführen (udev-Regel)."
                continue
            tastatur = Tastatur(art(geraet))
            try:
                tastatur.konfig()
                return tastatur
            except (OSError, TastaturFehler) as e:
                fehler = str(e)
                geraet.schliessen()
        raise TastaturFehler(fehler)

    def schliessen(self):
        self.kanal.geraet.schliessen()

    # --- Konfiguration: 128 Bytes, die letzten zwei sind immer 5A A5 ---

    def konfig(self):
        k = bytearray(self.kanal.lesen(self.kanal.KONFIG_LESEN, 128))
        if len(k) != 128 or k[126] != 0x5A or k[127] != 0xA5:
            raise TastaturFehler("Die Tastatur hat ungültige Daten geliefert.")
        return k

    def konfig_schreiben(self, k):
        if len(k) != 128 or k[126] != 0x5A or k[127] != 0xA5:
            raise TastaturFehler("Ungültige Konfiguration, es wurde nichts geschrieben.")
        self._erste_sicherung()
        self.kanal.schreiben(self.kanal.KONFIG_SCHREIBEN, bytes(k))

    def _erste_sicherung(self):
        """Vor der allerersten Aenderung den Originalzustand aufheben."""
        pfad = os.path.join(ordner(), "original.json")
        if not os.path.exists(pfad):
            self.sichern(pfad)

    def sichern(self, pfad):
        inhalt = {"konfig": self.konfig().hex()}
        try:
            with open(pfad, "w", encoding="utf-8") as datei:
                json.dump(inhalt, datei)
        except OSError as e:
            raise TastaturFehler(f"Sicherung kann nicht gespeichert werden: {e}")

    def wiederherstellen(self, pfad):
        try:
            with open(pfad, encoding="utf-8") as datei:
                k = bytes.fromhex(json.load(datei)["konfig"])
        except OSError as e:
            raise TastaturFehler(f"Sicherung kann nicht gelesen werden: {e}")
        except (ValueError, KeyError, TypeError):
            raise TastaturFehler("Diese Datei ist keine K95-Sicherung.")
        self.konfig_schreiben(k)

    # --- Licht ---

    @staticmethod
    def _platz(modus):
        """Stelle, an der Helligkeit und Tempo/Farbe eines Effekts stehen."""
        index = 18 if modus == MODUS_EIGENE else modus - 1
        return 0x3A + index * 2

    def licht(self):
        """Aktueller Zustand als Dictionary."""
        k = self.konfig()
        # die Firmware meldet eigene Farben auch als Modus 0x13
        modus = MODUS_EIGENE if k[9] == 1 or k[10] == 0x13 else k[10]
        if modus > 18 and modus != MODUS_EIGENE:
            modus = 1
        ergebnis = {"modus": modus, "helligkeit": 4, "tempo": 2, "farbe": 7,
                    "entprellung": k[STELLE_ENTPRELLUNG], "schlaf": k[STELLE_SCHLAF]}
        if modus != 0:
            platz = self._platz(modus)
            ergebnis["helligkeit"] = min(range(5), key=lambda i: abs(HELLIGKEIT[i] - k[platz]))
            ergebnis["tempo"] = min(4, k[platz + 1] >> 4)
            ergebnis["farbe"] = min(7, k[platz + 1] & 0x0F)
        return ergebnis

    def alle_effekte(self):
        """Gespeicherte Werte aller Effekte: Modus -> Dictionary, Stufen wie in licht()."""
        k = self.konfig()
        werte = {}
        for modus in [*range(1, 19), MODUS_EIGENE]:
            platz = self._platz(modus)
            werte[modus] = {"helligkeit": min(range(5), key=lambda i: abs(HELLIGKEIT[i] - k[platz])),
                            "tempo": min(4, k[platz + 1] >> 4),
                            "farbe": min(7, k[platz + 1] & 0x0F)}
        return werte

    def effekt(self, modus, helligkeit, tempo, farbe):
        k = self.konfig()
        k[9] = 1 if modus == MODUS_EIGENE else 0
        k[10] = modus
        if modus != 0:
            platz = self._platz(modus)
            k[platz] = HELLIGKEIT[helligkeit]
            k[platz + 1] = (tempo << 4) | farbe
        self.konfig_schreiben(k)

    def eigene_farben(self, farben, helligkeit):
        """farben: LED-Nummer -> (Rot, Gruen, Blau)"""
        self._farben_schreiben(farben)
        self.effekt(MODUS_EIGENE, helligkeit, 0, 0)

    def _farben_schreiben(self, farben):
        self._erste_sicherung()
        daten = bytearray(ANZAHL_LEDS * 3)      # erst alle Rot-, dann Gruen-, dann Blauwerte
        for led, (rot, gruen, blau) in farben.items():
            daten[led] = rot
            daten[ANZAHL_LEDS + led] = gruen
            daten[2 * ANZAHL_LEDS + led] = blau
        self.kanal.schreiben(self.kanal.FARBEN, bytes(daten))
        time.sleep(0.08)

    # --- Sonstiges ---

    def alles_zuruecksetzen(self):
        """Setzt Effekte, Schlafzeit, Entprellung und Tastenfarben auf STANDARD.

        Das ist nicht der Werksreset der Tastatur, der bleibt gesperrt.
        Vorher wird der jetzige Stand als vor-reset.json gesichert.
        """
        self.sichern(os.path.join(ordner(), "vor-reset.json"))
        k = self.konfig()
        for modus in [*range(1, 19), MODUS_EIGENE]:
            platz = self._platz(modus)
            k[platz] = HELLIGKEIT[STANDARD["helligkeit"]]
            k[platz + 1] = (STANDARD["tempo"] << 4) | STANDARD["farbe"]
        k[9] = 0
        k[10] = STANDARD["modus"]
        k[STELLE_ENTPRELLUNG] = STANDARD["entprellung"]
        k[STELLE_SCHLAF] = STANDARD["schlaf"]
        self._farben_schreiben({taste[1]: WEISS for taste in TASTEN})
        self.konfig_schreiben(k)

    def entprellung(self, wert):
        if not 0 <= wert <= MAX_ENTPRELLUNG:
            raise TastaturFehler(f"Die Entprellung muss zwischen 0 und {MAX_ENTPRELLUNG} liegen.")
        k = self.konfig()
        k[STELLE_ENTPRELLUNG] = wert
        self.konfig_schreiben(k)

    def schlaf(self, wert):
        """Nach welcher Pause die Tastatur ohne Kabel einschlaeft, siehe SCHLAFZEITEN."""
        if wert not in SCHLAFZEITEN:
            raise TastaturFehler("Diese Schlafzeit kennt die Tastatur nicht.")
        k = self.konfig()
        k[STELLE_SCHLAF] = wert
        self.konfig_schreiben(k)

    def uhr_stellen(self):
        t = datetime.datetime.now()
        wochentag = t.isoweekday() % 7          # Sonntag = 0
        daten = bytes([50, 0, 0]) + t.year.to_bytes(2, "little")
        daten += bytes([t.month, t.day, t.hour, t.minute, t.second, wochentag, 0, 0, 0])
        self.kanal.schreiben(self.kanal.UHR, daten)

    def bilder_senden(self, bilder, pause_ms, fortschritt=lambda anteil: None):
        if not isinstance(self.kanal, Kabel):
            raise TastaturFehler("Bilder gehen nur über das USB-Kabel, nicht über Funk.")
        if not 1 <= len(bilder) <= MAX_BILDER:
            raise TastaturFehler(f"Es sind 1 bis {MAX_BILDER} Bilder möglich.")
        self.kanal.bilder_senden(bilder, max(40, min(5000, pause_ms)), fortschritt)


def schlaf_text(wert):
    """Zum Beispiel 1 -> "30 Sekunden", 4 -> "2 Minuten", 0 -> "Nie"."""
    if wert == 0:
        return "Nie"
    if wert == 1:
        return "30 Sekunden"
    if wert == 2:
        return "1 Minute"
    return f"{wert / 2:g} Minuten".replace(".", ",")


def rgb565(rgb):
    """Wandelt RGB-Bytes (3 pro Pixel) in das Display-Format um (2 Bytes pro Pixel)."""
    aus = bytearray()
    for i in range(0, len(rgb), 3):
        wert = (rgb[i] >> 3) << 11 | (rgb[i + 1] >> 2) << 5 | rgb[i + 2] >> 3
        aus += wert.to_bytes(2, "big")
    return bytes(aus)
