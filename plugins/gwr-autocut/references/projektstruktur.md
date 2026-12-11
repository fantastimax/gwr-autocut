# Projektstruktur

Jedes Video bekommt einen eigenen Ordner. Anlegen mit:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/projekt.py anlegen "<pfad>/<projektname>" "Projektname" [--premiere datei.prproj] [--material ordner]
```
Bestehende Projekte finden: `projekt.py liste`, Stand eines Projekts: `projekt.py status <ordner>`. Fortschritt steht in `ablauf.md` (abhaken mit `briefing.py abhaken <projekt> <nr>`).

```
projektname/
├── briefing.json        Antworten aus dem Fragebogen (maschinenlesbar)
├── briefing.md          Briefing lesbar (wird aus briefing.json erzeugt)
├── ablauf.md            Arbeitsschritte in Reihenfolge (aus dem Briefing abgeleitet)
├── feedback.md          Log aller Feedbackrunden
├── material/            Rohmaterial – NIE verändern, verschieben oder löschen
├── musik/               Musik & Sounds
├── grafik/              Logos, Bauchbinden, Standbilder
├── storyboard/          Storyboard + extrahierte Seiten (storyboard.md)
├── generiert/           shotlist.json, keyframes/, clips/, vo/, elemente/, prompts.md (Prompt-Protokoll)
├── aufbereitet/         bereinigter Ton (.mov) und Hochformat-Clips (_9x16.mp4) – gleiche Zeiten wie material/
├── referenz/            Referenzvideos (nur zur Analyse)
├── sfx/                 Soundeffekte (falls keine Agentur-Bibliothek)
├── looks/               projekteigene Looks (.cube)
├── ae/                  After-Effects-Projekt (<kürzel>_effekte.aep) für Effekt-Szenen und Grafiken (Dynamic Link)
├── korrekturen.json     Schreibweisen für Untertitel (falsch erkannt → richtig)
├── analyse/             automatisch: ein Ordner pro Clip, uebersicht.md, logbuch.md
├── schnittplan/         v001.json, v001.md, v002.json …
├── vorschau/            v001.mp4 … (mit eingebranntem Timecode)
└── export/              Premiere-XML, finale Exporte
```

## Regeln
- Rohmaterial ist heilig: nur lesen. Alle Ergebnisse gehen in die anderen Ordner.
- Nichts überschreiben, was der Nutzer abgenommen hat. Neue Versionen = neue Dateien.
- Dateinamen ohne Sonderzeichen (Buchstaben, Ziffern, `_ - .`).
- Große Dateien nie in den Chat laden – immer über die Skripte arbeiten und Kontaktbögen/Transkripte lesen.
