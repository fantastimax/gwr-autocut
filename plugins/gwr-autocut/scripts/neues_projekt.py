#!/usr/bin/env python3
"""Legt einen Videoprojekt-Ordner mit der festen GWR-Struktur an.

    00 Material/  (00 Claude-Files, 01 AE-Importe, 02 KI-Videos …)
    01 Projekt/   nur Projektdateien, versioniert _01, _02 …
    02 Export/    gerenderte Videos
    03 Final/     ausschließlich die finale(n) Datei(en)

Aufruf:  python neues_projekt.py <zielordner> ["Projektname"] [--nicht-ordnen]
Liegt im Ordner schon etwas (Ausgangsmaterial, Projektdateien …), wird es sofort in die Struktur
verschoben – Material nach 00 Material, .prproj/.aep nach 01 Projekt (mit Protokoll, rückgängig machbar).
Bestehende Dateien werden nie überschrieben oder gelöscht.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import ORDNER, pfad  # noqa: E402

# Ordner, die immer angelegt werden (weitere Unterordner von 00 Material entstehen bei Bedarf)
IMMER = ["material", "projekt", "export", "final", "claude"]

LIESMICH = {
    "material": "Ausgangsmaterial – so wie geliefert (Unterordner erlaubt). Wird nie verändert.\n"
                "Von AutoCut verwaltete Unterordner: 00 Claude-Files, 01 AE-Importe, 02 KI-Videos, 03 KI-Bilder,\n"
                "04 KI-Audio, 05 Musik, 06 SFX, 07 Grafik, 08 Aufbereitet, 09 Storyboard, 10 Referenz.",
    "projekt": "Nur Projektdateien (.prproj, .aep), versioniert mit _01, _02 … am Ende. Nie eine Version überschreiben.",
    "export": "Gerenderte Videos: Vorschauen (vNNN_vorschau.mp4) und Zwischenstände.",
    "final": "Ausschließlich die finale(n) Datei(en) für die Abgabe.",
    "claude": "Arbeitsdateien von Claude: Briefing, Ablauf, Feedback, Schnittpläne, Analysen, XML, Untertitel.",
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
    argumente = [a for a in sys.argv[1:] if not a.startswith("--")]
    name = argumente[1] if len(argumente) > 1 else ziel.name
    ziel.mkdir(parents=True, exist_ok=True)
    for o in IMMER:
        p = ziel / ORDNER[o]
        p.mkdir(parents=True, exist_ok=True)
    # Erklärung nur in 00 Claude-Files – die Hauptordner bleiben frei von Fremddateien
    liesmich = pfad(ziel, "claude") / "_STRUKTUR.txt"
    if not liesmich.exists():
        liesmich.write_text("\n\n".join(f"{ORDNER[k]}: {t}" for k, t in LIESMICH.items()) + "\n", encoding="utf-8")
    for datei, inhalt in (("briefing_md", BRIEFING), ("feedback", FEEDBACK)):
        p = pfad(ziel, datei)
        if not p.exists():
            p.write_text(inhalt.format(name=name, datum=date.today().isoformat()), encoding="utf-8")
    print(f"Projekt angelegt: {ziel}")
    fremd = [k.name for k in ziel.iterdir() if not k.name.startswith(".")
             and k.name not in {Path(ORDNER[h]).name for h in ("material", "projekt", "export", "final")}]
    if fremd and "--nicht-ordnen" not in sys.argv:
        # Vorhandenes Material gehört nach 00 Material – nicht auf der Hauptebene liegen lassen
        from _ordnen import befehl_ordnen
        print("\nVorhandene Dateien werden in die Struktur verschoben:")
        befehl_ordnen(ziel, ausfuehren=True, umbenennen=True, als_json=False)


if __name__ == "__main__":
    main()
