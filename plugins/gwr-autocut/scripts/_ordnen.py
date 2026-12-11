"""Vorgefundene Projektordner in die feste Struktur bringen (projekt.py ordnen / rueckgaengig).

Grundsätze
- Ohne --ausfuehren wird nur der Plan gezeigt; es passiert nichts.
- Nichts wird gelöscht oder überschrieben. Bei Namenskonflikten bleibt die Datei liegen und wird gemeldet.
- Jede Ausführung schreibt ein Protokoll (00 Material/00 Claude-Files/ordnen/…json), mit dem sie sich
  vollständig rückgängig machen lässt.
- Pfade in Schnittplänen, Shotlist und Briefing werden mitgezogen. Premiere-Projekte verweisen danach
  ggf. auf alte Pfade – das wird vorher gezählt und gemeldet (in Premiere: Medien verknüpfen).
"""
from __future__ import annotations

import gzip
import json
import re
import shutil
import time
from pathlib import Path

from _gemeinsam import AUDIO_ENDUNGEN, BILD_ENDUNGEN, VIDEO_ENDUNGEN, fehler
from _ordner import (CLAUDE, DATEIEN, KI_ZIELE, MATERIAL, ORDNER, PROJEKT_ENDUNGEN, VERSION_RE,
                     stamm_name)

HAUPT_REL = {k: ORDNER[k] for k in ("material", "projekt", "export", "final")}

# Ordnernamen (ohne Nummer, klein) → Hauptordner, in den sie aufgehen
HAUPT_ALIASE = {
    "material": "material", "rohmaterial": "material", "footage": "material", "assets": "material",
    "projekt": "projekt", "projekte": "projekt", "project": "projekt", "projects": "projekt",
    "projektdateien": "projekt", "premiere": "projekt",
    "export": "export", "exporte": "export", "exports": "export", "render": "export", "renders": "export",
    "vorschau": "export",
    "final": "final", "finals": "final", "abgabe": "final", "delivery": "final",
}
# alte AutoCut-Ordner (vor 0.8) → neues Ziel
ALT_AUTOCUT = {
    "musik": ORDNER["musik"], "sfx": ORDNER["sfx"], "grafik": ORDNER["grafik"],
    "aufbereitet": ORDNER["aufbereitet"], "storyboard": ORDNER["storyboard"], "referenz": ORDNER["referenz"],
    "looks": ORDNER["looks"], "analyse": ORDNER["analyse"], "schnittplan": ORDNER["schnittplan"],
    "ae": ORDNER["projekt"],
}
ALT_GENERIERT = {"clips": KI_ZIELE["video"], "keyframes": KI_ZIELE["keyframe"], "elemente": KI_ZIELE["element"],
                 "vo": KI_ZIELE["vo"], "musik": KI_ZIELE["musik"]}
CLAUDE_DATEIEN = {Path(v).name: v for v in DATEIEN.values() if v.count("/") == 2}  # briefing.json, ablauf.md …
AUTOSAVE = ("Adobe Premiere Pro Auto-Save", "Adobe After Effects Auto-Save", "Auto-Save")
WEGLASSEN = {".DS_Store", "Thumbs.db", "desktop.ini"}


def _kern(name: str) -> str:
    """'01 Projekt' / '01_Projekt' / 'Projekt Dateien' → 'projekt' (erstes Wort ohne Nummer)"""
    rest = re.sub(r"^\d+[\s_.-]*", "", name).strip().lower()
    if rest in HAUPT_ALIASE:
        return rest
    erstes = re.split(r"[\s_.-]+", rest)[0] if rest else rest
    return erstes if erstes in HAUPT_ALIASE else rest


