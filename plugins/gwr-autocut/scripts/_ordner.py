"""Feste Ordnerstruktur eines GWR-Videoprojekts – einzige Stelle, an der Pfade festgelegt sind.

    <Projekt>/
    ├── 00 Material/            Ausgangsmaterial (wie geliefert, Unterordner erlaubt)
    │   ├── 00 Claude-Files/    alles, was Claude an Arbeitsdateien erzeugt
    │   ├── 01 AE-Importe/      Dateien, die für After Effects gebaut wurden
    │   ├── 02 KI-Videos/  03 KI-Bilder/  04 KI-Audio/
    │   ├── 05 Musik/  06 SFX/  07 Grafik/  08 Aufbereitet/  09 Storyboard/  10 Referenz/
    ├── 01 Projekt/             nur Projektdateien (.prproj, .aep), versioniert _01, _02 …
    ├── 02 Export/              gerenderte Videos (Vorschauen, Zwischenstände)
    └── 03 Final/               ausschließlich die finale(n) Datei(en)
"""
from __future__ import annotations

import re
from pathlib import Path

MATERIAL = "00 Material"
CLAUDE = f"{MATERIAL}/00 Claude-Files"

ORDNER: dict[str, str] = {
    # Hauptordner
    "material": MATERIAL,
    "projekt": "01 Projekt",
    "export": "02 Export",
    "final": "03 Final",
    # erzeugtes / beschafftes Material
    "claude": CLAUDE,
    "ae_importe": f"{MATERIAL}/01 AE-Importe",
    "ki_videos": f"{MATERIAL}/02 KI-Videos",
    "ki_bilder": f"{MATERIAL}/03 KI-Bilder",
    "ki_audio": f"{MATERIAL}/04 KI-Audio",
    "musik": f"{MATERIAL}/05 Musik",
    "sfx": f"{MATERIAL}/06 SFX",
    "grafik": f"{MATERIAL}/07 Grafik",
    "aufbereitet": f"{MATERIAL}/08 Aufbereitet",
    "storyboard": f"{MATERIAL}/09 Storyboard",
    "referenz": f"{MATERIAL}/10 Referenz",
    # Claude-Arbeitsdateien
    "analyse": f"{CLAUDE}/analyse",
    "schnittplan": f"{CLAUDE}/schnittplan",
    "xml": f"{CLAUDE}/premiere-xml",
    "untertitel": f"{CLAUDE}/untertitel",
    "looks": f"{CLAUDE}/looks",
    "ki": f"{CLAUDE}/ki",
}

# KI-Ergebnisse je Art (ki_shotlist.py laden --art …)
KI_ZIELE = {
    "keyframe": f"{MATERIAL}/03 KI-Bilder/keyframes",
    "element": f"{MATERIAL}/03 KI-Bilder/elemente",
    "video": f"{MATERIAL}/02 KI-Videos",
    "vo": f"{MATERIAL}/04 KI-Audio/voiceover",
    "musik": f"{MATERIAL}/04 KI-Audio/musik",
}

DATEIEN = {
    "briefing_json": f"{CLAUDE}/briefing.json",
    "briefing_md": f"{CLAUDE}/briefing.md",
    "ablauf": f"{CLAUDE}/ablauf.md",
    "feedback": f"{CLAUDE}/feedback.md",
    "korrekturen": f"{CLAUDE}/korrekturen.json",
    "shotlist": f"{CLAUDE}/ki/shotlist.json",
    "prompts": f"{CLAUDE}/ki/prompts.md",
}

# Unterordner von 00 Material, die AutoCut verwaltet (kein Ausgangsmaterial)
VERWALTET = {Path(v).name for k, v in ORDNER.items() if v.startswith(MATERIAL + "/") and v.count("/") == 1}
HAUPT = ("material", "projekt", "export", "final")
PROJEKT_ENDUNGEN = {".prproj", ".aep", ".aepx"}


