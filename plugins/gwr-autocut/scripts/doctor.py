#!/usr/bin/env python3
"""Setup-Check: prüft, ob alles für den Videoschnitt-Agenten installiert ist.

Aufruf:  python doctor.py [--json]
Exit-Code 0 = alles Nötige da, 1 = Pflicht-Komponente fehlt.
"""
from __future__ import annotations

import importlib.util
import json
import platform
import shutil
import subprocess
import sys

SYSTEM = platform.system()  # Darwin, Windows, Linux


def hinweis(mac: str, win: str, linux: str) -> str:
    return {"Darwin": mac, "Windows": win}.get(SYSTEM, linux)


def version(cmd: list[str]) -> str | None:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        zeile = (r.stdout or r.stderr).strip().splitlines()
        return zeile[0][:80] if zeile else "ok"
    except (OSError, subprocess.TimeoutExpired):
        return None


def modul(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def gpu() -> str:
    try:
        import torch
        if torch.cuda.is_available():
            return "CUDA: " + torch.cuda.get_device_name(0)
        if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            return "Apple Silicon (Transkription läuft auf CPU, ok)"
    except ImportError:
        pass
    return "keine (CPU – Transkription langsamer, funktioniert aber)"


def after_effects() -> str | None:
    """Findet AfterFX.exe bzw. die AE-App: AE_MCP_EXE, Registry (Windows), Standardpfade."""
    import os
    from pathlib import Path
    kandidaten = []
    if os.environ.get("AE_MCP_EXE"):
        kandidaten.append(Path(os.environ["AE_MCP_EXE"]))
    if SYSTEM == "Windows":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Adobe\After Effects") as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    with winreg.OpenKey(k, winreg.EnumKey(k, i)) as v:
                        kandidaten.append(Path(winreg.QueryValueEx(v, "InstallPath")[0]) / "AfterFX.exe")
        except OSError:
            pass
        for basis in (Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Adobe",):
            kandidaten += sorted(basis.glob("Adobe After Effects */Support Files/AfterFX.exe"), reverse=True)
    elif SYSTEM == "Darwin":
        kandidaten += sorted(Path("/Applications").glob("Adobe After Effects */Adobe After Effects *.app"), reverse=True)
    for k in kandidaten:
        if k.exists():
            hinweis_env = "" if os.environ.get("AE_MCP_EXE") or "Program Files" in str(k) or SYSTEM != "Windows" \
                else " – nicht im Standardpfad: AE_MCP_EXE setzen!"
            return str(k) + hinweis_env
    return None


def main() -> None:
    pruefungen = []

    def check(name, ok, pflicht, detail, install):
        pruefungen.append({"name": name, "ok": bool(ok), "pflicht": pflicht, "detail": detail or "",
                           "installieren": "" if ok else install})

    py_ok = sys.version_info >= (3, 9)
    check("Python ≥ 3.9", py_ok, True, platform.python_version(),
          hinweis("brew install python", "winget install Python.Python.3.12", "sudo apt install python3"))
    for prog in ("ffmpeg", "ffprobe"):
        check(prog, shutil.which(prog), True, version([prog, "-version"]),
              hinweis("brew install ffmpeg", "winget install Gyan.FFmpeg", "sudo apt install ffmpeg"))
    check("Pillow (Kontaktbögen)", modul("PIL"), True, "", "pip install pillow")

    whisper = next((m for m in ("whisperx", "faster_whisper", "whisper") if modul(m)), None)
    check("Transkription (WhisperX / faster-whisper)", whisper, True, whisper or "",
          "pip install faster-whisper   (beste Wort-Zeiten: pip install whisperx)")
    check("numpy (Musik, Farbe, Reframing)", modul("numpy"), True, "", "pip install numpy")
    check("OpenCV (Reframing mit Gesichtserkennung)", modul("cv2"), False, "", 'pip install "opencv-python<5"')
    pw = modul("playwright")
    check("Playwright (Motion Graphics)", pw, False, "",
          "pip install playwright && python3 -m playwright install chromium")
    check("librosa (genauere Beat-Erkennung, optional)", modul("librosa"), False, "", "pip install librosa")
    check("python-pptx (Storyboards aus PowerPoint)", modul("pptx"), False, "", "pip install python-pptx")
    check("poppler/pdftoppm (Storyboards aus PDF)", shutil.which("pdftoppm") or modul("fitz"), False, "",
          hinweis("brew install poppler", "pip install pymupdf", "sudo apt install poppler-utils"))
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office and SYSTEM == "Darwin":
        from pathlib import Path
        office = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice").exists()
    check("LibreOffice (Folienbilder aus PPTX)", office, False, "",
          hinweis("brew install --cask libreoffice", "winget install TheDocumentFoundation.LibreOffice",
                  "sudo apt install libreoffice"))
    check("Node.js (für Premiere-MCP)", shutil.which("node"), False, version(["node", "--version"]),
          hinweis("brew install node", "winget install OpenJS.NodeJS.LTS", "sudo apt install nodejs npm"))
    ae = after_effects()
    check("After Effects (Effekt-Szenen per Dynamic Link)", ae, False, ae or "",
          "After Effects installieren; liegt es nicht im Standardpfad: Benutzer-Umgebungsvariable AE_MCP_EXE "
          "auf …/Support Files/AfterFX.exe setzen (Windows: setx AE_MCP_EXE \"…\")")
    check("yt-dlp (Referenzvideos laden, optional)", shutil.which("yt-dlp"), False, "", "pip install yt-dlp")

    if "--json" in sys.argv:
        print(json.dumps({"system": SYSTEM, "gpu": gpu(), "pruefungen": pruefungen}, ensure_ascii=False, indent=2))
    else:
        print(f"System: {SYSTEM} · GPU: {gpu()}\n")
        for p in pruefungen:
            zeichen = "✔" if p["ok"] else ("✘" if p["pflicht"] else "–")
            zusatz = f"  ({p['detail']})" if p["detail"] and p["ok"] else ""
            print(f" {zeichen} {p['name']}{zusatz}")
            if not p["ok"]:
                print(f"     → {p['installieren']}")
        print("\nPremiere- und After-Effects-Verbindung werden separat geprüft (siehe Setup-Skill).")
    fehlend = [p for p in pruefungen if p["pflicht"] and not p["ok"]]
    sys.exit(1 if fehlend else 0)


if __name__ == "__main__":
    main()
