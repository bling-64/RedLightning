"""Oberflaeche des K95-Clients (Qt)."""
import sys

from PySide6.QtWidgets import QApplication

from ..tastatur import Tastatur
from . import stil
from .fenster import Hauptfenster


def starten(verbinden=Tastatur.verbinden):
    windows = sys.platform == "win32"
    if windows:
        from . import taskleiste
        taskleiste.anmelden()
    app = QApplication.instance() or QApplication(["k95-client"])
    stil.einrichten(app)
    fenster = Hauptfenster(verbinden)
    if windows:
        taskleiste.fenster_beschreiben(int(fenster.winId()))
    fenster.show()
    app.exec()
