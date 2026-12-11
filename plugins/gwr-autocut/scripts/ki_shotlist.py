#!/usr/bin/env python3
"""KI-Shotlist (00 Material/00 Claude-Files/ki/shotlist.json): Planung, Freigaben, Downloads, Kosten und Übergabe an den Schnitt.

  anlegen <projekt>                         Shotlist aus briefing.json (+ Szenenliste) anlegen
  pruefen <shotlist>                        Vollständigkeit, Elemente, Dateien, Freigaben, Dauern
  tabelle <shotlist>                        generiert/shotlist.md (Übersicht mit Status)
  kontaktbogen <shotlist> [--art keyframe|video]
                                            Freigabe-Übersicht als Bild (generiert/freigabe_<art>.jpg)
  laden <shotlist> --art keyframe|video|vo|musik|element [--shot 03 | --id figur_anna]
        (--url URL | --datei PFAD) [--prompt …] [--modell …] [--seed …] [--job …] [--kosten 12]
                                            Ergebnis versioniert speichern, Shotlist + prompts.md aktualisieren
  setzen <shotlist> --art keyframe|video [--shot 03] feld=wert …   z. B. status=freigegeben
  kosten <shotlist>                         Summe der Credits je Art, Vergleich mit Budget aus briefing.json
  zu-schnittplan <shotlist> [-o schnittplan/v001.json]
                                            Schnittplan bauen: Dauern aus dem Voiceover-Timing, VO pro Shot,
                                            Musik mit Ducking; ohne Videos → Animatic aus Keyframes

Status je Keyframe/Video: offen → erzeugt → freigegeben | verworfen
Format: references/shotlist-format.md
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import KI_ZIELE, ordner as struktur_ordner, pfad as struktur_pfad, projekt_von as struktur_projekt_von  # noqa: E402
from _gemeinsam import clip_id, fehler, ffprobe, lade_json, speichere_json, zeitcode  # noqa: E402

MAX_KI_DAUER = 10.0


def projekt_von(shotlist: Path) -> Path:
    s = shotlist.resolve()
    gefunden = struktur_projekt_von(s)
    if gefunden:
        return gefunden
    return s.parent.parent if s.parent.name == "generiert" else s.parent   # alte Struktur (vor 0.8)


def leerer_shot(nr: str, **werte) -> dict:
    shot = {"nr": nr, "dauer": 4.0, "quelle": "ki", "bild": "", "kamera": "", "elemente": [], "vo": "",
            "text": None, "keyframe": {"prompt": "", "modell": None, "seed": None, "datei": None, "status": "offen",
                                       "version": 0, "kosten": None},
            "video": {"prompt": "", "modell": None, "seed": None, "datei": None, "status": "offen", "version": 0,
                      "kosten": None}}
    shot.update(werte)
    return shot


# ---------------------------------------------------------------- anlegen / pruefen / tabelle

def befehl_anlegen(projekt: Path) -> None:
    ziel = struktur_pfad(projekt, "shotlist")
    if ziel.exists():
        fehler(f"Shotlist existiert schon: {ziel}")
    bj = struktur_pfad(projekt, "briefing_json")
    b = lade_json(bj) if bj.exists() else {}
    fmt = (b.get("formate") or ["16:9"])[0]
    breite, hoehe = {"9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080)}.get(fmt, (1920, 1080))
    shots = []
    for i, s in enumerate(b.get("szenenliste", []), 1):
        quelle = "footage" if str(s.get("quelle", "ki")).lower().startswith("foot") else "ki"
        shots.append(leerer_shot(f"{i:02d}", dauer=float(s.get("dauer") or 4), bild=s.get("inhalt", ""),
                                 vo=s.get("vo", ""), quelle=quelle))
    if not shots:
        shots = [leerer_shot("01")]
    daten = {"projekt": b.get("projekt", projekt.name), "kunde": b.get("kunde"),
             "format": {"breite": breite, "hoehe": hoehe, "fps": 25, "seitenverhaeltnis": fmt},
             "stil_bibel": "", "negativ": "Text, Schrift, Wasserzeichen, Logos, verformte Hände, zusätzliche Finger",
             "elemente": [],
             "voiceover": {"text": "", "stimme": None, "datei": None, "status": "offen", "version": 0, "kosten": None},
             "musik": {"beschreibung": "", "datei": None, "pegel_db": -12, "ducking_db": -24},
             "shots": shots}
    speichere_json(ziel, daten)
    print(f"Shotlist angelegt: {ziel} ({len(shots)} Shots)")


def befehl_pruefen(pfad: Path) -> bool:
    d = lade_json(pfad)
    projekt = projekt_von(pfad)
    fehlerliste, warnungen = [], []
    if not d.get("stil_bibel"):
        warnungen.append("stil_bibel ist leer – ohne gemeinsame Stilbeschreibung wirken die Shots uneinheitlich")
    ids = {e.get("id") for e in d.get("elemente", [])}
    for e in d.get("elemente", []):
        if e.get("datei") and not (projekt / e["datei"]).exists():
            fehlerliste.append(f"Element {e.get('id')}: Datei fehlt ({e['datei']})")
        if not e.get("datei"):
            warnungen.append(f"Element {e.get('id')}: noch kein Referenzbild")
    nrs = set()
    gesamt = 0.0
    for s in d.get("shots", []):
        nr = s.get("nr")
        if nr in nrs:
            fehlerliste.append(f"Shot {nr}: Nummer doppelt")
        nrs.add(nr)
        gesamt += float(s.get("dauer", 0))
        for el in s.get("elemente", []):
            if el not in ids:
                fehlerliste.append(f"Shot {nr}: unbekanntes Element '{el}'")
        if s.get("quelle") == "footage":
            f = s.get("footage") or {}
            if not f.get("quelle"):
                fehlerliste.append(f"Shot {nr}: Footage-Shot ohne 'footage.quelle'")
            elif not (projekt / f["quelle"]).exists():
                fehlerliste.append(f"Shot {nr}: Footage fehlt ({f['quelle']})")
            continue
        if not s.get("bild"):
            fehlerliste.append(f"Shot {nr}: Bildbeschreibung fehlt")
        if float(s.get("dauer", 0)) > MAX_KI_DAUER:
            warnungen.append(f"Shot {nr}: {s['dauer']} s ist lang für KI-Video – ggf. in zwei Shots teilen")
        for art in ("keyframe", "video"):
            x = s.get(art, {})
            if x.get("status") in ("erzeugt", "freigegeben") and not (x.get("datei") and (projekt / x["datei"]).exists()):
                fehlerliste.append(f"Shot {nr}: {art} hat Status {x['status']}, aber keine Datei")
        if s.get("video", {}).get("status") in ("erzeugt", "freigegeben") and s.get("keyframe", {}).get("status") not in (
                "freigegeben", None) and s.get("keyframe", {}).get("datei"):
            warnungen.append(f"Shot {nr}: Video erzeugt, Keyframe aber nicht freigegeben")
        v = s.get("video", {})
        if v.get("datei") and (projekt / v["datei"]).exists():
            laenge = ffprobe(projekt / v["datei"])["dauer"]
            if laenge + 0.05 < float(s.get("dauer", 0)):
                warnungen.append(f"Shot {nr}: Clip {laenge:.1f} s kürzer als geplant ({s['dauer']} s)")
    vo = d.get("voiceover", {})
    if any(s.get("vo") for s in d.get("shots", [])) and not vo.get("datei"):
        warnungen.append("Shots haben VO-Text, aber es gibt noch keine VO-Datei")
    if vo.get("datei") and not (projekt / vo["datei"]).exists():
        fehlerliste.append(f"Voiceover-Datei fehlt: {vo['datei']}")
    for f in fehlerliste:
        print("FEHLER:  ", f)
    for w in warnungen:
        print("Warnung: ", w)
    status = {}
    for s in d.get("shots", []):
        if s.get("quelle") != "footage":
            k = f"Keyframe {s.get('keyframe', {}).get('status')}, Video {s.get('video', {}).get('status')}"
            status[k] = status.get(k, 0) + 1
    print(f"\n{'OK' if not fehlerliste else 'NICHT OK'} – {len(d.get('shots', []))} Shots, geplant {zeitcode(gesamt)}")
    for k, v in sorted(status.items()):
        print(f"  {v}× {k}")
    return not fehlerliste


def befehl_tabelle(pfad: Path) -> None:
    d = lade_json(pfad)
    z = [f"# Shotlist: {d.get('projekt')}", "", f"Format {d['format']['breite']}×{d['format']['hoehe']} · "
         f"Kunde: {d.get('kunde') or '–'}", "", "**Stil-Bibel:** " + (d.get("stil_bibel") or "–"), ""]
    if d.get("elemente"):
        z += ["**Elemente:** " + "; ".join(f"{e['id']} ({e.get('art', '')}): {e.get('beschreibung', '')}"
                                         for e in d["elemente"]), ""]
    z += ["| Nr | Dauer | Quelle | Bild | Kamera | VO | Keyframe | Video |", "|---|---|---|---|---|---|---|---|"]
    for s in d.get("shots", []):
        kf, v = s.get("keyframe", {}), s.get("video", {})
        z.append(f"| {s['nr']} | {s.get('dauer')} s | {s.get('quelle')} | {s.get('bild', '')[:80]} | {s.get('kamera', '')} | "
                 f"{(s.get('vo') or '')[:60]} | {kf.get('status')} v{kf.get('version')} | {v.get('status')} v{v.get('version')} |")
    ziel = pfad.with_suffix(".md")
    ziel.write_text("\n".join(z) + "\n", encoding="utf-8")
    print("\n".join(z))


def befehl_kontaktbogen(pfad: Path, art: str) -> None:
    import subprocess
    import tempfile
    from PIL import Image, ImageDraw, ImageFont
    d = lade_json(pfad)
    projekt = projekt_von(pfad)
    kacheln = []
    try:
        schrift = ImageFont.truetype("DejaVuSans-Bold.ttf", 20)
        klein = ImageFont.truetype("DejaVuSans.ttf", 15)
    except OSError:
        schrift = klein = ImageFont.load_default()
    breite = 360
    with tempfile.TemporaryDirectory() as tmp:
        for s in d.get("shots", []):
            x = s.get(art, {})
            datei = projekt / x["datei"] if x.get("datei") else None
            bild = None
            if datei and datei.exists():
                if art == "video":
                    out = Path(tmp) / f"{s['nr']}.png"
                    mitte = ffprobe(datei)["dauer"] / 2
                    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{mitte:.2f}", "-i",
                                    str(datei), "-frames:v", "1", str(out)])
                    if out.exists():
                        bild = Image.open(out)
                else:
                    bild = Image.open(datei)
            if bild is None:
                h = int(breite * d["format"]["hoehe"] / d["format"]["breite"])
                bild = Image.new("RGB", (breite, h), (60, 60, 60))
            bild = bild.convert("RGB")
            bild = bild.resize((breite, int(bild.height * breite / bild.width)))
            kachel = Image.new("RGB", (breite, bild.height + 64), "white")
            kachel.paste(bild, (0, 0))
            z = ImageDraw.Draw(kachel)
            status = x.get("status", "offen")
            farbe = {"freigegeben": (30, 140, 60), "erzeugt": (200, 140, 0), "verworfen": (180, 30, 30)}.get(status, (90, 90, 90))
            z.text((6, bild.height + 4), f"Shot {s['nr']} · {s.get('dauer')} s · v{x.get('version', 0)}", fill="black", font=schrift)
            z.text((6, bild.height + 30), f"{status} – {s.get('bild', '')[:40]}", fill=farbe, font=klein)
            kacheln.append(kachel)
    if not kacheln:
        fehler("Keine Shots.")
    spalten = 4 if d["format"]["breite"] >= d["format"]["hoehe"] else 5
    hoehe = max(k.height for k in kacheln)
    zeilen = (len(kacheln) + spalten - 1) // spalten
    bogen = Image.new("RGB", (spalten * breite, zeilen * hoehe), "white")
    for i, k in enumerate(kacheln):
        bogen.paste(k, ((i % spalten) * breite, (i // spalten) * hoehe))
    ziel = struktur_ordner(projekt, "ki") / f"freigabe_{art}.jpg"
    bogen.save(ziel, quality=85)
    print(f"Freigabe-Übersicht: {ziel}")


# ---------------------------------------------------------------- laden / setzen / kosten

def finde_ziel(d: dict, art: str, shot: str | None, eid: str | None) -> dict:
    if art in ("keyframe", "video"):
        s = next((s for s in d["shots"] if s["nr"] == shot), None)
        if not s:
            fehler(f"Shot {shot} nicht gefunden")
        return s.setdefault(art, {})
    if art == "vo":
        return d.setdefault("voiceover", {})
    if art == "musik":
        return d.setdefault("musik", {})
    if art == "element":
        e = next((e for e in d.get("elemente", []) if e["id"] == eid), None)
        if not e:
            e = {"id": eid, "art": "", "beschreibung": ""}
            d.setdefault("elemente", []).append(e)
        return e
    fehler(f"Unbekannte Art: {art}")
    return {}


def protokoll(projekt: Path, zeile: str) -> None:
    p = struktur_pfad(projekt, "prompts")
    p.parent.mkdir(parents=True, exist_ok=True)
    neu = not p.exists()
    with p.open("a", encoding="utf-8") as f:
        if neu:
            f.write("# Prompt-Protokoll\n\n")
        f.write(zeile + "\n")


def befehl_laden(pfad: Path, a) -> None:
    d = lade_json(pfad)
    projekt = projekt_von(pfad)
    ziel_obj = finde_ziel(d, a.art, a.shot, a.id)
    version = int(ziel_obj.get("version", 0)) + 1
    if a.url:
        endung = Path(a.url.split("?")[0]).suffix or {"keyframe": ".png", "video": ".mp4", "vo": ".mp3",
                                                        "musik": ".mp3", "element": ".png"}[a.art]
    else:
        endung = Path(a.datei).suffix
    name = {"keyframe": f"shot{a.shot}", "video": f"shot{a.shot}", "vo": "vo", "musik": "musik",
            "element": a.id}[a.art] + f"_v{version}{endung}"
    ordner = projekt / KI_ZIELE[a.art]
    ordner.mkdir(parents=True, exist_ok=True)
    ziel = ordner / name
    if a.url:
        anfrage = urllib.request.Request(a.url, headers={"User-Agent": "gwr-videoschnitt"})
        try:
            with urllib.request.urlopen(anfrage, timeout=300) as r, ziel.open("wb") as f:
                shutil.copyfileobj(r, f)
        except OSError as e:
            ziel.unlink(missing_ok=True)
            fehler(f"Download fehlgeschlagen ({e}). Netzwerkzugriff prüfen oder Datei manuell laden und mit --datei übergeben.")
    else:
        shutil.copy(a.datei, ziel)
    ziel_obj.update({"datei": ziel.relative_to(projekt).as_posix(), "version": version, "status": "erzeugt"})
    for feld in ("prompt", "modell", "seed", "job", "kosten"):
        wert = getattr(a, feld)
        if wert not in (None, ""):
            ziel_obj[feld] = float(wert) if feld == "kosten" else wert
    if a.art in ("vo", "musik", "element") and ziel_obj.get("status") == "erzeugt" and a.art == "element":
        ziel_obj["status"] = "erzeugt"
    speichere_json(pfad, d)
    was = f"Shot {a.shot} {a.art}" if a.art in ("keyframe", "video") else (a.id or a.art)
    protokoll(projekt, f"- {datetime.now():%Y-%m-%d %H:%M} · **{was} v{version}** · Modell: {a.modell or '–'} · "
                       f"Seed: {a.seed or '–'} · Job: {a.job or '–'} · Credits: {a.kosten or '–'} · "
                       f"Datei: `{ziel.relative_to(projekt)}`\n  Prompt: {a.prompt or ziel_obj.get('prompt') or '–'}")
    print(f"Gespeichert: {ziel.relative_to(projekt)} (v{version}, Status erzeugt)")


def wert_parsen(t: str):
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        return t


def befehl_setzen(pfad: Path, art: str, shot: str | None, eid: str | None, paare: list[str]) -> None:
    d = lade_json(pfad)
    alle = [s["nr"] for s in d["shots"]] if shot == "alle" else [shot]
    for nr in alle:
        obj = finde_ziel(d, art, nr, eid)
        for p in paare:
            if "=" not in p:
                fehler(f"Erwartet feld=wert, bekommen: {p}")
            k, v = p.split("=", 1)
            obj[k] = wert_parsen(v)
    speichere_json(pfad, d)
    print(f"Aktualisiert: {art} {', '.join(x for x in alle if x) or eid or ''}: {' '.join(paare)}")


def befehl_kosten(pfad: Path) -> None:
    d = lade_json(pfad)
    projekt = projekt_von(pfad)
    summe = {"keyframe": 0.0, "video": 0.0}
    for s in d.get("shots", []):
        for art in summe:
            summe[art] += float(s.get(art, {}).get("kosten") or 0)
    vo = float(d.get("voiceover", {}).get("kosten") or 0)
    musik = float(d.get("musik", {}).get("kosten") or 0)
    elemente = sum(float(e.get("kosten") or 0) for e in d.get("elemente", []))
    gesamt = sum(summe.values()) + vo + musik + elemente
    print(f"Keyframes {summe['keyframe']:g} · Videos {summe['video']:g} · VO {vo:g} · Musik {musik:g} · "
          f"Elemente {elemente:g}  →  gesamt {gesamt:g} Credits (letzte Version je Shot)")
    bj = struktur_pfad(projekt, "briefing_json")
    b = lade_json(bj) if bj.exists() else {}
    budget = (b.get("ki") or {}).get("budget_credits")
    if budget:
        print(f"Budget {budget} Credits – {'im Rahmen' if gesamt <= float(budget) else 'ÜBERSCHRITTEN'}")
    print("Hinweis: Tatsächlicher Verbrauch inkl. verworfener Versionen steht im Prompt-Protokoll.")


# ---------------------------------------------------------------- zu-schnittplan

def norm(w: str) -> str:
    return re.sub(r"[^\wäöüß]", "", w.lower())


def vo_abschnitte(d: dict, projekt: Path) -> dict[str, tuple[float, float]]:
    """Ordnet jedem Shot mit VO-Text den Zeitbereich in der VO-Datei zu (über die Wortzeiten)."""
    vo = d.get("voiceover", {})
    if not vo.get("datei"):
        return {}
    cid = clip_id((projekt / vo["datei"]).resolve(), projekt)
    tsv = struktur_pfad(projekt, "analyse") / cid / "woerter.tsv"
    if not tsv.exists():
        print(f"Hinweis: VO noch nicht analysiert – erst: analyse.py \"{projekt}\" --nur {vo['datei']}")
        return {}
    woerter = []
    for zeile in tsv.read_text(encoding="utf-8").splitlines()[1:]:
        t = zeile.split("\t")
        if len(t) == 3 and norm(t[2]):
            woerter.append((float(t[0]), float(t[1]), norm(t[2])))
    vo_dauer = ffprobe(projekt / vo["datei"])["dauer"]
    zeiger, starts = 0, []
    for s in d["shots"]:
        tokens = [norm(x) for x in (s.get("vo") or "").split() if norm(x)]
        if not tokens:
            continue
        # erstes Wort des Shots ab aktueller Position suchen (tolerant gegenüber kleinen Abweichungen)
        such = woerter[zeiger: zeiger + len(tokens) + 8]
        versatz = next((i for i, w in enumerate(such) if w[2] == tokens[0]), 0)
        start_idx = zeiger + versatz
        if start_idx >= len(woerter):
            break
        starts.append((s["nr"], start_idx))
        zeiger = start_idx + len(tokens)
    bereiche = {}
    for i, (nr, idx) in enumerate(starts):
        anfang = 0.0 if i == 0 else woerter[idx][0] - 0.12
        ende = woerter[starts[i + 1][1]][0] - 0.12 if i + 1 < len(starts) else min(vo_dauer, woerter[-1][1] + 0.6)
        bereiche[nr] = (round(max(anfang, 0), 3), round(ende, 3))
    return bereiche


def befehl_zu_schnittplan(pfad: Path, ziel: Path | None) -> None:
    d = lade_json(pfad)
    projekt = projekt_von(pfad)
    vo_bereiche = vo_abschnitte(d, projekt)
    haupt, ton, marker, ueber, hinweise = [], [], [], [], []
    t = 0.0
    animatic = 0
    for s in d["shots"]:
        nr = s["nr"]
        vb = vo_bereiche.get(nr)
        dauer = round(vb[1] - vb[0], 3) if vb else float(s.get("dauer", 4))
        dauer = max(dauer, 0.8)
        sid = f"s{nr}"
        if s.get("quelle") == "footage":
            f = s.get("footage", {})
            a = float(f.get("in", 0))
            eintrag = {"id": sid, "quelle": f.get("quelle"), "in": a, "out": round(a + dauer, 3),
                       "ton": bool(f.get("ton", False)), "grund": f"Shot {nr} (Footage): {s.get('bild', '')}"}
            if f.get("quelle") and (projekt / f["quelle"]).exists():
                laenge = ffprobe(projekt / f["quelle"])["dauer"]
                if a + dauer > laenge:
                    eintrag["out"] = laenge
                    hinweise.append(f"Shot {nr}: Footage reicht nur {laenge - a:.1f} s statt {dauer:.1f} s")
            haupt.append(eintrag)
            rest = dauer - (eintrag["out"] - a)
        else:
            v, kf = s.get("video", {}), s.get("keyframe", {})
            vdatei = projekt / v["datei"] if v.get("datei") and v.get("status") != "verworfen" else None
            if vdatei and vdatei.exists():
                laenge = ffprobe(vdatei)["dauer"]
                nutz = min(laenge, dauer)
                haupt.append({"id": sid, "quelle": v["datei"], "in": 0, "out": round(nutz, 3), "ton": False,
                              "grund": f"Shot {nr} (KI v{v.get('version')}): {s.get('bild', '')}"})
                rest = dauer - nutz
                if rest > 0.05:
                    hinweise.append(f"Shot {nr}: Clip {laenge:.1f} s, gebraucht {dauer:.1f} s – länger generieren oder Text kürzen")
            elif kf.get("datei") and (projekt / kf["datei"]).exists():
                haupt.append({"id": sid, "quelle": kf["datei"], "dauer": dauer,
                              "grund": f"Shot {nr} ANIMATIC (Keyframe v{kf.get('version')}): {s.get('bild', '')}"})
                animatic += 1
                rest = 0
            else:
                haupt.append({"id": sid, "platzhalter": f"Shot {nr}: {s.get('bild', '')[:70]}", "dauer": dauer})
                rest = 0
        if rest > 0.05:
            haupt.append({"id": f"s{nr}x", "platzhalter": f"Shot {nr} zu kurz – Verlängerung fehlt", "dauer": round(rest, 3)})
        if vb:
            ton.append({"id": f"vo{nr}", "quelle": d["voiceover"]["datei"], "in": vb[0], "out": vb[1], "an": sid,
                        "versatz": 0, "spur": 3, "sprache": True, "pegel_db": 0, "grund": f"VO Shot {nr}"})
        if s.get("text"):
            marker.append({"zeit": round(t + 0.3, 3), "text": f"Grafik/Text Shot {nr}: {s['text']}"})
        t += dauer
    m = d.get("musik", {})
    if m.get("datei"):
        ton.append({"id": "m01", "quelle": m["datei"], "in": float(m.get("in", 0)), "start": 0, "spur": 5,
                    "pegel_db": float(m.get("pegel_db", -12)),
                    "ducking": {"unter_sprache_db": float(m.get("ducking_db", -24)), "rampe": 0.4},
                    "einblenden": 0.5, "ausblenden": 2.0})
    ordner = struktur_ordner(projekt, "schnittplan")
    if not ziel:
        vorhanden = sorted(ordner.glob("v[0-9][0-9][0-9].json"))
        nr = int(vorhanden[-1].stem[1:]) + 1 if vorhanden else 1
        ziel = ordner / f"v{nr:03d}.json"
    version = int(re.sub(r"\D", "", ziel.stem) or 1)
    plan = {"projekt": d.get("projekt"), "version": version, "kunde": d.get("kunde"),
            "sequenz": {k: d["format"][k] for k in ("breite", "hoehe", "fps")},
            "notizen": f"Aus Shotlist erzeugt{' – ANIMATIC (' + str(animatic) + ' Shots als Standbild)' if animatic else ''}.",
            "hauptspur": haupt, "ueberlagerungen": ueber, "ton": ton, "marker": marker}
    speichere_json(ziel, plan)
    print(f"Schnittplan: {ziel}  ({len(haupt)} Segmente, Länge {zeitcode(t)}"
          f"{', VO-Timing aus Wortzeiten' if vo_bereiche else ''}{', Animatic' if animatic else ''})")
    for h in hinweise:
        print("Hinweis:", h)


def main() -> None:
    p = argparse.ArgumentParser(description="KI-Shotlist")
    sub = p.add_subparsers(dest="befehl", required=True)
    x = sub.add_parser("anlegen")
    x.add_argument("projekt", type=Path)
    for n in ("pruefen", "tabelle", "kosten"):
        sub.add_parser(n).add_argument("shotlist", type=Path)
    k = sub.add_parser("kontaktbogen")
    k.add_argument("shotlist", type=Path)
    k.add_argument("--art", choices=["keyframe", "video"], default="keyframe")
    lad = sub.add_parser("laden")
    lad.add_argument("shotlist", type=Path)
    lad.add_argument("--art", choices=list(KI_ZIELE), required=True)
    lad.add_argument("--shot")
    lad.add_argument("--id")
    quelle = lad.add_mutually_exclusive_group(required=True)
    quelle.add_argument("--url")
    quelle.add_argument("--datei", type=Path)
    for f in ("prompt", "modell", "seed", "job", "kosten"):
        lad.add_argument(f"--{f}")
    st = sub.add_parser("setzen")
    st.add_argument("shotlist", type=Path)
    st.add_argument("--art", choices=list(KI_ZIELE), required=True)
    st.add_argument("--shot", help="Shot-Nummer oder 'alle'")
    st.add_argument("--id")
    st.add_argument("paare", nargs="+")
    z = sub.add_parser("zu-schnittplan")
    z.add_argument("shotlist", type=Path)
    z.add_argument("-o", "--ausgabe", type=Path)
    a = p.parse_args()

    if a.befehl == "anlegen":
        befehl_anlegen(a.projekt.resolve())
        return
    pfad = a.shotlist.resolve()
    if not pfad.exists():
        fehler(f"Shotlist nicht gefunden: {pfad}")
    if a.befehl == "pruefen":
        sys.exit(0 if befehl_pruefen(pfad) else 1)
    if a.befehl == "tabelle":
        befehl_tabelle(pfad)
    elif a.befehl == "kontaktbogen":
        befehl_kontaktbogen(pfad, a.art)
    elif a.befehl == "laden":
        if a.art in ("keyframe", "video") and not a.shot:
            fehler("--shot angeben")
        if a.art == "element" and not a.id:
            fehler("--id angeben")
        befehl_laden(pfad, a)
    elif a.befehl == "setzen":
        befehl_setzen(pfad, a.art, a.shot, a.id, a.paare)
    elif a.befehl == "kosten":
        befehl_kosten(pfad)
    else:
        befehl_zu_schnittplan(pfad, a.ausgabe)


if __name__ == "__main__":
    main()
