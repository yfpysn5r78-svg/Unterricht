#!/usr/bin/env python3
"""Erzeugt index.html mit Links zu allen HTML-Seiten im Repository."""
import html, re, sys, urllib.parse
import json
import qrcode
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent

# Lernschutz (20-s-Sperre, Rate-Erkennung) in alle Lernseiten einsetzen bzw. aktualisieren
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lernschutz_einbauen
lernschutz_einbauen.alle(ROOT)
BASE = "https://yfpysn5r78-svg.github.io/Unterricht/"
FAECHER = [("geschichte", "Geschichte"), ("sozialwissenschaft", "Sozialwissenschaft"), ("wirtschaft", "Wirtschaft"), ("testumgebung", "Testumgebung"), ("4-friends", "4 Friends")]
IMMER_ZEIGEN = {"4-friends"}  # auch ohne Seiten in der Übersicht anzeigen


PW_DATEI = ROOT / "werkzeuge" / "passwoerter.json"
PW = json.loads(PW_DATEI.read_text(encoding="utf-8")) if PW_DATEI.exists() else {}


def pw_html(f: Path) -> str:
    pw = PW.get(f.relative_to(ROOT).as_posix(), "–") or "\u00a0"
    return f'<span class="pw"><small>Passwort</small>{html.escape(pw)}</span>'


RAUM_DATEI = ROOT / "werkzeuge" / "raumcodes.json"
RAUM = json.loads(RAUM_DATEI.read_text(encoding="utf-8")) if RAUM_DATEI.exists() else {}


def raum_html(f: Path) -> str:
    """Zusatzzeile mit Raum-Codes (z. B. Akteursräume), falls in raumcodes.json eingetragen."""
    codes = RAUM.get(f.relative_to(ROOT).as_posix())
    if not codes:
        return ""
    teile = " · ".join(f'{html.escape(n)} <b>{html.escape(c)}</b>' for n, c in codes.items())
    return f'<li class="raeume"><small>Raum-Codes</small> {teile}</li>'


def titel(p: Path) -> str:
    m = re.search(r"<title>(.*?)</title>", p.read_text(encoding="utf-8", errors="ignore"), re.S | re.I)
    return html.unescape(m.group(1).strip()) if m else p.stem.replace("_", " ").replace("-", " ")


def thema(name: str) -> str:
    return " ".join(w[:1].upper() + w[1:] for w in name.replace("_", "-").split("-"))


def qr_png(f: Path) -> str:
    rel = f.relative_to(ROOT).with_suffix(".png").as_posix()
    ziel = ROOT / "qr" / rel
    ziel.parent.mkdir(parents=True, exist_ok=True)
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=16, border=4)
    q.add_data(BASE + urllib.parse.quote(f.relative_to(ROOT).as_posix()))
    q.make(fit=True)
    q.make_image(fill_color="black", back_color="white").save(ziel)
    return urllib.parse.quote("qr/" + rel)


def sortkey(name: str):
    return (0, int(name)) if name.isdigit() else (1, name)


blocks = []
for ordner, fach in FAECHER:
    fdir = ROOT / ordner
    if not fdir.is_dir():
        continue
    jahrgaenge = []
    lose = sorted(fdir.glob("*.html"))
    if lose:
        teile = ["<ul>"]
        for f in lose:
            href = urllib.parse.quote(f.relative_to(ROOT).as_posix())
            teile.append(f'<li><a href="{href}">{html.escape(titel(f))}</a>'
                         f'<button type="button" class="qr" data-qr="{qr_png(f)}" onclick="kopiereQR(this)">QR kopieren</button>{pw_html(f)}</li>' + raum_html(f))
        teile.append("</ul>")
        jahrgaenge.append("\n".join(teile))
    for jdir in sorted((d for d in fdir.iterdir() if d.is_dir()), key=lambda d: sortkey(d.name)):
        themen = {}
        for f in sorted(jdir.rglob("*.html")):
            rel = f.relative_to(jdir)
            key = thema(rel.parts[0]) if len(rel.parts) > 1 else "Allgemein"
            themen.setdefault(key, []).append(f)
        if not themen:
            continue
        teile = [f'<h3>{"Jahrgang " + jdir.name if jdir.name.isdigit() else html.escape(thema(jdir.name))}</h3>']
        for th in sorted(themen):
            teile.append(f'<div class="thema">{html.escape(th)}</div><ul>')
            for f in themen[th]:
                href = urllib.parse.quote(f.relative_to(ROOT).as_posix())
                qr = qr_png(f)
                teile.append(f'<li><a href="{href}">{html.escape(titel(f))}</a>'
                             f'<button type="button" class="qr" data-qr="{qr}" onclick="kopiereQR(this)">QR kopieren</button>{pw_html(f)}</li>' + raum_html(f))
            teile.append("</ul>")
        jahrgaenge.append("\n".join(teile))
    if not jahrgaenge and ordner in IMMER_ZEIGEN:
        jahrgaenge.append('<p class="leer">Noch keine Seiten.</p>')
    if jahrgaenge:
        blocks.append(f'<section><h2>{fach}</h2>\n' + "\n".join(jahrgaenge) + "</section>")

