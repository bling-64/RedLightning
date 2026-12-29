"""Das Hauptfenster: setzt alles zusammen und haelt fest, was gespeichert ist und was nicht."""
import os
import time

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QMainWindow, QStackedWidget, QWidget

from .. import tastatur as protokoll
from ..tasten import MODUS_EIGENE, STANDARD
from . import speicher, stil
from .arbeiter import Arbeiter
from .bausteine import Knopf, Schalter, maler_fuer, text
from .bilder import PAUSE_BIS, PAUSE_VON, bilder_laden, erstes_bild, rgb_bytes, suchbilder
from .huelle import Meldung, Rueckfrage, Seitenleiste, Speicherleiste, Uebergang
from .seiten import SeiteDisplay, SeiteGeraet, SeiteLicht, SeiteTasten, spalte
from .tastaturbild import BREITE, HOEHE, Tastaturbild
from .verlauf import Verlauf

TITEL = ["Licht", "Tasten", "Display", "Gerät"]
LICHTWERTE = ("helligkeit", "tempo", "farbe")
NAMEN = {"helligkeit": "Helligkeit", "tempo": "Tempo", "farbe": "Farbe"}
GERAETEWERTE = {"schlaf": "Schlafzeit", "entprellung": "Entprellung"}


class Punkt(QWidget):
    """Gefuellt = verbunden, Ring = nicht verbunden."""

    def __init__(self):
        super().__init__()
        self.verbunden = False
        self.setFixedSize(10, 10)

    def setzen(self, verbunden):
        self.verbunden = verbunden
        self.update()

    def paintEvent(self, _):
        maler = maler_fuer(self)
        farbe = stil.AKZENT if self.verbunden else stil.TEXT3
        stil.flaeche(maler, self.rect(), farbe if self.verbunden else None, 5,
                     None if self.verbunden else farbe, 1.5)


