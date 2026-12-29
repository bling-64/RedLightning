"""Farben, Schriften, Symbole: alles, was das Aussehen festlegt."""
from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap

GRUND = QColor("#161718")       # Fenster
FLAECHE = QColor("#1d1e20")     # Seitenleiste, Leisten
ERHOEHT = QColor("#26282a")     # Knoepfe, Felder
SCHWEBE = QColor("#303234")     # Maus darueber
LINIE = QColor(255, 255, 255, 20)
TEXT = QColor("#ececea")
TEXT2 = QColor("#a9aaa8")
TEXT3 = QColor("#8a8b89")       # nur auf GRUND und FLAECHE
BLASS = QColor("#5c5e60")       # deaktiviert
AKZENT = QColor("#e6c594")
AKZENT_HELL = QColor("#f0d4a8")
DUNKEL = QColor("#1e170c")      # Schrift auf Akzent
FEHLER = QColor("#f09a8a")

HOEHE = 36          # Knoepfe, Regler, Felder
ECKE = 8
KURZ = 120          # Rueckmeldung in ms
LANG = 200          # Seitenwechsel und Leisten in ms

SCHRIFTEN_TEXT = ["Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", "Cantarell"]
SCHRIFTEN_TITEL = ["Segoe UI Variable Display"] + SCHRIFTEN_TEXT
# Rolle -> (Groesse in Pixeln, Strichstaerke)
ROLLEN = {"titel": (24, QFont.Weight.DemiBold), "bereich": (15, QFont.Weight.DemiBold),
          "text": (14, QFont.Weight.Normal), "hinweis": (12, QFont.Weight.Normal)}


def familie(wunsch):
    """Erste installierte Schrift aus der Wunschliste, sonst die Systemschrift."""
    vorhanden = set(QFontDatabase.families())
    for name in wunsch:
        if name in vorhanden:
            return name
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()


def schrift(rolle="text", groesse=None):
    pixel, staerke = ROLLEN[rolle]
    name = familie(SCHRIFTEN_TITEL if rolle == "titel" else SCHRIFTEN_TEXT)
    # Windows fuehrt "halbfett" als eigene Familie, sonst kaeme Fett heraus
    if staerke == QFont.Weight.DemiBold and name + " Semibold" in QFontDatabase.families():
        name += " Semibold"
    f = QFont(name)
    f.setPixelSize(groesse or pixel)
    f.setWeight(staerke)
    if hasattr(QFont, "Tag"):               # gleich breite Ziffern, erst ab Qt 6.7
        f.setFeature(QFont.Tag("tnum"), 1)
    return f


def mischen(a, b, anteil):
    """Farbe zwischen a (0) und b (1)."""
    return QColor(*(round(x + (y - x) * anteil) for x, y in zip(a.getRgb(), b.getRgb())))


def animation(eltern, dauer, bei_wert):
    """Eine Animation mit der gemeinsamen Kurve; bei_wert(zahl) wird bei jedem Schritt gerufen."""
    a = QVariantAnimation(eltern)
    a.setDuration(dauer)
    a.setEasingCurve(QEasingCurve.Type.OutCubic)
    a.valueChanged.connect(bei_wert)
    return a


def gleiten(a, von, bis):
    a.stop()
    a.setStartValue(float(von))
    a.setEndValue(float(bis))
    a.start()


def flaeche(maler, rechteck, farbe, ecke=ECKE, linie=None, staerke=1.0):
    """Gerundetes Rechteck, wahlweise mit feiner Linie."""
    if linie is None:
        maler.setPen(Qt.PenStyle.NoPen)
    else:
        maler.setPen(QPen(linie, staerke))
        halb = staerke / 2
        rechteck = QRectF(rechteck).adjusted(halb, halb, -halb, -halb)
    maler.setBrush(farbe if farbe is not None else Qt.BrushStyle.NoBrush)
    maler.drawRoundedRect(QRectF(rechteck), ecke, ecke)


def fokusring(maler, rechteck, ecke=ECKE, farbe=AKZENT):
    flaeche(maler, rechteck, None, ecke, farbe, 2)


# ---------------------------------------------------------------- Symbole
# Alle auf einem Raster von 18 x 18, Strich 1,5.

def _licht(p):
    p.addEllipse(QPointF(9, 9), 3.2, 3.2)
    for x1, y1, x2, y2 in ((9, 1.5, 9, 3.5), (9, 14.5, 9, 16.5), (1.5, 9, 3.5, 9), (14.5, 9, 16.5, 9),
                           (3.7, 3.7, 5.1, 5.1), (12.9, 12.9, 14.3, 14.3),
                           (3.7, 14.3, 5.1, 12.9), (12.9, 5.1, 14.3, 3.7)):
        p.moveTo(x1, y1)
        p.lineTo(x2, y2)


def _tasten(p):
    p.addRoundedRect(QRectF(1.5, 4, 15, 10), 2, 2)
    for x in (4.5, 7.5, 10.5, 13.5):
        p.moveTo(x, 7.2)
        p.lineTo(x + 0.1, 7.2)
    p.moveTo(5.5, 11)
    p.lineTo(12.5, 11)


