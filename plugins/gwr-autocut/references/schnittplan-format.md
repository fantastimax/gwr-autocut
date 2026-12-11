# Schnittplan-Format (00 Material/00 Claude-Files/schnittplan/vNNN.json)

Der Schnittplan ist die einzige Wahrheit über den Schnitt. Vorschau, Premiere-XML und Tabelle werden daraus erzeugt. Jede Version bekommt eine neue Datei (`v001.json`, `v002.json` …), alte Versionen werden nie überschrieben.

Alle Zeiten in **Sekunden** (Dezimalzahlen). Pfade relativ zum Projektordner.

```json
{
  "projekt": "Imagefilm Bäckerei Schmitz",
  "kunde": "baeckerei-schmitz",
  "version": 2,
  "sequenz": {"breite": 1920, "hoehe": 1080, "fps": 25},
  "notizen": "v2: Intro gekürzt, Musik leiser (Feedback Runde 1).",
  "hauptspur": [
    {"id": "s01", "quelle": "00 Material/A001.mp4", "in": 12.34, "out": 18.90, "grund": "Starker Einstieg, Inhaber lacht"},
    {"id": "s02", "quelle": "00 Material/A001.mp4", "in": 21.10, "out": 27.45, "ton": true, "pegel_db": 0},
    {"id": "s03", "quelle": "00 Material/02 KI-Videos/szene03.mp4", "in": 0, "out": 4.0, "grund": "KI-Szene Drohnenflug"},
    {"id": "s04", "platzhalter": "Totale Backstube im Morgenlicht", "dauer": 3.0},
    {"id": "s05", "quelle": "00 Material/07 Grafik/endcard.png", "dauer": 2.5}
  ],
  "ueberlagerungen": [
    {"id": "b01", "quelle": "00 Material/B014.mp4", "in": 3.0, "out": 6.2, "an": "s02", "versatz": 1.0,
     "spur": 2, "ton": false, "grund": "Hände im Teig während er über Handwerk spricht"},
    {"id": "g01", "quelle": "00 Material/07 Grafik/logo.png", "dauer": 3.0, "start": 0.5, "spur": 3,
     "rahmen": {"x": 0.75, "y": 0.80, "breite": 0.2}}
  ],
  "ton": [
    {"id": "m01", "quelle": "00 Material/05 Musik/track.mp3", "in": 0, "start": 0, "pegel_db": -20,
     "einblenden": 1.0, "ausblenden": 2.5, "spur": 3}
  ],
  "marker": [
    {"zeit": 12.0, "text": "Bauchbinde: Peter Schmitz, Bäckermeister"}
  ]
}
```

## Felder

**kunde** – Kürzel des Kundenprofils. Liefert Standard-Look, Untertitelstil, Grafik-CI und Schreibweisen.

**hauptspur** – Segmente laufen lückenlos hintereinander auf V1 (+ Originalton A1/A2). Position auf der Timeline ergibt sich aus der Reihenfolge.
- `quelle` + `in`/`out`: Ausschnitt aus einem Video.
- `quelle` (Bild) + `dauer`: Standbild.
- `platzhalter` + `dauer`: noch fehlende Szene (Vorschau zeigt Texttafel, Premiere bekommt einen Marker).
- `ton` (Standard `true`), `pegel_db` (Standard 0).
- `grund`: kurz, warum dieses Material gewählt wurde. Pflicht beim ersten Schnitt; hilft in Feedbackrunden.

**ueberlagerungen** – B-Roll, Grafiken, Logos auf V2, V3 …
- Startzeit entweder absolut mit `start` oder relativ zu einem Hauptspur-Segment mit `an` (+ `versatz`). **`an` bevorzugen**: Dann wandert die B-Roll mit, wenn sich davor etwas ändert.
- `rahmen` (optional, relativ 0–1): linke obere Ecke + Breite, ganze Quelle sichtbar – z. B. für Logos.
- `feld` / `ausschnitt` wie bei der Hauptspur (siehe unten) – z. B. ein Plakat oben im Splitscreen.
- Ohne Angaben = eingepasst.
- `ton` Standard `false`.

