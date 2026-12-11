# Premiere ⇄ After Effects: Arbeitsteilung und Anbindung

GWR AutoCut steuert beide Programme. Die Aufteilung ist fest:

| Premiere Pro = **Schnitt-Master** | After Effects = **Effekt-Werkstatt** |
|---|---|
| Jeder Schnitt: Reihenfolge, In/Out, Länge, Timing, Trims | Effektbasierte Szenen: Compositing, Tracking, Keying, Retusche, Logo auf Trikot/Produkt, Bildmontagen, Partikel, 3D, Screen-Replacement |
| Ton, Musik, Ducking, Sounddesign | Animierte Grafiken: Titel, Bauchbinden, Kennzahlen, Endcards, Kinetic Type, Logo-Animationen |
| Farbe (Lumetri auf Einstellungsebene, LUTs) | Aufwendige Übergänge, die mehr als eine Blende brauchen |
| **Untertitel** (Untertitelspur) | MOGRT-Vorlagen (z. B. Social-Untertitel-Stil), die Premiere dann befüllt |
| Export und Abgabe | – |

**Regeln**
1. **Geschnitten wird nur in Premiere.** After Effects verändert nie das Timing des Films. Eine AE-Komposition ist genau so lang wie der Clip, den sie in Premiere ersetzt. Längen- oder Positionsänderungen passieren danach nur in Premiere (Trimmen des Dynamic-Link-Clips).
2. **Effekt-Szenen kommen immer als Dynamic Link** in die Premiere-Sequenz, nie als gerendertes Video. Ausnahme nur auf ausdrücklichen Wunsch (z. B. Performance) → dann `enqueue_after_effects_render` + `apply_after_effects_render_handoff`, und die Komp bleibt im AE-Projekt erhalten.
3. **Untertitel entstehen in Premiere** auf einer Untertitelspur (`create_caption_track`). Eingebrannte Social-Untertitel: `add_caption_graphics` mit einer in AE gebauten MOGRT. ffmpeg-Einbrennen (`untertitel.py --brennen`) nur noch für Abnahme-Vorschauen.
4. **Farbe bleibt in Premiere.** In AE keinen Look/LUT auf Komps legen, sonst wird die Szene doppelt gegradet (Lumetri liegt in Premiere auf der Einstellungsebene darüber).
5. **Ein AE-Projekt pro Videoprojekt**: `01 Projekt/<Name>_AE_01.aep` (Versionsname: `projekt.py version "<projekt>" --art aep`). Für AE gebaute Importdateien liegen in `00 Material/01 AE-Importe/`. Neue AE-Versionen nur zusammen mit einer neuen Premiere-Version, weil Dynamic Links auf genau eine `.aep` zeigen. Nach jeder AE-Änderung speichern – Premiere liest die Komp aus der gespeicherten Datei.
6. **Benennung**: Effekt-Szenen `FX_<segment-id>_<kurz>` (z. B. `FX_s07_TrikotLogo`), Grafiken `GFX_<id>_<kurz>` (z. B. `GFX_g02_Bauchbinde_Mueller`). Kein Leer- oder Sonderzeichen. AE-Ordner `FX`, `GFX`, `Footage`, `Vorlagen`.
7. Format jeder Komp = Sequenzformat (Breite, Höhe, fps, Pixelseitenverhältnis 1). Grafik-Komps mit transparentem Hintergrund (keine Hintergrundebene).

## Werkzeuge

Zwei MCP-Server arbeiten zusammen:

**`premiere` (premiere-pro-mcp, CEP-Panel „MCP Bridge“ in Premiere)** – Schnitt, Dynamic-Link-Übergabe, Untertitel:
- `verify_premiere_connection` · `verify_after_effects_connection` (prüft das AE-Panel „MCP for Adobe After Effects“)
- `preview_send_clip_to_after_effects` → `apply_send_clip_to_after_effects`: ersetzt einen Timeline-Clip durch eine neue AE-Komp mit exakt seinem Quellbereich (wie „Durch After Effects-Komposition ersetzen“). Effekte und Bewegung des Original-Clips werden **nicht** übernommen – die Vorschau listet sie; Skalierung/Position ggf. in der AE-Komp nachbauen.
- `import_ae_comps` (mit `comp_names`) → `add_to_timeline` bzw. `replace_clip`: fertige AE-Komps per Dynamic Link holen.
- `create_caption_track`, `plan_captions`, `check_captions`, `add_caption_graphics`, `read_sequence_captions`.
- `export_frame`: Kontrolle. Nach einer Änderung der AE-Komp kann Premiere ein altes Bild aus dem Cache liefern → einen Zeitpunkt prüfen, der seit der Änderung noch nicht exportiert wurde.

