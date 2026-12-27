"""Start im Ordner K95-Client:  python3 -m unittest discover tests"""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if sys.platform == "win32":
    sys.modules["fcntl"] = types.SimpleNamespace(ioctl=None)     # gibt es nur unter Linux

from k95 import tastatur as t
from k95 import usb_linux
from k95.demo import verbinden_funk, verbinden_kabel
from k95.tasten import EFFEKTE, TASTEN, ZONEN

# Echte Antwort der Tastatur ueber den Funk-Empfaenger
ECHT = bytes.fromhex("13 44 0a 00 0e 00 03 03 01 00 00 13 04 0b 00 0b 20 01 00 16")


class Basis(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(t, "ordner", lambda: self.tmp.name)
        p.start()
        self.addCleanup(p.stop)
        self.tastaturen = [verbinden_funk(), verbinden_kabel()]


class Protokoll(Basis):
    def test_paket_wie_echte_tastatur(self):
        self.assertEqual(t.Funk(None).paket(0x44, 10, 0, ECHT[5:19])[:19], ECHT[:19])

    def test_echte_antwort_wird_angenommen(self):
        funk = self.tastaturen[0]
        funk.kanal.geraet.antworten.append(ECHT)
        self.assertEqual(funk.kanal._antwort(0x44, 0.1), ECHT)

    def test_werksreset_gesperrt(self):
        funk, kabel = self.tastaturen
        for kanal, befehl in ((funk.kanal, 0x06), (kabel.kanal, 0x11), (funk.kanal, 0x0C)):
            with self.assertRaises(t.TastaturFehler):
                kanal.schreiben(befehl, b"\0")
        self.assertNotIn(0x06, t.Funk.SCHREIBEN_ERLAUBT)
        self.assertNotIn(0x11, t.Kabel.SCHREIBEN_ERLAUBT)

    def test_fremde_meldung_wird_uebersprungen(self):
        funk = self.tastaturen[0]
        funk.kanal.geraet.antworten.append(funk.kanal.paket(0x0A, 1, 0, b"\2\1\0\0"))
        self.assertEqual(funk.licht()["modus"], 11)

    def test_keine_antwort(self):
        funk = self.tastaturen[0]
        with mock.patch.object(funk.kanal.geraet, "lesen", return_value=None):
            with self.assertRaisesRegex(t.TastaturFehler, "antwortet nicht"):
                funk.konfig()


class Licht(Basis):
    def test_alle_effekte(self):
        for k in self.tastaturen:
            for name, (modus, _, _) in EFFEKTE.items():
                vorher = k.konfig()
                k.effekt(modus, 2, 3, 5)
                licht = k.licht()
                self.assertEqual(licht["modus"], modus, name)
                if modus:
                    self.assertEqual((licht["helligkeit"], licht["tempo"], licht["farbe"]), (2, 3, 5))
                nachher = k.konfig()
                geaendert = [i for i in range(128) if vorher[i] != nachher[i]]
                self.assertLessEqual(len(geaendert), 4, name)

    def test_werte_aller_effekte(self):
        for k in self.tastaturen:
            k.effekt(2, 0, 4, 1)
            k.effekt(21, 3, 0, 0)
            k.effekt(5, 2, 1, 6)
            werte = k.alle_effekte()
            self.assertEqual(sorted(werte), sorted(e[0] for e in EFFEKTE.values() if e[0]))
            self.assertEqual(werte[2], {"helligkeit": 0, "tempo": 4, "farbe": 1})
            self.assertEqual(werte[21], {"helligkeit": 3, "tempo": 0, "farbe": 0})
            licht = k.licht()
            self.assertEqual(werte[5], {n: licht[n] for n in ("helligkeit", "tempo", "farbe")})

    def test_eigene_farben(self):
        for k in self.tastaturen:
            k.eigene_farben({0: (1, 2, 3), 112: (4, 5, 6)}, 4)
            f = k.kanal.geraet.farben
            self.assertEqual(len(f), 378)
            self.assertEqual((f[0], f[126], f[252]), (1, 2, 3))
            self.assertEqual((f[112], f[238], f[364]), (4, 5, 6))
            self.assertEqual(k.licht()["modus"], 21)

    def test_ungueltige_konfig_wird_nicht_geschrieben(self):
        for k in self.tastaturen:
            with self.assertRaises(t.TastaturFehler):
                k.konfig_schreiben(bytes(128))


class Geraet(Basis):
    def test_sicherung(self):
        k = self.tastaturen[0]
        original = k.konfig()
        k.effekt(1, 0, 0, 0)
        k.entprellung(9)
        self.assertEqual(k.licht()["entprellung"], 9)
        k.wiederherstellen(os.path.join(self.tmp.name, "original.json"))
        self.assertEqual(k.konfig(), original)

    def test_alles_zuruecksetzen(self):
        for k in self.tastaturen:
            start = k.konfig()
            k.eigene_farben({0: (1, 2, 3)}, 1)
            k.effekt(2, 0, 1, 3)
            k.entprellung(20)
            vorher = k.konfig()
            k.alles_zuruecksetzen()
            self.assertEqual(k.konfig(), start)     # Demo startet mit den Werten der echten K95
            f = k.kanal.geraet.farben
            for taste in TASTEN:
                self.assertEqual((f[taste[1]], f[126 + taste[1]], f[252 + taste[1]]), (255, 255, 255))
            k.wiederherstellen(os.path.join(self.tmp.name, "vor-reset.json"))
            self.assertEqual(k.konfig(), vorher)

    def test_kaputte_sicherung(self):
        pfad = os.path.join(self.tmp.name, "x.json")
        for inhalt in ("", "[]", '{"konfig": "zz"}', '{"konfig": "00"}'):
            with open(pfad, "w") as datei:
                datei.write(inhalt)
            with self.assertRaises(t.TastaturFehler):
                self.tastaturen[0].wiederherstellen(pfad)

    def test_sicherung_ohne_schreibrecht_ist_kein_usb_fehler(self):
        pfad = os.path.join(self.tmp.name, "gibt", "es", "nicht.json")
        for aktion in (self.tastaturen[0].sichern, self.tastaturen[0].wiederherstellen):
            with self.assertRaises(t.TastaturFehler):
                aktion(pfad)

    def test_uhr(self):
        for k in self.tastaturen:
            k.uhr_stellen()
            uhr = k.kanal.geraet.uhr
            self.assertEqual(len(uhr), 14)
            self.assertGreaterEqual(int.from_bytes(uhr[3:5], "little"), 2026)

    def test_bilder(self):
        funk, kabel = self.tastaturen
        bild = t.rgb565(bytes([255, 0, 0]) * (240 * 135))
        self.assertEqual((len(bild), bild[:2]), (64800, b"\xf8\x00"))
        with self.assertRaisesRegex(t.TastaturFehler, "Kabel"):
            funk.bilder_senden([bild], 120)
        kabel.bilder_senden([bild, bild], 120)
        g = kabel.kanal.geraet
        self.assertEqual(b"".join(g.bilder[1, n] for n in range(127)), bild)
        self.assertEqual([b[0] >> 6 for b in g.bild_befehle], [1, 0])      # Start, Fertig


class Bilder(unittest.TestCase):
    def setUp(self):
        try:
            from PIL import Image
            from k95.app import bilder_laden
        except ImportError:
            self.skipTest("braucht Pillow und Tkinter")
        self.Image, self.laden = Image, bilder_laden
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name

    def test_gif(self):
        farben = [(i * 5, 255 - i * 5, 80) for i in range(45)]
        bilder = [self.Image.new("RGB", (100, 100), f) for f in farben]
        pfad = os.path.join(self.tmp, "x.gif")
        bilder[0].save(pfad, save_all=True, append_images=bilder[1:], duration=200)
        geladen, pause, gekuerzt = self.laden(pfad)
        self.assertEqual((len(geladen), pause, gekuerzt), (40, 200, True))
        self.assertNotEqual(geladen[0].tobytes(), geladen[1].tobytes())
        self.assertEqual(len(t.rgb565(geladen[0].tobytes())), 64800)

    def test_transparentes_png(self):
        pfad = os.path.join(self.tmp, "x.png")
        self.Image.new("RGBA", (500, 80), (255, 0, 0, 0)).save(pfad)
        geladen, _, gekuerzt = self.laden(pfad)
        self.assertEqual((len(geladen), geladen[0].size, gekuerzt), (1, (240, 135), False))
        self.assertEqual(geladen[0].getpixel((120, 67)), (0, 0, 0))

    def test_keine_bilddatei(self):
        pfad = os.path.join(self.tmp, "x.png")
        with open(pfad, "w") as datei:
            datei.write("kein Bild")
        with self.assertRaises(OSError):
            self.laden(pfad)


class Layout(unittest.TestCase):
    def test_tasten(self):
        leds = [taste[1] for taste in TASTEN]
        self.assertEqual(len(leds), 96)
        self.assertEqual(len(set(leds)), 96)
        self.assertEqual(sorted(sum(ZONEN.values(), [])), sorted(leds))

    def test_keine_ueberlappung(self):
        for i, (n1, _, x1, y1, b1, h1) in enumerate(TASTEN):
            for n2, _, x2, y2, b2, h2 in TASTEN[i + 1:]:
                getrennt = x1 + b1 <= x2 or x2 + b2 <= x1 or y1 + h1 <= y2 or y2 + h2 <= y1
                self.assertTrue(getrennt, f"{n1} liegt auf {n2}")


class Linux(unittest.TestCase):
    def test_ioctl_nummern(self):
        self.assertEqual(usb_linux._ioctl_nummer(0x06, 520), 0xC2084806)
        self.assertEqual(usb_linux._ioctl_nummer(0x07, 520), 0xC2084807)

    def test_finde(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, inhalt in (("hidraw0", b"\x05\x01\x09\x06"), ("hidraw1", b"\x06\x02\xff\x09\x02\xa1\x01\x85\x13")):
                os.makedirs(f"{tmp}/{name}/device")
                with open(f"{tmp}/{name}/device/uevent", "w") as datei:
                    datei.write("HID_ID=0003:0000258A:00000150\n")
                with open(f"{tmp}/{name}/device/report_descriptor", "wb") as datei:
                    datei.write(inhalt)
            ordner = [f"{tmp}/hidraw0", f"{tmp}/hidraw1"]
            with mock.patch.object(usb_linux.glob, "glob", return_value=ordner):
                self.assertEqual(usb_linux.finde(0x258A, 0x0150, 0x13), "/dev/hidraw1")
                self.assertIsNone(usb_linux.finde(0x258A, 0x019D, 0x09))

    @unittest.skipIf(sys.platform == "win32", "braucht Linux")
    def test_lesen_filtert_andere_reports(self):
        lese_ende, schreib_ende = os.pipe()
        g = usb_linux.Geraet.__new__(usb_linux.Geraet)
        g.fd = lese_ende
        os.write(schreib_ende, ECHT)
        self.assertEqual(g.lesen(0x13, 20, 1), ECHT)
        os.write(schreib_ende, b"\x07" * 20)
        self.assertIsNone(g.lesen(0x13, 20, 0.05))


if __name__ == "__main__":
    unittest.main()
