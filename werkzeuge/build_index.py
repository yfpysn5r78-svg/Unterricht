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
# Versionsnummer (Meta-Tag) in <title> und Kopfzeile abgleichen
import version_einbauen
VERSION = version_einbauen.alle(ROOT)
BASE = "https://yfpysn5r78-svg.github.io/Unterricht/"
HETZNER = "https://mued-edu.de/"   # eigener Server (Hetzner); QR-Codes zeigen immer hierhin
FAECHER = [("gesellschaftslehre", "Gesellschaftslehre"), ("geschichte", "Geschichte"), ("wirtschaft", "Wirtschaft"), ("sozialwissenschaft", "Sozialwissenschaft"), ("testumgebung", "Testumgebung"), ("4-friends", "4 Friends")]
IMMER_ZEIGEN = {"gesellschaftslehre", "geschichte", "wirtschaft", "sozialwissenschaft", "4-friends"}  # auch ohne Seiten in der Übersicht anzeigen


PW_DATEI = ROOT / "werkzeuge" / "passwoerter.json"
PW = json.loads(PW_DATEI.read_text(encoding="utf-8")) if PW_DATEI.exists() else {}


def pw_html(f: Path) -> str:
    pw = PW.get(f.relative_to(ROOT).as_posix(), "–") or "\u00a0"
    return f'<span class="pw"><small>Passwort</small>{html.escape(pw)}</span>'


def hz_html(f: Path) -> str:
    url = HETZNER + urllib.parse.quote(f.relative_to(ROOT).as_posix())
    return (f'<span class="hz"><small>Hetzner</small><a href="{url}" target="_blank" rel="noopener">öffnen</a>'
            f'<button type="button" data-url="{url}" onclick="kopiereLink(this)">Link kopieren</button></span>')


def version_html(f: Path) -> str:
    v = VERSION.get(f.relative_to(ROOT).as_posix())
    return f'<span class="ver"><small>Version</small>{html.escape(v) if v else "–"}</span>'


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
    return version_einbauen.ohne_suffix(html.unescape(m.group(1).strip())) if m else p.stem.replace("_", " ").replace("-", " ")


def thema(name: str) -> str:
    return " ".join(w[:1].upper() + w[1:] for w in name.replace("_", "-").split("-"))


def qr_png(f: Path) -> str:
    rel = f.relative_to(ROOT).with_suffix(".png").as_posix()
    ziel = ROOT / "qr" / rel
    ziel.parent.mkdir(parents=True, exist_ok=True)
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=16, border=4)
    q.add_data(HETZNER + urllib.parse.quote(f.relative_to(ROOT).as_posix()))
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
                         f'<button type="button" class="qr" data-qr="{qr_png(f)}" onclick="kopiereQR(this)">QR kopieren</button>{hz_html(f)}{pw_html(f)}{version_html(f)}</li>' + raum_html(f))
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
        jid = f"{ordner}/{jdir.name}"
        teile = [f'<details class="jg" data-id="{html.escape(jid)}"><summary><h3>{"Jahrgang " + jdir.name if jdir.name.isdigit() else html.escape(thema(jdir.name))}</h3></summary>']
        for th in sorted(themen):
            teile.append(f'<div class="thema">{html.escape(th)}</div><ul>')
            for f in themen[th]:
                href = urllib.parse.quote(f.relative_to(ROOT).as_posix())
                qr = qr_png(f)
                teile.append(f'<li><a href="{href}">{html.escape(titel(f))}</a>'
                             f'<button type="button" class="qr" data-qr="{qr}" onclick="kopiereQR(this)">QR kopieren</button>{hz_html(f)}{pw_html(f)}{version_html(f)}</li>' + raum_html(f))
            teile.append("</ul>")
        teile.append("</details>")
        jahrgaenge.append("\n".join(teile))
    if not jahrgaenge and ordner in IMMER_ZEIGEN:
        jahrgaenge.append('<p class="leer">Noch keine Seiten.</p>')
    if jahrgaenge:
        blocks.append(f'<details class="fach f-{ordner}" data-id="{ordner}"><summary><h2>{fach}</h2></summary>\n' + "\n".join(jahrgaenge) + "</details>")

