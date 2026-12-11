---
name: video-finalisieren
description: "This skill should be used when a cut is approved and needs finishing: \"finalisieren\", \"Feinschliff\", \"Farbe und Ton machen\", \"Untertitel drauf\", \"exportieren\", \"fertig machen für Instagram/YouTube\", or after the final feedback round in the GWR-Videoschnitt workflow. Works in Adobe Premiere via MCP.\n"
metadata:
  version: "0.8.0"
---

# Finalisieren in Premiere

Ab hier wird in Premiere gearbeitet (Schnitt-Master); Effekte und Grafiken kommen aus After Effects per Dynamic Link. Grundlage ist die importierte XML-Sequenz der abgenommenen Version. Anbindung: `${CLAUDE_PLUGIN_ROOT}/references/premiere-mcp.md` und `${CLAUDE_PLUGIN_ROOT}/references/premiere-after-effects.md`. Kunden-CI: Kundenprofil (Skill `kundenprofil`). Formate: `${CLAUDE_PLUGIN_ROOT}/references/export-formate.md`.

## 0. Vorbereitung
- Prüfen, ob Premiere-Werkzeuge verfügbar sind und die Verbindung steht (lesende Abfrage zuerst).
- Vor dem Finalisieren das Premiere-Projekt als nächste Version speichern (`projekt.py version "<projekt>"`) – die Finalfassung bekommt eine eigene Projektversion in `01 Projekt`.
- Mit `premiere_projekt` im Briefing in genau dieser Datei arbeiten, sonst in einem neuen Premiere-Projekt `01 Projekt/<Name>_01.prproj` (Name: `projekt.py version "<projekt>"`). Liegt die Premiere-Datei nicht in `01 Projekt`, vorher `projekt.py ordnen` (Skill `video-briefing`).
- Sequenz der abgenommenen Version importieren/öffnen; Nutzer bitten, das Projekt zu speichern, bevor automatische Änderungen starten.
- Ohne MCP: eine Checkliste für die manuelle Finalisierung aus den Punkten unten erstellen und die Arbeit dem Nutzer übergeben.

## 1. Checkliste (in dieser Reihenfolge, jeweils kurz bestätigen lassen bei größeren Eingriffen)
1. **Marker abarbeiten** – alle `marker` aus dem Schnittplan (Bauchbinden, Texte, offene Punkte).
2. **Übergänge** – nur wo sinnvoll (Blende am Anfang/Ende, weiche Szenenwechsel); harte Schnitte sind Standard.
3. **Ton** – Ducking-Keyframes prüfen (sonst Essential Sound > Ducking), Ziel-Lautheit laut Exportformat, keine Übersteuerung. Nach dem Export mit `audio.py messen` kontrollieren (Skill `audio-feinschliff`).
4. **Farbe** – die im Plan gesetzte LUT in Lumetri laden (Dateien im Plugin-Ordner `looks/`), Angleichungswerte aus `00 Material/00 Claude-Files/analyse/farbangleichung.json` nachziehen, Hauttöne prüfen (Skill `farb-looks`).
5. **Effekt-Szenen & Grafik (After Effects)** – alle `ae`-Einträge des Plans umsetzen bzw. prüfen: jede Effekt-Szene und jede Grafik liegt als **Dynamic-Link-Komp** in der Sequenz (keine gerenderten `.mov`-Vorschaugrafiken mehr auf V2/V3 – durch die AE-Komp ersetzen). Skill `effekt-szenen`. Namen/Schreibweisen bestätigen lassen. AE-Projekt speichern.
6. **Untertitel** – in Premiere auf der Untertitelspur anlegen (Skill `untertitel`, Abschnitt 4); Social-Stil über AE-MOGRT mit `add_caption_graphics`.
7. **Prüfdurchlauf** – nach jedem großen Schritt Standbilder an kritischen Stellen exportieren/ansehen, falls das MCP das kann.

## 1b. Abgabeprüfung
Vor dem Export den Prüf-Agenten **schnitt-pruefer** im Final-Modus beauftragen (sonst `pruefung.py <plan> --final --ziel-lufs <Ziel>` auf die exportierte Datei mit `--video`). Erst bei Urteil „Freigabe“ ausliefern.

## 2. Export
- Formate aus dem Briefing; Standards in `export-formate.md`. Bei mehreren Kanälen (16:9 + 9:16) pro Format eigene Sequenz; Hochformat-Ausschnitte bewusst setzen (Motiv mittig, Safe Zones).
- Export per MCP oder Nutzer exportiert manuell. Zwischen- und Prüfexporte nach `02 Export/`; erst die **abgenommene Abgabedatei** nach `03 Final/` (dort nichts anderes ablegen).
- Exportierte Datei mit `ffprobe` prüfen: Auflösung, fps, Dauer, Ton vorhanden.

## 2b. Dynamic Links vor der Abgabe
- Vor dem Export beide Projekte speichern (Premiere und AE). Dynamic-Link-Clips rendert Premiere beim Export mit – AE muss dafür nicht offen sein, das `.aep` aber erreichbar.
- Für Archiv/Übergabe an Dritte: `.prproj` **und** `.aep` samt Footage weitergeben (oder nach Rückfrage die AE-Szenen zusätzlich als ProRes rendern und ablegen).

## 3. Abschluss
- Nutzer bitten, die finale Sequenz als **Final Cut Pro XML** nach `00 Material/00 Claude-Files/premiere-xml/final.xml` zu exportieren, und mit Skill `video-lernen` den ersten KI-Schnitt damit vergleichen – so wird der nächste erste Schnitt besser.
- Kurzes Abschlussprotokoll in `00 Material/00 Claude-Files/feedback.md` (Version, Exporte, Besonderheiten).
- Bewährte Looks/Einstellungen und Kundenwünsche im Kundenprofil festhalten (nach Rückfrage), damit der nächste Film für diesen Kunden schneller geht.
