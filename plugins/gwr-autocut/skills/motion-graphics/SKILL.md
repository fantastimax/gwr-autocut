---
name: motion-graphics
description: "This skill should be used when animated graphics are needed: \"Bauchbinde\", \"animierter Titel\", \"Kennzahl einblenden\", \"Endcard\", \"Motion Graphics\", \"Text-Animation\", \"Callout/Stichwort einblenden\", \"Grafik wie im Referenzvideo\", or when the cut plan has markers for lower thirds or titles.\n"
metadata:
  version: "0.6.0"
---

# Motion Graphics

Grafiken werden als HTML-Animation gebaut und zu Videos **mit Transparenz** gerendert (ProRes 4444 `.mov`). Sie landen in `grafik/` und kommen als Überlagerung (V2/V3) in den Schnittplan – in Premiere sind sie normale Clips auf einer oberen Spur.

## Vorlagen
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/grafik.py vorlagen
```
bauchbinde · titel · kennzahl · endcard · stichwort. Mit `--kunde <kürzel>` kommen Farben, Schriften (inkl. eingebetteter Schriftdateien), Logo, Claim und URL automatisch aus dem Kundenprofil; Angaben in `--daten` überschreiben sie.

## Ablauf
1. Bedarf sammeln: Marker im Schnittplan, Briefing (Namen, Claims, Zahlen), Referenz-Analyse.
2. Texte exakt übernehmen, Namen/Funktionen/Zahlen vor dem Rendern bestätigen lassen.
3. Erst ein **Standbild** zur Abstimmung:
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/grafik.py standbild bauchbinde --kunde baeckerei-schmitz --zeit 1.5 -o grafik/test.png \
     --hintergrund "#444" --daten '{"name":"Peter Schmitz","titel":"Bäckermeister"}'
   ```
   Bild ansehen, dem Nutzer zeigen, anpassen.
4. Rendern (Format = Sequenzformat, Hochformat: `--breite 1080 --hoehe 1920`):
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/grafik.py render bauchbinde --kunde baeckerei-schmitz -o grafik/bb_schmitz.mov --dauer 4 --daten '{…}'
   ```
5. In den Schnittplan als Überlagerung, bevorzugt mit `an` am passenden Segment:
   `{"id": "g01", "quelle": "grafik/bb_schmitz.mov", "in": 0, "out": 4, "an": "s02", "versatz": 0.8, "spur": 3}`
6. Vorschau erzeugen und an der Stelle ein Standbild prüfen.

## Eigene Grafiken (wenn keine Vorlage passt)
Neue HTML-Datei in `grafik/vorlagen/` des Projekts schreiben (Vorlagen im Plugin unter `vorlagen/grafik/` als Muster lesen). Regeln:
- Ganze Fläche = Videobild, Hintergrund transparent, Größen in `vh/vw` (funktioniert in 16:9 und 9:16).
- Animation **deterministisch**: `window.setzeZeit = t => {…}` berechnet den Zustand nur aus `t` (Sekunden); kein `setTimeout`, kein `requestAnimationFrame`, keine Zufallswerte ohne festen Seed. CSS-Animationen gehen auch (werden pro Frame gesetzt).
- Daten über `window.DATEN`, Länge über `window.DAUER`; Ein- und Ausblendung innerhalb der Dauer.
- Schriften: Systemschriften oder lokal eingebundene Dateien (`@font-face` mit relativem Pfad).
Für Logos/Bilder Pfade in die Daten geben – sie werden automatisch eingebunden.

## Aufwendige Animationen: Remotion
Für alles, was über die Vorlagen hinausgeht – animierte Infografiken und Diagramme, Karten, Logo-Animationen, Kinetic Typography, Partikel, 3D, ganze Erklär-Sequenzen – Remotion nutzen, falls das Remotion-Plugin installiert ist (zuerst dessen Skill `remotion-best-practices` lesen; Erstellen mit `remotion-create`, Vorschau mit `remotion-studio`, Export mit `remotion-render`).
- Projekt unter `grafik/remotion/` anlegen; Kunden-CI (Farben, Schriften, Logo) aus dem Kundenprofil übernehmen.
- Format und fps = Sequenz. Overlay-Grafiken **mit Transparenz** rendern (ProRes 4444 mit Alpha, `.mov`); Vollbild-Sequenzen als normales MP4.
- Ergebnis nach `grafik/` und wie jede Grafik als Überlagerung (`an`/`versatz`) oder Hauptspur-Segment in den Schnittplan.
- Faustregel: Vorlage reicht → `grafik.py` (schneller); eigene Bewegungsidee oder Daten → Remotion.

## Gestaltung
- Weniger ist mehr: Grafiken stützen die Aussage, sie konkurrieren nicht mit dem Bild.
- Bauchbinde beim ersten Auftritt einer Person, 3–5 s. Titel 2–4 s. Kennzahl 3 s.
- Safe Zones: im Hochformat oben/unten ~13 % frei lassen (App-Oberfläche).
- Bewährte, kundenspezifische Grafik-Vorlagen in `<kundenprofil>/vorlagen/` ablegen und in `profil.md` vermerken.
