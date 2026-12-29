"""Bilder und GIFs fuer das Display laden (240 x 135, hoechstens 40 Stueck)."""
from itertools import islice

from PySide6.QtCore import QBuffer, QRect, QSize, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter

from ..tastatur import BILD_BREITE, BILD_HOEHE, MAX_BILDER

PAUSE = 120         # Standardpause in ms
PAUSE_VON, PAUSE_BIS = 40, 5000
MAX_SUCHBILDER = 300        # so viele Bilder eines GIFs stehen beim Zuschneiden zur Wahl


def schnitt_pruefen(schnitt):
    """Ein Schnitt aus einer Datei: gibt ihn sauber zurueck oder wirft ValueError, KeyError, TypeError."""
    if schnitt is None:
        return None
    feld, von, bis = schnitt["feld"], int(schnitt["von"]), int(schnitt["bis"])
    if feld is not None:
        x, y, breite, hoehe = feld = [float(zahl) for zahl in feld]
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < breite <= 1 and 0 < hoehe <= 1):
            raise ValueError("Ausschnitt ausserhalb des Bildes")
    if not 0 <= von < bis <= von + MAX_BILDER:
        raise ValueError("ungueltiger Bereich")
    return {"feld": feld, "von": von, "bis": bis}


def _ausschneiden(quelle, feld):
    x, y, breite, hoehe = feld
    w, h = quelle.width(), quelle.height()
    links, oben = min(round(x * w), w - 1), min(round(y * h), h - 1)
    return quelle.copy(links, oben, max(1, min(round(breite * w), w - links)),
                       max(1, min(round(hoehe * h), h - oben)))


def _einpassen(quelle, schnitt=None):
    """Auf 240 x 135. Ungeschnitten mit schwarzem Rand; Durchsichtiges wird schwarz."""
    ziel = QImage(BILD_BREITE, BILD_HOEHE, QImage.Format.Format_RGB888)
    ziel.fill(Qt.GlobalColor.black)
    if schnitt and schnitt["feld"]:
        quelle, groesse = _ausschneiden(quelle, schnitt["feld"]), ziel.size()
    else:
        groesse = quelle.size().scaled(ziel.size(), Qt.AspectRatioMode.KeepAspectRatio)
    klein = quelle.scaled(groesse, Qt.AspectRatioMode.IgnoreAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    maler = QPainter(ziel)
    maler.drawImage(QRect((BILD_BREITE - groesse.width()) // 2, (BILD_HOEHE - groesse.height()) // 2,
                          groesse.width(), groesse.height()), klein)
    maler.end()
    return ziel


def _leser(quelle):
    """quelle: Pfad oder der Inhalt einer Datei als bytes."""
    if isinstance(quelle, bytes):
        puffer = QBuffer()
        puffer.setData(quelle)
        puffer.open(QBuffer.OpenModeFlag.ReadOnly)
        leser = QImageReader(puffer)
        leser.puffer = puffer           # muss so lange leben wie der Leser
    else:
        leser = QImageReader(quelle)
    leser.setDecideFormatFromContent(True)
    leser.setAutoTransform(True)
    return leser


def _einzelbilder(leser):
    """Ein Bild nach dem anderen, bei stehenden Bildern genau eines."""
    while True:
        bild = leser.read()
        if bild.isNull():
            return
        yield bild
        if not leser.supportsAnimation() or not leser.canRead():
            return


def erstes_bild(quelle, schnitt=None):
    """Nur das erste gezeigte Bild, fuer die Schnellwahl. None bei kaputten Dateien."""
    von = schnitt["von"] if schnitt else 0
    bild = next(islice(_einzelbilder(_leser(quelle)), von, None), None)
    return None if bild is None else _einpassen(bild, schnitt)


def suchbilder(quelle):
    """Fuers Zuschneiden: (alle Bilder ungeschnitten und verkleinert, Groesse des Originals)."""
    bilder, groesse = [], None
    for bild in islice(_einzelbilder(_leser(quelle)), MAX_SUCHBILDER):
        groesse = groesse or bild.size()
        ziel = groesse.scaled(QSize(480, 270), Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1, 1))
        bilder.append(bild.scaled(ziel, Qt.AspectRatioMode.IgnoreAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation))
    return bilder, groesse


def bilder_laden(quelle, schnitt=None):
    """Rueckgabe: (Liste von 240x135-Bildern, Pause in ms, gekuerzt?). OSError bei kaputten Dateien."""
    leser = _leser(quelle)
    von, bis = (schnitt["von"], schnitt["bis"]) if schnitt else (0, MAX_BILDER)
    bilder, pause = [], 0
    for bild in islice(_einzelbilder(leser), von, bis):
        pause = pause or leser.nextImageDelay()
        bilder.append(_einpassen(bild, schnitt))
    if not bilder:
        raise OSError("Keine lesbare Bilddatei.")
    gekuerzt = schnitt is None and len(bilder) == MAX_BILDER and leser.supportsAnimation() and leser.canRead()
    pause = max(PAUSE_VON, min(PAUSE_BIS, pause)) if pause > 0 else PAUSE
    return bilder, pause, gekuerzt


def rgb_bytes(bild):
    """Die RGB-Bytes dicht gepackt (Qt fuellt Zeilen sonst auf Vielfache von 4 auf)."""
    daten = bytes(bild.constBits())
    zeile, schritt = bild.width() * 3, bild.bytesPerLine()
    return b"".join(daten[y * schritt:y * schritt + zeile] for y in range(bild.height()))
