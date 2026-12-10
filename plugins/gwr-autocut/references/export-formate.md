# Export-Formate

Vor dem Export immer mit dem Briefing abgleichen. Plattformvorgaben ändern sich – bei Unsicherheit aktuelle Vorgaben recherchieren.

| Kanal | Format | Auflösung | fps | Codec | Hinweise |
|---|---|---|---|---|---|
| YouTube | 16:9 | 3840×2160 oder 1920×1080 | wie Material (25/50) | H.264, hohe Bitrate (4K ≈ 45–60 Mbit/s) | Untertitel separat als SRT |
| YouTube Shorts / Reels / TikTok | 9:16 | 1080×1920 | 25/30 | H.264, ≈ 15–20 Mbit/s | Text in der Safe Zone (oben/unten ~250 px frei) |
| Instagram Feed | 4:5 | 1080×1350 | 25/30 | H.264 | |
| LinkedIn | 16:9 oder 1:1 | 1920×1080 / 1080×1080 | 25/30 | H.264 | Untertitel einbrennen (oft stumm abgespielt) |
| Website-Loop | 16:9 | 1920×1080 | 25 | H.264 ohne Ton, kurz halten | zusätzlich WebM möglich |
| Abnahme/Kunde | 16:9 | 1920×1080 | wie Sequenz | H.264, ≈ 10 Mbit/s | mit Timecode-Einblendung optional |
| Master/Archiv | wie Sequenz | volle Auflösung | wie Sequenz | ProRes 422 HQ (Mac) / DNxHR HQ | |

Ton: AAC 48 kHz Stereo, 320 kbit/s. Lautheit Social/Web ≈ −14 LUFS, TV ≈ −23 LUFS.

Exportiert wird aus Premiere (per MCP oder manuell über Datei > Exportieren). Für schnelle Zwischenstände reicht die Vorschau aus `schnittplan.py vorschau`.
