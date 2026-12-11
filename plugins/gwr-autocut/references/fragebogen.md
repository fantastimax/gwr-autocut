# Fragebogen (Projektstart)

Ziel: In wenigen Klicks klären, **was** geschnitten wird – daraus folgt automatisch der Ablauf. Fragen per Auswahl-Dialog stellen (AskUserQuestion: max. 4 Fragen pro Runde, 2–4 Optionen, der Nutzer kann immer frei antworten). Ist kein Auswahl-Dialog verfügbar, dieselben Fragen kompakt als nummerierte Liste stellen.

**Grundsätze**
- Nur fragen, was nicht schon bekannt ist (aus der Nachricht, angehängten Dateien, Kundenprofil, Storyboard). Bekanntes vorab eintragen und in der Zusammenfassung zeigen.
- Runde 1 und 2 immer, Runde 3 nur passend zum Videotyp/Material, Runde 4 nur wenn noch Lücken bleiben.
- Antworten sofort in `00 Material/00 Claude-Files/briefing.json` übertragen (Werte in Klammern = Feldwerte).

## Runde 0 – Wo und woran arbeiten wir? (immer zuerst)
Vorher still ermitteln: `projekt.py basis` (Standard-Projekte-Ordner), `projekt.py liste --json` (zuletzt bearbeitete Projekte), bei Bedarf `projekt.py premiere-suchen`.
1. **Arbeitsweise** (`projektmodus`):
   Neues Projekt anlegen (`neu`) · Bestehendes AutoCut-Projekt fortsetzen (`fortsetzen`) · In eine bestehende Premiere-Datei arbeiten (`premiere`)
2. Je nach Antwort **eine** Folgefrage:
   - `neu` → **Zielordner**: Optionen = Standard-Ordner + vorgeschlagener Projektname (z. B. `<basis>/<Kunde>/<Datum>_<Titel>`), Ordner des Materials, „Anderer Ordner“ (frei). Nur Ordner vorschlagen, die es gibt.
   - `fortsetzen` → **Welches Projekt?** die bis zu 3 zuletzt bearbeiteten aus `projekt.py liste` als Optionen (Label: Name, Beschreibung: Kunde · Stand · nächster Schritt), frei: Pfad.
   - `premiere` → **Welche Premiere-Datei?** die neuesten `.prproj` aus `premiere-suchen` (im Material- oder Kundenordner) als Optionen, frei: Pfad. Danach Zielordner für die AutoCut-Arbeitsdaten (Standard: neben der .prproj als `<name>_autocut`).
3. Liegt Rohmaterial schon woanders (z. B. Server, Kartenkopie): in `00 Material/` kopieren (Standard – Ausgangsmaterial gehört immer in `00 Material`; bei sehr großen Datenmengen vorher Größe nennen) · an seinem Ort lassen nur, wenn der Nutzer das ausdrücklich will.

Beim **Fortsetzen** entfällt der restliche Fragebogen: `projekt.py status` zeigen, `00 Material/00 Claude-Files/briefing.md` und `00 Material/00 Claude-Files/ablauf.md` lesen und mit dem nächsten offenen Schritt weitermachen. Nur fragen, wenn sich am Briefing etwas ändern soll.

## Runde 1 – Was entsteht?
1. **Videotyp** (`videotyp`): Social Reel / Short (`reel`) · Imagefilm / Spot (`imagefilm`) · Vlog (`vlog`) · Podcast- / Interview-Clips (`podcast`)
   – frei möglich: Erklärvideo (`erklaervideo`), Produktvideo (`produktvideo`), Event-Recap (`event`), Testimonial (`testimonial`)
2. **Material** (`material`): Echtes Footage (`footage`) · Komplett KI-generiert (`ki`) · Mix (`mix`)
3. **Kanal & Format** (`formate`, Mehrfachauswahl): 9:16 Reels/TikTok/Shorts · 16:9 YouTube/Website · 4:5 Instagram-Feed · 1:1
4. **Länge** (`laenge_s`): bis 30 s · 30–60 s · 1–3 min · länger
   – bei `podcast`: zusätzlich Anzahl Clips (`anzahl`)

