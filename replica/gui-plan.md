# GUI-Plan

Ziel: ein ruhiges, sauberes Fenster. Man stellt etwas ein, sieht es und speichert es.
Datei: `k95/app.py`. Nur Tkinter/ttk, keine neuen Pakete, eigene Gestaltung (nichts vom Original).

## Was heute stört
1. Beleuchtung: rechts ist die halbe Seite leer, die Liste klebt am Rand, die Regler sehen aus wie graue Kästen.
2. Der Wert eines Reglers steht im Griff und ist schlecht zu erkennen.
3. Beim Wechsel des Effekts bleiben Helligkeit, Tempo und Farbe vom vorigen Effekt stehen.
4. "Farbe 1" bis "Farbe 6" sagt nichts aus. Die echten Farben sind nicht bekannt, also nicht raten.
5. Reiter wirken wie Kästen, viele Rahmen in Rahmen.
6. Meldungen unten sind leicht zu übersehen, Fehler unterscheiden sich kaum.
7. Tastenfarben: Alles startet weiß, obwohl die Tastatur über Funk ihre Farben nicht verrät. Das muss dort stehen.

## Vorgaben
- Eine Abstandsskala (4, 8, 12, 16, 24), eine Akzentfarbe, höchstens drei Schriftgrößen.
- Kopfzeile: Name links, Verbindung rechts mit Punkt UND Text (nicht nur Farbe).
- Beleuchtung: Liste links mit Innenabstand, rechts der Name des gewählten Effekts als Überschrift,
  darunter Regler mit Wert daneben ("4 von 5"). Regler, die ein Effekt nicht hat, sind deaktiviert.
- Pro Bereich genau ein farbiger Hauptknopf ("Auf Tastatur speichern").
- Tastenfarben: Tastaturbild bleibt, Taste unter der Maus wird hervorgehoben, Hinweis zu Punkt 7.
- Statuszeile unten mit klarem Unterschied zwischen Info, Erfolg und Fehler (Text, nicht nur Farbe).
- Mit Tab und Pfeiltasten bedienbar, Fokus sichtbar. Textkontrast mindestens 4,5:1.
- Fenster hat eine Mindestgröße, passt auf 1024 x 700, bricht beim Vergrößern nicht auseinander.
- Unter Linux gibt es andere Schriften: keine festen Windows-Schriftnamen, nichts abgeschnitten.

## Bleibt unverändert
Protokoll (`tastatur.py`), USB-Dateien, Hintergrund-Thread, Schließschutz während der Übertragung,
Bezeichner, die die Tests benutzen. Code bleibt einfach und deutsch benannt.
