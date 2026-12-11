# GWR AutoCut

Videoschnitt-Agent für Claude: vom Briefing über das Sichten von Rohmaterial, den ersten Schnitt und KI-generierte Szenen bis zu Feedbackrunden und dem fertigen Export aus Adobe Premiere. Geschnitten wird immer in Premiere; effektbasierte Szenen und animierte Grafiken baut After Effects und liefert sie per Dynamic Link zurück, Untertitel entstehen in Premiere.

Dieses Repository ist ein **Claude-Plugin-Marketplace**. Es enthält das Plugin `gwr-autocut` im Ordner [`plugins/gwr-autocut`](plugins/gwr-autocut) – dort steht auch die ausführliche Beschreibung aller Skills und Skripte.

## Installieren

Voraussetzung: ein bezahltes Claude-Konto (Plugins gibt es nicht im kostenlosen Plan).

**Claude Desktop-App**
1. Links **Anpassen** → **Plugins** öffnen.
2. **Add marketplace** wählen und `fantastimax/gwr-autocut` eingeben.
3. Bei **GWR AutoCut** auf **Installieren** klicken.

**Claude Code (Terminal)**
```bash
claude plugin marketplace add fantastimax/gwr-autocut
claude plugin install gwr-autocut@gwr-plugins
```

Danach in Claude schreiben: **„Richte den Videoschnitt ein“**. Der Setup-Skill prüft den Rechner, installiert fehlende Programme (nach Rückfrage) und verbindet Premiere und After Effects.

## Aktualisieren

- Desktop-App: unter **Plugins** beim Marketplace `gwr-plugins` auf **Update** klicken.
- Claude Code: `claude plugin marketplace update gwr-plugins`

## Was man damit macht

Einfach losschreiben, z. B. „Neues Video: Imagefilm für Kunde X, Material liegt auf dem Server“, „Schneide aus dem Podcast die 5 lustigsten Momente als Reels“ oder „Erstelle ein KI-Video nach diesem Script“. Claude fragt zuerst, ob ein neues Projekt angelegt, ein bestehendes fortgesetzt oder in eine vorhandene Premiere-Datei gearbeitet werden soll, und stellt dann ein paar Auswahlfragen zum Video.

## Was das Plugin braucht

- Python 3.9+, FFmpeg, faster-whisper (Transkription) – richtet der Setup-Skill ein
- Adobe Premiere Pro, optional mit einem Community-Premiere-MCP für die Finalisierung
- Adobe After Effects für Effekt-Szenen und Grafiken (Dynamic Link), mit dem AE-MCP `@kumoproductions/mcp-aftereffects` und dem AE-Panel des Premiere-MCP
- Für KI-Szenen: Higgsfield-Connector in Claude und ein Higgsfield-Konto mit Credits

Kundenprofile (CI) und Videoprojekte liegen **nicht** in diesem Repository, sondern auf dem eigenen Rechner bzw. einem gemeinsamen Laufwerk.

## Für Entwickler

Änderungen am Plugin unter `plugins/gwr-autocut/` vornehmen, Version in `plugins/gwr-autocut/.claude-plugin/plugin.json` hochzählen und prüfen:
```bash
claude plugin validate .
```
