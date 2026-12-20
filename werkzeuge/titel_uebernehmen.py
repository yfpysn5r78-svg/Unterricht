#!/usr/bin/env python3
"""Übernimmt neue Seitennamen aus der Übersicht in die Seiten selbst.
Aufruf: python3 werkzeuge/titel_uebernehmen.py titel.json erledigt.json
  titel.json    = Antwort von https://mued-edu.de/api/?a=titel_liste ({"titel": {pfad: name}})
  erledigt.json = wird geschrieben: {"eintraege": [{pfad, titel}]} für ?a=titel_erledigt
Je Seite: <title>, sichtbarer Titel in der Kopfzeile (direkt vor <span class="version-nr">) bzw.
LU.titel, Version +0.1. 4-friends/ bleibt unverändert (Name nur in der Übersicht).
Wird von der GitHub Action „Titel übernehmen“ aufgerufen; danach läuft build_index.py."""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import version_einbauen as ve

SPAN = '<span class="version-nr"'
TEXT_VOR_RE = re.compile(r">([^<>]*\S[^<>]*)$")                       # <h1>Titel<span class="version-nr">
ELEM_VOR_RE = re.compile(r"(<(\w+)[^>]*>)([^<>]*)(</\2>)\s*$")          # <b class="x">Titel</b><span …>
LU_RE = re.compile(r'(\bLU\s*=\s*\{.*?\btitel\s*:\s*)"((?:[^"\\]|\\.)*)"', re.S)


def js(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)[1:-1]


def sichtbar(txt: str, neu: str) -> tuple[str, str | None]:
    """Ersetzt den sichtbaren Titel; gibt (Text, alter sichtbarer Titel oder None) zurück."""
    i = txt.find(SPAN)
    if i < 0:
        return txt, None
    vor = txt[max(0, i - 400):i]
    start = i - len(vor)
    m = TEXT_VOR_RE.search(vor)
    if m:
        alt = html.unescape(m.group(1)).strip()
        a, b = start + m.start(1), start + m.end(1)
        return txt[:a] + html.escape(neu, quote=False) + txt[b:], alt
    m = ELEM_VOR_RE.search(vor)
    if m and m.group(3).strip():
        alt = html.unescape(m.group(3)).strip()
        a, b = start + m.start(3), start + m.end(3)
        return txt[:a] + html.escape(neu, quote=False) + txt[b:], alt
    m = LU_RE.search(txt)                       # Baukasten: Titel kommt per Skript aus LU.titel
    if m:
        alt = json.loads('"' + m.group(2) + '"')
        return txt[:m.start(2)] + js(neu) + txt[m.end(2):], alt
    return txt, None


def version_hoch(txt: str) -> str:
    m = ve.META_RE.search(txt)
    if not m:
        return txt
    v = m.group(1).strip()
    if not ve.FORMAT_RE.match(v):
        return txt
    x, y = v.split(".")
    return txt[:m.start(1)] + f"{x}.{int(y) + 1}" + txt[m.end(1):]


def main(quelle: str, ziel: str) -> None:
    daten = json.loads(Path(quelle).read_text(encoding="utf-8"))
    titel = daten.get("titel") or {}
    erledigt = []
    for pfad, neu in sorted(titel.items()):
        f = ROOT / pfad
        neu = " ".join(str(neu).split())
        if not neu or pfad.startswith("4-friends/") or ".." in pfad or not f.is_file():
            continue
        txt = f.read_text(encoding="utf-8")
        m = ve.TITLE_RE.search(txt)
        if not m:
            print(f"WARNUNG: {pfad} hat keinen <title>", file=sys.stderr)
            continue
        bisher = ve.ohne_suffix(html.unescape(m.group(2).strip()))
        if bisher == neu:
            erledigt.append({"pfad": pfad, "titel": neu})
            continue
        t = txt[:m.start(2)] + html.escape(neu, quote=False) + txt[m.end(2):]
        t, alt = sichtbar(t, neu)
        if alt is None:
            print(f"HINWEIS: {pfad}: sichtbarer Titel nicht gefunden – nur <title> geändert", file=sys.stderr)
        elif alt != neu:
            # gleichlautende Texte in Skripten mitziehen (z. B. textContent="Alter Titel" beim Zurücksetzen)
            t = t.replace('"' + js(alt) + '"', '"' + js(neu) + '"')
        t = version_hoch(t)
        f.write_text(t, encoding="utf-8")
        print(f"übernommen: {pfad}: „{bisher}“ → „{neu}“")
        erledigt.append({"pfad": pfad, "titel": neu})
    Path(ziel).write_text(json.dumps({"eintraege": erledigt}, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
