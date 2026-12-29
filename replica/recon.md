# Analyse der Original-Software (RedThunder K95, OemDrv.exe)

Quellen: Konfiguration (`KB.ini`, `Cfg.ini`), Textdatei der Oberfläche, HID-Abfrage der Tastatur,
öffentliche Protokoll-Doku (Link in der README). Für die Stellen von Schlafzeit und Entprellung wurde der
Maschinencode von `OemDrv.exe` gelesen, sonst nichts dekompiliert. Das Fenster selbst konnte nicht
angesehen werden, weil es als Administrator läuft.

## Bereiche
- S01 Tasten: Belegung für Standard, FN1, FN2, Tap
- S02 Makros: aufnehmen, bearbeiten, Ordner
- S03 Lichteffekt: 18 Effekte, eigene Farben, aus
- S04 Musik: Licht nach Systemton
- S05 Display: 240 x 135 Pixel, höchstens 40 Bilder
- S06 Einstellungen: Schlafzeit, Entprellung, Sprache, Reset, Update

## Hardware
- Kabel `258A:019D`, Funk-Empfänger `258A:0150`, Hersteller-Bereich `FF02`
- Am Gerät geprüft (Funk, nur gelesen): Befehl `0x44` liefert 128 Bytes mit Endmarke `5A A5`
- Die Prüfsumme dieser Antworten folgt nicht der Formel der gesendeten Pakete
- Konfiguration, Stelle `0x03`: Entprellung (0 bis 4, Standard 1). Stelle `0x18`: Schlafzeit in Schritten von
  30 Sekunden (Auswahl 30 s, 1, 1,5, 2, 3, 4, 5, 10, 15, 20 min, 0 = nie, Standard 2 min).
  Die öffentliche Doku nennt `0x18` Entprellung und `0x16` Schlafzeit. Der Code des Originals widerspricht dem:
  Er schreibt an `0x16` den Tap-Wert. Auch der Originalzustand (`0x03` = 1, `0x18` = 4) passt zu den Standards.
- Die 96 LED-Nummern stimmen mit `KB.ini` überein
