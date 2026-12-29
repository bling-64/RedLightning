# Makros und Tastenbelegung: Aufbau der Daten

Quelle: Maschinencode von `OemDrv.exe` (nur gelesen). Schreiben ist am Gerät noch **nicht** geprüft.

Ein Makro besteht aus zwei Teilen: dem Ablauf im Makrospeicher und einem Verweis darauf in der Tastenbelegung.

## Befehle

| | Kabel (Report 09) | Funk (Report 13) |
|---|---|---|
| Belegung schreiben / lesen | `03` / `83`, Ebene in Byte 2 | `01` / `41`, Ebene in den oberen 4 Bits von Byte 4 |
| Makros schreiben / lesen | `05` / `85` | `03` / `43`, Block (je 512 Byte) in den oberen 4 Bits von Byte 4 |

**Achtung:** `03` heißt beim Kabel Belegung, beim Funk aber Makros.

Kabel, mehrere Pakete: Byte 4 = Anzahl, Byte 5 = Nummer, Byte 6-7 = Länge (höchstens 512).

## Tastenbelegung

- 4 Ebenen: 0 Standard, 1 FN1, 2 FN2, 3 Tap.
- Je Ebene 512 Byte: 128 Plätze zu 4 Byte. Platznummer = LED-Nummer der Taste. Die letzten 2 Byte sind `5A A5`.

| Byte 0 | Byte 1 | Byte 2 | Byte 3 |
|---|---|---|---|
| `00` Taste | Strg, Umschalt usw. als Bits | zweite Taste oder 0 | Taste (HID-Nummer) |
| `02` Medientaste | 0 | Nummer, oberes Byte | Nummer, unteres Byte |
| `03` Makro | Art, siehe unten | Anzahl | Nummer des Makros, ab 0 |

Art: `01` = so oft wie in Byte 2, `02` = bis eine beliebige Taste gedrückt wird, `04` = bis zum Loslassen
(bei `02` und `04` steht in Byte 2 eine 1).

## Makrospeicher

Immer 4096 Byte am Stück, der Rest ist 0:

1. Verzeichnis: je Makro Anfang und Länge, je 2 Byte, kleines Ende zuerst. Der Anfang zählt ab Speicherbeginn.
2. Danach die Makros: 1 Byte Länge des Namens in Byte, Name (UTF-16, höchstens 30 Zeichen), dann die Schritte.

Jeder Schritt hat 4 Byte:

| Byte | Inhalt |
|---|---|
| 0 | Bit 7: Taste loslassen. Bits 4-6: Art. Bits 0-3: Pause, Bits 16-19 |
| 1, 2 | Pause, Bits 8-15 und 0-7 |
| 3 | Taste (HID-Nummer), Maustaste oder Bewegung |

- Die Pause in ms gilt **nach** dem Schritt.
- Art: 0 Taste, 1 Strg/Umschalt/Alt/Win (`E0`-`E7`), 2 Maustaste (`01`, `02`, `04`, `08`, `10`),
  3 und 4 Mausbewegung (wohl X und Y), 5 Mausrad. Bei 3 bis 5 wird Bit 7 nie gesetzt.

Beispiel: A drücken, 50 ms warten, A loslassen = `00 00 32 04  80 00 00 04`

## Reihenfolge im Original

Erst alle geänderten Ebenen, dann der Makrospeicher. Zwischen den Teilen 50 ms, beim Funk 100 ms je Block.

## Am Gerät gelesen (Kabel, nur Lesebefehle)

- `84` (Konfiguration) antwortet normal: Entprellung 1, Schlafzeit 4, also die Standardwerte.
- `83` (alle 4 Ebenen) und `85` lehnt die Firmware ab: Die Antwort beginnt mit `09 0a 06 00 02`. Was dahinter
  steht, sind Reste aus dem Speicher und keine Belegung.
- **Belegung und Makros lassen sich über Kabel also nicht auslesen und nicht direkt sichern.** Über Funk
  (`41`, `43`) ist es nicht probiert.
- Ersatz: Die Belegung ab Werk steht vollständig in `KB.ini` (97 Einträge Standard, 33 FN1, FN2 und Tap leer).
  Das gespeicherte Profil des Originals entspricht genau diesem Stand und enthält keine Makros.

## Noch offen

- Nimmt die Tastatur `03` und `05` so an, wie oben beschrieben? Das zeigt erst ein Schreibversuch.
- Der Client muss die Werksbelegung selbst kennen, damit er sie jederzeit wiederherstellen kann.
