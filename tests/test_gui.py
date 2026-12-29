"""Oberflaeche und Bildladen, ohne echte Tastatur und ohne sichtbares Fenster."""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if sys.platform == "win32":
    sys.modules["fcntl"] = types.SimpleNamespace(ioctl=None)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from k95 import tastatur as t
from k95.demo import verbinden_funk, verbinden_kabel
from k95.tasten import EFFEKTE, WEISS

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None
else:
    from k95.gui import stil
    from k95.gui.bilder import bilder_laden, erstes_bild, rgb_bytes, schnitt_pruefen, suchbilder
    from k95.gui.fenster import Hauptfenster


def gif_schreiben(pfad, farben, pause_ms, groesse=4):
    """Ein kleines animiertes GIF von Hand: je Farbe ein einfarbiges Bild."""
    def zahl(n):
        return n.to_bytes(2, "little")

    daten = bytearray(b"GIF89a" + zahl(groesse) + zahl(groesse) + b"\x00\x00\x00")
    for farbe in farben:
        daten += b"\x21\xf9\x04\x00" + zahl(pause_ms // 10) + b"\x00\x00"
        # Bild mit eigener Farbtabelle (4 Eintraege)
        daten += b"\x2c" + zahl(0) + zahl(0) + zahl(groesse) + zahl(groesse) + b"\x81"
        daten += bytes(farbe) + bytes(9)
        # LZW ohne Verdichtung: vor jedem Pixel "Loeschen" (4), so bleiben alle Codes 3 Bit breit
        bits, stelle = 0, 0
        for code in [4, 0] * (groesse * groesse) + [5]:
            bits |= code << stelle
            stelle += 3
        block = bits.to_bytes((stelle + 7) // 8, "little")
        daten += bytes([2, len(block)]) + block + b"\x00"
    with open(pfad, "wb") as datei:
        datei.write(daten + b"\x3b")


@unittest.skipIf(QApplication is None, "braucht PySide6")
class Basis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["test"])
        stil.einrichten(cls.app)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        p = mock.patch.object(t, "ordner", lambda: self.tmp)
        p.start()
        self.addCleanup(p.stop)

    def pfad(self, name):
        return os.path.join(self.tmp, name)


class Demo(Basis):
    def test_demo_benutzt_eigenen_ordner(self):
        from k95 import __main__ as start
        echt, benutzt = t.ordner(), []
        with mock.patch("k95.gui.starten", lambda verbinden: benutzt.append(t.ordner())), \
                mock.patch.object(sys, "argv", ["k95", "--demo"]):
            start.main()
        self.assertNotEqual(benutzt[0], echt)


class Bilder(Basis):
    def test_gif(self):
        farben = [(i * 5, 255 - i * 5, 80) for i in range(45)]
        gif_schreiben(self.pfad("x.gif"), farben, 200)
        bilder, pause, gekuerzt = bilder_laden(self.pfad("x.gif"))
        self.assertEqual((len(bilder), pause, gekuerzt), (40, 200, True))
        self.assertEqual(bilder[1].pixelColor(120, 67).getRgb()[:3], farben[1])
        self.assertEqual(bilder[0].pixelColor(0, 0).getRgb()[:3], (0, 0, 0))     # schwarzer Rand
        daten = rgb_bytes(bilder[0])
        self.assertEqual((len(daten), len(t.rgb565(daten))), (240 * 135 * 3, 64800))

    def test_kurze_und_fehlende_pause(self):
        for datei_ms, erwartet in ((20, 40), (0, 100), (9000, 5000)):
            gif_schreiben(self.pfad("x.gif"), [(1, 2, 3), (4, 5, 6)], datei_ms)
            self.assertEqual(bilder_laden(self.pfad("x.gif"))[1:], (erwartet, False))

    def test_transparentes_png(self):
        quelle = QImage(500, 80, QImage.Format.Format_ARGB32)
        quelle.fill(QColor(255, 0, 0, 0))
        quelle.save(self.pfad("x.png"))
        bilder, _, gekuerzt = bilder_laden(self.pfad("x.png"))
        self.assertEqual((len(bilder), bilder[0].width(), bilder[0].height(), gekuerzt), (1, 240, 135, False))
        self.assertEqual(rgb_bytes(bilder[0]), bytes(240 * 135 * 3))

    def test_keine_bilddatei(self):
        with open(self.pfad("x.png"), "w") as datei:
            datei.write("kein Bild")
        with self.assertRaisesRegex(OSError, "Keine lesbare"):
            bilder_laden(self.pfad("x.png"))


    def test_schnitt(self):
        farben = [(i * 5, 0, 80) for i in range(50)]
        gif_schreiben(self.pfad("x.gif"), farben, 200)
        with open(self.pfad("x.gif"), "rb") as datei:
            daten = datei.read()
        schnitt = {"feld": [0.25, 0.25, 0.5, 0.28125], "von": 45, "bis": 48}
        bilder, _, gekuerzt = bilder_laden(daten, schnitt)
        self.assertEqual((len(bilder), gekuerzt), (3, False))
        self.assertEqual(bilder[0].pixelColor(0, 0).getRgb()[:3], farben[45])       # kein schwarzer Rand
        self.assertEqual(erstes_bild(daten, schnitt).pixelColor(9, 9).getRgb()[:3], farben[45])
        alle, groesse = suchbilder(daten)
        self.assertEqual((len(alle), groesse.width()), (50, 4))

    def test_ausschnitt_trifft_die_stelle(self):
        quelle = QImage(320, 360, QImage.Format.Format_RGB32)       # oben rot, unten blau
        for y in range(360):
            for x in range(320):
                quelle.setPixelColor(x, y, QColor("#ff0000" if y < 180 else "#0000ff"))
        quelle.save(self.pfad("x.png"))
        for oben, farbe in ((0.0, (255, 0, 0)), (0.5, (0, 0, 255))):
            bild = bilder_laden(self.pfad("x.png"), {"feld": [0, oben, 1, 0.5], "von": 0, "bis": 1})[0][0]
            for punkt in ((0, 0), (239, 134)):
                self.assertEqual(bild.pixelColor(*punkt).getRgb()[:3], farbe)

    def test_schnitt_pruefen(self):
        self.assertIsNone(schnitt_pruefen(None))
        for schlecht in ({}, 3, {"feld": [0, 0, 2, 1], "von": 0, "bis": 1}, {"feld": None, "von": 0, "bis": 41},
                         {"feld": None, "von": 2, "bis": 2}, {"feld": [0, float("nan"), 1, 1], "von": 0, "bis": 1}):
            with self.assertRaises((ValueError, KeyError, TypeError)):
                schnitt_pruefen(schlecht)


class Oberflaeche(Basis):
    def fenster(self, verbinden=verbinden_kabel):
        f = Hauptfenster(verbinden)
        self.addCleanup(f.close)
        f.show()
        self.warten(f)
        return f

    def warten(self, f):
        for _ in range(3000):
            self.app.processEvents()
            if not f.arbeiter.beschaeftigt:
                return
            QTest.qWait(10)
        self.fail("Die Aktion wird nicht fertig.")

    def speichern(self, f):
        f.speicherleiste.knopf_speichern.click()
        self.warten(f)

    def test_alle_effekte_speichern(self):
        for verbinden in (verbinden_funk, verbinden_kabel):
            f = self.fenster(verbinden)
            for name, (modus, _, _) in EFFEKTE.items():
                f.effekt_waehlen(modus)
                if f.aenderungen():
                    self.speichern(f)
                self.assertEqual(f.tastatur.licht()["modus"], modus, name)
                self.assertEqual(f.aenderungen(), [], name)

    def test_aendern_verwerfen_zuruecksetzen(self):
        f = self.fenster()
        f.licht.tempo.element.setValue(2)
        self.assertEqual(f.aenderungen(), ["Tempo"])
        self.assertTrue(f.licht.tempo.reset.isVisible())
        f.verwerfen()
        self.assertEqual(f.aenderungen(), [])
        f.licht.hell.element.setValue(1)
        f.licht.hell.reset.click()
        self.assertEqual(f.aenderungen(), [])

    def test_malen_und_rueckgaengig(self):
        f = self.fenster()
        f.tasten.pinsel_setzen((1, 2, 3))
        f.fuellen([0, 6])
        self.assertEqual(f.aenderungen(), ["Tastenfarben"])
        f.rueckgaengig()
        self.assertEqual(f.farben[0], WEISS)
        f.fuellen([0])
        self.speichern(f)
        self.assertEqual(f.tastatur.kanal.geraet.farben[0], 1)
        self.assertEqual((f.entwurf["modus"], f.aenderungen()), (21, []))
        self.assertTrue(os.path.exists(self.pfad("farben.json")))

    def test_entprellung_und_alles_zuruecksetzen(self):
        f = self.fenster()
        f.geraet.prellen.element.setValue(3)
        self.speichern(f)
        self.assertEqual(f.tastatur.licht()["entprellung"], 3)
        f.alles_zuruecksetzen()
        f.frage.nein.click()
        self.assertEqual(f.tastatur.licht()["entprellung"], 3)
        f.alles_zuruecksetzen()
        f.frage.ja.click()
        self.warten(f)
        self.assertEqual((f.tastatur.licht()["entprellung"], f.aenderungen()), (1, []))

    def test_schlafzeit(self):
        f = self.fenster()
        self.assertEqual(f.geraet.schlaf.wert.text(), "2 Minuten")
        f.geraet.schlaf.element.setValue(10)
        self.assertEqual((f.geraet.schlaf.wert.text(), f.aenderungen()), ("Nie", ["Schlafzeit"]))
        self.speichern(f)
        self.assertEqual((f.tastatur.licht()["schlaf"], f.tastatur.licht()["entprellung"], f.aenderungen()),
                         (0, 1, []))
        f.tastatur.kanal.geraet.konfig[0x18] = 9        # Wert, den die Auswahl nicht hat
        f._verbunden((f.tastatur, f.tastatur.licht(), f.tastatur.alle_effekte()))
        self.assertEqual((f.geraet.schlaf.wert.text(), f.aenderungen()), ("4,5 Minuten", []))
        f.geraet.schlaf.reset.click()
        self.assertEqual((f.entwurf["schlaf"], f.aenderungen()), (4, ["Schlafzeit"]))

    def test_upload_und_schliessen_gesperrt(self):
        f = self.fenster()
        gif_schreiben(self.pfad("x.gif"), [(255, 0, 0)], 100)
        f.bild_oeffnen(self.pfad("x.gif"))
        f.bild_senden()
        self.assertFalse(f.close())
        self.warten(f)
        geraet = f.tastatur.kanal.geraet
        hochgeladen = b"".join(geraet.bilder[0, n] for n in range(127))
        self.assertEqual(hochgeladen, t.rgb565(rgb_bytes(f.bilder[0])))

    def hochladen(self, f, farbe, name):
        gif_schreiben(self.pfad(name), [farbe, (0, 0, 0)], 100)
        f.bild_oeffnen(self.pfad(name))
        f.bild_senden()
        self.warten(f)

    def test_schnellwahl(self):
        f = self.fenster()
        f.bild_oeffnen(self.pfad("gibt_es_nicht.gif"))
        for i in range(8):
            self.hochladen(f, (i * 20, 0, 90), f"{i}.gif")
            os.remove(self.pfad(f"{i}.gif"))            # die Kopie muss reichen
        self.assertEqual([e["name"] for e in f.schnellwahl.eintraege], [f"{i}.gif" for i in range(7, 1, -1)])
        self.assertEqual(len(os.listdir(self.pfad("bilder"))), 6)
        erster = f.schnellwahl.eintraege[-1]["id"]
        f.display.pause.setText("250")
        f.display.schnellwahl.kacheln[erster].click()
        self.assertEqual(f.display.pause.text(), "100")
        self.assertNotEqual(f.schnellwahl.aktuell, erster)  # nur Vorschau, noch nicht geladen
        f.bild_senden()
        self.warten(f)
        self.assertEqual((f.schnellwahl.aktuell, f.schnellwahl.eintraege[0]["id"]), (erster, erster))
        neu = self.fenster()                            # nach einem Neustart
        self.assertEqual(neu.schnellwahl.aktuell, erster)
        self.assertEqual(len(neu.bilder), 2)
        self.assertTrue(neu.display.schnellwahl.kacheln[erster].aktuell)
        neu.schnellwahl_entfernen(erster)
        self.assertIsNone(neu.schnellwahl.aktuell)
        self.assertEqual(len(os.listdir(self.pfad("bilder"))), 5)

    def test_zuschneiden(self):
        f = self.fenster()
        self.assertFalse(f.display.knopf_schneiden.isEnabled())
        f.leiste.waehlen(2)
        gif_schreiben(self.pfad("x.gif"), [(i * 4, 0, 0) for i in range(60)], 100)
        f.bild_oeffnen(self.pfad("x.gif"))
        os.remove(self.pfad("x.gif"))                   # die Datei wird nicht mehr gebraucht
        z = f.display.zuschnitt
        f.display.knopf_schneiden.click()
        self.assertTrue(z.isVisible())
        self.assertFalse(f.display.normal.isVisible())
        z.ausschnitt.vergroessern(0.5)
        z.ausschnitt.verschieben(5, -5)                 # bleibt im Bild
        x, y, breite, hoehe = z.ausschnitt.feld
        self.assertAlmostEqual(x + breite, 1)
        self.assertEqual(y, 0)
        self.assertAlmostEqual(breite / hoehe, 16 / 9)
        z.leiste.bis_setzen(60)
        self.assertEqual((z.leiste.von, z.leiste.bis), (20, 60))    # hoechstens 40 Bilder
        z.leiste.von_setzen(50)
        z.knopf_ok.click()
        self.assertFalse(z.isVisible())
        self.assertEqual(len(f.bilder), 10)
        self.assertEqual(f.bilder[0].pixelColor(0, 0).red(), 200)
        self.assertIn("zugeschnitten", f.display.info.text())
        schnitt = f.quelle[2]
        f.bild_senden()
        self.warten(f)
        neu = self.fenster()                            # nach einem Neustart
        self.assertEqual((len(neu.bilder), neu.quelle[2]), (10, schnitt))
        neu.leiste.waehlen(2)
        neu.display.knopf_schneiden.click()             # der alte Schnitt laesst sich weiter aendern
        z = neu.display.zuschnitt
        self.assertEqual((len(z.bilder), z.schnitt()), (60, schnitt))
        z.ganz.click()
        z.leiste.von_setzen(0)
        z.leiste.bis_setzen(40)
        self.assertIsNone(z.schnitt())                  # nichts geschnitten
        QTest.keyClick(z.ausschnitt, Qt.Key.Key_Escape)
        self.assertFalse(z.isVisible())
        self.assertEqual(neu.quelle[2], schnitt)

    def test_zuschneiden_mit_der_maus(self):
        f = self.fenster()
        f.leiste.waehlen(2)
        gif_schreiben(self.pfad("x.gif"), [(1, 2, 3)], 100)
        f.bild_oeffnen(self.pfad("x.gif"))
        f.zuschneiden()
        z = f.display.zuschnitt
        self.assertFalse(z.zeit.isVisible())            # ein einzelnes Bild hat keine Zeitleiste
        a, links = z.ausschnitt, Qt.MouseButton.LeftButton
        rahmen = a._rahmen()
        ecke, ziel = rahmen.bottomRight().toPoint(), rahmen.center().toPoint()
        QTest.mousePress(a, links, pos=ecke)
        QTest.mouseMove(a, ziel)
        QTest.mouseRelease(a, links, pos=ziel)
        self.assertAlmostEqual(a.feld[2], 0.5, delta=0.02)
        self.assertAlmostEqual(a.feld[0], 0, delta=0.001)
        mitte = a._rahmen().center().toPoint()
        QTest.mousePress(a, links, pos=mitte)
        QTest.mouseMove(a, mitte + QPoint(30, 0))
        QTest.mouseRelease(a, links, pos=mitte)
        self.assertAlmostEqual(a.feld[0] * a._bildflaeche().width(), 30, delta=1.5)

    def test_abgebrochener_upload_loescht_markierung(self):
        f = self.fenster()
        self.hochladen(f, (9, 9, 9), "a.gif")
        self.assertIsNotNone(f.schnellwahl.aktuell)
        with mock.patch.object(f.tastatur.kanal, "bilder_senden", side_effect=t.TastaturFehler("weg")):
            f.bild_senden()
            self.warten(f)
        self.assertIsNone(f.schnellwahl.aktuell)
        self.assertEqual(len(f.schnellwahl.eintraege), 1)

    def test_kaputte_schnellwahl(self):
        for inhalt in ("", "[]", '{"aktuell": 3, "eintraege": [{"id": "../x", "name": 1, "pause": 2}]}'):
            with open(self.pfad("verlauf.json"), "w") as datei:
                datei.write(inhalt)
            self.assertEqual(self.fenster().schnellwahl.eintraege, [])

    def test_funk_zeigt_hinweis(self):
        f = self.fenster(verbinden_funk)
        f.leiste.waehlen(2)
        self.assertTrue(f.display.funk.isVisible())
        self.assertFalse(f.display.upload.isVisible())

    def test_kabel_gezogen(self):
        f = self.fenster()

        def weg(*_):
            raise OSError("weg")

        f.tastatur.kanal.geraet.feature_setzen = weg
        f.uhr_stellen()
        self.warten(f)
        self.assertIsNone(f.tastatur)
        self.assertFalse(f.geraet.knopf_uhr.isEnabled())
        f.neu_verbinden()
        self.warten(f)
        self.assertIsNotNone(f.tastatur)

    @unittest.skipUnless(sys.platform == "win32", "braucht Windows")
    def test_angaben_fuer_die_taskleiste(self):
        from k95.gui import taskleiste
        angaben = taskleiste.angaben()
        for pfad in (*angaben[taskleiste.STARTBEFEHL].strip('"').split('" "'), angaben[taskleiste.SYMBOL][:-2]):
            self.assertTrue(os.path.isfile(pfad), pfad)

    def test_vorschau_steht_wenn_aus(self):
        f = self.fenster()
        self.assertTrue(f.bild.takt.isActive())
        f.schalter.click()
        self.assertFalse(f.bild.takt.isActive())


if __name__ == "__main__":
    unittest.main()
