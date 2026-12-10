#!/usr/bin/env python3
"""Kundenprofile verwalten (CI für Videos: Farben, Schriften, Logos, Look, Untertitel, Vorlieben).

  python kundenprofil.py ort [--setzen "/Pfad/zum/Agentur-Laufwerk/Kundenprofile"]
  python kundenprofil.py liste
  python kundenprofil.py anlegen "Bäckerei Schmitz"
  python kundenprofil.py zeigen <kunde>
  python kundenprofil.py farben <bild|pdf> [--anzahl 6]   Palette aus Logo, CI-Handbuch oder Screenshot

Ein Profil ist ein Ordner:
  <kunde>/profil.json   maschinenlesbare Werte (wird von Grafik, Untertitel und Look genutzt)
  <kunde>/profil.md     CI-Regeln in Worten, Tonalität, No-Gos, gelernte Vorlieben aus Feedbackrunden
  <kunde>/logo/  fonts/  looks/  vorlagen/  referenzen/
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _gemeinsam import fehler  # noqa: E402
from _kunden import KONFIG, kuerzel, kunde_pfad, profil_ordner  # noqa: E402

VORLAGE_JSON = {
    "name": "",
    "stand": "",
    "farben": {"akzent": None, "text": "#FFFFFF", "flaeche": "#111111", "weitere": []},
    "schriften": {"titel": None, "text": None, "dateien": []},
    "logo": {"auf_dunkel": None, "auf_hell": None},
    "look": None,
    "untertitel": {"stil": "klassisch", "gross": False, "hervorheben": False, "position": "unten",
                   "farbe": "#FFFFFF", "akzent": None},
    "grafik": {"bauchbinde_position": "links", "endcard_claim": None, "url": None},
    "ton": {"lautheit_lufs": -14, "musikstil": None},
    "formate": [],
}

VORLAGE_MD = """# Kundenprofil: {name}

Stand: {datum}

## CI-Regeln
<!-- Quelle (CI-Handbuch, Website, Kundenvorgabe) und wichtigste Regeln: Logo-Schutzzone, Mindestgröße,
     erlaubte Farbkombinationen, Schriften für Video, Tonalität -->

## Tonalität & Bildsprache

## Pflicht bei jedem Video
<!-- z. B. Logo am Ende, Pflichttext, Disclaimer, Untertitel immer an -->

## No-Gos

## Gelernte Vorlieben
<!-- Nach Feedbackrunden ergänzen: "mag keine schnellen Schnitte", "Musik immer ruhig", … (mit Datum) -->

