---
name: ki-video
description: "This skill should be used when video content should be AI-generated: \"erstelle ein komplett KI-generiertes Video nach Script\", \"generier mir diese Szene\", \"KI-Szene einsetzen\", \"mach daraus ein KI-Video\", \"Voiceover generieren\", \"Animatic\", or when the briefing sets material to \"ki\" or \"mix\" in the GWR-Videoschnitt workflow. Uses the Higgsfield connector for images, video and audio.\n"
metadata:
  version: "0.8.2"
---

# KI-Video (komplett generiert oder Mix)

Alles läuft über die **Shotlist** (`00 Material/00 Claude-Files/ki/shotlist.json`, Format: `${CLAUDE_PLUGIN_ROOT}/references/shotlist-format.md`). Werkzeug: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/ki_shotlist.py …`. Generierung kostet Credits: **vor jedem Generierungslauf Kosten schätzen, Summe nennen, Freigabe holen.** Nur im Rahmen von `ki.budget_credits` aus dem Briefing arbeiten.

## 0. Werkzeuge
Prüfen, ob Higgsfield-Werkzeuge verfügbar sind (Guthaben, Modellübersicht, Kostenschätzung, Bild-/Video-/Audio-Generierung). Modellnamen und Parameter aus der Modellübersicht nehmen, nicht raten. Fehlen die Werkzeuge: Nutzer bitten, den Higgsfield-Connector zu verbinden; bis dahin Shotlist, Script und Animatic mit Platzhaltern vorbereiten.

## Bewährte Einstellungen (Higgsfield, Stand Dez. 2026 – vor Nutzung mit der Modellübersicht abgleichen)
- **Keyframes & Elemente:** `nano_banana_3`, `resolution: 2k` (≈0,75 Credits), Seitenverhältnis aus `format`. Bis zu 14 Referenzbilder (`image_references`) – Elemente immer mitgeben.
- **Video:** Standardmodell (`auto`, z. B. `seedance_2_5`) mit `mode: omni_reference`, Keyframe als `start_image`, `generate_audio: false` (Ton kommt aus VO/Musik/SFX), 720p für Entwürfe bzw. Animatic-Abnahme, 1080p für die finale Fassung. 5 s 720p ≈ 35 Credits.
- **Verkettung ohne Download:** Medien-Eingaben nehmen die **Job-ID** einer früheren Generierung – Job-IDs deshalb immer mit `--job` in der Shotlist speichern.
- **Download:** `laden --url` braucht Internetzugriff auf das Higgsfield-CDN (auf dem Arbeitsrechner normal gegeben). Geht es nicht, Datei im Browser laden und mit `--datei` übernehmen.
- Prompts auf Englisch formulieren, Stil-Bibel und Negativliste anhängen; Kamerabewegung im Video-Prompt, nicht im Keyframe.

## 1. Script (falls keins vorliegt)
Aus dem Briefing einen Script-Entwurf schreiben: VO-Text pro Szene + Bildidee. Länge: ca. 2,5 Wörter pro Sekunde VO. Freigeben lassen.

## 2. Shotlist anlegen
```
ki_shotlist.py anlegen "<projekt>"
```
Dann in der JSON ausfüllen: `stil_bibel` (aus Kundenprofil/Referenz ableiten), `negativ`, `elemente`, pro Shot `bild`, `kamera`, `elemente`, `vo`, `dauer` (KI-Clips 3–8 s; längere Einstellungen teilen), `text` für Einblendungen. Mix-Projekte: Footage-Shots mit `quelle: "footage"` und `footage.quelle/in` aus dem Logbuch. Danach `pruefen` und `tabelle`; Shotlist mit dem Nutzer abstimmen.

## 3. Elemente (Konsistenz)
Für jede wiederkehrende Figur/jedes Produkt ein Referenzbild erzeugen (oder Nutzerfoto übernehmen; reale Personen nur mit deren Einverständnis) und – falls das Werkzeug es anbietet – als wiederverwendbares Element/Charakter anlegen (`higgsfield_id` notieren). Speichern:
```
ki_shotlist.py laden "00 Material/00 Claude-Files/ki/shotlist.json" --art element --id baecker --url <URL> --prompt "…" --kosten 2
```

## 4. Voiceover zuerst (wenn `voiceover: generieren`)
VO aus den `vo`-Texten aller Shots zusammensetzen, Stimme abstimmen, generieren, mit `--art vo` laden. Dann transkribieren, damit die Shot-Dauern aus dem echten Sprechtempo kommen:
```
analyse.py "<projekt>" --nur "00 Material/04 KI-Audio/voiceover/vo_v1.mp3"
```

## 5. Keyframes → Freigabe → Animatic
- Pro KI-Shot ein Keyframe: Prompt = Bild + Kamera + Elemente + Stil-Bibel; Referenzbilder der Elemente mitgeben. Seitenverhältnis aus `format`.
- Kosten aller Keyframes schätzen → Freigabe → gesammelt generieren → jeweils `laden --art keyframe --shot NN --url … --prompt … --modell … --seed … --kosten …`.
- `kontaktbogen --art keyframe` erzeugen, ansehen (Konsistenz, Fehler wie verformte Hände, Text im Bild), Nutzer freigeben lassen: `setzen --art keyframe --shot NN status=freigegeben` bzw. `status=verworfen` und neu generieren.
- **Animatic:** `zu-schnittplan` + `schnittplan.py vorschau` → Keyframes als Standbilder mit VO und Musik im echten Timing. Günstige Abnahme von Rhythmus und Story, bevor teure Videos entstehen.

## 6. Videos
- Nur aus **freigegebenen** Keyframes (Bild-zu-Video), Kamerabewegung aus `kamera`. Dauer ≥ Shot-Dauer aus dem Animatic.
- Kosten schätzen → Freigabe → gesammelt generieren, auf Fertigstellung warten → `laden --art video …`.
- Prüfen: `kontaktbogen --art video`, bei Bedarf `analyse.py --nur "00 Material/02 KI-Videos/shotNN_vK.mp4" --ohne-transkript` und Kontaktbogen ansehen. Fehlerhafte Clips verwerfen und mit angepasstem Prompt neu erzeugen (Mehrkosten vorher nennen).

## 7. Musik & Übergabe
- Musik: vorhandenen Track in `00 Material/05 Musik/` oder generieren (`--art musik`); `musik-schnitt` für Beats.
- `ki_shotlist.py zu-schnittplan "00 Material/00 Claude-Files/ki/shotlist.json"` → Schnittplan mit VO pro Shot, Musik mit Ducking, Markern für Texte. Weiter mit `video-schnitt` (Feinschnitt, Grafiken, Sounddesign, Untertitel – VO wird automatisch untertitelt).
- `ki_shotlist.py kosten` am Ende im Projekt-Feedback-Log notieren.

## Grenzen offen ansprechen
Lesbarer Text, Logos und exakte Produktdetails gelingen KI-Modellen schlecht → als Grafik/Compositing in After Effects lösen (Skill `effekt-szenen`, per Dynamic Link zurück nach Premiere). Keine realen, identifizierbaren Personen ohne Einverständnis. Markenrechte Dritter beachten.