## Bildausschnitt, Splitscreen, Hochkant-Clips (Hauptspur und Überlagerungen)
Beide Felder sind relativ (0–1) und optional. Sie wirken gleich in Vorschau und Premiere: die XML bekommt pro Clip den Effekt **Bewegung** (Skalierung, Position, Drehung, Zuschnitt) – keine Handarbeit in Premiere nötig.
- `ausschnitt`: `{"x": 0.59, "y": 0.48, "zoom": 1.85}` – Bildmitte in der Quelle (Anteil von Breite/Höhe, wie man das Bild sieht) und Zoom; `zoom` 1 = Feld gerade gefüllt (Cover). Für Einstellungsgrößen aus einer Quelle (Totale/Halbnah/Nah = verschiedene `zoom`). Die Mitte wird so begrenzt, dass kein Rand ins Bild kommt.
- `feld`: `{"x": 0, "y": 0.5, "breite": 1, "hoehe": 0.5}` – Bildbereich der Sequenz, den die Quelle füllt (Standard: ganzes Bild). Was darüber hinausragt, wird zugeschnitten. Splitscreen 9:16: Plakat als Überlagerung mit `feld` `{"hoehe": 0.5}`, Person auf der Hauptspur mit `feld` `{"y": 0.5, "hoehe": 0.5}` – ohne Kontur, harte Kante.
- Gedrehte Handy-Clips (Hochkant, Metadaten-Drehung): Premiere ignoriert die Drehung beim XML-Import – der Export setzt `Drehung` deshalb selbst, auch ohne `feld`/`ausschnitt`. Vorschau und Plan rechnen in der Anzeige-Ausrichtung (aufrecht).
- Nicht abgebildet: Bewegung über die Zeit (Keyframe-Zoom/Schwenk). Dafür einzelne Segmente mit festem Ausschnitt schneiden oder in AE/Premiere nacharbeiten.

**ton** – Musik und Sounds. `start` oder `an`/`versatz`, `pegel_db`, `einblenden`/`ausblenden` (Sekunden, nur Vorschau). Musik wird automatisch am Videoende gekappt. In Premiere landen Tonspuren auf A4/A5 (spur 3), A6/A7 (spur 4) …

**ae** (an Hauptspur-Segment oder Überlagerung, optional) – kennzeichnet eine Effekt-Szene/Grafik, die in After Effects gebaut und per Dynamic Link in Premiere geholt wird: `{"komp": "FX_s07_TrikotLogo", "aufgabe": "Logo linke Brust tracken", "status": "offen|in_arbeit|fertig"}`. In der Vorschau läuft das Rohbild bzw. der Vorlagen-Render; die Premiere-XML bekommt an der Stelle einen Marker `AE: <komp> – <aufgabe>`. Siehe `premiere-after-effects.md`.

**marker** – Hinweise für die Finalisierung (Bauchbinden, Textideen, offene Fragen).

## Farbe & Ducking
- `sequenz.look` bzw. Segment-`look`: Name eines Looks (`gwr_warm`, `filmisch` …) oder Pfad zu einer `.cube`-Datei; `"aus"` schaltet ab.
- Segment-`farbe`: `{"helligkeit": 0.05, "kontrast": 1.1, "saettigung": 1.05, "gamma": 1.0}` zum Angleichen.
- Ton-`ducking`: `{"unter_sprache_db": -24, "ohne_sprache_db": -12, "rampe": 0.4}` (oder `true`). Musik wird unter Sprache automatisch abgesenkt; Premiere-XML bekommt Pegel-Keyframes.
Look/Farbe wirken in der Vorschau; in Premiere werden sie in der Finalisierung per Lumetri umgesetzt.

## Werkzeuge

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/schnittplan.py pruefen  "00 Material/00 Claude-Files/schnittplan/v002.json"
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/schnittplan.py tabelle  "00 Material/00 Claude-Files/schnittplan/v002.json" -o "00 Material/00 Claude-Files/schnittplan/v002.md"
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/schnittplan.py vorschau "00 Material/00 Claude-Files/schnittplan/v002.json"
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/schnittplan.py xml      "00 Material/00 Claude-Files/schnittplan/v002.json"
```
(Windows: `python` statt `python3`.)

`pruefen` meldet fehlende Dateien, In/Out außerhalb des Clips, kaputte `an`-Verweise und – wenn ein Transkript existiert – **Schnitte mitten im Wort**. Eine Version gilt erst als fertig, wenn `pruefen` ohne Fehler und ohne Wort-Warnungen durchläuft.

## Noch nicht im Plan abgebildet
Blenden/Übergänge, Keyframe-Animationen (Zoom/Schwenk über die Zeit; feste Ausschnitte gehen per `ausschnitt`), Speed-Ramps. Untertitel entstehen separat in Premiere (Skill `untertitel`). Diese passieren in der Finalisierung in Premiere (per MCP oder von Hand) und werden als `marker` vorgemerkt. Effekte (Compositing, Tracking, Grafik-Animation) passieren in After Effects (`ae`-Eintrag, Skill `effekt-szenen`).
