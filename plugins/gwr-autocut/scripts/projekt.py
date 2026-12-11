#!/usr/bin/env python3
"""Projekte finden, anlegen und fortsetzen – die Grundlage für die erste Frage „Wo und woran arbeiten wir?“.

  python projekt.py basis [--setzen "/Pfad/zu/Videoprojekte"]
        Standard-Ordner, in dem neue Projekte angelegt und bestehende gesucht werden.
  python projekt.py liste [--basis PFAD] [--anzahl 6]
        Zuletzt bearbeitete AutoCut-Projekte mit Kunde, Typ, letzter Schnittversion und nächstem Schritt.
  python projekt.py status <projekt>
        Stand eines Projekts: Briefing, Versionen, offene Schritte aus ablauf.md, letzte Feedbackrunde.
  python projekt.py premiere-suchen [ORDNER] [--anzahl 8]
        Premiere-Projektdateien (.prproj) im Ordner (rekursiv), neueste zuerst.
  python projekt.py anlegen <zielordner> ["Name"] [--premiere DATEI.prproj] [--material ORDNER]
        Neues Projekt mit der festen Struktur (00 Material · 01 Projekt · 02 Export · 03 Final) anlegen.
        --premiere: bestehende Premiere-Datei (wird beim Ordnen nach 01 Projekt gebracht),
        --material: Ausgangsmaterial von außerhalb wird nach 00 Material VERSCHOBEN (mit Protokoll, rückgängig machbar).
  python projekt.py ordnen <projektordner> [--ausfuehren] [--ohne-umbenennen]
        Bringt einen vorgefundenen Ordner in die feste Struktur. Ohne --ausfuehren nur der Plan (nichts passiert).
  python projekt.py rueckgaengig <protokoll.json>
        Macht ein Ordnen anhand seines Protokolls rückgängig.
  python projekt.py version <projektordner> [--art prproj|aep] [--name STAMM]
        Nächster freier Dateiname für eine neue Projektversion in 01 Projekt (z. B. Name_03.prproj).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _gemeinsam import fehler, lade_json, speichere_json  # noqa: E402
from _ordner import naechste_version, stamm_name, versionen  # noqa: E402
from _ordner import ist_projekt as struktur_ist_projekt, pfad as struktur_pfad  # noqa: E402
from _ordnen import Planer, befehl_ordnen, befehl_rueckgaengig  # noqa: E402
from _kunden import KONFIG  # noqa: E402

HIER = Path(__file__).resolve().parent
MARKER = ("briefing.json", "ablauf.md", "schnittplan")
IGNORIEREN = {"material", "analyse", "aufbereitet", "generiert", "vorschau", "export", "node_modules", ".git",
              "00 Material", "01 Projekt", "02 Export", "03 Final"}


def konfig() -> dict:
    if KONFIG.exists():
        try:
            return json.loads(KONFIG.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def basis_ordner() -> Path | None:
    p = konfig().get("projekte_basis")
    return Path(p).expanduser() if p else None


def ist_projekt(p: Path) -> bool:
    return struktur_ist_projekt(p) or (p / "briefing.json").exists() or \
        ((p / "schnittplan").is_dir() and (p / "material").is_dir())   # alte Struktur (vor 0.8)


def datei(p: Path, name: str) -> Path:
    """Struktur-Datei bzw. -Ordner; fällt bei alten Projekten auf die frühere Lage zurück."""
    neu = struktur_pfad(p, name)
    alt = {"briefing_json": "briefing.json", "ablauf": "ablauf.md", "feedback": "feedback.md",
           "schnittplan": "schnittplan", "shotlist": "generiert/shotlist.json", "export": "vorschau"}.get(name)
    return neu if neu.exists() or not alt or not (p / alt).exists() else p / alt


def projekte_finden(basis: Path, tiefe: int = 3) -> list[Path]:
    gefunden, stapel = [], [(basis, 0)]
    while stapel:
        ordner, t = stapel.pop()
        try:
            kinder = [k for k in ordner.iterdir() if k.is_dir() and not k.name.startswith(".")]
        except OSError:
            continue
        if ist_projekt(ordner):
            gefunden.append(ordner)
            continue
        if t < tiefe:
            stapel += [(k, t + 1) for k in kinder if k.name not in IGNORIEREN]
    return gefunden


def letzte_aenderung(p: Path) -> float:
    zeiten = [p.stat().st_mtime]
    for unter in ("briefing_json", "ablauf", "feedback", "schnittplan", "export", "shotlist"):
        q = datei(p, unter)
        if q.exists():
            zeiten.append(q.stat().st_mtime)
            if q.is_dir():
                zeiten += [x.stat().st_mtime for x in q.glob("*")]
    return max(zeiten)


def stand(p: Path) -> dict:
    b = lade_json(datei(p, "briefing_json")) if datei(p, "briefing_json").exists() else {}
    plaene = sorted(datei(p, "schnittplan").glob("*.json")) if datei(p, "schnittplan").exists() else []
    offen, erledigt, naechster = 0, 0, None
    if datei(p, "ablauf").exists():
        for z in datei(p, "ablauf").read_text(encoding="utf-8").splitlines():
            if z.startswith("|") and z.rstrip().endswith("☐ |"):
                offen += 1
                if naechster is None:
                    teile = [t.strip() for t in z.strip("|").split("|")]
                    naechster = f"{teile[1]} ({teile[2]})" if len(teile) > 2 else teile[1]
            elif z.startswith("|") and ("☑ |" in z or "✔ |" in z):
                erledigt += 1
    runden = 0
    if datei(p, "feedback").exists():
        runden = sum(1 for z in datei(p, "feedback").read_text(encoding="utf-8").splitlines() if z.startswith("## Runde"))
    return {"name": b.get("projekt") or p.name, "pfad": str(p), "kunde": b.get("kunde"), "typ": b.get("videotyp"),
            "material": b.get("material"), "premiere_projekt": b.get("premiere_projekt"),
            "letzter_plan": plaene[-1].name if plaene else None, "plaene": len(plaene),
            "schritte_offen": offen, "schritte_erledigt": erledigt, "naechster_schritt": naechster,
            "feedbackrunden": runden,
            "projektdateien": [f.name for _, f in versionen(p, ".prproj") + versionen(p, ".aep")],
            "struktur": "ok" if struktur_ist_projekt(p) else "alt – 'projekt.py ordnen' ausführen", "geaendert": time.strftime("%d.%m.%Y %H:%M", time.localtime(letzte_aenderung(p)))}


def befehl_basis(setzen: str | None) -> None:
    if setzen:
        ziel = Path(setzen).expanduser()
        if not ziel.exists():
            fehler(f"Ordner existiert nicht: {ziel}")
        d = konfig()
        d["projekte_basis"] = str(ziel)
        KONFIG.parent.mkdir(parents=True, exist_ok=True)
        KONFIG.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Projekte-Ordner gesetzt: {ziel}")
    else:
        b = basis_ordner()
        print(b if b else "Noch kein Projekte-Ordner gesetzt (projekt.py basis --setzen \"…\").")


def befehl_liste(basis: Path | None, anzahl: int, als_json: bool) -> None:
    basis = basis or basis_ordner()
    if not basis or not basis.exists():
        fehler("Kein Projekte-Ordner bekannt. Mit --basis angeben oder 'projekt.py basis --setzen …'.")
    projekte = sorted(projekte_finden(basis), key=letzte_aenderung, reverse=True)[:anzahl]
    daten = [stand(p) for p in projekte]
    if als_json:
        print(json.dumps(daten, indent=2, ensure_ascii=False))
        return
    if not daten:
        print(f"Keine AutoCut-Projekte in {basis}")
        return
    for d in daten:
        print(f"• {d['name']}  [{d['kunde'] or '–'} · {d['typ'] or '–'}]  geändert {d['geaendert']}\n"
              f"    {d['pfad']}\n    Stand: {d['letzter_plan'] or 'noch kein Schnitt'} · "
              f"{d['schritte_erledigt']} erledigt / {d['schritte_offen']} offen"
              f"{' · nächster Schritt: ' + d['naechster_schritt'] if d['naechster_schritt'] else ''}")


def befehl_status(p: Path) -> None:
    if not ist_projekt(p):
        fehler(f"Kein AutoCut-Projekt: {p}")
    d = stand(p)
    pl = Planer(p, True)
    pl.planen()
    if d["struktur"] == "ok" and pl.zuege:
        d["struktur"] = f"{len(pl.zuege)} Datei(en)/Ordner liegen falsch – 'projekt.py ordnen' zeigt den Plan"
    for k, v in d.items():
        print(f"{k:18} {v}")


def befehl_premiere_suchen(ordner: Path, anzahl: int) -> None:
    if not ordner.exists():
        fehler(f"Ordner nicht gefunden: {ordner}")
    dateien = [f for f in ordner.rglob("*.prproj")
               if "Auto-Save" not in f.parts and "Adobe Premiere Pro Auto-Save" not in str(f)]
    dateien.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    if not dateien:
        print(f"Keine Premiere-Projekte in {ordner}")
        return
    for f in dateien[:anzahl]:
        print(f"{time.strftime('%d.%m.%Y %H:%M', time.localtime(f.stat().st_mtime))}  {f}")


def befehl_anlegen(ziel: Path, name: str | None, premiere: Path | None, material: Path | None) -> None:
    if premiere and not premiere.exists():
        fehler(f"Premiere-Datei nicht gefunden: {premiere}")
    if material and not material.exists():
        fehler(f"Material-Ordner nicht gefunden: {material}")
    subprocess.run([sys.executable, str(HIER / "neues_projekt.py"), str(ziel), name or ziel.name, "--nicht-ordnen"],
                   check=True)
    datei = struktur_pfad(ziel, "briefing_json")
    b = lade_json(datei) if datei.exists() else {}
    b["projekt"] = b.get("projekt") or name or ziel.name
    b["projektordner"] = str(ziel.resolve())
    b["projektmodus"] = "premiere" if premiere else "neu"
    if premiere:
        b["premiere_projekt"] = str(premiere.resolve())
    if material:
        material = material.resolve()
        ziel_mat = struktur_pfad(ziel, "material")
        if ziel.resolve() in material.parents or material == ziel.resolve():
            pass   # liegt im Projektordner – wird unten nach 00 Material verschoben
        else:
            # Ausgangsmaterial von außerhalb wird VERSCHOBEN (nicht kopiert) – mit Protokoll zum Rückgängigmachen
            from _ordnen import _verschieben
            ziel_ort = ziel_mat / material.name
            log: list = []
            konflikte: list[str] = []
            print(f"Verschiebe Ausgangsmaterial nach {ziel_ort} …")
            _verschieben(material, ziel_ort, log, konflikte)
            for k in konflikte:
                print("Konflikt:", k)
            if log:
                protokoll = struktur_pfad(ziel, "claude") / "ordnen" / f"material_{time.strftime('%Y%m%d_%H%M%S')}.json"
                protokoll.parent.mkdir(parents=True, exist_ok=True)
                protokoll.write_text(json.dumps({"projekt": str(ziel.resolve()), "zeit": time.strftime("%Y-%m-%d %H:%M:%S"),
                                                 "schritte": log, "konflikte": konflikte}, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
                print(f"Verschoben ({sum(1 for x in log if x['art'] == 'verschoben')} Einträge). "
                      f"Rückgängig: projekt.py rueckgaengig \"{protokoll}\"")
            b["material_quelle"] = str(material)
        b["material_ordner"] = str(ziel_mat)
    speichere_json(datei, b)
    print(f"Projektdaten gespeichert: {datei}")
    if premiere:
        print(f"Arbeitet in bestehende Premiere-Datei: {premiere}")
    # Alles, was schon im Ordner liegt, sofort einordnen: Material → 00 Material, Projektdateien → 01 Projekt
    pl = Planer(ziel.resolve(), True)
    pl.planen()
    if pl.zuege:
        print("\nVorhandene Dateien werden in die Struktur verschoben:")
        befehl_ordnen(ziel.resolve(), True, True, False)
        b = lade_json(datei) if datei.exists() else b
        if b.get("premiere_projekt"):
            print(f"Premiere-Datei jetzt: {b['premiere_projekt']}")


def main() -> None:
    p = argparse.ArgumentParser(description="Projekte finden, anlegen, fortsetzen")
    sub = p.add_subparsers(dest="befehl", required=True)
    b = sub.add_parser("basis")
    b.add_argument("--setzen")
    li = sub.add_parser("liste")
    li.add_argument("--basis", type=Path)
    li.add_argument("--anzahl", type=int, default=6)
    li.add_argument("--json", action="store_true")
    st = sub.add_parser("status")
    st.add_argument("projekt", type=Path)
    pr = sub.add_parser("premiere-suchen")
    pr.add_argument("ordner", type=Path, nargs="?")
    pr.add_argument("--anzahl", type=int, default=8)
    an = sub.add_parser("anlegen")
    an.add_argument("ziel", type=Path)
    an.add_argument("name", nargs="?")
    an.add_argument("--premiere", type=Path)
    an.add_argument("--material", type=Path)
    o = sub.add_parser("ordnen")
    o.add_argument("projekt", type=Path)
    o.add_argument("--ausfuehren", action="store_true", help="Plan wirklich ausführen (sonst nur anzeigen)")
    o.add_argument("--ohne-umbenennen", action="store_true", help="Projektdateien nicht auf _0X umbenennen")
    o.add_argument("--json", action="store_true")
    rg = sub.add_parser("rueckgaengig")
    rg.add_argument("protokoll", type=Path)
    v = sub.add_parser("version")
    v.add_argument("projekt", type=Path)
    v.add_argument("--art", choices=["prproj", "aep"], default="prproj")
    v.add_argument("--name", help="Dateistamm (Standard: von der letzten Version bzw. dem Projektnamen)")
    a = p.parse_args()
    if a.befehl == "ordnen":
        befehl_ordnen(a.projekt.expanduser().resolve(), a.ausfuehren, not a.ohne_umbenennen, a.json)
        return
    if a.befehl == "rueckgaengig":
        befehl_rueckgaengig(a.protokoll.expanduser().resolve())
        return
    if a.befehl == "version":
        proj = a.projekt.expanduser().resolve()
        endung = "." + a.art
        vorhanden = versionen(proj, endung)
        if a.name:
            stamm = stamm_name(a.name)
        elif vorhanden:
            stamm = vorhanden[-1][1].stem.rsplit("_", 1)[0]
        else:
            b = lade_json(datei(proj, "briefing_json")) if datei(proj, "briefing_json").exists() else {}
            stamm = stamm_name(b.get("projekt") or proj.name) + ("_AE" if a.art == "aep" else "")
        print(naechste_version(proj, stamm, endung))
        return
    if a.befehl == "basis":
        befehl_basis(a.setzen)
    elif a.befehl == "liste":
        befehl_liste(a.basis, a.anzahl, a.json)
    elif a.befehl == "status":
        befehl_status(a.projekt.expanduser().resolve())
    elif a.befehl == "premiere-suchen":
        ordner = a.ordner or basis_ordner()
        if not ordner:
            fehler("Ordner angeben oder Projekte-Ordner setzen.")
        befehl_premiere_suchen(ordner.expanduser(), a.anzahl)
    else:
        befehl_anlegen(a.ziel.expanduser(), a.name, a.premiere and a.premiere.expanduser(),
                       a.material and a.material.expanduser())


if __name__ == "__main__":
    main()
