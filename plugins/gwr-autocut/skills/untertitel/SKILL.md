---
name: untertitel
description: "This skill should be used when subtitles or captions are needed: \"Untertitel\", \"Captions\", \"Untertitel einbrennen\", \"SRT für YouTube\", \"Wort-für-Wort-Untertitel wie bei Reels\", \"Text mitlaufen lassen\", or when the briefing asks for subtitles in the GWR-Videoschnitt workflow.\n"
metadata:
  version: "0.6.0"
---

# Untertitel

Untertitel entstehen aus dem Schnittplan + den Wort-Zeitstempeln. Die Zeiten werden automatisch auf die geschnittene Timeline umgerechnet – nach jeder Schnittänderung einfach neu erzeugen.

## 1. Text korrekt machen (wichtigster Schritt)
- Transkripte der verwendeten Clips auf falsch erkannte Namen, Marken, Fachbegriffe prüfen (Whisper schreibt z. B. „Cloud“ statt „Claude“).
- Kundenweite Schreibweisen (Produkte, Personen) ins Kundenprofil (`korrekturen.json` dort), projektspezifische in `<projekt>/korrekturen.json`: `{"Gutwilran": "Goodwillrun", "Schmidz": "Schmitz"}` (auch mehrere Wörter möglich). Schreibweisen von Personennamen im Zweifel beim Nutzer bestätigen.

## 2. Stil wählen
| Einsatz | Befehl |
|---|---|
| YouTube, Website, Barrierefreiheit (klassisch, 2 Zeilen) | `--stil klassisch --format srt vtt` |
| Reels/TikTok/Shorts (kurze Häppchen, groß, fett) | `--stil social --gross --hervorheben --format ass` |
| LinkedIn (oft stumm abgespielt) | `--stil klassisch --format ass` + einbrennen |

Steht `"kunde"` im Schnittplan, kommen Stil, Schrift (inkl. Schriftdateien beim Einbrennen), Farben und Schreibweisen (`<profil>/korrekturen.json`) automatisch aus dem Kundenprofil. Einzelwerte lassen sich überschreiben: `--schrift "…" --farbe FFFFFF --akzent FFD400 --position unten|mitte`. Hochformat: Position `unten` liegt automatisch über der UI-Zone der Apps.

## 3. Erzeugen
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/untertitel.py schnittplan/v004.json --stil social --gross --hervorheben --format srt ass
```
Ergebnis in `export/`: `.srt` (Premiere: Datei > Importieren, dann auf eine Untertitelspur ziehen), `.ass` (gestylt, zum Einbrennen).

## 4. Einbrennen (für Abnahme oder Social-Export)
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/untertitel.py schnittplan/v004.json --stil social --gross --hervorheben --brennen export/final.mp4
```
Dann Standbilder an 2–3 Stellen ziehen und prüfen: lesbar, nicht über Gesichtern/Grafiken, keine Überlänge.

## Regeln
- Max. ~42 Zeichen pro Zeile (klassisch), 1–3 Wörter (social). Mindestens 0,7 s Standzeit.
- Untertitel geben wieder, was gesagt wird – Füllwörter weglassen ist ok (sind meist eh rausgeschnitten), Inhalt nicht verändern.
- Mehrsprachig: Übersetzung als eigene SRT; Zeiten aus der Originalfassung übernehmen.
