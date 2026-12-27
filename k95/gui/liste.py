"""Scrollbare Effektliste mit gleitender Markierung."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget

from . import stil
from .bausteine import Fokus, maler_fuer

ZEILE = 32


class Liste(Fokus, QWidget):
    gewaehlt = Signal(int)

    def __init__(self, eintraege):
        super().__init__()
        self.eintraege = list(eintraege)
        self.index = 0
        self.unter_maus = -1
        self.versatz = 0.0          # so weit ist gescrollt
        self.marke = 0.0            # gezeichnete Stelle der Markierung
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFont(stil.schrift("text"))
        self.setFixedWidth(196)
        self.setMinimumHeight(4 * ZEILE)
        self.setAccessibleName("Effekte")
        self.setMaximumHeight(len(self.eintraege) * ZEILE + 8)
        self._gleiten = stil.animation(self, stil.KURZ, self._marke_setzen)

    def _marke_setzen(self, wert):
        self.marke = wert
        self.update()

    def setzen(self, index):
        """Markiert eine Zeile, ohne ein Signal zu senden."""
        if index != self.index:
            self.index = index
            if self.isVisible():
                stil.gleiten(self._gleiten, self.marke, index)
            else:
                self._marke_setzen(index)
        self._sichtbar_machen()

    def _waehlen(self, index):
        index = max(0, min(len(self.eintraege) - 1, index))
        if index != self.index:
            self.setzen(index)
            self.gewaehlt.emit(index)

    def _innen(self):
        """Hoehe fuer die Zeilen: immer ganze, damit keine angeschnitten ist."""
        return (self.height() - 8) // ZEILE * ZEILE

    def _scrollen(self, versatz):
        ende = max(0, len(self.eintraege) * ZEILE - self._innen())
        self.versatz = max(0, min(ende, round(versatz / ZEILE) * ZEILE))
        self.update()

    def _sichtbar_machen(self):
        oben = self.index * ZEILE
        if oben < self.versatz:
            self._scrollen(oben)
        elif oben + ZEILE > self.versatz + self._innen():
            self._scrollen(oben + ZEILE - self._innen())

    def resizeEvent(self, ereignis):
        self._scrollen(self.versatz)
        self._sichtbar_machen()

    def _rechteck(self, i):
        return QRectF(4, 4 + i * ZEILE - self.versatz, self.width() - 14, ZEILE)

    def paintEvent(self, _):
        maler = maler_fuer(self)
        kasten = QRectF(0, 0, self.width(), self._innen() + 8)
        stil.flaeche(maler, kasten, stil.FLAECHE, 12, stil.LINIE)
        maler.setClipRect(kasten.adjusted(0, 4, 0, -4))
        stil.flaeche(maler, self._rechteck(self.marke).adjusted(0, 1, 0, -1), stil.AKZENT, 6)
        for i, name in enumerate(self.eintraege):
            rechteck = self._rechteck(i)
            if i == self.unter_maus and i != self.index:
                stil.flaeche(maler, rechteck.adjusted(0, 1, 0, -1), QColor(255, 255, 255, 14), 6)
            maler.setPen(stil.DUNKEL if i == self.index else stil.TEXT)
            maler.drawText(rechteck.adjusted(12, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, name)
        maler.setClipping(False)
        self._balken(maler)
        if self.ring:
            stil.fokusring(maler, kasten, 12)

    def _balken(self, maler):
        gesamt = len(self.eintraege) * ZEILE
        if gesamt <= self._innen():
            return
        laenge = self._innen() * self._innen() / gesamt
        oben = 4 + self.versatz / gesamt * self._innen()
        stil.flaeche(maler, QRectF(self.width() - 7, oben, 3, laenge), stil.BLASS, 1.5)

    def _zeile_unter(self, ereignis):
        i = int((ereignis.position().y() - 4 + self.versatz) // ZEILE)
        return i if 0 <= i < len(self.eintraege) else -1

    def mousePressEvent(self, ereignis):
        i = self._zeile_unter(ereignis)
        if i >= 0:
            self._waehlen(i)

    def mouseMoveEvent(self, ereignis):
        self.unter_maus = self._zeile_unter(ereignis)
        self.update()

    def leaveEvent(self, _):
        self.unter_maus = -1
        self.update()

    def wheelEvent(self, ereignis):
        self._scrollen(self.versatz - ereignis.angleDelta().y() / 120 * ZEILE * 2)

    def keyPressEvent(self, ereignis):
        ziel = {Qt.Key.Key_Up: self.index - 1, Qt.Key.Key_Down: self.index + 1,
                Qt.Key.Key_Home: 0, Qt.Key.Key_End: len(self.eintraege) - 1}.get(ereignis.key())
        if ziel is None:
            super().keyPressEvent(ereignis)
        else:
            self._waehlen(ziel)
