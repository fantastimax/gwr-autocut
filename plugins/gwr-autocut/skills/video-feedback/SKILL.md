---
name: video-feedback
description: "This skill should be used when the user gives feedback on a cut: \"bei 0:42 zu lang\", \"nimm eine andere Szene\", \"Musik leiser\", \"Feedback zum Schnitt\", \"nächste Version\", \"Änderungen einarbeiten\", or pastes client notes with timecodes for a GWR-Videoschnitt project.\n"
metadata:
  version: "0.8.1"
---

# Feedbackrunde

Jede Runde erzeugt eine neue Version. Nichts wird überschrieben.

## 1. Feedback zuordnen
- Aktuelle Version finden (höchste `00 Material/00 Claude-Files/schnittplan/vNNN.json`) und `vNNN.md` lesen.
- Timecodes im Feedback beziehen sich auf die **Vorschau** (eingebrannter Timecode oben rechts) = Timeline-Zeit. Über die Tabelle das betroffene Segment (`s..`, `b..`, `t..`) bestimmen.
- Feedback ohne Timecode („das Ende ist zu lang“, „die Frau im roten Pulli raus“) über Tabelle, Transkript und Logbuch zuordnen.
- Mehrdeutiges kurz rückfragen, Eindeutiges direkt umsetzen.

## 2. Umsetzen
- Wird schon in Premiere gearbeitet: vor dem Einarbeiten das Premiere-Projekt als nächste Version speichern (`projekt.py version "<projekt>"` liefert den Namen, z. B. `01 Projekt/Name_03.prproj`; per MCP `save_project_as`, sonst Nutzer „Speichern unter“). Alte Versionen nie überschreiben.
- `vNNN.json` nach `v(NNN+1).json` kopieren, `version` hochzählen, Änderungen einarbeiten, in `notizen` zusammenfassen.
- Alternative Szene gesucht? Im Logbuch/Transkript nach Ersatz suchen, 1–2 Optionen nennen, wenn die Wahl nicht klar ist.
- Neue KI-Szene nötig → `ki-video`.
- Betrifft das Feedback eine AE-Szene (`ae`-Eintrag / Dynamic-Link-Clip): **Timing/Länge → Premiere**, **Inhalt (Text, Animation, Effekt) → After Effects** (Skill `effekt-szenen`), AE-Projekt speichern. AE-Komps nicht neu anlegen, sondern die bestehende ändern.
- Danach wie beim Schnitt: `pruefen` → `tabelle` → `vorschau` → **Qualitätsprüfung** (Prüf-Agent bzw. `pruefung.py`) → `xml` (siehe `video-schnitt`).
- Ist der Nutzer schon in Premiere am Arbeiten (eigene Änderungen in der Sequenz)? Dann **nicht** einfach eine neue XML drüberlegen, sondern fragen: neue Sequenz importieren (Standard) oder Änderung per MCP gezielt in der bestehenden Sequenz machen.

## 3. Protokoll
In `00 Material/00 Claude-Files/feedback.md` anhängen:
```
## Runde 2 – v002 → v003 (Datum)
Feedback: …
Umgesetzt: …
Offen/abgelehnt (mit Grund): …
```

## 4. Lernen
Wiederholt sich eine Korrektur oder sagt der Nutzer „das will der Kunde immer so“, schlage vor, sie im Kundenprofil (`profil.md` > „Gelernte Vorlieben“, Skill `kundenprofil`) festzuhalten. Allgemeine handwerkliche Learnings gehören in die `CLAUDE.md` des Arbeitsordners. So werden künftige erste Schnitte besser.

## 5. Abnahme
Sagt der Nutzer „passt“/„abgenommen“: weiter mit `video-finalisieren`.
