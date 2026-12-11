---
name: video-setup
description: "This skill should be used when the user wants to \"den Videoschnitt einrichten\", \"Setup prüfen\", \"Premiere verbinden\", \"funktioniert der Video-Agent?\", installs the GWR-Videoschnitt plugin on a new computer, or when another video skill reports a missing tool (ffmpeg, Whisper, Premiere-MCP).\n"
metadata:
  version: "0.8.0"
---

# Setup & Verbindungscheck

Ziel: Der Rechner kann Material analysieren, Vorschauen rendern und mit Premiere sprechen. Der Nutzer ist evtl. kein Techniker – in einfacher Sprache führen, einen Schritt nach dem anderen, und jede Installation erst nach seinem OK ausführen.

## 1. Systemcheck
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py
```
(Windows: `python`. Fehlt Python ganz: zuerst Python installieren lassen – macOS `brew install python`, Windows `winget install Python.Python.3.12`.)

- Für jede fehlende Pflicht-Komponente den angezeigten Installationsbefehl vorschlagen und nach Zustimmung ausführen. Python-Pakete mit `python3 -m pip install …` installieren.
- Transkription: `faster-whisper` ist der einfache Standard (Mac & Windows). `whisperx` liefert genauere Wort-Zeiten und Sprechertrennung, ist aber schwerer zu installieren – nur auf Wunsch oder bei NVIDIA-GPU.
- Danach `doctor.py` erneut ausführen, bis alle Pflichtpunkte ✔ sind.

## 2. Premiere verbinden
Lies `${CLAUDE_PLUGIN_ROOT}/references/premiere-mcp.md` und führe durch Installation und Verbindungstest. Wichtig:
- Prüfe zuerst, ob schon Premiere-Werkzeuge in dieser Sitzung verfügbar sind. Wenn ja: nur testen.
- Der Grobschnitt funktioniert auch ohne MCP (XML-Import). Fehlt das MCP, nicht blockieren – Nutzer informieren und weitermachen.

## 2b. After Effects verbinden
Premiere schneidet, After Effects baut Effekt-Szenen und Grafiken, die per Dynamic Link zurückkommen (`${CLAUDE_PLUGIN_ROOT}/references/premiere-after-effects.md`). Zwei Teile:
1. **AE-MCP** (`aftereffects`, Paket `@kumoproductions/mcp-aftereffects`, Node 24+): `ae_version_info` aufrufen. Meldet es `AE_NOT_FOUND`, liegt AE nicht im Standardpfad → Benutzer-Umgebungsvariable `AE_MCP_EXE` auf `<AE-Ordner>\Support Files\AfterFX.exe` setzen (`setx`), Claude neu starten. In AE: Voreinstellungen > Skripterstellung und Expressions > „Skripten das Schreiben von Dateien und den Zugriff auf das Netzwerk erlauben“ an.
2. **AE-Panel des Premiere-MCP** (für Dynamic-Link-Übergaben): `npx -y premiere-pro-mcp --install-after-effects-cep` (gleiche Version wie der Premiere-Server), AE komplett neu starten, Fenster > Erweiterungen > **MCP for Adobe After Effects** öffnen. Test: `verify_after_effects_connection`.
Ohne AE funktioniert alles außer Effekt-Szenen; Grafiken dann nach Rückfrage als ProRes-Render (Skill `motion-graphics`, Notlösung).

## 3. KI-Generierung prüfen (optional)
Prüfe, ob Higgsfield-Werkzeuge verfügbar sind (z. B. Guthaben abfragen). Wenn nicht: Hinweis, dass der Higgsfield-Connector in Claude verbunden werden muss, um KI-Szenen zu erzeugen. Kein Blocker für Schnitt mit echtem Material.

## 4. Projekte-Ordner festlegen
Frage, wo Videoprojekte normalerweise liegen (z. B. Agentur-Laufwerk > Kunden), und setze ihn: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/projekt.py basis --setzen "<pfad>"`. Dort sucht der Briefing-Skill bestehende Projekte und schlägt Zielordner vor.

## 4b. Kundenprofile verbinden
Frage nach dem gemeinsamen Agentur-Ordner für Kundenprofile und setze ihn: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/kundenprofil.py ort --setzen "<pfad>"`. Danach `kundenprofil.py liste`. Gibt es noch keine Profile, als erstes das GOODWILLRUN-Profil anlegen (Skill `kundenprofil`).

## 5. Testlauf
1. Testprojekt anlegen: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/neues_projekt.py "<ordner>/_test"`.
2. Nutzer bittet, einen kurzen Clip mit Sprache in `_test/00 Material/` zu legen (oder ein vorhandenes Video nennen und kopieren).
3. `analyse.py` auf das Testprojekt, Kontaktbogen und Transkript ansehen.
4. Mini-Schnittplan mit zwei Segmenten schreiben, `vorschau` und `xml` erzeugen, XML in Premiere importieren (per MCP oder Nutzer: Datei > Importieren).
4b. Falls AE verbunden: eine Test-Komp `GFX_test_Titel` mit einem Text in `_test/01 Projekt/test_AE_01.aep` bauen, speichern, per `import_ae_comps` in Premiere holen und auf V2 legen, Standbild exportieren.
5. Ergebnis zusammenfassen: was läuft, was fehlt.

## Abschluss
Kurz melden: „Bereit“ bzw. was noch fehlt. Erkenntnisse zu diesem Rechner (z. B. welcher Premiere-MCP läuft) in die Projekt-`CLAUDE.md` des Arbeitsordners schreiben, falls der Nutzer zustimmt.
