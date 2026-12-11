#!/usr/bin/env python3
"""Reframing: macht aus Querformat-Clips Hochformat (9:16), 4:5 oder 1:1 – der Ausschnitt folgt Gesichtern.

  python reframe.py <clip> [--format 9:16|4:5|1:1] [--projekt <ordner>] [--ruhig 0.5] [--position mitte]
                    [--nur-analyse] [--kontrolle]

- Erkennt Gesichter (OpenCV) ca. 5× pro Sekunde, sonst folgt der Ausschnitt der Bewegung, sonst bleibt er stehen.
- "Kameramann-Glättung": Totzone + weiches Nachführen, bei Szenenwechseln harter Sprung statt Schwenk.
- Ergebnis: aufbereitet/<clip>_9x16.mp4 (1080×1920; Zeiten identisch zum Original -> Transkript passt weiter)
  plus <name>.track.json. Mit --kontrolle ein Kontrollbild mit eingezeichnetem Ausschnitt (zum Prüfen).
- --position links|mitte|rechts erzwingt einen festen Ausschnitt (ohne Erkennung).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import pfad as struktur_pfad, projekt_von  # noqa: E402
from _gemeinsam import brauche, clip_id, fehler, ffprobe, speichere_json  # noqa: E402

FORMATE = {"9:16": (1080, 1920, "9x16"), "4:5": (1080, 1350, "4x5"), "1:1": (1080, 1080, "1x1")}
ABTAST_FPS = 5


def frames_lesen(datei: Path, breite: int, hoehe: int):
    import numpy as np
    proc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(datei), "-vf",
                             f"fps={ABTAST_FPS},scale={breite}:{hoehe}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                            stdout=subprocess.PIPE)
    groesse = breite * hoehe
    while True:
        roh = proc.stdout.read(groesse)
        if len(roh) < groesse:
            break
        yield np.frombuffer(roh, dtype=np.uint8).reshape(hoehe, breite)
    proc.wait()


def kaskaden_laden():
    """Haar-Kaskaden suchen (opencv-python 4.x liefert sie mit). Fehlen sie: nur Bewegungsverfolgung."""
    import cv2
    ordner = [Path(getattr(getattr(cv2, "data", None), "haarcascades", "") or "."),
              Path(__file__).resolve().parent.parent / "vorlagen" / "opencv",
              Path("/usr/share/opencv4/haarcascades"), Path("/usr/local/share/opencv4/haarcascades"),
              Path("/opt/homebrew/share/opencv4/haarcascades")]
    def laden(name):
        for o in ordner:
            f = o / name
            if f.exists():
                k = cv2.CascadeClassifier(str(f))
                if not k.empty():
                    return k
        return None
    frontal, profil = laden("haarcascade_frontalface_default.xml"), laden("haarcascade_profileface.xml")
    if not frontal:
        print("  Hinweis: Gesichtserkennung nicht verfügbar (OpenCV ohne Haar-Kaskaden) – folge nur der Bewegung.\n"
              "  Abhilfe: python3 -m pip install \"opencv-python<5\"")
    return frontal, profil


def ziele_erkennen(datei: Path, meta: dict) -> tuple[list[float | None], list[bool]]:
    """Pro Abtastbild: horizontale Zielposition (0–1) oder None; dazu Szenenwechsel-Flags."""
    import cv2
    import numpy as np
    b = 480
    h = int(round(meta["hoehe"] * b / meta["breite"] / 2)) * 2
    frontal, profil = kaskaden_laden()
    ziele, schnitte, vorher, letzte_x = [], [], None, None
    for bild in frames_lesen(datei, b, h):
        schnitt = False
        bewegung_x = None
        if vorher is not None:
            diff = cv2.absdiff(bild, vorher)
            if diff.mean() > 40:
                schnitt = True
            else:
                maske = diff > 25
                if maske.mean() > 0.01:
                    spalten = maske.sum(axis=0)
                    bewegung_x = float((spalten * np.arange(b)).sum() / max(spalten.sum(), 1)) / b
        vorher = bild
        min_g = max(24, h // 12)
        gesichter = list(frontal.detectMultiScale(bild, 1.15, 5, minSize=(min_g, min_g))) if frontal else []
        if not gesichter and profil:
            gesichter = list(profil.detectMultiScale(bild, 1.15, 5, minSize=(min_g, min_g)))
            gesichter += [(b - x - w, y, w, hh) for (x, y, w, hh) in
                          profil.detectMultiScale(cv2.flip(bild, 1), 1.15, 5, minSize=(min_g, min_g))]
        if gesichter:
            # größtes Gesicht; bei ähnlich großen das, das dem letzten Ziel am nächsten ist
            gesichter.sort(key=lambda g: -g[2] * g[3])
            groesste = gesichter[0][2] * gesichter[0][3]
            kandidaten = [g for g in gesichter if g[2] * g[3] > 0.6 * groesste]
            if letzte_x is not None and not schnitt:
                kandidaten.sort(key=lambda g: abs((g[0] + g[2] / 2) / b - letzte_x))
            x, y, w, hh = kandidaten[0]
            ziel = (x + w / 2) / b
        else:
            ziel = bewegung_x
        if ziel is not None:
            letzte_x = ziel
        ziele.append(ziel)
        schnitte.append(schnitt)
    return ziele, schnitte


def glaetten(ziele, schnitte, crop_anteil: float, ruhig: float) -> list[float]:
    """Glättung über den ganzen Clip (keine Verzögerung):
    Lücken füllen -> pro Szene weich zeichnen (Gauß, ruhig = Sigma in s) -> Totzone ("faule Kamera"):
    Der Ausschnitt bewegt sich nur, wenn das Ziel die ruhige Mitte verlässt."""
    import numpy as np
    n = len(ziele)
    if n == 0:
        return []
    werte = list(ziele)
    letzter = next((z for z in werte if z is not None), 0.5)
    for i in range(n):                      # vorwärts füllen
        if werte[i] is None:
            werte[i] = letzter
        letzter = werte[i]
    arr = np.array(werte, dtype=float)
    grenzen = [0] + [i for i, s in enumerate(schnitte) if s] + [n]
    glatt = np.empty(n)
    sigma = max(ruhig * ABTAST_FPS, 0.5)
    kern_x = np.arange(-int(3 * sigma), int(3 * sigma) + 1)
    kern = np.exp(-0.5 * (kern_x / sigma) ** 2)
    for a, b in zip(grenzen, grenzen[1:]):
        if b <= a:
            continue
        stueck = arr[a:b]
        rand = len(kern_x) // 2
        gepolstert = np.pad(stueck, rand, mode="edge")
        glatt[a:b] = np.convolve(gepolstert, kern / kern.sum(), mode="valid")[: b - a]
    halb, totzone = crop_anteil / 2, crop_anteil * 0.15
    aus, pos = [], glatt[0]
    for i in range(n):
        if schnitte[i]:
            pos = glatt[i]
        pos = min(max(pos, glatt[i] - totzone), glatt[i] + totzone)
        pos = min(max(pos, halb), 1 - halb)
        aus.append(float(pos))
    return aus


def main() -> None:
    p = argparse.ArgumentParser(description="Reframing auf Hochformat")
    p.add_argument("clip", type=Path)
    p.add_argument("--format", choices=list(FORMATE), default="9:16")
    p.add_argument("--projekt", type=Path)
    p.add_argument("--ruhig", type=float, default=0.5, help="Glättung in Sekunden (0.2 lebendig – 1.5 sehr ruhig)")
    p.add_argument("--position", choices=["links", "mitte", "rechts"])
    p.add_argument("--nur-analyse", action="store_true")
    p.add_argument("--kontrolle", action="store_true")
    a = p.parse_args()
    brauche("ffmpeg")
    clip = a.clip.resolve()
    if not clip.exists():
        fehler(f"Clip nicht gefunden: {clip}")
    projekt = (a.projekt or projekt_von(clip) or clip.parent).resolve()
    meta = ffprobe(clip)
    zb, zh, kuerzel = FORMATE[a.format]
    W, H = meta["breite"], meta["hoehe"]
    cw = min(W, int(round(H * zb / zh / 2)) * 2)
    ch = H if cw < W else min(H, int(round(W * zh / zb / 2)) * 2)
    if cw >= W and ch >= H:
        fehler("Der Clip hat schon das Zielformat oder ist schmaler – kein Reframing nötig.")
    anteil = cw / W

    if a.position:
        mitte = {"links": anteil / 2, "mitte": 0.5, "rechts": 1 - anteil / 2}[a.position]
        spur = [mitte]
        zeiten = [0.0]
    else:
        try:
            import cv2  # noqa: F401
            import numpy  # noqa: F401
        except ImportError:
            fehler("OpenCV fehlt: python3 -m pip install opencv-python numpy  (oder --position mitte nutzen)")
        print(f"Analysiere {clip.name} …")
        ziele, schnitte = ziele_erkennen(clip, meta)
        spur = glaetten(ziele, schnitte, anteil, a.ruhig)
        zeiten = [i / ABTAST_FPS for i in range(len(spur))]
        treffer = sum(z is not None for z in ziele)
        print(f"  {len(ziele)} Abtastbilder, Ziel erkannt in {treffer} ({100 * treffer / max(len(ziele), 1):.0f} %)")

    rel = clip_id(clip, projekt)
    ziel_video = struktur_pfad(projekt, "aufbereitet") / f"{rel}_{kuerzel}.mp4"
    ziel_video.parent.mkdir(parents=True, exist_ok=True)
    xs = [int(round(min(max(m * W - cw / 2, 0), W - cw))) for m in spur]
    speichere_json(ziel_video.with_suffix(".track.json"),
                   {"quelle": str(clip), "format": a.format, "crop": [cw, ch], "zeiten": zeiten, "x": xs})

    if a.kontrolle and len(xs) > 1:
        from PIL import Image, ImageDraw
        auswahl = [int(i * (len(xs) - 1) / 5) for i in range(6)]
        kacheln = []
        for i in auswahl:
            out = ziel_video.with_name(f"_k{i}.png")
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{zeiten[i]:.2f}", "-i",
                            str(clip), "-frames:v", "1", "-vf", "scale=480:-2", str(out)])
            if out.exists():
                bild = Image.open(out).convert("RGB")
                f = 480 / W
                ImageDraw.Draw(bild).rectangle([xs[i] * f, 0, (xs[i] + cw) * f, bild.height - 1], outline="yellow", width=3)
                kacheln.append(bild)
                out.unlink()
        if kacheln:
            bogen = Image.new("RGB", (480 * 3, kacheln[0].height * 2), "white")
            for n, k in enumerate(kacheln):
                bogen.paste(k, ((n % 3) * 480, (n // 3) * k.height))
            bogen.save(ziel_video.with_suffix(".kontrolle.jpg"), quality=80)
            print(f"  Kontrollbild: {ziel_video.with_suffix('.kontrolle.jpg')}")

    if a.nur_analyse:
        return
    befehle = ziel_video.with_suffix(".cmd")
    y0 = (H - ch) // 2
    befehle.write_text("".join(f"{t:.3f} crop x {x};\n" for t, x in zip(zeiten, xs)), encoding="ascii")
    vf = f"sendcmd=f={befehle.name},crop={cw}:{ch}:{xs[0]}:{y0},scale={zb}:{zh}:flags=lanczos,setsar=1"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(clip), "-vf", vf,
           "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p"]
    cmd += (["-c:a", "aac", "-b:a", "256k"] if meta["hat_ton"] else ["-an"]) + [ziel_video.name]
    r = subprocess.run(cmd, cwd=ziel_video.parent, capture_output=True, text=True)
    befehle.unlink(missing_ok=True)
    if r.returncode:
        fehler("Rendern fehlgeschlagen:\n" + r.stderr[-1500:])
    print(f"Hochformat-Clip: {ziel_video}  ({zb}×{zh})")


if __name__ == "__main__":
    main()
