"""Bilder und GIFs fuer das Display laden (240 x 135, hoechstens 40 Stueck)."""
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter

from ..tastatur import BILD_BREITE, BILD_HOEHE, MAX_BILDER

PAUSE = 120         # Standardpause in ms
PAUSE_VON, PAUSE_BIS = 40, 5000


def _einpassen(quelle):
    """Auf 240 x 135 mit schwarzem Rand; Durchsichtiges wird schwarz."""
    ziel = QImage(BILD_BREITE, BILD_HOEHE, QImage.Format.Format_RGB888)
    ziel.fill(Qt.GlobalColor.black)
    groesse = quelle.size().scaled(ziel.size(), Qt.AspectRatioMode.KeepAspectRatio)
    klein = quelle.scaled(groesse, Qt.AspectRatioMode.IgnoreAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    maler = QPainter(ziel)
    maler.drawImage(QRect((BILD_BREITE - groesse.width()) // 2, (BILD_HOEHE - groesse.height()) // 2,
                          groesse.width(), groesse.height()), klein)
    maler.end()
    return ziel


def bilder_laden(pfad):
    """Rueckgabe: (Liste von 240x135-Bildern, Pause in ms, gekuerzt?). OSError bei kaputten Dateien."""
    leser = QImageReader(pfad)
    leser.setDecideFormatFromContent(True)
    leser.setAutoTransform(True)
    animiert = leser.supportsAnimation()
    bilder, pause = [], 0
    while len(bilder) < MAX_BILDER:
        bild = leser.read()
        if bild.isNull():
            break
        pause = pause or leser.nextImageDelay()
        bilder.append(_einpassen(bild))
        if not animiert or not leser.canRead():
            break
    if not bilder:
        raise OSError("Keine lesbare Bilddatei.")
    gekuerzt = animiert and len(bilder) == MAX_BILDER and leser.canRead()
    pause = max(PAUSE_VON, min(PAUSE_BIS, pause)) if pause > 0 else PAUSE
    return bilder, pause, gekuerzt


def rgb_bytes(bild):
    """Die RGB-Bytes dicht gepackt (Qt fuellt Zeilen sonst auf Vielfache von 4 auf)."""
    daten = bytes(bild.constBits())
    zeile, schritt = bild.width() * 3, bild.bytesPerLine()
    return b"".join(daten[y * schritt:y * schritt + zeile] for y in range(bild.height()))