class Planer:
    def __init__(self, projekt: Path, umbenennen: bool):
        self.p = projekt
        self.umbenennen = umbenennen
        self.zuege: list[tuple[Path, Path, str]] = []      # (quelle, ziel, grund)
        self.hinweise: list[str] = []
        self.aufgeloest: list[tuple[Path, Path]] = []   # aufgelöste Ordner → Ziel (nur fürs Nachziehen von Pfaden)

    def rel(self, x: Path) -> str:
        return x.relative_to(self.p).as_posix()

    def zug(self, quelle: Path, ziel_rel: str | Path, grund: str) -> None:
        ziel = self.p / ziel_rel if not isinstance(ziel_rel, Path) or not ziel_rel.is_absolute() else ziel_rel
        if quelle.resolve() == ziel.resolve():
            return
        # Projektdateien, die in einem Ordner stecken, der woandershin wandert, gehören nach 01 Projekt
        projekt_ordner = (self.p / ORDNER["projekt"]).resolve()
        if quelle.is_dir() and projekt_ordner not in ziel.resolve().parents and ziel.resolve() != projekt_ordner:
            for f in sorted(quelle.rglob("*")):
                if f.is_file() and f.suffix.lower() in PROJEKT_ENDUNGEN and "Auto-Save" not in str(f):
                    self.zuege.append((f, self.p / ORDNER["projekt"] / f.name,
                                       f"Projektdatei aus '{self.rel(quelle)}'"))
        self.zuege.append((quelle, ziel, grund))

    # ------------------------------------------------------------------ Einordnung
    def datei_ziel(self, f: Path, herkunft: str = "") -> str:
        """Ziel (relativ) für eine einzelne Datei außerhalb der Struktur."""
        e = f.suffix.lower()
        if f.name in CLAUDE_DATEIEN:
            return CLAUDE_DATEIEN[f.name]
        if e in PROJEKT_ENDUNGEN:
            return f"{ORDNER['projekt']}/{f.name}"
        if herkunft == "export":
            if e == ".xml":
                return f"{ORDNER['xml']}/{f.name}"
            if e in (".srt", ".vtt", ".ass", ".ttml"):
                return f"{ORDNER['untertitel']}/{f.name}"
            return f"{ORDNER['export']}/{f.name}"
        if herkunft == "generiert":
            if e in VIDEO_ENDUNGEN:
                return f"{KI_ZIELE['video']}/{f.name}"
            if e in BILD_ENDUNGEN and not f.name.startswith("freigabe_"):
                return f"{ORDNER['ki_bilder']}/{f.name}"
            if e in AUDIO_ENDUNGEN:
                return f"{ORDNER['ki_audio']}/{f.name}"
            return f"{ORDNER['ki']}/{f.name}"
        return f"{MATERIAL}/{f.name}"

    def planen(self) -> None:
        for kind in sorted(self.p.iterdir(), key=lambda x: x.name.lower()):
            if kind.name in WEGLASSEN or kind.name.startswith("."):
                continue
            name, kern = kind.name, _kern(kind.name)
            if kind.is_dir() and name in [Path(v).name for v in HAUPT_REL.values()]:
                self.innen_pruefen(kind)
                continue
            if kind.is_file():
                self.zug(kind, self.datei_ziel(kind), "lose Datei im Projektordner")
                continue
            # Ordner
            if name in AUTOSAVE or name.endswith("Auto-Save"):
                self.zug(kind, f"{ORDNER['projekt']}/{name}", "Auto-Save gehört zu den Projektdateien")
            elif name == "generiert":
                self.aufgeloest.append((kind, self.p / ORDNER["ki"]))
                for g in sorted(kind.iterdir()):
                    if g.is_dir() and g.name in ALT_GENERIERT:
                        self.zug(g, ALT_GENERIERT[g.name], "KI-Ergebnis (alte Struktur)")
                    elif g.is_dir():
                        self.zug(g, f"{ORDNER['ki']}/{g.name}", "KI-Arbeitsordner (alte Struktur)")
                    else:
                        self.zug(g, self.datei_ziel(g, "generiert"), "KI-Datei (alte Struktur)")
            elif name == "export":
                for g in sorted(kind.iterdir()):
                    self.zug(g, self.datei_ziel(g, "export") if g.is_file() else f"{ORDNER['export']}/{g.name}",
                             "Export (alte Struktur)")
            elif name in ALT_AUTOCUT:
                ziel = ALT_AUTOCUT[name]
                if name == "ae":
                    for g in sorted(kind.iterdir()):
                        self.zug(g, f"{ziel}/{g.name}" if g.suffix.lower() in PROJEKT_ENDUNGEN or g.is_dir()
                                 else f"{ORDNER['ae_importe']}/{g.name}", "After-Effects-Projekt (alte Struktur)")
                else:
                    self.zug(kind, ziel, "AutoCut-Ordner (alte Struktur)")
            elif kern in HAUPT_ALIASE:
                haupt = HAUPT_ALIASE[kern]
                self.aufgeloest.append((kind, self.p / HAUPT_REL[haupt]))
                for g in sorted(kind.iterdir()):
                    if g.name in WEGLASSEN:
                        continue
                    if name.lower() == "vorschau" and g.is_file() and not g.stem.endswith("_vorschau"):
                        self.zug(g, f"{ORDNER['export']}/{g.stem}_vorschau{g.suffix}", "Vorschau (alte Struktur)")
                        continue
                    if haupt == "material" or haupt == "final" or haupt == "export":
                        ziel = f"{HAUPT_REL[haupt]}/{g.name}"
                        if g.is_file() and g.suffix.lower() in PROJEKT_ENDUNGEN:
                            ziel = f"{ORDNER['projekt']}/{g.name}"
                    else:  # projekt
                        ziel = (f"{ORDNER['projekt']}/{g.name}" if g.suffix.lower() in PROJEKT_ENDUNGEN
                                or g.name.endswith("Auto-Save") else self.datei_ziel(g) if g.is_file()
                                else f"{MATERIAL}/{g.name}")
                    self.zug(g, ziel, f"aus '{name}'")
            else:
                self.zug(kind, f"{MATERIAL}/{name}", "Ordner mit Ausgangsmaterial/Unterlagen")
        self.versionsnamen()

    def innen_pruefen(self, haupt: Path) -> None:
        """Inhalt eines vorhandenen Hauptordners prüfen."""
        rel = self.rel(haupt)
        if rel == ORDNER["projekt"]:
            for g in sorted(haupt.iterdir()):
                if g.name in WEGLASSEN or g.suffix.lower() in PROJEKT_ENDUNGEN or g.name.endswith("Auto-Save"):
                    continue
                if g.is_file() and g.suffix.lower() in VIDEO_ENDUNGEN | AUDIO_ENDUNGEN | BILD_ENDUNGEN:
                    self.zug(g, f"{MATERIAL}/{g.name}", "Medien gehören nicht in 01 Projekt")
                elif g.is_file() and g.suffix.lower() in (".xml", ".edl", ".aaf", ".otio"):
                    self.zug(g, f"{ORDNER['xml']}/{g.name}", "Austauschdatei, keine Projektdatei")
                elif g.is_dir():
                    self.zug(g, f"{MATERIAL}/{g.name}", "Ordner gehört nicht in 01 Projekt")
                else:
                    self.zug(g, f"{MATERIAL}/{g.name}", "keine Projektdatei")
        elif rel in (ORDNER["export"], ORDNER["final"]):
            for g in sorted(haupt.iterdir()):
                if g.is_file() and g.suffix.lower() in PROJEKT_ENDUNGEN:
                    self.zug(g, f"{ORDNER['projekt']}/{g.name}", "Projektdatei gehört nach 01 Projekt")
            if rel == ORDNER["final"]:
                fremd = [g.name for g in haupt.iterdir() if g.is_file() and g.name not in WEGLASSEN
                         and g.suffix.lower() not in VIDEO_ENDUNGEN | AUDIO_ENDUNGEN | BILD_ENDUNGEN
                         | {".srt", ".vtt", ".pdf", ".zip"}]
                if fremd:
                    self.hinweise.append(f"03 Final enthält ungewöhnliche Dateien (bitte prüfen): {', '.join(fremd)}")

    # ------------------------------------------------------------------ Versionsnamen
    def versionsnamen(self) -> None:
        """Projektdateien ohne _0X-Endung bekommen eine (Zielname im Zug anpassen)."""
        if not self.umbenennen:
            return
        prproj_inhalt = self.premiere_texte()
        neu = []
        belegt = {z.name.lower() for _, z, _ in self.zuege}
        ziel_proj = self.p / ORDNER["projekt"]
        if ziel_proj.exists():
            belegt |= {f.name.lower() for f in ziel_proj.iterdir()}
        kandidaten = [(q, z, g) for q, z, g in self.zuege]
        if ziel_proj.exists():
            kandidaten += [(f, f, "") for f in ziel_proj.iterdir() if f.is_file()]
        for q, z, g in kandidaten:
            if z.parent != ziel_proj or z.suffix.lower() not in PROJEKT_ENDUNGEN or VERSION_RE.match(z.stem):
                continue
            if z.suffix.lower() in (".aep", ".aepx") and any(q.name in t for t in prproj_inhalt):
                self.hinweise.append(f"{q.name}: nicht umbenannt – ein Premiere-Projekt nutzt es per Dynamic Link")
                continue
            stamm = stamm_name(z.stem)
            nr = 1
            while f"{stamm}_{nr:02d}{z.suffix}".lower() in belegt:
                nr += 1
            name = f"{stamm}_{nr:02d}{z.suffix}"
            belegt.add(name.lower())
            neu.append((q, z.with_name(name), (g + " · " if g else "") + f"Versionsname {name}"))
        for q, z, g in neu:
            self.zuege = [x for x in self.zuege if x[0] != q]
            self.zuege.append((q, z, g))

    def premiere_texte(self) -> list[str]:
        texte = []
        for f in self.p.rglob("*.prproj"):
            if "Auto-Save" in str(f):
                continue
            try:
                with gzip.open(f, "rt", encoding="utf-8", errors="ignore") as h:
                    texte.append(h.read())
            except OSError:
                try:
                    texte.append(f.read_text(encoding="utf-8", errors="ignore"))
                except OSError:
                    pass
        return texte

    # ------------------------------------------------------------------ Auswertung
    def premiere_bezuege(self) -> int:
        """Wie viele Verweise in Premiere-Projekten zeigen auf Pfade, die verschoben werden?"""
        texte = self.premiere_texte()
        if not texte:
            return 0
        n = 0
        for q, _, _ in self.zuege:
            if q.suffix.lower() == ".prproj":
                continue
            for form in {str(q), str(q).replace("\\", "/")}:
                n += sum(t.count(form) for t in texte)
        return n