## Runde 2 – Ton & Text
1. **Voiceover** (`voiceover`): Kein VO (`keins`) · Sprecher im Material (`im_material`) · VO-Aufnahme vorhanden (`vorhanden`) · VO generieren (`generieren`)
2. **Musik** (`musik`): Keine (`keine`) · Track vorhanden (`vorhanden`) · Lizenzmusik aussuchen (`suchen`) · KI-Musik (`generieren`)
3. **Untertitel** (`untertitel`): Keine (`aus`) · Klassisch (`klassisch`) · Social-Stil Wort für Wort (`social`)
4. **Kunde** (`kunde`): vorhandene Profile als Optionen (`kundenprofil.py liste`), sonst „Neuer Kunde“

## Runde 3 – je nach Typ (max. 4 Fragen auswählen)
**Footage / Mix**
- Wo liegt das Material? (Ordnerpfad, frei)
- Gibt es ein Storyboard oder Script? (`storyboard`, `script`): Storyboard (PDF/PPTX) · Script/Text · Nein, frei schneiden
**KI / Mix**
- Script vorhanden? Ja, hänge ich an · Nein, schreib einen Entwurf · Stichpunkte reichen
- Wiederkehrende Figuren/Produkte? (`ki.elemente`): Ja, Person(en) · Ja, Produkt · Beides · Nein
- Bildstil (`ki.stil`): Fotorealistisch · Filmisch/cinematic · Illustriert/animiert · Wie Referenz
- Credit-Budget (`ki.budget_credits`): frei
**Podcast/Interview**
- Was sind gute Clips? (`kriterien`, Mehrfach): Lustig · Kontrovers/Meinung · Lehrreich/Tipps · Emotional
- Sprecher im Bild: Eine Person · Zwei Personen · Mehr
**Vlog**
- Charakter: Locker/persönlich · Informativ · Cinematic/ruhig · Schnell/energetisch
**Imagefilm / Spot / Produkt**
- Kernbotschaft oder Claim (frei) · Pflichtelemente (`pflicht`, Mehrfach): Logo-Endcard · Bauchbinden · Kennzahlen · Call-to-Action

## Runde 4 – Feinschliff (nur bei Lücken)
- **Grafiken** (`grafiken`, Mehrfach): Bauchbinden · Titel · Kennzahlen · Endcard · Stichworte
- **Sounddesign** (`sounddesign`): Aus · Dezent · Social (viele Effekte)
- **Tonalität** (`tonalitaet`): frei, oder Optionen wie Seriös · Warm/nahbar · Modern/frech · Emotional
- **Referenzvideo** (`referenzen`): Link einfügen · Keins
- **Abgabe** (`abgabe`): Termin und Exportformate

## Standardwerte nach Videotyp (wenn nicht gefragt/beantwortet)
| Typ | Format | Untertitel | Sounddesign | Grafiken | Musik |
|---|---|---|---|---|---|
| reel | 9:16 | social | social | stichworte, endcard | vorhanden/suchen, Ducking |
| imagefilm | 16:9 (+9:16 Cutdown) | klassisch | dezent | bauchbinden, titel, endcard | suchen |
| vlog | 16:9 | klassisch | dezent | titel | suchen, Ducking |
| podcast | 9:16 Clips | social | aus | bauchbinden (Sprecher) | keine |
| erklaervideo | 16:9 | klassisch | dezent | titel, kennzahlen | ruhig, Ducking |
| produktvideo | 16:9 + 9:16 | social | social | kennzahlen, endcard | suchen |

## Abschluss
0. Projekt anlegen (bei `neu`/`premiere`): `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/projekt.py anlegen "<zielordner>" "<Name>" [--premiere "<datei.prproj>"] [--material "<ordner>"]`
1. `00 Material/00 Claude-Files/briefing.json` schreiben: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/briefing.py speichern "<projekt>" --json '<json>'` (ergänzt Standardwerte, erzeugt `00 Material/00 Claude-Files/briefing.md`).
2. `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/briefing.py ablauf "<projekt>"` → `00 Material/00 Claude-Files/ablauf.md` mit den Schritten in Reihenfolge.
3. Zusammenfassung in 4–6 Zeilen zeigen (inkl. vorausgefüllter Werte und Annahmen), bestätigen lassen, dann loslegen.
