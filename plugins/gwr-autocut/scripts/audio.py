#!/usr/bin/env python3
"""Audio-Feinschliff vor dem Schnitt und Lautheitsmessung.

  aufbereiten <projekt> [--nur DATEI] [--profil sprache|stark|musik] [--brumm 50|60] [--ziel -16]
      Bereinigt den Ton jedes Clips (Trittschall-Filter, Rauschminderung, Präsenz, Kompressor,
      Lautheit nach EBU R128 in zwei Durchgängen, Limiter). Das Bild wird nur kopiert, nicht neu
      kodiert. Ergebnis: aufbereitet/<gleicher Pfad wie in material/>.mov (bzw. .wav bei reinem Ton).
      Zeiten bleiben identisch -> Transkript und Schnittplan-Zeiten gelten weiter.
  messen <datei>
      Gibt integrierte Lautheit (LUFS), True Peak und Lautheitsumfang aus.

Profile:
  sprache  Standard für Interview/Moderation/Vlog-Ton
  stark    wie sprache, aber kräftigere Rauschminderung (Wind, Lüfter, Straße)
  musik    nur Lautheit angleichen (Atmo, Musik, Live-Ton) – keine Rauschminderung
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import ausgangsmaterial, pfad  # noqa: E402
from _gemeinsam import AUDIO_ENDUNGEN, VIDEO_ENDUNGEN, brauche, fehler, ffprobe, mediendateien  # noqa: E402

PROFILE = {
    "sprache": "highpass=f=80,afftdn=nr=12:nf=-30:tn=1,equalizer=f=3000:t=q:w=1.2:g=2,"
               "acompressor=threshold=-20dB:ratio=3:attack=10:release=150",
    "stark": "highpass=f=100,afftdn=nr=24:nf=-25:tn=1,lowpass=f=12000,equalizer=f=3000:t=q:w=1.2:g=2.5,"
             "acompressor=threshold=-22dB:ratio=3.5:attack=8:release=150",
    "musik": "highpass=f=25",
}


def brumm_filter(netz: int | None) -> str:
    if not netz:
        return ""
    return ",".join(f"bandreject=f={netz * k}:width_type=q:w=8" for k in (1, 2, 3)) + ","


def messen(datei: Path, vorfilter: str = "") -> dict:
    kette = (vorfilter + "," if vorfilter else "") + "loudnorm=print_format=json"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(datei), "-vn", "-af", kette,
                        "-f", "null", "-"], capture_output=True, text=True)
    treffer = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not treffer:
        fehler(f"Lautheit konnte nicht gemessen werden: {datei}")
    return json.loads(treffer.group(0))


def aufbereiten(datei: Path, projekt: Path, profil: str, netz: int | None, ziel_lufs: float) -> Path | None:
    meta = ffprobe(datei)
    if not meta["hat_ton"]:
        print(f"• {datei.name}: kein Ton – übersprungen")
        return None
    try:
        rel = datei.relative_to(pfad(projekt, "material"))
    except ValueError:
        rel = Path(datei.name)
    ziel = pfad(projekt, "aufbereitet") / rel.with_suffix(".mov" if meta["hat_video"] else ".wav")
    ziel.parent.mkdir(parents=True, exist_ok=True)
    vor = brumm_filter(netz) + PROFILE[profil]
    m = messen(datei, vor)
    lufs = float(m["input_i"])
    if lufs < -70:  # praktisch Stille
        print(f"• {datei.name}: Ton ist (fast) stumm – übersprungen")
        return None
    norm = (f"loudnorm=I={ziel_lufs}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:"
            f"linear=true")
    kette = f"{vor},{norm},alimiter=limit=0.891:level=false,aresample=48000"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(datei)]
    if meta["hat_video"]:
        cmd += ["-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy"]
    else:
        cmd += ["-map", "0:a:0"]
    cmd += ["-af", kette, "-c:a", "pcm_s24le", "-ar", "48000", str(ziel)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"• {datei.name}: FEHLER\n{r.stderr[-800:]}")
        return None
    nach = messen(ziel)
    print(f"• {datei.name}: {lufs:.1f} → {float(nach['input_i']):.1f} LUFS, Peak {float(nach['input_tp']):.1f} dBTP"
          f"  → {ziel.relative_to(projekt)}")
    return ziel


def main() -> None:
    p = argparse.ArgumentParser(description="Audio-Feinschliff")
    sub = p.add_subparsers(dest="befehl", required=True)
    a = sub.add_parser("aufbereiten")
    a.add_argument("projekt", type=Path)
    a.add_argument("--nur", type=Path)
    a.add_argument("--profil", choices=list(PROFILE), default="sprache")
    a.add_argument("--brumm", type=int, choices=[50, 60], help="Netzbrummen entfernen (EU 50 Hz, US 60 Hz)")
    a.add_argument("--ziel", type=float, default=-16.0, help="Ziel-Lautheit in LUFS (Standard -16)")
    m = sub.add_parser("messen")
    m.add_argument("datei", type=Path)
    args = p.parse_args()
    brauche("ffmpeg")

    if args.befehl == "messen":
        w = messen(args.datei)
        print(f"Lautheit: {float(w['input_i']):.1f} LUFS · True Peak: {float(w['input_tp']):.1f} dBTP · "
              f"Umfang (LRA): {float(w['input_lra']):.1f} LU")
        return
    projekt = args.projekt.resolve()
    dateien = [args.nur.resolve()] if args.nur else ausgangsmaterial(projekt,
                                                                     VIDEO_ENDUNGEN | AUDIO_ENDUNGEN)
    if not dateien:
        fehler("Keine Clips im Ausgangsmaterial ('00 Material') gefunden.")
    fertig = [d for d in (aufbereiten(f, projekt, args.profil, args.brumm, args.ziel) for f in dateien) if d]
    print(f"\n{len(fertig)} Clips aufbereitet. Im Schnittplan '00 Material/…' durch "
          "'00 Material/08 Aufbereitet/….mov' ersetzen.")


if __name__ == "__main__":
    main()
