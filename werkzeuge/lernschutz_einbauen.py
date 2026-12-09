#!/usr/bin/env python3
"""Setzt werkzeuge/lernschutz.js in jede HTML-Lernseite ein (vor </head>) bzw. ersetzt die alte Fassung.
Wird von build_index.py aufgerufen. Meldet Seiten ohne Lernschutz.einrichten(...)."""
import re
import sys
from pathlib import Path

START, ENDE = "<!-- LERNSCHUTZ:START (automatisch, nicht bearbeiten) -->", "<!-- LERNSCHUTZ:ENDE -->"
BLOCK_RE = re.compile(re.escape(START) + r".*?" + re.escape(ENDE), re.S)


def alle(root: Path) -> list[str]:
    js = (root / "werkzeuge" / "lernschutz.js").read_text(encoding="utf-8")
    block = f'{START}\n<script id="lernschutz">\n{js}</script>\n{ENDE}'
    ohne = []
    for f in sorted(root.rglob("*.html")):
        rel = f.relative_to(root)
        if rel.parts[0] in (".git", "qr", "werkzeuge", "4-friends") or rel.as_posix() == "index.html":
            continue
        txt = f.read_text(encoding="utf-8")
        if BLOCK_RE.search(txt):
            neu = BLOCK_RE.sub(lambda _: block, txt, count=1)
        else:
            i = txt.lower().find("</head>")
            if i < 0:
                print(f"WARNUNG: kein </head> in {rel}", file=sys.stderr)
                continue
            neu = txt[:i] + block + "\n" + txt[i:]
        if neu != txt:
            f.write_text(neu, encoding="utf-8")
        if "Lernschutz.einrichten(" not in BLOCK_RE.sub("", neu):
            ohne.append(rel.as_posix())
    for p in ohne:
        print(f"WARNUNG: {p} hat keine Lernschutz-Konfiguration (Lernschutz.einrichten fehlt)", file=sys.stderr)
    return ohne


if __name__ == "__main__":
    alle(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent)
