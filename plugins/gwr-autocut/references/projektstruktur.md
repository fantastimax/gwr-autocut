# Projektstruktur (verbindlich, ab 0.8)

Jedes Videoprojekt hat **immer** genau diese vier Hauptordner – egal, wie der Ordner vorgefunden wurde:

```
Projektname/
├── 00 Material/        Ausgangsmaterial + alles, was AutoCut erzeugt oder für den Schnitt baut
├── 01 Projekt/         NUR Projektdateien (.prproj, .aep), versioniert: Name_01.prproj, Name_02.prproj …
├── 02 Export/          gerenderte Videos (Vorschauen, Zwischenstände)
└── 03 Final/           AUSSCHLIESSLICH die finale(n) Abgabedatei(en)
```

Alle Skripte kennen diese Struktur (zentral in `scripts/_ordner.py`) und legen ihre Dateien selbst richtig ab.

## 00 Material im Detail

```
00 Material/
├── <Ausgangsmaterial>       so wie geliefert, auch mit eigenen Unterordnern (Tag1/, Kamera A/, Kunde Unterlagen/ …)
├── 00 Claude-Files/         alle Arbeitsdateien von Claude
│   ├── briefing.json / briefing.md / ablauf.md / feedback.md / korrekturen.json
│   ├── analyse/             ein Ordner pro Clip, uebersicht.md, logbuch.md, Prüfberichte
│   ├── schnittplan/         v001.json, v001.md, v002.json …
│   ├── premiere-xml/        v001.xml … (Import in Premiere)
│   ├── untertitel/          .srt/.vtt
│   ├── looks/               projekteigene Looks (.cube)
│   ├── ki/                  shotlist.json, prompts.md, Freigabe-Kontaktbögen
│   └── ordnen/              Protokolle von „projekt.py ordnen“ (zum Rückgängigmachen)
├── 01 AE-Importe/           Dateien, die für After Effects gebaut werden (Tracking-Daten, Masken, Logos als PNG, Renderings aus AE)
├── 02 KI-Videos/            generierte Clips (shotNN_vK.mp4)
├── 03 KI-Bilder/            keyframes/, elemente/
├── 04 KI-Audio/             voiceover/, musik/
├── 05 Musik/                Musik (lizenziert / vom Kunden)
├── 06 SFX/                  Soundeffekte (falls keine Agentur-Bibliothek)
├── 07 Grafik/               Logos, Bauchbinden, Standbilder, MOGRTs
├── 08 Aufbereitet/          bereinigter Ton (.mov), Hochformat-Clips (_9x16.mp4) – gleiche Zeiten wie das Original
├── 09 Storyboard/           Storyboard + extrahierte Seiten (storyboard.md)
└── 10 Referenz/             Referenzvideos (nur zur Analyse)
```

Die nummerierten Unterordner `00`–`10` verwaltet AutoCut; sie entstehen erst, wenn sie gebraucht werden. Alles andere in `00 Material` ist Ausgangsmaterial. Für neue Arten von erzeugten Dateien einen weiteren nummerierten Ordner anlegen (`11 …`), nie lose Dateien in die Hauptordner legen.

## Befehle

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/projekt.py anlegen "<pfad>/<Projektname>" "Projektname" [--premiere datei.prproj] [--material ordner]
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/projekt.py ordnen  "<projektordner>" --ausfuehren  # bestehenden Ordner umräumen
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/projekt.py ordnen  "<projektordner>"               # nur anzeigen, was falsch liegt
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/projekt.py rueckgaengig "<…/00 Claude-Files/ordnen/ordnen_….json>"
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/projekt.py version "<projektordner>" [--art prproj|aep]   # nächster freier Versionsname
```
Bestehende Projekte finden: `projekt.py liste`; Stand eines Projekts: `projekt.py status <ordner>` (zeigt auch, ob die Struktur stimmt). Fortschritt steht in `ablauf.md` (abhaken mit `briefing.py abhaken <projekt> <nr>`).

`--material` **verschiebt** Ausgangsmaterial von außerhalb nach `00 Material` (Protokoll in `00 Claude-Files/ordnen/material_….json`, rückgängig mit `projekt.py rueckgaengig`). Vorher Quellordner nennen; bei anderem Laufwerk/Server auch die Größe.

## Vorgefundene Ordner ordnen

Originalmaterial bleibt nie auf der Hauptebene des Projektordners liegen – es wird nach `00 Material` **verschoben** (nicht kopiert).
- **Beim Anlegen** (`projekt.py anlegen` / `neues_projekt.py`) passiert das automatisch für alles, was schon im Ordner liegt.
- **Bestehende Projekte** (nicht mit AutoCut angelegt, oder `status` meldet falsch liegende Dateien):
  1. Ist Premiere/After Effects mit dem Projekt offen: speichern und schließen lassen (geöffnete Dateien lassen sich nicht verschieben; sie werden sonst als Konflikt gemeldet und bleiben liegen).
  2. `projekt.py ordnen "<ordner>" --ausfuehren`.
  3. Dem Nutzer kurz sagen, was wohin gewandert ist; Rückgängig über das Protokoll ist jederzeit möglich.
  4. Meldet das Skript Premiere-Verweise: Projekt in Premiere öffnen, offline Medien über „Medien verknüpfen“ auf `00 Material` neu verknüpfen.

Was `ordnen` macht: lose Dateien und fremde Ordner → `00 Material`; `.prproj`/`.aep` (auch aus Unterordnern) → `01 Projekt` mit `_0X`-Endung; Ordner namens Projekt/Export/Final (mit oder ohne Nummer) gehen im jeweiligen Hauptordner auf; alte AutoCut-Ordner (`material/`, `generiert/`, `schnittplan/`, `vorschau/`, `export/` …) an ihren neuen Platz; Pfade in Schnittplänen, Shotlist und Briefing werden angepasst. Es wird nichts gelöscht oder überschrieben; bei Namenskonflikten bleibt die Datei liegen und wird gemeldet. After-Effects-Projekte, die per Dynamic Link in Premiere stecken, werden nicht umbenannt.

## Regeln
- **Ausgangsmaterial ist heilig:** nur lesen, nie verändern, umbenennen oder löschen. Ergebnisse gehen in die nummerierten Unterordner.
- **01 Projekt:** nur Projektdateien plus die Auto-Save-Ordner von Premiere/AE. Jede Datei endet auf `_0X`. Vor größeren Umbauten, vor jeder Feedbackrunde und vor dem Finalisieren eine neue Version speichern (`projekt.py version` liefert den Namen; in Premiere „Speichern unter“). Nie eine bestehende Version überschreiben.
- After-Effects-Projekt: `01 Projekt/<Name>_AE_01.aep`. Dateien, die für AE gebaut werden, nach `00 Material/01 AE-Importe`.
- **02 Export:** alle Renderings (`v001_vorschau.mp4`, Zwischenexporte). Keine Projektdateien, kein Material.
- **03 Final:** ausschließlich abgenommene Abgabedateien (Video, ggf. Untertiteldatei für die Plattform). Nichts anderes.
- Nichts überschreiben, was der Nutzer abgenommen hat. Neue Versionen = neue Dateien.
- Dateinamen ohne Sonderzeichen (Buchstaben, Ziffern, `_ - .`); Ordnernamen der Struktur genau so schreiben wie oben (mit Leerzeichen).
- Pfade mit Leerzeichen in Befehlen immer in Anführungszeichen setzen.
- Große Dateien nie in den Chat laden – immer über die Skripte arbeiten und Kontaktbögen/Transkripte lesen.
