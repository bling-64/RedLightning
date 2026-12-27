"""Die gezeichnete K95: Gehaeuse, Tastenkappen, Licht in den Fugen, Display und Drehrad."""
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTime, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QWidget

from ..tasten import TASTEN
from . import stil, vorschau
from .bausteine import Fokus, maler_fuer

BREITE = 20.2           # Gehaeuse in Tastenbreiten (19,5 plus Rand)
HOEHE = 6.95
RAND = 0.35
RUHEZEIT = 1.3          # dieser Augenblick wird bei angehaltener Vorschau gezeigt

# Kappenfarben: (Seite, Oberseite, Schrift)
ANTHRAZIT = (QColor("#1f2022"), QColor("#313235"), QColor("#d9b77a"))
GRAU = (QColor("#46484c"), QColor("#5d6064"), QColor("#f2f2f0"))
SAND = (QColor("#b0946a"), QColor("#e6c594"), QColor("#1e170c"))

GRAUE = {"F5", "F6", "F7", "F8", "Entf", "Rück", "Tab", "Caps", "Shift", "Shift R", "Strg", "Strg R",
         "Win", "Alt", "AltGr", "Fn", "Num", "N/", "N*", "N-", "N+"}
SANDIGE = {"Esc", "Enter", "Leertaste", "↑", "↓", "←", "→", "N Ent"}
AUFSCHRIFT = {"N Ent": "Enter", "Shift R": "Shift", "Strg R": "Strg", "N/": "÷", "N*": "×", "N-": "−",
              "N+": "+", "Leertaste": ""}


def aufschrift(name):
    if name in AUFSCHRIFT:
        return AUFSCHRIFT[name]
    return name[1:] if len(name) == 2 and name[0] == "N" else name


def kappe(name):
    return SAND if name in SANDIGE else GRAU if name in GRAUE else ANTHRAZIT


def schrift_auf(farbe):
    """Schwarz oder Weiss, je nachdem, was auf der Farbe besser lesbar ist."""
    def linear(wert):
        return wert / 12.92 if wert <= 0.04045 else ((wert + 0.055) / 1.055) ** 2.4

    hell = (0.2126 * linear(farbe.redF()) + 0.7152 * linear(farbe.greenF())
            + 0.0722 * linear(farbe.blueF()))
    return QColor("#000000") if hell > 0.179 else QColor("#ffffff")


