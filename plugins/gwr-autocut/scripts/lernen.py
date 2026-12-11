#!/usr/bin/env python3
"""Aus echten Projekten lernen: KI-Schnitt mit der abgegebenen Fassung vergleichen und Regeln ableiten.

  python lernen.py vergleich <schnittplan.json> <final.xml> [--projekt P]
        Vergleicht den Schnittplan von AutoCut mit der finalen Sequenz aus Premiere
        (Datei > Exportieren > Final Cut Pro XML). Ergebnis: analyse/lernbericht_<plan>.md + Regelvorschläge.
        Die Kennzahlen werden zusätzlich in der Lernstatistik der Agentur gesammelt.
  python lernen.py statistik [--kunde K] [--typ reel]
        Trends über alle verglichenen Projekte (z. B. „Cutter verlängern Satzenden im Schnitt um 0,2 s“).
  python lernen.py regel "<Regel>" (--agentur | --kunde K) [--typ reel] [--quelle "Projekt X"]
        Bestätigte Regel festhalten: agenturweit in <Kundenprofile>/_agentur/gelernte-regeln.md
        oder im Kundenprofil (profil.md › Gelernte Vorlieben).
  python lernen.py regeln [--kunde K]
        Alle gelernten Regeln anzeigen (vor jedem Schnitt lesen).
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlparse
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import pfad as struktur_pfad  # noqa: E402
from _gemeinsam import fehler, lade_json, zeitcode  # noqa: E402
from _kunden import kunde_pfad, profil_ordner  # noqa: E402
from schnittplan import Plan  # noqa: E402

AGENTUR = "_agentur"


# ---------------------------------------------------------------- Premiere-XML lesen

def rate_von(el) -> float:
    r = el.find("rate") if el is not None else None
    if r is None:
        return 25.0
    basis = float(r.findtext("timebase", "25"))
    return basis * 1000 / 1001 if (r.findtext("ntsc", "FALSE").upper() == "TRUE") else basis


def xml_lesen(pfad: Path) -> dict:
    try:
        wurzel = ET.parse(pfad).getroot()
    except ET.ParseError as e:
        fehler(f"XML nicht lesbar: {e}")
    seq = wurzel.find(".//sequence")
    if seq is None:
        fehler("Keine Sequenz in der XML gefunden.")
    fps = rate_von(seq)
    dateien: dict[str, str] = {}
    for f in wurzel.iter("file"):
        fid, url = f.get("id"), f.findtext("pathurl")
        if fid and url:
            dateien[fid] = unquote(urlparse(url).path)
    def spuren(art: str) -> list[list[dict]]:
        aus = []
        for track in seq.findall(f"./media/{art}/track"):
            clips = []
            for c in track.findall("clipitem"):
                if c.findtext("enabled", "TRUE").upper() == "FALSE":
                    continue
                f = c.find("file")
                quelle = dateien.get(f.get("id")) if f is not None else None
                if quelle is None and f is not None and f.findtext("pathurl"):
                    quelle = unquote(urlparse(f.findtext("pathurl")).path)
                if not quelle:
                    continue
                cfps = rate_von(c) if c.find("rate") is not None else fps
                a, o = int(c.findtext("in", "0")), int(c.findtext("out", "0"))
                s, e = int(c.findtext("start", "-1")), int(c.findtext("end", "-1"))
                if s < 0 and e >= 0:          # Übergang am Anfang: Start aus Ende und Länge
                    s = e - (o - a)
                if e < 0 and s >= 0:
                    e = s + (o - a)
                clips.append({"quelle": quelle, "name": Path(quelle).name, "tl_start": s / fps, "tl_ende": e / fps,
                              "in": a / cfps, "out": o / cfps})
            aus.append(sorted(clips, key=lambda x: x["tl_start"]))
        return aus
    video, audio = spuren("video"), spuren("audio")
    laenge = max([c["tl_ende"] for t in video + audio for c in t] or [0])
    return {"name": seq.findtext("name"), "fps": fps, "video": video, "audio": audio, "laenge": laenge}


# ---------------------------------------------------------------- Vergleich

def stamm(pfad: str) -> str:
    """Gleicher Clip trotz anderer Endung/Variante: material/A001.mp4 == aufbereitet/A001.mov == A001_9x16.mp4"""
    s = Path(pfad).stem.lower()
    return re.sub(r"_(9x16|4x5|1x1|16x9)$", "", s)


def ueberlappung(a0, a1, b0, b1) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def vergleichen(plan: Plan, final: dict) -> dict:
    ki = [e for e in plan.haupt if e.get("quelle") and not plan.ist_bild(e["quelle"])]
    v1 = final["video"][0] if final["video"] else []
    oben = [c for t in final["video"][1:] for c in t]
    paare, frei_final = [], list(range(len(v1)))
    for e in ki:
        beste, wert = None, 0.0
        for i in frei_final:
            c = v1[i]
            if stamm(c["quelle"]) != stamm(e["quelle"]):
                continue
            u = ueberlappung(e["in"], e["out"], c["in"], c["out"])
            if u > wert:
                beste, wert = i, u
        if beste is not None and wert >= 0.3 * min(e["laenge"], v1[beste]["out"] - v1[beste]["in"]):
            paare.append((e, v1[beste]))
            frei_final.remove(beste)
        else:
            paare.append((e, None))
    behalten = [(e, c) for e, c in paare if c]
    entfernt = [e for e, c in paare if not c]
    bilder = {stamm(e["quelle"]) for e in plan.haupt if e.get("quelle") and plan.ist_bild(e["quelle"])}
    neu = [v1[i] for i in frei_final if stamm(v1[i]["quelle"]) not in bilder]  # Standbilder/Endcards zählen nicht als neu
    d_in = [c["in"] - e["in"] for e, c in behalten]
    d_out = [c["out"] - e["out"] for e, c in behalten]
    reihenfolge_ki = [v1.index(c) for e, c in behalten]
    vertauscht = sum(1 for i in range(len(reihenfolge_ki)) for j in range(i + 1, len(reihenfolge_ki))
                     if reihenfolge_ki[i] > reihenfolge_ki[j])
    ki_laengen = [e["laenge"] for e in plan.haupt]
    fin_laengen = [c["tl_ende"] - c["tl_start"] for c in v1]
    return {
        "ki_laenge": round(plan.gesamt, 2), "final_laenge": round(final["laenge"], 2),
        "ki_segmente": len(plan.haupt), "final_segmente": len(v1),
        "ki_einstellung_s": round(statistics.mean(ki_laengen), 2) if ki_laengen else None,
        "final_einstellung_s": round(statistics.mean(fin_laengen), 2) if fin_laengen else None,
        "behalten": len(behalten), "entfernt": len(entfernt), "neu": len(neu),
        "in_median_s": round(statistics.median(d_in), 3) if d_in else 0.0,
        "out_median_s": round(statistics.median(d_out), 3) if d_out else 0.0,
        "vertauschungen": vertauscht,
        "ki_ueberlagerungen": len(plan.ueber), "final_ueberlagerungen": len(oben),
        "_behalten": behalten, "_entfernt": entfernt, "_neu": neu,
    }


def regelvorschlaege(v: dict) -> list[str]:
    r = []
    if v["out_median_s"] >= 0.1:
        r.append(f"Satzenden: Cutter lassen im Schnitt {v['out_median_s']:.2f} s mehr Luft nach dem letzten Wort → `out` später setzen.")
    elif v["out_median_s"] <= -0.1:
        r.append(f"Satzenden: Cutter schneiden {abs(v['out_median_s']):.2f} s knapper → nach dem letzten Wort weniger stehen lassen.")
    if v["in_median_s"] <= -0.1:
        r.append(f"Satzanfänge: Cutter steigen {abs(v['in_median_s']):.2f} s früher ein → mehr Vorlauf vor dem ersten Wort.")
    elif v["in_median_s"] >= 0.1:
        r.append(f"Satzanfänge: Cutter steigen {v['in_median_s']:.2f} s später ein → Einatmer/Anlauf wegschneiden.")
    if v["ki_laenge"] and v["final_laenge"] < 0.9 * v["ki_laenge"]:
        r.append(f"Länge: Finale Fassung ist {100 * (1 - v['final_laenge'] / v['ki_laenge']):.0f} % kürzer → erster Schnitt straffer, Nebensätze eher weglassen.")
    elif v["ki_laenge"] and v["final_laenge"] > 1.1 * v["ki_laenge"]:
        r.append(f"Länge: Finale Fassung ist {100 * (v['final_laenge'] / v['ki_laenge'] - 1):.0f} % länger → im ersten Schnitt mehr Inhalte stehen lassen.")
    if v["ki_einstellung_s"] and v["final_einstellung_s"]:
        q = v["final_einstellung_s"] / v["ki_einstellung_s"]
        if q < 0.8:
            r.append(f"Rhythmus: Einstellungen im Schnitt {v['final_einstellung_s']:.1f} s statt {v['ki_einstellung_s']:.1f} s → schneller schneiden.")
        elif q > 1.25:
            r.append(f"Rhythmus: Einstellungen im Schnitt {v['final_einstellung_s']:.1f} s statt {v['ki_einstellung_s']:.1f} s → ruhiger schneiden.")
    if v["final_ueberlagerungen"] >= v["ki_ueberlagerungen"] + 3:
        r.append(f"B-Roll/Grafik: {v['final_ueberlagerungen'] - v['ki_ueberlagerungen']} Überlagerungen ergänzt → Sprechpassagen stärker bebildern.")
    if v["entfernt"] >= max(2, 0.25 * v["ki_segmente"]):
        r.append(f"Auswahl: {v['entfernt']} von {v['ki_segmente']} KI-Segmenten gestrichen → Gründe im Bericht prüfen (Inhalt? Qualität? Länge?).")
    if v["vertauschungen"] >= 2:
        r.append("Dramaturgie: Reihenfolge wurde umgestellt → Einstieg/Aufbau der finalen Fassung als Muster übernehmen.")
    return r


def bericht(plan: Plan, final: dict, v: dict, regeln: list[str]) -> str:
    z = [f"# Lernbericht: {plan.daten.get('projekt')} – KI v{plan.daten.get('version')} vs. finale Fassung", "",
         f"Finale Sequenz: {final['name']}", "",
         "| | KI-Schnitt | Final |", "|---|---|---|",
         f"| Länge | {zeitcode(v['ki_laenge'])} | {zeitcode(v['final_laenge'])} |",
         f"| Segmente Hauptspur | {v['ki_segmente']} | {v['final_segmente']} |",
         f"| Ø Einstellung | {v['ki_einstellung_s']} s | {v['final_einstellung_s']} s |",
         f"| Überlagerungen (B-Roll/Grafik) | {v['ki_ueberlagerungen']} | {v['final_ueberlagerungen']} |", "",
         f"Behalten: {v['behalten']} · gestrichen: {v['entfernt']} · neu dazu: {v['neu']} · "
         f"In-Punkte Median {v['in_median_s']:+.2f} s · Out-Punkte Median {v['out_median_s']:+.2f} s · "
         f"Umstellungen: {v['vertauschungen']}", ""]
    if v["_entfernt"]:
        z += ["## Gestrichen (KI hatte es drin)", ""]
        for e in v["_entfernt"]:
            text = plan.text(e)
            z.append(f"- {e['id']} {Path(e['quelle']).name} {zeitcode(e['in'])}–{zeitcode(e['out'])}: "
                     f"{('„' + text[:100] + '“ ') if text else ''}{e.get('grund', '')}")
        z.append("")
    if v["_neu"]:
        z += ["## Neu dazu (hat die KI nicht gewählt)", ""]
        for c in v["_neu"]:
            z.append(f"- {c['name']} {zeitcode(c['in'])}–{zeitcode(c['out'])} (Timeline {zeitcode(c['tl_start'])})")
        z.append("")
    grosse = [(e, c) for e, c in v["_behalten"] if abs(c["in"] - e["in"]) > 0.4 or abs(c["out"] - e["out"]) > 0.4]
    if grosse:
        z += ["## Deutlich getrimmt", ""]
        for e, c in grosse:
            z.append(f"- {e['id']} {Path(e['quelle']).name}: In {c['in'] - e['in']:+.2f} s, Out {c['out'] - e['out']:+.2f} s")
        z.append("")
    z += ["## Regelvorschläge", ""] + ([f"- {r}" for r in regeln] or ["- Keine deutlichen Muster – KI-Schnitt war nah an der finalen Fassung."])
    z += ["", "Vorschläge mit dem Nutzer besprechen; bestätigte Regeln mit `lernen.py regel …` festhalten.", ""]
    return "\n".join(z)


# ---------------------------------------------------------------- Ablage

def agentur_ordner() -> Path:
    p = profil_ordner() / AGENTUR
    p.mkdir(parents=True, exist_ok=True)
    return p


def befehl_vergleich(plan_pfad: Path, xml_pfad: Path, projekt: Path | None) -> None:
    plan = Plan(plan_pfad, projekt)
    final = xml_lesen(xml_pfad)
    v = vergleichen(plan, final)
    regeln = regelvorschlaege(v)
    text = bericht(plan, final, v, regeln)
    ziel = struktur_pfad(plan.projekt, "analyse") / f"lernbericht_{plan.pfad.stem}.md"
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(text, encoding="utf-8")
    print(text)
    print(f"Bericht: {ziel}")
    bj = struktur_pfad(plan.projekt, "briefing_json")
    b = lade_json(bj) if bj.exists() else {}
    eintrag = {k: val for k, val in v.items() if not k.startswith("_")}
    eintrag.update({"datum": date.today().isoformat(), "projekt": plan.daten.get("projekt"),
                    "kunde": plan.daten.get("kunde") or b.get("kunde"), "typ": b.get("videotyp")})
    try:
        with (agentur_ordner() / "lernstatistik.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(eintrag, ensure_ascii=False) + "\n")
    except OSError as e:
        print(f"Hinweis: Lernstatistik nicht gespeichert ({e})")


def befehl_statistik(kunde: str | None, typ: str | None) -> None:
    datei = agentur_ordner() / "lernstatistik.jsonl"
    if not datei.exists():
        print("Noch keine Vergleiche gesammelt.")
        return
    zeilen = [json.loads(z) for z in datei.read_text(encoding="utf-8").splitlines() if z.strip()]
    zeilen = [z for z in zeilen if (not kunde or z.get("kunde") == kunde) and (not typ or z.get("typ") == typ)]
    if not zeilen:
        print("Keine passenden Vergleiche.")
        return
    def med(k):
        w = [z[k] for z in zeilen if z.get(k) is not None]
        return statistics.median(w) if w else None
    kuerzung = [1 - z["final_laenge"] / z["ki_laenge"] for z in zeilen if z.get("ki_laenge")]
    print(f"{len(zeilen)} Vergleiche{' für ' + kunde if kunde else ''}{' (' + typ + ')' if typ else ''}:")
    print(f"  In-Punkte Median {med('in_median_s'):+.2f} s · Out-Punkte Median {med('out_median_s'):+.2f} s")
    k = 100 * statistics.median(kuerzung)
    print(f"  Länge: finale Fassung im Median {abs(k):.0f} % {'kürzer' if k >= 0 else 'länger'} als der KI-Schnitt")
    print(f"  Ø Einstellung KI {med('ki_einstellung_s')} s → final {med('final_einstellung_s')} s")
    print(f"  Gestrichene KI-Segmente im Median: {med('entfernt')} · neu dazu: {med('neu')}")
    if len(zeilen) < 3:
        print("  (Noch wenige Vergleiche – Trends erst ab ~3 Projekten belastbar.)")


def befehl_regel(text: str, agentur: bool, kunde: str | None, typ: str | None, quelle: str | None) -> None:
    zeile = f"- [{date.today().isoformat()}]{' (' + typ + ')' if typ else ''} {text}{' – Quelle: ' + quelle if quelle else ''}"
    if agentur:
        datei = agentur_ordner() / "gelernte-regeln.md"
        if not datei.exists():
            datei.write_text("# Gelernte Schnittregeln der Agentur\n\nGelten für alle Kunden; Kundenprofile gehen vor.\n\n",
                             encoding="utf-8")
        with datei.open("a", encoding="utf-8") as f:
            f.write(zeile + "\n")
        print(f"Agenturregel gespeichert: {datei}")
        return
    p = kunde_pfad(kunde or "")
    if not p:
        fehler(f"Kundenprofil '{kunde}' nicht gefunden.")
    md = p / "profil.md"
    inhalt = md.read_text(encoding="utf-8") if md.exists() else "# Kundenprofil\n\n## Gelernte Vorlieben\n"
    if "## Gelernte Vorlieben" not in inhalt:
        inhalt += "\n## Gelernte Vorlieben\n"
    kopf, rest = inhalt.split("## Gelernte Vorlieben", 1)
    abschnitt, sep, danach = rest.partition("\n## ")
    abschnitt = abschnitt.rstrip() + "\n" + zeile + "\n"
    md.write_text(kopf + "## Gelernte Vorlieben" + abschnitt + ("\n## " + danach if sep else ""), encoding="utf-8")
    print(f"Kundenregel gespeichert: {md}")


def befehl_regeln(kunde: str | None) -> None:
    datei = profil_ordner() / AGENTUR / "gelernte-regeln.md"
    print(datei.read_text(encoding="utf-8") if datei.exists() else "Noch keine Agenturregeln.")
    if kunde:
        p = kunde_pfad(kunde)
        if p and (p / "profil.md").exists():
            inhalt = (p / "profil.md").read_text(encoding="utf-8")
            if "## Gelernte Vorlieben" in inhalt:
                print(f"\n## Gelernte Vorlieben – {kunde}" + inhalt.split("## Gelernte Vorlieben", 1)[1].split("\n## ")[0])


def main() -> None:
    p = argparse.ArgumentParser(description="Aus fertigen Projekten lernen")
    sub = p.add_subparsers(dest="befehl", required=True)
    v = sub.add_parser("vergleich")
    v.add_argument("plan", type=Path)
    v.add_argument("xml", type=Path)
    v.add_argument("--projekt", type=Path)
    s = sub.add_parser("statistik")
    s.add_argument("--kunde")
    s.add_argument("--typ")
    r = sub.add_parser("regel")
    r.add_argument("text")
    gruppe = r.add_mutually_exclusive_group(required=True)
    gruppe.add_argument("--agentur", action="store_true")
    gruppe.add_argument("--kunde")
    r.add_argument("--typ")
    r.add_argument("--quelle")
    rs = sub.add_parser("regeln")
    rs.add_argument("--kunde")
    a = p.parse_args()
    if a.befehl == "vergleich":
        befehl_vergleich(a.plan, a.xml, a.projekt)
    elif a.befehl == "statistik":
        befehl_statistik(a.kunde, a.typ)
    elif a.befehl == "regel":
        befehl_regel(a.text, a.agentur, a.kunde, a.typ, a.quelle)
    else:
        befehl_regeln(a.kunde)


if __name__ == "__main__":
    main()
