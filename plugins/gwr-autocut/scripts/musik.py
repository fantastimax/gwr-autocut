#!/usr/bin/env python3
"""Musik analysieren: Tempo, Beats, Taktanfänge und Energie-Abschnitte – für Schnitte auf den Takt.

  python musik.py beats <musikdatei> [-o beats.json]
      Ergebnis (Standard: neben der Datei als <name>.beats.json):
        tempo_bpm, beats [s], takte [s] (jeder 4. Beat, an der stärksten Phase ausgerichtet),
        abschnitte [{start, ende, energie: leise|mittel|laut}], dauer
  python musik.py raster <beats.json> [--von 0] [--bis 30] [--nur-takte]
      Listet Beat-/Taktzeiten im Bereich – zum Ausrichten von Schnittpunkten.

Nutzt librosa, falls installiert (genauer), sonst eine eingebaute Onset-Analyse mit numpy.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _gemeinsam import brauche, fehler, lade_json, speichere_json, zeitcode  # noqa: E402

SR = 22050


def lade_audio(datei: Path):
    import numpy as np
    brauche("ffmpeg")
    roh = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(datei), "-vn", "-ac", "1",
                          "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(roh, dtype=np.int16).astype(np.float32) / 32768.0


def beats_librosa(y):
    import librosa
    tempo, frames = librosa.beat.beat_track(y=y, sr=SR, units="frames")
    beats = librosa.frames_to_time(frames, sr=SR)
    onset = librosa.onset.onset_strength(y=y, sr=SR)
    staerke = onset[frames] if len(frames) else []
    return float(getattr(tempo, "item", lambda: tempo)()), list(map(float, beats)), list(map(float, staerke))


def beats_numpy(y):
    import numpy as np
    hop, fenster = 512, 2048
    if len(y) < fenster:
        return 0.0, [], []
    n = 1 + (len(y) - fenster) // hop
    idx = np.arange(fenster)[None, :] + hop * np.arange(n)[:, None]
    spek = np.abs(np.fft.rfft(y[idx] * np.hanning(fenster), axis=1))
    spek = np.log1p(spek)
    flux = np.maximum(spek[1:] - spek[:-1], 0).sum(axis=1)
    flux = np.concatenate([[0], flux])
    flux = (flux - flux.mean()) / (flux.std() + 1e-9)
    fps = SR / hop
    # Tempo per Autokorrelation (60–180 BPM)
    ac = np.correlate(flux, flux, mode="full")[len(flux) - 1:]
    lag_min, lag_max = int(fps * 60 / 180), int(fps * 60 / 60)
    lag = lag_min + int(np.argmax(ac[lag_min:lag_max]))
    # parabolische Interpolation für genaueres Tempo
    if 0 < lag < len(ac) - 1:
        a_, b_, c_ = ac[lag - 1], ac[lag], ac[lag + 1]
        verschiebung = 0.5 * (a_ - c_) / (a_ - 2 * b_ + c_ + 1e-9)
    else:
        verschiebung = 0.0
    tempo = 60 * fps / (lag + verschiebung)
    # Phase: Verschiebung mit maximaler Onset-Summe
    phase = max(range(lag), key=lambda p: flux[p::lag].sum())
    frames, f = [], phase
    while f < len(flux):  # lokal an Onset-Spitze nachjustieren
        lo, hi = max(0, f - 3), min(len(flux), f + 4)
        bester = lo + int(np.argmax(flux[lo:hi]))
        frames.append(bester)
        f = bester + lag
    mitte = fenster / 2 / SR  # Frame-Zeit = Fensteranfang -> auf Fenstermitte korrigieren
    beats = [fr / fps + mitte for fr in frames]
    return float(tempo), beats, [float(flux[fr]) for fr in frames]


def abschnitte(y, dauer: float, fenster_s: float = 2.0) -> list[dict]:
    import numpy as np
    n = max(1, int(dauer / fenster_s))
    teile = np.array_split(y, n)
    rms = np.array([np.sqrt(np.mean(t ** 2)) + 1e-9 for t in teile])
    db = 20 * np.log10(rms)
    if db.max() - db.min() < 3:
        return [{"start": 0.0, "ende": round(dauer, 2), "energie": "mittel"}]
    lo, hi = np.percentile(db, 33), np.percentile(db, 66)
    stufen = ["leise" if d < lo else ("laut" if d > hi else "mittel") for d in db]
    aus = []
    for i, s in enumerate(stufen):
        start = i * dauer / n
        if aus and aus[-1]["energie"] == s:
            aus[-1]["ende"] = round(start + dauer / n, 2)
        else:
            aus.append({"start": round(start, 2), "ende": round(start + dauer / n, 2), "energie": s})
    return aus


def befehl_beats(datei: Path, ziel: Path | None) -> None:
    y = lade_audio(datei)
    dauer = len(y) / SR
    try:
        tempo, beats, staerke = beats_librosa(y)
        motor = "librosa"
    except ImportError:
        tempo, beats, staerke = beats_numpy(y)
        motor = "numpy"
    takte = []
    if len(beats) >= 4:
        phase = max(range(4), key=lambda p: sum(staerke[p::4]))
        takte = beats[phase::4]
    daten = {"datei": str(datei), "motor": motor, "dauer": round(dauer, 2), "tempo_bpm": round(tempo, 1),
             "beats": [round(b, 3) for b in beats], "takte": [round(t, 3) for t in takte],
             "abschnitte": abschnitte(y, dauer)}
    ziel = ziel or datei.with_suffix(".beats.json")
    speichere_json(ziel, daten)
    print(f"{datei.name}: {daten['tempo_bpm']} BPM, {len(beats)} Beats, {len(takte)} Takte "
          f"({motor}) → {ziel}")
    for a in daten["abschnitte"]:
        print(f"  {zeitcode(a['start'])}–{zeitcode(a['ende'])}  {a['energie']}")


def befehl_raster(pfad: Path, von: float, bis: float | None, nur_takte: bool) -> None:
    d = lade_json(pfad)
    bis = bis if bis is not None else d["dauer"]
    takte = set(d["takte"])
    for b in (d["takte"] if nur_takte else d["beats"]):
        if von <= b <= bis:
            print(f"{b:8.3f}s  {zeitcode(b)}{'  ◆ Takt' if b in takte and not nur_takte else ''}")


def main() -> None:
    p = argparse.ArgumentParser(description="Musik-Analyse für Schnitte auf den Takt")
    sub = p.add_subparsers(dest="befehl", required=True)
    b = sub.add_parser("beats")
    b.add_argument("datei", type=Path)
    b.add_argument("-o", "--ausgabe", type=Path)
    r = sub.add_parser("raster")
    r.add_argument("beats", type=Path)
    r.add_argument("--von", type=float, default=0)
    r.add_argument("--bis", type=float)
    r.add_argument("--nur-takte", action="store_true")
    a = p.parse_args()
    try:
        import numpy  # noqa: F401
    except ImportError:
        fehler("numpy fehlt: python3 -m pip install numpy")
    if a.befehl == "beats":
        befehl_beats(a.datei.resolve(), a.ausgabe)
    else:
        befehl_raster(a.beats, a.von, a.bis, a.nur_takte)


if __name__ == "__main__":
    main()