class Hauptfenster(QMainWindow):
    def __init__(self, verbinden=protokoll.Tastatur.verbinden):
        super().__init__()
        self.verbinden = verbinden
        self.tastatur = None
        self.bilder = []
        self.quelle = None          # (Dateiinhalt, Name, Schnitt) des Bildes in der Vorschau
        self.schnellwahl = Verlauf()
        self.verlauf = []           # fruehere Farbstaende fuer "Rueckgaengig"
        self.strich_offen = None    # Farbstand vor dem laufenden Pinselstrich
        self.farben = speicher.farben_laden()
        self.farben_alt = dict(self.farben)
        self._stand_setzen(dict(modus=STANDARD["modus"]), {}, STANDARD)

        self.arbeiter = Arbeiter(self)
        self.setWindowTitle("K95-Client")
        self._aufbauen()
        self._verbinden_signale()
        self.setMinimumSize(960, 640)
        self.resize(1120, 720)
        self.seite_wechseln(0)
        self._alles_zeigen()
        self._schnellwahl_zeigen()
        if self.schnellwahl.aktuell:
            self.schnellwahl_oeffnen(self.schnellwahl.aktuell)
        self.neu_verbinden()

    # ------------------------------------------------------------- Aufbau

    def _aufbauen(self):
        mitte = QWidget()
        reihe = QHBoxLayout(mitte)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.setSpacing(0)
        self.leiste = Seitenleiste()
        reihe.addWidget(self.leiste)
        rechts = spalte(abstand=0)
        reihe.addLayout(rechts, 1)

        self.inhalt = QWidget()
        kasten = spalte(self.inhalt, abstand=0)
        kasten.setContentsMargins(24, 0, 24, 0)
        kasten.addWidget(self._kopf_bauen())
        self.stapel = QStackedWidget()
        kasten.addWidget(self.stapel, 1)
        rechts.addWidget(self.inhalt, 1)
        self.speicherleiste = Speicherleiste()
        rechts.addWidget(self.speicherleiste)

        self.stapel.addWidget(self._tastaturseite_bauen())
        self.display = SeiteDisplay()
        self.geraet = SeiteGeraet()
        self.stapel.addWidget(self.display)
        self.stapel.addWidget(self.geraet)
        self.geraet.pfad.setText("Alles außer Tastenfarben. Der Originalzustand liegt nach der ersten Änderung im "
                                 "Ordner k95-client.")
        self.geraet.pfad.setToolTip(protokoll.ordner())

        self.setCentralWidget(mitte)
        self.uebergang = Uebergang(self.inhalt)
        self.meldung = Meldung(self.inhalt, lambda: self.inhalt.height())
        self.frage = Rueckfrage(mitte)

    def _kopf_bauen(self):
        kopf = QWidget()
        kopf.setFixedHeight(64)
        reihe = QHBoxLayout(kopf)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.setSpacing(8)
        self.titel = text(rolle="titel")
        self.punkt = Punkt()
        self.status = text("Nicht verbunden", farbe=stil.TEXT2)
        self.knopf_verbinden = Knopf("Neu verbinden")
        reihe.addWidget(self.titel)
        reihe.addStretch()
        reihe.addWidget(self.punkt)
        reihe.addWidget(self.status)
        reihe.addSpacing(4)
        reihe.addWidget(self.knopf_verbinden)
        return kopf

    def _tastaturseite_bauen(self):
        """Die Tastatur bleibt stehen, darunter wechseln Licht und Tasten."""
        seite = QWidget()
        kasten = spalte(seite, abstand=0)
        self.bild = Tastaturbild()
        kasten.addWidget(self.bild)
        hinweiszeile = QHBoxLayout()
        hinweiszeile.setContentsMargins(0, 4, 0, 12)
        self.bildhinweis = text(rolle="hinweis", farbe=stil.TEXT3)
        self.schalter = Schalter("Vorschau bewegen")
        hinweiszeile.addWidget(self.bildhinweis, 1)
        hinweiszeile.addWidget(self.schalter)
        kasten.addLayout(hinweiszeile)
        self.unten = QStackedWidget()
        self.unten.setContentsMargins(0, 0, 0, 16)
        self.licht = SeiteLicht()
        self.tasten = SeiteTasten()
        self.unten.addWidget(self.licht)
        self.unten.addWidget(self.tasten)
        kasten.addWidget(self.unten, 1)
        return seite

    def _verbinden_signale(self):
        self.leiste.gewaehlt.connect(self.seite_wechseln)
        self.knopf_verbinden.clicked.connect(self.neu_verbinden)
        self.speicherleiste.speichern.connect(self.speichern)
        self.speicherleiste.verwerfen.connect(self.verwerfen)
        self.schalter.toggled.connect(self.bild.bewegen_setzen)
        self.bild.strich_anfang.connect(self._strich_beginnen)
        self.bild.gemalt.connect(lambda led: self.fuellen([led], neu=False))
        self.licht.effekt_gewaehlt.connect(self.effekt_waehlen)
        self.licht.geaendert.connect(self.wert_aendern)
        self.tasten.fuellen.connect(self.fuellen)
        self.tasten.rueckgaengig.connect(self.rueckgaengig)
        self.tasten.weiss.connect(self.alle_weiss)
        self.tasten.uebertragen.connect(self.farben_uebertragen)
        self.display.oeffnen.connect(self.bild_waehlen)
        self.display.datei.connect(self.bild_oeffnen)
        self.display.zuschneiden.connect(self.zuschneiden)
        self.display.zuschnitt.uebernehmen.connect(self.zuschnitt_uebernehmen)
        self.display.zuschnitt.abbrechen.connect(lambda: self.display.schneiden_zeigen(False))
        self.display.laden.connect(self.bild_senden)
        self.display.neu_verbinden.connect(self.neu_verbinden)
        self.display.schnellwahl.gewaehlt.connect(self.schnellwahl_oeffnen)
        self.display.schnellwahl.entfernen.connect(self.schnellwahl_entfernen)
        self.display.bild.bild_gewechselt.connect(self._kleines_display)
        self.geraet.neu_verbinden.connect(self.neu_verbinden)
        self.geraet.uhr.connect(self.uhr_stellen)
        self.geraet.geaendert.connect(self.wert_aendern)
        self.geraet.sichern.connect(self.sichern)
        self.geraet.wiederherstellen.connect(self.wiederherstellen)
        self.geraet.zuruecksetzen.connect(self.alles_zuruecksetzen)
        self.arbeiter.fehler.connect(self._fehler)
        self.arbeiter.zustand.connect(lambda _: self._knoepfe_schalten())
        self.arbeiter.fortschritt.connect(self._fortschritt)
        QShortcut(QKeySequence.StandardKey.Undo, self, self.rueckgaengig)
        QShortcut(QKeySequence.StandardKey.Save, self, self.speichern)
        for i in range(4):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, lambda i=i: self.leiste.waehlen(i))

    # ------------------------------------------------------------ Anzeige

    def seite_wechseln(self, index):
        if self.isVisible():
            alt = self.inhalt.grab()
        self.titel.setText(TITEL[index])
        self.stapel.setCurrentIndex(max(0, index - 1))
        if index < 2:
            self.unten.setCurrentIndex(index)
            self.bild.malen_setzen(index == 1)
            self.schalter.setVisible(index == 0)
            self.bildhinweis.setText("Vorschau angenähert, die Tastatur rechnet ihre Effekte selbst."
                                     if index == 0 else
                                     "Klicken oder ziehen. Ohne Maus: Pfeiltasten und Leertaste.")
        if self.isVisible():
            self.uebergang.starten(alt)
            self.meldung.raise_()

    def resizeEvent(self, ereignis):
        super().resizeEvent(ereignis)
        self._groessen_anpassen()

    def _groessen_anpassen(self):
        """Tastatur und Display-Vorschau wachsen mit dem Fenster, lassen unten aber Platz."""
        breite = self.width() - self.leiste.width() - 48
        einheit = min(breite / BREITE, (self.height() - 400) / 6.6, 60)
        self.bild.setFixedHeight(round(einheit * HOEHE))
        self.display.schirm_breite(max(384, min(640, (self.height() - 450) * 16 // 9)))

    def changeEvent(self, ereignis):
        super().changeEvent(ereignis)
        if ereignis.type() == QEvent.Type.WindowStateChange:    # minimiert: nichts bewegen
            self.bild.takt_pruefen()
            self.display.bild.takt_pruefen()

    def _kleines_display(self, bild):
        self.bild.display_bild = bild
        self.bild.update()

    def _alles_zeigen(self):
        entwurf = self.entwurf
        self.licht.zeigen(entwurf)
        self.geraet.zeigen(entwurf)
        self.bild.licht_setzen(entwurf["modus"], entwurf["helligkeit"], entwurf["tempo"], entwurf["farbe"])
        self.bild.farben_setzen(self.farben)
        self._offenes_zeigen()

    def _offenes_zeigen(self):
        self.speicherleiste.zeigen(self.aenderungen())
        self._knoepfe_schalten()

    def _knoepfe_schalten(self):
        frei = not self.arbeiter.beschaeftigt
        bereit = frei and self.tastatur is not None
        for knopf in (self.speicherleiste.knopf_speichern, self.tasten.knopf_uebertragen, self.geraet.knopf_uhr,
                      self.geraet.knopf_sichern, self.geraet.knopf_laden, self.geraet.knopf_reset,
                      self.display.knopf_laden):
            knopf.setEnabled(bereit)
        for knopf in (self.knopf_verbinden, self.geraet.knopf_verbinden, self.display.knopf_verbinden,
                      self.speicherleiste.knopf_verwerfen):
            knopf.setEnabled(frei)
        self.display.knopf_laden.setEnabled(bereit and bool(self.bilder))
        self.display.knopf_schneiden.setEnabled(frei and bool(self.bilder))
        self.display.zuschnitt.knopf_ok.setEnabled(frei)
        self.tasten.knopf_zurueck.setEnabled(bool(self.verlauf))
        self._status_zeigen()

    def _status_zeigen(self):
        name = self.tastatur.kanal.name if self.tastatur else None
        if self.arbeiter.beschaeftigt:
            wort = "Übertrage …" if name else "Suche Tastatur …"
        else:
            wort = f"{name}, verbunden" if name else "Nicht verbunden"
        self.status.setText(wort)
        self.punkt.setzen(name is not None)
        self.knopf_verbinden.setVisible(name is None)
        self.geraet.verbindung.setText(f"Verbunden über {name}." if name else "Nicht verbunden.")
        self.display.ueber_funk(self.tastatur is not None and not isinstance(self.tastatur.kanal, protokoll.Kabel))

    def melden(self, wort, art="info"):
        self.meldung.zeigen(wort, art)

    def _fehler(self, wort, verloren):
        if verloren:
            self._trennen()
            wort = f"Verbindung verloren: {wort}"
        self.display.stand.setText("")
        self.display.balken.setzen(0)
        self._schnellwahl_zeigen()      # ein abgebrochener Upload hat die Markierung geloescht
        self.melden(wort, "fehler")

    # --------------------------------------------- Gespeichert und Entwurf

    def _stand_setzen(self, licht, werte, geraetewerte):
        """Uebernimmt, was in der Tastatur gespeichert ist, als Ausgangspunkt."""
        self.werte = werte              # Modus -> gespeicherte Werte
        self.modus = licht["modus"]
        self.geraetewerte = {name: geraetewerte[name] for name in GERAETEWERTE}
        self._entwurf_neu()

    def _entwurf_neu(self):
        """Der Entwurf entspricht wieder dem Gespeicherten."""
        self.entwurf = dict(modus=self.modus, **self.geraetewerte, **self._werte_von(self.modus))

    def _werte_von(self, modus):
        standard = {name: STANDARD[name] for name in LICHTWERTE}
        return dict(self.werte.get(modus, standard))

    def aenderungen(self):
        """Namen aller noch nicht gespeicherten Dinge."""
        namen = ["Effekt"] if self.entwurf["modus"] != self.modus else []
        gespeichert = self._werte_von(self.entwurf["modus"])
        namen += [NAMEN[n] for n in LICHTWERTE if self.entwurf[n] != gespeichert[n]]
        if self.farben != self.farben_alt:
            namen.append("Tastenfarben")
        namen += [wort for n, wort in GERAETEWERTE.items() if self.entwurf[n] != self.geraetewerte[n]]
        return namen

    def effekt_waehlen(self, modus):
        self.entwurf.update(modus=modus, **self._werte_von(modus))
        self._alles_zeigen()

    def wert_aendern(self, name, wert):
        self.entwurf[name] = wert
        self._alles_zeigen()

    def verwerfen(self):
        if self.frage.isVisible() or self.arbeiter.beschaeftigt:
            return
        self._farben_setzen(dict(self.farben_alt))
        self._entwurf_neu()
        self._alles_zeigen()

    # ------------------------------------------------------- Tastenfarben

    def _strich_beginnen(self):
        self.strich_offen = dict(self.farben)

    def _farben_setzen(self, neu, merken=True):
        """Ersetzt die Farben und hebt den alten Stand fuer "Rueckgaengig" auf."""
        if merken and neu != self.farben:
            self.verlauf = self.verlauf[-49:] + [dict(self.farben)]
        self.farben = neu
        self.bild.farben_setzen(neu)

    def fuellen(self, leds, neu=True):
        """neu=False: gehoert zum laufenden Pinselstrich, der als Ganzes rueckgaengig geht."""
        farben = dict(self.farben)
        farben.update({led: self.tasten.pinsel for led in leds})
        if farben == self.farben:
            return
        if neu:
            self._farben_setzen(farben)
        else:
            if self.strich_offen is not None:
                self.verlauf = self.verlauf[-49:] + [self.strich_offen]
                self.strich_offen = None
            self._farben_setzen(farben, merken=False)
        self.tasten.reihe.merken(self.tasten.pinsel)
        self.tasten.reihe.markieren(self.tasten.pinsel)
        self._offenes_zeigen()

    def alle_weiss(self):
        self._farben_setzen(speicher.alle_weiss())
        self._offenes_zeigen()

    def rueckgaengig(self):
        if self.verlauf and not self.frage.isVisible():
            self._farben_setzen(self.verlauf.pop(), merken=False)
            self._offenes_zeigen()

    # ---------------------------------------------------------- Speichern

    def speichern(self):
        if not self.aenderungen() or not self._bereit():
            return
        self._uebertragen(farben=self.farben != self.farben_alt)

    def farben_uebertragen(self):
        if self._bereit():
            self._uebertragen(farben=True)

    def _bereit(self):
        return self.tastatur is not None and not self.arbeiter.beschaeftigt and not self.frage.isVisible()

    def _uebertragen(self, farben):
        """Schreibt alles Offene nacheinander auf die Tastatur, in einer Aktion."""
        schritte, fertig = [], []
        entwurf, tastatur = dict(self.entwurf), self.tastatur
        modus = entwurf["modus"]
        werte = {n: entwurf[n] for n in LICHTWERTE}
        licht_offen = modus != self.modus or werte != self._werte_von(modus)
        if farben:
            self._farben_schritt(schritte, fertig, tastatur, werte["helligkeit"])
        if licht_offen:
            schritte.append(lambda: tastatur.effekt(modus, **werte))
            fertig.append(lambda: self._licht_gemerkt(modus, werte))
        for name, schreiben in (("schlaf", tastatur.schlaf), ("entprellung", tastatur.entprellung)):
            wert = entwurf[name]
            if wert != self.geraetewerte[name]:
                schritte.append(lambda schreiben=schreiben, wert=wert: schreiben(wert))
                fertig.append(lambda name=name, wert=wert: self.geraetewerte.update({name: wert}))

        def arbeit():
            for schritt in schritte:
                schritt()

        def danach(_):
            for merken in fertig:
                merken()
            self._alles_zeigen()
            self.bild.streifen()
            self.melden("Gespeichert.", "erfolg")

        self.arbeiter.starten(arbeit, danach)

    def _farben_schritt(self, schritte, fertig, tastatur, helligkeit):
        farben = dict(self.farben)
        # Steht "Eigene Farben" in den Reglern, gilt der Regler, sonst der gespeicherte Wert.
        if self.entwurf["modus"] != MODUS_EIGENE and MODUS_EIGENE in self.werte:
            helligkeit = self.werte[MODUS_EIGENE]["helligkeit"]

        def schritt():
            tastatur.eigene_farben(farben, helligkeit)
            speicher.farben_merken(farben)

        def merken():
            self.farben_alt = farben
            self.werte[MODUS_EIGENE] = {"helligkeit": helligkeit, "tempo": 0, "farbe": 0}
            # die Tastatur zeigt jetzt die eigenen Farben
            if self.entwurf["modus"] == self.modus:
                self.entwurf.update(modus=MODUS_EIGENE, **self._werte_von(MODUS_EIGENE))
            self.modus = MODUS_EIGENE

        schritte.append(schritt)
        fertig.append(merken)

    def _licht_gemerkt(self, modus, werte):
        if modus != 0:
            self.werte[modus] = werte
        self.modus = modus      # der Entwurf bleibt: waehrenddessen Geaendertes ist weiter offen

    # --------------------------------------------------------- Verbindung

    def neu_verbinden(self, erfolg=None):
        if self.arbeiter.beschaeftigt:
            return
        self._trennen()

        def arbeit():
            tastatur = self.verbinden()
            try:
                return tastatur, tastatur.licht(), tastatur.alle_effekte()
            except (OSError, protokoll.TastaturFehler):
                tastatur.schliessen()
                raise

        def fertig(ergebnis):
            self._verbunden(ergebnis)
            if isinstance(erfolg, str):
                self.melden(erfolg, "erfolg")

        self.meldung.hide()
        self.arbeiter.starten(arbeit, fertig)
        self._status_zeigen()

    def _verbunden(self, ergebnis):
        self.tastatur, licht, werte = ergebnis
        self._stand_setzen(licht, werte, licht)
        self._alles_zeigen()

    def _trennen(self):
        if self.tastatur is not None:
            self.tastatur.schliessen()
        self.tastatur = None
        self._knoepfe_schalten()

    def closeEvent(self, ereignis):
        """Nicht mitten in einer Uebertragung schliessen."""
        if self.arbeiter.beschaeftigt:
            self.melden("Bitte warten, bis die Übertragung fertig ist.", "fehler")
            ereignis.ignore()
            return
        self._trennen()
        ereignis.accept()

    # ------------------------------------------------------------ Display

    def bild_waehlen(self):
        pfad, _ = QFileDialog.getOpenFileName(self, "Bild oder GIF öffnen", "",
                                              "Bilder (*.png *.jpg *.jpeg *.gif *.bmp *.webp)")
        if pfad:
            self.bild_oeffnen(pfad)

    def schnellwahl_oeffnen(self, kennung):
        eintrag = self.schnellwahl.finden(kennung)
        if self.bild_oeffnen(self.schnellwahl.pfad(kennung), eintrag["name"], eintrag["pause"],
                             eintrag["schnitt"]):
            self.display.schnellwahl.markieren(kennung)

    def schnellwahl_entfernen(self, kennung):
        if self.arbeiter.beschaeftigt:
            return
        try:
            self.schnellwahl.entfernen(kennung)
        except OSError as e:
            self.melden(f"Schnellwahl kann nicht gespeichert werden: {e}", "fehler")
        self._schnellwahl_zeigen()

    def _schnellwahl_zeigen(self):
        kleine = {e["id"]: erstes_bild(self.schnellwahl.pfad(e["id"]), e["schnitt"])
                  for e in self.schnellwahl.eintraege}
        lesbar = [e for e in self.schnellwahl.eintraege if kleine[e["id"]] is not None]
        self.display.schnellwahl.zeigen(lesbar, kleine, self.schnellwahl.aktuell)

    def bild_oeffnen(self, pfad, name=None, pause=None, schnitt=None):
        """Zeigt eine Datei in der Vorschau. name, pause und schnitt kommen aus der Schnellwahl."""
        if self.arbeiter.beschaeftigt:
            return False
        try:
            with open(pfad, "rb") as datei:
                daten = datei.read()
            self._vorschau_setzen((daten, name or os.path.basename(pfad), schnitt), pause)
        except (OSError, ValueError) as e:
            self.melden(f"Bild kann nicht geöffnet werden: {e}", "fehler")
            return False
        return True

    def zuschneiden(self):
        """Oeffnet die Zuschneide-Ansicht mit dem ungeschnittenen Original."""
        if self.arbeiter.beschaeftigt or not self.quelle:
            return
        daten, _, schnitt = self.quelle
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)       # lange GIFs brauchen einen Moment
        try:
            bilder, groesse = suchbilder(daten)
        finally:
            QApplication.restoreOverrideCursor()
        self.display.schneiden_zeigen(True)
        self.display.zuschnitt.oeffnen(bilder, groesse, schnitt, self.display.bild.takt.interval())

    def zuschnitt_uebernehmen(self, schnitt):
        if self.arbeiter.beschaeftigt:
            return
        daten, name, alt = self.quelle
        if schnitt == alt:
            self.display.schneiden_zeigen(False)
        else:
            self._vorschau_setzen((daten, name, schnitt), self.display.bild.takt.interval())

    def _vorschau_setzen(self, quelle, pause):
        """quelle: (Dateiinhalt, Name, Schnitt). Ohne pause gilt die aus der Datei."""
        daten, name, schnitt = quelle
        bilder, pause_datei, gekuerzt = bilder_laden(daten, schnitt)
        pause = pause or pause_datei
        self.quelle, self.bilder = quelle, bilder
        self.display.schneiden_zeigen(False)
        self.display.schnellwahl.markieren(None)
        self.display.pause.setText(str(pause))
        self.display.bild.setzen(bilder, pause)
        anzahl = "1 Bild" if len(bilder) == 1 else f"{len(bilder)} Bilder"
        wort = f"{name}: {anzahl}, Upload etwa {len(bilder) * 9} Sekunden"
        if schnitt:
            wort += ", zugeschnitten"
        if gekuerzt:
            wort += f" (auf {len(bilder)} Bilder gekürzt)"
        self.display.info.setText(wort)
        self.display.balken.setzen(0)
        self.display.stand.setText("")
        self._knoepfe_schalten()

    def bild_senden(self):
        if not self._bereit() or not self.bilder:
            return
        pause = self.display.pause.zahl()
        if pause is None or not PAUSE_VON <= pause <= PAUSE_BIS:
            self.melden(f"Bitte eine Pause von {PAUSE_VON} bis {PAUSE_BIS} ms eingeben.", "fehler")
            return
        bilder, tastatur, quelle = list(self.bilder), self.tastatur, self.quelle
        self.display.balken.setzen(0)
        self.display.stand.setText("Start …")
        self.upload_beginn = time.monotonic()

        def arbeit():
            daten = [protokoll.rgb565(rgb_bytes(b)) for b in bilder]
            self._verlauf_schritt(self.schnellwahl.upload_beginnt)
            tastatur.bilder_senden(daten, pause, self.arbeiter.fortschritt.emit)
            return self._verlauf_schritt(lambda: self.schnellwahl.merken(*quelle, pause))

        def fertig(gemerkt):
            self._schnellwahl_zeigen()
            self.display.schnellwahl.markieren(self.schnellwahl.aktuell)
            self.display.stand.setText("Fertig")
            self.bild.streifen()
            if gemerkt:
                self.melden("Bild ist auf dem Display.", "erfolg")
            else:
                self.melden("Bild ist auf dem Display, konnte aber nicht in die Schnellwahl.", "fehler")

        self.arbeiter.starten(arbeit, fertig)

    @staticmethod
    def _verlauf_schritt(schritt):
        """Ein Dateifehler in der Schnellwahl ist kein Fehler der Tastatur. Rueckgabe: hat es geklappt?"""
        try:
            schritt()
            return True
        except OSError:
            return False

    def _fortschritt(self, anteil):
        self.display.balken.setzen(anteil)
        rest = (time.monotonic() - self.upload_beginn) * (1 - anteil) / max(anteil, 0.001)
        self.display.stand.setText(f"{anteil:.0%}".replace("%", " %") + f", noch etwa {round(rest)} s")

    # ------------------------------------------------------------- Geraet

    def uhr_stellen(self):
        if self._bereit():
            self.arbeiter.starten(self.tastatur.uhr_stellen, lambda _: self.melden("Uhr gestellt.", "erfolg"))

    def sichern(self):
        if not self._bereit():
            return
        pfad, _ = QFileDialog.getSaveFileName(self, "Einstellungen sichern", "k95-sicherung.json",
                                              "K95-Sicherung (*.json)")
        if pfad and self._bereit():
            tastatur = self.tastatur
            self.arbeiter.starten(lambda: tastatur.sichern(pfad),
                                  lambda _: self.melden(f"Gesichert: {pfad}", "erfolg"))

    def wiederherstellen(self):
        if not self._bereit():
            return
        pfad, _ = QFileDialog.getOpenFileName(self, "Sicherung öffnen", protokoll.ordner(),
                                              "K95-Sicherung (*.json)")
        if pfad:
            self.frage.fragen("Wiederherstellen", "Aktuelle Einstellungen durch die Sicherung ersetzen?",
                              "Wiederherstellen", lambda: self._wiederherstellen(pfad))

    def _wiederherstellen(self, pfad):
        if self._bereit():
            tastatur = self.tastatur
            self.arbeiter.starten(lambda: tastatur.wiederherstellen(pfad),
                                  lambda _: self.neu_verbinden("Sicherung wiederhergestellt."))

    def alles_zuruecksetzen(self):
        if self._bereit():
            self.frage.fragen("Alles zurücksetzen",
                              "Effekte, Schlafzeit, Entprellung und Tastenfarben auf Standard setzen?\n\nEigene "
                              "Tastenfarben gehen verloren, der Rest wird vorher gesichert.",
                              "Zurücksetzen", self._zuruecksetzen)

    def _zuruecksetzen(self):
        if not self._bereit():
            return
        tastatur = self.tastatur

        def arbeit():
            tastatur.alles_zuruecksetzen()
            speicher.farben_merken(speicher.alle_weiss())
            return tastatur, tastatur.licht(), tastatur.alle_effekte()

        def fertig(ergebnis):
            self.farben_alt = speicher.alle_weiss()
            self._farben_setzen(speicher.alle_weiss())
            self._verbunden(ergebnis)
            self.bild.streifen()
            self.melden("Alles auf Standard zurückgesetzt.", "erfolg")

        self.arbeiter.starten(arbeit, fertig)
