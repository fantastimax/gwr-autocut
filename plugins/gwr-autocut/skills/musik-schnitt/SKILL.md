---
name: musik-schnitt
description: "This skill should be used when music drives or accompanies the edit: \"schneide auf den Beat\", \"Musik drunterlegen\", \"Musik unter der Sprache leiser\", \"Ducking\", \"Schnitte im Takt\", \"Montage auf Musik\", or when a cut plan contains a music track in the GWR-Videoschnitt workflow.\n"
metadata:
  version: "0.8.2"
---

# Musik-Schnitt

## 1. Musik analysieren
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/musik.py beats "00 Material/05 Musik/track.mp3"
```
Liefert `00 Material/05 Musik/track.beats.json`: Tempo (BPM), alle Beats, Taktanfänge (jeder 4. Beat) und Energie-Abschnitte (leise/mittel/laut). Beats in einem Bereich auflisten:
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/musik.py raster "00 Material/05 Musik/track.beats.json" --von 10 --bis 20 --nur-takte
```

## 2. Auf den Takt schneiden
- **Montagen (B-Roll, Imagefilm ohne Sprache):** Hauptspur-Segmentlängen so wählen, dass jede Schnittstelle (Summe der Längen) auf einem Beat liegt; wichtige Wechsel auf Taktanfänge. Rechne die Längen aus den Beat-Zeiten aus, statt zu schätzen.
- Tempo der Montage an die Energie anpassen: in lauten Abschnitten kürzere Einstellungen (1–2 Beats), in leisen längere (4–8 Beats).
- Höhepunkt des Films (Logo, Kernbotschaft) auf den lautesten Abschnitt bzw. einen Taktanfang legen.
- **Mit Sprache:** Sprache hat Vorrang. Nur Bildwechsel in Sprechpausen/B-Roll-Strecken auf Beats legen.
- Musik-Start: auf einem Taktanfang beginnen (`in` = Taktzeit); Musikende auf Phrasenende oder mit `ausblenden` (2–3 s).

## 3. Ducking (Musik unter Sprache automatisch leiser)
Im Schnittplan beim Musik-Eintrag:
```json
{"id": "m01", "quelle": "00 Material/05 Musik/track.mp3", "in": 0, "start": 0, "pegel_db": -12,
 "ducking": {"unter_sprache_db": -24, "rampe": 0.4}, "einblenden": 1, "ausblenden": 3}
```
- `pegel_db` = Lautstärke in Sprechpausen, `unter_sprache_db` = unter Sprache. Sprechbereiche kommen aus den Wortzeiten.
- Vorschau setzt das hörbar um. In der Premiere-XML werden Pegel-Keyframes geschrieben – nach dem Import kurz prüfen; falls sie fehlen, in Premiere Essential Sound > Musik > „Ducking“ nutzen (Finalisierung).

## 4. Lizenz
Nur Musik aus `00 Material/05 Musik/` verwenden, deren Lizenz geklärt ist (z. B. Agentur-Abo). Herkunft in `00 Material/00 Claude-Files/briefing.md` notieren. KI-Musik siehe `ki-video`.
