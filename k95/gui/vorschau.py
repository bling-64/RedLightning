"""Angenaeherte Vorschau der Lichteffekte. Die Tastatur rechnet ihre Effekte selbst.

berechne() liefert je Taste (Farbton 0-1, Saettigung 0-1, Staerke 0-1).
"""
import math

from ..tasten import TASTEN

# Mitte jeder Taste in Tastenbreiten
MITTEN = {led: (x + b / 2, y + h / 2) for _, led, x, y, b, h in TASTEN}
MITTE_X, MITTE_Y = 9.75, 3.1
TEMPO = [0.4, 0.65, 1.0, 1.5, 2.2]
STILL = {0, 1, 21}          # diese Effekte bewegen sich nicht


def _zufall(a, b=0, c=0):
    """Immer dieselbe Zufallszahl 0-1 fuer dieselben Zahlen, ohne grossen Rechenaufwand."""
    return (math.sin(a * 12.9898 + b * 78.233 + c * 37.719 + 0.5) * 43758.5453) % 1


def _abstand(x, y):
    return math.hypot(x - MITTE_X, (y - MITTE_Y) * 1.5)


def _winkel(x, y):
    return math.atan2((y - MITTE_Y) * 2.5, x - MITTE_X) / (2 * math.pi)


def _welle(phase):
    """0 bis 1, weich, eine Welle je ganzer Zahl."""
    return 0.5 + 0.5 * math.cos(phase * 2 * math.pi)


def _atmen(led, x, y, t):
    return 0.08 + 0.92 * _welle(t * 0.3), t * 0.03


def _regenbogen(led, x, y, t):
    return 1.0, x / 14 - t * 0.25


def _wegblitzen(led, x, y, t):
    nummer, rest = divmod(t * 1.2 + _zufall(led), 1)
    return (1 - rest) ** 2 if _zufall(led, int(nummer)) > 0.55 else 0.06, _zufall(led, int(nummer))


def _regentropfen(led, x, y, t):
    spalte = int(x)
    kopf = (t * 3.5 + _zufall(spalte) * 14) % 14 - 2
    weg = kopf - y
    return max(0.05, 1 - weg / 2.2) if 0 <= weg else 0.05, _zufall(spalte)


def _rad(led, x, y, t):
    return 1.0, _winkel(x, y) - t * 0.25


def _wellenringe(led, x, y, t):
    phase = _abstand(x, y) / 5 - t * 0.6
    return _welle(phase) ** 3, phase * 0.3


def _funkeln(led, x, y, t):
    nummer, rest = divmod(t * 0.7 + _zufall(led, 7), 1)
    if _zufall(led, int(nummer), 3) < 0.65:
        return 0.04, 0
    return math.sin(rest * math.pi), _zufall(led, int(nummer))


def _schattenlauf(led, x, y, t):
    weg = abs(x - (t * 6 % 26 - 3))
    return min(1.0, 0.05 + weg / 4), x / 20


def _schlange(led, x, y, t):
    reihe = int(y)
    stelle = reihe * 20 + (x if reihe % 2 == 0 else 20 - x)     # hin und zurueck
    hinten = (t * 22 - stelle) % 120
    return max(0.04, 1 - hinten / 24), t * 0.05


def _neonstrom(led, x, y, t):
    phase = (x + y * 0.8) / 9 - t * 0.5
    return 0.3 + 0.7 * _welle(phase), phase * 0.6


def _reaktion(led, x, y, t):
    """Ein paar gedachte Tastendruecke, die ausklingen."""
    staerke, ton = 0.04, 0.0
    for spur in range(4):
        nummer, rest = divmod(t * 0.9 + spur / 4, 1)
        px = _zufall(int(nummer), spur) * 19
        py = _zufall(int(nummer), spur, 1) * 6
        nah = max(0.0, 1 - math.hypot(x - px, y - py) / 2.2) * (1 - rest)
        if nah > staerke:
            staerke, ton = nah, _zufall(int(nummer), spur, 2)
    return staerke, ton


def _sinus(led, x, y, t):
    hoehe = MITTE_Y + 2.4 * math.sin(x / 3 - t * 2.5)
    return max(0.05, 1 - abs(y - hoehe) / 1.6), x / 22


def _scanner(led, x, y, t):
    stelle = abs((t * 9) % 40 - 20)
    return max(0.05, 1 - abs(x - stelle) / 3), t * 0.04


def _windmuehle(led, x, y, t):
    fluegel = (_winkel(x, y) - t * 0.3) * 4
    return 0.15 + 0.85 * _welle(fluegel) ** 2, _winkel(x, y) + t * 0.05


def _wasserfall(led, x, y, t):
    phase = y / 5 - t * 0.6
    return 0.35 + 0.65 * _welle(phase), phase * 0.7


def _aufbluehen(led, x, y, t):
    phase = _abstand(x, y) / 12 - t * 0.3
    return 1.0, phase


def _wirbelsturm(led, x, y, t):
    phase = _winkel(x, y) * 2 + _abstand(x, y) / 7 - t * 0.6
    return _welle(phase) ** 2, phase * 0.4


MUSTER = {2: _atmen, 3: _regenbogen, 4: _wegblitzen, 5: _regentropfen, 6: _rad, 7: _wellenringe,
          8: _funkeln, 9: _schattenlauf, 10: _schlange, 11: _neonstrom, 12: _reaktion, 13: _sinus,
          14: _scanner, 15: _windmuehle, 16: _wasserfall, 17: _aufbluehen, 18: _wirbelsturm}
NUR_BUNT = {3, 15, 16, 17}      # diese Effekte haben keine Farbwahl


def _faerbung(farbe, ton):
    """(Farbton, Saettigung): 7 = bunt, 6 = weiss, 0-5 unbekannt, deshalb neutral."""
    if farbe == 7:
        return ton % 1, 0.8
    if farbe == 6:
        return 0.0, 0.0
    return 0.11, 0.18


def berechne(modus, zeit, tempo, farbe):
    if modus == 0:
        return {led: (0.0, 0.0, 0.0) for led in MITTEN}
    if modus == 1:
        return {led: (*_faerbung(farbe, x / 20), 1.0) for led, (x, _) in MITTEN.items()}
    muster = MUSTER[modus]
    if modus in NUR_BUNT:
        farbe = 7
    t = zeit * TEMPO[tempo]
    ergebnis = {}
    for led, (x, y) in MITTEN.items():
        staerke, ton = muster(led, x, y, t)
        ergebnis[led] = (*_faerbung(farbe, ton), max(0.0, min(1.0, staerke)))
    return ergebnis
