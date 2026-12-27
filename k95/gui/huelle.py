"""Rahmen um die Seiten: Seitenleiste, Speicherleiste, Meldung, Rueckfrage, Seitenwechsel."""
from PySide6.QtCore import QEvent, QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QWidget

from . import stil
from .bausteine import Fokus, Knopf, Symbolknopf, maler_fuer, text


class Seitenleiste(Fokus, QWidget):
    gewaehlt = Signal(int)
    EINTRAEGE = [("Licht", "licht"), ("Tasten", "tasten"), ("Display", "display"), ("Gerät", "geraet")]
    ZEILE, ABSTAND, OBEN = 36, 4, 64

    def __init__(self):
        super().__init__()
        self.index = 0
        self.marke = 0.0
        self.unter_maus = -1
        self.setFixedWidth(200)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName("Bereiche")
        self._gleiten = stil.animation(self, stil.LANG, self._marke_setzen)

    def _marke_setzen(self, wert):
        self.marke = wert
        self.update()

    def waehlen(self, index):
        index = max(0, min(len(self.EINTRAEGE) - 1, index))
        if index != self.index:
            self.index = index
            stil.gleiten(self._gleiten, self.marke, index)
            self.gewaehlt.emit(index)

    def _rechteck(self, i):
        return QRectF(12, self.OBEN + i * (self.ZEILE + self.ABSTAND), self.width() - 24, self.ZEILE)

    def paintEvent(self, _):
        maler = maler_fuer(self)
        maler.fillRect(self.rect(), stil.FLAECHE)
        maler.fillRect(self.width() - 1, 0, 1, self.height(), stil.LINIE)
        maler.setFont(stil.schrift("bereich"))
        maler.setPen(stil.TEXT)
        maler.drawText(QRectF(24, 0, 160, 64), Qt.AlignmentFlag.AlignVCenter, "K95")
        stil.flaeche(maler, self._rechteck(self.marke), stil.ERHOEHT)
        maler.setFont(stil.schrift("text"))
        for i, (name, zeichen) in enumerate(self.EINTRAEGE):
            self._eintrag(maler, i, name, zeichen)

    def _eintrag(self, maler, i, name, zeichen):
        rechteck = self._rechteck(i)
        gewaehlt = i == self.index
        if i == self.unter_maus and not gewaehlt:
            stil.flaeche(maler, rechteck, QColor(255, 255, 255, 10))
        farbe = stil.TEXT if gewaehlt else stil.TEXT2
        stil.symbol(maler, zeichen, rechteck.left() + 12, rechteck.top() + 9,
                    stil.AKZENT if gewaehlt else farbe)
        maler.setPen(farbe)
        maler.drawText(rechteck.adjusted(42, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, name)
        if self.ring and gewaehlt:
            stil.fokusring(maler, rechteck)

    def _zeile_unter(self, ereignis):
        for i in range(len(self.EINTRAEGE)):
            if self._rechteck(i).contains(ereignis.position()):
                return i
        return -1

    def mousePressEvent(self, ereignis):
        i = self._zeile_unter(ereignis)
        if i >= 0:
            self.waehlen(i)

    def mouseMoveEvent(self, ereignis):
        self.unter_maus = self._zeile_unter(ereignis)
        self.setCursor(Qt.CursorShape.PointingHandCursor if self.unter_maus >= 0 else Qt.CursorShape.ArrowCursor)
        self.update()

    def leaveEvent(self, _):
        self.unter_maus = -1
        self.update()

    def keyPressEvent(self, ereignis):
        schritt = {Qt.Key.Key_Up: -1, Qt.Key.Key_Down: 1}.get(ereignis.key())
        if schritt:
            self.waehlen(self.index + schritt)
        else:
            super().keyPressEvent(ereignis)


class Speicherleiste(QWidget):
    """Erscheint nur, wenn etwas noch nicht gespeichert ist."""
    speichern = Signal()
    verwerfen = Signal()
    HOCH = 64

    def __init__(self):
        super().__init__()
        self.offen = False
        self.setFixedHeight(0)
        self.inhalt = QWidget(self)
        zeile = QHBoxLayout(self.inhalt)
        zeile.setContentsMargins(24, 0, 24, 0)
        zeile.setSpacing(8)
        self.namen = text()
        self.knopf_verwerfen = Knopf("Verwerfen")
        self.knopf_speichern = Knopf("Speichern", "haupt")
        zeile.addWidget(self.namen, 1)
        zeile.addWidget(self.knopf_verwerfen)
        zeile.addWidget(self.knopf_speichern)
        self.knopf_verwerfen.clicked.connect(self.verwerfen)
        self.knopf_speichern.clicked.connect(self.speichern)
        self._gleiten = stil.animation(self, stil.LANG, lambda h: self.setFixedHeight(round(h)))

    def zeigen(self, namen):
        if namen:
            self.namen.setText("Nicht gespeichert: " + ", ".join(namen))
        if bool(namen) != self.offen:
            self.offen = bool(namen)
            stil.gleiten(self._gleiten, self.height(), self.HOCH if self.offen else 0)
        self.knopf_speichern.setVisible(self.offen)
        self.knopf_verwerfen.setVisible(self.offen)

    def resizeEvent(self, _):
        self.inhalt.setGeometry(0, 0, self.width(), self.HOCH)

    def paintEvent(self, _):
        maler = QPainter(self)
        maler.fillRect(self.rect(), stil.FLAECHE)
        maler.fillRect(0, 0, self.width(), 1, stil.LINIE)


class Meldung(QWidget):
    """Kurze Meldung unten rechts. Erfolg verschwindet, Fehler bleiben stehen."""
    DAUER = 3500

    def __init__(self, eltern, unterkante):
        super().__init__(eltern)
        self.unterkante = unterkante        # Funktion: bis hierhin darf die Meldung reichen
        self.art = "info"
        self.hinein = 1.0
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(44, 8, 8, 8)
        self.inhalt = text(umbruch=True)
        self.zu = Symbolknopf("schliessen", "Meldung schließen")
        self.zu.clicked.connect(self.hide)
        zeile.addWidget(self.inhalt, 1)
        zeile.addWidget(self.zu)
        self.ablauf = QTimer(self, singleShot=True, interval=self.DAUER)
        self.ablauf.timeout.connect(self.hide)
        self._gleiten = stil.animation(self, stil.LANG, self._lage_setzen)
        eltern.installEventFilter(self)     # rueckt mit, wenn die Speicherleiste erscheint
        self.hide()

    def zeigen(self, worte, art="info"):
        """art: "info", "erfolg" oder "fehler" """
        self.art = art
        self.inhalt.setText(worte)
        self.ablauf.stop()
        if art != "fehler":
            self.ablauf.start()
        self.show()
        self.raise_()
        stil.gleiten(self._gleiten, 0, 1)
        self.anordnen()

    def _lage_setzen(self, wert):
        self.hinein = wert
        self.anordnen()

    def eventFilter(self, objekt, ereignis):
        if ereignis.type() == QEvent.Type.Resize and self.isVisible():
            self.anordnen()
        return False

    def anordnen(self):
        breite = QFontMetrics(self.inhalt.font()).horizontalAdvance(self.inhalt.text()) + 108
        breite = max(280, min(breite, 440, self.parentWidget().width() - 48))
        innen = breite - 44 - 8 - 32 - 6
        hoehe = max(52, self.inhalt.heightForWidth(innen) + 24)
        x = self.parentWidget().width() - breite - 24
        y = self.unterkante() - hoehe - 16 + round(12 * (1 - self.hinein))
        self.setGeometry(x, y, breite, hoehe)

    def paintEvent(self, _):
        maler = maler_fuer(self)
        farbe = stil.FEHLER if self.art == "fehler" else stil.AKZENT
        stil.flaeche(maler, self.rect(), stil.ERHOEHT, 12,
                     stil.FEHLER if self.art == "fehler" else QColor(255, 255, 255, 40))
        zeichen = "haken" if self.art == "erfolg" else "achtung"
        stil.symbol(maler, zeichen, 16, (self.height() - 18) / 2, farbe)


class Rueckfrage(QWidget):
    """Frage ueber dem abgedunkelten Fenster. Abbrechen ist vorgewaehlt, Esc bricht ab."""

    def __init__(self, eltern):
        super().__init__(eltern)
        self.ja_tun = None
        self.tafel = _Tafel(self)
        kasten = QVBoxLayout(self.tafel)
        kasten.setContentsMargins(24, 24, 24, 24)
        kasten.setSpacing(12)
        self.titel = text(rolle="bereich")
        self.frage = text(farbe=stil.TEXT2, umbruch=True)
        kasten.addWidget(self.titel)
        kasten.addWidget(self.frage)
        kasten.addSpacing(12)
        zeile = QHBoxLayout()
        zeile.addStretch()
        self.nein = Knopf("Abbrechen")
        self.ja = Knopf("Ja", "haupt")
        zeile.addWidget(self.nein)
        zeile.addWidget(self.ja)
        kasten.addLayout(zeile)
        self.nein.clicked.connect(self.schliessen)
        self.ja.clicked.connect(self._bestaetigt)
        eltern.installEventFilter(self)
        self.hide()

    def fragen(self, titel, frage, knopf, ja_tun):
        self.ja_tun = ja_tun
        self.titel.setText(titel)
        self.frage.setText(frage)
        self.ja.setText(knopf)
        self.ja.setFixedWidth(self.ja.sizeHint().width())
        self.vorher = QApplication.focusWidget()
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self._anordnen()
        self.nein.setFocus(Qt.FocusReason.TabFocusReason)

    def schliessen(self):
        """Blendet die Frage aus und gibt den Fokus dorthin zurueck, wo er war."""
        ziel = self.vorher or self.window()
        ziel.setFocus(Qt.FocusReason.OtherFocusReason)
        self.hide()

    def _bestaetigt(self):
        self.schliessen()
        self.ja_tun()

    def _anordnen(self):
        hoehe = self.tafel.layout().heightForWidth(420)
        self.tafel.setGeometry(0, 0, 420, hoehe)
        self.tafel.move(self.rect().center() - QPoint(210, hoehe // 2))

    def eventFilter(self, objekt, ereignis):
        if ereignis.type() == QEvent.Type.Resize and self.isVisible():
            self.setGeometry(objekt.rect())
            self._anordnen()
        return False

    def focusNextPrevChild(self, _):
        """Tab bleibt zwischen den zwei Knoepfen."""
        ziel = self.ja if self.nein.hasFocus() else self.nein
        ziel.setFocus(Qt.FocusReason.TabFocusReason)
        return True

    def keyPressEvent(self, ereignis):
        if ereignis.key() == Qt.Key.Key_Escape:
            self.schliessen()

    def mousePressEvent(self, _):
        pass        # Klicks nicht an das Fenster darunter weitergeben

    def paintEvent(self, _):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 160))


class _Tafel(QWidget):
    def paintEvent(self, _):
        maler = maler_fuer(self)
        stil.flaeche(maler, self.rect(), stil.FLAECHE, 12, QColor(255, 255, 255, 34))


class Uebergang(QWidget):
    """Blendet das Bild der alten Seite ueber der neuen aus."""

    def __init__(self, eltern):
        super().__init__(eltern)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.bild = None
        self.deckung = 0.0
        self._blende = stil.animation(self, stil.LANG, self._deckung_setzen)
        self._blende.finished.connect(self.hide)
        self.hide()

    def starten(self, bild):
        self.bild = bild
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        stil.gleiten(self._blende, 1, 0)

    def _deckung_setzen(self, wert):
        self.deckung = wert
        self.update()

    def paintEvent(self, _):
        maler = QPainter(self)
        maler.setOpacity(self.deckung)
        maler.drawPixmap(0, 0, self.bild)