## Bisherige Projekte
"""


def befehl_ort(setzen: str | None) -> None:
    if setzen:
        KONFIG.parent.mkdir(parents=True, exist_ok=True)
        daten = json.loads(KONFIG.read_text(encoding="utf-8")) if KONFIG.exists() else {}
        daten["kundenprofile"] = str(Path(setzen).expanduser())
        KONFIG.write_text(json.dumps(daten, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Kundenprofile liegen jetzt in: {daten['kundenprofile']}  (gespeichert in {KONFIG})")
    else:
        ordner = profil_ordner()
        print(f"{ordner}  ({'vorhanden' if ordner.exists() else 'existiert noch nicht'})")


def befehl_liste() -> None:
    ordner = profil_ordner()
    profile = sorted(p.parent for p in ordner.glob("*/profil.json")) if ordner.exists() else []
    if not profile:
        print(f"Keine Kundenprofile in {ordner}")
        return
    for p in profile:
        d = json.loads((p / "profil.json").read_text(encoding="utf-8"))
        luecken = [k for k, v in (("Akzentfarbe", d.get("farben", {}).get("akzent")),
                                  ("Schrift", d.get("schriften", {}).get("titel")),
                                  ("Logo", d.get("logo", {}).get("auf_dunkel") or d.get("logo", {}).get("auf_hell"))) if not v]
        print(f"{p.name:28} {d.get('name', ''):30} {'unvollständig: ' + ', '.join(luecken) if luecken else 'vollständig'}")


def befehl_anlegen(name: str) -> None:
    ziel = profil_ordner() / kuerzel(name)
    if (ziel / "profil.json").exists():
        print(f"Profil existiert schon: {ziel}")
        return
    for unter in ("logo", "fonts", "looks", "vorlagen", "referenzen"):
        (ziel / unter).mkdir(parents=True, exist_ok=True)
    d = json.loads(json.dumps(VORLAGE_JSON))
    d["name"], d["stand"] = name, date.today().isoformat()
    (ziel / "profil.json").write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    (ziel / "profil.md").write_text(VORLAGE_MD.format(name=name, datum=date.today().isoformat()), encoding="utf-8")
    print(f"Profil angelegt: {ziel}")


def befehl_zeigen(kunde: str) -> None:
    p = kunde_pfad(kunde)
    if not p:
        fehler(f"Kein Profil '{kunde}' in {profil_ordner()}")
    print((p / "profil.json").read_text(encoding="utf-8"))
    print("\n" + (p / "profil.md").read_text(encoding="utf-8") if (p / "profil.md").exists() else "")
    for unter in ("logo", "fonts", "looks", "vorlagen"):
        dateien = sorted(x.name for x in (p / unter).glob("*") if x.is_file()) if (p / unter).exists() else []
        print(f"{unter}/: {', '.join(dateien) or '–'}")


def befehl_farben(quelle: Path, anzahl: int) -> None:
    from PIL import Image
    bilder = []
    with tempfile.TemporaryDirectory() as tmp:
        if quelle.suffix.lower() == ".pdf":
            subprocess.run(["pdftoppm", "-png", "-r", "40", "-l", "12", str(quelle), str(Path(tmp) / "s")], check=True)
            bilder = [Image.open(b).convert("RGBA") for b in sorted(Path(tmp).glob("s*.png"))]
        else:
            bilder = [Image.open(quelle).convert("RGBA")]
        pixel = []
        for b in bilder:
            b.thumbnail((300, 300))
            daten = b.get_flattened_data() if hasattr(b, "get_flattened_data") else b.getdata()
        for r, g, bl, a in daten:
                if a < 128:
                    continue  # transparente Logo-Flächen ignorieren
                pixel.append((r, g, bl))
    if not pixel:
        fehler("Keine Farben gefunden.")
    bild = Image.new("RGB", (len(pixel), 1))
    bild.putdata(pixel)
    q = bild.quantize(colors=anzahl + 2, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    gesamt = len(pixel)
    print("Farben nach Anteil (Weiß/Schwarz/Grau = meist Hintergrund oder Text):")
    for anteil, idx in sorted(q.getcolors(), reverse=True)[: anzahl + 2]:
        r, g, b = pal[idx * 3: idx * 3 + 3]
        grau = max(r, g, b) - min(r, g, b) < 18
        print(f"  #{r:02X}{g:02X}{b:02X}  {100 * anteil / gesamt:5.1f} %{'  (neutral)' if grau else ''}")


def main() -> None:
    p = argparse.ArgumentParser(description="Kundenprofile")
    sub = p.add_subparsers(dest="befehl", required=True)
    o = sub.add_parser("ort")
    o.add_argument("--setzen")
    sub.add_parser("liste")
    a = sub.add_parser("anlegen")
    a.add_argument("name")
    z = sub.add_parser("zeigen")
    z.add_argument("kunde")
    f = sub.add_parser("farben")
    f.add_argument("quelle", type=Path)
    f.add_argument("--anzahl", type=int, default=6)
    args = p.parse_args()
    {"ort": lambda: befehl_ort(args.setzen), "liste": befehl_liste, "anlegen": lambda: befehl_anlegen(args.name),
     "zeigen": lambda: befehl_zeigen(args.kunde), "farben": lambda: befehl_farben(args.quelle, args.anzahl)}[args.befehl]()


if __name__ == "__main__":
    main()
