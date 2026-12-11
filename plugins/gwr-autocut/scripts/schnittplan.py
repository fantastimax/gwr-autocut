#!/usr/bin/env python3
"""Arbeitet mit Schnittplänen (schnittplan/vNNN.json).

Befehle:
  pruefen   <plan.json>                 Plan prüfen (Dateien, In/Out, Schnitte mitten im Wort …)
  tabelle   <plan.json> [-o datei.md]   lesbare Timeline mit Timecodes und gesprochenem Text
  xml       <plan.json> [-o datei.xml]  Premiere-Sequenz (FCP7-XML) für Datei > Importieren
  vorschau  <plan.json> [-o datei.mp4] [--hoehe 540] [--ohne-timecode]
                                        schnelle MP4-Vorschau mit eingebranntem Timecode

Projektordner = der Ordner mit '00 Material' oberhalb des Plans (oder --projekt angeben).
Pläne liegen in '00 Material/00 Claude-Files/schnittplan/'.
Format des Plans: siehe references/schnittplan-format.md im Plugin.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ordner import pfad as struktur_pfad, projekt_von, vorschau_datei  # noqa: E402
from _kunden import lade_profil, look_im_profil  # noqa: E402
from _gemeinsam import (BILD_ENDUNGEN, brauche, clip_id, fehler, ffprobe, lade_json,  # noqa: E402
                        zeitcode)

TOLERANZ = 0.05  # Sekunden


# ================================================================ Plan laden & auflösen

class Plan:
    def __init__(self, pfad: Path, projekt: Path | None):
        self.pfad = pfad.resolve()
        self.daten = lade_json(self.pfad)
        if projekt:
            self.projekt = projekt.resolve()
        elif projekt_von(self.pfad):
            self.projekt = projekt_von(self.pfad)
        elif self.pfad.parent.name == "schnittplan":       # alte Struktur (vor 0.8)
            self.projekt = self.pfad.parent.parent
        else:
            self.projekt = self.pfad.parent
        seq = self.daten.get("sequenz", {})
        self.breite = int(seq.get("breite", 1920))
        self.hoehe = int(seq.get("hoehe", 1080))
        self.fps = float(seq.get("fps", 25))
        self._meta: dict[str, dict] = {}
        self.profil = lade_profil(self.daten.get("kunde"))
        self.fehler: list[str] = []
        self.warnungen: list[str] = []
        self.haupt = self._haupt_aufloesen()
        self.gesamt = self.haupt[-1]["tl_ende"] if self.haupt else 0.0
        self.ueber = self._ueber_aufloesen()
        self.ton = self._ton_aufloesen()
        self._ae_pruefen()

    # -- After-Effects-Szenen (Dynamic Link)
    def _ae_pruefen(self) -> None:
        """Prüft 'ae'-Einträge: Effekt-Szenen, die in After Effects gebaut werden."""
        komps: dict[str, str] = {}
        for e in self.haupt + self.ueber:
            ae = e.get("ae")
            if ae is None:
                continue
            if not isinstance(ae, dict) or not str(ae.get("komp", "")).strip():
                self.fehler.append(f"{e['id']}: 'ae' braucht ein Objekt mit 'komp' (Name der AE-Komposition)")
                continue
            name = str(ae["komp"])
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
                self.warnungen.append(f"{e['id']}: AE-Komp '{name}' enthält Leer-/Sonderzeichen (Regel: FX_/GFX_<id>_<kurz>)")
            if name in komps:
                self.warnungen.append(f"{e['id']}: AE-Komp '{name}' wird auch von {komps[name]} benutzt")
            komps[name] = e["id"]
            if ae.get("status", "offen") not in ("offen", "in_arbeit", "fertig"):
                self.warnungen.append(f"{e['id']}: AE-Status '{ae.get('status')}' unbekannt (offen|in_arbeit|fertig)")

    def ae_offen(self) -> list[dict]:
        return [e for e in self.haupt + self.ueber if isinstance(e.get("ae"), dict) and e["ae"].get("status") != "fertig"]

    # -- Hilfen
    def datei(self, quelle: str) -> Path:
        p = Path(quelle)
        return p if p.is_absolute() else (self.projekt / p)

    def meta(self, quelle: str) -> dict | None:
        if quelle not in self._meta:
            d = self.datei(quelle)
            if not d.exists():
                self._meta[quelle] = None
            else:
                try:
                    self._meta[quelle] = ffprobe(d)
                except Exception as e:  # defekte Datei
                    self.fehler.append(f"{quelle}: nicht lesbar ({e})")
                    self._meta[quelle] = None
        return self._meta[quelle]

    def ist_bild(self, quelle: str | None) -> bool:
        return bool(quelle) and Path(quelle).suffix.lower() in BILD_ENDUNGEN

    def _laenge(self, e: dict, wo: str) -> float:
        """Prüft einen Eintrag und gibt seine Länge in Sekunden zurück."""
        eid = e.get("id", "?")
        q = e.get("quelle")
        if not q:
            if not e.get("platzhalter"):
                self.fehler.append(f"{wo} {eid}: weder 'quelle' noch 'platzhalter' angegeben")
            d = float(e.get("dauer", 0))
            if d <= 0:
                self.fehler.append(f"{wo} {eid}: Platzhalter braucht 'dauer' > 0")
            return max(d, 0)
        if self.ist_bild(q):
            if not self.datei(q).exists():
                self.fehler.append(f"{wo} {eid}: Datei fehlt: {q}")
            d = float(e.get("dauer", 0))
            if d <= 0:
                self.fehler.append(f"{wo} {eid}: Standbild braucht 'dauer' > 0")
            return max(d, 0)
        m = self.meta(q)
        if m is None:
            self.fehler.append(f"{wo} {eid}: Datei fehlt oder ist defekt: {q}")
            return max(float(e.get("out", 0)) - float(e.get("in", 0)), 0)
        a, b = float(e.get("in", 0)), float(e.get("out", m["dauer"]))
        if b <= a:
            self.fehler.append(f"{wo} {eid}: 'out' ({b}) muss größer als 'in' ({a}) sein")
        if a < 0:
            self.fehler.append(f"{wo} {eid}: 'in' ist negativ")
        if b > m["dauer"] + TOLERANZ:
            self.fehler.append(f"{wo} {eid}: 'out' {b:.2f}s liegt hinter dem Clipende ({m['dauer']:.2f}s)")
        return max(b - a, 0)

    # -- Spuren
    def _haupt_aufloesen(self) -> list[dict]:
        t, aus, ids = 0.0, [], set()
        for i, e in enumerate(self.daten.get("hauptspur", [])):
            e = dict(e)
            e.setdefault("id", f"s{i + 1:02d}")
            if e["id"] in ids:
                self.fehler.append(f"doppelte id: {e['id']}")
            ids.add(e["id"])
            d = self._laenge(e, "hauptspur")
            e["tl_start"], e["tl_ende"], e["laenge"] = t, t + d, d
            if e.get("quelle") and not self.ist_bild(e["quelle"]):
                e.setdefault("in", 0.0)
                e.setdefault("out", e["in"] + d)
            t += d
            aus.append(e)
        if not aus:
            self.fehler.append("hauptspur ist leer")
        return aus

    def _start(self, e: dict, wo: str) -> float:
        if "an" in e:
            ziel = next((h for h in self.haupt if h["id"] == e["an"]), None)
            if not ziel:
                self.fehler.append(f"{wo} {e.get('id', '?')}: 'an' verweist auf unbekannte id {e['an']}")
                return 0.0
            return ziel["tl_start"] + float(e.get("versatz", 0))
        return float(e.get("start", 0))

    def _ueber_aufloesen(self) -> list[dict]:
        aus = []
        for i, e in enumerate(self.daten.get("ueberlagerungen", [])):
            e = dict(e)
            e.setdefault("id", f"b{i + 1:02d}")
            d = self._laenge(e, "ueberlagerungen")
            s = self._start(e, "ueberlagerungen")
            e["tl_start"], e["tl_ende"], e["laenge"] = s, s + d, d
            e.setdefault("spur", 2)
            e.setdefault("ton", False)
            if e.get("quelle") and not self.ist_bild(e["quelle"]):
                e.setdefault("in", 0.0)
                e.setdefault("out", e["in"] + d)
            if s + d > self.gesamt + TOLERANZ:
                self.warnungen.append(f"Überlagerung {e['id']} ragt über das Ende ({zeitcode(s + d)} > "
                                      f"{zeitcode(self.gesamt)})")
            aus.append(e)
        return aus

    def _ton_aufloesen(self) -> list[dict]:
        aus = []
        for i, e in enumerate(self.daten.get("ton", [])):
            e = dict(e)
            e.setdefault("id", f"t{i + 1:02d}")
            d = self._laenge(e, "ton")
            s = self._start(e, "ton")
            e["tl_start"], e["tl_ende"], e["laenge"] = s, min(s + d, self.gesamt), min(d, self.gesamt - s)
            e.setdefault("in", 0.0)
            e["out"] = e["in"] + e["laenge"]
            e.setdefault("spur", 3)
            aus.append(e)
        return aus

    # -- Transkript-Bezug
    def woerter(self, quelle: str) -> list[tuple[float, float, str]]:
        cid = clip_id(self.datei(quelle).resolve(), self.projekt)
        tsv = struktur_pfad(self.projekt, "analyse") / cid / "woerter.tsv"
        if not tsv.exists():
            return []
        aus = []
        for zeile in tsv.read_text(encoding="utf-8").splitlines()[1:]:
            teile = zeile.split("\t")
            if len(teile) == 3:
                aus.append((float(teile[0]), float(teile[1]), teile[2]))
        return aus

    def text(self, e: dict) -> str:
        if not e.get("quelle") or self.ist_bild(e["quelle"]):
            return ""
        return " ".join(w for s, en, w in self.woerter(e["quelle"])
                        if s >= e["in"] - 0.05 and en <= e["out"] + 0.05)

    def sprachbereiche(self, luecke: float = 0.8) -> list[tuple[float, float]]:
        """Zeitbereiche auf der Timeline, in denen gesprochen wird (aus Wortzeiten, sonst ganze Segmente)."""
        bereiche = []
        for e in self.haupt + [u for u in self.ueber if u.get("ton")] + [t for t in self.ton if t.get("sprache")]:
            q = e.get("quelle")
            if not q or self.ist_bild(q) or e.get("ton", True) is False:
                continue
            woerter = self.woerter(q)
            if woerter:
                for s_, en, _ in woerter:
                    if s_ >= e["in"] - 0.02 and en <= e["out"] + 0.05:
                        bereiche.append((e["tl_start"] + s_ - e["in"], min(e["tl_start"] + en - e["in"], e["tl_ende"])))
            elif (self.meta(q) or {}).get("hat_ton") and e in self.haupt:
                bereiche.append((e["tl_start"], e["tl_ende"]))
        bereiche.sort()
        zusammen: list[list[float]] = []
        for a, b in bereiche:
            if zusammen and a - zusammen[-1][1] <= luecke:
                zusammen[-1][1] = max(zusammen[-1][1], b)
            else:
                zusammen.append([a, b])
        return [(round(a, 3), round(b, 3)) for a, b in zusammen]

    def ducking(self, e: dict) -> dict | None:
        d = e.get("ducking")
        if not d:
            return None
        d = d if isinstance(d, dict) else {}
        hoch = float(d.get("ohne_sprache_db", e.get("pegel_db", -12)))
        return {"hoch": hoch, "tief": float(d.get("unter_sprache_db", min(hoch - 10, -20))),
                "rampe": float(d.get("rampe", 0.4))}

    def look_datei(self, e: dict) -> Path | None:
        look = e.get("look", self.daten.get("sequenz", {}).get("look"))
        if look == "aus":
            return None
        if not look:
            return look_im_profil(self.profil, None)  # Standard-Look des Kunden, falls vorhanden
        im_profil = look_im_profil(self.profil, look)
        if im_profil:
            return im_profil
        kandidaten = [self.datei(look), struktur_pfad(self.projekt, "looks") / f"{look}.cube", Path(__file__).resolve().parent.parent / "looks" / look,
                      Path(__file__).resolve().parent.parent / "looks" / f"{look}.cube"]
        for k in kandidaten:
            if k.exists():
                return k
        self.warnungen.append(f"Look nicht gefunden: {look}")
        return None

    def farbfilter(self, e: dict) -> str:
        teile = []
        lut = self.look_datei(e)
        if lut:
            pfad = lut.resolve().as_posix().replace("\\", "/").replace(":", "\\:")
            teile.append(f"lut3d=file={pfad}")
        f = e.get("farbe")
        if f:
            teile.append(f"eq=brightness={float(f.get('helligkeit', 0))}:contrast={float(f.get('kontrast', 1))}:"
                         f"saturation={float(f.get('saettigung', 1))}:gamma={float(f.get('gamma', 1))}")
        return ",".join(teile) + ("," if teile else "")

    # -- Bildausschnitt / Platzierung (Premiere-Bewegung und Vorschau rechnen damit gleich)
    def platzierung(self, e: dict) -> dict | None:
        """Wo und wie groß eine Quelle im Sequenzbild sitzt.

        Felder am Eintrag (alle relativ 0–1, optional):
          feld       {"x","y","breite","hoehe"}  Bildbereich, den die Quelle füllt (Standard: ganzes Bild);
                                                 was über das Feld hinausragt, wird abgeschnitten (Splitscreen)
          ausschnitt {"x","y","zoom"}            Bildmitte in der Quelle; zoom 1 = Feld gerade gefüllt
          rahmen     {"x","y","breite"}          ältere Form für Logos: linke obere Ecke + Breite, ganze Quelle
        Ohne feld/ausschnitt/rahmen wird die Quelle eingepasst (wie in der Vorschau).
        Rückgabe in Sequenz-Pixeln (Anzeige-Ausrichtung, also nach Drehung) oder None ohne Bild-Metadaten.
        """
        q = e.get("quelle")
        m = self.meta(q) if q else None
        if not m or not m.get("breite") or not m.get("hoehe"):
            return None
        W, H, B, Hq = self.breite, self.hoehe, float(m["breite"]), float(m["hoehe"])
        rahmen, feld, aus = e.get("rahmen"), e.get("feld"), e.get("ausschnitt")
        if rahmen and not (feld or aus):
            k = float(rahmen.get("breite", 0.25)) * W / B
            fx, fy = float(rahmen.get("x", 0)) * W, float(rahmen.get("y", 0)) * H
            fw, fh = B * k, Hq * k
            cx, cy = B / 2, Hq / 2
        else:
            feld = feld or {}
            fx, fy = float(feld.get("x", 0)) * W, float(feld.get("y", 0)) * H
            fw, fh = float(feld.get("breite", 1)) * W, float(feld.get("hoehe", 1)) * H
            if aus:
                k = max(fw / B, fh / Hq) * max(float(aus.get("zoom", 1)), 1e-3)
                sw, sh = fw / k, fh / k   # sichtbarer Quellbereich
                cx = float(aus.get("x", 0.5)) * B
                cy = float(aus.get("y", 0.5)) * Hq
                cx = min(max(cx, sw / 2), B - sw / 2) if sw < B else B / 2
                cy = min(max(cy, sh / 2), Hq - sh / 2) if sh < Hq else Hq / 2
            else:
                k = min(fw / B, fh / Hq)
                cx, cy = B / 2, Hq / 2
        px, py = fx + fw / 2 + (B / 2 - cx) * k, fy + fh / 2 + (Hq / 2 - cy) * k
        links, oben = px - B * k / 2, py - Hq * k / 2
        rechts, unten = links + B * k, oben + Hq * k
        cl, co = max(0.0, fx - links), max(0.0, fy - oben)
        cr, cu = max(0.0, rechts - (fx + fw)), max(0.0, unten - (fy + fh))
        return {
            "k": k, "px": px, "py": py,
            # Zuschnitt in % der angezeigten Quelle (oben/rechts/unten/links)
            "zuschnitt": (co / (Hq * k) * 100, cr / (B * k) * 100, cu / (Hq * k) * 100, cl / (B * k) * 100),
            # Vorschau: sichtbarer Quellbereich (Anzeige-Pixel) und Ziel im Bild
            "quelle_fenster": (cl / k, co / k, (B * k - cl - cr) / k, (Hq * k - co - cu) / k),
            "ziel": (links + cl, oben + co, B * k - cl - cr, Hq * k - co - cu),
            "voll": not (feld or aus or rahmen),
        }

    def wortschnitte_pruefen(self) -> None:
        for e in self.haupt + [u for u in self.ueber if u.get("ton")] + [t for t in self.ton if t.get("sprache")]:
            if not e.get("quelle") or self.ist_bild(e["quelle"]) or e.get("ton") is False:
                continue
            for name, t in (("in", e["in"]), ("out", e["out"])):
                for s, en, w in self.woerter(e["quelle"]):
                    if s + 0.04 < t < en - 0.04:
                        self.warnungen.append(f"{e['id']}: '{name}' {t:.2f}s schneidet mitten im Wort "
                                              f"„{w}“ ({s:.2f}–{en:.2f}s)")
                        break


# ================================================================ pruefen / tabelle

def befehl_pruefen(plan: Plan) -> bool:
    plan.wortschnitte_pruefen()
    for f in plan.fehler:
        print("FEHLER:  ", f)
    for w in plan.warnungen:
        print("Warnung: ", w)
    offen = plan.ae_offen()
    if offen:
        print(f"\nAfter-Effects-Szenen offen ({len(offen)}) – in AE bauen, per Dynamic Link holen (Skill effekt-szenen):")
        for e in offen:
            print(f"  {zeitcode(e['tl_start'])} {e['id']}: {e['ae']['komp']} [{e['ae'].get('status', 'offen')}]"
                  + (f" – {e['ae']['aufgabe']}" if e['ae'].get('aufgabe') else ""))
    status = "OK" if not plan.fehler else "NICHT OK"
    print(f"\n{status} – {len(plan.haupt)} Segmente, {len(plan.ueber)} Überlagerungen, "
          f"{len(plan.ton)} Tonspuren, Länge {zeitcode(plan.gesamt)}")
    return not plan.fehler


def befehl_tabelle(plan: Plan, ziel: Path | None) -> None:
    d = plan.daten
    z = [f"# {d.get('projekt', 'Schnittplan')} – Version {d.get('version', '?')}", "",
         f"Länge: **{zeitcode(plan.gesamt)}** · Format {plan.breite}×{plan.hoehe} @ {plan.fps:g} fps", ""]
    if d.get("notizen"):
        z += [d["notizen"], ""]
    z += ["## Hauptspur", "", "| # | Timeline | Länge | Quelle | In–Out | Inhalt / Grund |", "|---|---|---|---|---|---|"]
    for e in plan.haupt:
        quelle = e.get("quelle") or f"PLATZHALTER: {e.get('platzhalter', '')}"
        inout = f"{zeitcode(e['in'])}–{zeitcode(e['out'])}" if "in" in e else "–"
        inhalt = plan.text(e)
        inhalt = (f"„{inhalt[:120]}{'…' if len(inhalt) > 120 else ''}“ " if inhalt else "") + e.get("grund", "")
        z.append(f"| {e['id']} | {zeitcode(e['tl_start'])}–{zeitcode(e['tl_ende'])} | {e['laenge']:.1f}s | "
                 f"{quelle} | {inout} | {inhalt.replace('|', '/')} |")
    if plan.ueber:
        z += ["", "## Überlagerungen (B-Roll, Grafik)", "", "| # | Spur | Timeline | Quelle | Grund |",
              "|---|---|---|---|---|"]
        for e in plan.ueber:
            z.append(f"| {e['id']} | V{e['spur']} | {zeitcode(e['tl_start'])}–{zeitcode(e['tl_ende'])} | "
                     f"{e.get('quelle') or 'PLATZHALTER: ' + e.get('platzhalter', '')} | {e.get('grund', '')} |")
    if plan.ton:
        z += ["", "## Musik & Sounds", "", "| # | Spur | Timeline | Quelle | Pegel |", "|---|---|---|---|---|"]
        for e in plan.ton:
            z.append(f"| {e['id']} | A{4 + (max(int(e['spur']), 3) - 3) * 2} | {zeitcode(e['tl_start'])}–{zeitcode(e['tl_ende'])} | "
                     f"{e['quelle']} | {e.get('pegel_db', 0)} dB |")
    if d.get("marker"):
        z += ["", "## Marker", ""] + [f"- {zeitcode(m['zeit'])} {m['text']}" for m in d["marker"]]
    text = "\n".join(z) + "\n"
    if ziel:
        ziel.write_text(text, encoding="utf-8")
        print(f"Tabelle geschrieben: {ziel}")
    else:
        print(text)


# ================================================================ XML (FCP7 / Premiere)

def rate_xml(fps: float) -> str:
    ntsc = abs(fps - round(fps)) > 0.01
    basis = round(fps * 1001 / 1000) if ntsc else round(fps)
    return f"<rate><timebase>{basis}</timebase><ntsc>{'TRUE' if ntsc else 'FALSE'}</ntsc></rate>"


def pathurl(p: Path) -> str:
    from urllib.parse import quote
    s = p.resolve().as_posix()
    if not s.startswith("/"):  # Windows: C:/...
        s = "/" + s
    return "file://localhost" + quote(s, safe="/:")


class XmlBauer:
    def __init__(self, plan: Plan):
        self.plan = plan
        self.fps = plan.fps
        self.rate = rate_xml(plan.fps)
        self.dateien: dict[str, str] = {}
        self.n = 0

    def f(self, sek: float) -> int:
        return int(round(sek * self.fps))

    def datei_xml(self, quelle: str) -> str:
        if quelle in self.dateien:
            return f'<file id="{self.dateien[quelle]}"/>'
        fid = f"file-{len(self.dateien) + 1}"
        self.dateien[quelle] = fid
        p = self.plan.datei(quelle)
        m = self.plan.meta(quelle) or {}
        dauer = self.f(m.get("dauer", 3600)) if not self.plan.ist_bild(quelle) else self.f(3600)
        medien = ""
        if m.get("hat_video", True):
            # gespeicherte (ungedrehte) Masse: Premiere rechnet 'center' der Bewegung damit um
            medien += (f"<video><samplecharacteristics>{self.rate}"
                       f"<width>{m.get('roh_breite') or m.get('breite', self.plan.breite)}</width>"
                       f"<height>{m.get('roh_hoehe') or m.get('hoehe', self.plan.hoehe)}</height>"
                       f"</samplecharacteristics></video>")
        if m.get("hat_ton"):
            medien += (f"<audio><samplecharacteristics><depth>16</depth><samplerate>{m.get('ton_rate', 48000)}"
                       f"</samplerate></samplecharacteristics><channelcount>{m.get('ton_kanaele', 2)}"
                       f"</channelcount></audio>")
        return (f'<file id="{fid}"><name>{escape(p.name)}</name><pathurl>{escape(pathurl(p))}</pathurl>'
                f"{self.rate}<duration>{dauer}</duration><media>{medien}</media></file>")

    def bewegung_xml(self, e: dict) -> str:
        """Basic-Motion-Filter (Premiere: Bewegung) für Drehung, Skalierung, Position und Zuschnitt.

        Premiere übernimmt beim FCP-XML-Import die Drehungs-Metadaten (Handy-Hochkant) nicht –
        deshalb wird die Drehung hier ausdrücklich gesetzt. Kodierung wie Premiere selbst exportiert:
        center = (Position − Bildmitte) / ungedrehte Quellbreite bzw. -höhe; Zuschnitt in % der
        ungedrehten Quelle (Premiere schneidet vor dem Drehen zu).
        """
        p = self.plan
        pl = p.platzierung(e)
        if pl is None:
            return ""
        m = p.meta(e["quelle"]) or {}
        rot = (-int(m.get("rotation", 0))) % 360          # Metadaten -90 -> in Premiere 90° drehen
        rb, rh = float(m.get("roh_breite") or m["breite"]), float(m.get("roh_hoehe") or m["hoehe"])
        o, r, u, l = pl["zuschnitt"]
        # Anzeige-Kanten -> Kanten der ungedrehten Quelle (Drehung im Uhrzeigersinn)
        quelle = {0: (l, o, r, u), 90: (o, r, u, l), 180: (r, u, l, o), 270: (u, l, o, r)}.get(rot, (l, o, r, u))
        cx, cy = (pl["px"] - p.breite / 2) / rb, (pl["py"] - p.hoehe / 2) / rh
        skal = pl["k"] * 100
        if (rot == 0 and abs(skal - 100) < 0.01 and abs(cx) < 1e-5 and abs(cy) < 1e-5
                and max(quelle) < 0.01):
            return ""   # Premiere-Standard passt schon
        par = lambda pid, name, wert: (f"<parameter><parameterid>{pid}</parameterid><name>{name}</name>"
                                       f"<value>{wert}</value></parameter>")
        return ("<filter><effect><name>Basic Motion</name><effectid>basic</effectid>"
                "<effectcategory>motion</effectcategory><effecttype>motion</effecttype><mediatype>video</mediatype>"
                + par("scale", "Scale", f"{skal:.4f}") + par("rotation", "Rotation", rot)
                + par("center", "Center", f"<horiz>{cx:.6f}</horiz><vert>{cy:.6f}</vert>")
                + par("centerOffset", "Anchor Point", "<horiz>0</horiz><vert>0</vert>")
                + par("leftcrop", "Left", f"{quelle[0]:.4f}") + par("topcrop", "Top", f"{quelle[1]:.4f}")
                + par("rightcrop", "Right", f"{quelle[2]:.4f}") + par("bottomcrop", "Bottom", f"{quelle[3]:.4f}")
                + "</effect></filter>")

    def clipitem(self, e: dict, art: str, kanal: int = 1, pegel_db: float = 0.0, duck: dict | None = None) -> str:
        self.n += 1
        q = e["quelle"]
        start, ende = self.f(e["tl_start"]), self.f(e["tl_start"]) + self.f(e["laenge"])
        if self.plan.ist_bild(q):
            a, b = 0, self.f(e["laenge"])
        else:
            a = self.f(e["in"])
            b = a + (ende - start)
        filt = ""
        if art == "audio" and (pegel_db or duck):
            linear = 10 ** ((duck["hoch"] if duck else pegel_db) / 20)
            keys = ""
            if duck:
                hoch, tief, r = 10 ** (duck["hoch"] / 20), 10 ** (duck["tief"] / 20), duck["rampe"]
                punkte = []
                for x, y in self.plan.sprachbereiche():
                    if y < e["tl_start"] or x > e["tl_ende"]:
                        continue
                    punkte += [(x - r, hoch), (x, tief), (y, tief), (y + r, hoch)]
                # 'when' in Clip-Medienzeit (In-Punkt + Versatz auf der Timeline)
                keys = "".join(f"<keyframe><when>{a + self.f(t - e['tl_start'])}</when><value>{v:.5f}</value></keyframe>"
                               for t, v in punkte if e["tl_start"] <= t <= e["tl_ende"])
            filt = ("<filter><effect><name>Audio Levels</name><effectid>audiolevels</effectid>"
                    "<effectcategory>audiolevels</effectcategory><effecttype>audiolevels</effecttype>"
                    "<mediatype>audio</mediatype><parameter><parameterid>level</parameterid>"
                    f"<name>Level</name><valuemin>0</valuemin><valuemax>3.98109</valuemax>"
                    f"<value>{linear:.5f}</value>{keys}</parameter></effect></filter>")
        if art == "video":
            filt = self.bewegung_xml(e)
        quellspur = (f"<sourcetrack><mediatype>audio</mediatype><trackindex>{kanal}</trackindex></sourcetrack>"
                     if art == "audio" else "")
        return (f'<clipitem id="clipitem-{self.n}"><name>{escape(Path(q).name)}</name><enabled>TRUE</enabled>'
                f"{self.rate}<start>{start}</start><end>{ende}</end><in>{a}</in><out>{b}</out>"
                f"{self.datei_xml(q)}{quellspur}{filt}</clipitem>")

    def bauen(self) -> str:
        p = self.plan
        vspuren: dict[int, list[str]] = {1: []}
        aspuren: dict[int, list[str]] = {}
        marker = list(p.daten.get("marker", []))

        for e in p.haupt:
            if not e.get("quelle"):
                marker.append({"zeit": e["tl_start"], "text": f"PLATZHALTER {e['id']}: {e.get('platzhalter', '')}",
                               "laenge": e["laenge"]})
                continue
            vspuren[1].append(self.clipitem(e, "video"))
            m = p.meta(e["quelle"]) or {}
            if e.get("ton", True) and m.get("hat_ton"):
                for k in range(1, min(m.get("ton_kanaele", 1), 2) + 1):
                    aspuren.setdefault(k, []).append(self.clipitem(e, "audio", k, float(e.get("pegel_db", 0))))
        for e in p.haupt + p.ueber:
            ae = e.get("ae")
            if isinstance(ae, dict) and ae.get("komp"):
                text = f"AE: {ae['komp']}" + (f" – {ae['aufgabe']}" if ae.get("aufgabe") else "")
                marker.append({"zeit": e["tl_start"], "text": text, "laenge": e["laenge"]})
        for e in p.ueber:
            if not e.get("quelle"):
                marker.append({"zeit": e["tl_start"], "text": f"PLATZHALTER {e['id']}: {e.get('platzhalter', '')}",
                               "laenge": e["laenge"]})
                continue
            vspuren.setdefault(int(e["spur"]), []).append(self.clipitem(e, "video"))
            m = p.meta(e["quelle"]) or {}
            if e.get("ton") and m.get("hat_ton"):
                aspuren.setdefault(3, []).append(self.clipitem(e, "audio", 1, float(e.get("pegel_db", 0))))
        for e in p.ton:
            m = p.meta(e["quelle"]) or {}
            basis = 3 + (max(int(e["spur"]), 3) - 3) * 2  # spur 3 -> A4/A5, spur 4 -> A6/A7 …
            for k in range(1, min(m.get("ton_kanaele", 1), 2) + 1):
                aspuren.setdefault(basis + k, []).append(
                    self.clipitem(e, "audio", k, float(e.get("pegel_db", 0)), p.ducking(e)))

        def spuren_xml(spuren: dict[int, list[str]]) -> str:
            if not spuren:
                return "<track></track>"
            hoechste = max(spuren)
            return "".join(f"<track>{''.join(spuren.get(i, []))}</track>" for i in range(1, hoechste + 1))

        marker_xml = "".join(
            f"<marker><name>{escape(m['text'][:60])}</name><comment>{escape(m['text'])}</comment>"
            f"<in>{self.f(m['zeit'])}</in><out>{self.f(m['zeit'] + m['laenge']) if m.get('laenge') else -1}</out>"
            f"</marker>" for m in marker)
        name = escape(f"{p.daten.get('projekt', 'Schnitt')} v{p.daten.get('version', 1)}")
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4">'
                f'<sequence id="sequence-1"><name>{name}</name><duration>{self.f(p.gesamt)}</duration>{self.rate}'
                f"<timecode>{self.rate}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF"
                f"</displayformat></timecode><media><video><format><samplecharacteristics>{self.rate}"
                f"<width>{p.breite}</width><height>{p.hoehe}</height><pixelaspectratio>square</pixelaspectratio>"
                f"</samplecharacteristics></format>{spuren_xml(vspuren)}</video><audio>"
                f"<numOutputChannels>2</numOutputChannels><format><samplecharacteristics><depth>16</depth>"
                f"<samplerate>48000</samplerate></samplecharacteristics></format>{spuren_xml(aspuren)}"
                f"</audio></media>{marker_xml}</sequence></xmeml>\n")


def befehl_xml(plan: Plan, ziel: Path) -> None:
    xml = XmlBauer(plan).bauen()
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(xml, encoding="utf-8")
    print(f"Premiere-Sequenz geschrieben: {ziel}\nIn Premiere: Datei > Importieren > diese XML-Datei.")


# ================================================================ Vorschau (ffmpeg)

def lauf(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("ffmpeg-Befehl fehlgeschlagen:\n", " ".join(cmd), "\n", r.stderr[-2500:], file=sys.stderr)
        raise SystemExit(2)


def ducking_ausdruck(duck: dict, bereiche: list[tuple[float, float]], versatz: float) -> str:
    """volume-Filter: leise unter Sprache, laut in Pausen, mit Rampen. t = Zeit im Musik-Clip."""
    hoch, tief, r = 10 ** (duck["hoch"] / 20), 10 ** (duck["tief"] / 20), max(duck["rampe"], 0.05)
    if not bereiche:
        return f"volume={hoch:.4f}"
    glieder = []
    for a, b in bereiche:
        a, b = a - versatz, b - versatz
        glieder.append(f"clip((t-{a - r:.3f})/{r:.3f},0,1)*clip(({b + r:.3f}-t)/{r:.3f},0,1)")
    m = glieder[0]
    for g in glieder[1:]:
        m = f"max({m},{g})"
    return f"volume='{hoch:.4f}+({tief:.4f}-{hoch:.4f})*{m}':eval=frame"


def _schrift() -> str:
    """fontfile-Option für drawtext: Windows-ffmpeg findet ohne fontconfig-Konfiguration keine Schrift."""
    import os
    if os.name == "nt":
        for name in ("arial.ttf", "segoeui.ttf", "calibri.ttf"):
            f = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / name
            if f.exists():
                return "fontfile='" + f.as_posix().replace(":", "\\:") + "':"
    return ""


SCHRIFT = _schrift()


def drawtext_ok() -> bool:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True)
    return " drawtext " in r.stdout


def txt_escape(t: str) -> str:
    return t.replace("\\", "\\\\").replace(":", r"\:").replace("'", "’").replace("%", r"\%")


def ausschnitt_filter(plan: Plan, e: dict, b: int, h: int, auffuellen: bool) -> tuple[str, int, int] | None:
    """ffmpeg-Kette für feld/ausschnitt/rahmen in der Vorschau (b×h). None = normal einpassen.

    auffuellen=True: auf volles Bild mit Schwarz auffüllen (Hauptspur); sonst nur das Stück plus
    Position (x, y) für overlay zurückgeben (Überlagerungen)."""
    pl = plan.platzierung(e)
    if pl is None or pl["voll"]:
        return None
    s = b / plan.breite
    qx, qy, qw, qh = pl["quelle_fenster"]
    zx, zy, zw, zh = pl["ziel"]
    zw_, zh_ = max(int(round(zw * s)), 2), max(int(round(zh * s)), 2)
    kette = (f"crop={max(int(qw), 2)}:{max(int(qh), 2)}:{int(qx)}:{int(qy)},"
             f"scale={zw_}:{zh_},setsar=1")
    x, y = int(round(zx * s)), int(round(zy * s))
    if auffuellen:
        return kette + f",pad={b}:{h}:{x}:{y}:black,fps={plan.fps:g},format=yuv420p", 0, 0
    return kette + ",format=yuva420p", x, y


def befehl_vorschau(plan: Plan, ziel: Path, hoehe: int, timecode: bool) -> None:
    brauche("ffmpeg")
    h = hoehe - hoehe % 2
    b = int(round(plan.breite * h / plan.hoehe / 2)) * 2
    fps = f"{plan.fps:g}"
    text_ok = drawtext_ok()
    passend = (f"scale={b}:{h}:force_original_aspect_ratio=decrease,pad={b}:{h}:(ow-iw)/2:(oh-ih)/2:black,"
               f"setsar=1,fps={fps},format=yuv420p")
    venc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "26"]
    aenc = ["-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2"]

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        liste = []
        for i, e in enumerate(plan.haupt):
            out = tmp / f"seg{i:04d}.mp4"
            d = f"{e['laenge']:.3f}"
            q = e.get("quelle")
            af_ = ausschnitt_filter(plan, e, b, h, True) if q else None
            bild = plan.farbfilter(e) + (af_[0] if af_ else passend)
            stille = ["-f", "lavfi", "-t", d, "-i", "anullsrc=r=48000:cl=stereo"]
            if not q:
                vf = passend
                if text_ok:
                    vf += (f",drawtext={SCHRIFT}text='{txt_escape('PLATZHALTER: ' + e.get('platzhalter', ''))}':"
                           f"fontcolor=white:fontsize={h // 18}:x=(w-tw)/2:y=(h-th)/2")
                cmd = ["ffmpeg", "-y", "-f", "lavfi", "-t", d, "-i", f"color=c=0x333333:s={b}x{h}:r={fps}",
                       *stille, "-vf", vf, "-map", "0:v", "-map", "1:a", "-t", d, *venc, *aenc, str(out)]
            elif plan.ist_bild(q):
                cmd = ["ffmpeg", "-y", "-loop", "1", "-t", d, "-i", str(plan.datei(q)), *stille,
                       "-vf", bild, "-map", "0:v", "-map", "1:a", "-t", d, *venc, *aenc, str(out)]
            else:
                m = plan.meta(q) or {}
                hat_ton = m.get("hat_ton") and e.get("ton", True)
                eingang = ["-ss", f"{e['in']:.3f}", "-t", d, "-i", str(plan.datei(q))]
                if hat_ton:
                    af = f"volume={float(e.get('pegel_db', 0))}dB,aresample=48000"
                    cmd = ["ffmpeg", "-y", *eingang, "-vf", bild, "-af", af, "-map", "0:v:0", "-map", "0:a:0",
                           "-t", d, *venc, *aenc, str(out)]
                else:
                    cmd = ["ffmpeg", "-y", *eingang, *stille, "-vf", bild, "-map", "0:v:0",
                           "-map", "1:a",
                           "-t", d, *venc, *aenc, str(out)]
            lauf(cmd)
            liste.append(f"file '{out.as_posix()}'")
            print(f"  Segment {i + 1}/{len(plan.haupt)}", end="\r")
        (tmp / "liste.txt").write_text("\n".join(liste) + "\n")
        haupt = tmp / "haupt.mp4"
        lauf(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "liste.txt"), "-c", "copy", str(haupt)])

        # Überlagerungen, Musik, Timecode
        eingaenge = ["-i", str(haupt)]
        fk, vlabel, alabels = [], "[0:v]", ["[0:a]"]
        n = 1
        for e in plan.ueber:
            q = e.get("quelle")
            d = f"{e['laenge']:.3f}"
            if not q:
                eingaenge += ["-f", "lavfi", "-t", d, "-i", f"color=c=0x553333:s={b}x{h}:r={fps}"]
            elif plan.ist_bild(q):
                eingaenge += ["-loop", "1", "-t", d, "-i", str(plan.datei(q))]
            else:
                eingaenge += ["-ss", f"{e['in']:.3f}", "-t", d, "-i", str(plan.datei(q))]
            af_ = ausschnitt_filter(plan, e, b, h, False) if q else None
            if af_:  # feld / ausschnitt / rahmen – gleiche Rechnung wie die Premiere-Bewegung
                skal, pos = af_[0], f"x={af_[1]}:y={af_[2]}"
            else:
                skal = passend.replace("format=yuv420p", "format=yuva420p")
                pos = "x=0:y=0"
            fk.append(f"[{n}:v]{skal},setpts=PTS-STARTPTS+{e['tl_start']:.3f}/TB[ov{n}]")
            fk.append(f"{vlabel}[ov{n}]overlay={pos}:eof_action=pass:"
                      f"enable='between(t,{e['tl_start']:.3f},{e['tl_ende']:.3f})'[v{n}]")
            vlabel = f"[v{n}]"
            if q and e.get("ton") and not plan.ist_bild(q) and (plan.meta(q) or {}).get("hat_ton"):
                ms = int(e["tl_start"] * 1000)
                fk.append(f"[{n}:a]volume={float(e.get('pegel_db', 0))}dB,adelay={ms}|{ms},aresample=48000[oa{n}]")
                alabels.append(f"[oa{n}]")
            n += 1
        for e in plan.ton:
            m = plan.meta(e["quelle"]) or {}
            if not m.get("hat_ton"):
                continue
            eingaenge += ["-ss", f"{e['in']:.3f}", "-t", f"{e['laenge']:.3f}", "-i", str(plan.datei(e["quelle"]))]
            ms = int(e["tl_start"] * 1000)
            duck = plan.ducking(e)
            if duck:
                kette = [ducking_ausdruck(duck, plan.sprachbereiche(), e["tl_start"])]
            else:
                kette = [f"volume={float(e.get('pegel_db', 0))}dB"]
            if e.get("einblenden"):
                kette.append(f"afade=t=in:st=0:d={float(e['einblenden'])}")
            if e.get("ausblenden"):
                aus = float(e["ausblenden"])
                kette.append(f"afade=t=out:st={max(e['laenge'] - aus, 0):.3f}:d={aus}")
            kette += [f"adelay={ms}|{ms}", "aresample=48000"]
            fk.append(f"[{n}:a]{','.join(kette)}[ta{n}]")
            alabels.append(f"[ta{n}]")
            n += 1
        if timecode and text_ok:
            etikett = txt_escape(f"{plan.daten.get('projekt', '')} v{plan.daten.get('version', '')}")
            fk.append(f"{vlabel}drawtext={SCHRIFT}text='%{{pts\\:hms}}':fontcolor=white:fontsize={h // 22}:"
                      f"box=1:boxcolor=black@0.55:boxborderw=6:x=w-tw-12:y=12,"
                      f"drawtext={SCHRIFT}text='{etikett}':fontcolor=white:fontsize={h // 28}:box=1:boxcolor=black@0.55:"
                      f"boxborderw=6:x=12:y=12[vend]")
            vlabel = "[vend]"
        if len(alabels) > 1:
            fk.append(f"{''.join(alabels)}amix=inputs={len(alabels)}:duration=first:normalize=0[aend]")
            alabel = "[aend]"
        else:
            alabel = "0:a"
        ziel.parent.mkdir(parents=True, exist_ok=True)
        if fk:
            cmd = ["ffmpeg", "-y", *eingaenge, "-filter_complex", ";".join(fk), "-map", vlabel, "-map", alabel,
                   "-t", f"{plan.gesamt:.3f}", *venc, *aenc, "-movflags", "+faststart", str(ziel)]
            lauf(cmd)
        else:
            shutil.copy(haupt, ziel)
    print(f"\nVorschau geschrieben: {ziel}  ({zeitcode(plan.gesamt)})")


# ================================================================ CLI

def main() -> None:
    p = argparse.ArgumentParser(description="Schnittplan prüfen, anzeigen, exportieren")
    p.add_argument("befehl", choices=["pruefen", "tabelle", "xml", "vorschau"])
    p.add_argument("plan", type=Path)
    p.add_argument("-o", "--ausgabe", type=Path)
    p.add_argument("--projekt", type=Path)
    p.add_argument("--hoehe", type=int, default=540, help="Vorschau-Höhe in Pixeln")
    p.add_argument("--ohne-timecode", action="store_true")
    p.add_argument("--trotzdem", action="store_true", help="auch bei Fehlern im Plan exportieren")
    a = p.parse_args()
    plan = Plan(a.plan, a.projekt)
    stamm = plan.pfad.stem

    if a.befehl == "pruefen":
        sys.exit(0 if befehl_pruefen(plan) else 1)
    if a.befehl == "tabelle":
        befehl_tabelle(plan, a.ausgabe)
        return
    if plan.fehler and not a.trotzdem:
        for f in plan.fehler:
            print("FEHLER:", f)
        fehler("Plan hat Fehler – erst korrigieren (oder --trotzdem).")
    if a.befehl == "xml":
        befehl_xml(plan, a.ausgabe or struktur_pfad(plan.projekt, "xml") / f"{stamm}.xml")
    elif a.befehl == "vorschau":
        befehl_vorschau(plan, a.ausgabe or vorschau_datei(plan.projekt, stamm), a.hoehe,
                        not a.ohne_timecode)


if __name__ == "__main__":
    main()
