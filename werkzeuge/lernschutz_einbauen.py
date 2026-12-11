#!/usr/bin/env python3
"""Setzt werkzeuge/lernschutz.js in jede HTML-Lernseite ein (vor </head>) bzw. ersetzt die alte Fassung.
Wird von build_index.py aufgerufen. Meldet Seiten ohne Lernschutz.einrichten(...)."""
import re
import sys
from pathlib import Path

START, ENDE = "<!-- LERNSCHUTZ:START (automatisch, nicht bearbeiten) -->", "<!-- LERNSCHUTZ:ENDE -->"
BLOCK_RE = re.compile(re.escape(START) + r".*?" + re.escape(ENDE), re.S)
# Lernstand (Tracking + QR-Code): nur in Seiten, die Lernstand.einrichten(...) aufrufen
LS_START, LS_ENDE = "<!-- LERNSTAND:START (automatisch, nicht bearbeiten) -->", "<!-- LERNSTAND:ENDE -->"
LS_RE = re.compile(re.escape(LS_START) + r".*?" + re.escape(LS_ENDE), re.S)


AUS_RE = re.compile(r'<meta\s+name="lernschutz"\s+content="aus"\s*/?>', re.I)


def alle(root: Path) -> list[str]:
    js = (root / "werkzeuge" / "lernschutz.js").read_text(encoding="utf-8")
    block = f'{START}\n<script id="lernschutz">\n{js}</script>\n{ENDE}'
    ls_js = (root / "werkzeuge" / "lernstand.js").read_text(encoding="utf-8")
    ls_block = f'{LS_START}\n<script id="lernstand">\n{ls_js}</script>\n{LS_ENDE}'
    ohne = []
    for f in sorted(root.rglob("*.html")):
        rel = f.relative_to(root)
        if rel.parts[0] in (".git", "qr", "werkzeuge", "4-friends") or rel.as_posix() == "index.html":
            continue
        txt = f.read_text(encoding="utf-8")
        if AUS_RE.search(txt):  # <meta name="lernschutz" content="aus">: Werkzeug ohne Aufgaben
            neu = LS_RE.sub("", BLOCK_RE.sub("", txt)) if "Lernstand.einrichten(" not in txt else BLOCK_RE.sub("", txt)
            if neu != txt:
                f.write_text(neu, encoding="utf-8")
            continue
        if BLOCK_RE.search(txt):
            neu = BLOCK_RE.sub(lambda _: block, txt, count=1)
        else:
            i = txt.lower().find("</head>")
            if i < 0:
                print(f"WARNUNG: kein </head> in {rel}", file=sys.stderr)
                continue
            neu = txt[:i] + block + "\n" + txt[i:]
        if "Lernstand.einrichten(" in LS_RE.sub("", neu):
            if LS_RE.search(neu):
                neu = LS_RE.sub(lambda _: ls_block, neu, count=1)
            else:
                i = neu.lower().find("</head>")
                neu = neu[:i] + ls_block + "\n" + neu[i:]
        else:
            neu = LS_RE.sub("", neu)
        if neu != txt:
            f.write_text(neu, encoding="utf-8")
        if "Lernschutz.einrichten(" not in BLOCK_RE.sub("", neu):
            ohne.append(rel.as_posix())
    for p in ohne:
        print(f"WARNUNG: {p} hat keine Lernschutz-Konfiguration (Lernschutz.einrichten fehlt)", file=sys.stderr)
    return ohne


if __name__ == "__main__":
    alle(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent)
