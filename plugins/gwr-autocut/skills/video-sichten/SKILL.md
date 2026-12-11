---
name: video-sichten
description: "This skill should be used when raw footage needs to be reviewed and logged: \"Material sichten\", \"schau dir das Rohmaterial an\", \"was ist im Footage\", \"transkribiere die Clips\", \"finde passende Szenen\", or as the step after the video briefing in footage or mixed mode.\n"
metadata:
  version: "0.8.2"
---

# Material sichten & loggen

Claude kann Video nicht abspielen. Gesichtet wird über aufbereitete Daten: Transkript mit Wort-Zeiten, Szenenwechsel, Pausen und Kontaktbögen (Standbilder mit Zeitmarke).

## 1. Analyse laufen lassen
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/analyse.py "<projekt>" --sprache de
```
- Liegt das Material außerhalb des Projekts (`material_ordner` in `00 Material/00 Claude-Files/briefing.json`): `--ordner "<material_ordner>"` angeben. Schnittpläne verweisen dann mit absoluten Pfaden darauf.
- Läuft im Hintergrund, wenn das Material lang ist (grob: Transkription auf CPU ≈ Echtzeit/2 bis Echtzeit). Vorher sagen, wie lange es ungefähr dauert.
- Bereits analysierte Clips werden übersprungen; neues Material einfach nachlegen und erneut starten.
- Mehrsprachig oder unklar: `--sprache auto`. Mehrere Sprecher (Podcast/Interview) und WhisperX vorhanden: `--sprecher` (braucht `HF_TOKEN`).
- Schnelltest/kleiner Rechner: `--modell small`.

## 2. Sichten
Lies zuerst `00 Material/00 Claude-Files/analyse/uebersicht.md`. Dann pro Clip:
- **Kontaktbögen** (`00 Material/00 Claude-Files/analyse/<clip>/kontakt_*.jpg`) ansehen – sie zeigen den Clip im Zeitraffer mit Zeitmarken.
- **Transkript** (`transkript.txt`) lesen, wenn gesprochen wird.
- Für Details einzelne Standbilder aus `frames/` öffnen oder gezielt nachziehen:
  `ffmpeg -ss <sek> -i <clip> -frames:v 1 -vf scale=960:-2 <ziel>.jpg`
- Viele Clips (> ~15): Kontaktbögen in Gruppen bearbeiten und Zwischenergebnisse sofort ins Logbuch schreiben.

## 3. Logbuch schreiben: `00 Material/00 Claude-Files/analyse/logbuch.md`
Pro Clip ein kurzer Eintrag, pro brauchbarem Abschnitt eine Zeile:

```
## A014  (02:31, 1920×1080, 25 fps, Ton)
Inhalt: Inhaber erklärt Sauerteig an der Arbeitsfläche.
| von–bis | Einstellung | Was passiert | Qualität | Verwendung |
| 00:12–00:31 | Halbnah | spricht in Kamera über Tradition, gute Energie | ✔ | A-Roll Kernaussage |
| 00:45–00:52 | Detail | Hände falten Teig | ✔ | B-Roll Handwerk |
| 01:10–01:18 | Halbnah | verwackelt, Fokus pumpt | ✘ | – |
```
- Einstellung: Totale / Halbtotale / Halbnah / Nah / Detail, dazu Bewegung (Schwenk, Fahrt, Handkamera, Drohne).
- Qualität: ✔ gut · ~ geht · ✘ unbrauchbar (Grund nennen: unscharf, verwackelt, überbelichtet, Störgeräusch).
- Bei Sprache: die stärksten Sätze mit Zeit notieren, Versprecher-Stellen markieren.
- Am Ende: **Zusammenfassung** – was ist stark, was fehlt für das Briefing (z. B. „kein Establishing Shot“, „keine Totale vom Laden“). Fehlende Szenen als Kandidaten für KI-Generierung oder Nachdreh vorschlagen.

## 4. Ton vorbereiten
Bei Interviews, Vlogs und Podcasts direkt danach `audio-feinschliff` ausführen (Profil nach Logbuch-Befund), damit der erste Schnitt schon sauber klingt.

## 5. Abgleich mit dem Briefing
Ordne die Szenenliste aus `00 Material/00 Claude-Files/briefing.md` (oder die Briefing-Ziele) passenden Logbuch-Abschnitten zu. Dann weiter mit `video-schnitt`. Fehlt etwas Wesentliches, kurz nachfragen: KI-Szene, Platzhalter oder weglassen?
