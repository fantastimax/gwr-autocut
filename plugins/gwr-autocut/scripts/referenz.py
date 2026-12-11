#!/usr/bin/env python3
"""Referenz-Analyse: vermisst ein Beispielvideo, damit der eigene Schnitt Rhythmus und Look treffen kann.

  python referenz.py <projekt> <url|datei> [--name referenz01] [--ohne-transkript]

- Links (YouTube, Vimeo, Instagram …) werden mit yt-dlp nach <projekt>/00 Material/10 Referenz/ geladen (max. 1080p).
  Nur Videos verwenden, die als Referenz genutzt werden dürfen – sie werden nicht ins Projekt geschnitten.
- Läuft die normale Analyse (Szenen, Transkript, Kontaktbögen) und ergänzt Kennzahlen:
  Einstellungslängen, Schnitte pro Minute, Tempo-Verlauf, Sprechtempo, Helligkeit/Kontrast/Sättigung,
  Farbpalette, Lautheit.
- Ergebnis: analyse/<name>/referenz_bericht.md (+ palette.png)
"""
from __future__ import annotations

import argparse
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import pfad as struktur_pfad  # noqa: E402
from _gemeinsam import brauche, clip_id, fehler, ffprobe, lade_json, zeitcode  # noqa: E402

HIER = Path(__file__).resolve().parent


def laden(url: str, ziel: Path, name: str) -> Path:
    if not shutil.which("yt-dlp"):
        fehler("yt-dlp fehlt: python3 -m pip install yt-dlp  (oder das Video als Datei angeben)")
    ziel.mkdir(parents=True, exist_ok=True)
    vorlage = str(ziel / f"{name}.%(ext)s")
    subprocess.run(["yt-dlp", "-f", "bv*[height<=1080]+ba/b[height<=1080]/b", "--merge-output-format", "mp4",
                    "-o", vorlage, url], check=True)
    treffer = sorted(ziel.glob(f"{name}.*"))
    if not treffer:
        fehler("Download fehlgeschlagen.")
    return treffer[0]


