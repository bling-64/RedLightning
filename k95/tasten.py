"""Tastenlayout (ISO-Deutsch) und Lichteffekte der K95."""

# Jede Taste: (Name, LED-Nummer, x, y, Breite, Hoehe) - gemessen in "Tastenbreiten"
TASTEN = []


def _reihe(y, x, tasten):
    """Legt Tasten nebeneinander. Eintrag: (Name, LED, Breite)."""
    for name, led, breite in tasten:
        TASTEN.append((name, led, x, y, breite, 1))
        x += breite


# F-Reihe
_reihe(0, 0, [("Esc", 0, 1)])
_reihe(0, 1.25, [("F1", 6, 1), ("F2", 12, 1), ("F3", 18, 1), ("F4", 24, 1)])
_reihe(0, 5.5, [("F5", 30, 1), ("F6", 36, 1), ("F7", 42, 1), ("F8", 48, 1)])
_reihe(0, 9.75, [("F9", 54, 1), ("F10", 60, 1), ("F11", 66, 1), ("F12", 72, 1)])
_reihe(0, 14, [("Entf", 78, 1)])
# Zahlenreihe
_reihe(1.25, 0, [("^", 1, 1), ("1", 7, 1), ("2", 13, 1), ("3", 19, 1), ("4", 25, 1),
                 ("5", 31, 1), ("6", 37, 1), ("7", 43, 1), ("8", 49, 1), ("9", 55, 1),
                 ("0", 61, 1), ("ß", 67, 1), ("´", 73, 1), ("Rück", 79, 2)])
_reihe(1.25, 15.5, [("Num", 91, 1), ("N/", 97, 1), ("N*", 103, 1), ("N-", 109, 1)])
# Q-Reihe
_reihe(2.25, 0, [("Tab", 2, 1.5), ("Q", 8, 1), ("W", 14, 1), ("E", 20, 1), ("R", 26, 1),
                 ("T", 32, 1), ("Z", 38, 1), ("U", 44, 1), ("I", 50, 1), ("O", 56, 1),
                 ("P", 62, 1), ("Ü", 68, 1), ("+", 74, 1)])
TASTEN.append(("Enter", 81, 13.75, 2.25, 1.25, 2))
_reihe(2.25, 15.5, [("N7", 92, 1), ("N8", 98, 1), ("N9", 104, 1)])
TASTEN.append(("N+", 110, 18.5, 2.25, 1, 2))
# A-Reihe
_reihe(3.25, 0, [("Caps", 3, 1.75), ("A", 9, 1), ("S", 15, 1), ("D", 21, 1), ("F", 27, 1),
                 ("G", 33, 1), ("H", 39, 1), ("J", 45, 1), ("K", 51, 1), ("L", 57, 1),
                 ("Ö", 63, 1), ("Ä", 69, 1), ("#", 75, 1)])
_reihe(3.25, 15.5, [("N4", 93, 1), ("N5", 99, 1), ("N6", 105, 1)])
# Y-Reihe
_reihe(4.25, 0, [("Shift", 4, 1.25), ("<", 76, 1), ("Y", 16, 1), ("X", 22, 1), ("C", 28, 1),
                 ("V", 34, 1), ("B", 40, 1), ("N", 46, 1), ("M", 52, 1), (",", 58, 1),
                 (".", 64, 1), ("-", 70, 1), ("Shift R", 82, 1.75)])
_reihe(4.25, 14.25, [("↑", 88, 1)])
_reihe(4.25, 15.5, [("N1", 94, 1), ("N2", 100, 1), ("N3", 106, 1)])
TASTEN.append(("N Ent", 112, 18.5, 4.25, 1, 2))
# Unterste Reihe
_reihe(5.25, 0, [("Strg", 5, 1.25), ("Win", 11, 1.25), ("Alt", 17, 1.25), ("Leertaste", 35, 6.25),
                 ("AltGr", 53, 1), ("Fn", 59, 1), ("Strg R", 65, 1)])
_reihe(5.25, 13.25, [("←", 83, 1), ("↓", 89, 1), ("→", 95, 1)])
_reihe(5.25, 16.5, [("N0", 101, 1), ("N,", 107, 1)])

_F_REIHE = {"Esc", "Entf"} | {f"F{i}" for i in range(1, 13)}
_PFEILE = {"↑", "↓", "←", "→"}


def zone(name, x):
    """Ordnet eine Taste einem Bereich zu."""
    if name in _F_REIHE:
        return "F-Reihe"
    if name in _PFEILE:
        return "Pfeiltasten"
    if x >= 15.5:
        return "Nummernblock"
    return "Hauptblock"


ZONEN = {"Hauptblock": [], "F-Reihe": [], "Pfeiltasten": [], "Nummernblock": []}
for _name, _led, _x, _y, _b, _h in TASTEN:
    ZONEN[zone(_name, _x)].append(_led)

# Lichteffekte: Name -> (Modus-Nummer, hat Tempo, hat Farbe)
EFFEKTE = {
    "Dauerlicht": (1, False, True),
    "Atmen": (2, True, True),
    "Regenbogen": (3, True, False),
    "Wegblitzen": (4, True, True),
    "Regentropfen": (5, True, True),
    "Regenbogenrad": (6, True, True),
    "Wellenringe": (7, True, True),
    "Sternenfunkeln": (8, True, True),
    "Schattenlauf": (9, True, True),
    "Schlange": (10, True, True),
    "Neonstrom": (11, True, True),
    "Tastenreaktion": (12, True, True),
    "Sinuswelle": (13, True, True),
    "Scanner": (14, True, True),
    "Windmühle": (15, True, False),
    "Wasserfall": (16, True, False),
    "Aufblühen": (17, True, False),
    "Wirbelsturm": (18, True, True),
    "Eigene Farben": (21, False, False),
    "Aus": (0, False, False),
}
MODUS_EIGENE = 21

# Standardwerte: Stand einer K95 vor der ersten Aenderung (Stufen 0-4, Farbplatz 7 = Bunt,
# schlaf in Schritten von 30 Sekunden)
STANDARD = {"modus": 11, "helligkeit": 4, "tempo": 4, "farbe": 7, "entprellung": 1, "schlaf": 4}
WEISS = (255, 255, 255)
