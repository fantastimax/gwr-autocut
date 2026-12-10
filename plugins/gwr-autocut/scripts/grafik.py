#!/usr/bin/env python3
"""Motion Graphics: rendert HTML-Animationen zu Videos mit Transparenz (für Premiere V2/V3).

  python grafik.py vorlagen
  python grafik.py render <vorlage|datei.html> -o grafik/name.mov [--daten '{...}' | --daten-datei d.json]
                   [--dauer 4] [--breite 1920] [--hoehe 1080] [--fps 25] [--hintergrund transparent|#RRGGBB]
  python grafik.py standbild <vorlage|datei.html> --zeit 1.5 -o grafik/test.png [--daten ...]

Ausgabe nach Endung: .mov = ProRes 4444 mit Alpha (Premiere), .webm = VP9 mit Alpha, .mp4 = ohne Alpha.

Vorlagen liegen in <plugin>/vorlagen/grafik/. Eigene HTML-Dateien funktionieren genauso, wenn sie
  a) window.setzeZeit(t) anbieten (t in Sekunden, Zustand rein aus t berechnen) und/oder
  b) CSS-Animationen nutzen (werden pro Frame exakt auf t gesetzt).
Im HTML stehen window.DATEN (die übergebenen Daten), window.DAUER, window.BREITE, window.HOEHE bereit.
Dateipfade in DATEN (z. B. "logo": "grafik/logo.png") werden automatisch in file://-Adressen umgewandelt.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _gemeinsam import brauche, fehler  # noqa: E402
from _kunden import datei_im_profil, grafik_stil, lade_profil, schrift_dateien  # noqa: E402

VORLAGEN = Path(__file__).resolve().parent.parent / "vorlagen" / "grafik"


def vorlage_finden(name: str) -> Path:
    p = Path(name)
    if p.suffix == ".html" and p.exists():
        return p.resolve()
    kandidat = VORLAGEN / f"{name.removesuffix('.html')}.html"
    if kandidat.exists():
        return kandidat
    fehler(f"Vorlage nicht gefunden: {name}. Verfügbar: {', '.join(v.stem for v in sorted(VORLAGEN.glob('*.html')))}")
    return p


def daten_aufbereiten(daten, basis: Path):
    if isinstance(daten, dict):
        return {k: daten_aufbereiten(v, basis) for k, v in daten.items()}
    if isinstance(daten, list):
        return [daten_aufbereiten(v, basis) for v in daten]
    if isinstance(daten, str) and len(daten) < 400 and not daten.startswith(("http", "file:", "data:")):
        kandidat = (basis / daten) if not Path(daten).is_absolute() else Path(daten)
        try:
            if kandidat.suffix and kandidat.is_file():
                return kandidat.resolve().as_uri()
        except OSError:
            pass
    return daten


def browser_starten(pw):
    fehler_liste = []
    for opts in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
        try:
            return pw.chromium.launch(**opts)
        except Exception as e:  # noqa: BLE001
            fehler_liste.append(str(e).splitlines()[0])
    fehler("Kein Browser für die Grafik-Erzeugung gefunden. Installieren: "
           "python3 -m pip install playwright && python3 -m playwright install chromium\n" + "\n".join(fehler_liste))


SEEK_JS = """(t) => {
  document.getAnimations().forEach(a => { a.pause(); a.currentTime = t * 1000; });
  if (typeof window.setzeZeit === 'function') window.setzeZeit(t);
}"""


def seite_oeffnen(browser, html: Path, daten: dict, dauer: float, b: int, h: int, hintergrund: str,
                  schriften: list | None = None):
    seite = browser.new_page(viewport={"width": b, "height": h}, device_scale_factor=1)
    init = (f"window.DATEN = {json.dumps(daten, ensure_ascii=False)}; window.DAUER = {dauer}; "
            f"window.BREITE = {b}; window.HOEHE = {h};")
    seite.add_init_script(init)
    seite.goto(html.as_uri())
    for familie, datei in schriften or []:
        seite.add_style_tag(content=f"@font-face{{font-family:'{familie}';src:url('{datei.resolve().as_uri()}');}}")
    seite.wait_for_load_state("networkidle")
    seite.evaluate("document.fonts ? document.fonts.ready : null")
    if hintergrund != "transparent":
        seite.add_style_tag(content=f"html,body{{background:{hintergrund} !important}}")
    else:
        seite.add_style_tag(content="html,body{background:transparent !important}")
    return seite


def ausgabe_cmd(ziel: Path, fps: int) -> list[str]:
    basis = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(fps),
             "-i", "-"]
    endung = ziel.suffix.lower()
    if endung == ".mov":
        return basis + ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
                        "-vendor", "apl0", str(ziel)]
    if endung == ".webm":
        return basis + ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", str(ziel)]
    return basis + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(ziel)]


def main() -> None:
    p = argparse.ArgumentParser(description="HTML-Animationen zu Video rendern")
    sub = p.add_subparsers(dest="befehl", required=True)
    sub.add_parser("vorlagen")
    for name in ("render", "standbild"):
        s = sub.add_parser(name)
        s.add_argument("vorlage")
        s.add_argument("-o", "--ausgabe", type=Path, required=True)
        s.add_argument("--daten", default="{}")
        s.add_argument("--daten-datei", type=Path)
        s.add_argument("--dauer", type=float, default=4.0)
        s.add_argument("--breite", type=int, default=1920)
        s.add_argument("--hoehe", type=int, default=1080)
        s.add_argument("--fps", type=int, default=25)
        s.add_argument("--hintergrund", default="transparent")
        s.add_argument("--basis", type=Path, default=Path.cwd(), help="Bezugsordner für Dateipfade in den Daten")
        s.add_argument("--kunde", help="Kundenprofil: Farben, Schriften, Logo, Claim/URL als Standardwerte")
        if name == "standbild":
            s.add_argument("--zeit", type=float, default=1.0)
    a = p.parse_args()

    if a.befehl == "vorlagen":
        for v in sorted(VORLAGEN.glob("*.html")):
            erste = next((z.strip() for z in v.read_text(encoding="utf-8").splitlines() if "BESCHREIBUNG:" in z), "")
            print(f"{v.stem:14} {erste.split('BESCHREIBUNG:')[-1].strip(' ->')}")
        return

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        fehler("Playwright fehlt: python3 -m pip install playwright && python3 -m playwright install chromium")
    html = vorlage_finden(a.vorlage)
    roh = json.loads(a.daten_datei.read_text(encoding="utf-8")) if a.daten_datei else json.loads(a.daten)
    profil = lade_profil(a.kunde)
    if profil:
        roh["stil"] = {**grafik_stil(profil), **roh.get("stil", {})}  # explizite Werte gewinnen
        logo = (datei_im_profil(profil, profil.get("logo", {}).get("auf_dunkel"))
                or datei_im_profil(profil, profil.get("logo", {}).get("auf_hell")))
        if logo and "logo" not in roh:
            roh["logo"] = str(logo)
        g = profil.get("grafik", {})
        if g.get("endcard_claim") and "claim" not in roh:
            roh["claim"] = g["endcard_claim"]
        if g.get("url") and "url" not in roh:
            roh["url"] = g["url"]
        if g.get("bauchbinde_position") and "position" not in roh and "bauchbinde" in html.name:
            roh["position"] = g["bauchbinde_position"]
    daten = daten_aufbereiten(roh, a.basis.resolve())
    a.ausgabe.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        browser = browser_starten(pw)
        seite = seite_oeffnen(browser, html, daten, a.dauer, a.breite, a.hoehe, a.hintergrund, schrift_dateien(profil))
        transparent = a.hintergrund == "transparent"
        if a.befehl == "standbild":
            seite.evaluate(SEEK_JS, a.zeit)
            seite.screenshot(path=str(a.ausgabe), omit_background=transparent)
            print(f"Standbild: {a.ausgabe}")
            browser.close()
            return
        brauche("ffmpeg")
        frames = int(round(a.dauer * a.fps))
        proc = subprocess.Popen(ausgabe_cmd(a.ausgabe, a.fps), stdin=subprocess.PIPE)
        for i in range(frames):
            seite.evaluate(SEEK_JS, i / a.fps)
            proc.stdin.write(seite.screenshot(type="png", omit_background=transparent))
            if i % 25 == 0:
                print(f"  Frame {i + 1}/{frames}", end="\r")
        proc.stdin.close()
        proc.wait()
        browser.close()
    if proc.returncode:
        fehler("ffmpeg konnte das Video nicht schreiben.")
    print(f"\nGrafik gerendert: {a.ausgabe}  ({a.dauer}s, {a.breite}×{a.hoehe}, {a.fps} fps)")


if __name__ == "__main__":
    main()