def palette(frames: list[Path], ziel: Path, farben: int = 6) -> list[str]:
    from PIL import Image
    if not frames:
        return []
    bilder = [Image.open(f).convert("RGB").resize((160, 90)) for f in frames[:40]]
    collage = Image.new("RGB", (160, 90 * len(bilder)))
    for i, b in enumerate(bilder):
        collage.paste(b, (0, 90 * i))
    q = collage.quantize(colors=farben, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[: farben * 3]
    anteile = sorted(q.getcolors(), reverse=True)
    hexe = []
    for _, idx in anteile:
        r, g, b = pal[idx * 3: idx * 3 + 3]
        hexe.append(f"#{r:02X}{g:02X}{b:02X}")
    streifen = Image.new("RGB", (100 * len(hexe), 100))
    for i, h in enumerate(hexe):
        streifen.paste(Image.new("RGB", (100, 100), h), (100 * i, 0))
    streifen.save(ziel)
    return hexe


def main() -> None:
    p = argparse.ArgumentParser(description="Referenzvideo analysieren")
    p.add_argument("projekt", type=Path)
    p.add_argument("quelle")
    p.add_argument("--name", default="referenz01")
    p.add_argument("--ohne-transkript", action="store_true")
    a = p.parse_args()
    brauche("ffmpeg")
    projekt = a.projekt.resolve()
    if a.quelle.startswith(("http://", "https://")):
        datei = laden(a.quelle, struktur_pfad(projekt, "referenz"), a.name)
    else:
        datei = Path(a.quelle).resolve()
        if not datei.exists():
            fehler(f"Datei nicht gefunden: {datei}")

    cmd = [sys.executable, str(HIER / "analyse.py"), str(projekt), "--nur", str(datei), "--schwelle", "0.25",
           "--intervall", "2"]
    if a.ohne_transkript:
        cmd.append("--ohne-transkript")
    subprocess.run(cmd, check=True)

    cid = clip_id(datei, projekt)
    ordner = struktur_pfad(projekt, "analyse") / cid
    meta = lade_json(ordner / "meta.json")
    dauer = meta["dauer"]
    szenen = lade_json(ordner / "szenen.json") if (ordner / "szenen.json").exists() else []
    grenzen = [0.0] + szenen + [dauer]
    laengen = [b - a_ for a_, b in zip(grenzen, grenzen[1:]) if b - a_ > 0.05]

    z = [f"# Referenz-Analyse: {datei.name}", "",
         f"Dauer {zeitcode(dauer)} · {meta.get('breite')}×{meta.get('hoehe')} · {meta.get('fps')} fps", ""]
    z += ["## Schnittrhythmus", ""]
    if laengen:
        z += [f"- Einstellungen: {len(laengen)} · Schnitte pro Minute: {60 * (len(laengen) - 1) / dauer:.1f}",
              f"- Einstellungslänge: Ø {statistics.mean(laengen):.2f} s · Median {statistics.median(laengen):.2f} s · "
              f"kürzeste {min(laengen):.2f} s · längste {max(laengen):.2f} s"]
        stufen = [(0, 1), (1, 2), (2, 4), (4, 8), (8, 1e9)]
        z.append("- Verteilung: " + " · ".join(
            f"{lo:g}–{hi:g} s: {sum(lo <= x < hi for x in laengen)}" if hi < 1e9 else f">{lo:g} s: {sum(x >= lo for x in laengen)}"
            for lo, hi in stufen))
        viertel = [[x for s, x in zip(grenzen, laengen) if dauer * q / 4 <= s < dauer * (q + 1) / 4] for q in range(4)]
        z.append("- Tempo-Verlauf (Ø Einstellungslänge je Viertel): " + " → ".join(
            f"{statistics.mean(v):.1f} s" if v else "–" for v in viertel))
    else:
        z.append("- Keine Schnitte erkannt (Plansequenz oder sehr weiche Übergänge).")

    tsv = ordner / "woerter.tsv"
    if tsv.exists():
        woerter = tsv.read_text(encoding="utf-8").splitlines()[1:]
        if woerter:
            sprechzeit = sum(float(w.split("\t")[1]) - float(w.split("\t")[0]) for w in woerter)
            z += ["", "## Sprache", "", f"- {len(woerter)} Wörter · {60 * len(woerter) / dauer:.0f} Wörter/Min. "
                  f"(über die Gesamtlänge) · Sprechanteil {100 * sprechzeit / dauer:.0f} %",
                  f"- Erste Sekunden (Hook): „{' '.join(w.split(chr(9))[2] for w in woerter[:18])} …“"]

    frames = sorted((ordner / "frames").glob("*.jpg"))
    if frames:
        sys.path.insert(0, str(HIER))
        from farbe import bewertung, kennwerte
        from PIL import Image
        k = kennwerte([Image.open(f).convert("RGB") for f in frames[:40]])
        hexe = palette(frames, ordner / "palette.png")
        z += ["", "## Look", "",
              f"- Helligkeit {k['helligkeit']:.2f} · Kontrast {k['kontrast']:.3f} · Sättigung {k['saettigung']:.2f} · "
              f"Rot-Blau {k['stich_rot_blau']:+.3f} → {bewertung(k)}",
              f"- Palette (nach Anteil): {' '.join(hexe)}  (palette.png)"]

    if meta.get("hat_ton"):
        sys.path.insert(0, str(HIER))
        from audio import messen
        w = messen(datei)
        z += ["", "## Ton", "", f"- Lautheit {float(w['input_i']):.1f} LUFS · True Peak {float(w['input_tp']):.1f} dBTP · "
              f"LRA {float(w['input_lra']):.1f} LU"]

    z += ["", "## Visuell prüfen (Kontaktbögen ansehen)", "",
          "- Grafikstil: Schriften, Farben, Bauchbinden, Untertitel (Größe, Position, Wort-Hervorhebung?)",
          "- Übergänge: harte Schnitte, Blenden, Whip-Pans, Zooms, Glitches",
          "- Kamera: Handkamera/Gimbal/Stativ, Einstellungsgrößen, Hochformat-Komposition",
          "- Dramaturgie: Hook, Aufbau, Call-to-Action, Endcard", ""]
    bericht = ordner / "referenz_bericht.md"
    bericht.write_text("\n".join(z), encoding="utf-8")
    print("\n".join(z))
    print(f"\nBericht: {bericht}")


if __name__ == "__main__":
    main()
