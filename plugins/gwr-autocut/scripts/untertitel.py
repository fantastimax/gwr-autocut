#!/usr/bin/env python3
"""Untertitel aus Schnittplan + Wort-Transkripten.

  python untertitel.py <plan.json> [--format srt ass vtt] [--woerter 7] [--zeichen 38] [--zeilen 2]
                       [--stil social|klassisch] [--hervorheben] [--gross] [--schrift "Inter"]
                       [--farbe FFFFFF] [--akzent FFD400] [--position unten|mitte]
                       [--brennen VIDEO.mp4 [-o ZIEL.mp4]]

- Zeiten werden aus den Original-Wortzeiten auf die Timeline umgerechnet (Schnitte werden berücksichtigt).
- Korrekturen (falsch erkannte Namen etc.) in <projekt>/00 Material/00 Claude-Files/korrekturen.json: {"Cloud": "Claude", "Gutwilran": "Goodwillrun"}
- SRT/VTT: für Premiere (Untertitel importieren), YouTube.  ASS: gestylt zum Einbrennen (Social).
- --stil social: kurze Häppchen (Standard 3 Wörter, 1 Zeile), groß, mittig-unten, optional Wort-Hervorhebung.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import pfad as struktur_pfad  # noqa: E402
from _gemeinsam import brauche, fehler  # noqa: E402
from schnittplan import Plan  # noqa: E402
from _kunden import lade_profil  # noqa: E402

SATZENDE = re.compile(r"[.!?…]$")


def timeline_woerter(plan: Plan, korrekturen: dict[str, str]) -> list[dict]:
    aus = []
    eintraege = ([e for e in plan.haupt if e.get("ton", True)] + [u for u in plan.ueber if u.get("ton")]
                 + [t for t in plan.ton if t.get("sprache")])  # z. B. Voiceover
    for e in eintraege:
        q = e.get("quelle")
        if not q or plan.ist_bild(q):
            continue
        for s, en, w in plan.woerter(q):
            if s >= e["in"] - 0.02 and en <= e["out"] + 0.05:
                t0 = e["tl_start"] + (s - e["in"])
                t1 = min(e["tl_start"] + (en - e["in"]), e["tl_ende"])
                aus.append({"start": max(t0, e["tl_start"]), "ende": t1, "wort": korrigiere(w, korrekturen)})
    aus.sort(key=lambda x: x["start"])
    return aus


def korrigiere(wort: str, korrekturen: dict[str, str]) -> str:
    kern = wort.strip(".,!?;:…\"'„“»«()")
    for falsch, richtig in korrekturen.items():
        if " " not in falsch and kern.lower() == falsch.lower():
            return wort.replace(kern, richtig)
    return wort


def haeppchen(woerter: list[dict], max_woerter: int, max_zeichen: int, zeilen: int) -> list[dict]:
    cues, akt = [], []
    for i, w in enumerate(woerter):
        if akt:
            text = " ".join(x["wort"] for x in akt + [w])
            luecke = w["start"] - akt[-1]["ende"]
            if (len(akt) >= max_woerter or len(text) > max_zeichen * zeilen or luecke > 0.6
                    or SATZENDE.search(akt[-1]["wort"])):
                cues.append(akt)
                akt = []
        akt.append(w)
    if akt:
        cues.append(akt)
    aus = []
    for n, c in enumerate(cues):
        start, ende = c[0]["start"], c[-1]["ende"]
        naechster = cues[n + 1][0]["start"] if n + 1 < len(cues) else ende + 2
        ende = min(max(ende + 0.15, start + 0.7), naechster - 0.02)
        aus.append({"start": start, "ende": ende, "woerter": c})
    return aus


def umbrechen(text: str, max_zeichen: int, zeilen: int) -> str:
    if len(text) <= max_zeichen or zeilen == 1:
        return text
    teile = text.split()
    beste, bester_wert = text, 10 ** 9
    for i in range(1, len(teile)):
        a, b = " ".join(teile[:i]), " ".join(teile[i:])
        wert = max(len(a), len(b))
        if wert < bester_wert:
            beste, bester_wert = a + "\n" + b, wert
    return beste


def ts(t: float, sep: str = ",") -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def mehrwort_korrektur(text: str, korrekturen: dict[str, str]) -> str:
    for falsch, richtig in korrekturen.items():
        if " " in falsch:
            text = re.sub(re.escape(falsch), richtig, text, flags=re.I)
    return text


def schreibe_srt(cues, pfad: Path, args, korrekturen) -> None:
    bloecke = []
    for i, c in enumerate(cues, 1):
        text = mehrwort_korrektur(" ".join(w["wort"] for w in c["woerter"]), korrekturen)
        text = umbrechen(text.upper() if args.gross else text, args.zeichen, args.zeilen)
        bloecke.append(f"{i}\n{ts(c['start'])} --> {ts(c['ende'])}\n{text}\n")
    pfad.write_text("\n".join(bloecke), encoding="utf-8")


def schreibe_vtt(cues, pfad: Path, args, korrekturen) -> None:
    z = ["WEBVTT", ""]
    for c in cues:
        text = mehrwort_korrektur(" ".join(w["wort"] for w in c["woerter"]), korrekturen)
        z += [f"{ts(c['start'], '.')} --> {ts(c['ende'], '.')}",
              umbrechen(text.upper() if args.gross else text, args.zeichen, args.zeilen), ""]
    pfad.write_text("\n".join(z), encoding="utf-8")


def ass_farbe(hexwert: str, alpha: str = "00") -> str:
    h = hexwert.lstrip("#")
    return f"&H{alpha}{h[4:6]}{h[2:4]}{h[0:2]}"


def ass_zeit(t: float) -> str:
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def schreibe_ass(cues, pfad: Path, plan: Plan, args, korrekturen) -> None:
    b, h = plan.breite, plan.hoehe
    hochkant = h > b
    groesse = args.groesse or int((b * 0.075) if hochkant else (h * 0.055))
    rand_v = int(h * (0.30 if (hochkant and args.position == "unten") else 0.08))
    ausr = 5 if args.position == "mitte" else 2
    kopf = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {b}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: GWR,{args.schrift},{groesse},{ass_farbe(args.farbe)},{ass_farbe(args.akzent)},&H00000000,&H64000000,{-1 if args.fett else 0},0,0,0,100,100,0,0,1,{max(2, groesse // 14)},{max(1, groesse // 30)},{ausr},{int(b * 0.08)},{int(b * 0.08)},{rand_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    z = []
    for c in cues:
        ws = [dict(w, wort=(w["wort"].upper() if args.gross else w["wort"])) for w in c["woerter"]]
        if args.hervorheben:
            for i, w in enumerate(ws):
                start = w["start"] if i else c["start"]
                ende = ws[i + 1]["start"] if i + 1 < len(ws) else c["ende"]
                teile = [(r"{\c" + ass_farbe(args.akzent) + "}" + x["wort"] + r"{\c" + ass_farbe(args.farbe) + "}")
                         if j == i else x["wort"] for j, x in enumerate(ws)]
                z.append(f"Dialogue: 0,{ass_zeit(start)},{ass_zeit(ende)},GWR,,0,0,0,,{' '.join(teile)}")
        else:
            text = mehrwort_korrektur(" ".join(w["wort"] for w in ws), korrekturen)
            text = umbrechen(text, args.zeichen, args.zeilen).replace("\n", r"\N")
            z.append(f"Dialogue: 0,{ass_zeit(c['start'])},{ass_zeit(c['ende'])},GWR,,0,0,0,,{text}")
    pfad.write_text(kopf + "\n".join(z) + "\n", encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description="Untertitel aus dem Schnittplan")
    p.add_argument("plan", type=Path)
    p.add_argument("--projekt", type=Path)
    p.add_argument("--format", nargs="+", default=["srt", "ass"], choices=["srt", "ass", "vtt"])
    p.add_argument("--stil", choices=["klassisch", "social"])
    p.add_argument("--woerter", type=int)
    p.add_argument("--zeichen", type=int)
    p.add_argument("--zeilen", type=int)
    p.add_argument("--gross", action="store_true", help="Großbuchstaben")
    p.add_argument("--hervorheben", action="store_true", help="aktuelles Wort farbig (nur ASS)")
    p.add_argument("--schrift")
    p.add_argument("--groesse", type=int)
    p.add_argument("--fett", action="store_true")
    p.add_argument("--farbe")
    p.add_argument("--akzent")
    p.add_argument("--position", choices=["unten", "mitte"])
    p.add_argument("--kunde", help="Kundenprofil (Standard: 'kunde' aus dem Schnittplan)")
    p.add_argument("--brennen", type=Path, help="Video, in das die ASS-Untertitel eingebrannt werden")
    p.add_argument("-o", "--ausgabe", type=Path)
    a = p.parse_args()

    plan = Plan(a.plan, a.projekt)
    profil = lade_profil(a.kunde or plan.daten.get("kunde"))
    u = profil.get("untertitel", {}) if profil else {}
    schriften = profil.get("schriften", {}) if profil else {}
    a.stil = a.stil or u.get("stil") or "klassisch"
    a.position = a.position or u.get("position") or "unten"
    a.schrift = a.schrift or u.get("schrift") or schriften.get("text") or schriften.get("titel") or "Inter"
    a.farbe = (a.farbe or u.get("farbe") or "FFFFFF").lstrip("#")
    a.akzent = (a.akzent or u.get("akzent") or (profil.get("farben", {}) if profil else {}).get("akzent")
                or "FFD400").lstrip("#")
    a.gross = a.gross or bool(u.get("gross"))
    a.hervorheben = a.hervorheben or bool(u.get("hervorheben"))
    schrift_ordner = Path(profil["_pfad"]) / "fonts" if profil and (Path(profil["_pfad"]) / "fonts").exists() else None

    social = a.stil == "social"
    a.woerter = a.woerter or (3 if social else 7)
    a.zeichen = a.zeichen or (22 if social else 38)
    a.zeilen = a.zeilen or (1 if social else 2)
    if social:
        a.fett = True

    korr_datei = struktur_pfad(plan.projekt, "korrekturen")
    korrekturen = {}
    if profil and (Path(profil["_pfad"]) / "korrekturen.json").exists():
        korrekturen.update(json.loads((Path(profil["_pfad"]) / "korrekturen.json").read_text(encoding="utf-8")))
    if korr_datei.exists():
        korrekturen.update(json.loads(korr_datei.read_text(encoding="utf-8")))
    woerter = timeline_woerter(plan, korrekturen)
    if not woerter:
        fehler("Keine Wörter gefunden – gibt es Transkripte (00 Material/00 Claude-Files/analyse/<clip>/woerter.tsv) zu den Clips im Plan?")
    cues = haeppchen(woerter, a.woerter, a.zeichen, a.zeilen)
    ziel = struktur_pfad(plan.projekt, "untertitel")
    ziel.mkdir(parents=True, exist_ok=True)
    stamm = plan.pfad.stem
    dateien = {}
    for fmt in a.format:
        pfad = ziel / f"{stamm}_untertitel.{fmt}"
        {"srt": lambda: schreibe_srt(cues, pfad, a, korrekturen),
         "vtt": lambda: schreibe_vtt(cues, pfad, a, korrekturen),
         "ass": lambda: schreibe_ass(cues, pfad, plan, a, korrekturen)}[fmt]()
        dateien[fmt] = pfad
        print(f"{fmt.upper()}: {pfad}  ({len(cues)} Einblendungen)")

    if a.brennen:
        brauche("ffmpeg")
        ass = dateien.get("ass")
        if not ass:
            ass = ziel / f"{stamm}_untertitel.ass"
            schreibe_ass(cues, ass, plan, a, korrekturen)
        video = a.brennen.resolve()
        out = (a.ausgabe or video.with_name(video.stem + "_untertitel.mp4")).resolve()
        # im Ordner der ASS-Datei ausführen -> keine Pfad-Escapes im Filter nötig
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video),
                            "-vf", f"ass={ass.name}" + (f":fontsdir={schrift_ordner.as_posix().replace(':', chr(92) + ':')}"
                                                        if schrift_ordner else ""), "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                            "-c:a", "copy", str(out)], cwd=ass.parent, capture_output=True, text=True)
        if r.returncode:
            fehler("Einbrennen fehlgeschlagen:\n" + r.stderr[-1500:])
        print(f"Eingebrannt: {out}")


if __name__ == "__main__":
    main()
