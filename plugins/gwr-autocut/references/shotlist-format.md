# Shotlist-Format (00 Material/00 Claude-Files/ki/shotlist.json)

Die Shotlist ist für KI-Inhalte das, was der Schnittplan für den Schnitt ist: die einzige Wahrheit über jeden Shot – Inhalt, Prompts, Modelle, Seeds, Dateien, Freigaben, Kosten. Angelegt mit `ki_shotlist.py anlegen` (übernimmt Format, Kunde und Szenenliste aus `00 Material/00 Claude-Files/briefing.json`).

```json
{
  "projekt": "Reel Bäckerei Schmitz",
  "kunde": "baeckerei-schmitz",
  "format": {"breite": 1080, "hoehe": 1920, "fps": 25, "seitenverhaeltnis": "9:16"},
  "stil_bibel": "Warmes Morgenlicht, 35 mm, geringe Schärfentiefe, leichte Filmkörnung, Erdtöne, ruhige Kamera",
  "negativ": "Text, Schrift, Wasserzeichen, Logos, verformte Hände, zusätzliche Finger",
  "elemente": [
    {"id": "baecker", "art": "figur", "beschreibung": "Bäcker, ca. 50, grauer Bart, weiße Schürze",
     "datei": "00 Material/03 KI-Bilder/elemente/baecker_v2.png", "higgsfield_id": null, "status": "freigegeben"}
  ],
  "voiceover": {"text": "Seit hundert Jahren backen wir …", "stimme": "warm, männlich, ruhig",
                "datei": "00 Material/04 KI-Audio/voiceover/vo_v1.mp3", "status": "freigegeben", "version": 1, "kosten": 3},
  "musik": {"beschreibung": "akustisch, ruhig", "datei": "00 Material/05 Musik/track.mp3", "pegel_db": -12, "ducking_db": -24},
  "shots": [
    {"nr": "01", "dauer": 4, "quelle": "ki",
     "bild": "Bäcker formt Teig an bemehltem Holztisch, Morgenlicht durchs Fenster",
     "kamera": "Halbnah, langsame Fahrt nach rechts",
     "elemente": ["baecker"],
     "vo": "Seit hundert Jahren backen wir",
     "text": null,
     "keyframe": {"prompt": "…", "modell": "…", "seed": 1234, "datei": "00 Material/03 KI-Bilder/keyframes/shot01_v2.png",
                  "status": "freigegeben", "version": 2, "kosten": 2},
     "video": {"prompt": "…", "modell": "…", "seed": null, "datei": "00 Material/02 KI-Videos/shot01_v1.mp4",
               "status": "erzeugt", "version": 1, "kosten": 30}},
    {"nr": "02", "dauer": 3, "quelle": "footage", "bild": "Ladenfront",
     "footage": {"quelle": "00 Material/C004.mp4", "in": 12.0, "ton": false}, "vo": "Komm vorbei"}
  ]
}
```

## Felder
- **stil_bibel** – gilt für jeden Prompt (anhängen). Hält Licht, Optik, Farbwelt und Kamera einheitlich. Bei Kunden aus dem Kundenprofil ableiten.
- **negativ** – was nie im Bild sein soll (Text/Logos werden später als Grafik gesetzt).
- **elemente** – wiederkehrende Figuren, Produkte, Orte mit Referenzbild. Jeder Shot listet die Elemente, die er zeigt.
- **shots[].quelle** – `ki` oder `footage` (Mix-Projekte). Footage-Shots brauchen `footage.quelle` und `in`.
- **shots[].vo** – der Teil des Voiceover-Texts, der unter diesem Shot läuft. Daraus berechnet `zu-schnittplan` die echte Shot-Dauer aus den Wortzeiten.
- **shots[].text** – Texteinblendung (wird Marker für `motion-graphics`; nie ins KI-Bild generieren).
- **keyframe / video** – `status`: `offen` → `erzeugt` → `freigegeben` | `verworfen`; `version` zählt hoch; `kosten` in Credits der letzten Version.

## Werkzeuge
```
ki_shotlist.py pruefen        "00 Material/00 Claude-Files/ki/shotlist.json"
ki_shotlist.py tabelle        "00 Material/00 Claude-Files/ki/shotlist.json"      → shotlist.md
ki_shotlist.py kontaktbogen   "00 Material/00 Claude-Files/ki/shotlist.json" --art keyframe|video   → freigabe_<art>.jpg
ki_shotlist.py laden          "00 Material/00 Claude-Files/ki/shotlist.json" --art video --shot 03 --url <URL> --prompt "…" --modell … --kosten 30
ki_shotlist.py setzen         "00 Material/00 Claude-Files/ki/shotlist.json" --art keyframe --shot 03 status=freigegeben
ki_shotlist.py kosten         "00 Material/00 Claude-Files/ki/shotlist.json"
ki_shotlist.py zu-schnittplan "00 Material/00 Claude-Files/ki/shotlist.json"      → "00 Material/00 Claude-Files/schnittplan/vNNN.json"
```
`zu-schnittplan` nimmt pro Shot das Video; fehlt es, das Keyframe als Standbild (**Animatic** – ideal für eine günstige Abstimmung vor der Videogenerierung); fehlt auch das, einen Platzhalter. Voiceover wird pro Shot zerlegt und mitgeführt, Musik mit Ducking angelegt. Zu kurze Clips werden mit einem sichtbaren Platzhalter aufgefüllt und gemeldet.
