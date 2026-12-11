---
name: reframing
description: "This skill should be used when landscape footage must become vertical or square: \"Hochformat\", \"9:16\", \"für Reels/TikTok/Shorts umwandeln\", \"Reframing\", \"4:5 für Instagram\", \"1:1\", \"Person soll im Bild bleiben\", or when a 16:9 video needs a social cut-down in the GWR-Videoschnitt workflow.\n"
metadata:
  version: "0.8.2"
---

# Reframing (16:9 → 9:16 / 4:5 / 1:1)

Der Ausschnitt folgt automatisch Gesichtern (sonst der Bewegung) – mit ruhiger „Kameramann“-Führung und harten Sprüngen bei Szenenwechseln. Die neuen Clips haben dieselben Zeiten wie das Original, Transkript und Schnittzeiten gelten weiter.

## Ablauf
1. Welche Clips? Nur die, die im Hochformat-Schnitt vorkommen (aus dem Schnittplan). Totalen mit mehreren Personen oder Text im Bild eignen sich schlecht – im Logbuch prüfen.
2. Pro Clip:
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/reframe.py "00 Material/A003.mp4" --format 9:16 --kontrolle
   ```
   Ergebnis: `00 Material/08 Aufbereitet/A003_9x16.mp4` (1080×1920) + Kontrollbild `…kontrolle.jpg`.
3. **Kontrollbild immer ansehen**: Ist die Person in allen 6 Bildern im gelben Rahmen? Wenn nicht:
   - zu hektisch / zu träge → `--ruhig 1.0` bzw. `--ruhig 0.25`
   - falsche Person/Objekt verfolgt oder Erkennung unsicher → fester Ausschnitt `--position links|mitte|rechts`
   - Meldung „Gesichtserkennung nicht verfügbar“ → `python3 -m pip install "opencv-python<5"` (Setup)
4. Neuen Schnittplan fürs Hochformat anlegen (z. B. `00 Material/00 Claude-Files/schnittplan/reel_v001.json`) mit `"sequenz": {"breite": 1080, "hoehe": 1920, "fps": …}` und Quellen `00 Material/08 Aufbereitet/…_9x16.mp4`.
5. Grafiken und Untertitel im Hochformat neu erzeugen (andere Größen/Safe Zones), dann Vorschau.

## Hinweise
- Wenn Audio-Feinschliff gemacht wurde: das bereinigte `00 Material/08 Aufbereitet/<clip>.mov` als Quelle fürs Reframing nehmen.
- Bildschirmaufnahmen, Grafiken, Text im Bild: lieber Split-Layout (oben Bild, unten Person) als Gesichtsverfolgung – als eigene Überlagerung mit `feld` (oben) bauen, Person auf der Hauptspur mit `feld` (unten) + `ausschnitt` – landet so direkt in Premiere.
- Hochauflösendes Material (4K) liefert beim Ausschnitt deutlich bessere Qualität als 1080p.
