"""Zuschneiden: welcher Teil des Bildes und welche Bilder eines GIFs aufs Display kommen."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from ..tastatur import MAX_BILDER
from . import stil
from .bausteine import Fokus, Knopf, Schalter, maler_fuer, text
from .displaybild import Displaybild

KLEINSTER = 0.1         # kleinster Ausschnitt, als Anteil des groessten


def zwischen(wert, von, bis):
    return max(von, min(bis, wert))


class Ausschnitt(Fokus, QWidget):
    """Das ganze Bild mit einem verschiebbaren Rahmen im Format des Displays.

    Der Rahmen steht in self.feld als (x, y, breite, hoehe), alles Anteile von 0 bis 1.
    None heisst: ganzes Bild mit schwarzem Rand.
    """
    GRIFF = 14

    def __init__(self):
        super().__init__()
        self.bild, self.feld, self.verhaeltnis = None, None, 1.0
        self.griff = None               # "rahmen", (richtung_x, richtung_y) oder None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Ausschnitt. Pfeiltasten verschieben, Plus und Minus ändern die Größe.")

    def oeffnen(self, groesse, feld):
        self.groesse = groesse
        self.verhaeltnis = groesse.width() * 9 / (groesse.height() * 16)    # hoehe = breite * verhaeltnis
        self.groesste = min(1.0, 1 / self.verhaeltnis)
        self.griff = None
        self.feld = feld

    def groesster(self):
        breite, hoehe = self.groesste, min(1.0, self.groesste * self.verhaeltnis)
        return (1 - breite) / 2, (1 - hoehe) / 2, breite, hoehe

    def feld_setzen(self, feld):
        self.feld = feld
        self.update()

    def verschieben(self, x, y):
        _, _, breite, hoehe = self.feld
        self.feld_setzen((zwischen(x, 0, 1 - breite), zwischen(y, 0, 1 - hoehe), breite, hoehe))

    def vergroessern(self, faktor):
        """Aendert die Groesse um die Mitte des Rahmens."""
        x, y, alt_b, alt_h = self.feld
        breite = zwischen(alt_b * faktor, self.groesste * KLEINSTER, self.groesste)
        hoehe = min(1.0, breite * self.verhaeltnis)
        self.feld = x, y, breite, hoehe
        self.verschieben(x + (alt_b - breite) / 2, y + (alt_h - hoehe) / 2)

    # ---------------------------------------------------------- Umrechnen

    def _bildflaeche(self):
        """Wo das Bild im Widget liegt."""
        schirm = QRectF(self.rect()).adjusted(*(Displaybild.RAND * r for r in (1, 1, -1, -1)))
        groesse = QSize(self.groesse).toSizeF().scaled(schirm.size(), Qt.AspectRatioMode.KeepAspectRatio)
        flaeche = QRectF(QPointF(0, 0), groesse)
        flaeche.moveCenter(schirm.center())
        return flaeche

    def _rahmen(self):
        f, (x, y, breite, hoehe) = self._bildflaeche(), self.feld
        return QRectF(f.x() + x * f.width(), f.y() + y * f.height(), breite * f.width(), hoehe * f.height())

    def _anteil(self, punkt):
        f = self._bildflaeche()
        return (punkt.x() - f.x()) / f.width(), (punkt.y() - f.y()) / f.height()

    def _griff_bei(self, punkt):
        r = self._rahmen()
        for sx, x in ((-1, r.left()), (1, r.right())):
            for sy, y in ((-1, r.top()), (1, r.bottom())):
                if abs(punkt.x() - x) <= self.GRIFF and abs(punkt.y() - y) <= self.GRIFF:
                    return sx, sy
        return "rahmen"

    # ---------------------------------------------------------- Bedienung

    def mousePressEvent(self, ereignis):
        if self.feld is None or ereignis.button() != Qt.MouseButton.LeftButton:
            return
        self.griff = self._griff_bei(ereignis.position())
        if self.griff == "rahmen":
            px, py = self._anteil(ereignis.position())
            if not self._rahmen().contains(ereignis.position()):    # daneben: Rahmen springt dorthin
                self.verschieben(px - self.feld[2] / 2, py - self.feld[3] / 2)
            self.abstand = px - self.feld[0], py - self.feld[1]

    def mouseMoveEvent(self, ereignis):
        if self.feld is None:
            return
        if self.griff is None:
            self._zeiger(self._griff_bei(ereignis.position()))
            return
        px, py = self._anteil(ereignis.position())
        if self.griff == "rahmen":
            self.verschieben(px - self.abstand[0], py - self.abstand[1])
        else:
            self._ecke_ziehen(px, py)

    def _ecke_ziehen(self, px, py):
        """Die gegenueberliegende Ecke bleibt stehen."""
        sx, sy = self.griff
        x, y, breite, hoehe = self.feld
        fest_x, fest_y = x if sx > 0 else x + breite, y if sy > 0 else y + hoehe
        platz = min(1 - fest_x if sx > 0 else fest_x, (1 - fest_y if sy > 0 else fest_y) / self.verhaeltnis)
        wunsch = max((px - fest_x) * sx, (py - fest_y) * sy / self.verhaeltnis)
        breite = min(platz, max(self.groesste * KLEINSTER, wunsch))
        hoehe = breite * self.verhaeltnis
        self.feld = x, y, breite, hoehe
        self.verschieben(fest_x if sx > 0 else fest_x - breite, fest_y if sy > 0 else fest_y - hoehe)

    def mouseReleaseEvent(self, _):
        self.griff = None

    def wheelEvent(self, ereignis):
        if self.feld is not None and self.griff is None:
            self.vergroessern(0.94 ** (ereignis.angleDelta().y() / 120))
        ereignis.accept()

    def keyPressEvent(self, ereignis):
        weg = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1),
               Qt.Key.Key_Down: (0, 1)}.get(ereignis.key())
        faktor = {Qt.Key.Key_Plus: 0.95, Qt.Key.Key_Minus: 1 / 0.95}.get(ereignis.key())
        if self.feld is None or not (weg or faktor):
            super().keyPressEvent(ereignis)
        elif weg:
            self.verschieben(self.feld[0] + weg[0] * 0.01, self.feld[1] + weg[1] * 0.01)
        else:
            self.vergroessern(faktor)

    def _zeiger(self, griff):
        formen = Qt.CursorShape
        if griff == "rahmen":
            self.setCursor(formen.SizeAllCursor)
        else:
            self.setCursor(formen.SizeFDiagCursor if griff[0] == griff[1] else formen.SizeBDiagCursor)

    # ------------------------------------------------------------- Zeichnen

    def paintEvent(self, _):
        if self.bild is None:
            return
        maler = maler_fuer(self)
        maler.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        stil.flaeche(maler, self.rect(), QColor("#0b0c0d"), 16, QColor(255, 255, 255, 34))
        flaeche = self._bildflaeche()
        maler.fillRect(flaeche, QColor("#000000"))
        maler.drawImage(flaeche, self.bild)
        if self.feld is not None:
            self._rahmen_zeichnen(maler, flaeche)
        if self.ring:
            stil.fokusring(maler, self.rect(), 16)

    def _rahmen_zeichnen(self, maler, flaeche):
        rahmen = self._rahmen()
        aussen = QPainterPath()
        aussen.addRect(flaeche)
        innen = QPainterPath()
        innen.addRect(rahmen)
        maler.fillPath(aussen.subtracted(innen), QColor(0, 0, 0, 165))
        maler.setBrush(Qt.BrushStyle.NoBrush)
        # dunkle Linie unter der hellen, damit der Rahmen auf jedem Bild zu sehen ist
        for farbe, duenn, dick in ((QColor(0, 0, 0, 130), 3, 6), (stil.TEXT, 1, 3)):
            maler.setPen(QPen(farbe, duenn))
            maler.drawRect(rahmen)
            maler.setPen(QPen(farbe, dick, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap))
            lang = min(14.0, rahmen.height() / 3)
            for sx, x in ((1, rahmen.left()), (-1, rahmen.right())):
                for sy, y in ((1, rahmen.top()), (-1, rahmen.bottom())):
                    maler.drawLine(QPointF(x, y), QPointF(x + sx * lang, y))
                    maler.drawLine(QPointF(x, y), QPointF(x, y + sy * lang))


class Zeitleiste(Fokus, QWidget):
    """Waehlt Anfang und Ende eines GIFs, hoechstens MAX_BILDER am Stueck. bis zaehlt nicht mehr mit."""
    geaendert = Signal(int)         # Bild, das gerade gezeigt werden soll
    losgelassen = Signal()
    GRIFF = 8

    def __init__(self):
        super().__init__()
        self.anzahl, self.von, self.bis, self.nummer = 1, 0, 1, 0
        self.griff = None           # "von", "bis", "alles" oder None
        self.setFixedHeight(stil.HOEHE)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Anfang und Ende des GIFs")
        self.setToolTip("Pfeiltasten ändern den Anfang, mit Umschalt das Ende")

    def oeffnen(self, anzahl, von, bis):
        self.anzahl, self.von, self.bis, self.griff = anzahl, von, bis, None
        self.update()

    def von_setzen(self, wert):
        self.von = zwischen(wert, 0, self.anzahl - 1)
        self.bis = zwischen(self.bis, self.von + 1, self.von + MAX_BILDER)
        self._melden(self.von)

    def bis_setzen(self, wert):
        self.bis = zwischen(wert, 1, self.anzahl)
        self.von = zwischen(self.von, self.bis - MAX_BILDER, self.bis - 1)
        self._melden(self.bis - 1)

    def schieben(self, wert):
        lang = self.bis - self.von
        self.von = zwischen(wert, 0, self.anzahl - lang)
        self.bis = self.von + lang
        self._melden(self.von)

    def _melden(self, nummer):
        self.update()
        self.geaendert.emit(nummer)

    def _x(self, wert):
        return self.GRIFF + 2 + wert / self.anzahl * (self.width() - 2 * self.GRIFF - 4)

    def _wert(self, x):
        return round((x - self._x(0)) / (self._x(self.anzahl) - self._x(0)) * self.anzahl)

    def mousePressEvent(self, ereignis):
        if ereignis.button() != Qt.MouseButton.LeftButton:
            return
        x = ereignis.position().x()
        zu_von, zu_bis = abs(x - self._x(self.von)), abs(x - self._x(self.bis))
        if self._x(self.von) < x < self._x(self.bis) and min(zu_von, zu_bis) > self.GRIFF + 4:
            self.griff, self.abstand = "alles", self._wert(x) - self.von
        else:
            # liegen beide Griffe uebereinander, entscheidet die Seite
            self.griff = "von" if zu_von < zu_bis or (zu_von == zu_bis and x < self._x(self.von)) else "bis"
        self._ziehen(x)

    def mouseMoveEvent(self, ereignis):
        if self.griff:
            self._ziehen(ereignis.position().x())

    def _ziehen(self, x):
        if self.griff == "alles":
            self.schieben(self._wert(x) - self.abstand)
        elif self.griff == "von":
            self.von_setzen(self._wert(x))
        else:
            self.bis_setzen(self._wert(x))

    def mouseReleaseEvent(self, _):
        if self.griff:
            self.griff = None
            self.losgelassen.emit()

    def keyPressEvent(self, ereignis):
        schritt = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(ereignis.key())
        if not schritt:
            super().keyPressEvent(ereignis)
        elif ereignis.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.bis_setzen(self.bis + schritt)
        else:
            self.von_setzen(self.von + schritt)

    def paintEvent(self, _):
        maler = maler_fuer(self)
        mitte = self.height() / 2
        links, rechts = self._x(self.von), self._x(self.bis)
        stil.flaeche(maler, QRectF(self._x(0), mitte - 2, self._x(self.anzahl) - self._x(0), 4), stil.SCHWEBE, 2)
        stil.flaeche(maler, QRectF(links, mitte - 2, rechts - links, 4), stil.AKZENT, 2)
        stelle = self._x(self.nummer + 0.5)                     # laufendes Bild
        stil.flaeche(maler, QRectF(stelle - 1, mitte - 7, 2, 14), stil.TEXT2, 1)
        maler.setPen(Qt.PenStyle.NoPen)
        maler.setBrush(stil.TEXT)
        for x in (links, rechts):
            maler.drawEllipse(QPointF(x, mitte), self.GRIFF, self.GRIFF)
        if self.ring:
            stil.fokusring(maler, self.rect())


class Zuschnitt(QWidget):
    """Die ganze Zuschneide-Ansicht. Meldet den fertigen Schnitt oder None fuer "nichts geschnitten"."""
    uebernehmen = Signal(object)
    abbrechen = Signal()

    def __init__(self):
        super().__init__()
        self.bilder, self.nummer = [], 0
        kasten = QVBoxLayout(self)
        kasten.setContentsMargins(0, 0, 0, 0)
        kasten.setSpacing(12)
        self.ausschnitt = Ausschnitt()
        kasten.addWidget(self.ausschnitt)
        self.hinweis = text(farbe=stil.TEXT2, umbruch=True)
        kasten.addWidget(self.hinweis)
        self.ganz = Schalter("Ganzes Bild zeigen", an=False)
        kasten.addWidget(self.ganz)

        self.zeit = QWidget()
        zeitkasten = QVBoxLayout(self.zeit)
        zeitkasten.setContentsMargins(0, 0, 0, 0)
        zeitkasten.setSpacing(0)
        self.zeittext = text()
        self.leiste = Zeitleiste()
        zeitkasten.addWidget(self.zeittext)
        zeitkasten.addWidget(self.leiste)
        kasten.addWidget(self.zeit)

        reihe = QHBoxLayout()
        reihe.setSpacing(8)
        self.knopf_ok = Knopf("Übernehmen", "haupt")
        self.knopf_abbrechen = Knopf("Abbrechen")
        reihe.addWidget(self.knopf_ok)
        reihe.addWidget(self.knopf_abbrechen)
        reihe.addStretch()
        kasten.addLayout(reihe)

        self.takt = QTimer(self)
        self.takt.timeout.connect(self._weiter)
        self.ganz.toggled.connect(self._ganz_umschalten)
        self.leiste.geaendert.connect(self._bereich_geaendert)
        self.leiste.losgelassen.connect(self._takt_pruefen)
        self.knopf_ok.clicked.connect(lambda: self.uebernehmen.emit(self.schnitt()))
        self.knopf_abbrechen.clicked.connect(self.abbrechen)

    def breite_setzen(self, breite, hoehe):
        self.ausschnitt.setFixedSize(breite, hoehe)

    def oeffnen(self, bilder, groesse, schnitt, pause):
        """bilder: alle Bilder ungeschnitten, groesse: Pixel im Original, schnitt: bisherige Wahl."""
        self.bilder = bilder
        self.takt.setInterval(pause)
        feld = schnitt["feld"] if schnitt else None
        self.ausschnitt.oeffnen(groesse, feld)
        self.gemerkt = feld or self.ausschnitt.groesster()
        nur_zeit = schnitt is not None and feld is None
        self.ganz.setChecked(nur_zeit)
        self._ganz_umschalten(nur_zeit)
        von, bis = (schnitt["von"], schnitt["bis"]) if schnitt else (0, MAX_BILDER)
        bis = min(bis, len(bilder))
        self.leiste.oeffnen(len(bilder), min(von, bis - 1), bis)
        self.zeit.setVisible(len(bilder) > 1)
        self._bereich_geaendert(self.leiste.von)
        self.ausschnitt.setFocus()

    def schliessen(self):
        self.takt.stop()
        self.bilder, self.ausschnitt.bild = [], None        # gibt den Speicher frei

    def schnitt(self):
        """{"feld", "von", "bis"} oder None, wenn nichts abgeschnitten wird."""
        von, bis = self.leiste.von, self.leiste.bis
        if self.ausschnitt.feld is None and von == 0 and bis == min(len(self.bilder), MAX_BILDER):
            return None
        return {"feld": self.ausschnitt.feld and list(self.ausschnitt.feld), "von": von, "bis": bis}

    def _ganz_umschalten(self, ganz):
        if ganz and self.ausschnitt.feld:
            self.gemerkt = self.ausschnitt.feld
        self.ausschnitt.feld_setzen(None if ganz else self.gemerkt)
        self.ausschnitt.unsetCursor()
        self.hinweis.setText("Das Bild wird eingepasst, Freies wird schwarz." if ganz else
                             "Rahmen verschieben. Ecken oder Mausrad ändern die Größe.")

    def _bereich_geaendert(self, nummer):
        von, bis = self.leiste.von, self.leiste.bis
        anzahl = bis - von
        self.zeittext.setText(f"Bild {von + 1} bis {bis} von {len(self.bilder)}, Upload etwa {anzahl * 9} Sekunden")
        self._zeigen(nummer)
        self._takt_pruefen()

    # ------------------------------------------------------------ Abspielen

    def _zeigen(self, nummer):
        self.nummer = self.leiste.nummer = nummer
        self.ausschnitt.bild = self.bilder[nummer]
        self.ausschnitt.update()
        self.leiste.update()

    def _weiter(self):
        naechstes = self.nummer + 1
        self._zeigen(naechstes if self.leiste.von <= naechstes < self.leiste.bis else self.leiste.von)

    def _takt_pruefen(self):
        """Laeuft nur, wenn etwas zu sehen ist und niemand an der Zeitleiste zieht."""
        if len(self.bilder) > 1 and self.isVisible() and self.leiste.griff is None:
            self.takt.start()
        else:
            self.takt.stop()

    def showEvent(self, _):
        self._takt_pruefen()

    def hideEvent(self, _):
        self.takt.stop()

    def keyPressEvent(self, ereignis):
        if ereignis.key() == Qt.Key.Key_Escape:
            self.abbrechen.emit()
        elif ereignis.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.knopf_ok.click()
        else:
            super().keyPressEvent(ereignis)
