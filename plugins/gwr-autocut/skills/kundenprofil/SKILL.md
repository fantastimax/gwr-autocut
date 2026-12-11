---
name: kundenprofil
description: "This skill should be used to create, check or update a client's video CI profile: \"Kundenprofil anlegen\", \"neuer Kunde\", \"hier ist das CI-Handbuch\", \"CI von Kunde X\", \"Farben und Schriften von der Website übernehmen\", \"merk dir, dass Kunde X keine schnellen Schnitte mag\", or when a video briefing names a client that has no profile yet in the GWR-Videoschnitt workflow.\n"
metadata:
  version: "0.8.2"
---

# Kundenprofile

GOODWILLRUN arbeitet für viele Kunden mit eigener CI. Darum gibt es keinen festen Hausstil, sondern **ein Profil pro Kunde** (GOODWILLRUN selbst ist auch nur ein Profil). Grafiken, Untertitel und Looks lesen ihre Standardwerte automatisch aus dem Profil, sobald im Schnittplan `"kunde": "<kürzel>"` steht bzw. `--kunde` angegeben wird.

## Ablageort
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/kundenprofil.py ort
```
Profile sollten auf einem gemeinsamen Agentur-Laufwerk liegen, damit alle Kollegen dieselben Profile nutzen und Learnings teilen. Einmalig pro Rechner setzen (Pfad beim Nutzer erfragen):
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/kundenprofil.py ort --setzen "/Volumes/Agentur/Kundenprofile"
```

## Profil anlegen
1. `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/kundenprofil.py liste` – gibt es den Kunden schon (auch unter anderem Namen)?
2. `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/kundenprofil.py anlegen "Bäckerei Schmitz"`
3. Quellen auswerten – in dieser Reihenfolge der Verlässlichkeit:
   - **CI-Handbuch (PDF)**: lesen (Skill für PDFs), Farbwerte (HEX/RGB), Schriften, Logo-Regeln, Tonalität übernehmen. Farben ggf. nachmessen: `kundenprofil.py farben <ci.pdf>`.
   - **Logo-Dateien** vom Nutzer: nach `logo/` kopieren; Varianten für dunklen und hellen Hintergrund unterscheiden. Palette: `kundenprofil.py farben logo/logo.png`.
   - **Website / bisherige Videos des Kunden**: Website ansehen (Browser/Abruf), Videos mit `referenz-analyse` vermessen.
   - Fehlendes beim Nutzer erfragen statt raten (vor allem Schriften und Pflichtangaben).
4. `profil.json` ausfüllen:
   - `farben`: `akzent` (Markenfarbe für Balken/Hervorhebungen), `text`, `flaeche` (dunkle Grundfläche für Bauchbinden/Endcard), `weitere`
   - `schriften`: `titel`, `text` (Familienname) und `dateien`: `[{"familie": "Brandon Grotesque", "datei": "fonts/Brandon_bld.otf"}]` – nur Schriften ablegen, deren Lizenz das erlaubt; sonst nächstliegende freie Schrift wählen und in `profil.md` vermerken.
   - `logo`: `auf_dunkel`, `auf_hell` (Pfade relativ zum Profil)
   - `look`: Name eines `.cube` in `looks/` oder eines mitgelieferten Looks; eigener Look via `farbe.py lut <name> --ziel <profil>/looks …`
   - `untertitel`: `stil` (klassisch/social), `gross`, `hervorheben`, `position`, `farbe`, `akzent`
   - `grafik`: `bauchbinde_position`, `endcard_claim`, `url`; `ton`: `lautheit_lufs`, `musikstil`; `formate`: übliche Kanäle
5. `profil.md`: CI-Regeln in Worten, Tonalität, Pflichtelemente, No-Gos. Premiere-Vorlagen (`.mogrt`) des Kunden nach `vorlagen/`.
6. Prüfen: Standbilder von Bauchbinde und Endcard mit `--kunde` rendern (`motion-graphics`) und dem Nutzer zeigen.

## Profil nutzen
- Im Briefing den Kunden festlegen; im Schnittplan oben `"kunde": "baeckerei-schmitz"` eintragen.
- Dann gelten automatisch: Look des Kunden (falls der Plan keinen anderen setzt), Untertitelstil, Grafikfarben/Schriften/Logo/Claim, Schreibweisen aus `<profil>/korrekturen.json`.
- Vor jedem Projekt `profil.md` lesen – vor allem „Gelernte Vorlieben“ und „No-Gos“.

## Profil pflegen (das macht den Agenten mit der Zeit besser)
- Nach Feedbackrunden wiederkehrende Wünsche unter „Gelernte Vorlieben“ mit Datum ergänzen (vorher kurz bestätigen lassen).
- Projekte unter „Bisherige Projekte“ eintragen (Name, Datum, Ordner).
- Neue Schreibweisen (Produktnamen, Personen) in `<profil>/korrekturen.json` des Profils statt nur im Projekt.
- `stand` in `profil.json` aktualisieren. Keine vertraulichen Kundendaten ablegen, die nicht für Videos gebraucht werden.
