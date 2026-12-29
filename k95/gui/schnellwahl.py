"""Die Reihe kleiner Bilder unter der Display-Vorschau."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QMenu, QWidget

from . import stil
from .bausteine import Fokus, Weich, maler_fuer, text
from .verlauf import ANZAHL

ABSTAND = 8


class Kachel(Fokus, Weich, QAbstractButton):
    """Ein Bild der Schnellwahl. Haken = ist auf dem Display, heller Rand = in der Vorschau."""
    entfernen = Signal()

    def __init__(self, eintrag, bild, aktuell):
        super().__init__()
        self.bild, self.aktuell, self.gewaehlt = bild, aktuell, False
        wort = eintrag["name"] + (", auf dem Display" if aktuell else "")
        self.setToolTip(wort)
        self.setAccessibleName(wort)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.weich_einrichten()

    def paintEvent(self, _):
        maler = maler_fuer(self)
        maler.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        flaeche = QRectF(self.rect())
        pfad = QPainterPath()
        pfad.addRoundedRect(flaeche, 6, 6)
        maler.save()
        maler.setClipPath(pfad)
        maler.drawImage(flaeche, self.bild)
        maler.fillRect(flaeche, QColor(255, 255, 255, round(28 * self.schwebe)))
        maler.restore()
        if self.gewaehlt or self.ring:
            stil.flaeche(maler, flaeche, None, 6, stil.AKZENT if self.ring else stil.TEXT, 2)
        else:
            stil.flaeche(maler, flaeche, None, 6, QColor(255, 255, 255, 40))
        if self.aktuell:
            self._haken(maler)

    def _haken(self, maler):
        x, y = self.width() - 20, 4
        stil.flaeche(maler, QRectF(x, y, 16, 16), stil.AKZENT, 8)
        maler.save()
        maler.translate(x + 2.5, y + 2.5)
        maler.scale(11 / 18, 11 / 18)
        stil.symbol(maler, "haken", 0, 0, stil.DUNKEL)
        maler.restore()

    def keyPressEvent(self, ereignis):
        if ereignis.key() == Qt.Key.Key_Delete:
            self.entfernen.emit()
        elif ereignis.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(ereignis)

    def contextMenuEvent(self, ereignis):
        menue = QMenu(self)
        menue.addAction("Aus Schnellwahl entfernen", self.entfernen.emit)
        menue.exec(ereignis.globalPos())


class Schnellwahl(QWidget):
    gewaehlt = Signal(str)          # Kennung
    entfernen = Signal(str)

    def __init__(self):
        super().__init__()
        self.kacheln = {}           # Kennung -> Kachel
        self.titel = text("Zuletzt verwendet", farbe=stil.TEXT)
        self.titel.setParent(self)
        self.auf_display = text(rolle="hinweis", farbe=stil.TEXT2)
        self.auf_display.setParent(self)
        self.auf_display.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.reihe = QWidget(self)
        self.kasten = QHBoxLayout(self.reihe)
        self.kasten.setContentsMargins(0, 0, 0, 0)
        self.kasten.setSpacing(ABSTAND)
        self.kasten.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.name = ""

    def zeigen(self, eintraege, bilder, aktuell):
        """bilder: Kennung -> kleines Bild. Ohne Eintraege verschwindet die Reihe."""
        for kachel in self.kacheln.values():
            self.kasten.removeWidget(kachel)
            kachel.hide()
            kachel.deleteLater()
        self.kacheln, self.name = {}, ""
        for eintrag in eintraege:
            kennung = eintrag["id"]
            kachel = Kachel(eintrag, bilder[kennung], kennung == aktuell)
            kachel.clicked.connect(lambda _=False, k=kennung: self.gewaehlt.emit(k))
            kachel.entfernen.connect(lambda k=kennung: self.entfernen.emit(k),
                                     Qt.ConnectionType.QueuedConnection)
            self.kacheln[kennung] = kachel
            self.kasten.addWidget(kachel)
            if kennung == aktuell:
                self.name = eintrag["name"]
        self.setVisible(bool(eintraege))
        self._ordnen()

    def markieren(self, kennung):
        for k, kachel in self.kacheln.items():
            kachel.gewaehlt = k == kennung
            kachel.update()

    def breite_setzen(self, breite):
        self.setFixedWidth(breite)
        self._ordnen()

    def _ordnen(self):
        breite = (self.width() - (ANZAHL - 1) * ABSTAND) // ANZAHL
        hoehe = breite * 9 // 16
        for kachel in self.kacheln.values():
            kachel.setFixedSize(breite, hoehe)
        kopf = 24
        self.titel.setGeometry(0, 0, self.titel.sizeHint().width(), kopf)
        links = self.titel.width() + 16
        platz = self.width() - links
        self.auf_display.setGeometry(links, 0, platz, kopf)
        wort = f"Auf dem Display: {self.name}" if self.name else ""
        self.auf_display.setText(QFontMetrics(self.auf_display.font()).elidedText(
            wort, Qt.TextElideMode.ElideMiddle, platz))
        self.reihe.setGeometry(0, kopf + 4, self.width(), hoehe)
        self.setFixedHeight(kopf + 4 + hoehe)