def _display(p):
    p.addRoundedRect(QRectF(1.5, 3, 15, 10), 2, 2)
    p.moveTo(6, 16)
    p.lineTo(12, 16)


def _geraet(p):
    for y, x in ((4, 11.5), (9, 6), (14, 10)):
        p.moveTo(2, y)
        p.lineTo(x - 2, y)
        p.addEllipse(QPointF(x, y), 2, 2)
        p.moveTo(x + 2, y)
        p.lineTo(16, y)


def _zurueck(p):
    p.moveTo(3.5, 7)
    p.lineTo(11, 7)
    p.cubicTo(16.5, 7, 16.5, 14.5, 11, 14.5)
    p.lineTo(7, 14.5)
    p.moveTo(6.5, 3.8)
    p.lineTo(3.3, 7)
    p.lineTo(6.5, 10.2)


def _schliessen(p):
    p.moveTo(5, 5)
    p.lineTo(13, 13)
    p.moveTo(13, 5)
    p.lineTo(5, 13)


def _haken(p):
    p.moveTo(3.5, 9.5)
    p.lineTo(7.5, 13.5)
    p.lineTo(14.5, 5)


def _achtung(p):
    p.addEllipse(QPointF(9, 9), 7.2, 7.2)
    p.moveTo(9, 5.5)
    p.lineTo(9, 9.8)
    p.moveTo(9, 12.5)
    p.lineTo(9, 12.6)


def _oeffnen(p):
    p.moveTo(2, 14)
    p.lineTo(2, 4)
    p.lineTo(7, 4)
    p.lineTo(9, 6)
    p.lineTo(16, 6)
    p.lineTo(16, 14)
    p.closeSubpath()


def _schneiden(p):
    p.moveTo(5, 1.5)
    p.lineTo(5, 13)
    p.lineTo(16.5, 13)
    p.moveTo(1.5, 5)
    p.lineTo(13, 5)
    p.lineTo(13, 16.5)


SYMBOLE = {"licht": _licht, "tasten": _tasten, "display": _display, "geraet": _geraet, "zurueck": _zurueck,
           "schliessen": _schliessen, "haken": _haken, "achtung": _achtung, "oeffnen": _oeffnen,
           "schneiden": _schneiden}


def symbol(maler, name, x, y, farbe):
    """Zeichnet ein Symbol mit der linken oberen Ecke bei (x, y)."""
    pfad = QPainterPath()
    SYMBOLE[name](pfad)
    stift = QPen(farbe, 1.5)
    stift.setCapStyle(Qt.PenCapStyle.RoundCap)
    stift.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    maler.save()
    maler.translate(x, y)
    maler.strokePath(pfad, stift)
    maler.restore()


def fenstersymbol():
    bild = QPixmap(64, 64)
    bild.fill(Qt.GlobalColor.transparent)
    maler = QPainter(bild)
    maler.setRenderHint(QPainter.RenderHint.Antialiasing)
    flaeche(maler, QRectF(2, 12, 60, 40), QColor("#0e0f10"), 8, QColor(255, 255, 255, 60), 2)
    for reihe in range(3):
        for spalte in range(5):
            farbe = AKZENT if (reihe, spalte) in ((0, 0), (1, 4), (2, 2)) else QColor("#6a6c70")
            flaeche(maler, QRectF(8 + spalte * 10, 18 + reihe * 10, 8, 8), farbe, 2)
    maler.end()
    return QIcon(bild)


def einrichten(app):
    """Dunkle Grundfarben und Schrift fuer alles, was Qt selbst zeichnet."""
    app.setStyle("Fusion")
    if hasattr(app.styleHints(), "setColorScheme"):     # dunkle Titelleiste ab Qt 6.8
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setFont(schrift())
    app.setWindowIcon(fenstersymbol())
    app.setDesktopFileName("k95-client")
    farben = QPalette()
    for rolle, farbe in (("Window", GRUND), ("WindowText", TEXT), ("Base", ERHOEHT), ("Text", TEXT),
                         ("Button", ERHOEHT), ("ButtonText", TEXT), ("Highlight", AKZENT),
                         ("HighlightedText", DUNKEL), ("ToolTipBase", ERHOEHT), ("ToolTipText", TEXT),
                         ("PlaceholderText", TEXT2)):
        farben.setColor(getattr(QPalette.ColorRole, rolle), farbe)
    app.setPalette(farben)
    app.setStyleSheet(
        f"QLineEdit {{ background: {ERHOEHT.name()}; color: {TEXT.name()}; border: 1px solid #38393b;"
        f" border-radius: {ECKE}px; padding: 0 10px; selection-background-color: {AKZENT.name()};"
        f" selection-color: {DUNKEL.name()}; }}"
        f"QLineEdit:focus {{ border: 1px solid {AKZENT.name()}; }}"
        f"QToolTip {{ background: {ERHOEHT.name()}; color: {TEXT.name()}; border: 1px solid #38393b;"
        " padding: 4px 8px; }")
