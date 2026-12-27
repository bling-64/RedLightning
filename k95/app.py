"""Oberflaeche des K95-Clients (Tkinter)."""
import json
import os
import queue
import threading
import tkinter as tk
from tkinter import colorchooser, filedialog, font, messagebox, ttk

from .tastatur import BILD_BREITE, BILD_HOEHE, MAX_BILDER, Kabel, Tastatur, TastaturFehler, ordner, rgb565
from .tasten import EFFEKTE, MODUS_EIGENE, STANDARD, TASTEN, WEISS, ZONEN

try:
    from PIL import Image, ImageOps, ImageSequence, ImageTk
except ImportError:
    Image = None        # dann fehlt nur der Reiter "Display"

HINTERGRUND = "#1d2125"
FLAECHE = "#282d33"
RAND = "#59636e"
TEXT = "#e8eaed"
LEISE = "#aab2bb"
AKZENT = "#4cb5a5"
AKZENT_HELL = "#63c7b8"
DUNKEL = "#0c1a18"      # Schrift auf Akzent und Meldungsfarben
FEHLER = "#ff9d8a"
BLASS = "#78818b"       # deaktiviert
EINHEIT = 42            # Pixel pro Tastenbreite
PAUSE = 120             # Standardpause der Display-Bilder in ms
RANDABSTAND = 4         # Platz um die Tasten fuer den Fokusrahmen

FARBNAMEN = [f"Farbplatz {i}" for i in range(1, 7)] + ["Weiß", "Bunt"]     # Platz 0-7
# Art der Meldung -> (Wort davor, Schriftfarbe, Hintergrund)
MELDUNGSARTEN = {"info": ("Info", LEISE, FLAECHE), "erfolg": ("Erledigt", DUNKEL, AKZENT),
                 "fehler": ("Fehler", DUNKEL, FEHLER)}
# Auf dem Tastaturbild kuerzer beschriftet (der Nummernblock steht ohnehin fuer sich)
AUFSCHRIFT = {"N Ent": "Enter", "Shift R": "Shift", "Strg R": "Strg"}


