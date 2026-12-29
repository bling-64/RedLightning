# K95-Client

Inoffizieller Client für die RedThunder-K95-Tastatur, für Linux und Windows.
Geschrieben in Python, Oberfläche mit Qt (PySide6).

## Start unter Linux

1. Pakete installieren:
   - Debian/Ubuntu: `sudo apt install python3 python3-venv libxcb-cursor0`
     (`libxcb-cursor0` braucht Qt unter X11)
   - Arch: `sudo pacman -S python xcb-util-cursor`
2. Im Projektordner: `sh install.sh`. Das legt unter `~/.local/share/k95-client/venv` eine eigene
   Python-Umgebung an, lädt PySide6 hinein und fragt einmal nach dem sudo-Passwort für die udev-Regel.
3. Kabel oder Funk-Empfänger einmal neu einstecken, dann `k95-client` starten

Ohne Tastatur ausprobieren: `k95-client --demo` (Kabel) oder `k95-client --demo-funk`

## Start unter Windows

Die Original-Software beenden, dann `start-windows.bat` öffnen.
Beim ersten Start wird das Paket PySide6-Essentials installiert, falls es fehlt.
Von Hand geht das mit `python -m pip install -r requirements.txt`.

Für eine Verknüpfung ohne schwarzes Fenster: Ziel `pythonw.exe` mit `k95-client.pyw` dahinter,
das Symbol ist `k95.ico`.

## Bedienung

- **Licht:** Effekt, Helligkeit, Tempo und Farbe. Die Tastatur im Fenster zeigt eine angenäherte Vorschau.
- **Tasten:** Farbe mischen und auf die Tasten malen. Strg+Z macht rückgängig.
- **Display:** Bild oder GIF öffnen oder ins Fenster ziehen und hochladen.
  **Zuschneiden** wählt den Bildausschnitt und bei GIFs Anfang und Ende. Die Datei selbst bleibt unverändert.
  Die letzten sechs hochgeladenen Bilder stehen in der Schnellwahl, der Haken zeigt das aktuelle.
- **Gerät:** Uhr, Schlafzeit, Entprellung, Sicherung und Alles zurücksetzen.

Änderungen an Licht, Tastenfarben, Schlafzeit und Entprellung gehen erst mit **Speichern** (Strg+S) auf die Tastatur.

## Terminal

Die Terminalbefehle brauchen PySide6 nicht.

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
| Uhr im Display, Schlafzeit, Entprellung, Sicherung | ja | ja |
| Bild oder GIF aufs Display (1 bis 40 Bilder) | ja | nein, kann die Tastatur nicht |

Über Bluetooth lässt sich nichts einstellen. Gespeichertes Licht bleibt dort aber erhalten.

**Fehlt:** Tasten umbelegen, Makros, Licht nach Musik, Firmware-Update, Werksreset.
Firmware-Update und Werksreset sind Absicht, weil dabei etwas kaputtgehen kann.

## Sicherheit

- Vor der ersten Änderung wird der Originalzustand als `original.json` gespeichert
  (Linux: `~/.config/k95-client`, Windows: `%APPDATA%\k95-client`).
- Tastenfarben sind darin **nicht** enthalten. Vorhandene eigene Farben werden überschrieben.
- **Alles zurücksetzen** (Bereich Gerät) setzt Effekte, Schlafzeit, Entprellung und Tastenfarben auf Standard und
  sichert den Stand davor als `vor-reset.json`. Es benutzt nicht den Werksreset der Tastatur.
- Die Tastatur verrät nicht, was auf ihrem Display ist. Der Haken in der Schnellwahl meint das letzte Bild,
  das von diesem PC geladen wurde.
- Es werden nur Befehle aus einer festen Liste gesendet. Der Werksreset ist gesperrt.

## Aufbau

```
k95/tasten.py        Tastenlayout und Effekte
k95/tastatur.py      Befehle der Tastatur (Protokoll)
k95/usb_linux.py     USB-Zugriff über /dev/hidraw
k95/usb_windows.py   USB-Zugriff über hid.dll
k95/gui/             Oberfläche
k95/demo.py          nachgebaute Tastatur für Demo und Tests
```

Tests: `python3 -m unittest discover tests`

## Quellen

Das Protokoll stammt aus der Dokumentation von
[redthunder-k95-studio](https://github.com/ErithacusRubecula-flyaway/redthunder-k95-studio)
(MIT-Lizenz, Copyright (c) 2026 ErithacusRubecula). Der Code hier ist neu geschrieben und enthält
keine Dateien oder Grafiken der Original-Software. Kein Produkt von RedThunder.

## Lizenz

Copyright (c) 2026 bling-64. Dieses Projekt steht unter der GNU General Public License v3.0
(GPL-3.0), der ganze Text steht in [LICENSE](LICENSE). Du darfst es benutzen, verändern und
weitergeben. Wer es weitergibt, auch verändert, muss den Quellcode unter derselben Lizenz mitgeben.
