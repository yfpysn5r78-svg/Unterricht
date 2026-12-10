#!/usr/bin/env python3
"""Lernstand-Auswertung: liest QR-Code-Screenshots (werkzeuge/lernstand.js, Format „LS1“) und erstellt
einen druckbaren HTML-Bericht für die Lehrkraft.

Aufruf:
  python3 werkzeuge/lernstand_auswerten.py <Ordner oder Bilder …> [-o bericht.html] [--seite pfad.html]
  python3 werkzeuge/lernstand_auswerten.py --codes codes.txt …      (QR-Inhalte als Textzeilen)

Benötigt: pip install zxing-cpp pillow   (Fallback: opencv-python-headless)
Die Texte der Aufgaben (Katalog) liest das Skript aus der Lernseite selbst: Google Chrome lädt die Seite
headless, Lernstand.einrichten({katalog}) schreibt sie als JSON (#lernstand-katalog) in die Seite.

Katalog-Konvention (katalog() in der Seite): {raum: {aufgabe: [ {text, optionen?, richtig?, wort?, …} ]}}
  Teilaufgabe „c3-2“ = katalog[raum]["c3"][2]; falsche Antwort w = optionen[w] bzw. [w]["wort"].
  Seiten ohne Räume nutzen den Raum „-“.
"""
import argparse
import html
import json
import re
import shutil
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BILD = {".png", ".jpg", ".jpeg", ".webp", ".heic", ".bmp", ".gif", ".tif", ".tiff"}


# ------------------------------------------------------------------ QR lesen
def lies_bild(pfad: Path) -> list[str]:
    from PIL import Image, ImageOps
    try:
        im = Image.open(pfad)
        im = ImageOps.exif_transpose(im).convert("RGB")
    except Exception as e:  # noqa: BLE001
        print(f"  ! {pfad.name}: Bild nicht lesbar ({e})", file=sys.stderr)
        return []
    try:
        import zxingcpp
        from PIL import ImageFilter
        w, h = im.size
        # iPad-Fotos: schräg, unscharf, Spiegelungen, mehrere Codes. Mehrere Aufbereitungen probieren,
        # alle gefundenen Codes sammeln (ein Foto kann mehrere iPads zeigen).
        varianten = [lambda: im,
                     lambda: im.resize((w * 2, h * 2)) if max(w, h) < 2500 else im.resize((w // 2, h // 2)),
                     lambda: im.filter(ImageFilter.UnsharpMask(radius=3, percent=200, threshold=0)),
                     lambda: im.resize((w * 2, h * 2)).filter(ImageFilter.UnsharpMask(radius=4, percent=250, threshold=0)),
                     lambda: ImageOps.autocontrast(im.convert("L"), cutoff=2)]
        gefunden = []
        for v in varianten:
            for b in zxingcpp.read_barcodes(v()):
                if b.text not in gefunden:
                    gefunden.append(b.text)
        if gefunden:
            return gefunden
    except ImportError:
        pass
    try:
        import cv2
        import numpy as np
        ok, texte, _, _ = cv2.QRCodeDetector().detectAndDecodeMulti(np.array(im))
        return [t for t in (texte if ok else []) if t]
    except ImportError:
        return []


# ------------------------------------------------------------------ Format LS1
def parse(text: str) -> dict | None:
    t = text.strip().split(";")
    if len(t) != 10 or t[0] != "LS1":
        return None
    d = {"seite": t[1], "raum": t[2], "sid": t[3], "lehrer": t[4] == "L", "gesamt": int(t[5] or 0),
         "aufgaben": {}, "teile": {}, "wahlen": {}, "roh": text.strip()}
    for a in filter(None, t[6].split(",")):
        i, s, f = a.split(".")
        d["aufgaben"][i] = {"sek": None if s == "-" else int(s), "fertig": f == "1"}
    for gruppe in filter(None, t[7].split(",")):
        a, *eintraege = gruppe.split("/")
        for x in eintraege:
            m = re.match(r"([^+\-]+)([+\-])(\d+)((?:_[^_]*)*)$", x)
            if not m:
                continue
            d["teile"][f"{a}-{m[1]}"] = {"geloest": m[2] == "+", "fehler": int(m[3]),
                                         "falsch": [w for w in m[4].split("_")[1:]]}
    for w in filter(None, t[8].split(",")):
        k, _, v = w.partition("=")
        d["wahlen"][k] = v
    m = re.match(r"z(\d+)r(\d+)(?:h(\d+)s(\d+))?", t[9])
    d["zu_schnell"], d["raten"] = int(m[1]), int(m[2])
    d["verlassen"], d["weg_sek"] = int(m[3] or 0), int(m[4] or 0)
    return d


# ------------------------------------------------------------------ Katalog aus der Seite
def finde_seite(kuerzel: str) -> Path | None:
    muster = re.compile(r"Lernstand\.einrichten\(\{\s*seite:\s*[\"']" + re.escape(kuerzel) + r"[\"']")
    for f in sorted(ROOT.rglob("*.html")):
        if ".git" in f.parts or "qr" in f.parts[:len(ROOT.parts) + 1]:
            continue
        try:
            if muster.search(f.read_text(encoding="utf-8")):
                return f
        except UnicodeDecodeError:
            continue
    return None


def lade_katalog(seite: Path) -> dict:
    chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser") if shutil.which(c)), None)
    if not chrome:
        print("  ! Kein Chrome gefunden: Bericht ohne Aufgabentexte.", file=sys.stderr)
        return {}
    dom = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=3000",
                          "--dump-dom", seite.resolve().as_uri()], capture_output=True, text=True, timeout=90).stdout
    m = re.search(r'<script type="application/json" id="lernstand-katalog">(.*?)</script>', dom, re.S)
    return json.loads(html.unescape(m[1])) if m else {}


