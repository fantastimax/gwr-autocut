---
name: farb-looks
description: "This skill should be used for colour work: \"Farbkorrektur\", \"Color Grading\", \"Look anwenden\", \"warmer Look\", \"Clips farblich angleichen\", \"das Material ist zu dunkel/blass\", \"LUT\", \"wie der Look im Referenzvideo\", or when footage from different cameras must match in the GWR-Videoschnitt workflow.\n"
metadata:
  version: "0.8.1"
---

# Farbe & Looks

Looks sind LUTs (`.cube`). Mitgeliefert: `gwr_warm`, `gwr_kuehl`, `filmisch`, `knackig`, `gedeckt`, `schwarzweiss`. Eigene Projekt-Looks liegen in `00 Material/00 Claude-Files/looks/`.

## 1. Material vermessen
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/farbe.py messen "<projekt>"
```
Zeigt pro Clip Helligkeit, Kontrast, Sättigung, Farbstich, ausgefressene Lichter/abgesoffene Schatten. „flau“ deutet auf Log-Material (S-Log, C-Log, V-Log) hin → braucht zuerst die passende Kamera-LUT (vom Nutzer erfragen), dann den Look.

## 2. Look auswählen
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/farbe.py vergleich "00 Material/A003.mp4" --zeit 4.0 -o "00 Material/00 Claude-Files/analyse/look_vergleich.jpg"
```
Bild ansehen, 1–2 Favoriten begründen, den Nutzer wählen lassen. Hat der Kunde einen Look im Kundenprofil, hat der Vorrang (`--kunde <kürzel>` zeigt Kunden-Looks im Vergleich mit an).

Eigener Look (z. B. nach Referenz-Analyse) – für Kunden direkt ins Profil (`--ziel <profil>/looks`) und dort als `look` eintragen:
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/farbe.py lut kunde_x --ziel "<projekt>/looks" --waerme 0.05 --kontrast 1.1 --saettigung 0.9 --schatten-blau 0.04 --lichter-orange 0.03
```

## 3. Angleichen
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/farbe.py messen "<projekt>" --referenz A003
```
Gibt pro Clip einen `farbe`-Vorschlag (Helligkeit/Kontrast/Sättigung) aus und speichert ihn in `00 Material/00 Claude-Files/analyse/farbangleichung.json`.

## 4. In den Schnittplan
- Mit `"kunde"` im Plan gilt automatisch der Kunden-Look.
- Für alle: `"sequenz": {"breite": 1920, "hoehe": 1080, "fps": 25, "look": "gwr_warm"}`
- Pro Segment: `"look": "filmisch"` oder `"look": "aus"`, Angleichung: `"farbe": {"helligkeit": 0.05, "kontrast": 1.1, "saettigung": 1.05}`
Die Vorschau wendet das an. In Premiere (Finalisierung) dieselbe LUT in Lumetri > Kreativ > Look laden und die Angleichung in Lumetri > Grundkorrektur nachziehen – per MCP oder manuell. Die `.cube`-Dateien liegen im Plugin-Ordner `looks/`.

## Premiere und After Effects
Farbe wird nur in Premiere gemacht (Lumetri-Farbe, am besten auf einer Einstellungsebene über der ganzen Sequenz). Dynamic-Link-Szenen aus After Effects laufen darunter mit durch – in AE deshalb **keinen** Look/LUT auf Komps legen. Auf deutschen Premiere-Versionen heißt der Effekt „Lumetri-Farbe“; LUT-Dateien lassen sich per Skript nicht immer laden → Werte (Temperatur, Kontrast, Sättigung …) numerisch setzen und die `.cube` dem Nutzer zum manuellen Laden nennen.

## Grenzen
Gesichter/Hauttöne immer im Blick behalten; Looks dezent dosieren. Starke Fehlbelichtung oder Mischlicht sind Fälle für die manuelle Korrektur in Premiere – offen ansprechen.
