"""Farbfeld zum Mischen und eine Reihe zuletzt benutzter Farben."""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from . import stil
from .bausteine import Fokus, maler_fuer


class Farbfeld(Fokus, QWidget):
    """Grosse Flaeche fuer Saettigung und Helligkeit, darunter der Farbton."""
    gewaehlt = Signal(object)       # (Rot, Gruen, Blau)

    def __init__(self):
        super().__init__()
        self.ton, self.satt, self.hell = 0.09, 0.65, 1.0
        self.zieht = None           # "flaeche" oder "ton"
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFixedSize(196, 148)
        self.setAccessibleName("Farbfeld")
        self.setToolTip("Pfeiltasten: Sättigung und Helligkeit. Bild auf/ab: Farbton.")

    def setzen(self, rgb):
        farbe = QColor(*rgb)
        if farbe.hsvHueF() >= 0:        # Grau hat keinen Farbton, dann bleibt der alte
            self.ton = farbe.hsvHueF()
        self.satt, self.hell = farbe.hsvSaturationF(), farbe.valueF()
        self.update()

    def _melden(self):
        farbe = QColor.fromHsvF(self.ton, self.satt, self.hell)
        self.update()
        self.gewaehlt.emit((farbe.red(), farbe.green(), farbe.blue()))

    def _flaeche(self):
        return QRectF(0, 0, self.width(), self.height() - 24)

    def _leiste(self):
        return QRectF(0, self.height() - 14, self.width(), 14)

    def paintEvent(self, _):
        maler = maler_fuer(self)
        flaeche = self._flaeche()
        pfad = QPainterPath()
        pfad.addRoundedRect(flaeche, stil.ECKE, stil.ECKE)
        waagrecht = QLinearGradient(flaeche.topLeft(), flaeche.topRight())
        waagrecht.setColorAt(0, QColor("white"))
        waagrecht.setColorAt(1, QColor.fromHsvF(self.ton, 1, 1))
        maler.fillPath(pfad, waagrecht)
        senkrecht = QLinearGradient(flaeche.topLeft(), flaeche.bottomLeft())
        senkrecht.setColorAt(0, QColor(0, 0, 0, 0))
        senkrecht.setColorAt(1, QColor(0, 0, 0, 255))
        maler.fillPath(pfad, senkrecht)
        self._leiste_zeichnen(maler)
        self._marke(maler, QPointF(6 + self.satt * (flaeche.width() - 12),
                                   6 + (1 - self.hell) * (flaeche.height() - 12)))
        self._marke(maler, QPointF(7 + self.ton * (self.width() - 14), self._leiste().center().y()))
        if self.ring:
            stil.fokusring(maler, flaeche)

    def _leiste_zeichnen(self, maler):
        leiste = self._leiste()
        verlauf = QLinearGradient(leiste.topLeft(), leiste.topRight())
        for i in range(7):
            verlauf.setColorAt(i / 6, QColor.fromHsvF((i % 6) / 6, 1, 1))
        maler.setPen(Qt.PenStyle.NoPen)
        maler.setBrush(verlauf)
        maler.drawRoundedRect(leiste, 7, 7)

    def _marke(self, maler, punkt):
        maler.setBrush(Qt.BrushStyle.NoBrush)
        for farbe, radius in ((QColor(0, 0, 0, 130), 6.5), (QColor("white"), 5)):
            maler.setPen(QPen(farbe, 1.5))
            maler.drawEllipse(punkt, radius, radius)

    def _ziehen(self, punkt):
        anteil_x = max(0.0, min(1.0, punkt.x() / self.width()))
        if self.zieht == "ton":
            self.ton = min(anteil_x, 0.999)
        else:
            self.satt = anteil_x
            self.hell = 1 - max(0.0, min(1.0, punkt.y() / self._flaeche().height()))
        self._melden()

    def mousePressEvent(self, ereignis):
        self.zieht = "ton" if ereignis.position().y() > self._flaeche().bottom() else "flaeche"
        self._ziehen(ereignis.position())

    def mouseMoveEvent(self, ereignis):
        if self.zieht:
            self._ziehen(ereignis.position())

    def mouseReleaseEvent(self, _):
        self.zieht = None

    def keyPressEvent(self, ereignis):
        schritte = {Qt.Key.Key_Left: (0, -0.05, 0), Qt.Key.Key_Right: (0, 0.05, 0),
                    Qt.Key.Key_Up: (0, 0, 0.05), Qt.Key.Key_Down: (0, 0, -0.05),
                    Qt.Key.Key_PageUp: (0.02, 0, 0), Qt.Key.Key_PageDown: (-0.02, 0, 0)}
        if ereignis.key() not in schritte:
            super().keyPressEvent(ereignis)
            return
        ton, satt, hell = schritte[ereignis.key()]
        self.ton = (self.ton + ton) % 1
        self.satt = max(0.0, min(1.0, self.satt + satt))
        self.hell = max(0.0, min(1.0, self.hell + hell))
        self._melden()


class Farbreihe(Fokus, QWidget):
    """Kleine Farbfelder zum Anklicken."""
    gewaehlt = Signal(object)
    FELD, ABSTAND, ANZAHL = 28, 6, 8

    def __init__(self, farben):
        super().__init__()
        self.farben = list(farben)[:self.ANZAHL]
        self.aktuell = None
        self.index = 0
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(self.ANZAHL * (self.FELD + self.ABSTAND) - self.ABSTAND + 4, stil.HOEHE)
        self.setAccessibleName("Zuletzt benutzte Farben")

    def merken(self, rgb):
        """Eine benutzte Farbe nach vorn stellen."""
        if rgb not in self.farben:
            self.farben = [rgb] + self.farben[:self.ANZAHL - 1]
            self.update()

    def markieren(self, rgb):
        self.aktuell = rgb
        self.update()

    def _rechteck(self, i):
        return QRectF(2 + i * (self.FELD + self.ABSTAND), (self.height() - self.FELD) / 2, self.FELD, self.FELD)

    def paintEvent(self, _):
        maler = maler_fuer(self)
        for i, rgb in enumerate(self.farben):
            stil.flaeche(maler, self._rechteck(i).adjusted(3, 3, -3, -3), QColor(*rgb), 5, stil.LINIE)
            if rgb == self.aktuell:
                stil.flaeche(maler, self._rechteck(i), None, 7, stil.AKZENT, 2)
            if self.ring and i == self.index:
                stil.flaeche(maler, self._rechteck(i), None, 7, stil.TEXT, 2)

    def _waehlen(self, i):
        if 0 <= i < len(self.farben):
            self.index = i
            self.gewaehlt.emit(self.farben[i])

    def mousePressEvent(self, ereignis):
        for i in range(len(self.farben)):
            if self._rechteck(i).contains(ereignis.position()):
                self._waehlen(i)

    def keyPressEvent(self, ereignis):
        schritt = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(ereignis.key())
        if schritt:
            self._waehlen(self.index + schritt)
        elif ereignis.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return):
            self._waehlen(self.index)
        else:
            super().keyPressEvent(ereignis)
