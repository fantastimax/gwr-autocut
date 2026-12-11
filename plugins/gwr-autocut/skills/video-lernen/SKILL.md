---
name: video-lernen
description: >
  This skill should be used after a video is delivered, or when the user wants AutoCut to improve:
  "lern aus dem fertigen Schnitt", "vergleich die KI-Version mit der finalen Fassung", "was hat der Cutter
  geändert?", "Projekt ist abgegeben", "merk dir das für nächstes Mal", "werte unsere besten Videos aus",
  or when a Premiere XML of a final edit is provided for a GWR AutoCut project.
metadata:
  version: "0.8.2"
---

# Aus fertigen Projekten lernen

AutoCut wird besser, indem es mit dem vergleicht, was Menschen am Ende daraus gemacht haben. Gelernt wird auf zwei Ebenen: **agenturweit** (Handwerk, gilt für alle) und **pro Kunde** (Vorlieben im Kundenprofil).

## 1. Nach der Abgabe: KI-Schnitt vs. finale Fassung
1. Nutzer bitten, die finale Sequenz aus Premiere zu exportieren: Sequenz markieren > **Datei > Exportieren > Final Cut Pro XML**, in `00 Material/00 Claude-Files/premiere-xml/final.xml` speichern. Mit Premiere-Werkzeugen kann das auch per MCP geschehen.
2. Mit dem **ersten** KI-Schnittplan vergleichen (nicht mit der letzten Feedback-Version – sonst lernt man nur die letzten Korrekturen):
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/lernen.py vergleich "00 Material/00 Claude-Files/schnittplan/v001.json" "00 Material/00 Claude-Files/premiere-xml/final.xml"
   ```
   Ergebnis: `00 Material/00 Claude-Files/analyse/lernbericht_v001.md` – Länge, Rhythmus, gestrichene/neue Szenen, Trimm-Tendenzen, Regelvorschläge. Die Kennzahlen landen zusätzlich in der Agentur-Lernstatistik.
3. Bericht lesen und **verstehen, warum** geändert wurde: gestrichene Segmente mit Transkript/Logbuch abgleichen (Inhalt schwach? Versprecher übersehen? zu lang?), neue Segmente ansehen (welche Qualität hatte die KI übersehen?). Auch `00 Material/00 Claude-Files/feedback.md` heranziehen.
4. Dem Nutzer 2–5 konkrete Regeln vorschlagen und je Regel fragen: **für alle Projekte**, **nur für diesen Kunden** oder **verwerfen**.
5. Bestätigte Regeln festhalten:
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/lernen.py regel "Interviews: nach Satzende 0,2 s Luft lassen" --agentur --typ imagefilm --quelle "Imagefilm Schmitz"
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/lernen.py regel "Mag keine harten Musikschnitte, lieber ausblenden" --kunde baeckerei-schmitz
   ```
   Regeln konkret und prüfbar formulieren (Zahl, Situation, Handlung) – nicht „besser schneiden“.

## 2. Trends über viele Projekte
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/lernen.py statistik [--kunde …] [--typ reel]
```
Ab ca. 3 Vergleichen belastbar. Deutliche, wiederkehrende Abweichungen als Agenturregel vorschlagen.

## 3. Referenz-Bibliothek der besten Arbeiten
Gibt der Nutzer abgeschlossene Top-Videos (am besten mit XML): je Video `referenz-analyse` ausführen und die Kennzahlen (Ø Einstellungslänge, Tempo-Verlauf, Hook in den ersten Sekunden, Grafik- und Untertitelstil) pro Videotyp in `<Kundenprofile>/_agentur/referenzen.md` zusammenfassen. Diese Werte sind Zielwerte für künftige erste Schnitte desselben Typs.

## Gelernte Regeln anwenden
Vor jedem ersten Schnitt `lernen.py regeln --kunde <kürzel>` lesen (macht `video-schnitt` automatisch). Kundenregeln gehen vor Agenturregeln, Briefing geht vor beidem.