def hex_farbe(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def schriftfarbe(rgb):
    hell = rgb[0] * 0.3 + rgb[1] * 0.59 + rgb[2] * 0.11
    return "#000000" if hell > 128 else "#ffffff"


def aufschrift(name):
    if name in AUFSCHRIFT:
        return AUFSCHRIFT[name]
    return name[1:] if len(name) == 2 and name[0] == "N" else name


def modus_index(modus):
    """Zeile eines Modus in der Effektliste."""
    return [e[0] for e in EFFEKTE.values()].index(modus)


def bilder_laden(pfad):
    """Oeffnet ein Bild/GIF. Rueckgabe: (Liste von 240x135-Bildern, Pause in ms, gekuerzt?)"""
    with Image.open(pfad) as datei:
        pause = datei.info.get("duration") or 120
        gekuerzt = getattr(datei, "n_frames", 1) > MAX_BILDER
        bilder = []
        for einzelbild in ImageSequence.Iterator(datei):
            if len(bilder) == MAX_BILDER:
                break
            rgba = einzelbild.convert("RGBA")
            flaeche = Image.new("RGBA", rgba.size, "black")
            flaeche.alpha_composite(rgba)
            bilder.append(ImageOps.pad(flaeche.convert("RGB"), (BILD_BREITE, BILD_HOEHE)))
    return bilder, int(pause), gekuerzt


class App:
    def __init__(self, fenster, verbinden=Tastatur.verbinden):
        self.fenster = fenster
        self.verbinden = verbinden
        self.tastatur = None
        self.beschaeftigt = False
        self.ergebnisse = queue.Queue()
        self.pinsel = (255, 180, 90)
        self.farben = self._farben_laden()
        self.bilder = []
        self.film = []              # Einzelbilder der Vorschau
        self.film_timer = None
        self.werte = {}             # Modus -> gespeicherte Werte aus der Tastatur
        self.angezeigt = None       # Modus, dessen Werte gerade in den Reglern stehen
        self.knoepfe = []           # Knoepfe, die eine Verbindung brauchen

        fenster.title("K95-Client")
        fenster.configure(bg=HINTERGRUND)
        self._schriften()
        self._stil()
        self._kopfzeile()
        self._statuszeile()     # vor den Reitern, damit sie beim Verkleinern sichtbar bleibt
        reiter = ttk.Notebook(fenster)
        reiter.pack(fill="both", expand=True, padx=16)
        reiter.enable_traversal()       # Strg+Tab wechselt den Reiter
        self._reiter_licht(reiter)
        self._reiter_tasten(reiter)
        self._reiter_display(reiter)
        self._reiter_geraet(reiter)

        fenster.protocol("WM_DELETE_WINDOW", self.beenden)
        fenster.update_idletasks()
        fenster.minsize(fenster.winfo_reqwidth(), fenster.winfo_reqheight())
        self._knoepfe_schalten()
        self._ergebnisse_abholen()
        self.neu_verbinden()

    # ------------------------------------------------------------- Aufbau

    def _schriften(self):
        """Drei Groessen auf Basis der Systemschrift: gross, normal, klein (Tasten)."""
        normal = font.nametofont("TkDefaultFont")
        self.schrift_titel = normal.copy()
        self.schrift_titel.configure(size=14, weight="bold")
        self.schrift_fett = normal.copy()
        self.schrift_fett.configure(weight="bold")
        self.schrift_taste = normal.copy()
        self.schrift_taste.configure(size=8)

    def _stil(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure(".", background=HINTERGRUND, foreground=TEXT, fieldbackground=FLAECHE,
                    bordercolor=RAND, lightcolor=FLAECHE, darkcolor=FLAECHE, troughcolor=FLAECHE)
        s.configure("Leise.TLabel", foreground=LEISE)
        s.configure("Titel.TLabel", font=self.schrift_titel)
        s.configure("Abschnitt.TLabel", font=self.schrift_fett)

        s.configure("TButton", background=FLAECHE, padding=(12, 4), focuscolor=TEXT)
        s.map("TButton", background=[("active", "#353c44")], foreground=[("disabled", BLASS)],
              bordercolor=[("focus", AKZENT)], lightcolor=[("focus", AKZENT)])
        s.configure("Klein.TButton", width=0)
        s.configure("Haupt.TButton", background=AKZENT, foreground=DUNKEL, focuscolor=DUNKEL,
                    lightcolor=AKZENT, darkcolor=AKZENT)
        s.map("Haupt.TButton", background=[("disabled", FLAECHE), ("active", AKZENT_HELL)],
              bordercolor=[("focus", TEXT)],
              lightcolor=[("disabled", FLAECHE), ("focus", TEXT)],
              darkcolor=[("disabled", FLAECHE), ("focus", TEXT)])

        # Reiter ohne Kaesten: nur der gewaehlte bekommt eine Flaeche
        s.configure("TNotebook", borderwidth=0, bordercolor=HINTERGRUND, lightcolor=HINTERGRUND,
                    darkcolor=HINTERGRUND, tabmargins=0)
        s.configure("TNotebook.Tab", background=HINTERGRUND, foreground=LEISE, padding=(16, 8),
                    bordercolor=HINTERGRUND, lightcolor=HINTERGRUND, focuscolor=AKZENT)
        s.map("TNotebook.Tab", background=[("selected", FLAECHE)], foreground=[("selected", AKZENT)],
              lightcolor=[("selected", FLAECHE)], padding=[("selected", (16, 8))],
              expand=[("selected", (0, 0, 0, 0))])

        s.configure("TCombobox", arrowcolor=TEXT, background=FLAECHE, padding=4)
        s.map("TCombobox", fieldbackground=[("readonly", FLAECHE)],
              foreground=[("disabled", BLASS), ("readonly", TEXT)], arrowcolor=[("disabled", BLASS)],
              selectbackground=[("readonly", FLAECHE)],
              selectforeground=[("disabled", BLASS), ("readonly", TEXT)],
              bordercolor=[("focus", AKZENT)], lightcolor=[("focus", AKZENT)])
        s.configure("TSpinbox", arrowcolor=TEXT, background=FLAECHE, padding=4)
        s.map("TSpinbox", bordercolor=[("focus", AKZENT)], lightcolor=[("focus", AKZENT)])
        s.configure("Horizontal.TScale", background=AKZENT, troughcolor=FLAECHE, gripcount=0, sliderlength=24)
        s.map("Horizontal.TScale", background=[("disabled", RAND), ("active", AKZENT_HELL)],
              bordercolor=[("focus", TEXT)])
        s.configure("Horizontal.TProgressbar", background=AKZENT)

        for option, farbe in (("background", FLAECHE), ("foreground", TEXT),
                              ("selectBackground", AKZENT), ("selectForeground", DUNKEL)):
            self.fenster.option_add("*TCombobox*Listbox." + option, farbe)

    def _kopfzeile(self):
        kopf = ttk.Frame(self.fenster)
        kopf.pack(fill="x", padx=16, pady=12)
        ttk.Label(kopf, text="K95-Client", style="Titel.TLabel").pack(side="left")
        self.knopf_verbinden = ttk.Button(kopf, text="Neu verbinden", command=self.neu_verbinden)
        self.knopf_verbinden.pack(side="right")
        self.status = ttk.Label(kopf, text="Nicht verbunden")
        self.status.pack(side="right", padx=(8, 16))
        self.punkt = tk.Canvas(kopf, width=12, height=12, bg=HINTERGRUND, highlightthickness=0)
        self.punkt.pack(side="right")
        self.kreis = self.punkt.create_oval(2, 2, 10, 10, width=2, outline=LEISE)

    def _verbindung_zeigen(self, text, verbunden):
        """Gefuellter Punkt = verbunden, leerer Ring = nicht verbunden."""
        self.status["text"] = text
        self.punkt.itemconfigure(self.kreis, outline=AKZENT if verbunden else LEISE,
                                 fill=AKZENT if verbunden else HINTERGRUND)

    def _statuszeile(self):
        zeile = ttk.Frame(self.fenster)
        zeile.pack(side="bottom", fill="x", padx=16, pady=12)
        self.meldungsart = tk.Label(zeile, width=9, font=self.schrift_fett, pady=2)
        self.meldungsart.pack(side="left", anchor="n")
        # width=1: lange Meldungen brechen um, statt das Fenster zu verbreitern
        self.meldung = ttk.Label(zeile, width=1)
        self.meldung.pack(side="left", fill="x", expand=True, padx=(8, 0))
        self.meldung.bind("<Configure>", lambda e: self.meldung.configure(wraplength=e.width))

    def _seite(self, reiter, titel):
        seite = ttk.Frame(reiter, padding=(0, 16, 0, 0))
        reiter.add(seite, text=titel)
        return seite

    def _knopf(self, eltern, text, befehl, haupt=False):
        k = ttk.Button(eltern, text=text, command=befehl, style="Haupt.TButton" if haupt else "TButton")
        self.knoepfe.append(k)
        return k

    def _reset_knopf(self, eltern, befehl):
        """Setzt nur das Feld im Fenster zurueck, gespeichert wird extra."""
        return ttk.Button(eltern, text="Zurücksetzen", style="Klein.TButton", command=befehl)

    def _regler(self, eltern, zeile, text, wert):
        """Beschriftung, Schieberegler mit den Stufen 1 bis 5, der Wert daneben und Zuruecksetzen."""
        variable = tk.IntVar(value=wert)
        ttk.Label(eltern, text=text).grid(row=zeile, column=0, sticky="w", pady=8, padx=(0, 16))
        regler = ttk.Scale(eltern, from_=1, to=5, length=360, variable=variable,
                           command=lambda w: variable.set(round(float(w))))     # rastet auf Stufen ein
        regler.grid(row=zeile, column=1, sticky="w")
        anzeige = ttk.Label(eltern, width=8)
        anzeige.grid(row=zeile, column=2, sticky="w", padx=(12, 0))
        variable.trace_add("write", lambda *_: self._wert_zeigen(variable, regler, anzeige))
        reset = self._reset_knopf(eltern, lambda: variable.set(wert))
        reset.grid(row=zeile, column=3, sticky="w")
        return variable, regler, anzeige, reset

    def _wert_zeigen(self, variable, regler, anzeige):
        anzeige["text"] = "–" if regler.instate(["disabled"]) else f"{variable.get()} von 5"

    def _reiter_licht(self, reiter):
        seite = self._seite(reiter, "Beleuchtung")
        rahmen = tk.Frame(seite, bg=FLAECHE, padx=8, pady=8, highlightthickness=2,
                          highlightbackground=FLAECHE, highlightcolor=AKZENT)
        rahmen.pack(side="left", anchor="n")
        self.liste = tk.Listbox(rahmen, height=len(EFFEKTE), width=22, exportselection=False,
                                bg=FLAECHE, fg=TEXT, selectbackground=AKZENT, selectforeground=DUNKEL,
                                selectborderwidth=1, activestyle="none", highlightthickness=0, bd=0)
        for name in EFFEKTE:
            self.liste.insert("end", name)
        self.liste.pack()
        self.liste.bind("<<ListboxSelect>>", lambda e: self._regler_anpassen())
        self.liste.bind("<FocusIn>", lambda e: rahmen.configure(highlightbackground=AKZENT))
        self.liste.bind("<FocusOut>", lambda e: rahmen.configure(highlightbackground=FLAECHE))

        rechts = ttk.Frame(seite, padding=(24, 8, 0, 0))
        rechts.pack(side="left", fill="both", expand=True)
        self.ueberschrift = ttk.Label(rechts, style="Titel.TLabel")
        self.ueberschrift.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 16))
        self.helligkeit, self.regler_hell, self.anzeige_hell, self.reset_hell = self._regler(
            rechts, 1, "Helligkeit", STANDARD["helligkeit"] + 1)
        self.tempo, self.regler_tempo, self.anzeige_tempo, self.reset_tempo = self._regler(
            rechts, 2, "Tempo", STANDARD["tempo"] + 1)
        ttk.Label(rechts, text="Farbe").grid(row=3, column=0, sticky="w", pady=8)
        self.farbwahl = ttk.Combobox(rechts, values=FARBNAMEN, state="readonly", width=16)
        self.farbwahl.current(STANDARD["farbe"])
        self.farbwahl.grid(row=3, column=1, sticky="w")
        self.reset_farbe = self._reset_knopf(rechts, lambda: self.farbwahl.current(STANDARD["farbe"]))
        self.reset_farbe.grid(row=3, column=3, sticky="w")
        ttk.Label(rechts, text="Welcher Farbton in Farbplatz 1 bis 6 liegt, verrät die Tastatur nicht.",
                  style="Leise.TLabel").grid(row=4, column=1, columnspan=2, sticky="w")
        self._knopf(rechts, "Auf Tastatur speichern", self.effekt_speichern, True).grid(
            row=5, column=1, sticky="w", pady=(24, 8))
        self.effekt_hinweis = ttk.Label(rechts, style="Leise.TLabel")
        self.effekt_hinweis.grid(row=6, column=1, columnspan=2, sticky="w")
        self._effekt_waehlen(0)

    def _reiter_tasten(self, reiter):
        seite = self._seite(reiter, "Tastenfarben")
        leiste = ttk.Frame(seite)
        leiste.pack(fill="x", pady=(0, 12))
        self.pinsel_knopf = tk.Button(leiste, text="Farbe wählen", command=self.pinsel_waehlen,
                                      relief="flat", bd=0, padx=12, pady=4, highlightthickness=2,
                                      highlightbackground=HINTERGRUND, highlightcolor=TEXT)
        self.pinsel_knopf.pack(side="left", padx=(0, 24))
        self._pinsel_zeigen()
        ttk.Label(leiste, text="Füllen:").pack(side="left", padx=(0, 8))
        bereiche = dict(ZONEN, Alle=[t[1] for t in TASTEN])
        for name, leds in bereiche.items():
            ttk.Button(leiste, text=name, style="Klein.TButton",
                       command=lambda l=leds: self.fuellen(l)).pack(side="left", padx=(0, 4))
        self._reset_knopf(leiste, self.farben_zuruecksetzen).pack(side="right")
        self._tastaturbild(seite)

        unten = ttk.Frame(seite)
        unten.pack(fill="x", pady=(12, 0))
        self._knopf(unten, "Auf Tastatur speichern", self.farben_speichern, True).pack(side="left")
        ttk.Label(unten, text="Klicken oder ziehen. Ohne Maus: Pfeiltasten und Leertaste.",
                  style="Leise.TLabel").pack(side="left", padx=12)
        ttk.Label(seite, style="Leise.TLabel",
                  text="Die Tastatur verrät ihre Tastenfarben nicht. Zu sehen sind die zuletzt von diesem PC "
                       "gespeicherten, sonst Weiß.\nGespeichert wird mit der Helligkeit von „Eigene Farben“ "
                       "(Reiter Beleuchtung).").pack(anchor="w", pady=(8, 0))

    def _tastaturbild(self, seite):
        breite = int(19.5 * EINHEIT) + 2 * RANDABSTAND
        hoehe = int(6.25 * EINHEIT) + 2 * RANDABSTAND
        self.bild = tk.Canvas(seite, width=breite, height=hoehe, bg=HINTERGRUND, takefocus=1,
                              highlightthickness=2, highlightbackground=HINTERGRUND, highlightcolor=RAND)
        self.bild.pack(anchor="w")
        self.felder = {}
        self.unter_maus = None
        self.cursor = TASTEN[0][1]      # Taste, die mit den Pfeiltasten gewaehlt ist
        for name, led, x, y, b, h in TASTEN:
            x1, y1 = x * EINHEIT + RANDABSTAND + 2, y * EINHEIT + RANDABSTAND + 2
            x2, y2 = x1 + b * EINHEIT - 4, y1 + h * EINHEIT - 4
            feld = self.bild.create_rectangle(x1, y1, x2, y2, outline=RAND)
            schrift = self.bild.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=aufschrift(name),
                                            font=self.schrift_taste)
            self.felder[led] = (feld, schrift, x1, y1, x2, y2)
            self._taste_zeigen(led)
        self.bild.bind("<Button-1>", self._klick)
        self.bild.bind("<B1-Motion>", self._ziehen)
        self.bild.bind("<Motion>", self._maus)
        self.bild.bind("<Leave>", self._maus_weg)
        self.bild.bind("<FocusIn>", lambda e: self._hervorheben())
        self.bild.bind("<FocusOut>", lambda e: self._hervorheben())
        for taste, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
            self.bild.bind(f"<{taste}>", lambda e, dx=dx, dy=dy: self._cursor_bewegen(dx, dy))
        for taste in ("<space>", "<Return>"):
            self.bild.bind(taste, lambda e: self.fuellen([self.cursor]))

    def _reiter_display(self, reiter):
        seite = self._seite(reiter, "Display")
        if Image is None:
            self._pillow_hinweis(seite)
            return
        self.vorschau = tk.Label(seite, bg="#000000", bd=0, highlightthickness=1, highlightbackground=RAND)
        self._vorschau_zeigen([Image.new("RGB", (BILD_BREITE, BILD_HOEHE))])
        self.vorschau.pack(anchor="w")
        self.bild_info = ttk.Label(seite, text=f"Noch kein Bild gewählt. Größe: {BILD_BREITE} × {BILD_HOEHE} Pixel.",
                                   style="Leise.TLabel")
        self.bild_info.pack(anchor="w", pady=8)
        zeile = ttk.Frame(seite)
        zeile.pack(anchor="w")
        ttk.Button(zeile, text="Bild oder GIF öffnen …", command=self.bild_oeffnen).pack(side="left")
        ttk.Label(zeile, text="Pause je Bild (ms)").pack(side="left", padx=(16, 8))
        self.pause = tk.StringVar(value=str(PAUSE))
        ttk.Spinbox(zeile, from_=40, to=5000, increment=10, width=6, textvariable=self.pause).pack(side="left")
        self._reset_knopf(zeile, lambda: self.pause.set(str(PAUSE))).pack(side="left", padx=(8, 0))
        self._knopf(zeile, "Auf Display laden", self.bild_senden, True).pack(side="left", padx=16)
        self.balken = ttk.Progressbar(seite, length=BILD_BREITE * 2, maximum=1)
        self.balken.pack(anchor="w", pady=12)
        ttk.Label(seite, text="Geht nur über das USB-Kabel und dauert etwa 9 Sekunden pro Bild.",
                  style="Leise.TLabel").pack(anchor="w")

    def _pillow_hinweis(self, seite):
        ttk.Label(seite, text="Für Bilder fehlt das Paket Pillow", style="Titel.TLabel").pack(anchor="w")
        ttk.Label(seite, text="Paket installieren und das Programm neu starten:").pack(anchor="w", pady=(8, 16))
        tabelle = ttk.Frame(seite)
        tabelle.pack(anchor="w")
        befehle = (("Debian/Ubuntu", "sudo apt install python3-pil python3-pil.imagetk"),
                   ("Arch", "sudo pacman -S python-pillow"),
                   ("Windows", "python -m pip install -r requirements.txt"))
        for zeile, (system, befehl) in enumerate(befehle):
            ttk.Label(tabelle, text=system, style="Leise.TLabel").grid(row=zeile, column=0, sticky="w",
                                                                       padx=(0, 16), pady=4)
            ttk.Label(tabelle, text=befehl).grid(row=zeile, column=1, sticky="w")

    def _reiter_geraet(self, reiter):
        seite = self._seite(reiter, "Gerät")

        zeile = self._abschnitt(seite, "Uhr im Display", abstand=0)
        self._knopf(zeile, "Auf PC-Zeit stellen", self.uhr_stellen).pack(side="left")

        zeile = self._abschnitt(seite, "Entprellung")
        ttk.Label(zeile, text="Stufe (1–30)").pack(side="left", padx=(0, 8))
        self.entprellung = tk.StringVar(value=str(STANDARD["entprellung"]))
        ttk.Spinbox(zeile, from_=1, to=30, width=5, textvariable=self.entprellung).pack(side="left", padx=(0, 8))
        self._reset_knopf(zeile, lambda: self.entprellung.set(str(STANDARD["entprellung"]))).pack(
            side="left", padx=(0, 12))
        self._knopf(zeile, "Auf Tastatur speichern", self.entprellung_speichern, True).pack(side="left")
        ttk.Label(seite, text="Höher hilft, wenn Tasten doppelt auslösen. Niedriger reagiert schneller.",
                  style="Leise.TLabel").pack(anchor="w", pady=(8, 0))

        zeile = self._abschnitt(seite, "Sicherung der Einstellungen")
        self._knopf(zeile, "In Datei sichern …", self.sichern).pack(side="left", padx=(0, 8))
        self._knopf(zeile, "Aus Datei wiederherstellen …", self.wiederherstellen).pack(side="left")
        ttk.Label(seite, text="Enthält Effekte, Helligkeit und Entprellung, aber keine Tastenfarben.\n"
                              f"Der Originalzustand liegt nach der ersten Änderung hier:\n{ordner()}",
                  style="Leise.TLabel").pack(anchor="w", pady=(8, 0))

        zeile = self._abschnitt(seite, "Alles zurücksetzen")
        self._knopf(zeile, "Alles zurücksetzen …", self.alles_zuruecksetzen).pack(side="left")
        ttk.Label(seite, text="Setzt Effekte, Entprellung und Tastenfarben auf Standard. "
                              "Uhr und Display-Bild bleiben.",
                  style="Leise.TLabel").pack(anchor="w", pady=(8, 0))

    def _abschnitt(self, seite, titel, abstand=24):
        """Ueberschrift plus Zeile fuer die Bedienelemente darunter."""
        ttk.Label(seite, text=titel, style="Abschnitt.TLabel").pack(anchor="w", pady=(abstand, 8))
        zeile = ttk.Frame(seite)
        zeile.pack(anchor="w")
        return zeile

    # ------------------------------------- Arbeit im Hintergrund (USB ist langsam)

    def ausfuehren(self, arbeit, fertig=None, text="Übertrage …"):
        """Startet arbeit() in einem Thread; fertig(ergebnis) laeuft danach im Fenster."""
        if self.beschaeftigt:
            return
        self.beschaeftigt = True
        self._knoepfe_schalten()
        self.melden(text)

        def thread():
            try:
                self.ergebnisse.put(("ok", arbeit(), fertig))
            except (OSError, TastaturFehler) as e:
                self.ergebnisse.put(("fehler", e, None))
            except Exception as e:
                self.ergebnisse.put(("fehler", f"Unerwarteter Fehler: {e}", None))

        threading.Thread(target=thread, daemon=True).start()

    def _ergebnisse_abholen(self):
        self.fenster.after(50, self._ergebnisse_abholen)
        while not self.ergebnisse.empty():
            art, wert, fertig = self.ergebnisse.get()
            if art == "fortschritt":
                self.balken["value"] = wert
                continue
            self.beschaeftigt = False
            if art == "fehler":
                if isinstance(wert, OSError):       # Kabel gezogen o. ae.
                    self._trennen()
                self.melden(str(wert), "fehler")
            elif fertig is not None:
                fertig(wert)
            self._knoepfe_schalten()

    def _knoepfe_schalten(self):
        bereit = self.tastatur is not None and not self.beschaeftigt
        for k in self.knoepfe:
            k["state"] = "normal" if bereit else "disabled"
        self.knopf_verbinden["state"] = "disabled" if self.beschaeftigt else "normal"

    def melden(self, text, art="info"):
        """art: "info", "erfolg" oder "fehler" """
        wort, schrift, grund = MELDUNGSARTEN[art]
        self.meldungsart.configure(text=wort, fg=schrift, bg=grund)
        self.meldung.configure(text=text, foreground=FEHLER if art == "fehler" else TEXT)

    def beenden(self):
        """Nicht mitten in einer Uebertragung schliessen."""
        if self.beschaeftigt:
            self.melden("Bitte warten, bis die Übertragung fertig ist.", "fehler")
            return
        self._trennen()
        self.fenster.destroy()

    def _trennen(self):
        if self.tastatur is not None:
            self.tastatur.schliessen()
        self.tastatur = None
        self._verbindung_zeigen("Nicht verbunden", False)

    def neu_verbinden(self):
        if self.beschaeftigt:
            return
        self._trennen()

        def arbeit():
            tastatur = self.verbinden()
            try:
                return tastatur, tastatur.licht(), tastatur.alle_effekte()
            except (OSError, TastaturFehler):
                tastatur.schliessen()
                raise

        self.ausfuehren(arbeit, self._verbunden, "Suche Tastatur …")

    def _verbunden(self, ergebnis):
        self.tastatur, licht, self.werte = ergebnis
        self._verbindung_zeigen("Verbunden: " + self.tastatur.kanal.name, True)
        self.entprellung.set(str(licht["entprellung"]))
        self.angezeigt = None       # Werte neu in die Regler laden
        self._effekt_waehlen(modus_index(licht["modus"]))
        self.melden("Bereit.")

    # ------------------------------------------------------------- Licht

    def _effekt_waehlen(self, index):
        self.liste.selection_clear(0, "end")
        self.liste.selection_set(index)
        self.liste.activate(index)      # hier machen die Pfeiltasten weiter
        self.liste.see(index)
        self._regler_anpassen()

    def _gewaehlter_effekt(self):
        return EFFEKTE[self.liste.get(self.liste.curselection()[0])]

    def _regler_anpassen(self):
        """Zeigt Name, gespeicherte Werte und verfuegbare Regler des gewaehlten Effekts."""
        if not self.liste.curselection():
            return
        modus, hat_tempo, hat_farbe = self._gewaehlter_effekt()
        self.ueberschrift["text"] = self.liste.get(self.liste.curselection()[0])
        if modus != self.angezeigt and modus in self.werte:
            werte = self.werte[modus]
            self.helligkeit.set(werte["helligkeit"] + 1)
            self.tempo.set(werte["tempo"] + 1)
            self.farbwahl.current(werte["farbe"])
            self.angezeigt = modus
        hat_helligkeit = modus != 0
        for variable, regler, anzeige, reset, aktiv in (
                (self.helligkeit, self.regler_hell, self.anzeige_hell, self.reset_hell, hat_helligkeit),
                (self.tempo, self.regler_tempo, self.anzeige_tempo, self.reset_tempo, hat_tempo)):
            regler.state(["!disabled" if aktiv else "disabled"])
            reset["state"] = "normal" if aktiv else "disabled"
            self._wert_zeigen(variable, regler, anzeige)
        self.farbwahl["state"] = "readonly" if hat_farbe else "disabled"
        self.reset_farbe["state"] = "normal" if hat_farbe else "disabled"
        fehlt = [wort for wort, hat in (("Helligkeit", hat_helligkeit), ("Tempo", hat_tempo), ("Farbe", hat_farbe))
                 if not hat]
        self.effekt_hinweis["text"] = f"Nicht einstellbar bei diesem Effekt: {', '.join(fehlt)}." if fehlt else ""

    def effekt_speichern(self):
        modus = self._gewaehlter_effekt()[0]
        werte = {"helligkeit": self.helligkeit.get() - 1, "tempo": self.tempo.get() - 1,
                 "farbe": self.farbwahl.current()}

        def fertig(_):
            if modus != 0:
                self.werte[modus] = werte
            self.melden("Effekt gespeichert.", "erfolg")

        self.ausfuehren(lambda: self.tastatur.effekt(modus, **werte), fertig)

    # ------------------------------------------------------- Tastenfarben

    def _farben_laden(self):
        farben = {t[1]: WEISS for t in TASTEN}
        try:
            with open(os.path.join(ordner(), "farben.json"), encoding="utf-8") as datei:
                for led, rgb in json.load(datei).items():
                    if int(led) in farben and len(rgb) == 3:
                        farben[int(led)] = tuple(max(0, min(255, int(w))) for w in rgb)
        except (OSError, ValueError, TypeError, AttributeError):
            pass        # noch keine oder kaputte Datei: alles weiss
        return farben

    def _taste_zeigen(self, led):
        feld, schrift = self.felder[led][:2]
        self.bild.itemconfigure(feld, fill=hex_farbe(self.farben[led]))
        self.bild.itemconfigure(schrift, fill=schriftfarbe(self.farben[led]))

    def _taste_unter(self, ereignis):
        for led, (_, _, x1, y1, x2, y2) in self.felder.items():
            if x1 <= ereignis.x <= x2 and y1 <= ereignis.y <= y2:
                return led
        return None

    def _hervorheben(self):
        """Rahmt die Taste unter der Maus ein, sonst die mit den Pfeiltasten gewaehlte."""
        ziel = self.unter_maus
        if ziel is None and self.fenster.focus_get() is self.bild:
            ziel = self.cursor
        for led, felder in self.felder.items():
            self.bild.itemconfigure(felder[0], outline=AKZENT if led == ziel else RAND,
                                    width=3 if led == ziel else 1)

    def _maus(self, ereignis):
        led = self._taste_unter(ereignis)
        if led != self.unter_maus:
            self.unter_maus = led
            self._hervorheben()

    def _maus_weg(self, ereignis):
        self.unter_maus = None
        self._hervorheben()

    def _klick(self, ereignis):
        self.bild.focus_set()
        led = self._taste_unter(ereignis)
        if led is not None:
            self.cursor = led
        self._malen(ereignis)

    def _ziehen(self, ereignis):
        self._maus(ereignis)
        self._malen(ereignis)

    def _mitte(self, led):
        _, _, x1, y1, x2, y2 = self.felder[led]
        return (x1 + x2) / 2, (y1 + y2) / 2

    def _cursor_bewegen(self, dx, dy):
        """Springt zur naechsten Taste in Pfeilrichtung."""
        x, y = self._mitte(self.cursor)
        ziele = []
        for led in self.felder:
            mx, my = self._mitte(led)
            vor = (mx - x) * dx + (my - y) * dy
            if vor > 1:
                quer = abs((mx - x) * dy) + abs((my - y) * dx)
                ziele.append((vor + 3 * quer, led))
        if ziele:
            self.cursor = min(ziele)[1]
            self.unter_maus = None
            self._hervorheben()

    def _pinsel_zeigen(self):
        farbe, schrift = hex_farbe(self.pinsel), schriftfarbe(self.pinsel)
        self.pinsel_knopf.configure(bg=farbe, fg=schrift, activebackground=farbe, activeforeground=schrift)

    def pinsel_waehlen(self):
        rgb = colorchooser.askcolor(hex_farbe(self.pinsel), title="Farbe wählen")[0]
        if rgb is not None:
            self.pinsel = tuple(int(w) for w in rgb)
            self._pinsel_zeigen()

    def _malen(self, ereignis):
        led = self._taste_unter(ereignis)
        if led is not None:
            self.fuellen([led])

    def fuellen(self, leds):
        for led in leds:
            self.farben[led] = self.pinsel
            self._taste_zeigen(led)

    def farben_zuruecksetzen(self):
        for led in self.farben:
            self.farben[led] = WEISS
            self._taste_zeigen(led)

    def _farben_merken(self, farben):
        try:
            with open(os.path.join(ordner(), "farben.json"), "w", encoding="utf-8") as datei:
                json.dump(farben, datei)
        except OSError as e:
            raise TastaturFehler(f"Farben sind auf der Tastatur, aber nicht auf dem PC gemerkt: {e}")

    def farben_speichern(self):
        farben = dict(self.farben)
        # Steht "Eigene Farben" in den Reglern, gilt der Regler, sonst der gespeicherte Wert.
        if self._gewaehlter_effekt()[0] == MODUS_EIGENE or MODUS_EIGENE not in self.werte:
            helligkeit = self.helligkeit.get() - 1
        else:
            helligkeit = self.werte[MODUS_EIGENE]["helligkeit"]

        def arbeit():
            self.tastatur.eigene_farben(farben, helligkeit)
            self._farben_merken(farben)

        def fertig(_):
            self.werte[MODUS_EIGENE] = {"helligkeit": helligkeit, "tempo": 0, "farbe": 0}
            self.angezeigt = None
            self._effekt_waehlen(modus_index(MODUS_EIGENE))
            self.melden("Tastenfarben gespeichert.", "erfolg")

        self.ausfuehren(arbeit, fertig)

    # ------------------------------------------------------------ Display

    def _vorschau_zeigen(self, bilder):
        if self.film_timer is not None:
            self.fenster.after_cancel(self.film_timer)      # altes GIF anhalten
            self.film_timer = None
        self.film = [ImageTk.PhotoImage(b.resize((BILD_BREITE * 2, BILD_HOEHE * 2))) for b in bilder]
        self._film_weiter(0)

    def _film_weiter(self, nummer):
        """Zeigt ein Einzelbild und plant das naechste mit der eingestellten Pause."""
        self.vorschau["image"] = self.film[nummer]
        if len(self.film) > 1:
            try:
                pause = max(40, min(5000, int(self.pause.get())))
            except ValueError:
                pause = PAUSE       # Feld ist gerade leer oder ungueltig
            self.film_timer = self.fenster.after(pause, self._film_weiter, (nummer + 1) % len(self.film))

    def bild_oeffnen(self):
        pfad = filedialog.askopenfilename(filetypes=[("Bilder", "*.png *.jpg *.jpeg *.gif *.bmp *.webp")])
        if not pfad:
            return
        try:
            self.bilder, pause, gekuerzt = bilder_laden(pfad)
        except (OSError, ValueError) as e:
            self.melden(f"Bild kann nicht geöffnet werden: {e}", "fehler")
            return
        self.pause.set(str(max(40, min(5000, pause))))
        self._vorschau_zeigen(self.bilder)
        text = f"{os.path.basename(pfad)}: {len(self.bilder)} Bild(er), etwa {len(self.bilder) * 9} Sekunden"
        if gekuerzt:
            text += f" (auf {MAX_BILDER} Bilder gekürzt)"
        self.bild_info["text"] = text

    def bild_senden(self):
        if not self.bilder:
            self.melden("Bitte zuerst ein Bild öffnen.", "fehler")
            return
        if not isinstance(self.tastatur.kanal, Kabel):
            self.melden("Bilder gehen nur per Kabel: einstecken, Schalter auf USB, neu verbinden.", "fehler")
            return
        pause = self._zahl(self.pause, 40, 5000)
        if pause is None:
            return
        self.balken["value"] = 0

        def arbeit():
            daten = [rgb565(b.tobytes()) for b in self.bilder]
            self.tastatur.bilder_senden(daten, pause, lambda a: self.ergebnisse.put(("fortschritt", a, None)))

        self.ausfuehren(arbeit, lambda _: self.melden("Bild ist auf dem Display.", "erfolg"),
                        "Lade Bild hoch, Kabel nicht ziehen …")

    # -------------------------------------------------------------- Geraet

    def _zahl(self, variable, von, bis):
        try:
            wert = int(variable.get())
        except ValueError:
            wert = von - 1
        if von <= wert <= bis:
            return wert
        self.melden(f"Bitte eine Zahl von {von} bis {bis} eingeben.", "fehler")
        return None

    def uhr_stellen(self):
        self.ausfuehren(lambda: self.tastatur.uhr_stellen(), lambda _: self.melden("Uhr gestellt.", "erfolg"))

    def entprellung_speichern(self):
        wert = self._zahl(self.entprellung, 1, 30)
        if wert is not None:
            self.ausfuehren(lambda: self.tastatur.entprellung(wert),
                            lambda _: self.melden("Entprellung gespeichert.", "erfolg"))

    def alles_zuruecksetzen(self):
        if not messagebox.askyesno("Alles zurücksetzen", "Effekte, Entprellung und Tastenfarben auf Standard "
                                   "setzen?\n\nEffekte und Entprellung werden vorher gesichert, "
                                   "eigene Tastenfarben gehen verloren.", icon="warning", default="no"):
            return

        def arbeit():
            self.tastatur.alles_zuruecksetzen()
            self._farben_merken({t[1]: WEISS for t in TASTEN})
            return self.tastatur, self.tastatur.licht(), self.tastatur.alle_effekte()

        def fertig(ergebnis):
            self.farben_zuruecksetzen()
            self._verbunden(ergebnis)
            self.melden("Alles auf Standard zurückgesetzt.", "erfolg")

        self.ausfuehren(arbeit, fertig)

    def sichern(self):
        pfad = filedialog.asksaveasfilename(defaultextension=".json", initialfile="k95-sicherung.json")
        if pfad:
            self.ausfuehren(lambda: self.tastatur.sichern(pfad),
                            lambda _: self.melden(f"Gesichert: {pfad}", "erfolg"))

    def wiederherstellen(self):
        pfad = filedialog.askopenfilename(filetypes=[("K95-Sicherung", "*.json")], initialdir=ordner())
        if pfad and messagebox.askyesno("Wiederherstellen", "Aktuelle Einstellungen durch die Sicherung ersetzen?"):
            self.ausfuehren(lambda: self.tastatur.wiederherstellen(pfad), lambda _: self.neu_verbinden())


def starten(verbinden=Tastatur.verbinden):
    fenster = tk.Tk(className="k95-client")
    App(fenster, verbinden)
    fenster.mainloop()
