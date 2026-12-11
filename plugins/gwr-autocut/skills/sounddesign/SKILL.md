---
name: sounddesign
description: "This skill should be used when sound effects should be added: \"Sounddesign\", \"Soundeffekte\", \"Whoosh bei den Übergängen\", \"Pop wenn der Text kommt\", \"SFX\", \"mehr Dynamik im Ton\", or when finishing social videos and image films in the GWR-Videoschnitt workflow.\n"
metadata:
  version: "0.8.1"
---

# Sounddesign

## 1. Bibliothek
- Sounds liegen in einer Bibliothek (Agentur-Ordner oder `<projekt>/sfx/`). Kategorien werden aus Ordner- und Dateinamen erkannt (whoosh, swipe, pop, klick, treffer, riser, ding, glitch, atmo).
- Einmal indexieren (misst auch, wann der Höhepunkt eines Sounds kommt):
  ```
  python3 ${CLAUDE_PLUGIN_ROOT}/scripts/sounddesign.py index "<sfx-ordner>"
  ```
- Keine Bibliothek vorhanden? Mit Higgsfield-Werkzeugen nach Soundeffekten suchen/generieren (falls verbunden) und in `00 Material/06 SFX/<kategorie>/` speichern, dann indexieren. Lizenz klären.

## 2. Automatisch setzen
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/sounddesign.py vorschlag "00 Material/00 Claude-Files/schnittplan/v005.json" --bibliothek "<sfx-ordner>" --stil dezent
```
- `dezent` (Imagefilm, Corporate): Pop/Klick, wenn Grafiken erscheinen; Whoosh bei Übergängen zu Titeln/Endcard.
- `social` (Reels, Vlog): zusätzlich Whoosh/Swipe an Schnitten zwischen verschiedenen Clips (mind. 1,5 s Abstand).
- Ergebnis ist eine neue Planversion; der Höhepunkt jedes Sounds liegt exakt auf dem Ereignis.

## 3. Nacharbeiten (Urteil statt Automatik)
- Liste der gesetzten Sounds durchgehen: Passt jeder? Zu viel? Lieber weniger.
- Ergänzen, was die Automatik nicht weiß: Riser vor dem Höhepunkt, Treffer auf Logo, Atmo unter stummen B-Roll-Strecken (Café-Geräusche, Natur), Klicks bei Bildschirmaufnahmen.
- Pegel: SFX deutlich unter der Sprache (Standard −16 dB, Atmo −24 dB).
- Vorschau erzeugen und Übergänge prüfen.