# ------------------------------------------------------------------ Hilfen
def e(x) -> str:
    return html.escape(str(x))


def zeit(s) -> str:
    if s is None:
        return "–"
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d} min" if s >= 60 else f"{s} s"


def pct(a, b) -> str:
    return f"{round(100 * a / b)} %" if b else "–"


def balken(anteil: float, breite=120) -> str:
    w = max(0, min(1, anteil)) * breite
    return (f'<span class="bar" style="width:{breite}px"><span style="width:{w:.0f}px"></span></span>')


def mittel(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


STUFE = [(0.2, "sicher"), (0.6, "teilweise sicher"), (float("inf"), "noch üben")]


def stufe(fehler, teile):
    q = fehler / teile if teile else 0
    return next(w for g, w in STUFE if q <= g)


# ------------------------------------------------------------------ Bericht
def bericht(daten: list[dict], kat: dict, quelle: str) -> str:
    aufg = kat.get("aufgaben") or [{"id": i, "titel": i, "antworten": True}
                                    for i in sorted({a for d in daten for a in d["aufgaben"]})]
    titel_a = {a["id"]: a["titel"] for a in aufg}
    kd = kat.get("daten", {})
    raeume = sorted({d["raum"] for d in daten}, key=lambda r: list(kd).index(r) if r in kd else 99)

    def rname(r):
        x = kd.get(r, {})
        return f'Raum {x["buchstabe"]} · {x["name"]}' if "name" in x and "buchstabe" in x else (x.get("name") or r)

    def item_info(raum, key):
        a, _, n = key.partition("-")
        try:
            return kd[raum][a][int(n)]
        except (KeyError, IndexError, ValueError, TypeError):
            return {}

    def falsch_text(raum, key, w):
        a, _, _ = key.partition("-")
        it = item_info(raum, key)
        try:
            if "optionen" in it:
                return it["optionen"][int(w)]
            liste = kd[raum][a]
            if liste and "wort" in liste[0]:
                return liste[int(w)]["wort"]
        except (KeyError, IndexError, ValueError, TypeError):
            pass
        return f"Antwort {w}" if w != "" else "falsch zugeordnet"

    n = len(daten)
    h = []
    seite_titel = kat.get("seite", daten[0]["seite"] if daten else "")
    h.append(f"<h1>Lernstand-Auswertung</h1><p class='sub'>Seite „{e(seite_titel)}“ · {n} Abgaben · "
             f"erstellt am {date.today().strftime('%d.%m.%Y')} · Quelle: {e(quelle)}</p>")

    # ---- Überblick
    h.append("<h2>1 Überblick</h2><table><thead><tr><th>Gruppe</th><th>Abgaben</th><th>Gesamtzeit (Median)</th>"
             + "".join(f"<th>{e(titel_a[a['id']])}<br><small>fertig</small></th>" for a in aufg) + "</tr></thead><tbody>")
    for r in raeume + ["__alle"]:
        ds = daten if r == "__alle" else [d for d in daten if d["raum"] == r]
        zellen = "".join(
            f"<td>{pct(sum(d['aufgaben'].get(a['id'], {}).get('fertig', False) for d in ds), len(ds))}</td>" for a in aufg)
        name = "<b>Alle</b>" if r == "__alle" else e(rname(r))
        h.append(f"<tr{' class=sum' if r == '__alle' else ''}><td>{name}</td><td>{len(ds)}</td>"
                 f"<td>{zeit(median(d['gesamt'] for d in ds))}</td>{zellen}</tr>")
    h.append("</tbody></table>")

    # ---- Aufgaben
    h.append("<h2>2 Aufgaben im Vergleich</h2><table><thead><tr><th>Aufgabe</th><th>Zeit (Median)</th>"
             "<th>Ø Fehlversuche</th><th>sicher</th><th>teilweise</th><th>noch üben</th></tr></thead><tbody>")
    for a in aufg:
        ds = [d for d in daten if a["id"] in d["aufgaben"]]
        zeiten = [d["aufgaben"][a["id"]]["sek"] for d in ds if d["aufgaben"][a["id"]]["fertig"]]
        if a.get("antworten"):
            st = Counter()
            fe = []
            for d in ds:
                tl = [v for k, v in d["teile"].items() if k.split("-")[0] == a["id"]]
                if not tl:
                    continue
                f = sum(v["fehler"] for v in tl)
                fe.append(f)
                st[stufe(f, len(tl))] += 1
            m = len(fe)
            zellen = (f"<td>{mittel(fe):.1f}</td>" if fe else "<td>–</td>") + "".join(
                f"<td>{pct(st[w], m)}</td>" for _, w in STUFE)
        else:
            zellen = "<td>–</td><td colspan=3 class=muted>keine Antwortaufgabe</td>"
        h.append(f"<tr><td>{e(a['titel'])}</td><td>{zeit(median(zeiten))}</td>{zellen}</tr>")
    h.append("</tbody></table>")

    # ---- Teilaufgaben
    zeilen = []
    for r in raeume:
        ds = [d for d in daten if d["raum"] == r]
        keys = sorted({k for d in ds for k in d["teile"]}, key=lambda k: (k.split("-")[0], int(k.split("-")[1]) if k.split("-")[1].isdigit() else 0))
        for k in keys:
            bearb = [d["teile"][k] for d in ds if k in d["teile"]]
            mitf = sum(1 for b in bearb if b["fehler"] > 0)
            falsch = Counter(w for b in bearb for w in b["falsch"])
            info = item_info(r, k)
            zeilen.append({"raum": r, "key": k, "n": len(bearb), "mitf": mitf, "quote": mitf / len(bearb),
                           "fehler": sum(b["fehler"] for b in bearb),
                           "text": info.get("text") or info.get("wort") or k,
                           "top": [(falsch_text(r, k, w), c) for w, c in falsch.most_common(2)]})
            if not zeilen[-1]["top"] and "passt" in info and mitf:
                zeilen[-1]["top"] = [("passt nicht zu uns" if info["passt"] else "passt zu uns", mitf)]
    schwer = sorted([z for z in zeilen if z["n"] >= 2 and z["quote"] >= 0.4], key=lambda z: (-z["quote"], -z["n"]))[:15]
    h.append("<h2>3 Stolpersteine <small>(mind. 40 % mit Fehlversuch, ab 2 Bearbeitungen, höchstens 15)</small></h2>")
    if schwer:
        h.append("<table><thead><tr><th>Gruppe</th><th>Aufgabe</th><th>Frage / Aussage</th><th>mit Fehlversuch</th>"
                 "<th>häufigste falsche Antwort</th></tr></thead><tbody>")
        for z in schwer:
            top = "; ".join(f"„{e(t)}“ ({c}×)" for t, c in z["top"]) or "–"
            h.append(f"<tr><td>{e(rname(z['raum']))}</td><td>{e(titel_a.get(z['key'].split('-')[0], ''))}</td>"
                     f"<td>{e(z['text'])}</td><td>{balken(z['quote'])} {z['mitf']}/{z['n']}</td><td>{top}</td></tr>")
        h.append("</tbody></table>")
    else:
        h.append("<p>Keine Frage wurde von 40 % oder mehr mit Fehlversuch bearbeitet.</p>")

    # ---- Diagnostische Hinweise
    hin = []
    for a in aufg:
        ds = [d for d in daten if a["id"] in d["aufgaben"]]
        fertig = sum(d["aufgaben"][a["id"]]["fertig"] for d in ds)
        if n and fertig / n < 0.7:
            hin.append(f"<b>{e(a['titel'])}</b> haben nur {fertig} von {n} beendet. Prüfe, ob die Zeit reicht oder die Aufgabe zu schwer ist.")
    for z in schwer[:4]:
        top = f" Häufigste falsche Antwort: „{e(z['top'][0][0])}“." if z["top"] else ""
        hin.append(f"{e(rname(z['raum']))}: „{e(z['text'])}“ hatten {z['mitf']} von {z['n']} nicht auf Anhieb richtig.{top} Im Plenum aufgreifen.")
    if len(raeume) > 1:
        ges = mittel(sum(t["fehler"] for t in d["teile"].values()) for d in daten) or 0
        for r in raeume:
            ds = [d for d in daten if d["raum"] == r]
            m = mittel(sum(t["fehler"] for t in d["teile"].values()) for d in ds) or 0
            if len(ds) >= 2 and ges and m > 1.5 * ges:
                hin.append(f"{e(rname(r))} hat im Schnitt {m:.1f} Fehlversuche (alle: {ges:.1f}). Diese Gruppe braucht eventuell Unterstützung.")
    zs = [d["zu_schnell"] for d in daten]
    if zs and sum(1 for z in zs if z >= 3) >= max(2, n * 0.25):
        hin.append(f"{sum(1 for z in zs if z >= 3)} SuS haben mindestens 3-mal vor Ablauf der Mindestzeit geantwortet (Hinweis auf Klicken ohne Lesen).")
    rw = sum(1 for d in daten if d["raten"])
    if rw:
        hin.append(f"{rw} SuS haben mindestens eine Rate-Warnung erhalten.")
    vl = [d for d in daten if d["verlassen"]]
    if vl:
        hin.append(f"{len(vl)} von {n} SuS haben die Lernumgebung zwischendurch verlassen (App-/Tab-Wechsel oder gesperrt), "
                   f"im Median {zeit(median(d['weg_sek'] for d in vl))} lang.")
    h.append("<h2>4 Diagnostische Hinweise</h2>" + ("<ul>" + "".join(f"<li>{x}</li>" for x in hin) + "</ul>" if hin
             else "<p>Keine Auffälligkeiten.</p>"))

    # ---- Alle Teilaufgaben je Gruppe
    h.append("<h2>5 Alle Fragen je Gruppe</h2>")
    for r in raeume:
        zz = [z for z in zeilen if z["raum"] == r]
        if not zz:
            continue
        h.append(f"<h3>{e(rname(r))}</h3><table><thead><tr><th>Aufgabe</th><th>Frage / Aussage</th><th>bearbeitet</th>"
                 "<th>mit Fehlversuch</th><th>falsche Antworten</th></tr></thead><tbody>")
        for z in zz:
            top = "; ".join(f"„{e(t)}“ ({c}×)" for t, c in z["top"]) or "–"
            h.append(f"<tr><td>{e(titel_a.get(z['key'].split('-')[0], ''))}</td><td>{e(z['text'])}</td><td>{z['n']}</td>"
                     f"<td>{balken(z['quote'], 80)} {pct(z['mitf'], z['n'])}</td><td>{top}</td></tr>")
        h.append("</tbody></table>")

    # ---- Wahlen
    wk = sorted({k for d in daten for k in d["wahlen"]})
    if wk:
        h.append("<h2>6 Wahlen</h2><table><thead><tr><th>Gruppe</th><th>Wahl</th><th>Verteilung</th></tr></thead><tbody>")
        for r in raeume:
            ds = [d for d in daten if d["raum"] == r]
            for k in wk:
                c = Counter(d["wahlen"].get(k) for d in ds if k in d["wahlen"])
                if k == "los" and r in kd and "materialien" in kd[r]:
                    mats = kd[r]["materialien"]
                    einzel = Counter(i for v, cnt in c.items() for i in v.split("-") for _ in range(cnt))
                    txt = ", ".join(f"{e(mats[int(i)])}: {cnt}" for i, cnt in sorted(einzel.items()))
                else:
                    txt = ", ".join(f"{e(v)}: {cnt}" for v, cnt in sorted(c.items()))
                h.append(f"<tr><td>{e(rname(r))}</td><td>{e({'los': 'ausgeloste Bereiche', 'zusatz': 'Zusatz-Bereiche geöffnet'}.get(k, k))}</td><td>{txt}</td></tr>")
        h.append("</tbody></table>")

    # ---- Einzelübersicht
    h.append("<h2>7 Einzelübersicht <small>(anonym, Kennung zufällig)</small></h2><table><thead><tr><th>Gruppe</th><th>Kennung</th>"
             "<th>Gesamt</th>" + "".join(f"<th>{e(a['titel'])}</th>" for a in aufg)
             + "<th>zu schnell</th><th>Rate-Warn.</th><th>verlassen</th></tr></thead><tbody>")
    for d in sorted(daten, key=lambda d: (raeume.index(d["raum"]), d["sid"])):
        z = []
        for a in aufg:
            x = d["aufgaben"].get(a["id"])
            if not x:
                z.append("<td>–</td>")
                continue
            tl = [v for k, v in d["teile"].items() if k.split("-")[0] == a["id"]]
            f = sum(v["fehler"] for v in tl)
            sym = "✓" if x["fertig"] else "○"
            z.append(f"<td>{sym} {zeit(x['sek'])}" + (f" · {f} F" if a.get("antworten") else "") + "</td>")
        h.append(f"<tr><td>{e(rname(d['raum']))}</td><td>{e(d['sid'])}</td><td>{zeit(d['gesamt'])}</td>{''.join(z)}"
                 f"<td>{d['zu_schnell']}</td><td>{d['raten']}</td><td>{d['verlassen']}× / {zeit(d['weg_sek'])}</td></tr>")
    h.append("</tbody></table><p class='muted'>✓ = beendet, ○ = nicht beendet, F = Fehlversuche, Zeit = ab dem ersten Erscheinen der Aufgabe.</p>")

    css = """
    @page{size:A4 portrait;margin:14mm}
    body{font-family:system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;color:#111;margin:0 auto;max-width:190mm;font-size:12.5px;line-height:1.4}
    h1{font-size:22px;margin:0 0 2px}.sub{margin:0 0 14px;color:#444}
    h2{font-size:16px;border-bottom:2px solid #111;padding-bottom:3px;margin:20px 0 8px;break-after:avoid}
    h2 small,h3 small{font-weight:400;color:#555;font-size:12px}h3{font-size:14px;margin:14px 0 6px;break-after:avoid}
    table{width:100%;border-collapse:collapse;margin-bottom:8px;break-inside:auto}tr{break-inside:avoid}
    th,td{border:1px solid #888;padding:4px 5px;text-align:left;vertical-align:top}
    th{background:#e6e6e6;font-size:11.5px}tr.sum td{border-top:2px solid #111;font-weight:600}
    .bar{display:inline-block;height:9px;border:1px solid #111;vertical-align:middle;background:#fff;margin-right:4px}
    .bar span{display:block;height:100%;background:repeating-linear-gradient(45deg,#111 0 2px,#777 2px 4px)}
    ul{padding-left:18px}li{margin:4px 0}.muted{color:#555}
    @media print{h2{break-before:auto}}
    """
    return (f"<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'><title>Lernstand-Auswertung {e(seite_titel)}</title>"
            f"<style>{css}</style></head><body>{''.join(h)}</body></html>")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("eingabe", nargs="*", help="Bilder oder Ordner mit Screenshots")
    ap.add_argument("--codes", help="Textdatei mit QR-Inhalten (eine Zeile je Code)")
    ap.add_argument("--seite", help="Lernseite (HTML) für die Aufgabentexte; sonst automatisch gesucht")
    ap.add_argument("-o", "--ausgabe", default="lernstand_bericht.html")
    ap.add_argument("--mit-lehrkraft", action="store_true", help="Abgaben im Lehrkraft-Modus nicht herausfiltern")
    a = ap.parse_args()

    texte, quellen = [], 0
    for x in a.eingabe:
        p = Path(x)
        bilder = sorted(f for f in p.rglob("*") if f.suffix.lower() in BILD) if p.is_dir() else [p]
        for b in bilder:
            quellen += 1
            r = lies_bild(b)
            if not r:
                print(f"  ! {b.name}: kein QR-Code erkannt", file=sys.stderr)
            texte += r
    if a.codes:
        texte += [z for z in Path(a.codes).read_text(encoding="utf-8").splitlines() if z.strip()]

    daten, ungueltig = {}, 0
    for t in texte:
        d = parse(t)
        if not d:
            ungueltig += 1
            continue
        if d["lehrer"] and not a.mit_lehrkraft:
            continue
        k = (d["seite"], d["sid"])
        alt = daten.get(k)
        if not alt or (len(d["teile"]), d["gesamt"]) > (len(alt["teile"]), alt["gesamt"]):
            daten[k] = d
    daten = list(daten.values())
    if not daten:
        sys.exit("Keine gültigen Lernstand-Codes gefunden.")
    seiten = Counter(d["seite"] for d in daten)
    seite = seiten.most_common(1)[0][0]
    if len(seiten) > 1:
        print(f"  ! Codes von mehreren Seiten {dict(seiten)}: ausgewertet wird „{seite}“.", file=sys.stderr)
    daten = [d for d in daten if d["seite"] == seite]

    pfad = Path(a.seite) if a.seite else finde_seite(seite)
    kat = lade_katalog(pfad) if pfad else {}
    quelle = pfad.relative_to(ROOT).as_posix() if pfad and pfad.resolve().is_relative_to(ROOT) else (pfad.name if pfad else "–")
    Path(a.ausgabe).write_text(bericht(daten, kat, quelle), encoding="utf-8")
    print(f"{len(daten)} Abgaben ausgewertet ({len(texte)} Codes gelesen, {ungueltig} ungültig, {quellen} Bilder) → {a.ausgabe}")


if __name__ == "__main__":
    main()