**`aftereffects` (@kumoproductions/mcp-aftereffects, ohne Panel)** – Bauen in AE:
- `ae_version_info`, `ae_context` zu Beginn; `ae_catalog` listet die Operationen.
- `ae_do` mit `batch.run` für mehrere Schritte in **einem** Rückgängig-Schritt (comp.create, layer.create_text/shape/solid/footage, keyframe.add, effect.add, expression.set, mask.add, text.set_style …).
- `ae_render_frame` zur Sichtkontrolle eines Einzelbilds, `ae_save_project` nach jeder Änderung.
- `project.open` / `project.new` nur nach Rücksprache, wenn noch kein passendes AE-Projekt offen ist.

## Abläufe

**A) Bestehenden Clip in AE veredeln** (Compositing, Tracking, Retusche, Logo aufs Trikot)
1. In Premiere den Clip fertig schneiden (In/Out stehen).
2. AE-Projekt des Videos in AE öffnen und speichern (muss im Projektordner liegen).
3. `preview_send_clip_to_after_effects` (node_id, ae_project_path, approved_workspace_path = Projektordner, comp_name `FX_…`) → Liste nicht übernommener Effekte prüfen → `apply_send_clip_to_after_effects`.
4. In AE an der neuen Komp arbeiten (`ae_do`), Einzelbilder mit `ae_render_frame` prüfen, speichern.
5. In Premiere ein Standbild an der Stelle exportieren und ansehen.

**B) Neue Grafik/Effekt-Szene bauen** (Titel, Bauchbinde, Kennzahl, Endcard, Logo-Animation)
1. Text, Namen, Zahlen vorher bestätigen lassen; CI aus dem Kundenprofil (Farben, Schriften, Logo).
2. In AE Komp `GFX_…` im Sequenzformat bauen (transparent), Dauer = geplante Länge im Schnitt.
3. `ae_render_frame` an 2–3 Zeitpunkten (Einblendung, Stand, Ausblendung) → dem Nutzer zeigen.
4. Speichern, dann in Premiere `import_ae_comps` (comp_names) in die Ablage `AE Dynamic Link` und mit `add_to_timeline` auf die Grafikspur (V2/V3 …) an die Position aus dem Schnittplan.

**C) Änderungen**
- Timing/Länge → nur Premiere (Dynamic-Link-Clip trimmen/verschieben). Muss die Komp länger werden: zuerst in AE die Komp-Dauer verlängern, speichern, dann in Premiere trimmen.
- Inhalt (Text, Animation, Effekt) → nur in AE, speichern; Premiere aktualisiert den Dynamic Link selbst.

## Stolpersteine
- AE nicht gefunden (`AE_NOT_FOUND`): AE liegt nicht im Standardpfad → Umgebungsvariable `AE_MCP_EXE` auf `…\Support Files\AfterFX.exe` setzen (Benutzer-Umgebungsvariable), Claude neu starten.
- AE-Einstellung **Skripterstellung und Expressions → „Skripten das Schreiben von Dateien und den Zugriff auf das Netzwerk erlauben“** muss an sein.
- `verify_after_effects_connection` meldet „no heartbeat“: AE läuft nicht oder das Panel **Fenster > Erweiterungen > MCP for Adobe After Effects** ist nicht offen.
- Dynamic-Link-Clips sind rechenintensiv: bei ruckelnder Wiedergabe in Premiere Vorschau rendern (Enter) – nicht in Videos umwandeln.
- Deutsche Oberflächen: Effekt- und Eigenschaftsnamen sind lokalisiert (z. B. „Lumetri-Farbe“). Namen immer erst auslesen (`list_clip_effects`, `ae_do property.list`), nicht raten.
- Ein bestehender Clip, der schon in einer AE-Komp steckt, wird nicht ein zweites Mal gesendet – die vorhandene Komp in AE bearbeiten.
