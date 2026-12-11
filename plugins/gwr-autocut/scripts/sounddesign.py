#!/usr/bin/env python3
"""Sounddesign: SFX-Bibliothek indexieren und Sounds automatisch an Schnitte und Grafiken setzen.

  python sounddesign.py index <sfx-ordner>
      Erstellt <ordner>/sfx_index.json: Kategorie (aus Ordner-/Dateinamen), Dauer, Zeitpunkt des
      lautesten Moments ("treffer") – damit der Höhepunkt eines Whooshs genau auf dem Schnitt liegt.
  python sounddesign.py vorschlag <plan.json> --bibliothek <sfx-ordner> [--stil dezent|social]
                       [--pegel -16] [-o schnittplan/vNNN.json]
      Schreibt eine neue Planversion mit SFX-Einträgen (Tonspur 4) und listet sie auf.

Kategorien: whoosh, pop, klick, treffer, riser, ding, glitch, swipe, atmo, sonstiges.
Regeln:
  dezent  Pop/Klick beim Erscheinen von Grafiken & Titeln, Whoosh nur in Endcard/Titel und an Szenenblöcken
  social  zusätzlich Whoosh/Swipe an Schnitten zwischen verschiedenen Clips (mind. 1,5 s Abstand), Pop bei jedem Stichwort
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _gemeinsam import AUDIO_ENDUNGEN, brauche, fehler, ffprobe, mediendateien, speichere_json, zeitcode  # noqa: E402
from schnittplan import Plan  # noqa: E402

KATEGORIEN = {
    "whoosh": r"whoosh|swoosh|woosh|zisch|fly ?by|pass ?by|transition|übergang",
    "swipe": r"swipe|slide|wisch",
    "pop": r"pop|bubble|blop|plopp?",
    "klick": r"click|klick|tick|tap|ui",
    "treffer": r"hit|impact|boom|punch|thud|schlag|bass ?drop",
    "riser": r"riser|rise|build|uplifter|anstieg",
    "ding": r"ding|chime|bell|glocke|notification|success",
    "glitch": r"glitch|stutter|digital|error",
    "atmo": r"atmo|ambience|ambient|room|raum|wind|regen|rain",
}


def kategorie(pfad: Path) -> str:
    text = " ".join(pfad.parts[-3:]).lower()
    for k, muster in KATEGORIEN.items():
        if re.search(muster, text):
            return k
    return "sonstiges"


def treffer_zeit(pfad: Path) -> float:
    try:
        import numpy as np
    except ImportError:
        return 0.0
    roh = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(pfad), "-ac", "1", "-ar",
                          "8000", "-f", "s16le", "-"], capture_output=True).stdout
    y = np.frombuffer(roh, dtype=np.int16).astype(np.float32)
    if len(y) < 80:
        return 0.0
    fenster = 80  # 10 ms
    rms = np.sqrt(np.convolve(y ** 2, np.ones(fenster) / fenster, mode="valid"))
    return round(float(np.argmax(rms)) / 8000, 3)


def befehl_index(ordner: Path) -> None:
    brauche("ffmpeg")
    dateien = mediendateien(ordner, AUDIO_ENDUNGEN)
    if not dateien:
        fehler(f"Keine Audiodateien in {ordner}")
    eintraege = []
    for d in dateien:
        m = ffprobe(d)
        eintraege.append({"datei": str(d.relative_to(ordner)), "kategorie": kategorie(d),
                          "dauer": m["dauer"], "treffer": treffer_zeit(d)})
    speichere_json(ordner / "sfx_index.json", eintraege)
    zaehl = {}
    for e in eintraege:
        zaehl[e["kategorie"]] = zaehl.get(e["kategorie"], 0) + 1
    print(f"{len(eintraege)} Sounds indexiert: " + ", ".join(f"{k} {v}" for k, v in sorted(zaehl.items())))


class Auswahl:
    def __init__(self, ordner: Path):
        idx = ordner / "sfx_index.json"
        if not idx.exists():
            befehl_index(ordner)
        self.ordner = ordner
        self.eintraege = json.loads(idx.read_text(encoding="utf-8"))
        self.zaehler: dict[str, int] = {}

    def nimm(self, *kategorien: str) -> dict | None:
        for k in kategorien:
            kandidaten = [e for e in self.eintraege if e["kategorie"] == k]
            if kandidaten:
                n = self.zaehler.get(k, 0)
                self.zaehler[k] = n + 1
                return kandidaten[n % len(kandidaten)]  # abwechseln statt immer derselbe Sound
        return None


def ist_grafik(e: dict) -> bool:
    q = (e.get("quelle") or "").lower()
    return q.startswith(("grafik/", "00 Material/07 Grafik/", "00 Material/01 AE-Importe/")) or q.endswith((".png", ".webm")) or "titel" in q or "bauchbinde" in q


def befehl_vorschlag(plan: Plan, bibliothek: Path, stil: str, pegel: float, ziel: Path | None) -> None:
    auswahl = Auswahl(bibliothek.resolve())
    projekt = plan.projekt
    try:
        rel_basis = bibliothek.resolve().relative_to(projekt)
    except ValueError:
        rel_basis = bibliothek.resolve()
    neue: list[dict] = []
    letzte = -10.0

    def setze(zeit: float, sound: dict | None, grund: str, extra_db: float = 0) -> None:
        nonlocal letzte
        if not sound:
            return
        start = max(0.0, zeit - sound["treffer"])
        neue.append({"id": f"sfx{len(neue) + 1:02d}", "quelle": str(Path(rel_basis) / sound["datei"]),
                     "in": round(max(0.0, sound["treffer"] - zeit), 3) if zeit < sound["treffer"] else 0,
                     "start": round(start, 3), "pegel_db": pegel + extra_db, "spur": 4, "grund": grund})
        letzte = zeit

    # 1) Grafiken & Titel erscheinen
    for u in plan.ueber:
        if ist_grafik(u):
            setze(u["tl_start"] + 0.08, auswahl.nimm("pop", "klick", "swipe"), f"Grafik {u['id']} erscheint")
    # 2) Schnitte
    for vorher, nachher in zip(plan.haupt, plan.haupt[1:]):
        t = nachher["tl_start"]
        wechsel = vorher.get("quelle") != nachher.get("quelle")
        if ist_grafik(nachher) or nachher.get("platzhalter"):
            setze(t, auswahl.nimm("whoosh", "swipe"), f"Übergang zu {nachher['id']}")
        elif stil == "social" and wechsel and t - letzte >= 1.5:
            setze(t, auswahl.nimm("whoosh", "swipe", "glitch"), f"Schnitt {vorher['id']}→{nachher['id']}", -3)
    neue.sort(key=lambda x: x["start"])
    for i, n in enumerate(neue, 1):
        n["id"] = f"sfx{i:02d}"

    daten = dict(plan.daten)
    daten["ton"] = [t for t in daten.get("ton", []) if not str(t.get("id", "")).startswith("sfx")] + neue
    daten["version"] = int(daten.get("version", 1)) + 1
    daten["notizen"] = (daten.get("notizen", "") + f" | v{daten['version']}: {len(neue)} SFX ({stil}).").strip(" |")
    if not ziel:
        ziel = plan.pfad.parent / f"v{daten['version']:03d}.json"
    speichere_json(ziel, daten)
    print(f"{len(neue)} Sounds gesetzt → {ziel}")
    for n in neue:
        print(f"  {zeitcode(n['start'])}  {Path(n['quelle']).name:30}  {n['grund']}")


def main() -> None:
    p = argparse.ArgumentParser(description="Sounddesign")
    sub = p.add_subparsers(dest="befehl", required=True)
    i = sub.add_parser("index")
    i.add_argument("ordner", type=Path)
    v = sub.add_parser("vorschlag")
    v.add_argument("plan", type=Path)
    v.add_argument("--bibliothek", type=Path, required=True)
    v.add_argument("--stil", choices=["dezent", "social"], default="dezent")
    v.add_argument("--pegel", type=float, default=-16)
    v.add_argument("--projekt", type=Path)
    v.add_argument("-o", "--ausgabe", type=Path)
    a = p.parse_args()
    if a.befehl == "index":
        befehl_index(a.ordner.resolve())
    else:
        befehl_vorschlag(Plan(a.plan, a.projekt), a.bibliothek, a.stil, a.pegel, a.ausgabe)


if __name__ == "__main__":
    main()
