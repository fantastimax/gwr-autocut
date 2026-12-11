# GWR-Videoschnitt

Videoschnitt-Agent für Goodwillrun. Claude führt durch Briefing, sichtet Rohmaterial, schneidet einen ersten Schnitt, erzeugt bei Bedarf KI-Szenen oder komplette KI-Videos, arbeitet Feedback in Runden ein und finalisiert in Adobe Premiere.

**Version 0.9.0** – Premiere-XML mit Bildausschnitt: `ausschnitt` (Zoom/Bildmitte) und `feld` (Splitscreen) je Segment und Überlagerung, automatische Drehung für Handy-Hochkantclips; Vorschau und Premiere zeigen denselben Ausschnitt. 0.8.2: Originalmaterial wird immer nach `00 Material` verschoben, auch von außerhalb (`--material`, rückgängig machbar). 0.8.0: feste Ordnerstruktur für jedes Projekt (`00 Material` · `01 Projekt` · `02 Export` · `03 Final`); `projekt.py ordnen` bringt vorgefundene Ordner in diese Form, Projektdateien werden mit `_01`, `_02` … versioniert (`references/projektstruktur.md`).

0.7.0: After-Effects-Anbindung. Premiere ist der Schnitt-Master (alle Schnitte, Ton, Farbe, Untertitel, Export); effektbasierte Szenen und animierte Grafiken baut After Effects, sie kommen per Dynamic Link in die Sequenz (`references/premiere-after-effects.md`).

**Stand 0.6.0:** Alle Skripte sind mit Testmaterial geprüft. Noch auf einem echten Rechner zu testen: Transkription mit Whisper, XML-Import in Premiere (inkl. Ducking-Keyframes), Premiere-MCP, Higgsfield-Generierung, Gesichtserkennung beim Reframing.

## So arbeitet man damit
Einfach in Claude schreiben, z. B.:
- „Neues Video: Imagefilm für Bäckerei Schmitz, Material liegt in ~/Projekte/Schmitz“
- „Schneide aus dem Podcast die 5 lustigsten Momente als Reels“
- „Erstelle ein komplett KI-generiertes 30-Sekunden-Video nach diesem Script: …“
- „Hier ist das Storyboard (PDF), bau das Video danach“
- „Bei 0:42 zu lang, und nimm am Ende die Totale“

Ablauf: **Wo & woran (neues Projekt / fortsetzen / bestehende Premiere-Datei) → Fragebogen → Ablaufplan → Sichten / KI-Generierung → erster Schnitt (Vorschau + Premiere-Sequenz) → Feedbackrunden → Finalisieren & Export.**

## Skills
| Skill | Aufgabe |
|---|---|
| video-setup | Einrichtung, Systemcheck, Premiere-Verbindung, Kundenprofil-Ordner, Testlauf |
| kundenprofil | CI pro Kunde anlegen und pflegen (aus CI-Handbuch, Logo, Website) |
| video-briefing | Einstieg: Fragebogen (Videotyp, Material, Format, Ton …) → Briefing + automatischer Ablaufplan, Storyboard einlesen |
| video-sichten | Material analysieren (Transkript, Szenen, Kontaktbögen), Logbuch schreiben |
| video-schnitt | Schnittplan bauen, prüfen, Vorschau mit Timecode, Premiere-XML |
| ki-video | Script, Shotlist mit Stil-Bibel, Elemente, VO-Timing, Keyframe-Freigabe, Animatic, KI-Clips, Kosten (Higgsfield) |
| video-feedback | Feedback mit Timecode einarbeiten, neue Version, Protokoll |
| audio-feinschliff | Rauschen, Brummen, Stimme, Lautheit (EBU R128) – vor dem Schnitt |
| musik-schnitt | Beat-Erkennung, Schnitte auf den Takt, automatisches Ducking |
| effekt-szenen | Effekt-Szenen und Grafiken in After Effects bauen und per Dynamic Link in Premiere holen |
| motion-graphics | Bauchbinden, Titel, Kennzahlen, Endcards, Stichworte: Abstimmung per Vorlage, final als AE-Komp (Dynamic Link) |
| sounddesign | SFX-Bibliothek indexieren, Sounds an Schnitte und Grafiken setzen |
| farb-looks | Material vermessen, Looks vergleichen, Clips angleichen, eigene LUTs |
| untertitel | Untertitel aus dem Schnitt, angelegt in Premiere (Untertitelspur, Social-Stil per AE-MOGRT); Einbrennen nur für Vorschauen |
| reframing | 16:9 → 9:16 / 4:5 / 1:1 mit Gesichts- und Bewegungsverfolgung |
| referenz-analyse | Beispielvideo vermessen: Schnittrhythmus, Look, Palette, Lautheit, Sprechtempo |
| video-finalisieren | Lumetri, Pegel, AE-Dynamic-Links, Untertitel, Abgabeprüfung, Export in Premiere |
| video-lernen | KI-Schnitt mit finaler Fassung vergleichen, Regeln agenturweit oder pro Kunde lernen, Trends über Projekte |

## Prüf-Agent
Der Agent **schnitt-pruefer** kontrolliert jede neue Schnittversion unabhängig, bevor sie gezeigt wird, und die Abgabefassung vor dem Export.

