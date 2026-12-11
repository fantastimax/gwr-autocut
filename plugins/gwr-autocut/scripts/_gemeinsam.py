"""Gemeinsame Hilfsfunktionen für die GWR-Videoschnitt-Skripte."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

VIDEO_ENDUNGEN = {".mp4", ".mov", ".mxf", ".m4v", ".avi", ".mkv", ".mts", ".m2ts", ".webm", ".braw", ".r3d"}
AUDIO_ENDUNGEN = {".wav", ".mp3", ".aac", ".m4a", ".aif", ".aiff", ".flac"}
BILD_ENDUNGEN = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}


def fehler(text: str, code: int = 1) -> None:
    print(f"FEHLER: {text}", file=sys.stderr)
    sys.exit(code)


def brauche(programm: str) -> str:
    pfad = shutil.which(programm)
    if not pfad:
        fehler(f"'{programm}' wurde nicht gefunden. Bitte zuerst den Setup-Check ausführen (doctor.py).")
    return pfad


def ffprobe(datei: Path) -> dict:
    """Liest Metadaten einer Mediendatei. Gibt ein vereinfachtes Dict zurück."""
    brauche("ffprobe")
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(datei),
    ]
    roh = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    video = next((s for s in roh.get("streams", []) if s.get("codec_type") == "video"
                  and s.get("disposition", {}).get("attached_pic", 0) == 0), None)
    audio = next((s for s in roh.get("streams", []) if s.get("codec_type") == "audio"), None)
    dauer = float(roh.get("format", {}).get("duration") or (video or audio or {}).get("duration") or 0)
    info = {
        "datei": str(datei),
        "dauer": round(dauer, 3),
        "hat_video": video is not None,
        "hat_ton": audio is not None,
    }
    if video:
        fps = Fraction(video.get("avg_frame_rate") or video.get("r_frame_rate") or "25/1")
        if fps == 0:
            fps = Fraction(video.get("r_frame_rate") or "25/1")
        rotation = 0
        for sd in video.get("side_data_list", []) or []:
            if "rotation" in sd:
                rotation = int(sd["rotation"])
        rotation = int(video.get("tags", {}).get("rotate", rotation))
        b, h = int(video.get("width", 0)), int(video.get("height", 0))
        if abs(rotation) in (90, 270):
            b, h = h, b
        info.update({
            "breite": b, "hoehe": h,
            # gespeicherte (ungedrehte) Masse + Drehung laut Metadaten, z. B. -90 bei Handy-Hochkant
            "roh_breite": int(video.get("width", 0)), "roh_hoehe": int(video.get("height", 0)),
            "rotation": rotation,
            "fps": round(float(fps), 3), "fps_bruch": f"{fps.numerator}/{fps.denominator}",
            "codec": video.get("codec_name"),
        })
    if audio:
        info.update({
            "ton_kanaele": int(audio.get("channels", 0)),
            "ton_rate": int(audio.get("sample_rate", 48000)),
        })
    return info


def zeitcode(sekunden: float, fps: float | None = None) -> str:
    """Sekunden -> mm:ss.ss bzw. hh:mm:ss.ss (lesbar, nicht SMPTE)."""
    if sekunden < 0:
        sekunden = 0
    h = int(sekunden // 3600)
    m = int((sekunden % 3600) // 60)
    s = sekunden % 60
    if h:
        return f"{h:d}:{m:02d}:{s:05.2f}"
    return f"{m:02d}:{s:05.2f}"


def lade_json(pfad: Path) -> dict:
    try:
        return json.loads(Path(pfad).read_text(encoding="utf-8"))
    except FileNotFoundError:
        fehler(f"Datei nicht gefunden: {pfad}")
    except json.JSONDecodeError as e:
        fehler(f"{pfad} ist kein gültiges JSON: {e}")
    return {}


def speichere_json(pfad: Path, daten) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")


def mediendateien(ordner: Path, endungen=VIDEO_ENDUNGEN) -> list[Path]:
    if not ordner.exists():
        return []
    return sorted(p for p in ordner.rglob("*")
                  if p.is_file() and p.suffix.lower() in endungen and not p.name.startswith("."))


def clip_id(datei: Path, basis: Path) -> str:
    """Stabiler, dateisystemfreundlicher Name für den Analyse-Ordner eines Clips."""
    try:
        rel = datei.relative_to(basis)
    except ValueError:
        rel = Path(datei.name)
    teile = list(rel.with_suffix("").parts)
    if len(teile) > 1 and teile[0] == "00 Material":
        teile = teile[1:]          # 00 Material/A001.mp4 -> A001
        if len(teile) > 1 and teile[0] == "08 Aufbereitet":
            teile = ["aufbereitet"] + teile[1:]
        elif len(teile) > 1 and teile[0] == "02 KI-Videos":
            teile = ["generiert"] + teile[1:]
        elif len(teile) > 1 and teile[0][:2].isdigit() and teile[0][2:3] == " ":
            teile = [teile[0][3:]] + teile[1:]   # 05 Musik/x.mp3 -> Musik__x
    if len(teile) > 1 and teile[0] in ("material", "aufbereitet"):
        teile = teile[1:]          # 00 Material/08 Aufbereitet/A001.mov -> A001 (gleiche Zeiten wie das Original)
        # Reframing-Varianten haben dieselben Zeiten wie das Original
        for endung in ("_9x16", "_4x5", "_1x1", "_16x9"):
            if teile[-1].endswith(endung):
                teile[-1] = teile[-1][: -len(endung)]
    elif len(teile) > 1 and teile[0] == "generiert":
        teile[0] = "gen"           # generiert/szene01.mp4 -> gen__szene01
    return "__".join(teile).replace(" ", "_")
