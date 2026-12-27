# Analyse der Original-Software (RedThunder K95, OemDrv.exe)

Quellen: Konfiguration (`KB.ini`, `Cfg.ini`), Textdatei der Oberfläche, HID-Abfrage der Tastatur,
öffentliche Protokoll-Doku (Link in der README). Nicht dekompiliert. Das Fenster selbst konnte nicht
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
- Die 96 LED-Nummern stimmen mit `KB.ini` überein
