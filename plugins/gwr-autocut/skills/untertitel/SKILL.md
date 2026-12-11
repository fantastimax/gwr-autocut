---
name: untertitel
description: "This skill should be used when subtitles or captions are needed: \"Untertitel\", \"Captions\", \"Untertitel einbrennen\", \"SRT für YouTube\", \"Wort-für-Wort-Untertitel wie bei Reels\", \"Text mitlaufen lassen\", or when the briefing asks for subtitles in the GWR-Videoschnitt workflow.\n"
metadata:
  version: "0.8.1"
---

# Untertitel

**Untertitel werden in Premiere angelegt** – auf einer Untertitelspur der Sequenz, nicht als eingebranntes Video. Der Text entsteht aus dem Schnittplan + den Wort-Zeitstempeln. Die Zeiten werden automatisch auf die geschnittene Timeline umgerechnet – nach jeder Schnittänderung einfach neu erzeugen.

## 1. Text korrekt machen (wichtigster Schritt)
- Transkripte der verwendeten Clips auf falsch erkannte Namen, Marken, Fachbegriffe prüfen (Whisper schreibt z. B. „Cloud“ statt „Claude“).
- Kundenweite Schreibweisen (Produkte, Personen) ins Kundenprofil (`<profil>/korrekturen.json`), projektspezifische in `00 Material/00 Claude-Files/korrekturen.json`: `{"Gutwilran": "Goodwillrun", "Schmidz": "Schmitz"}` (auch mehrere Wörter möglich). Schreibweisen von Personennamen im Zweifel beim Nutzer bestätigen.

## 2. Stil wählen
| Einsatz | Befehl |
|---|---|
| YouTube, Website, Barrierefreiheit (klassisch, 2 Zeilen) | `--stil klassisch --format srt vtt` |
| Reels/TikTok/Shorts (kurze Häppchen, groß, fett) | `--stil social --gross --hervorheben --format ass` |
| LinkedIn (oft stumm abgespielt) | `--stil klassisch --format ass` + einbrennen |

Steht `"kunde"` im Schnittplan, kommen Stil, Schrift (inkl. Schriftdateien beim Einbrennen), Farben und Schreibweisen (`<profil>/korrekturen.json`) automatisch aus dem Kundenprofil. Einzelwerte lassen sich überschreiben: `--schrift "…" --farbe FFFFFF --akzent FFD400 --position unten|mitte`. Hochformat: Position `unten` liegt automatisch über der UI-Zone der Apps.

## 3. Erzeugen
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/untertitel.py "00 Material/00 Claude-Files/schnittplan/v004.json" --stil social --gross --hervorheben --format srt ass
```
Ergebnis in `00 Material/00 Claude-Files/untertitel/`: `.srt` (für Premiere), `.ass` (nur für eingebrannte Abnahme-Vorschauen).
Gibt es keinen Schnittplan (Schnitt nur in Premiere gemacht): Transkript der Sequenz mit `transcribe_audio` bzw. Premiere-Transkript, dann `plan_captions` (Standard `netflix_adult`, Hochformat `social_9x16`, `cut_times` aus den Schnittpunkten) → SRT.

## 4. In Premiere anlegen (Standard)
1. `check_captions` auf die SRT (Lesegeschwindigkeit, Zeilenlänge, Überschneidungen, Schnitte) – Befunde korrigieren.
2. **Klassisch** (YouTube, Website, Barrierefreiheit, Abgabe als Sidecar): `create_caption_track` mit der SRT auf die aktive Sequenz. Stil (Schrift, Größe, Position aus dem Kundenprofil) in Premiere im Untertitel-Stil festlegen. Abgabe als `.srt` oder in den Export eingebrannt – laut Briefing.
3. **Social-Stil** (groß, Wort für Wort, eingebrannt): `add_caption_graphics` mit einer **in After Effects gebauten MOGRT** (Premiere-MOGRTs lassen sich nicht befüllen) auf eine eigene, leere Videospur über allen Bildern. Vorlage einmalig pro Kunde in AE bauen (Skill `effekt-szenen`), als `.mogrt` im Kundenprofil unter `vorlagen/` ablegen.
4. Kontrolle: `export_frame` an 2–3 Stellen – lesbar, nicht über Gesichtern/Grafiken, Safe Zones.

## 5. Einbrennen per ffmpeg (nur Abnahme-Vorschau)
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/untertitel.py "00 Material/00 Claude-Files/schnittplan/v004.json" --stil social --gross --hervorheben --brennen "02 Export/<name>.mp4"
```
Dann Standbilder an 2–3 Stellen ziehen und prüfen: lesbar, nicht über Gesichtern/Grafiken, keine Überlänge.

## Regeln
- Max. ~42 Zeichen pro Zeile (klassisch), 1–3 Wörter (social). Mindestens 0,7 s Standzeit.
- Untertitel geben wieder, was gesagt wird – Füllwörter weglassen ist ok (sind meist eh rausgeschnitten), Inhalt nicht verändern.
- Mehrsprachig: Übersetzung als eigene SRT; Zeiten aus der Originalfassung übernehmen.
