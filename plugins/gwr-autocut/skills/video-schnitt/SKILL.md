---
name: video-schnitt
description: "This skill should be used to create a cut: \"mach den ersten Schnitt\", \"Grobschnitt\", \"schneide die Versprecher raus\", \"finde die lustigsten Szenen\", \"bau das Video nach Storyboard\", \"Highlights aus dem Podcast\", or after footage was logged / AI clips were generated in the GWR-Videoschnitt workflow. Produces a versioned cut plan, a timecoded preview MP4 and a Premiere XML sequence.\n"
metadata:
  version: "0.8.0"
---

# Schnitt erstellen

**Alle Schnitte passieren in Premiere** – der Schnittplan beschreibt sie, die XML bzw. das MCP setzt sie in der Premiere-Sequenz um; Änderungen an einer bestehenden Sequenz macht das Premiere-MCP direkt. Effektbasierte Szenen werden **nicht** im Schnitt gebaut, sondern als `ae`-Einträge markiert und später in After Effects umgesetzt und per Dynamic Link geholt (Skill `effekt-szenen`, Arbeitsteilung: `${CLAUDE_PLUGIN_ROOT}/references/premiere-after-effects.md`).

Der Schnitt entsteht als **Schnittplan** (JSON), nicht durch Klicken in Premiere. Format: `${CLAUDE_PLUGIN_ROOT}/references/schnittplan-format.md` – vor dem ersten Plan lesen. Handwerk: `${CLAUDE_PLUGIN_ROOT}/references/schnittregeln.md` – immer anwenden. Kunden-CI: Profil des Kunden (`kundenprofil.py zeigen <kürzel>`) – im Plan oben `"kunde": "<kürzel>"` setzen.

## Gelernte Regeln zuerst
`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/lernen.py regeln --kunde <kürzel>` lesen und anwenden (Kundenregeln vor Agenturregeln, Briefing vor beidem).

## Grundlagen
- Voraussetzung: `00 Material/00 Claude-Files/briefing.md` und Analyse (`00 Material/00 Claude-Files/analyse/…`) bzw. generierte Clips in `00 Material/02 KI-Videos/` (vorher `analyse.py` darüber laufen lassen).
- Zeiten nur aus den Analysedaten nehmen (`woerter.tsv`, `szenen.json`, Frame-Zeitmarken) – nie schätzen.
- Fehlende Szenen als `platzhalter` einplanen, nicht weglassen. Ersatz-Optionen später: KI-Szene (`ki-video`) oder echtes Stock-Material aus Adobe Stock (Skill `adobe-stock-search-and-license`, falls das Adobe-Plugin installiert ist – suchen und Vorschauen zeigen ist kostenlos, **lizenzieren nur nach Freigabe**).
- Erste Version heißt `00 Material/00 Claude-Files/schnittplan/v001.json`; jede weitere Änderung = neue Datei.

## Vorgehen nach Videotyp

**Talking Head / Interview / Statement**
1. Transkript komplett lesen, Kernaussagen markieren.
2. Aus `woerter.tsv` die Sätze in der besten Fassung wählen, Versprecher/Füllwörter/Neuansätze herausschneiden → viele kurze Hauptspur-Segmente aus demselben Clip.
3. Jump Cuts mit B-Roll (`ueberlagerungen` mit `an`) überdecken, wenn passendes Material im Logbuch steht.

**Podcast / Videopodcast – Highlights**
1. Ganze Transkripte lesen; Kandidaten mit Zeitbereich, Zitat und Begründung sammeln (Kriterien in den Schnittregeln).
2. Kontext prüfen (versteht man es ohne Vorwissen?), Kontaktbogen für Mimik/Lacher prüfen.
3. Top-Kandidaten kurz als Liste vorschlagen; danach pro Highlight einen eigenen Plan (`00 Material/00 Claude-Files/schnittplan/highlight01_v001.json` …).

**Vlog**
1. Chronologie aus dem Logbuch, rote Linie aus Moderation/Voiceover.
2. Moderationsstücke säubern wie Talking Head, dazwischen Atmosphäre-Montagen aus B-Roll (1,5–3 s pro Einstellung).

**Imagefilm / Spot**
1. Szenenliste aus Briefing/Storyboard ist die Reihenfolge. Pro Szene den besten Logbuch-Abschnitt wählen.
2. Voiceover/Interview als Tonteppich (Hauptspur) und Bild darüber, oder reine Bildmontage auf Musik.
3. Rhythmus an Musik ausrichten, wenn Musik vorhanden.

