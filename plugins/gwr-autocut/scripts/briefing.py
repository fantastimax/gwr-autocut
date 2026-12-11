#!/usr/bin/env python3
"""Briefing als Datei (briefing.json) + daraus abgeleiteter Ablaufplan.

  python briefing.py vorlage                               leere Vorlage (JSON) ausgeben
  python briefing.py speichern <projekt> --json '{…}'      Antworten speichern (mit vorhandenen zusammenführen),
                                                           Standardwerte je Videotyp ergänzen, briefing.md erzeugen
  python briefing.py ablauf <projekt>                      ablauf.md: Schritte in Reihenfolge mit zuständigem Skill
  python briefing.py abhaken <projekt> 3 4                 Schritte in ablauf.md als erledigt markieren
  python briefing.py zeigen <projekt>

Feldwerte: siehe references/fragebogen.md
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import pfad as struktur_pfad  # noqa: E402
from _gemeinsam import fehler, lade_json, speichere_json  # noqa: E402
from _kunden import kunde_pfad  # noqa: E402

VORLAGE = {
    "projekt": "", "projektmodus": None, "projektordner": None, "premiere_projekt": None,
    "kunde": None, "videotyp": None, "material": None,
    "formate": [], "laenge_s": None, "anzahl": 1,
    "ziel": "", "zielgruppe": "", "tonalitaet": "", "kernbotschaft": "",
    "voiceover": None, "musik": None, "untertitel": None, "sounddesign": None,
    "grafiken": [], "pflicht": [], "no_gos": [], "kriterien": [],
    "storyboard": None, "script": None, "material_ordner": None, "referenzen": [],
    "ki": {"stil": None, "elemente": None, "budget_credits": None},
    "abgabe": {"termin": None, "exporte": []},
    "annahmen": [], "stand": "",
}

STANDARD = {
    "reel": {"formate": ["9:16"], "untertitel": "social", "sounddesign": "social", "grafiken": ["stichworte", "endcard"],
             "musik": "suchen", "laenge_s": 30},
    "imagefilm": {"formate": ["16:9"], "untertitel": "klassisch", "sounddesign": "dezent",
                  "grafiken": ["bauchbinden", "titel", "endcard"], "musik": "suchen", "laenge_s": 90},
    "vlog": {"formate": ["16:9"], "untertitel": "klassisch", "sounddesign": "dezent", "grafiken": ["titel"],
             "musik": "suchen", "laenge_s": 300},
    "podcast": {"formate": ["9:16"], "untertitel": "social", "sounddesign": "aus", "grafiken": ["bauchbinden"],
                "musik": "keine", "laenge_s": 45, "anzahl": 5},
    "erklaervideo": {"formate": ["16:9"], "untertitel": "klassisch", "sounddesign": "dezent",
                     "grafiken": ["titel", "kennzahlen"], "musik": "suchen", "laenge_s": 120},
    "produktvideo": {"formate": ["16:9", "9:16"], "untertitel": "social", "sounddesign": "social",
                     "grafiken": ["kennzahlen", "endcard"], "musik": "suchen", "laenge_s": 45},
    "event": {"formate": ["16:9", "9:16"], "untertitel": "aus", "sounddesign": "dezent", "grafiken": ["titel", "endcard"],
              "musik": "suchen", "laenge_s": 90},
    "testimonial": {"formate": ["16:9"], "untertitel": "klassisch", "sounddesign": "dezent",
                    "grafiken": ["bauchbinden", "endcard"], "musik": "suchen", "laenge_s": 90},
}
ERLAUBT = {
    "projektmodus": {"neu", "fortsetzen", "premiere"},
    "videotyp": set(STANDARD) | {"sonstiges"},
    "material": {"footage", "ki", "mix"},
    "voiceover": {"keins", "im_material", "vorhanden", "generieren"},
    "musik": {"keine", "vorhanden", "suchen", "generieren"},
    "untertitel": {"aus", "klassisch", "social"},
    "sounddesign": {"aus", "dezent", "social"},
}


def zusammenfuehren(alt: dict, neu: dict) -> dict:
    aus = dict(alt)
    for k, v in neu.items():
        if isinstance(v, dict) and isinstance(aus.get(k), dict):
            aus[k] = zusammenfuehren(aus[k], v)
        else:
            aus[k] = v
    return aus


def standard_ergaenzen(b: dict) -> list[str]:
    annahmen = []
    typ = b.get("videotyp")
    for feld, wert in STANDARD.get(typ, {}).items():
        if b.get(feld) in (None, [], "") or (feld == "anzahl" and b.get("anzahl") == 1 and typ == "podcast"
                                             and "anzahl" not in b.get("_gesetzt", [])):
            b[feld] = wert
            annahmen.append(f"{feld} = {wert} (Standard für {typ})")
    if not b.get("voiceover"):
        b["voiceover"] = "im_material" if b.get("material") in ("footage", "mix") and typ in (
            "vlog", "podcast", "testimonial") else ("generieren" if b.get("material") == "ki" else "keins")
        annahmen.append(f"voiceover = {b['voiceover']} (Annahme)")
    return annahmen


def pruefen(b: dict) -> list[str]:
    probleme = []
    for feld, erlaubt in ERLAUBT.items():
        if b.get(feld) is not None and b[feld] not in erlaubt:
            probleme.append(f"{feld} = {b[feld]!r} – erlaubt: {', '.join(sorted(erlaubt))}")
    for pflicht in ("videotyp", "material"):
        if not b.get(pflicht):
            probleme.append(f"{pflicht} fehlt")
    if b.get("material") in ("footage", "mix") and not b.get("material_ordner"):
        probleme.append("material_ordner fehlt (wo liegt das Footage?)")
    return probleme


def als_markdown(b: dict) -> str:
    def liste(x):
        return ", ".join(x) if isinstance(x, list) and x else (x or "–")
    z = [f"# Briefing: {b.get('projekt') or 'Unbenannt'}", "", f"Stand: {b.get('stand')}", "",
         "| | |", "|---|---|",
         f"| Projektordner | {b.get('projektordner') or '–'} |",
         f"| Premiere-Datei | {b.get('premiere_projekt') or 'neue Sequenzen per XML-Import'} |",
         f"| Kunde | {b.get('kunde') or '–'} |", f"| Videotyp | {b.get('videotyp')} |",
         f"| Material | {b.get('material')} |", f"| Formate | {liste(b.get('formate'))} |",
         f"| Länge | {b.get('laenge_s')} s{' × ' + str(b['anzahl']) + ' Clips' if (b.get('anzahl') or 1) > 1 else ''} |",
         f"| Voiceover | {b.get('voiceover')} |", f"| Musik | {b.get('musik')} |",
         f"| Untertitel | {b.get('untertitel')} |", f"| Sounddesign | {b.get('sounddesign')} |",
         f"| Grafiken | {liste(b.get('grafiken'))} |", f"| Pflicht | {liste(b.get('pflicht'))} |",
         f"| No-Gos | {liste(b.get('no_gos'))} |", ""]
    for feld, titel in (("ziel", "Ziel"), ("zielgruppe", "Zielgruppe"), ("kernbotschaft", "Kernbotschaft"),
                        ("tonalitaet", "Tonalität")):
        if b.get(feld):
            z += [f"## {titel}", "", b[feld], ""]
    if b.get("kriterien"):
        z += ["## Clip-Kriterien", "", liste(b["kriterien"]), ""]
    if b.get("material") in ("ki", "mix"):
        k = b.get("ki", {})
        z += ["## KI-Generierung", "", f"Stil: {k.get('stil') or '–'} · Elemente: {k.get('elemente') or '–'} · "
              f"Budget: {k.get('budget_credits') or 'nicht festgelegt'} Credits", ""]
    quellen = [f"- {n}: {b[f]}" for f, n in (("material_ordner", "Material"), ("storyboard", "Storyboard"),
                                              ("script", "Script")) if b.get(f)]
    quellen += [f"- Referenz: {r}" for r in b.get("referenzen", [])]
    if quellen:
        z += ["## Quellen", ""] + quellen + [""]
    a = b.get("abgabe", {})
    if a.get("termin") or a.get("exporte"):
        z += ["## Abgabe", "", f"Termin: {a.get('termin') or '–'} · Exporte: {liste(a.get('exporte'))}", ""]
    if b.get("annahmen"):
        z += ["## Annahmen (bitte prüfen)", ""] + [f"- {x}" for x in b["annahmen"]] + [""]
    if b.get("szenenliste"):
        z += ["## Szenenliste", "", "| Nr | Inhalt | Dauer | Quelle |", "|---|---|---|---|"]
        z += [f"| {s.get('nr')} | {s.get('inhalt')} | {s.get('dauer', '')} | {s.get('quelle', '')} |"
              for s in b["szenenliste"]] + [""]
    return "\n".join(z)


def ablauf(b: dict, projekt: Path) -> list[tuple[str, str, str]]:
    """[(Schritt, Skill, Hinweis)]"""
    s: list[tuple[str, str, str]] = []
    s.append(("Ordnerstruktur prüfen/ordnen (00 Material · 01 Projekt · 02 Export · 03 Final)", "video-briefing",
              "projekt.py ordnen – erst Plan zeigen, dann ausführen"))
    mat, typ, vo = b.get("material"), b.get("videotyp"), b.get("voiceover")
    if b.get("kunde") and not kunde_pfad(b["kunde"]):
        s.append(("Kundenprofil anlegen", "kundenprofil", f"Profil '{b['kunde']}' existiert noch nicht"))
    if b.get("referenzen"):
        s.append(("Referenzvideo(s) analysieren", "referenz-analyse", ", ".join(b["referenzen"])))
    if b.get("storyboard"):
        s.append(("Storyboard einlesen → Szenenliste", "video-briefing", b["storyboard"]))
    if mat in ("footage", "mix"):
        s.append(("Material sichten & loggen", "video-sichten", b.get("material_ordner") or ""))
        if vo == "im_material" or typ in ("podcast", "vlog", "testimonial", "imagefilm"):
            s.append(("Ton bereinigen", "audio-feinschliff", "Profil je nach Logbuch"))
    if mat in ("ki", "mix"):
        if not b.get("script") and mat == "ki":
            s.append(("Script entwerfen und freigeben lassen", "ki-video", "vor der Shotlist"))
        s.append(("Shotlist + Stil-Bibel (+ Elemente) anlegen", "ki-video", "ki_shotlist.py anlegen"))
    if vo == "generieren":
        s.append(("Voiceover generieren und analysieren", "ki-video", "VO zuerst – bestimmt das Timing"))
    elif vo == "vorhanden":
        s.append(("VO-Aufnahme bereinigen und transkribieren", "audio-feinschliff", "danach analyse.py"))
    if mat in ("ki", "mix"):
        s.append(("Keyframes generieren → Freigabe (Kontaktbogen)", "ki-video", "Kosten vorher freigeben"))
        s.append(("Videos generieren → prüfen → nachgenerieren", "ki-video", ""))
        s.append(("Shotlist → Schnittplan", "ki-video", "ki_shotlist.py zu-schnittplan"))
    if b.get("musik") and b["musik"] != "keine":
        s.append(("Musik wählen/analysieren, Ducking", "musik-schnitt", b["musik"]))
    modus = {"podcast": "Highlights suchen, Kandidaten vorschlagen", "vlog": "Vlog-Modus", "reel": "Hook in 1–3 s",
             "imagefilm": "Szenenliste als Reihenfolge"}.get(typ, "")
    s.append(("Erster Schnitt (Schnittplan v001)", "video-schnitt", modus))
    if b.get("grafiken"):
        s.append(("Grafiken bauen (After Effects, Dynamic Link)", "motion-graphics", ", ".join(b["grafiken"])))
    s.append(("Look festlegen/angleichen", "farb-looks", "Kunden-Look, falls vorhanden"))
    if b.get("sounddesign") and b["sounddesign"] != "aus":
        s.append(("Sounddesign", "sounddesign", b["sounddesign"]))
    formate = b.get("formate", [])
    if mat in ("footage", "mix") and any(f in formate for f in ("9:16", "4:5", "1:1")):
        s.append(("Hochformat-/Quadrat-Fassung", "reframing", ", ".join(f for f in formate if f != "16:9")))
    if b.get("untertitel") and b["untertitel"] != "aus":
        s.append(("Untertitel", "untertitel", b["untertitel"]))
    if b.get("premiere_projekt"):
        s.append(("Sequenz in bestehende Premiere-Datei importieren", "video-schnitt",
                  Path(b["premiere_projekt"]).name + " – nichts darin überschreiben"))
    s.append(("Qualitätsprüfung durch Prüf-Agent", "schnitt-pruefer", "vor jeder Übergabe"))
    s.append(("Vorschau + XML → Feedback einholen", "video-schnitt", "Timecode-Feedback"))
    s.append(("Feedbackrunden", "video-feedback", "bis Abnahme"))
    s.append(("Effekt-Szenen in After Effects (Dynamic Link)", "effekt-szenen", "alle 'ae'-Einträge des Plans"))
    s.append(("Finalisieren & Export → finale Datei(en) nach 03 Final", "video-finalisieren",
              ", ".join(b.get("abgabe", {}).get("exporte", [])) or ", ".join(formate)))
    s.append(("Aus der Abgabe lernen (KI-Schnitt vs. final)", "video-lernen", "finale Sequenz als XML exportieren"))
    return s


def main() -> None:
    p = argparse.ArgumentParser(description="Briefing & Ablauf")
    sub = p.add_subparsers(dest="befehl", required=True)
    sub.add_parser("vorlage")
    sp = sub.add_parser("speichern")
    sp.add_argument("projekt", type=Path)
    sp.add_argument("--json", required=True)
    for n in ("ablauf", "zeigen"):
        x = sub.add_parser(n)
        x.add_argument("projekt", type=Path)
    h = sub.add_parser("abhaken")
    h.add_argument("projekt", type=Path)
    h.add_argument("nummer", type=int, nargs="+", help="Schritt-Nummer(n) aus ablauf.md")
    a = p.parse_args()

    if a.befehl == "vorlage":
        print(json.dumps(VORLAGE, indent=2, ensure_ascii=False))
        return
    projekt = a.projekt.resolve()
    datei = struktur_pfad(projekt, "briefing_json")
    if a.befehl == "speichern":
        try:
            neu = json.loads(a.json)
        except json.JSONDecodeError as e:
            fehler(f"Ungültiges JSON: {e}")
        alt = lade_json(datei) if datei.exists() else json.loads(json.dumps(VORLAGE))
        b = zusammenfuehren(alt, neu)
        b["_gesetzt"] = sorted(set(b.get("_gesetzt", [])) | set(neu))
        b["stand"] = date.today().isoformat()
        b["projekt"] = b.get("projekt") or projekt.name
        annahmen = standard_ergaenzen(b)
        b["annahmen"] = sorted(set(b.get("annahmen", [])) | set(annahmen))
        speichere_json(datei, b)
        datei.parent.mkdir(parents=True, exist_ok=True)
        struktur_pfad(projekt, "briefing_md").write_text(als_markdown(b), encoding="utf-8")
        probleme = pruefen(b)
        print(f"Gespeichert: {datei} (+ briefing.md)")
        for x in annahmen:
            print("Annahme:", x)
        for x in probleme:
            print("OFFEN:  ", x)
        return
    if a.befehl == "abhaken":
        pfad = struktur_pfad(projekt, "ablauf")
        if not pfad.exists():
            fehler("Noch kein ablauf.md – zuerst 'briefing.py ablauf'.")
        zeilen = pfad.read_text(encoding="utf-8").splitlines()
        for i, zeile in enumerate(zeilen):
            teile = [t.strip() for t in zeile.strip().strip("|").split("|")]
            if len(teile) >= 5 and teile[0].isdigit() and int(teile[0]) in a.nummer:
                zeilen[i] = zeile.rstrip().rsplit("☐", 1)[0] + "☑ |" if "☐" in zeile else zeile
                print(f"☑ {teile[1]}")
        pfad.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
        return
    b = lade_json(datei)
    if a.befehl == "zeigen":
        print(als_markdown(b))
        return
    schritte = ablauf(b, projekt)
    # Erledigte Schritte aus einem früheren Ablaufplan übernehmen (beim Fortsetzen/Ändern des Briefings)
    erledigt = set()
    alt = struktur_pfad(projekt, "ablauf")
    if alt.exists():
        for zeile in alt.read_text(encoding="utf-8").splitlines():
            teile = [t.strip() for t in zeile.strip().strip("|").split("|")]
            if len(teile) >= 5 and teile[-1] in ("☑", "✔", "x", "X"):
                erledigt.add(teile[1])
    z = [f"# Ablauf: {b.get('projekt')}", "", "| # | Schritt | Skill | Hinweis | Erledigt |", "|---|---|---|---|---|"]
    z += [f"| {i} | {s} | {k} | {h} | {'☑' if s in erledigt else '☐'} |" for i, (s, k, h) in enumerate(schritte, 1)]
    alt.parent.mkdir(parents=True, exist_ok=True)
    alt.write_text("\n".join(z) + "\n", encoding="utf-8")
    print("\n".join(z))


if __name__ == "__main__":
    main()
