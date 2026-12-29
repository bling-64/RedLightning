"""Zuletzt aufs Display geladene Bilder: Kopien im Ordner "bilder", Liste in verlauf.json.

Die Tastatur verraet nicht, was auf ihrem Display ist. "aktuell" ist deshalb das letzte Bild,
das dieser PC vollstaendig hochgeladen hat.
"""
import hashlib
import json
import os
import re

from .. import tastatur
from .bilder import schnitt_pruefen

ANZAHL = 6


class Verlauf:
    def __init__(self):
        self.eintraege = []         # neuester zuerst: {"id", "name", "pause", "schnitt"}
        self.aktuell = None         # id des Bildes auf dem Display oder None
        self._laden()

    # --------------------------------------------------------------- Dateien

    def _liste(self):
        return os.path.join(tastatur.ordner(), "verlauf.json")

    def pfad(self, kennung):
        return os.path.join(tastatur.ordner(), "bilder", kennung)

    def _laden(self):
        try:
            with open(self._liste(), encoding="utf-8") as datei:
                daten = json.load(datei)
            for e in daten["eintraege"][:ANZAHL]:
                # nur eigene Kennungen, nie fremde Pfade
                if re.fullmatch("[0-9a-f]{40}", e["id"]) and os.path.isfile(self.pfad(e["id"])):
                    self.eintraege.append({"id": e["id"], "name": str(e["name"]), "pause": int(e["pause"]),
                                           "schnitt": schnitt_pruefen(e.get("schnitt"))})
            if self.finden(daten["aktuell"]):
                self.aktuell = daten["aktuell"]
        except (OSError, ValueError, KeyError, TypeError):
            pass        # noch keine oder kaputte Liste: leer anfangen

    def _schreiben(self):
        with open(self._liste(), "w", encoding="utf-8") as datei:
            json.dump({"aktuell": self.aktuell, "eintraege": self.eintraege}, datei)

    # ------------------------------------------------------------- Benutzung

    def finden(self, kennung):
        for eintrag in self.eintraege:
            if eintrag["id"] == kennung:
                return eintrag
        return None

    def upload_beginnt(self):
        """Ab jetzt ist unklar, was auf dem Display steht, bis der Upload fertig ist."""
        self.aktuell = None
        self._schreiben()

    def merken(self, daten, name, schnitt, pause):
        """Nach dem Upload: Kopie ablegen, nach vorne stellen, als aktuell markieren."""
        # dasselbe GIF anders geschnitten ist ein eigener Eintrag
        kennung = hashlib.sha1(daten + (json.dumps(schnitt).encode() if schnitt else b"")).hexdigest()
        os.makedirs(os.path.dirname(self.pfad(kennung)), exist_ok=True)
        with open(self.pfad(kennung), "wb") as datei:
            datei.write(daten)
        neu = {"id": kennung, "name": name, "pause": pause, "schnitt": schnitt}
        alle = [neu] + [e for e in self.eintraege if e["id"] != kennung]
        self.eintraege = alle[:ANZAHL]
        self.aktuell = kennung
        self._schreiben()
        for alt in alle[ANZAHL:]:
            self._datei_weg(alt["id"])

    def entfernen(self, kennung):
        """Nimmt ein Bild aus der Schnellwahl. Auf dem Display bleibt es."""
        self.eintraege = [e for e in self.eintraege if e["id"] != kennung]
        if self.aktuell == kennung:
            self.aktuell = None
        self._schreiben()
        self._datei_weg(kennung)

    def _datei_weg(self, kennung):
        try:
            os.remove(self.pfad(kennung))
        except OSError:
            pass        # war schon weg
