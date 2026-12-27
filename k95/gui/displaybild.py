"""Die grosse Vorschau im gezeichneten Display-Rahmen, GIFs laufen mit."""
from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import stil
from .bausteine import maler_fuer
from .bilder import PAUSE


class Displaybild(QWidget):
    bild_gewechselt = Signal(object)        # QImage oder None, fuer das kleine Display der Tastatur
    RAND = 12

    def __init__(self):
        super().__init__()
        self.bilder = []
        self.nummer = 0
        self.takt = QTimer(self, interval=PAUSE)
        self.takt.timeout.connect(self._weiter)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.schirm_breite(384)

    def schirm_breite(self, breite):
        self.setFixedSize(QSize(breite + 2 * self.RAND, breite * 9 // 16 + 2 * self.RAND))

    def setzen(self, bilder, pause):
        self.bilder, self.nummer = bilder, 0
        self.pause_setzen(pause)
        self.bild_gewechselt.emit(self.aktuell())
        self.takt_pruefen()
        self.update()

    def aktuell(self):
        return self.bilder[self.nummer] if self.bilder else None

    def pause_setzen(self, pause):
        self.takt.setInterval(pause)

    def takt_pruefen(self):
        laeuft = len(self.bilder) > 1 and self.isVisible() and not self.window().isMinimized()
        if laeuft != self.takt.isActive():
            self.takt.start() if laeuft else self.takt.stop()

    def showEvent(self, _):
        self.takt_pruefen()

    def hideEvent(self, _):
        self.takt.stop()

    def _weiter(self):
        self.nummer = (self.nummer + 1) % len(self.bilder)
        self.bild_gewechselt.emit(self.aktuell())
        self.update()

    def paintEvent(self, _):
        maler = maler_fuer(self)
        maler.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        stil.flaeche(maler, self.rect(), QColor("#0b0c0d"), 16, QColor(255, 255, 255, 34))
        schirm = QRectF(self.rect()).adjusted(self.RAND, self.RAND, -self.RAND, -self.RAND)
        pfad = QPainterPath()
        pfad.addRoundedRect(schirm, 6, 6)
        maler.fillPath(pfad, QColor("#000000"))
        maler.setClipPath(pfad)
        if self.bilder:
            maler.drawImage(schirm, self.aktuell())
        else:
            maler.setPen(stil.TEXT3)
            maler.setFont(stil.schrift("text"))
            maler.drawText(schirm, Qt.AlignmentFlag.AlignCenter, "Bild oder GIF hierher ziehen")
