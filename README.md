# K95-Client

Inoffizieller Client für die RedThunder-K95-Tastatur, für Linux und Windows.
Geschrieben in Python, Oberfläche mit Tkinter.

## Start unter Linux

1. Pakete installieren:
   - Debian/Ubuntu: `sudo apt install python3 python3-tk python3-pil python3-pil.imagetk`
   - Arch: `sudo pacman -S python tk python-pillow`
2. Im Projektordner: `sh install.sh` (fragt einmal nach dem sudo-Passwort für die udev-Regel)
3. Kabel oder Funk-Empfänger einmal neu einstecken, dann `k95-client` starten

Ohne Tastatur ausprobieren: `python3 -m k95 --demo`

## Start unter Windows

Die Original-Software beenden, dann `start-windows.bat` öffnen.
Beim ersten Start wird das Paket Pillow (für Bilder) installiert, falls es fehlt.
Von Hand geht das mit `python -m pip install -r requirements.txt`.

## Terminal

```
k95-client status
k95-client uhr
k95-client effekt Atmen --helligkeit 4 --tempo 2 --farbe 7
```

## Was geht

| Funktion | Kabel | Funk (2,4 GHz) |
|---|---|---|
| 18 Lichteffekte, Helligkeit, Tempo, Farbe | ja | ja |
| Farbe pro Taste | ja | ja |
| Uhr im Display, Entprellung, Sicherung | ja | ja |
| Bild oder GIF aufs Display (1 bis 40 Bilder) | ja | nein, kann die Tastatur nicht |

Über Bluetooth lässt sich nichts einstellen. Gespeichertes Licht bleibt dort aber erhalten.

**Fehlt:** Tasten umbelegen, Makros, Licht nach Musik, Schlafzeit, Firmware-Update, Werksreset.
Firmware-Update und Werksreset sind Absicht, weil dabei etwas kaputtgehen kann.

## Sicherheit

- Vor der ersten Änderung wird der Originalzustand als `original.json` gespeichert
  (Linux: `~/.config/k95-client`, Windows: `%APPDATA%\k95-client`).
- Tastenfarben sind darin **nicht** enthalten. Vorhandene eigene Farben werden überschrieben.
- **Alles zurücksetzen** (Reiter Gerät) setzt Effekte, Entprellung und Tastenfarben auf Standard und
  sichert den Stand davor als `vor-reset.json`. Es benutzt nicht den Werksreset der Tastatur.
- Es werden nur Befehle aus einer festen Liste gesendet. Der Werksreset ist gesperrt.

## Aufbau

```
k95/tasten.py        Tastenlayout und Effekte
k95/tastatur.py      Befehle der Tastatur (Protokoll)
k95/usb_linux.py     USB-Zugriff über /dev/hidraw
k95/usb_windows.py   USB-Zugriff über hid.dll
k95/app.py           Oberfläche
k95/demo.py          nachgebaute Tastatur für Demo und Tests
```

Tests: `python3 -m unittest discover tests`

## Quellen

Das Protokoll stammt aus der Dokumentation von
[redthunder-k95-studio](https://github.com/ErithacusRubecula-flyaway/redthunder-k95-studio)
(MIT-Lizenz, Copyright (c) 2026 ErithacusRubecula). Der Code hier ist neu geschrieben und enthält
keine Dateien oder Grafiken der Original-Software. Kein Produkt von RedThunder.
