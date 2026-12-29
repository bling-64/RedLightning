"""Die Inhalte der vier Bereiche. Sie zeigen nur an und melden Wuensche als Signal."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from ..tastatur import MAX_ENTPRELLUNG, SCHLAFZEITEN, schlaf_text
from ..tasten import EFFEKTE, STANDARD, ZONEN, TASTEN
from . import stil
from .bausteine import Farbplaetze, Fortschritt, Knopf, Regler, Zahlenfeld, Zeile, text
from .bilder import PAUSE
from .displaybild import Displaybild
from .farbfeld import Farbfeld, Farbreihe
from .liste import Liste
from .schnellwahl import Schnellwahl
from .zuschnitt import Zuschnitt

MODI = [effekt[0] for effekt in EFFEKTE.values()]
PINSEL_VORSCHLAEGE = [(230, 197, 148), (255, 255, 255), (255, 60, 50), (255, 150, 30), (80, 220, 100),
                      (40, 200, 230), (70, 110, 255), (190, 90, 255)]


def zeile(*elemente, abstand=8):
    """Eine waagrechte Reihe, links buendig. Zahlen sind feste Abstaende."""
    reihe = QHBoxLayout()
    reihe.setContentsMargins(0, 0, 0, 0)
    reihe.setSpacing(abstand)
    for element in elemente:
        if isinstance(element, int):
            reihe.addSpacing(element)
        else:
            reihe.addWidget(element, 0, Qt.AlignmentFlag.AlignVCenter)
    reihe.addStretch()
    return reihe


def spalte(eltern=None, abstand=8):
    kasten = QVBoxLayout(eltern)
    kasten.setContentsMargins(0, 0, 0, 0)
    kasten.setSpacing(abstand)
    return kasten


class SeiteLicht(QWidget):
    effekt_gewaehlt = Signal(int)           # Modus
    geaendert = Signal(str, int)            # Name des Werts, neuer Wert

    def __init__(self):
        super().__init__()
        aussen = QHBoxLayout(self)
        aussen.setContentsMargins(0, 0, 0, 0)
        aussen.setSpacing(24)
        self.liste = Liste(EFFEKTE)
        self.liste.gewaehlt.connect(lambda i: self.effekt_gewaehlt.emit(MODI[i]))
        aussen.addWidget(self.liste)
        formular = QWidget()
        formular.setMaximumWidth(520)
        rechts = spalte(formular, abstand=8)
        aussen.addWidget(formular, 1)
        aussen.addStretch()

        self.hell = self._regler_zeile("Helligkeit", "helligkeit")
        self.tempo = self._regler_zeile("Tempo", "tempo")
        self.plaetze = Farbplaetze()
        self.farbe = Zeile("Farbe", self.plaetze, mit_wert=False)
        self.plaetze.gewaehlt.connect(lambda w: self.geaendert.emit("farbe", w))
        self.farbe.reset.clicked.connect(lambda: self.geaendert.emit("farbe", STANDARD["farbe"]))
        for reihe in (self.hell, self.tempo, self.farbe):
            rechts.addWidget(reihe)
        self.hinweis = text(rolle="hinweis", farbe=stil.TEXT3, umbruch=True)
        self.hinweis.setContentsMargins(88, 0, 0, 0)
        rechts.addWidget(self.hinweis)
        rechts.addStretch()

    def _regler_zeile(self, beschriftung, name):
        regler = Regler(1, 5, rasten=True)
        regler.setAccessibleName(beschriftung)
        reihe = Zeile(beschriftung, regler)
        reihe.layout().setStretchFactor(regler, 100)
        regler.valueChanged.connect(lambda stufe: self.geaendert.emit(name, stufe - 1))
        reihe.reset.clicked.connect(lambda: regler.setValue(STANDARD[name] + 1))
        return reihe

    def zeigen(self, entwurf):
        modus = entwurf["modus"]
        _, hat_tempo, hat_farbe = list(EFFEKTE.values())[MODI.index(modus)]
        hat = {"helligkeit": modus != 0, "tempo": hat_tempo, "farbe": hat_farbe}
        self.liste.setzen(MODI.index(modus))
        for reihe, name in ((self.hell, "helligkeit"), (self.tempo, "tempo")):
            reihe.element.blockSignals(True)
            reihe.element.setValue(entwurf[name] + 1)
            reihe.element.blockSignals(False)
            reihe.element.folgen()
            reihe.zeigen(f"{entwurf[name] + 1} von 5", hat[name], entwurf[name] != STANDARD[name])
        self.plaetze.setzen(entwurf["farbe"])
        self.farbe.zeigen("", hat["farbe"], entwurf["farbe"] != STANDARD["farbe"])
        self.hinweis.setText(self._hinweistext(hat, entwurf["farbe"]))

    def _hinweistext(self, hat, farbe):
        fehlt = [wort for wort, name in (("Helligkeit", "helligkeit"), ("Tempo", "tempo"), ("Farbe", "farbe"))
                 if not hat[name]]
        saetze = []
        if hat["farbe"]:
            saetze.append(f"Gewählt: {Farbplaetze.NAMEN[farbe]}" + (", Farbton unbekannt." if farbe < 6 else "."))
        if fehlt:
            saetze.append(f"Nicht einstellbar bei diesem Effekt: {', '.join(fehlt)}.")
        return " ".join(saetze)


class SeiteTasten(QWidget):
    fuellen = Signal(list)          # LED-Nummern
    rueckgaengig = Signal()
    uebertragen = Signal()
    weiss = Signal()

    def __init__(self):
        super().__init__()
        self.pinsel = PINSEL_VORSCHLAEGE[0]
        aussen = QHBoxLayout(self)
        aussen.setContentsMargins(0, 0, 0, 0)
        aussen.setSpacing(24)
        self.feld = Farbfeld()
        aussen.addWidget(self.feld, 0, Qt.AlignmentFlag.AlignTop)
        rechts = spalte(abstand=12)
        aussen.addLayout(rechts, 1)

        self.probe = QFrame()
        self.probe.setFixedSize(stil.HOEHE, stil.HOEHE)
        self.hex = QLineEdit()
        self.hex.setFixedSize(92, stil.HOEHE)
        self.hex.setMaxLength(7)
        self.hex.setFont(stil.schrift("text"))
        self.hex.setAccessibleName("Farbe als Hex-Wert")
        self.reihe = Farbreihe(PINSEL_VORSCHLAEGE)
        rechts.addLayout(zeile(self.probe, self.hex, 8, self.reihe))

        knoepfe = []
        for name, leds in dict(Alle=[t[1] for t in TASTEN], **ZONEN).items():
            knopf = Knopf(name)
            knopf.setToolTip(f"{name} mit der Farbe füllen")
            knopf.clicked.connect(lambda _=False, l=leds: self.fuellen.emit(list(l)))
            knoepfe.append(knopf)
        rechts.addLayout(zeile(*knoepfe, abstand=6))

        self.knopf_zurueck = Knopf("Rückgängig", symbol="zurueck")
        self.knopf_zurueck.setToolTip("Strg+Z")
        self.knopf_weiss = Knopf("Alle weiß", "still")
        self.knopf_uebertragen = Knopf("Auf Tastatur übertragen", "still")
        self.knopf_zurueck.clicked.connect(self.rueckgaengig)
        self.knopf_weiss.clicked.connect(self.weiss)
        self.knopf_uebertragen.clicked.connect(self.uebertragen)
        rechts.addLayout(zeile(self.knopf_zurueck, self.knopf_weiss, self.knopf_uebertragen, abstand=6))
        rechts.addWidget(text("Die Tastatur verrät ihre Farben nicht. Zu sehen sind die zuletzt von diesem PC "
                              "gespeicherten.", "hinweis", stil.TEXT3, umbruch=True))
        rechts.addStretch()

        self.feld.gewaehlt.connect(lambda rgb: self.pinsel_setzen(rgb, self.feld))
        self.reihe.gewaehlt.connect(self.pinsel_setzen)
        self.hex.editingFinished.connect(self._hex_uebernehmen)
        self.pinsel_setzen(self.pinsel)

    def pinsel_setzen(self, rgb, quelle=None):
        self.pinsel = tuple(rgb)
        if quelle is not self.feld:
            self.feld.setzen(self.pinsel)
        self.hex.setText("#%02X%02X%02X" % self.pinsel)
        self.probe.setStyleSheet("background: #%02x%02x%02x; border: 1px solid #45464a; border-radius: 8px;"
                                 % self.pinsel)
        self.reihe.markieren(self.pinsel)

    def _hex_uebernehmen(self):
        wort = self.hex.text().strip().lstrip("#")
        try:
            if len(wort) != 6:
                raise ValueError
            self.pinsel_setzen(tuple(bytes.fromhex(wort)))
        except ValueError:
            self.pinsel_setzen(self.pinsel)     # ungueltig: alten Wert zeigen


class SeiteDisplay(QWidget):
    oeffnen = Signal()
    zuschneiden = Signal()
    datei = Signal(str)             # hineingezogene Datei
    laden = Signal()
    neu_verbinden = Signal()

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        mitte = QHBoxLayout(self)           # eine Spalte, so breit wie das Display, mittig
        mitte.setContentsMargins(0, 0, 0, 0)
        self.spalte = QWidget()
        mitte.addStretch()
        mitte.addWidget(self.spalte)
        mitte.addStretch()
        aussen = spalte(self.spalte)
        self.normal = QWidget()             # beim Zuschneiden ersetzt durch self.zuschnitt
        aussen.addWidget(self.normal)
        self.zuschnitt = Zuschnitt()
        self.zuschnitt.hide()
        aussen.addWidget(self.zuschnitt)
        aussen.addStretch()
        kasten = spalte(self.normal, abstand=12)
        self.bild = Displaybild()
        kasten.addWidget(self.bild)
        self.info = text("Noch kein Bild gewählt. Das Display hat 240 × 135 Pixel.", farbe=stil.TEXT2,
                         umbruch=True)
        kasten.addWidget(self.info)
        self.schnellwahl = Schnellwahl()
        kasten.addWidget(self.schnellwahl)

        self.knopf_oeffnen = Knopf("Datei öffnen …", symbol="oeffnen")
        self.knopf_schneiden = Knopf("Zuschneiden", symbol="schneiden")
        self.knopf_schneiden.clicked.connect(self.zuschneiden)
        self.pause = Zahlenfeld(PAUSE)
        self.pause.setAccessibleName("Pause je Bild in Millisekunden")
        self.pause_zeile = Zeile("Pause", self.pause, mit_wert=False)
        self.pause_zeile.name.setFixedWidth(44)
        einheit = text("ms je Bild", farbe=stil.TEXT2)
        self.pause_zeile.layout().insertWidget(2, einheit)
        self.knopf_oeffnen.clicked.connect(self.oeffnen)
        self.pause.textChanged.connect(self._pause_geaendert)
        self.pause_zeile.reset.clicked.connect(lambda: self.pause.setText(str(PAUSE)))
        kasten.addLayout(zeile(self.knopf_oeffnen, self.knopf_schneiden))
        kasten.addLayout(zeile(self.pause_zeile))
        kasten.addWidget(self._upload_bauen())
        kasten.addWidget(self._funk_bauen())
        self.schirm_breite(480)
        self._pause_geaendert()

    def _upload_bauen(self):
        self.upload = QWidget()
        kasten = spalte(self.upload, abstand=8)
        self.knopf_laden = Knopf("Auf Display laden", "haupt")
        self.knopf_laden.clicked.connect(self.laden)
        self.stand = text(rolle="hinweis", farbe=stil.TEXT2)
        kasten.addLayout(zeile(self.knopf_laden, 8, self.stand))
        self.balken = Fortschritt()
        kasten.addWidget(self.balken)
        kasten.addWidget(text("Dauert etwa 9 Sekunden pro Bild. Das Kabel dabei nicht ziehen.", "hinweis",
                              stil.TEXT3, umbruch=True))
        return self.upload

    def _funk_bauen(self):
        self.funk = QWidget()
        kasten = spalte(self.funk, abstand=6)
        kasten.addWidget(text("Bilder gehen nur über das USB-Kabel", "bereich"))
        kasten.addWidget(text("1.  USB-Kabel einstecken\n2.  Schalter an der Tastatur auf USB stellen\n"
                              "3.  Neu verbinden", farbe=stil.TEXT2))
        self.knopf_verbinden = Knopf("Neu verbinden")
        self.knopf_verbinden.clicked.connect(self.neu_verbinden)
        kasten.addLayout(zeile(self.knopf_verbinden))
        self.funk.hide()
        return self.funk

    def schirm_breite(self, breite):
        self.bild.schirm_breite(breite)
        self.spalte.setFixedWidth(self.bild.width())
        self.schnellwahl.breite_setzen(self.bild.width())
        self.zuschnitt.breite_setzen(self.bild.width(), self.bild.height())

    def schneiden_zeigen(self, an):
        if not an:
            self.zuschnitt.schliessen()
            if self.zuschnitt.isAncestorOf(self.focusWidget() or self):
                self.focusWidget().clearFocus()     # sonst springt der Fokusrahmen auf "Datei öffnen"
        self.normal.setVisible(not an)
        self.zuschnitt.setVisible(an)

    def ueber_funk(self, funk):
        self.upload.setVisible(not funk)
        self.funk.setVisible(funk)
        self.pause_zeile.setVisible(not funk)       # nur fuer den Upload wichtig, spart Platz

    def _pause_geaendert(self):
        wert = self.pause.zahl()
        if wert is not None and 40 <= wert <= 5000:
            self.bild.pause_setzen(wert)
        self.pause_zeile.reset.setVisible(wert != PAUSE)

    def dragEnterEvent(self, ereignis):
        if ereignis.mimeData().hasUrls():
            ereignis.acceptProposedAction()

    def dropEvent(self, ereignis):
        pfad = ereignis.mimeData().urls()[0].toLocalFile()
        if pfad:
            self.datei.emit(pfad)


class SeiteGeraet(QWidget):
    neu_verbinden = Signal()
    uhr = Signal()
    geaendert = Signal(str, int)            # Name des Werts, neuer Wert
    sichern = Signal()
    wiederherstellen = Signal()
    zuruecksetzen = Signal()

    def __init__(self):
        super().__init__()
        self.kasten = spalte(self, abstand=0)
        self.knopf_verbinden = self._knopf("Neu verbinden", self.neu_verbinden)
        self.verbindung = self._abschnitt("Verbindung", "Nicht verbunden", [self.knopf_verbinden])
        self.knopf_uhr = self._knopf("Auf PC-Zeit stellen", self.uhr)
        self._abschnitt("Uhr im Display", "Übernimmt Datum und Uhrzeit dieses Computers.", [self.knopf_uhr])
        self._abschnitt("Schlafzeit", "Ohne Kabel schläft die Tastatur nach dieser Pause ein.", [self._schlaf_bauen()])
        self._abschnitt("Entprellung", "Höher hilft, wenn Tasten doppelt auslösen. Niedriger reagiert "
                        "schneller.", [self._entprellung_bauen()])
        self.knopf_sichern = self._knopf("Sichern …", self.sichern)
        self.knopf_laden = self._knopf("Wiederherstellen …", self.wiederherstellen)
        self.pfad = self._abschnitt("Sicherung", "", [self.knopf_sichern, self.knopf_laden])
        self.knopf_reset = self._knopf("Alles zurücksetzen …", self.zuruecksetzen, "gefahr")
        self._abschnitt("Alles zurücksetzen", "Effekte, Schlafzeit, Entprellung und Tastenfarben auf "
                        "Standard. Uhr und Display-Bild bleiben.", [self.knopf_reset])
        self.kasten.addStretch()
        self.setMaximumWidth(760)

    def _knopf(self, beschriftung, signal, art="normal"):
        knopf = Knopf(beschriftung, art)
        knopf.clicked.connect(lambda: signal.emit())
        return knopf

    def _abschnitt(self, titel, hinweis, elemente):
        """Links Titel und Erklaerung, rechts die Bedienung. Rueckgabe: das Erklaerungs-Label."""
        if self.kasten.count():
            linie = QFrame()
            linie.setFixedHeight(1)
            linie.setStyleSheet("background: rgba(255, 255, 255, 20);")
            self.kasten.addWidget(linie)
        reihe = QHBoxLayout()
        reihe.setContentsMargins(0, 16, 0, 16)
        reihe.setSpacing(8)
        links = spalte(abstand=4)
        links.addWidget(text(titel, "bereich"))
        erklaerung = text(hinweis, "hinweis", stil.TEXT2, umbruch=True)
        links.addWidget(erklaerung)
        reihe.addLayout(links, 1)
        reihe.addSpacing(16)
        for element in elemente:
            reihe.addWidget(element, 0, Qt.AlignmentFlag.AlignVCenter)
        self.kasten.addLayout(reihe)
        return erklaerung

    def _regler_bauen(self, name, von, bis, breite):
        """Regler mit Wert rechts und Zuruecksetzen links."""
        regler = Regler(von, bis, rasten=True)
        regler.setFixedWidth(160)
        regler.setAccessibleName(name)
        zeile = Zeile("", regler)
        zeile.name.hide()
        zeile.wert.setFixedWidth(breite)
        zeile.reset.setToolTip(f"{name} auf Standard")
        reihe = zeile.layout()
        reihe.takeAt(reihe.count() - 1)             # kein Dehnraum rechts
        reihe.removeWidget(zeile.reset)             # der Pfeil kommt links vor den Regler
        reihe.insertWidget(0, zeile.reset)
        return zeile

    def _entprellung_bauen(self):
        self.prellen = self._regler_bauen("Entprellung", 0, MAX_ENTPRELLUNG, 88)
        self.prellen.element.valueChanged.connect(lambda wert: self.geaendert.emit("entprellung", wert))
        self.prellen.reset.clicked.connect(lambda: self.geaendert.emit("entprellung", STANDARD["entprellung"]))
        return self.prellen

    def _schlaf_bauen(self):
        self.schlaf = self._regler_bauen("Schlafzeit", 0, len(SCHLAFZEITEN) - 1, 88)
        self.schlaf.element.valueChanged.connect(lambda i: self.geaendert.emit("schlaf", SCHLAFZEITEN[i]))
        self.schlaf.reset.clicked.connect(lambda: self.geaendert.emit("schlaf", STANDARD["schlaf"]))
        return self.schlaf

    def zeigen(self, entwurf):
        schlaf, prellen = entwurf["schlaf"], entwurf["entprellung"]
        # ein Wert, den es im Original nicht gibt, steht beim naechstliegenden
        stelle = SCHLAFZEITEN.index(0 if schlaf == 0 else min(SCHLAFZEITEN[:-1], key=lambda z: abs(z - schlaf)))
        for zeile, regler, wort, name in ((self.schlaf, stelle, schlaf_text(schlaf), "schlaf"),
                                          (self.prellen, prellen, f"Stufe {prellen}", "entprellung")):
            zeile.element.blockSignals(True)
            zeile.element.setValue(regler)
            zeile.element.blockSignals(False)
            zeile.element.folgen()
            zeile.zeigen(wort, True, entwurf[name] != STANDARD[name])
