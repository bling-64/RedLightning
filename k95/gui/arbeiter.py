"""USB ist langsam: Arbeit laeuft in einem Hintergrund-Thread, Ergebnisse kommen als Signal."""
import threading

from PySide6.QtCore import QObject, Signal, Slot

from ..tastatur import TastaturFehler


class Arbeiter(QObject):
    fortschritt = Signal(float)
    zustand = Signal(bool)              # True, solange gearbeitet wird
    fehler = Signal(str, bool)          # Meldung, Verbindung verloren?
    _ende = Signal(object, object)      # (Fortsetzung, Ergebnis), aus dem Thread

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.beschaeftigt = False
        self._ende.connect(self._abschliessen)

    def starten(self, arbeit, fertig=None):
        """Fuehrt arbeit() im Hintergrund aus, danach fertig(ergebnis) im Fenster.

        Es laeuft immer nur eine Aktion. Rueckgabe: wurde sie angenommen?
        """
        if self.beschaeftigt:
            return False
        self.beschaeftigt = True
        self.zustand.emit(True)
        threading.Thread(target=self._lauf, args=(arbeit, fertig), daemon=True).start()
        return True

    def _lauf(self, arbeit, fertig):
        try:
            self._ende.emit(fertig, arbeit())
        except Exception as e:          # alles muss im Fenster ankommen, sonst bleibt es gesperrt
            self._ende.emit(None, e)

    @Slot(object, object)
    def _abschliessen(self, fertig, ergebnis):
        self.beschaeftigt = False
        if isinstance(ergebnis, OSError):               # Kabel gezogen o. ae.
            self.fehler.emit(str(ergebnis), True)
        elif isinstance(ergebnis, TastaturFehler):
            self.fehler.emit(str(ergebnis), False)
        elif isinstance(ergebnis, Exception):
            self.fehler.emit(f"Unerwarteter Fehler: {ergebnis}", False)
        elif fertig is not None:
            fertig(ergebnis)
        self.zustand.emit(self.beschaeftigt)
