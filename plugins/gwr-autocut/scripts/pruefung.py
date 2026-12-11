#!/usr/bin/env python3
"""Qualitätsprüfung eines Schnitts vor der Abgabe (für den Prüf-Agenten).

  python pruefung.py <schnittplan.json> [--video vorschau/vNNN.mp4] [--untertitel export/vNNN_untertitel.srt]
                     [--ziel-lufs -14] [--final]

Prüft
  Plan:       Planfehler, Schnitte im Wort, Blitzer (zu kurze Segmente), Jump Cuts ohne Abdeckung,
              Platzhalter, Länge vs. Briefing, Musik ohne Ducking unter Sprache
  Video:      Schwarzbilder, eingefrorene Bilder, Lautheit/True Peak, Übersteuerung, Tonlöcher
  Untertitel: Standzeit, Zeilenlänge, Lesegeschwindigkeit, Überlappungen
und erzeugt einen Schnitt-Kontaktbogen (Bild vor/nach jedem Schnitt) zur Sichtprüfung.
Ergebnis: analyse/pruefung_<plan>.md (+ pruefung_<plan>_schnitte_NN.jpg). Exit 1 bei Fehlern.
--final: Platzhalter und Animatic-Standbilder gelten als Fehler (für die Abgabe).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import pfad as struktur_pfad, vorschau_datei  # noqa: E402
from _gemeinsam import brauche, ffprobe, lade_json, zeitcode  # noqa: E402
from schnittplan import Plan  # noqa: E402


class Befunde:
    def __init__(self):
        self.liste: list[tuple[str, str, str]] = []  # (Stufe, Bereich, Text)

    def add(self, stufe: str, bereich: str, text: str) -> None:
        self.liste.append((stufe, bereich, text))

    def anzahl(self, stufe: str) -> int:
        return sum(1 for s, _, _ in self.liste if s == stufe)


# ---------------------------------------------------------------- Plan

def plan_pruefen(plan: Plan, b: Befunde, final: bool) -> None:
    plan.wortschnitte_pruefen()
    for f in plan.fehler:
        b.add("FEHLER", "Plan", f)
    for w in plan.warnungen:
        b.add("WARNUNG", "Plan", w)
    min_dauer = 10 / plan.fps
    for e in plan.haupt + plan.ueber:
        if 0 < e["laenge"] < min_dauer:
            b.add("FEHLER", "Schnitt", f"{e['id']} bei {zeitcode(e['tl_start'])} ist nur {e['laenge']:.2f} s lang (Blitzer)")
        if e.get("platzhalter"):
            b.add("FEHLER" if final else "HINWEIS", "Inhalt", f"{e['id']} ist noch Platzhalter: {e['platzhalter']}")
        q = e.get("quelle") or ""
        if final and ("/keyframes/" in q or "/03 KI-Bilder/" in q):
            b.add("FEHLER", "Inhalt", f"{e['id']} ist noch ein Animatic-Standbild ({Path(q).name})")
    # Jump Cuts: gleicher Clip, kleine Lücke, keine Überlagerung über dem Schnitt
    for a, c in zip(plan.haupt, plan.haupt[1:]):
        if not a.get("quelle") or a.get("quelle") != c.get("quelle") or plan.ist_bild(a["quelle"]):
            continue
        luecke = c["in"] - a["out"]
        if -0.05 <= luecke < 4.0:
            t = c["tl_start"]
            gedeckt = any(u["tl_start"] - 0.1 <= t <= u["tl_ende"] + 0.1 and not str(u.get("quelle", "")).endswith(
                (".png", ".jpg")) and u.get("rahmen") is None for u in plan.ueber)
            punch = bool(c.get("zoom") or a.get("zoom"))
            if luecke < 0.05:
                b.add("HINWEIS", "Schnitt", f"{a['id']}→{c['id']} bei {zeitcode(t)}: nahtloser Schnitt im selben Clip – evtl. zusammenfassen")
            elif not gedeckt and not punch:
                b.add("WARNUNG", "Schnitt", f"Jump Cut bei {zeitcode(t)} ({a['id']}→{c['id']}, {luecke:.1f} s ausgelassen) – "
                                            "mit B-Roll überdecken oder Punch-in (Zoom) setzen, falls nicht als Stilmittel gewollt")
    # Länge
    if struktur_pfad(plan.projekt, "briefing_json").exists():
        ziel = lade_json(struktur_pfad(plan.projekt, "briefing_json")).get("laenge_s")
        if ziel and abs(plan.gesamt - float(ziel)) > 0.15 * float(ziel):
            b.add("WARNUNG", "Länge", f"Länge {zeitcode(plan.gesamt)} weicht mehr als 15 % vom Briefing ({ziel} s) ab")
    # Musik ohne Ducking unter Sprache
    sprache = plan.sprachbereiche()
    for t in plan.ton:
        if t.get("sprache") or t.get("ducking"):
            continue
        ueber = sum(max(0, min(t["tl_ende"], y) - max(t["tl_start"], x)) for x, y in sprache)
        if ueber > 2 and float(t.get("pegel_db", 0)) > -18:
            b.add("WARNUNG", "Ton", f"{t['id']} läuft {ueber:.0f} s unter Sprache mit {t.get('pegel_db', 0)} dB ohne Ducking")


# ---------------------------------------------------------------- Video

def ffmpeg_log(video: Path, filter_v: str | None, filter_a: str | None) -> str:
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(video)]
    if filter_v:
        cmd += ["-vf", filter_v]
    else:
        cmd += ["-vn"]
    if filter_a:
        cmd += ["-af", filter_a]
    else:
        cmd += ["-an"]
    cmd += ["-f", "null", "-"]
    return subprocess.run(cmd, capture_output=True, text=True).stderr


def video_pruefen(plan: Plan, video: Path, b: Befunde, ziel_lufs: float) -> None:
    meta = ffprobe(video)
    if abs(meta["dauer"] - plan.gesamt) > 0.5:
        b.add("WARNUNG", "Video", f"Video ist {meta['dauer']:.1f} s lang, Plan {plan.gesamt:.1f} s – Vorschau veraltet?")
    log = ffmpeg_log(video, "blackdetect=d=0.12:pic_th=0.97", None)
    for s, e in re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", log):
        s, e = float(s), float(e)
        gewollt = s < 0.05 or e > meta["dauer"] - 0.1
        b.add("HINWEIS" if gewollt else "FEHLER", "Bild", f"Schwarzbild {zeitcode(s)}–{zeitcode(e)} ({e - s:.2f} s)"
              + (" am Anfang/Ende" if gewollt else ""))
    log = ffmpeg_log(video, "freezedetect=n=-60dB:d=2", None)
    standbilder = [(e["tl_start"], e["tl_ende"]) for e in plan.haupt
                   if (e.get("quelle") and plan.ist_bild(e["quelle"])) or e.get("platzhalter")]
    for s, e in zip(re.findall(r"freeze_start: ([0-9.]+)", log), re.findall(r"freeze_end: ([0-9.]+)", log)):
        s, e = float(s), float(e)
        if not any(x - 0.3 <= s and e <= y + 0.3 for x, y in standbilder):
            b.add("WARNUNG", "Bild", f"Eingefrorenes Bild {zeitcode(s)}–{zeitcode(e)} – Clip zu kurz oder Standbild ungewollt?")
    if meta["hat_ton"]:
        log = ffmpeg_log(video, None, "ebur128=peak=true")
        i = re.findall(r"I:\s+(-?[0-9.]+) LUFS", log)
        tp = re.findall(r"Peak:\s+(-?[0-9.]+) dBFS", log)
        if i:
            lufs = float(i[-1])
            if abs(lufs - ziel_lufs) > 1.5:
                b.add("WARNUNG", "Ton", f"Lautheit {lufs:.1f} LUFS (Ziel {ziel_lufs:.0f} ±1,5)")
            else:
                b.add("OK", "Ton", f"Lautheit {lufs:.1f} LUFS")
        if tp and float(tp[-1]) > -1.0:
            b.add("WARNUNG", "Ton", f"True Peak {float(tp[-1]):.1f} dBTP – über −1 dBTP, Limiter setzen")
        log = ffmpeg_log(video, None, "silencedetect=noise=-50dB:d=1.5")
        for s, e in zip(re.findall(r"silence_start: ([0-9.]+)", log), re.findall(r"silence_end: ([0-9.]+)", log)):
            b.add("HINWEIS", "Ton", f"Stille {zeitcode(float(s))}–{zeitcode(float(e))} – gewollt?")
        log = ffmpeg_log(video, None, "astats=metadata=0")
        if re.findall(r"Peak level dB: (0\.0+|-0\.0+)\b", log):
            b.add("FEHLER", "Ton", "Ton übersteuert (Peak 0 dBFS)")
    else:
        b.add("WARNUNG", "Ton", "Video hat keine Tonspur")


def schnitt_kontaktbogen(plan: Plan, video: Path, ziel_stamm: Path) -> list[Path]:
    from PIL import Image, ImageDraw, ImageFont
    schnitte = [e["tl_start"] for e in plan.haupt[1:]]
    if not schnitte:
        return []
    try:
        schrift = ImageFont.truetype("DejaVuSans-Bold.ttf", 16)
    except OSError:
        schrift = ImageFont.load_default()
    breite = 240
    boegen = []
    with tempfile.TemporaryDirectory() as tmp:
        kacheln = []
        for n, t in enumerate(schnitte):
            paar = []
            for k, zeit in enumerate((max(t - 2 / plan.fps, 0), t + 2 / plan.fps)):
                out = Path(tmp) / f"{n}_{k}.png"
                subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{zeit:.3f}", "-i", str(video),
                                "-frames:v", "1", "-vf", f"scale={breite}:-2", str(out)])
                paar.append(Image.open(out).convert("RGB") if out.exists() else Image.new("RGB", (breite, 135), "gray"))
            h = paar[0].height
            kachel = Image.new("RGB", (breite * 2 + 6, h + 24), "white")
            kachel.paste(paar[0], (0, 24))
            kachel.paste(paar[1], (breite + 6, 24))
            ImageDraw.Draw(kachel).text((4, 3), f"Schnitt {n + 1} · {zeitcode(t)} · {plan.haupt[n]['id']}→{plan.haupt[n + 1]['id']}",
                                        fill="black", font=schrift)
            kacheln.append(kachel)
        spalten, pro_bogen = 3, 24
        for s in range(0, len(kacheln), pro_bogen):
            teil = kacheln[s:s + pro_bogen]
            kw, kh = teil[0].width, max(k.height for k in teil)
            zeilen = (len(teil) + spalten - 1) // spalten
            bogen = Image.new("RGB", (spalten * (kw + 12), zeilen * (kh + 12)), (230, 230, 230))
            for i, k in enumerate(teil):
                bogen.paste(k, ((i % spalten) * (kw + 12), (i // spalten) * (kh + 12)))
            pfad = ziel_stamm.with_name(f"{ziel_stamm.name}_schnitte_{s // pro_bogen + 1:02d}.jpg")
            bogen.save(pfad, quality=82)
            boegen.append(pfad)
    return boegen


# ---------------------------------------------------------------- Untertitel

def srt_zeit(t: str) -> float:
    h, m, rest = t.strip().split(":")
    s, ms = rest.replace(".", ",").split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def untertitel_pruefen(srt: Path, b: Befunde) -> None:
    bloecke = [x for x in srt.read_text(encoding="utf-8").strip().split("\n\n") if x.strip()]
    vorher_ende = -1.0
    for blk in bloecke:
        zeilen = blk.strip().splitlines()
        zeit = next((z for z in zeilen if "-->" in z), None)
        if not zeit:
            continue
        a, e = (srt_zeit(x) for x in zeit.split("-->"))
        text = zeilen[zeilen.index(zeit) + 1:]
        dauer = e - a
        zeichen = sum(len(z) for z in text)
        tc = zeitcode(a)
        if dauer < 0.7:
            b.add("WARNUNG", "Untertitel", f"{tc}: nur {dauer:.2f} s sichtbar")
        if any(len(z) > 42 for z in text):
            b.add("WARNUNG", "Untertitel", f"{tc}: Zeile länger als 42 Zeichen")
        if len(text) > 2:
            b.add("WARNUNG", "Untertitel", f"{tc}: mehr als 2 Zeilen")
        if dauer > 0 and zeichen / dauer > 21:
            b.add("HINWEIS", "Untertitel", f"{tc}: {zeichen / dauer:.0f} Zeichen/s – schwer lesbar")
        if a < vorher_ende - 0.01:
            b.add("FEHLER", "Untertitel", f"{tc}: überlappt mit vorherigem Untertitel")
        vorher_ende = e


def main() -> None:
    p = argparse.ArgumentParser(description="Qualitätsprüfung vor der Abgabe")
    p.add_argument("plan", type=Path)
    p.add_argument("--projekt", type=Path)
    p.add_argument("--video", type=Path)
    p.add_argument("--untertitel", type=Path)
    p.add_argument("--ziel-lufs", type=float, default=-14.0)
    p.add_argument("--final", action="store_true")
    a = p.parse_args()
    brauche("ffmpeg")
    plan = Plan(a.plan, a.projekt)
    b = Befunde()
    plan_pruefen(plan, b, a.final)
    video = a.video or vorschau_datei(plan.projekt, plan.pfad.stem)
    boegen = []
    ziel = struktur_pfad(plan.projekt, "analyse") / f"pruefung_{plan.pfad.stem}"
    ziel.parent.mkdir(parents=True, exist_ok=True)
    if video.exists():
        video_pruefen(plan, video, b, a.ziel_lufs)
        boegen = schnitt_kontaktbogen(plan, video, ziel)
    else:
        b.add("HINWEIS", "Video", f"Keine Vorschau gefunden ({video.name}) – Videoprüfung übersprungen")
    srt = a.untertitel or struktur_pfad(plan.projekt, "untertitel") / f"{plan.pfad.stem}_untertitel.srt"
    if srt.exists():
        untertitel_pruefen(srt, b)
    reihenfolge = {"FEHLER": 0, "WARNUNG": 1, "HINWEIS": 2, "OK": 3}
    b.liste.sort(key=lambda x: reihenfolge[x[0]])
    z = [f"# Prüfung {plan.daten.get('projekt')} – {plan.pfad.stem}", "",
         f"{b.anzahl('FEHLER')} Fehler · {b.anzahl('WARNUNG')} Warnungen · {b.anzahl('HINWEIS')} Hinweise", "",
         "| Stufe | Bereich | Befund |", "|---|---|---|"]
    z += [f"| {s} | {bereich} | {t.replace('|', '/')} |" for s, bereich, t in b.liste]
    if boegen:
        z += ["", "Schnitt-Kontaktbögen (je Schnitt: links letztes Bild davor, rechts erstes danach):"] + [f"- {x.name}" for x in boegen]
    ziel.with_suffix(".md").write_text("\n".join(z) + "\n", encoding="utf-8")
    print("\n".join(z))
    print(f"\nBericht: {ziel.with_suffix('.md')}")
    sys.exit(1 if b.anzahl("FEHLER") else 0)


if __name__ == "__main__":
    main()