def pfad(projekt: Path, name: str) -> Path:
    """Absoluter Pfad eines Struktur-Ordners oder einer Struktur-Datei (legt Ordner nicht an)."""
    rel = ORDNER.get(name) or DATEIEN.get(name)
    if rel is None:
        raise KeyError(f"Unbekannter Ordner/Datei in der Projektstruktur: {name}")
    return Path(projekt) / rel


def ordner(projekt: Path, name: str) -> Path:
    """Wie pfad(), legt den Ordner aber an."""
    p = pfad(projekt, name)
    p.mkdir(parents=True, exist_ok=True)
    return p


def ist_projekt(p: Path) -> bool:
    return (Path(p) / MATERIAL).is_dir() or (Path(p) / CLAUDE / "briefing.json").exists()


def projekt_von(datei: Path) -> Path | None:
    """Sucht den Projektordner (den mit '00 Material') oberhalb einer Datei."""
    datei = Path(datei).resolve()
    for p in [datei] + list(datei.parents):
        if p.is_dir() and (p / MATERIAL).is_dir():
            return p
    return None


def ist_ausgangsmaterial(datei: Path, projekt: Path) -> bool:
    """Liegt die Datei in 00 Material, aber nicht in einem von AutoCut verwalteten Unterordner?"""
    try:
        teile = Path(datei).resolve().relative_to((Path(projekt) / MATERIAL).resolve()).parts
    except ValueError:
        return False
    return bool(teile) and not (len(teile) > 1 and teile[0] in VERWALTET)


def relativ(datei: Path, projekt: Path) -> str:
    """Projekt-relativer Pfad mit Schrägstrichen (so stehen Pfade im Schnittplan)."""
    try:
        return Path(datei).resolve().relative_to(Path(projekt).resolve()).as_posix()
    except ValueError:
        return str(datei)


VERSION_RE = re.compile(r"^(?P<stamm>.+?)_(?P<nr>\d{2,3})$")


def versionen(projekt: Path, endung: str = ".prproj", stamm: str | None = None) -> list[tuple[int, Path]]:
    """Versionierte Projektdateien in 01 Projekt: [(nummer, pfad), …] aufsteigend."""
    ziel = pfad(projekt, "projekt")
    aus = []
    if ziel.exists():
        for f in ziel.glob(f"*{endung}"):
            m = VERSION_RE.match(f.stem)
            if m and (stamm is None or m["stamm"] == stamm):
                aus.append((int(m["nr"]), f))
    return sorted(aus)


def naechste_version(projekt: Path, stamm: str, endung: str = ".prproj") -> Path:
    """Nächster freier Name '<stamm>_0X<endung>' in 01 Projekt."""
    vorhanden = versionen(projekt, endung, stamm)
    nr = (vorhanden[-1][0] + 1) if vorhanden else 1
    return pfad(projekt, "projekt") / f"{stamm}_{nr:02d}{endung}"


def stamm_name(text: str) -> str:
    """Dateinamen-Stamm ohne Leer-/Sonderzeichen (Umlaute bleiben)."""
    s = re.sub(r"[^\w\-]+", "_", text.strip(), flags=re.UNICODE).strip("_")
    return re.sub(r"_+", "_", s) or "Projekt"


def ausgangsmaterial(projekt: Path, endungen: set[str]) -> list[Path]:
    """Mediendateien des Ausgangsmaterials: 00 Material ohne die von AutoCut verwalteten Unterordner."""
    basis = Path(projekt) / MATERIAL
    if not basis.exists():
        return []
    return sorted(p for p in basis.rglob("*")
                  if p.is_file() and p.suffix.lower() in endungen and not p.name.startswith(".")
                  and ist_ausgangsmaterial(p, projekt))


def vorschau_datei(projekt: Path, stamm: str) -> Path:
    """Vorschau-Render einer Schnittplan-Version: 02 Export/<stamm>_vorschau.mp4"""
    return pfad(projekt, "export") / f"{stamm}_vorschau.mp4"
