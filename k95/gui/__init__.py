"""Oberflaeche des K95-Clients (Qt)."""
from PySide6.QtWidgets import QApplication

from ..tastatur import Tastatur
from . import stil
from .fenster import Hauptfenster


def starten(verbinden=Tastatur.verbinden):
    app = QApplication.instance() or QApplication(["k95-client"])
    stil.einrichten(app)
    fenster = Hauptfenster(verbinden)
    fenster.show()
    app.exec()
