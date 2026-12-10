# Premiere-Anbindung

Es gibt kein offizielles Adobe-MCP für Premiere. Genutzt werden Community-Server, die alle nach demselben Prinzip arbeiten:

Claude ⇄ MCP-Server (Node.js, lokal) ⇄ WebSocket/Dateibrücke ⇄ CEP-Panel in Premiere ⇄ ExtendScript ⇄ Premiere

## Grundsatz: XML zuerst, MCP für Feinarbeit
1. **Grobschnitt immer als XML** (`schnittplan.py xml`) importieren. Das ist stabil, unabhängig vom MCP und erzeugt eine echte, editierbare Sequenz.
2. **MCP** für alles danach: Sequenz öffnen, Marker lesen, Effekte/Lumetri-Looks, Pegel, Titel/Untertitel, Export.
3. Fällt das MCP aus, bleibt die XML-Sequenz nutzbar – der Nutzer kann manuell weiterarbeiten.

## Installation (einmalig pro Rechner)
Bekannte Server (Stand Dez. 2026, jeweils README des Projekts befolgen):
- `leancoderkavy/premiere-pro-mcp` – npm-Paket, installiert das CEP-Panel mit (`npx -y premiere-pro-mcp --install-cep`), Mac & Windows.
- `hetpatel-11/Adobe_Premiere_Pro_MCP` – bietet ein `.mcpb`-Paket für Claude Desktop.
- `antipaster/Adobe-Premiere-Pro-MCP` – Windows, `install.bat`.

Ablauf allgemein:
1. Node.js installieren (Setup-Check).
2. Server laut README installieren und in Claude Desktop/Claude Code eintragen.
3. Premiere starten, ein Projekt öffnen, Fenster > Erweiterungen > Panel des Servers öffnen („MCP Bridge“ o. ä.) – es muss „verbunden“ melden.
4. Claude neu starten, falls die Werkzeuge nicht erscheinen. Berechtigungen beim ersten Aufruf erlauben.

## Verbindungstest
- Projektinfo abfragen (z. B. Werkzeug für Projekt-/Sequenzinfo).
- Erst wenn das klappt, schreibende Aktionen ausführen.
- Vor größeren MCP-Aktionen: Nutzer bitten, das Premiere-Projekt zu speichern (oder per MCP speichern), damit Strg/Cmd+Z-Ketten nicht das Einzige sind.

## Bekannte Stolpersteine
- Panel zeigt „Warten auf Claude…“ → MCP-Server nicht registriert oder Claude läuft nicht.
- Pfade mit Umlauten/Leerzeichen: XML nutzt URL-kodierte `file://localhost/…`-Pfade; falls Premiere Medien als „offline“ zeigt, in Premiere „Medien verknüpfen“ auf den `material/`-Ordner.
- Bildraten-Mix (25/30/50 fps): Sequenz-fps steht im Schnittplan; Premiere konformiert automatisch.
- Werkzeugnamen unterscheiden sich je Server – vor Nutzung die verfügbaren Tools ansehen, nicht raten.
