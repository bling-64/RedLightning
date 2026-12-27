# GUI-Plan 2: neue Oberfläche mit Qt

## Warum neu
Tkinter zeichnet ohne Kantenglättung und kennt keine weichen Übergänge. Mehr Farbe hilft da nicht.
Qt (PySide6) kann beides, läuft unter Windows und Linux und zeigt auch Bilder und GIFs selbst an.

## Richtung
- Produkt: stellt Licht und Display der K95 ein, für Leute, die genau diese Tastatur besitzen.
- Charakter: ruhig, handfest, reaktionsschnell.
- Welt: Schreibtisch am Abend. Dunkles Tastaturgehäuse, matte Tastenkappen, Licht von unten.
- Moment: die große Tastatur im Fenster. Sie leuchtet live so, wie der gewählte Effekt gemeint ist.
- Eigenes Detail: Nach dem Speichern läuft einmal ein Lichtstreifen über die Tastatur im Fenster.

## Aufbau
```
+--------+---------------------------------------------+
| Licht  |  Neonstrom                    Funk, verbunden|
| Tasten |  [ große Tastatur mit Live-Licht          ]  |
| Display|  Effekte      |  Helligkeit  ----o   4       |
| Gerät  |  (Liste)      |  Tempo       --o     3       |
|        |               |  Farbe       o o o o o o o o |
+--------+---------------------------------------------+
| Nicht gespeichert: Tempo      [Verwerfen] [Speichern]|
+------------------------------------------------------+
```
- Seitenleiste mit vier Bereichen, 200 breit, Zeilen 36 hoch.
- Die Tastatur bleibt bei "Licht" und "Tasten" stehen, nur der Bereich darunter wechselt.
- Speicherleiste erscheint nur bei ungespeicherten Änderungen und nennt sie beim Namen.
- Zurücksetzen pro Feld: kleiner Pfeil-Knopf am Feld, nur sichtbar, wenn der Wert vom Standard abweicht.
- Fehler und Erfolg als kurze Meldung unten, Fehler bleiben stehen, bis man sie schließt.

## Bereiche
- Licht: Effektliste, Helligkeit, Tempo, Farbplatz, Live-Vorschau.
- Tasten: Malen durch Klicken und Ziehen, Farbfeld mit Hex-Eingabe, zuletzt benutzte Farben, Bereiche füllen,
  Rückgängig (Strg+Z).
- Display: Vorschau im gezeichneten Display-Rahmen, Datei öffnen oder hineinziehen, Pause, Fortschritt mit Restzeit.
  Über Funk steht dort, was zu tun ist, statt eines Fehlers nach dem Klick.
- Gerät: Verbindung, Uhr, Entprellung, Sicherung, Alles zurücksetzen (mit Rückfrage).

## Werte
- Flächen: #161718, #1d1e20, #26282a. Linien: Weiß mit 8 %. Text: #ececea, #a9aaa8, #8a8b89.
- Akzent: Sand der echten Tastenkappen #e6c594 mit dunkler Schrift #1e170c, nur für Speichern, Auswahl und Fokus.
- Abstände 4, 8, 12, 16, 24, 32. Ecken: Knöpfe 8, Flächen 12, Tasten 5.
- Bewegung: 120 ms für Rückmeldung, 200 ms für Seitenwechsel und Leisten, eine Kurve (OutCubic).
  Die Licht-Vorschau läuft mit höchstens 30 Bildern pro Sekunde und stoppt, wenn das Fenster nicht sichtbar ist.
  Ein Schalter "Vorschau bewegen" hält sie an.
- Keine Verläufe auf Flächen, kein Leuchten um Knöpfe, keine Emojis. Leuchten darf nur die Tastatur.

## Schrift
- Windows: "Segoe UI Variable Text", für den Seitentitel "Segoe UI Variable Display", sonst "Segoe UI".
  Linux: "Inter", "Noto Sans", "Cantarell", sonst die Systemschrift. Nichts fest voraussetzen, nichts herunterladen.
- Vier Rollen, mehr nicht: Titel 24 (halbfett), Bereich 15 (halbfett), Text 14 (normal), Hinweis 12 (normal).
- Tastenbeschriftung: gleiche Schrift, 11 bis 12, wächst mit der Tastatur, nie abgeschnitten.
- Zahlen gleich breit. Zeilen mit genug Luft. Größen in Pixeln, damit Windows und Linux gleich wirken.
- Beschriftung, Wert und Knopf einer Zeile stehen auf einer Grundlinie.

## Objekte
- Die Tastatur sieht aus wie die echte K95: fast schwarzes Gehäuse mit runden Ecken und feiner Kante.
  Kappen in drei Farben: Anthrazit (Buchstaben, Zahlen, F1-F4, F9-F12), Grau (F5-F8, Entf, Rück, Tab, Caps, Shift,
  Strg, Win, Alt, AltGr, Fn, oberste Nummernblock-Reihe, Plus), Sand (Esc, Enter, Leertaste, Pfeile, Nummernblock-Enter).
  Schrift: gold auf Anthrazit, hell auf Grau, dunkel auf Sand.
- Jede Kappe hat eine etwas hellere Oberseite, die kleiner ist und leicht nach oben versetzt (wie eine echte Kappe).
  Das Licht scheint in den Fugen und als Schimmer am Kappenrand, nicht als flächige Farbe über der Beschriftung.
- Oben rechts über dem Nummernblock (x 15,5 bis 19,5, y 0 bis 1) Display und Drehrad. Im Display läuft die Uhr
  oder das im Bereich "Display" gewählte Bild. Das Drehrad ist Zierde und nicht bedienbar.
- Beim Bemalen (Tasten) zeigt jede Kappe ihre Farbe deutlich, Beschriftung bleibt lesbar.
- Knöpfe, Regler, Felder und Listen kommen aus einer Familie: gleiche Höhe 36, Ecken 8, feine Linie.
  Regler mit dünner Schiene und rundem Griff, gefüllter Teil in Sand. Alles selbst gezeichnet, keine
  Standard-Optik von Qt und keine Grafik der Original-Software.
- Symbole: ein Satz, selbst gezeichnete Linien, 18 groß, Strich 1,5.

## Ehrlich bleiben
- Die Live-Vorschau ist angenähert, die Tastatur rechnet ihre Effekte selbst. Das steht dezent dabei.
- Farbplatz 1 bis 6: Farbton unbekannt, deshalb nummeriert und nicht bunt gemalt. Weiß und Bunt sind bekannt.

## Technik
- Neuer Ordner `k95/gui/`: `fenster.py`, `tastaturbild.py`, `vorschau.py`, `bausteine.py`, `stil.py`, `arbeiter.py`.
- `tastatur.py`, `usb_*.py`, `tasten.py`, `demo.py` bleiben unverändert.
- USB nur in einem Hintergrund-Thread, Ergebnisse per Qt-Signal. Schließen während der Übertragung bleibt gesperrt.
- Bilder lädt Qt (`QImageReader`), Pillow entfällt dann.
- Die alte Tkinter-Oberfläche wird erst entfernt, wenn die neue alles kann und die Tests laufen.
- Linux: `install.sh` legt eine eigene Python-Umgebung an, damit es auf jeder Distribution gleich läuft.

## Fertig, wenn
- alle Funktionen von heute gehen, geprüft mit der Demo-Tastatur über Kabel und Funk
- jeder Bereich mit Tastatur bedienbar ist, Textkontrast mindestens 4,5:1
- Fenster ab 960 x 640 nichts abschneidet, auch bei 150 % Skalierung
- die Vorschau im Leerlauf den PC nicht spürbar belastet
