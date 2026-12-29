"""Start:  python3 -m k95              Oberflaeche
        python3 -m k95 --demo       Oberflaeche ohne echte Tastatur (wie ueber Kabel)
        python3 -m k95 --demo-funk  dasselbe wie ueber den Funk-Empfaenger
        python3 -m k95 --help       Befehle fuer das Terminal"""
import argparse
import sys
import tempfile

from . import tastatur as protokoll
from .tastatur import Tastatur, TastaturFehler
from .tasten import EFFEKTE

PYSIDE_FEHLT = ("Für die Oberfläche fehlt PySide6.\n"
                "Linux:   sh install.sh\n"
                "Windows: python -m pip install -r requirements.txt")


def terminal(args):
    tastatur = Tastatur.verbinden()
    try:
        if args.befehl == "status":
            licht = tastatur.licht()
            name = [n for n, e in EFFEKTE.items() if e[0] == licht["modus"]][0]
            print("Verbindung: ", tastatur.kanal.name)
            print("Effekt:     ", name)
            print("Helligkeit: ", licht["helligkeit"] + 1, "von 5")
            print("Schlafzeit: ", protokoll.schlaf_text(licht["schlaf"]))
            print("Entprellung:", licht["entprellung"])
        elif args.befehl == "uhr":
            tastatur.uhr_stellen()
            print("Uhr gestellt.")
        elif args.befehl == "effekt":
            tastatur.effekt(EFFEKTE[args.name][0], args.helligkeit - 1, args.tempo - 1, args.farbe - 1)
            print("Effekt gespeichert.")
    finally:
        tastatur.schliessen()


def oberflaeche(args):
    try:
        from . import gui           # erst hier: Terminalbefehle gehen ohne PySide6
    except ImportError as e:
        sys.exit(f"{PYSIDE_FEHLT}\n({e})")
    if args.demo or args.demo_funk:
        from .demo import verbinden_funk, verbinden_kabel
        with tempfile.TemporaryDirectory() as ordner:       # echte Sicherungen und Farben nicht anfassen
            protokoll.ordner = lambda: ordner
            gui.starten(verbinden_funk if args.demo_funk else verbinden_kabel)
    else:
        gui.starten()


def main():
    parser = argparse.ArgumentParser(prog="k95-client", description="Client für die RedThunder K95")
    parser.add_argument("--demo", action="store_true", help="Oberfläche mit nachgebauter Tastatur (Kabel)")
    parser.add_argument("--demo-funk", action="store_true", help="Oberfläche mit nachgebauter Tastatur (Funk)")
    befehle = parser.add_subparsers(dest="befehl")
    befehle.add_parser("status", help="Einstellungen anzeigen")
    befehle.add_parser("uhr", help="Uhr im Display stellen")
    effekt = befehle.add_parser("effekt", help="Lichteffekt setzen")
    effekt.add_argument("name", choices=EFFEKTE)
    effekt.add_argument("--helligkeit", type=int, choices=range(1, 6), default=5)
    effekt.add_argument("--tempo", type=int, choices=range(1, 6), default=3)
    effekt.add_argument("--farbe", type=int, choices=range(1, 9), default=8, help="7 = weiß, 8 = bunt")
    args = parser.parse_args()
    try:
        if args.befehl:
            terminal(args)
        else:
            oberflaeche(args)
    except (OSError, TastaturFehler) as e:
        sys.exit(f"Fehler: {e}")


if __name__ == "__main__":
    main()
