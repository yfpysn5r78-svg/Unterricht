#!/usr/bin/env python3
"""Letztes Änderungsdatum je Seite für die Übersicht (Spalte „Geändert“).
Wird von build_index.py aufgerufen. Gespeichert in werkzeuge/aenderungen.json:
  {pfad: {"kennung": "...", "datum": "JJJJ-MM-TT"}}
Kennung = Versionsnummer (<meta name="version">); bei Seiten ohne Version (4-friends/) ein Hash
des Inhalts. Ändert sich die Kennung, wird das heutige Datum (Europe/Berlin) eingetragen.
So zählt nur eine echte Änderung der Seite, nicht das automatische Einsetzen von Bausteinen."""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

META_RE = re.compile(r'<meta\s+name="version"\s+content="([^"]*)"\s*/?>', re.I)


def kennung(txt: str) -> str:
    m = META_RE.search(txt)
    return "v" + m.group(1).strip() if m else "h" + hashlib.sha1(txt.encode("utf-8")).hexdigest()[:16]


def alle(root: Path, dateien: list[Path]) -> dict[str, str]:
    datei = root / "werkzeuge" / "aenderungen.json"
    alt = json.loads(datei.read_text(encoding="utf-8")) if datei.exists() else {}
    heute = datetime.now(ZoneInfo("Europe/Berlin")).date().isoformat()
    neu = {}
    for f in dateien:
        rel = f.relative_to(root).as_posix()
        k = kennung(f.read_text(encoding="utf-8", errors="ignore"))
        e = alt.get(rel)
        neu[rel] = e if e and e.get("kennung") == k else {"kennung": k, "datum": heute}
    neu = dict(sorted(neu.items()))
    if neu != alt:
        datei.write_text(json.dumps(neu, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {p: e["datum"] for p, e in neu.items()}
