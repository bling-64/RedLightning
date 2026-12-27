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
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None
else:
    from k95.gui import stil
    from k95.gui.bilder import bilder_laden, rgb_bytes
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
        f.geraet.regler.setValue(9)
        self.speichern(f)
        self.assertEqual(f.tastatur.licht()["entprellung"], 9)
        f.alles_zuruecksetzen()
        f.frage.nein.click()
        self.assertEqual(f.tastatur.licht()["entprellung"], 9)
        f.alles_zuruecksetzen()
        f.frage.ja.click()
        self.warten(f)
        self.assertEqual((f.tastatur.licht()["entprellung"], f.aenderungen()), (4, []))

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

    def test_vorschau_steht_wenn_aus(self):
        f = self.fenster()
        self.assertTrue(f.bild.takt.isActive())
        f.schalter.click()
        self.assertFalse(f.bild.takt.isActive())


if __name__ == "__main__":
    unittest.main()
