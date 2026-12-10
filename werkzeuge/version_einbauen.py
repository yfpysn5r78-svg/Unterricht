#!/usr/bin/env python3
"""Versionsnummer je Lernseite: einzige Quelle ist <meta name="version" content="X.Y"> im <head>.
Wird von build_index.py aufgerufen und gleicht ab:
- <title> endet mit " · vX.Y"
- jedes <span class="version-nr">…</span> in der Kopfzeile zeigt "vX.Y"
Fehlt der Meta-Tag, wird 1.0 eingesetzt. 4-friends/ bleibt unverändert."""
import re
import sys
from pathlib import Path

META_RE = re.compile(r'<meta\s+name="version"\s+content="([^"]*)"\s*/?>', re.I)
TITLE_RE = re.compile(r"(<title>)(.*?)(</title>)", re.S | re.I)
SUFFIX_RE = re.compile(r"\s*·\s*v\d+(?:\.\d+)*\s*$")
SPAN_RE = re.compile(r'(<span class="version-nr"[^>]*>)[^<]*(</span>)')
FORMAT_RE = re.compile(r"^\d+\.\d+$")


def ohne_suffix(titel: str) -> str:
    return SUFFIX_RE.sub("", titel)


def lies(txt: str) -> str | None:
    m = META_RE.search(txt)
    return m.group(1).strip() if m else None


def alle(root: Path) -> dict[str, str]:
    versionen = {}
    for f in sorted(root.rglob("*.html")):
        rel = f.relative_to(root)
        if rel.parts[0] in (".git", "qr", "werkzeuge", "4-friends") or rel.as_posix() == "index.html":
            continue
        txt = f.read_text(encoding="utf-8")
        v = lies(txt)
        neu = txt
        if v is None:
            v = "1.0"
            m = re.search(r"<meta\s+charset[^>]*>", neu, re.I)
            if m:
                neu = neu[:m.end()] + f'\n<meta name="version" content="{v}">' + neu[m.end():]
            else:
                i = neu.lower().find("</head>")
                neu = neu[:i] + f'<meta name="version" content="{v}">\n' + neu[i:]
        if not FORMAT_RE.match(v):
            print(f"WARNUNG: {rel} hat Version „{v}“ (erwartet X.Y, z. B. 3.1)", file=sys.stderr)
        neu = TITLE_RE.sub(lambda m: f"{m.group(1)}{ohne_suffix(m.group(2).strip())} · v{v}{m.group(3)}", neu, count=1)
        if SPAN_RE.search(neu):
            neu = SPAN_RE.sub(lambda m: f"{m.group(1)}v{v}{m.group(2)}", neu)
        else:
            print(f'WARNUNG: {rel} zeigt die Version nicht sichtbar an (<span class="version-nr"> in der Kopfzeile fehlt)', file=sys.stderr)
        if neu != txt:
            f.write_text(neu, encoding="utf-8")
        versionen[rel.as_posix()] = v
    return versionen
