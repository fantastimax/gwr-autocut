# Schnittregeln

Handwerkliche Regeln, die bei jedem Schnitt gelten. Projektspezifische Wünsche aus dem Briefing gehen vor.

## Sprache & Versprecher (Talking Head, Interview, Podcast)
- Arbeite mit `woerter.tsv` (Wort-Zeitstempel), nicht nur mit dem Segment-Transkript.
- **Raus:** Füllwörter (äh, ähm, öhm), Wortwiederholungen, abgebrochene Sätze, Neuansätze („…also nein, nochmal:“), Räuspern, lange Denkpausen.
- **Bei mehreren Takes desselben Satzes:** den letzten vollständigen Take nehmen – es sei denn, ein früherer ist hörbar besser betont. Im `grund` vermerken.
- **Schnittpunkte:** `in` ca. 0,05–0,10 s vor Wortbeginn, `out` ca. 0,10–0,15 s nach Wortende. Nie mitten ins Wort (`pruefen` warnt).
- **Pausen:** natürliche Atempausen (0,2–0,4 s) stehen lassen. Pausen über 0,6 s kürzen, außer sie sind dramaturgisch gewollt. Nicht jede Mikropause schneiden – sonst klingt es gehetzt.
- Bedeutung nie verfälschen: keine Sätze so zusammensetzen, dass eine Aussage entsteht, die so nicht gemeint war.
- Unsicher, ob etwas ein Versprecher oder Stilmittel ist? Drinlassen und in `notizen` erwähnen.

## Highlights finden (Podcast, Interview, Event)
- Erst das komplette Transkript lesen, dann Kandidaten mit Zeitbereich und Begründung sammeln (Lacher, Pointe, starke These, emotionale Reaktion, überraschende Info).
- Kontext prüfen: Versteht man den Clip ohne das Davor? Wenn nicht, Setup-Satz mitnehmen oder verwerfen.
- Lacher im Transkript sind oft unsichtbar → auf Stille-Lücken, Überlappungen und Reaktionswörter („haha“, „nein!“, „krass“) achten und im Kontaktbogen Mimik prüfen.
- Kandidaten als Liste vorschlagen und priorisieren, bevor geschnitten wird (außer der Nutzer will direkt Ergebnisse).

## Bild (Vlog, Imagefilm, B-Roll)
- Technisch Unbrauchbares nicht verwenden: unscharf, stark verwackelt, über-/unterbelichtet, Objektiv verdeckt (im Logbuch markiert).
- Einstellungsgrößen variieren (Totale → Halbnahe → Nah/Detail). Nicht zwei fast gleiche Einstellungen hintereinander (Jump Cut), außer bewusst als Stilmittel.
- Schnitt in der Bewegung oder am Ende einer Bewegung, nicht kurz bevor etwas passiert.
- B-Roll illustriert, was gesagt wird – zeitlich leicht vor oder auf dem Stichwort.
- Typische Längen: B-Roll 1,5–4 s, Detail 1–2 s, Totale/Establishing 2–4 s. Social-Formate schneller.
- Hochformat (9:16): Motiv muss im mittleren Drittel stehen; Querformat-Material nur nutzen, wenn ein Ausschnitt funktioniert (im `grund` vermerken).

## Dramaturgie
- Hook in den ersten 1–3 Sekunden (Social) bzw. klarer Einstieg (Imagefilm).
- Bogen: Einstieg → Aufbau → Höhepunkt → Abschluss/Call-to-Action.
- Musik: Schnitte auf Beats oder Phrasenwechsel legen, wenn Musik den Takt vorgibt. Musik unter Sprache bei −18 bis −24 dB, ohne Sprache −10 bis −14 dB.
- Länge aus dem Briefing einhalten (±10 %). Lieber kürzer.

## Selbstkontrolle vor jeder Abgabe
1. `pruefen` ohne Fehler und Wort-Warnungen.
2. Tabelle (`vNNN.md`) lesen: Ergibt der gesprochene Text hintereinander gelesen Sinn?
3. Vorschau erzeugen und an Schnittstellen Standbilder ziehen (ffmpeg `-ss`), um Bildsprünge zu prüfen.
4. Länge mit Briefing abgleichen.