# ====================================================================== Ausführen

def _verschieben(quelle: Path, ziel: Path, log: list, konflikte: list) -> None:
    if not quelle.exists():
        return
    if ziel.exists():
        if quelle.is_dir() and ziel.is_dir():
            for k in sorted(quelle.iterdir()):
                _verschieben(k, ziel / k.name, log, konflikte)
            try:
                quelle.rmdir()
                log.append({"art": "ordner_entfernt", "pfad": str(quelle)})
            except OSError:
                pass
            return
        konflikte.append(f"{quelle} → {ziel} (Ziel existiert schon – liegen gelassen)")
        return
    ziel.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.move(str(quelle), str(ziel))
    except OSError as e:
        konflikte.append(f"{quelle} → {ziel} (nicht verschiebbar, evtl. in Premiere/AE geöffnet: {e.strerror})")
        return
    log.append({"art": "verschoben", "von": str(quelle), "nach": str(ziel)})


def _pfade_nachziehen(projekt: Path, zuege: list[tuple[Path, Path, str]], vorher: dict) -> int:
    """Relative und absolute Pfade in Schnittplänen, Shotlist, Briefing anpassen."""
    ersetzungen = []
    for q, z, _ in zuege:
        ersetzungen.append((q.relative_to(projekt).as_posix(), z.relative_to(projekt).as_posix()))
        ersetzungen.append((str(q), str(z)))
        ersetzungen.append((q.as_posix(), z.as_posix()))
    ersetzungen.sort(key=lambda x: -len(x[0]))

    def neu(wert):
        if isinstance(wert, str):
            for alt, ersatz in ersetzungen:
                if wert == alt or wert.startswith(alt + "/") or wert.startswith(alt + "\\"):
                    return ersatz + wert[len(alt):]
            return wert
        if isinstance(wert, list):
            return [neu(w) for w in wert]
        if isinstance(wert, dict):
            return {k: neu(v) for k, v in wert.items()}
        return wert

    geaendert = 0
    claude = projekt / CLAUDE
    dateien = list((claude / "schnittplan").glob("*.json")) if (claude / "schnittplan").exists() else []
    dateien += [projekt / DATEIEN["shotlist"], projekt / DATEIEN["briefing_json"]]
    for f in dateien:
        if not f.exists():
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        n = neu(d)
        if n != d:
            vorher[str(f)] = d
            f.write_text(json.dumps(n, ensure_ascii=False, indent=2), encoding="utf-8")
            geaendert += 1
    return geaendert


