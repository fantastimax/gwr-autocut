#!/usr/bin/env python3
"""Zerlegt ein Storyboard (PDF oder PPTX) in Einzelbilder + Text, damit Claude es als Blaupause lesen kann.

Aufruf:
  python storyboard.py <storyboard.pdf|.pptx> [-o <projekt>/storyboard]
Ergebnis:
  storyboard/seite_01.png …       ein Bild pro Seite/Folie
  storyboard/storyboard.md        Text + Sprechernotizen pro Seite, mit Bildverweis
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import pfad as struktur_pfad, projekt_von  # noqa: E402
from _gemeinsam import fehler  # noqa: E402


def pdf_zu_bildern(pdf: Path, ziel: Path) -> list[Path]:
    if not shutil.which("pdftoppm"):
        try:
            import fitz  # PyMuPDF
        except ImportError:
            fehler("Für PDFs wird 'pdftoppm' (poppler) oder 'pymupdf' benötigt.")
        doc = fitz.open(pdf)
        bilder = []
        for i, seite in enumerate(doc, 1):
            out = ziel / f"seite_{i:02d}.png"
            seite.get_pixmap(dpi=110).save(out)
            bilder.append(out)
        return bilder
    subprocess.run(["pdftoppm", "-png", "-r", "110", str(pdf), str(ziel / "seite")], check=True)
    bilder = sorted(ziel.glob("seite-*.png"))
    umbenannt = []
    for b in bilder:
        nr = int(b.stem.split("-")[-1])
        neu = ziel / f"seite_{nr:02d}.png"
        b.rename(neu)
        umbenannt.append(neu)
    return sorted(umbenannt)


def pdf_texte(pdf: Path, anzahl: int) -> list[str]:
    texte = []
    if shutil.which("pdftotext"):
        for i in range(1, anzahl + 1):
            r = subprocess.run(["pdftotext", "-layout", "-f", str(i), "-l", str(i), str(pdf), "-"],
                               capture_output=True, text=True)
            texte.append(r.stdout.strip())
        return texte
    try:
        import fitz
        return [s.get_text().strip() for s in fitz.open(pdf)]
    except ImportError:
        return [""] * anzahl


def pptx_texte(pptx: Path) -> list[tuple[str, str]]:
    try:
        from pptx import Presentation
    except ImportError:
        fehler("Für PPTX wird python-pptx benötigt: pip install python-pptx")
    aus = []
    for folie in Presentation(str(pptx)).slides:
        teile = []
        for form in folie.shapes:
            if form.has_text_frame and form.text_frame.text.strip():
                teile.append(form.text_frame.text.strip())
            if getattr(form, "has_table", False) and form.has_table:
                for zeile in form.table.rows:
                    teile.append(" | ".join(z.text.strip() for z in zeile.cells))
        notiz = ""
        if folie.has_notes_slide:
            notiz = folie.notes_slide.notes_text_frame.text.strip()
        aus.append(("\n".join(teile), notiz))
    return aus


def main() -> None:
    p = argparse.ArgumentParser(description="Storyboard in Bilder + Text zerlegen")
    p.add_argument("datei", type=Path)
    p.add_argument("-o", "--ziel", type=Path)
    a = p.parse_args()
    quelle = a.datei.resolve()
    if not quelle.exists():
        fehler(f"Datei nicht gefunden: {quelle}")
    proj = projekt_von(quelle)
    ziel = (a.ziel or (struktur_pfad(proj, "storyboard") if proj else quelle.parent / "storyboard")).resolve()
    ziel.mkdir(parents=True, exist_ok=True)
    endung = quelle.suffix.lower()

    notizen: list[str] = []
    if endung == ".pdf":
        bilder = pdf_zu_bildern(quelle, ziel)
        texte = pdf_texte(quelle, len(bilder))
    elif endung in (".pptx", ".ppt", ".key", ".odp"):
        texte, notizen = [], []
        if endung == ".pptx":
            paare = pptx_texte(quelle)
            texte, notizen = [t for t, _ in paare], [n for _, n in paare]
        office = shutil.which("soffice") or shutil.which("libreoffice")
        if not office:
            # macOS-Standardpfad
            mac = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
            office = str(mac) if mac.exists() else None
        if office:
            with tempfile.TemporaryDirectory() as tmp:
                subprocess.run([office, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(quelle)],
                               check=True, capture_output=True)
                pdf = next(Path(tmp).glob("*.pdf"))
                bilder = pdf_zu_bildern(pdf, ziel)
                if not texte:
                    texte = pdf_texte(pdf, len(bilder))
        else:
            print("Hinweis: LibreOffice fehlt – nur Text extrahiert, keine Folienbilder. "
                  "Alternativ die Präsentation als PDF exportieren und erneut aufrufen.")
            bilder = []
    else:
        fehler("Unterstützt werden PDF und PPTX.")

    anzahl = max(len(bilder), len(texte))
    z = [f"# Storyboard: {quelle.name}", "", f"{anzahl} Seiten/Folien.", ""]
    for i in range(anzahl):
        z.append(f"## Seite {i + 1}")
        if i < len(bilder):
            z.append(f"Bild: {bilder[i].name}")
        if i < len(texte) and texte[i]:
            z += ["", "Text:", "```", texte[i], "```"]
        if i < len(notizen) and notizen[i]:
            z += ["", "Notizen:", "```", notizen[i], "```"]
        z.append("")
    (ziel / "storyboard.md").write_text("\n".join(z), encoding="utf-8")
    print(f"Fertig: {anzahl} Seiten → {ziel}")


if __name__ == "__main__":
    main()
