---
name: audio-feinschliff
description: "This skill should be used when the audio of footage needs cleaning or levelling: \"Ton verbessern\", \"Rauschen entfernen\", \"Brummen weg\", \"Stimme klarer\", \"Lautstärke angleichen\", \"Wind/Lüfter im Ton\", \"wie laut ist das Video?\", or as a standard step before the first cut of interviews, vlogs and podcasts.\n"
metadata:
  version: "0.8.1"
---

# Audio-Feinschliff

Bereinigt den Ton **vor** dem Schnitt, damit Vorschau und Premiere-Sequenz schon sauber klingen. Das Bild wird nur kopiert (kein Qualitätsverlust), die Zeiten bleiben identisch – Transkripte und Schnittpläne gelten weiter.

## Ablauf
1. Erst hören lassen ist nicht möglich – also messen und anhand des Logbuchs entscheiden: Gibt es Störgeräusche (im Transkript oft „[Musik]“, „[Wind]“, leere Passagen; im Logbuch notiert)?
2. Profil wählen:
   | Profil | Wann |
   |---|---|
   | `sprache` (Standard) | Interview, Moderation, Vlog mit Ansteckmikro/Richtmikro |
   | `stark` | hörbares Rauschen: Wind, Lüfter, Straße, Kameramikro |
   | `musik` | Atmo, Live-Musik, Event-Ton – nur Lautheit angleichen |
3. Ausführen:
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/audio.py aufbereiten "<projekt>" --profil sprache
   ```
   - Netzbrummen (Summen bei 50 Hz, typisch bei Kabeln/Licht): `--brumm 50`.
   - Einzelne Clips mit anderem Profil: `--nur 00 Material/A007.mp4 --profil stark`.
   - Ziel-Lautheit Standard −16 LUFS für Sprache. Musik kommt später leiser dazu.
4. Im Schnittplan die Quellen von `00 Material/…` auf `00 Material/08 Aufbereitet/….mov` umstellen (gleiche In/Out-Zeiten). Bei bestehenden Plänen als neue Version.
5. Kontrolle: Pegel vorher/nachher stehen in der Ausgabe. Unplausibel (z. B. Clip war fast stumm)? Original behalten.

## Messen
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/audio.py messen "03 Final/<abgabe>.mp4"
```
Zielwerte: Social/Web ≈ −14 LUFS, YouTube −14, TV −23; True Peak ≤ −1 dBTP. Gehört in die Finalisierung.

## Schwierige Aufnahmen: Adobe Enhance Speech
Ist das Adobe-Plugin installiert, gibt es für stark verrauschte oder verhallte Sprache den Skill `adobe-cleanup-audio` (Adobe Enhance Speech). Er ist deutlich stärker als die lokalen Filter, klingt aber bei Musik/Atmo unnatürlich – nur für Sprache nutzen.
- Die Datei wird dafür zu Adobe hochgeladen: bei vertraulichem Kundenmaterial vorher kurz fragen.
- Ergebnis nach `00 Material/08 Aufbereitet/<clip>_enhanced.mov` legen (gleiche Zeiten) und im Schnittplan als Quelle eintragen. Danach mit `audio.py messen` die Lautheit prüfen und ggf. `audio.py aufbereiten --nur … --profil musik` nur zum Angleichen nachschalten.

## Grenzen
- Stark verhallte Räume oder übersteuerte Aufnahmen lassen sich nur begrenzt retten – offen sagen.
- Für sehr schwierige Fälle in der Finalisierung Premiere-Werkzeuge vorschlagen (Essential Sound > „Sprache verbessern“, DeNoise) oder spezialisierte Tools.
- Musik-/Atmo-Clips nie mit `sprache`/`stark` bearbeiten (klingt dumpf/pumpend).
