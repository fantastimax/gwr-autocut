---
name: effekt-szenen
description: "This skill should be used whenever a scene needs effects work in After Effects: \"in After Effects\", \"in AE bauen\", \"Dynamic Link\", \"Compositing\", \"Tracking\", \"Logo aufs Trikot/Produkt\", \"Keying/Greenscreen\", \"Retusche\", \"Screen ersetzen\", \"Partikel\", \"3D-Titel\", \"Effekt-Szene\", \"animierte Grafik in AE\", or when a cut plan segment carries an `ae` entry in the GWR-Videoschnitt workflow. Premiere stays the cutting master; effect scenes come back as Dynamic Links.\n"
metadata:
  version: "0.8.1"
---

# Effekt-Szenen in After Effects (Dynamic Link)

Premiere ist der Schnitt-Master, After Effects baut die Effekte. Grundlage und Werkzeuge: `${CLAUDE_PLUGIN_ROOT}/references/premiere-after-effects.md` – vor der ersten AE-Arbeit in einer Sitzung lesen.

## 0. Verbindung
1. `ae_version_info` und `ae_context` (AE-MCP) – AE läuft, welches Projekt ist offen?
2. `verify_after_effects_connection` (Premiere-MCP) – AE-Panel „MCP for Adobe After Effects“ ist offen.
3. `verify_premiere_connection`, aktive Sequenz prüfen.
Fehlt etwas: Skill `video-setup` (Abschnitt After Effects). Nicht auf gerenderte Dateien ausweichen, ohne zu fragen.

## 1. Was gehört nach AE?
Effektbasiert = alles, was Premiere nicht mit Schnitt, Blende, Lumetri oder Bewegung/Skalierung erledigt: Compositing, Tracking, Keying, Retusche, Logos/Elemente ins Bild setzen, Bildmontagen, Partikel, 3D, Grafik-Animationen (Titel, Bauchbinden, Kennzahlen, Endcards, Kinetic Type). Zoom, Reframing, Speed, Farbe und Blenden bleiben in Premiere.

## 2. AE-Projekt
- Pro Videoprojekt **ein** AE-Projekt in `01 Projekt`: `<Name>_AE_01.aep` (Name: `projekt.py version "<projekt>" --art aep`). Dateien, die für AE gebaut werden (Tracking-Daten, Masken, freigestellte Logos, AE-Renderings), nach `00 Material/01 AE-Importe/`.
- Versionen: Premiere verlinkt per Dynamic Link genau eine `.aep`-Datei. Darum in der verlinkten Version weiterarbeiten und speichern; eine neue AE-Version (`_AE_02`) nur zusammen mit einer neuen Premiere-Version anlegen und dort die Dynamic-Link-Clips auf die neue Datei umstellen (`replace_clip` bzw. „Durch After Effects-Komposition ersetzen“). In `00 Material/00 Claude-Files/briefing.json` als `ae_projekt` vermerken.
- Ist es nicht offen: Nutzer bitten, es in AE zu öffnen, oder nach Rückfrage `ae_do project.open` / `project.new` + `ae_save_project`.
- Ordner in AE: `FX`, `GFX`, `Footage`, `Vorlagen`. Komps im Sequenzformat.

## 3a. Clip aus der Timeline veredeln
1. Clip in Premiere fertig schneiden; node_id per `get_sequence_structure`.
2. `preview_send_clip_to_after_effects` (node_id, ae_project_path, approved_workspace_path = Projektordner, comp_name `FX_<id>_<kurz>`). Die Liste der nicht übernommenen Effekte/Bewegungswerte lesen – Skalierung/Position/Zoom gehören dann in die AE-Komp (Transform der Footage-Ebene) oder nach dem Tausch wieder auf den Dynamic-Link-Clip in Premiere.
3. `apply_send_clip_to_after_effects` mit dem Token.
4. In AE bauen (`ae_do`, mehrere Schritte als `batch.run`), Kontrolle mit `ae_render_frame` an Anfang/Mitte/Ende, `ae_save_project`.

## 3b. Neue Grafik oder Szene
1. Inhalte (Namen, Titel, Zahlen) bestätigen lassen, CI aus dem Kundenprofil (Skill `kundenprofil`).
2. `comp.create` `GFX_<id>_<kurz>` (Sequenzformat, Dauer = Länge im Schnitt), Ebenen/Animation per `batch.run`; Grafik-Komps ohne Hintergrund (transparent).
3. `ae_render_frame` bei Ein-, Stand- und Ausblendung → Bilder dem Nutzer zeigen, anpassen, `ae_save_project`.
4. Premiere: `import_ae_comps` (ae_project_path, comp_names, Ablage `AE Dynamic Link`) → `add_to_timeline` auf die Grafikspur an die Startzeit aus dem Schnittplan (oder `replace_clip` für einen Platzhalter).

## 4. Prüfen
- `export_frame` aus Premiere an der Stelle (Zeitpunkt wählen, der seit der Änderung noch nicht exportiert wurde – Dynamic-Link-Cache).
- Kanten, Logo-Größe/-Lage, Safe Zones, Lesbarkeit, Farbe zusammen mit dem Lumetri-Grade (Grade liegt in Premiere darüber, nicht in AE gradieren).
- Projekt in Premiere und AE speichern.

## 5. Schnittplan
Effekt-Szenen im Plan mit `"ae": {"komp": "FX_s07_TrikotLogo", "aufgabe": "Logo linke Brust tracken"}` am Segment bzw. an der Überlagerung kennzeichnen (Format: `schnittplan-format.md`). So bleibt nachvollziehbar, welche Szenen aus AE kommen, und der Prüf-Agent kontrolliert sie.

## Grenzen offen ansprechen
Tracking auf unscharfem/verdecktem Material, Keying ohne sauberen Greenscreen und Fotorealismus bei Compositing brauchen oft Handarbeit. Lieber ein Zwischenbild zeigen und fragen, als lange automatisch zu probieren.
