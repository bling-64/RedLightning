"""Selbst gezeichnete Bedienelemente: eine Familie, 36 hoch, Ecken 8."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QConicalGradient, QFontMetrics, QPainter
from PySide6.QtWidgets import QAbstractButton, QAbstractSlider, QHBoxLayout, QLabel, QLineEdit, QWidget

from . import stil

# Ein Fokusring erscheint nur, wenn man mit der Tastatur dorthin gegangen ist.
TASTATURGRUENDE = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason,
                   Qt.FocusReason.ShortcutFocusReason)


class Fokus:
    """Mixin: merkt sich in self.ring, ob der Fokusrahmen zu zeigen ist."""
    ring = False

    def focusInEvent(self, ereignis):
        self.ring = ereignis.reason() in TASTATURGRUENDE
        super().focusInEvent(ereignis)
        self.update()

    def focusOutEvent(self, ereignis):
        self.ring = False
        super().focusOutEvent(ereignis)
        self.update()


class Weich:
    """Mixin: self.schwebe laeuft weich von 0 nach 1, solange die Maus darueber ist."""
    schwebe = 0.0

    def weich_einrichten(self):
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self._weich = stil.animation(self, stil.KURZ, self._schwebe_setzen)

    def _schwebe_setzen(self, wert):
        self.schwebe = wert
        self.update()

    def enterEvent(self, ereignis):
        stil.gleiten(self._weich, self.schwebe, 1)
        super().enterEvent(ereignis)

    def leaveEvent(self, ereignis):
        stil.gleiten(self._weich, self.schwebe, 0)
        super().leaveEvent(ereignis)


def maler_fuer(widget):
    maler = QPainter(widget)
    maler.setRenderHint(QPainter.RenderHint.Antialiasing)
    maler.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    return maler


def text(inhalt="", rolle="text", farbe=stil.TEXT, umbruch=False):
    """Ein Label in einer der vier Schriftrollen."""
    label = QLabel(inhalt)
    label.setFont(stil.schrift(rolle))
    label.setStyleSheet(f"color: {farbe.name()};")
    label.setWordWrap(umbruch)
    return label


class Knopf(Fokus, Weich, QAbstractButton):
    """art: "normal", "haupt" (Sand), "still" (ohne Flaeche) oder "gefahr"."""

    def __init__(self, beschriftung, art="normal", symbol=None):
        super().__init__()
        self.art, self.symbol = art, symbol
        self.setText(beschriftung)
        self.setFont(stil.schrift("text"))
        # Ein Klick nimmt keinen Fokus: sonst springt der Rahmen weiter, wenn der Knopf gesperrt wird
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.weich_einrichten()
        self.setFixedHeight(stil.HOEHE)
        self.setMinimumWidth(self.sizeHint().width())

    def sizeHint(self):
        breite = QFontMetrics(self.font()).horizontalAdvance(self.text())
        rand = 24 if self.art == "still" else 32
        return QSize(breite + rand + (26 if self.symbol else 0), stil.HOEHE)

    def _farben(self):
        """(Grund, Linie, Schrift) passend zu Art und Zustand."""
        if not self.isEnabled():
            return (None if self.art == "still" else stil.FLAECHE), stil.LINIE, stil.BLASS
        anteil = 1.0 if self.isDown() else self.schwebe
        if self.art == "haupt":
            return stil.mischen(stil.AKZENT, stil.AKZENT_HELL, anteil), None, stil.DUNKEL
        if self.art == "still":
            grund = QColor(255, 255, 255, round(18 * anteil))
            return grund, None, stil.mischen(stil.TEXT2, stil.TEXT, anteil)
        schrift = stil.FEHLER if self.art == "gefahr" else stil.TEXT
        return stil.mischen(stil.ERHOEHT, stil.SCHWEBE, anteil), stil.LINIE, schrift

    def paintEvent(self, _):
        maler = maler_fuer(self)
        grund, linie, schrift = self._farben()
        rechteck = QRectF(self.rect())
        if self.isDown():
            rechteck.adjust(0.5, 0.5, -0.5, -0.5)
        stil.flaeche(maler, rechteck, grund, stil.ECKE, linie)
        maler.setPen(schrift)
        if self.symbol:                             # Symbol und Text zusammen mittig
            inhalt = QFontMetrics(self.font()).horizontalAdvance(self.text()) + 26
            x = (self.width() - inhalt) // 2
            stil.symbol(maler, self.symbol, x, (self.height() - 18) / 2, schrift)
            rechteck.setLeft(x + 26)
            maler.drawText(rechteck, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        else:
            maler.drawText(rechteck, Qt.AlignmentFlag.AlignCenter, self.text())
        if self.ring:
            stil.fokusring(maler, self.rect(), farbe=stil.TEXT if self.art == "haupt" else stil.AKZENT)

    def keyPressEvent(self, ereignis):
        if ereignis.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(ereignis)


class Symbolknopf(Knopf):
    """Kleiner Knopf nur mit Symbol, zum Beispiel der Pfeil zum Zuruecksetzen."""

    def __init__(self, symbol, hinweis):
        super().__init__("", "still", symbol)
        self.setToolTip(hinweis)
        self.setAccessibleName(hinweis)
        self.setFixedSize(32, stil.HOEHE)
        regel = self.sizePolicy()
        regel.setRetainSizeWhenHidden(True)     # die Zeile springt beim Ausblenden nicht
        self.setSizePolicy(regel)

    def sizeHint(self):
        return QSize(32, stil.HOEHE)

    def paintEvent(self, _):
        maler = maler_fuer(self)
        grund, _linie, farbe = self._farben()
        stil.flaeche(maler, self.rect(), grund)
        stil.symbol(maler, self.symbol, (self.width() - 18) / 2, (self.height() - 18) / 2, farbe)
        if self.ring:
            stil.fokusring(maler, self.rect())


class Schalter(Fokus, QAbstractButton):
    """An/Aus mit Beschriftung links."""
    BAHN = 34

    def __init__(self, beschriftung, an=True):
        super().__init__()
        self.setText(beschriftung)
        self.setCheckable(True)
        self.setChecked(an)
        self.setFont(stil.schrift("hinweis"))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(self.sizeHint())
        self.lage = float(an)
        self._weg = stil.animation(self, stil.KURZ, self._lage_setzen)
        self.toggled.connect(lambda an: stil.gleiten(self._weg, self.lage, an))

    def sizeHint(self):
        return QSize(QFontMetrics(self.font()).horizontalAdvance(self.text()) + self.BAHN + 14, 28)

    def _lage_setzen(self, wert):
        self.lage = wert
        self.update()

    def paintEvent(self, _):
        maler = maler_fuer(self)
        maler.setPen(stil.TEXT2)
        maler.drawText(self.rect(), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        bahn = QRectF(self.width() - self.BAHN - 2, 5, self.BAHN, 18)
        stil.flaeche(maler, bahn, stil.mischen(stil.SCHWEBE, stil.AKZENT, self.lage), 9)
        maler.setBrush(stil.mischen(stil.TEXT, stil.DUNKEL, self.lage))
        maler.drawEllipse(QPointF(bahn.left() + 9 + 16 * self.lage, bahn.center().y()), 6, 6)
        if self.ring:
            stil.fokusring(maler, bahn.adjusted(-2, -3, 2, 3), 12)


class Regler(Fokus, QAbstractSlider):
    """Duenne Schiene, runder Griff, gefuellter Teil in Sand."""
    GRIFF = 8

    def __init__(self, von, bis, rasten=False):
        super().__init__()
        self.rasten = rasten        # kleine Punkte je Stufe
        self.setOrientation(Qt.Orientation.Horizontal)
        self.setRange(von, bis)
        self.setPageStep(1)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(stil.HOEHE)
        self.setMinimumWidth(100)
        self.lage = 0.0             # gezeichnete Stelle, folgt dem Wert weich
        self._weg = stil.animation(self, stil.KURZ, self._lage_setzen)
        self.valueChanged.connect(self.folgen)

    def _anteil(self):
        return (self.value() - self.minimum()) / (self.maximum() - self.minimum())

    def folgen(self, _=None):
        """Schiebt den Griff zum aktuellen Wert."""
        if self.isVisible():
            stil.gleiten(self._weg, self.lage, self._anteil())
        else:
            self._lage_setzen(self._anteil())

    def _lage_setzen(self, wert):
        self.lage = wert
        self.update()

    def _x(self, anteil):
        return self.GRIFF + 2 + anteil * (self.width() - 2 * self.GRIFF - 4)

    def paintEvent(self, _):
        maler = maler_fuer(self)
        mitte = self.height() / 2
        an = self.isEnabled()
        schiene = QRectF(self._x(0), mitte - 2, self._x(1) - self._x(0), 4)
        stil.flaeche(maler, schiene, stil.SCHWEBE, 2)
        if an:
            stil.flaeche(maler, QRectF(schiene.left(), schiene.top(), self._x(self.lage) - schiene.left(), 4),
                         stil.AKZENT, 2)
        if self.rasten:
            self._punkte(maler, mitte, an)
        griff = QPointF(self._x(self.lage) if an else self._x(0), mitte)
        maler.setPen(Qt.PenStyle.NoPen)
        maler.setBrush(stil.TEXT if an else stil.BLASS)
        maler.drawEllipse(griff, self.GRIFF, self.GRIFF)
        if self.ring:
            stil.flaeche(maler, QRectF(griff.x() - 11, mitte - 11, 22, 22), None, 11, stil.AKZENT, 2)

    def _punkte(self, maler, mitte, an):
        maler.setPen(Qt.PenStyle.NoPen)
        schritte = self.maximum() - self.minimum()
        for i in range(schritte + 1):
            gefuellt = an and i / schritte <= self.lage
            maler.setBrush(stil.DUNKEL if gefuellt else stil.TEXT3)
            maler.drawEllipse(QPointF(self._x(i / schritte), mitte), 1.4, 1.4)

    def _wert_unter(self, x):
        anteil = (x - self._x(0)) / (self._x(1) - self._x(0))
        return round(self.minimum() + max(0.0, min(1.0, anteil)) * (self.maximum() - self.minimum()))

    def mousePressEvent(self, ereignis):
        if ereignis.button() == Qt.MouseButton.LeftButton:
            self.setValue(self._wert_unter(ereignis.position().x()))

    def mouseMoveEvent(self, ereignis):
        if ereignis.buttons() & Qt.MouseButton.LeftButton:
            self.setValue(self._wert_unter(ereignis.position().x()))

    def wheelEvent(self, ereignis):
        ereignis.ignore()           # kein versehentliches Verstellen beim Scrollen


class Farbplaetze(Fokus, QWidget):
    """Die acht Farbwahlen eines Effekts: Platz 1-6 (Farbton unbekannt), Weiss, Bunt."""
    gewaehlt = Signal(int)
    NAMEN = [f"Farbplatz {i}" for i in range(1, 7)] + ["Weiß", "Bunt"]
    FELD, ABSTAND = 28, 6

    def __init__(self):
        super().__init__()
        self.wert = 7
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFont(stil.schrift("hinweis"))
        self.setFixedSize(8 * self.FELD + 7 * self.ABSTAND + 4, stil.HOEHE)

    def setzen(self, wert):
        self.wert = wert
        self.setToolTip(self.NAMEN[wert])
        self.setAccessibleName("Farbe: " + self.NAMEN[wert])
        self.update()

    def _waehlen(self, wert):
        if 0 <= wert < 8 and wert != self.wert:
            self.setzen(wert)
            self.gewaehlt.emit(wert)

    def _rechteck(self, i):
        return QRectF(2 + i * (self.FELD + self.ABSTAND), (self.height() - self.FELD) / 2, self.FELD, self.FELD)

    def paintEvent(self, _):
        maler = maler_fuer(self)
        for i in range(8):
            self._feld_zeichnen(maler, i)

    def _feld_zeichnen(self, maler, i):
        kreis = self._rechteck(i).adjusted(3, 3, -3, -3)
        an = self.isEnabled()
        maler.setPen(Qt.PenStyle.NoPen)
        if i < 6:
            maler.setBrush(stil.ERHOEHT)
        elif i == 6:
            maler.setBrush(QColor("#f2f2f0"))
        else:
            maler.setBrush(self._regenbogen(kreis.center()))
        maler.setOpacity(1.0 if an else 0.3)
        maler.drawEllipse(kreis)
        if i < 6:
            maler.setPen(stil.TEXT)
            maler.drawText(kreis, Qt.AlignmentFlag.AlignCenter, str(i + 1))
        maler.setOpacity(1.0)
        if an and i == self.wert:
            farbe = stil.TEXT if self.ring else stil.AKZENT
            stil.flaeche(maler, self._rechteck(i), None, self.FELD / 2, farbe, 2)

    def _regenbogen(self, mitte):
        verlauf = QConicalGradient(mitte, 90)
        for i in range(7):
            verlauf.setColorAt(i / 6, QColor.fromHsvF((i % 6) / 6, 0.75, 0.95))
        return verlauf

    def mousePressEvent(self, ereignis):
        for i in range(8):
            if self._rechteck(i).adjusted(-3, -4, 3, 4).contains(ereignis.position()):
                self._waehlen(i)

    def keyPressEvent(self, ereignis):
        schritt = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(ereignis.key())
        if schritt:
            self._waehlen(self.wert + schritt)
        else:
            super().keyPressEvent(ereignis)


class Fortschritt(QWidget):
    """Schmaler Balken von 0 bis 1."""

    def __init__(self):
        super().__init__()
        self.wert = 0.0
        self.setFixedHeight(6)

    def setzen(self, wert):
        self.wert = wert
        self.update()

    def paintEvent(self, _):
        maler = maler_fuer(self)
        if self.wert > 0:                   # ohne laufende Uebertragung unsichtbar
            stil.flaeche(maler, self.rect(), stil.ERHOEHT, 3)
            stil.flaeche(maler, QRectF(0, 0, max(6, self.width() * self.wert), 6), stil.AKZENT, 3)


class Zahlenfeld(QLineEdit):
    def __init__(self, wert, breite=72):
        super().__init__(str(wert))
        self.setFont(stil.schrift("text"))
        self.setFixedSize(breite, stil.HOEHE)
        self.setMaxLength(4)

    def zahl(self):
        """Die Eingabe als Zahl, oder None."""
        try:
            return int(self.text())
        except ValueError:
            return None


class Zeile(QWidget):
    """Beschriftung, Bedienelement, Wert und Zuruecksetzen auf einer Grundlinie."""

    def __init__(self, beschriftung, element, mit_wert=True):
        super().__init__()
        self.element = element
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(0, 0, 0, 0)
        zeile.setSpacing(8)
        self.name = text(beschriftung, farbe=stil.TEXT2)
        self.name.setFixedSize(80, stil.HOEHE)
        zeile.addWidget(self.name)
        zeile.addWidget(element)
        self.wert = None
        if mit_wert:
            self.wert = text()
            self.wert.setFixedSize(48, stil.HOEHE)
            self.wert.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            zeile.addWidget(self.wert)
        self.reset = Symbolknopf("zurueck", f"{beschriftung} auf Standard")
        zeile.addWidget(self.reset)
        zeile.addStretch()

    def zeigen(self, wert_text, aktiv, abweichend):
        self.element.setEnabled(aktiv)
        if self.wert is not None:
            self.wert.setText(wert_text if aktiv else "–")
        self.reset.setVisible(aktiv and abweichend)
