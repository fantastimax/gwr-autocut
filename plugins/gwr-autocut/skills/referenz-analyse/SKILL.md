---
name: referenz-analyse
description: "This skill should be used when the user shares an example video to imitate: \"so soll es aussehen\", \"hier ist ein Referenzvideo\", \"schneide im Stil von\", \"analysiere dieses Video\", \"wie ist das geschnitten?\", or pastes a YouTube/Instagram/Vimeo link as reference in the GWR-Videoschnitt workflow.\n"
metadata:
  version: "0.8.2"
---

# Referenz-Analyse

Macht aus „so ungefähr wie das hier“ messbare Vorgaben für Schnitt, Look, Grafik und Ton.

## 1. Analysieren
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/referenz.py "<projekt>" "<url oder datei>" --name referenz01
```
- Links werden mit yt-dlp geladen (Setup: `pip install yt-dlp`). Referenzvideos dienen nur der Analyse und werden nicht in den Film geschnitten.
- Ergebnis: `00 Material/00 Claude-Files/analyse/referenz__referenz01/referenz_bericht.md`, Kontaktbögen, `palette.png`.

## 2. Visuell auswerten
Kontaktbögen und Bericht lesen und ergänzen, was Zahlen nicht zeigen:
- Grafik: Schriftcharakter, Farben, Bauchbinden, Untertitelstil (Größe, Position, Hervorhebung)
- Übergänge: harte Schnitte, Blenden, Zooms, Whip-Pans, Glitches
- Kamera & Bild: Handkamera/Gimbal, Einstellungsgrößen, Hochformat-Komposition
- Dramaturgie: Hook in den ersten Sekunden, Aufbau, Call-to-Action, Endcard
- Für Details einzelne Frames nachziehen (`ffmpeg -ss <s> -i <video> -frames:v 1 …`).

## 3. In Vorgaben übersetzen
Abschnitt „Referenz“ in `00 Material/00 Claude-Files/briefing.md` schreiben, konkret und umsetzbar:
- Schnitt: Ø Einstellungslänge X s (Bereich), Tempo-Verlauf, Schnitte/Minute → gilt für `video-schnitt`
- Look: nächstliegender Look bzw. eigener Look mit Parametern → `farb-looks`
- Grafik/Untertitel: Vorlage + Stilwerte (Akzentfarbe aus der Palette) → `motion-graphics`, `untertitel`
- Ton: Musikstil, Lautheit, SFX-Dichte → `musik-schnitt`, `sounddesign`
Nicht 1:1 kopieren: Stil übernehmen, Inhalte (Grafiken, Texte, Musik) eigenständig gestalten.

## 4. Abgleich nach dem ersten Schnitt
Eigenen Schnitt mit `referenz.py` auf die Vorschau messen und Kennzahlen vergleichen (Ø Einstellungslänge, Tempo, Lautheit). Große Abweichungen dem Nutzer nennen.