seite = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Unterricht – Übersicht</title>
<script>try{{if(localStorage.getItem("index-modus")==="dunkel")document.documentElement.classList.add("dunkel")}}catch(e){{}}</script>
<style>
  :root{{--bg:#f5f6f8;--fg:#1f2933;--card:#fff;--rand:#cbd2d9;--leise:#52606d;--hover:#e4e7eb;--strich:#9aa5b1;--btnbg:#1f2933;--btnfg:#fff}}
  html.dunkel{{--bg:#0f1419;--fg:#e4e7eb;--card:#1b232c;--rand:#3e4c59;--leise:#9aa5b1;--hover:#2a3540;--strich:#616e7c;--btnbg:#e4e7eb;--btnfg:#0f1419;color-scheme:dark}}
  body{{margin:0;background:var(--bg);color:var(--fg);font-family:-apple-system,"Helvetica Neue",Arial,sans-serif;font-size:18px;line-height:1.4}}
  .wrap{{max-width:820px;margin:0 auto;padding:24px 18px 60px}}
  .kopf{{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:0 0 20px}}
  h1{{font-size:30px;margin:0;flex:1}}
  .kopf button{{font:inherit;font-size:15px;font-weight:700;padding:8px 14px;border:2px solid var(--fg);border-radius:10px;background:var(--card);color:var(--fg);cursor:pointer}}
  details.fach{{background:var(--card);border:1px solid var(--rand);border-radius:14px;padding:12px 22px;margin-bottom:18px}}
  /* Fachfarben */
  details.fach{{--fc:var(--fg);--ft:transparent;border-left:8px solid var(--fc)}}
  details.f-gesellschaftslehre{{--fc:#2b8a3e;--ft:#ebfbee}}
  details.f-geschichte{{--fc:#d9480f;--ft:#fff4e6}}
  details.f-wirtschaft{{--fc:#1864ab;--ft:#e7f5ff}}
  details.f-sozialwissenschaft{{--fc:#6f42c1;--ft:#f3f0ff}}
  html.dunkel details.f-gesellschaftslehre{{--fc:#69db7c;--ft:#16301c}}
  html.dunkel details.f-geschichte{{--fc:#ff922b;--ft:#3a2414}}
  html.dunkel details.f-wirtschaft{{--fc:#4dabf7;--ft:#14283a}}
  html.dunkel details.f-sozialwissenschaft{{--fc:#b197fc;--ft:#2a2140}}
  details.fach>summary h2,details.fach>summary:before{{color:var(--fc)}}
  details.fach[open]>summary{{border-bottom-color:var(--fc)!important}}
  details.fach details.jg{{border-left:4px solid var(--fc);border-radius:8px;padding:2px 12px 6px;background:linear-gradient(90deg,var(--ft),transparent 60%)}}
  details.fach details.jg>summary h3,details.fach details.jg>summary:before{{color:var(--fc)}}
  details.fach .thema{{color:var(--fc)}}
  details.fach li>a{{border-left:6px solid var(--fc)}}
  details.fach li>a:after{{color:var(--fc)}}
  summary{{cursor:pointer;list-style:none;display:flex;align-items:center;gap:10px}}
  summary::-webkit-details-marker{{display:none}}
  summary:before{{content:"▸";flex:none;width:1em;color:var(--leise);transition:transform .15s}}
  details[open]>summary:before{{transform:rotate(90deg)}}
  h2{{font-size:24px;margin:0;flex:1}}
  details.fach[open]>summary{{padding-bottom:6px;border-bottom:3px solid var(--fg);margin-bottom:4px}}
  h3{{font-size:19px;margin:0}}
  details.jg{{margin:10px 0 4px}}
  details.jg>summary{{padding:4px 0}}
  details.jg[open]>summary{{margin-bottom:4px}}
  .thema{{font-size:15px;font-weight:700;color:var(--leise);text-transform:uppercase;letter-spacing:.03em;margin:8px 0 2px}}
  ul{{list-style:none;margin:0;padding:0}}
  li{{display:flex;gap:8px;align-items:stretch;margin:6px 0}}
  li>a{{flex:1;display:block;padding:10px 14px;margin:0;border:2px solid var(--fg);border-radius:10px;color:var(--fg);text-decoration:none;font-weight:600;background:var(--card)}}
  li>a:active,li>a:hover{{background:var(--hover)}}
  li>a:after{{content:" →";color:var(--leise)}}
  button.qr{{flex:none;font:inherit;font-size:15px;font-weight:700;padding:0 14px;border:2px solid var(--btnbg);border-radius:10px;background:var(--btnbg);color:var(--btnfg);cursor:pointer;min-width:130px}}
  button.qr.ok{{background:var(--card);color:var(--fg)}}
  .pw{{flex:none;width:150px;display:flex;flex-direction:column;justify-content:center;padding:4px 12px;border:2px dashed var(--strich);border-radius:10px;font-weight:700;font-size:16px;line-height:1.2}}
  .ver{{flex:none;width:82px;display:flex;flex-direction:column;justify-content:center;padding:4px 10px;border:2px solid var(--strich);border-radius:10px;font-weight:700;font-size:16px;line-height:1.2}}
  .hz{{flex:none;width:150px;display:flex;flex-direction:column;justify-content:center;gap:2px;padding:4px 10px;border:2px solid var(--strich);border-radius:10px;font-size:14px;line-height:1.2}}
  .hz small{{font-size:12px;font-weight:600;color:var(--leise);text-transform:uppercase;letter-spacing:.03em}}
  .hz a{{border:none;padding:0;margin:0;background:none;font-weight:700;display:inline;flex:none;color:var(--fg)}}
  .hz a:after{{content:" ↗"}}
  .hz button{{font:inherit;font-size:13px;font-weight:600;padding:0;border:none;background:none;color:var(--fg);text-decoration:underline;cursor:pointer;text-align:left}}
  .ver small{{font-size:12px;font-weight:600;color:var(--leise);text-transform:uppercase;letter-spacing:.03em}}
  li.raeume{{display:block;margin:-2px 0 10px;padding:6px 14px;border:2px dashed var(--strich);border-radius:10px;font-size:16px;color:var(--fg)}}
  li.raeume small{{font-size:12px;font-weight:600;color:var(--leise);text-transform:uppercase;letter-spacing:.03em;margin-right:4px}}
  .leer{{color:var(--leise);margin:8px 0 2px}}
  .pw small{{font-size:12px;font-weight:600;color:var(--leise);text-transform:uppercase;letter-spacing:.03em}}
  @media(max-width:600px){{li{{flex-wrap:wrap}} li>a{{flex-basis:100%}} .pw{{flex:1}} .ver{{flex:none}} .hz{{flex:1}}}}
</style>
</head>
<body>
<div class="wrap">
<div class="kopf"><h1>Unterricht – Übersicht</h1>
<button type="button" onclick="alleAuf(true)">Alle auf</button>
<button type="button" onclick="alleAuf(false)">Alle zu</button>
<button type="button" id="modus" onclick="wechsleModus()">🌙 Dunkel</button></div>
{chr(10).join(blocks) or "<p>Noch keine Seiten vorhanden.</p>"}
</div>
<script>
function speichere(k,v){{ try{{ localStorage.setItem(k,v); }}catch(e){{}} }}
function lade(k){{ try{{ return localStorage.getItem(k); }}catch(e){{ return null; }} }}
function zeigeModus(){{ document.getElementById("modus").textContent =
  document.documentElement.classList.contains("dunkel") ? "☀️ Hell" : "🌙 Dunkel"; }}
function wechsleModus(){{ var d = document.documentElement.classList.toggle("dunkel");
  speichere("index-modus", d ? "dunkel" : "hell"); zeigeModus(); }}
zeigeModus();
var offen = {{}};
try {{ offen = JSON.parse(lade("index-offen") || "{{}}") || {{}}; }} catch(e) {{ offen = {{}}; }}
var alle = document.querySelectorAll("details[data-id]");
alle.forEach(function(d){{
  if (offen[d.dataset.id]) d.open = true;
  d.addEventListener("toggle", function(){{
    if (d.open) offen[d.dataset.id] = 1; else delete offen[d.dataset.id];
    speichere("index-offen", JSON.stringify(offen));
  }});
}});
function alleAuf(auf){{ alle.forEach(function(d){{ d.open = auf; }}); }}
function kopiereLink(btn){{
  var url = btn.dataset.url;
  function melde(t){{ btn.textContent = t; setTimeout(function(){{ btn.textContent = "Link kopieren"; }}, 2500); }}
  if (navigator.clipboard) navigator.clipboard.writeText(url).then(function(){{ melde("✓ kopiert"); }}, function(){{ prompt("Link:", url); }});
  else prompt("Link:", url);
}}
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