class Tastaturbild(Fokus, QWidget):
    """Zwei Arten: Live-Licht eines Effekts oder Bemalen (malen = True)."""
    strich_anfang = Signal()
    gemalt = Signal(int)        # LED-Nummer

    def __init__(self):
        super().__init__()
        self.malen = False
        self.bewegen = True
        self.modus, self.helligkeit, self.tempo, self.farbe = 11, 4, 4, 7
        self.farben = {}
        self.display_bild = None
        self.unter_maus = None
        self.cursor_led = TASTEN[0][1]
        self.streifen_lage = None       # Lichtstreifen nach dem Speichern, 0 bis 1
        self.bilder_gezeichnet = 0
        self.zeichenzeit = 0.0          # Summe in Sekunden, fuer Messungen
        self._schicht = None            # zwischengespeicherte Kappen
        self._beginn = time.monotonic()
        self.takt = QTimer(self, interval=34)       # hoechstens 30 Bilder pro Sekunde
        self.takt.setTimerType(Qt.TimerType.PreciseTimer)    # sonst ruckelt es unter Windows
        self.takt.timeout.connect(self.update)
        self.uhr = QTimer(self, interval=1000)
        self.uhr.timeout.connect(self.update)
        self._streifen = stil.animation(self, 800, self._streifen_setzen)
        self._streifen.finished.connect(lambda: self._streifen_setzen(None))
        self.setMouseTracking(True)
        self.setAccessibleName("Tastatur")

    # ------------------------------------------------------------ Zustand

    def licht_setzen(self, modus, helligkeit, tempo, farbe):
        self.modus, self.helligkeit, self.tempo, self.farbe = modus, helligkeit, tempo, farbe
        self._schicht = None
        self.takt_pruefen()
        self.update()

    def farben_setzen(self, farben):
        self.farben = farben
        self._schicht = None
        self.update()

    def malen_setzen(self, malen):
        self.malen = malen
        self.unter_maus = None
        self._schicht = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if malen else Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor if malen else Qt.CursorShape.ArrowCursor)
        self.takt_pruefen()
        self.update()

    def bewegen_setzen(self, bewegen):
        self.bewegen = bewegen
        self.takt_pruefen()
        self.update()

    def takt_pruefen(self):
        """Die Animation laeuft nur, wenn man sie auch sehen kann."""
        sichtbar = self.isVisible() and not self.window().isMinimized()
        laeuft = sichtbar and self.bewegen and not self.malen and self.modus not in vorschau.STILL
        if laeuft != self.takt.isActive():
            self.takt.start() if laeuft else self.takt.stop()
        self.uhr.start() if sichtbar else self.uhr.stop()

    def showEvent(self, _):
        self.takt_pruefen()

    def hideEvent(self, _):
        self.takt.stop()
        self.uhr.stop()

    def streifen(self):
        stil.gleiten(self._streifen, 0, 1)

    def _streifen_setzen(self, wert):
        self.streifen_lage = wert
        self.update()

    # ------------------------------------------------------------ Masse

    def einheit(self):
        return min(self.width() / BREITE, self.height() / HOEHE)

    def _ursprung(self):
        u = self.einheit()
        return QPointF((self.width() - BREITE * u) / 2, (self.height() - HOEHE * u) / 2)

    def _zelle(self, x, y, b, h):
        u, o = self.einheit(), self._ursprung()
        return QRectF(o.x() + (x + RAND) * u, o.y() + (y + RAND) * u, b * u, h * u)

    def _sockel(self, zelle):
        fuge = max(1.5, self.einheit() * 0.06)
        return zelle.adjusted(fuge, fuge, -fuge, -fuge)

    def _oberseite(self, sockel):
        u = self.einheit()
        return sockel.adjusted(u * 0.075, u * 0.04, -u * 0.075, -u * 0.14)

    def taste_rechteck(self, led):
        for _, nummer, x, y, b, h in TASTEN:
            if nummer == led:
                return self._sockel(self._zelle(x, y, b, h))

    def taste_bei(self, punkt):
        for _, led, x, y, b, h in TASTEN:
            if self._zelle(x, y, b, h).contains(punkt):
                return led
        return None

    # ------------------------------------------------------------ Zeichnen

    def _licht(self):
        """Je Taste die Farbe des Lichts darunter, Deckkraft = Staerke."""
        if self.malen or self.modus == 21:
            staerke = 0.4 if self.malen else 0.35 + self.helligkeit * 0.16
            return {led: QColor(r, g, b, round(255 * staerke * max(r, g, b) / 255))
                    for led, (r, g, b) in self.farben.items()}
        zeit = time.monotonic() - self._beginn if self.takt.isActive() else RUHEZEIT
        dimmer = 0.35 + self.helligkeit * 0.1625
        werte = vorschau.berechne(self.modus, zeit, self.tempo, self.farbe)
        return {led: QColor.fromHsvF(ton, satt, 1.0, staerke * dimmer)
                for led, (ton, satt, staerke) in werte.items()}

    def paintEvent(self, _):
        beginn = time.perf_counter()
        maler = maler_fuer(self)
        self._gehaeuse(maler)
        self._licht_zeichnen(maler)
        maler.drawPixmap(0, 0, self._kappen())
        self._display(maler)
        self._drehrad(maler)
        if self.streifen_lage is not None:
            self._streifen_zeichnen(maler)
        if self.malen:
            self._auswahl(maler)
        maler.end()
        self.bilder_gezeichnet += 1
        self.zeichenzeit += time.perf_counter() - beginn

    def _gehaeuse(self, maler):
        u, o = self.einheit(), self._ursprung()
        aussen = QRectF(o.x(), o.y(), BREITE * u, HOEHE * u)
        stil.flaeche(maler, aussen, QColor("#0b0c0d"), u * 0.35, QColor(255, 255, 255, 34))
        if self.ring:
            stil.fokusring(maler, aussen, u * 0.35)

    def _licht_zeichnen(self, maler):
        licht = self._licht()
        maler.setPen(Qt.PenStyle.NoPen)
        ecke = self.einheit() * 0.17
        for _, led, x, y, b, h in TASTEN:
            farbe = licht.get(led)
            if farbe is None or farbe.alpha() == 0:
                continue
            zelle = self._zelle(x, y, b, h)
            schimmer = QColor(farbe)
            schimmer.setAlphaF(farbe.alphaF() * 0.38)
            maler.setBrush(schimmer)                        # weit: Schein auf dem Gehaeuse
            maler.drawRoundedRect(zelle.adjusted(-1, -1, 1, 1), ecke, ecke)
            maler.setBrush(farbe)                           # eng: Rand unter der Kappe
            maler.drawRoundedRect(self._sockel(zelle).adjusted(-1.2, -0.6, 1.2, 1.8), ecke, ecke)

    def _kappen(self):
        """Alle Kappen als ein Bild, nur bei Groessen- oder Farbwechsel neu gezeichnet."""
        dpr = self.devicePixelRatioF()
        schluessel = (self.width(), self.height(), dpr)
        if self._schicht is None or self._schicht[0] != schluessel:
            bild = QPixmap(round(self.width() * dpr), round(self.height() * dpr))
            bild.setDevicePixelRatio(dpr)
            bild.fill(Qt.GlobalColor.transparent)
            maler = QPainter(bild)
            maler.setRenderHint(QPainter.RenderHint.Antialiasing)
            maler.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            for name, led, x, y, b, h in TASTEN:
                self._kappe_zeichnen(maler, name, led, self._zelle(x, y, b, h))
            maler.end()
            self._schicht = (schluessel, bild)
        return self._schicht[1]

    def _kappe_zeichnen(self, maler, name, led, zelle):
        u = self.einheit()
        seite, oben, schrift = kappe(name)
        if self.malen and led in self.farben:
            oben = stil.mischen(QColor(*self.farben[led]), QColor("#000000"), 0.08)    # matte Kappe
            seite, schrift = oben.darker(210), schrift_auf(oben)
        sockel = self._sockel(zelle)
        flaeche = self._oberseite(sockel)
        stil.flaeche(maler, sockel, seite, u * 0.14)
        stil.flaeche(maler, flaeche, oben, u * 0.11, QColor(255, 255, 255, 22))
        maler.setPen(schrift)
        self._beschriften(maler, aufschrift(name), flaeche)

    def _beschriften(self, maler, wort, flaeche):
        """Die Schrift waechst mit der Tastatur und wird kleiner, bevor etwas abgeschnitten wird."""
        groesse = max(11, min(15, round(self.einheit() * 0.3)))
        if len(wort) == 1 and not wort.isalnum():
            groesse += 2            # Pfeile und Rechenzeichen
        schrift = stil.schrift("hinweis", groesse)
        while groesse > 7 and QFontMetricsF(schrift).horizontalAdvance(wort) > flaeche.width() - 2:
            groesse -= 1
            schrift.setPixelSize(groesse)
        maler.setFont(schrift)
        maler.drawText(flaeche, Qt.AlignmentFlag.AlignCenter, wort)

    def _display(self, maler):
        u = self.einheit()
        rahmen = self._zelle(15.55, -0.04, 2.2, 1.08)
        stil.flaeche(maler, rahmen, QColor("#1a1b1d"), u * 0.16, QColor(255, 255, 255, 30))
        schirm = QRectF(0, 0, u * 1.6, u * 0.9)
        schirm.moveCenter(rahmen.center())
        maler.fillRect(schirm, QColor("#000000"))
        if self.display_bild is not None:
            maler.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            maler.drawImage(schirm, self.display_bild)
            return
        maler.setPen(QColor("#f2f2f0"))
        maler.setFont(stil.schrift("bereich", max(9, round(u * 0.34))))
        maler.drawText(schirm, Qt.AlignmentFlag.AlignCenter, QTime.currentTime().toString("HH:mm:ss"))

    def _drehrad(self, maler):
        u = self.einheit()
        mitte = self._zelle(18.95, 0.5, 0, 0).topLeft()
        maler.setPen(Qt.PenStyle.NoPen)
        for farbe, radius in (("#8f7b5b", 0.52), ("#cbb08a", 0.47), ("#e3caa0", 0.37)):
            maler.setBrush(QColor(farbe))
            maler.drawEllipse(mitte, u * radius, u * radius)

    def _streifen_zeichnen(self, maler):
        u, o = self.einheit(), self._ursprung()
        gehaeuse = QPainterPath()
        gehaeuse.addRoundedRect(QRectF(o.x(), o.y(), BREITE * u, HOEHE * u), u * 0.35, u * 0.35)
        maler.save()
        maler.setClipPath(gehaeuse)
        maler.setPen(Qt.PenStyle.NoPen)
        x = o.x() + (self.streifen_lage * (BREITE + 8) - 4) * u
        for breite, deckung in ((2.2, 16), (1.2, 22), (0.4, 40)):
            band = QPainterPath()
            links = x - breite * u / 2
            band.moveTo(links + 1.5 * u, o.y())
            band.lineTo(links + (1.5 + breite) * u, o.y())
            band.lineTo(links + (breite - 1.5) * u, o.y() + HOEHE * u)
            band.lineTo(links - 1.5 * u, o.y() + HOEHE * u)
            maler.fillPath(band, QColor(255, 240, 215, deckung))
        maler.restore()

    def _auswahl(self, maler):
        """Rahmt die Taste unter der Maus ein, sonst die mit den Pfeiltasten gewaehlte."""
        led = self.unter_maus
        if led is None and self.hasFocus():
            led = self.cursor_led
        if led is not None:
            rechteck = self.taste_rechteck(led).adjusted(-1.5, -1.5, 1.5, 1.5)
            stil.flaeche(maler, rechteck, None, self.einheit() * 0.17, stil.TEXT, 2)

    # ------------------------------------------------------------ Bedienung

    def _malen_bei(self, punkt):
        led = self.taste_bei(punkt)
        if led is not None:
            self.cursor_led = led
            self.gemalt.emit(led)

    def mousePressEvent(self, ereignis):
        if self.malen and ereignis.button() == Qt.MouseButton.LeftButton:
            self.strich_anfang.emit()
            self._malen_bei(ereignis.position())

    def mouseMoveEvent(self, ereignis):
        if not self.malen:
            return
        self.unter_maus = self.taste_bei(ereignis.position())
        if ereignis.buttons() & Qt.MouseButton.LeftButton:
            self._malen_bei(ereignis.position())
        self.update()

    def leaveEvent(self, _):
        self.unter_maus = None
        self.update()

    def keyPressEvent(self, ereignis):
        richtung = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
                    Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}.get(ereignis.key())
        if self.malen and richtung:
            self._cursor_bewegen(*richtung)
        elif self.malen and ereignis.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return):
            self.strich_anfang.emit()
            self.gemalt.emit(self.cursor_led)
        else:
            super().keyPressEvent(ereignis)

    def _cursor_bewegen(self, dx, dy):
        """Springt zur naechsten Taste in Pfeilrichtung."""
        x, y = vorschau.MITTEN[self.cursor_led]
        ziele = []
        for led, (mx, my) in vorschau.MITTEN.items():
            vor = (mx - x) * dx + (my - y) * dy
            if vor > 0.1:
                quer = abs((mx - x) * dy) + abs((my - y) * dx)
                ziele.append((vor + 3 * quer, led))
        if ziele:
            self.cursor_led = min(ziele)[1]
            self.unter_maus = None
            self.update()