seite = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Unterricht – Übersicht</title>
<style>
  body{{margin:0;background:#f5f6f8;color:#1f2933;font-family:-apple-system,"Helvetica Neue",Arial,sans-serif;font-size:18px;line-height:1.4}}
  .wrap{{max-width:820px;margin:0 auto;padding:24px 18px 60px}}
  h1{{font-size:30px;margin:0 0 20px}}
  section{{background:#fff;border:1px solid #cbd2d9;border-radius:14px;padding:16px 22px;margin-bottom:18px}}
  h2{{font-size:24px;margin:0 0 6px;padding-bottom:6px;border-bottom:3px solid #1f2933}}
  h3{{font-size:19px;margin:16px 0 4px}}
  .thema{{font-size:15px;font-weight:700;color:#52606d;text-transform:uppercase;letter-spacing:.03em;margin:8px 0 2px}}
  ul{{list-style:none;margin:0;padding:0}}
  li{{display:flex;gap:8px;align-items:stretch;margin:6px 0}}
  li a{{flex:1;display:block;padding:10px 14px;margin:0;border:2px solid #1f2933;border-radius:10px;color:#1f2933;text-decoration:none;font-weight:600;background:#fff}}
  li a:active,li a:hover{{background:#e4e7eb}}
  li a:after{{content:" →";color:#52606d}}
  button.qr{{flex:none;font:inherit;font-size:15px;font-weight:700;padding:0 14px;border:2px solid #1f2933;border-radius:10px;background:#1f2933;color:#fff;cursor:pointer;min-width:130px}}
  button.qr.ok{{background:#fff;color:#1f2933}}
  .pw{{flex:none;width:150px;display:flex;flex-direction:column;justify-content:center;padding:4px 12px;border:2px dashed #9aa5b1;border-radius:10px;font-weight:700;font-size:16px;line-height:1.2}}
  li.raeume{{display:block;margin:-2px 0 10px;padding:6px 14px;border:2px dashed #9aa5b1;border-radius:10px;font-size:16px;color:#1f2933}}
  li.raeume small{{font-size:12px;font-weight:600;color:#52606d;text-transform:uppercase;letter-spacing:.03em;margin-right:4px}}
  .leer{{color:#52606d;margin:8px 0 2px}}
  .pw small{{font-size:12px;font-weight:600;color:#52606d;text-transform:uppercase;letter-spacing:.03em}}
  @media(max-width:600px){{li{{flex-wrap:wrap}} li a{{flex-basis:100%}} .pw{{flex:1}}}}
</style>
</head>
<body>
<div class="wrap">
<h1>Unterricht – Übersicht</h1>
{chr(10).join(blocks) or "<p>Noch keine Seiten vorhanden.</p>"}
</div>
<script>
function kopiereQR(btn){{
  var url = btn.dataset.qr;
  function melde(t){{ btn.textContent = t; btn.classList.add("ok");
    setTimeout(function(){{ btn.textContent = "QR kopieren"; btn.classList.remove("ok"); }}, 2500); }}
  try {{
    var item = new ClipboardItem({{"image/png": fetch(url).then(function(r){{ return r.blob(); }})}});
    navigator.clipboard.write([item]).then(function(){{ melde("✓ kopiert"); }},
      function(){{ window.open(url, "_blank"); melde("Bild geöffnet"); }});
  }} catch(e) {{ window.open(url, "_blank"); melde("Bild geöffnet"); }}
}}
</script>
</body>
</html>
"""
(ROOT / "index.html").write_text(seite, encoding="utf-8")
print("index.html aktualisiert")
