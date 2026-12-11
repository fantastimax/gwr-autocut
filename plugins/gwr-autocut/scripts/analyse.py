#!/usr/bin/env python3
"""Sichtet Rohmaterial und legt pro Clip ein Analyse-Logbuch an.

Pro Clip entsteht analyse/<clip-id>/ mit:
  meta.json        technische Daten (Dauer, Auflösung, fps, Ton)
  szenen.json      erkannte Schnitte/Szenenwechsel (Sekunden)
  stille.json      Pausen im Ton (Sekunden)
  transkript.json  Segmente mit Wort-Zeitstempeln
  transkript.txt   lesbares Transkript mit Zeitmarken
  woerter.tsv      kompakt: start<TAB>ende<TAB>wort (für präzise Schnitte)
  frames/          Standbilder (Dateiname = Sekunde)
  kontakt_01.jpg   Kontaktbogen mit Zeitmarken (zum schnellen Sichten)
Dazu analyse/uebersicht.md über alle Clips.

Aufruf:
  python analyse.py <projektordner> [--sprache de] [--modell large-v3]
                    [--intervall 3] [--max-frames 60] [--nur DATEI] [--neu]
                    [--ohne-transkript] [--sprecher]
Bereits analysierte Clips werden übersprungen (außer mit --neu).
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import ausgangsmaterial, ordner as struktur_ordner, pfad as struktur_pfad  # noqa: E402
from _gemeinsam import (VIDEO_ENDUNGEN, AUDIO_ENDUNGEN, brauche, clip_id, ffprobe,  # noqa: E402
                        mediendateien, speichere_json, zeitcode, lade_json)

# Hilft Whisper, Füllwörter und Versprecher NICHT wegzuglätten (wichtig fürs Rausschneiden).
FUELLWORT_PROMPT = {
    "de": "Ähm, also, äh, ja, ähm, genau. Und, äh, das ist, ähm, sozusagen, äh, so.",
    "en": "Umm, so, uh, like, you know, I mean, uh, yeah. So, um, basically, uh.",
}


# ---------------------------------------------------------------- Szenen & Stille

def szenen_erkennen(datei: Path, schwelle: float) -> list[float]:
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(datei), "-an",
           "-vf", f"scale=320:-2,select='gt(scene,{schwelle})',showinfo", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True).stderr
    zeiten = [float(m) for m in re.findall(r"pts_time:([0-9.]+)", out)]
    return sorted(set(round(z, 2) for z in zeiten))


def stille_erkennen(datei: Path, db: float = -35, mindauer: float = 0.4) -> list[dict]:
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(datei), "-vn",
           "-af", f"silencedetect=noise={db}dB:d={mindauer}", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", out)]
    endes = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", out)]
    pausen = []
    for i, s in enumerate(starts):
        e = endes[i] if i < len(endes) else None
        pausen.append({"start": round(s, 2), "ende": round(e, 2) if e else None,
                       "dauer": round(e - s, 2) if e else None})
    return pausen


# ---------------------------------------------------------------- Standbilder

def frame_zeiten(dauer: float, szenen: list[float], intervall: float, maximum: int) -> list[float]:
    if dauer <= 0:
        return []
    if dauer / intervall > maximum:
        intervall = dauer / maximum
    import math
    zeiten = [round(t * intervall + intervall / 2, 2) for t in range(math.ceil(dauer / intervall))]
    zeiten = [t for t in zeiten if t < dauer - 0.1]
    zeiten += [round(min(s + 0.5, dauer - 0.1), 2) for s in szenen]
    if not zeiten:
        zeiten = [round(dauer / 2, 2)]
    zeiten = sorted(zeiten)
    gefiltert: list[float] = []
    for t in zeiten:
        if not gefiltert or t - gefiltert[-1] >= min(1.0, intervall / 2):
            gefiltert.append(t)
    return gefiltert[: maximum + len(szenen)]


def frames_ziehen(datei: Path, zeiten: list[float], ziel: Path) -> list[Path]:
    ziel.mkdir(parents=True, exist_ok=True)
    bilder = []
    for t in zeiten:
        out = ziel / f"t{t:08.2f}.jpg"
        if not out.exists():
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t}",
                            "-i", str(datei), "-frames:v", "1", "-vf", "scale=480:-2", "-q:v", "4",
                            str(out)], check=False)
        if out.exists():
            bilder.append(out)
    return bilder


def kontaktbogen(bilder: list[Path], ziel_ordner: Path, titel: str, pro_bogen: int = 24) -> list[Path]:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("  Hinweis: Pillow fehlt – keine Kontaktbögen (pip install pillow).")
        return []
    boegen = []
    spalten, kachel_b = 4, 480
    for n in range(0, len(bilder), pro_bogen):
        teil = bilder[n:n + pro_bogen]
        erste = Image.open(teil[0])
        kachel_h = int(erste.height * kachel_b / erste.width)
        zeilen = (len(teil) + spalten - 1) // spalten
        kopf = 40
        bogen = Image.new("RGB", (spalten * kachel_b, kopf + zeilen * (kachel_h + 28)), "white")
        zeichner = ImageDraw.Draw(bogen)
        try:
            schrift = ImageFont.truetype("DejaVuSans.ttf", 20)
            schrift_klein = ImageFont.truetype("DejaVuSans.ttf", 18)
        except OSError:
            schrift = schrift_klein = ImageFont.load_default()
        zeichner.text((10, 8), f"{titel}  (Bogen {n // pro_bogen + 1})", fill="black", font=schrift)
        for i, pfad in enumerate(teil):
            bild = Image.open(pfad).convert("RGB").resize((kachel_b, kachel_h))
            x, y = (i % spalten) * kachel_b, kopf + (i // spalten) * (kachel_h + 28)
            bogen.paste(bild, (x, y))
            t = float(pfad.stem[1:])
            zeichner.text((x + 6, y + kachel_h + 3), zeitcode(t), fill="black", font=schrift_klein)
        out = ziel_ordner / f"kontakt_{n // pro_bogen + 1:02d}.jpg"
        bogen.save(out, quality=80)
        boegen.append(out)
    return boegen


# ---------------------------------------------------------------- Transkription

class Transkribierer:
    """Nutzt WhisperX (beste Wort-Zeiten), sonst faster-whisper, sonst openai-whisper."""

    def __init__(self, modell: str, sprache: str | None, sprecher: bool):
        self.modell_name, self.sprache, self.sprecher = modell, sprache, sprecher
        self.motor = None
        self._modell = None
        for motor in ("whisperx", "faster_whisper", "whisper"):
            try:
                __import__(motor)
                self.motor = motor
                break
            except ImportError:
                continue

    def verfuegbar(self) -> bool:
        return self.motor is not None

    def _geraet(self) -> tuple[str, str]:
        try:
            import torch
            if torch.cuda.is_available():
                return "cuda", "float16"
        except ImportError:
            pass
        return "cpu", "int8"

    def transkribiere(self, datei: Path) -> dict:
        prompt = FUELLWORT_PROMPT.get((self.sprache or "de")[:2])
        if self.motor == "whisperx":
            return self._whisperx(datei, prompt)
        if self.motor == "faster_whisper":
            return self._faster(datei, prompt)
        return self._openai(datei, prompt)

    def _whisperx(self, datei: Path, prompt: str | None) -> dict:
        import whisperx
        geraet, ct = self._geraet()
        if self._modell is None:
            opts = {"initial_prompt": prompt} if prompt else {}
            self._modell = whisperx.load_model(self.modell_name, geraet, compute_type=ct,
                                               language=self.sprache, asr_options=opts)
        audio = whisperx.load_audio(str(datei))
        erg = self._modell.transcribe(audio, batch_size=8)
        sprache = erg.get("language", self.sprache or "de")
        ausrichter, meta = whisperx.load_align_model(language_code=sprache, device=geraet)
        erg = whisperx.align(erg["segments"], ausrichter, meta, audio, geraet,
                             return_char_alignments=False)
        if self.sprecher and os.environ.get("HF_TOKEN"):
            try:
                from whisperx.diarize import DiarizationPipeline
            except ImportError:
                DiarizationPipeline = whisperx.DiarizationPipeline  # ältere Versionen
            dia = DiarizationPipeline(use_auth_token=os.environ["HF_TOKEN"], device=geraet)
            erg = whisperx.assign_word_speakers(dia(audio), erg)
        segmente = []
        for s in erg["segments"]:
            woerter = [{"wort": w.get("word", "").strip(), "start": w.get("start"), "ende": w.get("end"),
                        "sprecher": w.get("speaker")} for w in s.get("words", [])]
            segmente.append({"start": s.get("start"), "ende": s.get("end"), "text": s.get("text", "").strip(),
                             "sprecher": s.get("speaker"), "woerter": woerter})
        return {"motor": "whisperx", "sprache": sprache, "segmente": segmente}

    def _faster(self, datei: Path, prompt: str | None) -> dict:
        from faster_whisper import WhisperModel
        geraet, ct = self._geraet()
        if self._modell is None:
            self._modell = WhisperModel(self.modell_name, device=geraet, compute_type=ct)
        segs, info = self._modell.transcribe(str(datei), language=self.sprache, word_timestamps=True,
                                             initial_prompt=prompt, vad_filter=False,
                                             condition_on_previous_text=False)
        segmente = []
        for s in segs:
            woerter = [{"wort": w.word.strip(), "start": round(w.start, 3), "ende": round(w.end, 3)}
                       for w in (s.words or [])]
            segmente.append({"start": round(s.start, 3), "ende": round(s.end, 3), "text": s.text.strip(),
                             "woerter": woerter})
        return {"motor": "faster-whisper", "sprache": info.language, "segmente": segmente}

    def _openai(self, datei: Path, prompt: str | None) -> dict:
        import whisper
        if self._modell is None:
            self._modell = whisper.load_model(self.modell_name.replace("-v3", ""))
        erg = self._modell.transcribe(str(datei), language=self.sprache, word_timestamps=True,
                                      initial_prompt=prompt, condition_on_previous_text=False)
        segmente = []
        for s in erg["segments"]:
            woerter = [{"wort": w["word"].strip(), "start": round(w["start"], 3), "ende": round(w["end"], 3)}
                       for w in s.get("words", [])]
            segmente.append({"start": round(s["start"], 3), "ende": round(s["end"], 3),
                             "text": s["text"].strip(), "woerter": woerter})
        return {"motor": "openai-whisper", "sprache": erg.get("language"), "segmente": segmente}


def transkript_dateien(tr: dict, ordner: Path) -> int:
    speichere_json(ordner / "transkript.json", tr)
    zeilen, tsv = [], ["start\tende\twort"]
    anzahl = 0
    for s in tr["segmente"]:
        sp = f" [{s['sprecher']}]" if s.get("sprecher") else ""
        zeilen.append(f"[{zeitcode(s['start'] or 0)}–{zeitcode(s['ende'] or 0)}]{sp} {s['text']}")
        for w in s.get("woerter", []):
            if w.get("start") is None:
                continue
            tsv.append(f"{w['start']:.2f}\t{w['ende']:.2f}\t{w['wort']}")
            anzahl += 1
    (ordner / "transkript.txt").write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    (ordner / "woerter.tsv").write_text("\n".join(tsv) + "\n", encoding="utf-8")
    return anzahl


# ---------------------------------------------------------------- Ablauf

def analysiere(datei: Path, projekt: Path, args, tr: Transkribierer | None) -> dict:
    cid = clip_id(datei, projekt)
    ordner = struktur_pfad(projekt, "analyse") / cid
    fertig = ordner / "meta.json"
    if fertig.exists() and not args.neu:
        print(f"• {cid}: schon analysiert – übersprungen")
        return lade_json(fertig)
    ordner.mkdir(parents=True, exist_ok=True)
    print(f"• {cid}")
    meta = ffprobe(datei)
    meta["clip_id"] = cid
    meta["quelle"] = str(datei.relative_to(projekt)) if datei.is_relative_to(projekt) else str(datei)

    szenen = []
    if meta["hat_video"]:
        szenen = szenen_erkennen(datei, args.schwelle)
        speichere_json(ordner / "szenen.json", szenen)
        zeiten = frame_zeiten(meta["dauer"], szenen, args.intervall, args.max_frames)
        bilder = frames_ziehen(datei, zeiten, ordner / "frames")
        boegen = kontaktbogen(bilder, ordner, f"{cid}  ·  {zeitcode(meta['dauer'])}")
        meta["frames"] = len(bilder)
        meta["kontaktboegen"] = [b.name for b in boegen]
        print(f"   {len(szenen)} Szenenwechsel, {len(bilder)} Standbilder")

    if meta["hat_ton"]:
        stille = stille_erkennen(datei)
        speichere_json(ordner / "stille.json", stille)
        meta["pausen"] = len(stille)
        if tr and tr.verfuegbar() and not args.ohne_transkript:
            print(f"   transkribiere mit {tr.motor} …")
            try:
                daten = tr.transkribiere(datei)
                meta["woerter"] = transkript_dateien(daten, ordner)
                meta["sprache"] = daten.get("sprache")
                print(f"   {meta['woerter']} Wörter")
            except Exception as e:  # Transkription darf die Analyse nicht abbrechen
                meta["transkript_fehler"] = str(e)
                print(f"   Transkription fehlgeschlagen: {e}")

    speichere_json(fertig, meta)
    return meta


def uebersicht(projekt: Path, metas: list[dict]) -> None:
    z = ["# Material-Übersicht", "",
         "| Clip | Dauer | Format | fps | Ton | Szenen | Wörter | Anfang des Transkripts |",
         "|---|---|---|---|---|---|---|---|"]
    for m in metas:
        ordner = struktur_pfad(projekt, "analyse") / m["clip_id"]
        anfang = ""
        txt = ordner / "transkript.txt"
        if txt.exists():
            erste = txt.read_text(encoding="utf-8").splitlines()[:1]
            anfang = erste[0].split("] ", 1)[-1][:70] if erste else ""
        szenen = len(lade_json(ordner / "szenen.json")) if (ordner / "szenen.json").exists() else "–"
        fmt = f"{m.get('breite', '–')}×{m.get('hoehe', '–')}" if m.get("hat_video") else "nur Ton"
        z.append(f"| {m['clip_id']} | {zeitcode(m['dauer'])} | {fmt} | {m.get('fps', '–')} | "
                 f"{'ja' if m.get('hat_ton') else 'nein'} | {szenen} | {m.get('woerter', '–')} | "
                 f"{anfang.replace('|', '/')} |")
    gesamt = sum(m["dauer"] for m in metas)
    z += ["", f"{len(metas)} Clips, Gesamtlänge {zeitcode(gesamt)}.", ""]
    struktur_ordner(projekt, "analyse")
    (struktur_pfad(projekt, "analyse") / "uebersicht.md").write_text("\n".join(z), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description="Rohmaterial sichten und loggen")
    p.add_argument("projekt", type=Path)
    p.add_argument("--ordner", nargs="*", default=None,
                   help="Unterordner mit Medien, relativ zum Projekt (Standard: Ausgangsmaterial in "
                        "'00 Material' + '00 Material/02 KI-Videos')")
    p.add_argument("--nur", type=Path, help="nur diese eine Datei analysieren")
    p.add_argument("--sprache", default="de", help="Sprache fürs Transkript (de, en, … oder 'auto')")
    p.add_argument("--modell", default="large-v3", help="Whisper-Modell (z. B. large-v3, medium, small)")
    p.add_argument("--intervall", type=float, default=3.0, help="Sekunden zwischen Standbildern")
    p.add_argument("--max-frames", type=int, default=60, help="max. reguläre Standbilder pro Clip")
    p.add_argument("--schwelle", type=float, default=0.3, help="Empfindlichkeit Szenenerkennung (0–1)")
    p.add_argument("--neu", action="store_true", help="auch bereits analysierte Clips neu analysieren")
    p.add_argument("--ohne-transkript", action="store_true")
    p.add_argument("--sprecher", action="store_true", help="Sprechertrennung (WhisperX + HF_TOKEN)")
    args = p.parse_args()

    brauche("ffmpeg")
    projekt = args.projekt.resolve()
    if args.nur:
        dateien = [args.nur.resolve()]
    else:
        dateien = []
        endungen = VIDEO_ENDUNGEN | AUDIO_ENDUNGEN
        if args.ordner is None:
            dateien = ausgangsmaterial(projekt, endungen) + mediendateien(struktur_pfad(projekt, "ki_videos"), endungen)
        else:
            for o in args.ordner:
                dateien += mediendateien(projekt / o, endungen)
    if not dateien:
        print("Keine Mediendateien gefunden. Liegt das Material in", struktur_pfad(projekt, "material"), "?")
        sys.exit(1)

    tr = None
    if not args.ohne_transkript:
        tr = Transkribierer(args.modell, None if args.sprache == "auto" else args.sprache, args.sprecher)
        if not tr.verfuegbar():
            print("Hinweis: kein Whisper installiert – Analyse läuft ohne Transkript. "
                  "Installieren: pip install faster-whisper  (oder whisperx)")

    metas = [analysiere(d, projekt, args, tr) for d in dateien]
    # Übersicht immer über alle bisher analysierten Clips
    alle = [lade_json(m) for m in sorted(struktur_pfad(projekt, "analyse").glob("*/meta.json"))]
    uebersicht(projekt, alle)
    print(f"\nFertig: {len(metas)} Clips. Übersicht: {struktur_pfad(projekt, 'analyse') / 'uebersicht.md'}")


if __name__ == "__main__":
    main()