def befehl_ordnen(projekt: Path, ausfuehren: bool, umbenennen: bool, als_json: bool) -> None:
    if not projekt.is_dir():
        fehler(f"Ordner nicht gefunden: {projekt}")
    pl = Planer(projekt, umbenennen)
    pl.planen()
    bezuege = pl.premiere_bezuege()
    fehlend = [v for v in HAUPT_REL.values() if not (projekt / v).exists()]

    if als_json and not ausfuehren:
        print(json.dumps({"projekt": str(projekt), "neue_hauptordner": fehlend,
                          "zuege": [{"von": pl.rel(q), "nach": z.relative_to(projekt).as_posix(), "grund": g}
                                    for q, z, g in pl.zuege],
                          "premiere_verweise": bezuege, "hinweise": pl.hinweise}, ensure_ascii=False, indent=2))
        return

    print(f"Projekt: {projekt}\n")
    if fehlend:
        print("Neu anlegen: " + " · ".join(fehlend))
    if not pl.zuege:
        print("Alles liegt schon richtig – nichts zu verschieben.")
    else:
        print(f"{len(pl.zuege)} Verschiebung(en):")
        for q, z, g in pl.zuege:
            print(f"  {pl.rel(q)}\n     → {z.relative_to(projekt).as_posix()}   ({g})")
    for h in pl.hinweise:
        print("Hinweis:", h)
    if bezuege:
        print(f"\nACHTUNG: Premiere-Projekte enthalten {bezuege} Verweis(e) auf verschobene Pfade. "
              "Beim nächsten Öffnen meldet Premiere diese Medien als offline → 'Medien verknüpfen' auf den "
              "Ordner '00 Material' (einmal suchen lassen reicht meist). Ist das Projekt gerade in Premiere "
              "offen: erst schließen, sonst können geöffnete Dateien nicht verschoben werden.")
    if not ausfuehren:
        print("\nNur Plan – es wurde nichts verändert. Ausführen mit --ausfuehren.")
        return

    for v in HAUPT_REL.values():
        (projekt / v).mkdir(parents=True, exist_ok=True)
    (projekt / CLAUDE).mkdir(parents=True, exist_ok=True)
    log: list = []
    konflikte: list[str] = []
    for q, z, _ in pl.zuege:
        _verschieben(q, z, log, konflikte)
    vorher: dict = {}
    for q in sorted({q.parent for q, _, _ in pl.zuege} | {q for q, _, _ in pl.zuege if q.is_dir()},
                    key=lambda x: -len(x.parts)):
        if q.exists() and q.is_dir() and q != projekt and projekt in q.parents and not any(q.iterdir()):
            q.rmdir()
            log.append({"art": "ordner_entfernt", "pfad": str(q)})
    angepasst = _pfade_nachziehen(projekt, [(q, z, g) for q, z, g in pl.zuege]
                                  + [(q, z, "") for q, z in pl.aufgeloest], vorher)
    protokoll = projekt / CLAUDE / "ordnen" / f"ordnen_{time.strftime('%Y%m%d_%H%M%S')}.json"
    protokoll.parent.mkdir(parents=True, exist_ok=True)
    protokoll.write_text(json.dumps({"projekt": str(projekt), "zeit": time.strftime("%Y-%m-%d %H:%M:%S"),
                                     "schritte": log, "json_vorher": vorher, "konflikte": konflikte, "premiere_verweise": bezuege},
                                    ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nErledigt: {sum(1 for x in log if x['art'] == 'verschoben')} verschoben, "
          f"{angepasst} Plan-/Briefing-Datei(en) angepasst.")
    for k in konflikte:
        print("Konflikt:", k)
    print(f"Protokoll (zum Rückgängigmachen): {protokoll}")


def befehl_rueckgaengig(protokoll: Path) -> None:
    d = json.loads(protokoll.read_text(encoding="utf-8"))
    n = 0
    neu_nach_alt = {s["nach"]: s["von"] for s in d.get("schritte", []) if s["art"] == "verschoben"}
    for s in reversed(d.get("schritte", [])):
        if s["art"] == "ordner_entfernt":
            Path(s["pfad"]).mkdir(parents=True, exist_ok=True)
        elif s["art"] == "verschoben":
            von, nach = Path(s["von"]), Path(s["nach"])
            if nach.exists() and not von.exists():
                von.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(nach), str(von))
                n += 1
            else:
                print(f"übersprungen: {nach} (fehlt oder Ziel {von} belegt)")
    for datei, inhalt in d.get("json_vorher", {}).items():
        # Datei liegt nach dem Zurückschieben evtl. wieder am alten Ort
        ziel = Path(neu_nach_alt.get(datei, datei))
        for nach, von in neu_nach_alt.items():
            if datei.startswith(nach + "\\") or datei.startswith(nach + "/"):
                ziel = Path(von + datei[len(nach):])
        if ziel.exists():
            ziel.write_text(json.dumps(inhalt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{n} Verschiebung(en) zurückgenommen, Schnittpläne/Briefing auf den alten Stand gesetzt.")
