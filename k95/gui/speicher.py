"""Die zuletzt gespeicherten Tastenfarben (farben.json), die Tastatur verraet sie nicht."""
import json
import os

from .. import tastatur
from ..tasten import TASTEN, WEISS


def alle_weiss():
    return {taste[1]: WEISS for taste in TASTEN}


def _pfad():
    return os.path.join(tastatur.ordner(), "farben.json")


def farben_laden():
    farben = alle_weiss()
    try:
        with open(_pfad(), encoding="utf-8") as datei:
            for led, rgb in json.load(datei).items():
                if int(led) in farben and len(rgb) == 3:
                    farben[int(led)] = tuple(max(0, min(255, int(w))) for w in rgb)
    except (OSError, ValueError, TypeError, AttributeError):
        pass        # noch keine oder kaputte Datei: alles weiss
    return farben


def farben_merken(farben):
    try:
        with open(_pfad(), "w", encoding="utf-8") as datei:
            json.dump(farben, datei)
    except OSError as e:
        raise tastatur.TastaturFehler(f"Farben sind auf der Tastatur, aber nicht auf dem PC gemerkt: {e}")