## Ergänzende Plugins (optional)
- **Adobe**: Enhance Speech für schwierige Sprachaufnahmen, Adobe Stock als Ersatz für fehlende Szenen
- **Remotion**: aufwendige Motion Graphics (Infografiken, Logo-Animationen, Kinetic Type)

## Einrichtung (einmal pro Rechner)
In Claude sagen: **„Richte den Videoschnitt ein“** – der Setup-Skill prüft alles und hilft beim Installieren. Benötigt:
- Python 3.9+, FFmpeg, Pillow, numpy, faster-whisper (oder WhisperX)
- für Motion Graphics: Playwright + Chromium; fürs Reframing: OpenCV (`opencv-python<5`)
- optional: librosa (Beats), python-pptx, LibreOffice, poppler (Storyboards), yt-dlp (Referenzvideos)
- Adobe Premiere Pro + ein Community-Premiere-MCP (siehe `references/premiere-mcp.md`)
- Adobe After Effects + AE-MCP `@kumoproductions/mcp-aftereffects` (Node 24+) + AE-Panel des Premiere-MCP (`--install-after-effects-cep`), siehe `references/premiere-after-effects.md`
- für KI-Szenen: Higgsfield-Connector in Claude und ein Higgsfield-Konto mit Credits

Ohne Premiere-MCP funktioniert der Grobschnitt trotzdem: Die Sequenz wird als XML über Datei > Importieren geladen.

## Projektordner
Jedes Video bekommt immer dieselbe Struktur: `00 Material/` (Ausgangsmaterial, darin `00 Claude-Files/`, `01 AE-Importe/`, `02 KI-Videos/` …), `01 Projekt/` (nur Projektdateien, versioniert `_01`, `_02` …), `02 Export/` (Renderings), `03 Final/` (nur die Abgabe). Vorgefundene Ordner bringt `projekt.py ordnen` in diese Form (siehe `references/projektstruktur.md`). Rohmaterial wird nie verändert. Jede Schnittversion bleibt erhalten.

## Kundenprofile
Pro Kunde ein Profil (CI-Farben, Schriften, Logos, Look, Untertitelstil, Claim, No-Gos, gelernte Vorlieben) – am besten auf einem gemeinsamen Agentur-Laufwerk. Grafiken, Untertitel und Looks übernehmen die Werte automatisch. Anlegen: „Leg ein Kundenprofil für X an, hier ist das CI-Handbuch“. Je öfter für einen Kunden geschnitten wird, desto mehr lernt das Profil dazu.

## Skripte (für Technikinteressierte)
| Skript | Zweck |
|---|---|
| `scripts/doctor.py` | Systemcheck |
| `scripts/kundenprofil.py` | Kundenprofile: Ort, anlegen, zeigen, Farben aus Logo/PDF |
| `scripts/pruefung.py` | Qualitätsprüfung: Blitzer, Jump Cuts, Schwarzbild, Standbild, Lautheit, Untertitel, Schnitt-Kontaktbogen |
| `scripts/lernen.py` | Premiere-XML einlesen, mit KI-Schnitt vergleichen, Lernstatistik, gelernte Regeln |
| `scripts/projekt.py` | Projekte-Ordner, zuletzt bearbeitete Projekte, Status, Premiere-Dateien finden, Projekt anlegen (auch in bestehende .prproj), Ordner `ordnen` (mit `rueckgaengig`), nächste Projektversion (`version`) |
| `scripts/neues_projekt.py` | Projektordner-Struktur anlegen |
| `scripts/_ordner.py`, `scripts/_ordnen.py` | zentrale Ordnerstruktur; Umräumen vorgefundener Ordner mit Protokoll und Rückgängig |
| `scripts/briefing.py` | Fragebogen-Antworten speichern (mit Standardwerten je Videotyp), Ablaufplan erzeugen |
| `scripts/ki_shotlist.py` | KI-Shotlist: anlegen, prüfen, Freigabe-Kontaktbogen, Downloads mit Prompt-Protokoll, Kosten, Übergabe an den Schnitt |
| `scripts/analyse.py` | Transkript mit Wort-Zeiten, Szenenwechsel, Pausen, Standbilder, Kontaktbögen |
| `scripts/storyboard.py` | PDF/PPTX → Seitenbilder + Text |
| `scripts/schnittplan.py` | `pruefen`, `tabelle`, `vorschau` (MP4 mit Timecode, Looks, Ducking), `xml` (Premiere) |
| `scripts/audio.py` | Ton aufbereiten, Lautheit messen |
| `scripts/musik.py` | Tempo, Beats, Takte, Energie-Abschnitte |
| `scripts/grafik.py` | HTML-Animationen → ProRes 4444 mit Alpha (Vorlagen in `vorlagen/grafik/`) |
| `scripts/sounddesign.py` | SFX indexieren und automatisch setzen |
| `scripts/farbe.py` | Messen, Look-Vergleich, Angleichung, LUT-Generator (Plugin-Looks in `looks/`, Projekt-Looks in `00 Material/00 Claude-Files/looks/`) |
| `scripts/untertitel.py` | Untertitel aus Schnittplan + Wortzeiten, Einbrennen |
| `scripts/reframe.py` | Hochformat-Reframing mit Verfolgung |
| `scripts/referenz.py` | Referenzvideo laden und vermessen |
