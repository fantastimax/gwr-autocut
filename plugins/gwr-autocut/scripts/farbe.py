#!/usr/bin/env python3
"""Farbe & Looks: Clips vermessen, Looks vergleichen, Angleichung vorschlagen.

  python farbe.py looks
      Listet verfügbare Looks (.cube) aus <plugin>/looks und <projekt>/looks.
  python farbe.py messen <projekt|clip> [--referenz CLIP-ID]
      Helligkeit, Kontrast, Sättigung, Farbstich, ausgefressene Lichter/abgesoffene Schatten pro Clip.
      Mit --referenz: Vorschlag für "farbe": {...} im Schnittplan, um Clips an die Referenz anzugleichen.
  python farbe.py vergleich <clip> --zeit 3.0 [--looks gwr_warm filmisch …] [-o vergleich.jpg]
      Ein Standbild mit allen Looks nebeneinander (beschriftet) – zum Auswählen mit dem Nutzer.
  python farbe.py lut <name> [--waerme 0.1] [--saettigung 1.1] [--kontrast 1.1] [--schatten-blau 0.05] …
      Erzeugt einen eigenen Look als .cube-Datei in <projekt>/looks bzw. dem aktuellen Ordner.

Looks werden im Schnittplan über "sequenz": {"look": "gwr_warm"} oder pro Segment "look": "…" gesetzt
(Vorschau wendet sie an; in Premiere als Lumetri-LUT anwenden).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import ausgangsmaterial, ordner as struktur_ordner, pfad as struktur_pfad, projekt_von  # noqa: E402
from _kunden import lade_profil  # noqa: E402
from _gemeinsam import VIDEO_ENDUNGEN, brauche, clip_id, fehler, ffprobe, mediendateien  # noqa: E402

LOOKS = Path(__file__).resolve().parent.parent / "looks"


# ---------------------------------------------------------------- LUT erzeugen

def lut_schreiben(pfad: Path, titel: str, waerme=0.0, tint=0.0, saettigung=1.0, kontrast=1.0, gamma=1.0,
                  schatten_blau=0.0, lichter_orange=0.0, schwarz_anheben=0.0, sw=False, groesse=33) -> None:
    import numpy as np
    n = groesse
    g = np.linspace(0, 1, n)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")  # .cube: R läuft am schnellsten
    rgb = np.stack([r, gg, b], axis=-1).reshape(-1, 3)
    # Weißabgleich
    rgb = rgb * np.array([1 + waerme, 1 + tint * 0.5, 1 - waerme])
    # Kontrast als S-Kurve um 0.5
    rgb = 0.5 + (rgb - 0.5) * kontrast
    rgb = np.clip(rgb, 0, 1) ** (1 / gamma)
    luma = (rgb @ np.array([0.2126, 0.7152, 0.0722]))[:, None]
    # Split-Toning
    schatten = np.clip(1 - luma * 2, 0, 1)
    lichter = np.clip(luma * 2 - 1, 0, 1)
    rgb = rgb + schatten * np.array([-0.5, 0.0, 1.0]) * schatten_blau + lichter * np.array([1.0, 0.45, -0.6]) * lichter_orange
    # Sättigung
    luma = (rgb @ np.array([0.2126, 0.7152, 0.0722]))[:, None]
    rgb = luma + (rgb - luma) * (0 if sw else saettigung)
    rgb = schwarz_anheben + rgb * (1 - schwarz_anheben)
    rgb = np.clip(rgb, 0, 1)
    zeilen = [f'TITLE "{titel}"', f"LUT_3D_SIZE {n}", "DOMAIN_MIN 0 0 0", "DOMAIN_MAX 1 1 1"]
    zeilen += [f"{x:.6f} {y:.6f} {z:.6f}" for x, y, z in rgb]
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text("\n".join(zeilen) + "\n", encoding="ascii")


# ---------------------------------------------------------------- Messen

def standbilder(datei: Path, anzahl: int = 6) -> list:
    from PIL import Image
    dauer = ffprobe(datei)["dauer"]
    bilder = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(anzahl):
            t = dauer * (i + 0.5) / anzahl
            out = Path(tmp) / f"{i}.png"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(datei),
                            "-frames:v", "1", "-vf", "scale=320:-2", str(out)])
            if out.exists():
                bilder.append(Image.open(out).convert("RGB").copy())
    return bilder


def kennwerte(bilder: list) -> dict:
    import numpy as np
    a = np.concatenate([np.asarray(b, dtype=np.float32).reshape(-1, 3) / 255 for b in bilder])
    luma = a @ np.array([0.2126, 0.7152, 0.0722])
    mx, mn = a.max(axis=1), a.min(axis=1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    mittel = a.mean(axis=0)
    return {"helligkeit": round(float(luma.mean()), 3), "kontrast": round(float(luma.std()), 3),
            "saettigung": round(float(sat.mean()), 3),
            "stich_rot_blau": round(float(mittel[0] - mittel[2]), 3),
            "stich_gruen": round(float(mittel[1] - (mittel[0] + mittel[2]) / 2), 3),
            "lichter_ausgefressen_%": round(float((luma > 0.98).mean() * 100), 1),
            "schatten_abgesoffen_%": round(float((luma < 0.02).mean() * 100), 1)}


def bewertung(k: dict) -> str:
    hinweise = []
    if k["helligkeit"] < 0.3:
        hinweise.append("dunkel")
    if k["helligkeit"] > 0.65:
        hinweise.append("hell")
    if k["kontrast"] < 0.14:
        hinweise.append("flau (Log/flaches Profil?)")
    if k["saettigung"] < 0.15:
        hinweise.append("blass")
    if k["stich_rot_blau"] > 0.08:
        hinweise.append("warm/orange")
    if k["stich_rot_blau"] < -0.06:
        hinweise.append("kühl/blau")
    if abs(k["stich_gruen"]) > 0.04:
        hinweise.append("grünstich" if k["stich_gruen"] > 0 else "magentastich")
    if k["lichter_ausgefressen_%"] > 3:
        hinweise.append("Lichter ausgefressen")
    if k["schatten_abgesoffen_%"] > 5:
        hinweise.append("Schatten abgesoffen")
    return ", ".join(hinweise) or "unauffällig"


def befehl_messen(ziel: Path, referenz: str | None) -> None:
    brauche("ffmpeg")
    projekt = ziel if ziel.is_dir() else ziel.parent
    dateien = ausgangsmaterial(ziel, VIDEO_ENDUNGEN) if ziel.is_dir() else [ziel]
    werte = {}
    for d in dateien:
        cid = clip_id(d, projekt)
        bilder = standbilder(d)
        if bilder:
            werte[cid] = kennwerte(bilder)
    print(f"{'Clip':24} {'Hell':>5} {'Kontr':>6} {'Sätt':>5} {'R-B':>6}  Bewertung")
    for cid, k in werte.items():
        print(f"{cid:24} {k['helligkeit']:5.2f} {k['kontrast']:6.3f} {k['saettigung']:5.2f} "
              f"{k['stich_rot_blau']:6.3f}  {bewertung(k)}")
    if referenz:
        if referenz not in werte:
            fehler(f"Referenz {referenz} nicht gefunden.")
        r = werte[referenz]
        print(f"\nAngleichung an {referenz} (für \"farbe\" im Schnittplan; nur Vorschau, final in Lumetri):")
        vorschlaege = {}
        for cid, k in werte.items():
            if cid == referenz:
                continue
            v = {"helligkeit": round(r["helligkeit"] - k["helligkeit"], 3),
                 "kontrast": round(min(max(r["kontrast"] / max(k["kontrast"], 1e-3), 0.7), 1.5), 3),
                 "saettigung": round(min(max(r["saettigung"] / max(k["saettigung"], 1e-3), 0.5), 2.0), 3)}
            vorschlaege[cid] = v
            print(f"  {cid}: {json.dumps(v)}")
        struktur_ordner(projekt, "analyse")
        (struktur_pfad(projekt, "analyse") / "farbangleichung.json").write_text(
            json.dumps({"referenz": referenz, "werte": werte, "vorschlaege": vorschlaege}, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- Vergleich

def alle_looks(projekt: Path | None, kunde: str | None = None) -> dict[str, Path]:
    looks = {p.stem: p for p in sorted(LOOKS.glob("*.cube"))}
    profil = lade_profil(kunde)
    if profil and (Path(profil["_pfad"]) / "looks").exists():
        looks.update({p.stem: p for p in sorted((Path(profil["_pfad"]) / "looks").glob("*.cube"))})
    if projekt and struktur_pfad(projekt, "looks").exists():
        looks.update({p.stem: p for p in sorted(struktur_pfad(projekt, "looks").glob("*.cube"))})
    return looks


def befehl_vergleich(clip: Path, zeit: float, namen: list[str] | None, ziel: Path, kunde: str | None = None) -> None:
    brauche("ffmpeg")
    from PIL import Image, ImageDraw, ImageFont
    projekt = projekt_von(clip)
    looks = alle_looks(projekt, kunde)
    auswahl = ["original"] + (namen or list(looks))
    kacheln = []
    with tempfile.TemporaryDirectory() as tmp:
        for name in auswahl:
            out = Path(tmp) / f"{name}.png"
            vf = "scale=640:-2"
            if name != "original":
                if name not in looks:
                    fehler(f"Look unbekannt: {name}. Verfügbar: {', '.join(looks)}")
                pfad = looks[name].resolve().as_posix().replace(":", "\\:")
                vf = f"lut3d=file={pfad},{vf}"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(zeit), "-i", str(clip),
                            "-frames:v", "1", "-vf", vf, str(out)], check=True)
            bild = Image.open(out).convert("RGB")
            z = ImageDraw.Draw(bild)
            try:
                schrift = ImageFont.truetype("DejaVuSans-Bold.ttf", 22)
            except OSError:
                schrift = ImageFont.load_default()
            z.rectangle([0, 0, 18 + 13 * len(name), 34], fill=(0, 0, 0))
            z.text((8, 5), name, fill="white", font=schrift)
            kacheln.append(bild)
    spalten = 3
    w, h = kacheln[0].size
    zeilen = (len(kacheln) + spalten - 1) // spalten
    raster = Image.new("RGB", (spalten * w, zeilen * h), "white")
    for i, k in enumerate(kacheln):
        raster.paste(k, ((i % spalten) * w, (i // spalten) * h))
    ziel.parent.mkdir(parents=True, exist_ok=True)
    raster.save(ziel, quality=85)
    print(f"Look-Vergleich: {ziel}")


def main() -> None:
    p = argparse.ArgumentParser(description="Farbe & Looks")
    sub = p.add_subparsers(dest="befehl", required=True)
    lk = sub.add_parser("looks")
    lk.add_argument("--projekt", type=Path)
    m = sub.add_parser("messen")
    m.add_argument("ziel", type=Path)
    m.add_argument("--referenz")
    v = sub.add_parser("vergleich")
    v.add_argument("clip", type=Path)
    v.add_argument("--zeit", type=float, default=2.0)
    v.add_argument("--looks", nargs="*")
    v.add_argument("-o", "--ausgabe", type=Path, default=Path("look_vergleich.jpg"))
    v.add_argument("--kunde")
    lt = sub.add_parser("lut")
    lt.add_argument("name")
    lt.add_argument("--ziel", type=Path, help="Ordner (Standard: ./looks; für Kunden: <Kundenprofil>/looks)")
    for opt, std in (("waerme", 0.0), ("tint", 0.0), ("saettigung", 1.0), ("kontrast", 1.0), ("gamma", 1.0),
                     ("schatten-blau", 0.0), ("lichter-orange", 0.0), ("schwarz-anheben", 0.0)):
        lt.add_argument(f"--{opt}", type=float, default=std)
    lt.add_argument("--sw", action="store_true", help="Schwarzweiß")
    a = p.parse_args()

    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError:
        fehler("numpy und Pillow werden benötigt: python3 -m pip install numpy pillow")
    if a.befehl == "looks":
        for name, pfad in alle_looks(a.projekt).items():
            print(f"{name:16} {pfad}")
    elif a.befehl == "messen":
        befehl_messen(a.ziel.resolve(), a.referenz)
    elif a.befehl == "vergleich":
        befehl_vergleich(a.clip, a.zeit, a.looks, a.ausgabe, a.kunde)
    else:
        ziel = (a.ziel or Path("looks")) / f"{a.name}.cube"
        lut_schreiben(ziel, a.name, a.waerme, a.tint, a.saettigung, a.kontrast, a.gamma, a.schatten_blau,
                      a.lichter_orange, a.schwarz_anheben, a.sw)
        print(f"Look geschrieben: {ziel}")


if __name__ == "__main__":
    main()
