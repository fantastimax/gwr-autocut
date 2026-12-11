---
name: video-briefing
description: "This skill should be used when the user starts a new video: \"neues Video\", \"schneide mir ein Video\", \"Imagefilm schneiden\", \"Vlog schneiden\", \"Podcast-Highlights\", \"Reel machen\", \"KI-Video nach Script\", \"hier ist das Storyboard\", \"Briefing für ein Video\". It is the entry point of the GWR-Videoschnitt workflow: it runs the start questionnaire and derives the production plan.\n"
metadata:
  version: "0.7.0"
---

# Video-Briefing & Fragebogen

Workflow: **Fragebogen → Ablaufplan → Sichten/Generieren → erster Schnitt → Feedbackrunden → Finalisieren.**

## 1. Wo und woran? (Runde 0 des Fragebogens – immer zuerst)
Still vorbereiten: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/projekt.py basis`, `projekt.py liste --json`, ggf. `projekt.py premiere-suchen "<ordner>"`. Dann per Auswahl-Dialog fragen (Details: `${CLAUDE_PLUGIN_ROOT}/references/fragebogen.md`, Runde 0):
- **Neues Projekt** → Zielordner wählen lassen (Standard-Ordner mit vorgeschlagenem Namen, Material-Ordner oder frei) → `projekt.py anlegen "<ziel>" "<Name>" [--material "<ordner>"]`
- **Bestehendes Projekt fortsetzen** → aus den zuletzt bearbeiteten wählen → `projekt.py status "<projekt>"`, `briefing.md` + `ablauf.md` lesen, kurz zusammenfassen, **direkt beim nächsten offenen Schritt weitermachen** (Fragebogen überspringen).
- **In bestehende Premiere-Datei arbeiten** → `.prproj` wählen → `projekt.py anlegen "<ziel>" "<Name>" --premiere "<datei.prproj>"`. Neue Schnitte werden dann als weitere Sequenz in genau diese Datei importiert; bestehende Sequenzen und Medien darin nie verändern oder löschen.
- Rohmaterial woanders: an seinem Ort verwenden (`--material`, Standard bei großen Mengen) oder nach `material/` kopieren – nie verschieben.
- Gibt es noch keinen Standard-Ordner: einmal fragen und mit `projekt.py basis --setzen "<pfad>"` speichern.

## 2. Vorab auswerten (bevor gefragt wird)
Aus Nachricht, Anhängen und vorhandenen Daten so viel wie möglich selbst beantworten:
- Storyboard/Script angehängt? → einlesen (Schritt 5), daraus Typ, Länge, Szenen ableiten.
- Material-Ordner genannt? → kurz Dateien zählen, Format (16:9/9:16) per `ffprobe` an 1–2 Clips prüfen.
- Kunde genannt? → `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/kundenprofil.py liste`; vorhandenes Profil liefert Formate, Untertitelstil, Tonalität, No-Gos.

## 3. Fragebogen
Lies `${CLAUDE_PLUGIN_ROOT}/references/fragebogen.md` und stelle die Fragen **als Auswahl-Dialog** in Runden (max. 4 Fragen pro Runde). Nur offene Punkte fragen; Vorausgefülltes nicht noch einmal abfragen.
- Runde 1: Videotyp · Material (Footage/KI/Mix) · Format · Länge
- Runde 2: Voiceover · Musik · Untertitel · Kunde
- Runde 3: passend zu Typ und Material (z. B. Podcast-Kriterien, KI-Stil und Figuren, Vlog-Charakter, Pflichtelemente)
- Runde 4 nur bei Lücken
Ist der Nutzer nicht erreichbar (unbeaufsichtigter Lauf): Standardwerte je Videotyp nehmen und als Annahmen markieren.

Nach jeder Runde speichern:
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/briefing.py speichern "<projekt>" --json '{"videotyp":"reel","material":"mix", …}'
```
Das ergänzt Standardwerte je Videotyp, meldet offene Pflichtpunkte und schreibt `briefing.md`.

## 4. Ablaufplan
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/briefing.py ablauf "<projekt>"
```
Erzeugt `ablauf.md` – die Schritte in Reihenfolge mit dem zuständigen Skill. Diese Liste ist die Arbeitsgrundlage: als Aufgabenliste übernehmen und Schritt für Schritt abarbeiten, Erledigtes abhaken.

## 5. Storyboard als Blaupause (falls vorhanden)
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/storyboard.py "<datei.pdf|.pptx>" -o "<projekt>/storyboard"
```
`storyboard/storyboard.md` und jede Seitenabbildung lesen. Daraus eine **Szenenliste** bauen (Nr., Inhalt, Einstellung, Text/VO, Dauer, Quelle footage|ki) und als `szenenliste` per `briefing.py speichern` ablegen. Unklare Szenen nachfragen statt erfinden. Im KI-/Mix-Modus wird die Szenenliste zur Shotlist (Skill `ki-video`).

## 6. Bestätigen und loslegen
Zusammenfassung in 4–6 Zeilen: was entsteht, Material, Ton, Formate, wichtigste Annahmen. Bestätigen lassen, dann ohne weitere Rückfragen bis zum ersten Schnitt arbeiten (Ausnahme: Kostenfreigaben bei KI-Generierung).
