#!/usr/bin/env python3
"""Legt einen neuen Videoprojekt-Ordner mit der Standardstruktur an.

Aufruf:  python neues_projekt.py <zielordner> ["Projektname"]
Bestehende Dateien werden nie überschrieben.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ORDNER = {
    "material": "Rohmaterial hier ablegen (Unterordner erlaubt). Wird nie verändert.",
    "musik": "Musik und Sounds (lizenzfrei bzw. lizenziert).",
    "grafik": "Logos, Bauchbinden, Standbilder.",
    "storyboard": "Storyboard (PDF/PPTX) und die daraus erzeugten Seitenbilder.",
    "generiert": "KI-generierte Bilder und Clips.",
    "aufbereitet": "Automatisch erzeugt: bereinigter Ton und Hochformat-Clips (gleiche Zeiten wie material/).",
    "referenz": "Referenzvideos – nur zur Analyse, nicht zum Verschneiden.",
    "sfx": "Soundeffekte (Unterordner nach Art: whoosh, pop, …), falls keine Agentur-Bibliothek genutzt wird.",
    "looks": "Projekteigene Looks (.cube).",
    "analyse": "Automatisch erzeugt: Logbücher pro Clip.",
    "schnittplan": "Schnittpläne v001.json, v002.json … (jede Version bleibt erhalten).",
    "vorschau": "Vorschau-MP4s mit Timecode für Feedback.",
    "export": "Premiere-XML und finale Exporte.",
}

BRIEFING = """# Briefing: {name}

Angelegt: {datum}

## Modus
<!-- footage | ki | gemischt -->

## Ziel & Zielgruppe

## Kanal & Format
<!-- z. B. Instagram Reel 9:16, YouTube 16:9, Website-Loop -->

## Länge

## Tonalität & Referenzen

## Pflichtinhalte
<!-- Logo, Claim, Produkt, Personen, Call-to-Action -->

## Musik & Sound

## Untertitel / Texte

## No-Gos

## Abgabe
<!-- Termin, Exportformat -->
"""

FEEDBACK = """# Feedback-Log: {name}

<!-- Pro Runde: Version, Datum, Anmerkungen mit Timecode, was umgesetzt wurde. -->
"""


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    ziel = Path(sys.argv[1]).expanduser().resolve()
    name = sys.argv[2] if len(sys.argv) > 2 else ziel.name
    ziel.mkdir(parents=True, exist_ok=True)
    for o, info in ORDNER.items():
        (ziel / o).mkdir(exist_ok=True)
        liesmich = ziel / o / "_LIESMICH.txt"
        if not liesmich.exists():
            liesmich.write_text(info + "\n", encoding="utf-8")
    for datei, inhalt in (("briefing.md", BRIEFING), ("feedback.md", FEEDBACK)):
        p = ziel / datei
        if not p.exists():
            p.write_text(inhalt.format(name=name, datum=date.today().isoformat()), encoding="utf-8")
    print(f"Projekt angelegt: {ziel}")


if __name__ == "__main__":
    main()