**Komplett KI-generiert**
Die Shotlist aus `ki-video` ist die Reihenfolge, Clips liegen in `00 Material/02 KI-Videos/`. Voiceover/Musik als `ton`-Einträge.

## Bausteine im ersten Schnitt
Laut Checkliste im Briefing gleich mit einbauen, damit der erste Schnitt schon „fertig“ wirkt:
- bereinigter Ton aus `00 Material/08 Aufbereitet/` (`audio-feinschliff`)
- Musik auf Takt + Ducking (`musik-schnitt`)
- Bauchbinden, Titel, Endcard (`motion-graphics`) – in der Vorschau als Vorlagen-Render, in Premiere später als AE-Dynamic-Link
- Effekt-Szenen (Compositing, Tracking, Logo ins Bild …) als `ae`-Eintrag am Segment markieren; in der Vorschau läuft das Rohbild
- Soundeffekte (`sounddesign`) – als letzter Schritt vor der Vorschau, da sie sich an Schnitten orientieren
- Look (`farb-looks`) über `sequenz.look`
- Hochformat-Fassung (`reframing`) als eigener Plan
- Untertitel (`untertitel`) – nach der Vorschau; in Premiere als Untertitelspur, in die Abnahme-Vorschau eingebrannt, wenn gewünscht

## Prüfen, Vorschau, Premiere
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/schnittplan.py pruefen  "00 Material/00 Claude-Files/schnittplan/v001.json"
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/schnittplan.py tabelle  "00 Material/00 Claude-Files/schnittplan/v001.json" -o "00 Material/00 Claude-Files/schnittplan/v001.md"
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/schnittplan.py vorschau "00 Material/00 Claude-Files/schnittplan/v001.json"
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/schnittplan.py xml      "00 Material/00 Claude-Files/schnittplan/v001.json"
```
1. `pruefen` so lange korrigieren, bis keine Fehler und keine „mitten im Wort“-Warnungen mehr kommen.
2. `v001.md` lesen: Ergibt der Text hintereinander Sinn? Länge passt zum Briefing?
3. Vorschau erzeugen; an 3–5 kritischen Schnittstellen Standbilder ziehen und ansehen.
4. XML erzeugen. Steht in `00 Material/00 Claude-Files/briefing.json` ein `premiere_projekt`: die Sequenz in **diese** Datei importieren (per MCP: Projekt öffnen, XML importieren; sonst Nutzer: Datei öffnen > Datei > Importieren). Nichts Bestehendes darin ändern. Sind Premiere-Werkzeuge verfügbar: XML importieren und Sequenz öffnen (siehe `${CLAUDE_PLUGIN_ROOT}/references/premiere-mcp.md`). Sonst dem Nutzer sagen: Premiere > Datei > Importieren > `00 Material/00 Claude-Files/premiere-xml/v001.xml`.
5. Segmente mit `ae`-Eintrag: nach dem Import in Premiere mit Skill `effekt-szenen` umsetzen (Clip an AE senden bzw. Grafik-Komp bauen) – sobald der Schnitt dort steht, damit AE nicht an Szenen arbeitet, die noch wegfallen.

## Qualitätsprüfung vor der Übergabe (Pflicht)
Jede neue Version wird unabhängig geprüft, bevor der Nutzer sie sieht:
- Ist der Agent **schnitt-pruefer** verfügbar: ihn mit Projektordner und Plan beauftragen (er hat den Schnitt nicht gemacht und prüft mit frischem Blick).
- Sonst selbst: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/pruefung.py "00 Material/00 Claude-Files/schnittplan/v001.json"` und die Schnitt-Kontaktbögen (`00 Material/00 Claude-Files/analyse/pruefung_v001_schnitte_*.jpg`) Bild für Bild ansehen.
Fehler beheben (neue Version), Warnungen beheben oder begründet stehen lassen, dann erst übergeben. Offene Hinweise in der Übergabe nennen.

## Übergabe an den Nutzer
Kurz und konkret:
- Länge, Aufbau in 3–5 Stichpunkten, wichtigste Entscheidungen (z. B. „Take 2 statt Take 1 genommen, weil …“).
- Offene Punkte/Platzhalter.
- Wo die Vorschau liegt; Bitte um Feedback **mit Timecode** (steht oben rechts im Bild).
Dann weiter mit `video-feedback`, sobald Feedback kommt.
