"""Kundenprofile: Ablage, Laden und Umrechnen in Stilwerte für Grafik, Untertitel und Look.

Ablageort (erster Treffer gilt):
  1. Umgebungsvariable GWR_KUNDENPROFILE
  2. ~/.gwr-videoschnitt/config.json -> {"kundenprofile": "/Pfad/zum/Agentur-Laufwerk/Kundenprofile"}
  3. ~/GWR-Kundenprofile
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

KONFIG = Path.home() / ".gwr-videoschnitt" / "config.json"


def profil_ordner() -> Path:
    if os.environ.get("GWR_KUNDENPROFILE"):
        return Path(os.environ["GWR_KUNDENPROFILE"]).expanduser()
    if KONFIG.exists():
        try:
            pfad = json.loads(KONFIG.read_text(encoding="utf-8")).get("kundenprofile")
            if pfad:
                return Path(pfad).expanduser()
        except json.JSONDecodeError:
            pass
    return Path.home() / "GWR-Kundenprofile"


def kuerzel(name: str) -> str:
    s = name.lower().strip()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def kunde_pfad(kunde: str) -> Path | None:
    basis = profil_ordner()
    for kandidat in (basis / kunde, basis / kuerzel(kunde)):
        if (kandidat / "profil.json").exists():
            return kandidat
    return None


def lade_profil(kunde: str | None) -> dict:
    """Gibt das Profil (mit '_pfad') zurück oder {} wenn kein Kunde/kein Profil."""
    if not kunde:
        return {}
    pfad = kunde_pfad(kunde)
    if not pfad:
        print(f"Hinweis: Kundenprofil '{kunde}' nicht gefunden in {profil_ordner()}")
        return {}
    daten = json.loads((pfad / "profil.json").read_text(encoding="utf-8"))
    daten["_pfad"] = str(pfad)
    return daten


def datei_im_profil(profil: dict, rel: str | None) -> Path | None:
    if not profil or not rel:
        return None
    p = Path(profil["_pfad"]) / rel
    return p if p.exists() else None


def grafik_stil(profil: dict) -> dict:
    """Stilwerte für die Grafik-Vorlagen (stil-Objekt)."""
    if not profil:
        return {}
    f = profil.get("farben", {})
    s = profil.get("schriften", {})
    stil = {k: v for k, v in {"akzent": f.get("akzent"), "text": f.get("text"), "flaeche": f.get("flaeche"),
                               "schrift": s.get("titel") or s.get("text")}.items() if v}
    return stil


def schrift_dateien(profil: dict) -> list[tuple[str, Path]]:
    """[(Familienname, Datei)] für eingebettete Schriften aus profil.schriften.dateien."""
    aus = []
    for eintrag in profil.get("schriften", {}).get("dateien", []) if profil else []:
        p = datei_im_profil(profil, eintrag.get("datei"))
        if p:
            aus.append((eintrag.get("familie", p.stem), p))
    return aus


def look_im_profil(profil: dict, name: str | None) -> Path | None:
    if not profil:
        return None
    ordner = Path(profil["_pfad"]) / "looks"
    for kandidat in ([name, f"{name}.cube"] if name else []) + ([profil.get("look")] if profil.get("look") else []):
        if kandidat and (ordner / kandidat).exists():
            return ordner / kandidat
        if kandidat and (ordner / f"{kandidat}.cube").exists():
            return ordner / f"{kandidat}.cube"
    return None
