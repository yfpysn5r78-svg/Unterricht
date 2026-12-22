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
FAECHER = [("gesellschaftslehre", "Gesellschaftslehre"), ("geschichte", "Geschichte"), ("wirtschaft", "Wirtschaft"), ("sozialwissenschaft", "Sozialwissenschaft"), ("referendariat", "Referendariat"), ("testumgebung", "Testumgebung"), ("4-friends", "4 Friends")]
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
    return f'<div class="raeume"><small>Raum-Codes</small> {teile}</div>'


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


def datum_html(f: Path) -> str:
    d = DATUM.get(f.relative_to(ROOT).as_posix(), "")
    anzeige = f"{d[8:10]}.{d[5:7]}.{d[0:4]}" if len(d) == 10 else "–"
    return f'<span class="dat"><small>Geändert</small>{anzeige}</span>'


def eintrag(f: Path) -> str:
    """Eine Zeile der Übersicht; data-* für Sortieren und Umbenennen im Browser."""
    rel = f.relative_to(ROOT).as_posix()
    href = urllib.parse.quote(rel)
    t = titel(f)
    return (f'<li class="eintrag" data-pfad="{html.escape(rel)}" data-titel="{html.escape(t)}" data-datum="{DATUM.get(rel, "")}">'
            f'<div class="zeile"><a href="{href}">{html.escape(t)}</a>'
            f'<button type="button" class="umb" title="Umbenennen" aria-label="Umbenennen" onclick="umbenennen(this)">✎</button>'
            f'<button type="button" class="qr" data-qr="{qr_png(f)}" onclick="kopiereQR(this)">QR kopieren</button>'
            f'{hz_html(f)}{pw_html(f)}{version_html(f)}{datum_html(f)}</div>{raum_html(f)}</li>')


def liste(dateien: list[Path]) -> str:
    """Liste mit Kopfzeile zum Sortieren (Name / Geändert); Standard: neueste oben."""
    dateien = sorted(dateien, key=lambda f: (DATUM.get(f.relative_to(ROOT).as_posix(), ""), titel(f).lower()), reverse=True)
    return ('<ul class="liste"><li class="kopfzeile"><button type="button" class="sort" data-sort="name" onclick="sortiere(this)">Name</button>'
            '<span class="luecke"></span><button type="button" class="sort" data-sort="datum" onclick="sortiere(this)">Geändert</button></li>\n'
            + "\n".join(eintrag(f) for f in dateien) + "</ul>")


def sortkey(name: str):
    return (0, int(name)) if name.isdigit() else (1, name)


# Letztes Änderungsdatum je Seite (werkzeuge/aenderungen.json)
import aenderungen
ALLE = [f for o, _ in FAECHER if (ROOT / o).is_dir() for f in sorted((ROOT / o).rglob("*.html"))]
DATUM = aenderungen.alle(ROOT, ALLE)

blocks = []
for ordner, fach in FAECHER:
    fdir = ROOT / ordner
    if not fdir.is_dir():
        continue
    jahrgaenge = []
    lose = sorted(fdir.glob("*.html"))
    if lose:
        jahrgaenge.append(liste(lose))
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
            teile.append(f'<div class="thema">{html.escape(th)}</div>' + liste(themen[th]))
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
  .wrap{{max-width:1080px;margin:0 auto;padding:24px 18px 60px}}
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
  details.fach .zeile>a{{border-left:6px solid var(--fc)}}
  details.fach .zeile>a:after{{color:var(--fc)}}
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
  li.eintrag{{margin:6px 0}}
  .zeile{{display:flex;gap:8px;align-items:stretch}}
  .zeile>a{{flex:1;min-width:0;display:block;padding:10px 14px;margin:0;border:2px solid var(--fg);border-radius:10px;color:var(--fg);text-decoration:none;font-weight:600;background:var(--card)}}
  .zeile>a:active,.zeile>a:hover{{background:var(--hover)}}
  .zeile>a:after{{content:" →";color:var(--leise)}}
  button.qr{{flex:none;font:inherit;font-size:15px;font-weight:700;padding:0 14px;border:2px solid var(--btnbg);border-radius:10px;background:var(--btnbg);color:var(--btnfg);cursor:pointer;min-width:112px;box-sizing:border-box}}
  button.qr.ok{{background:var(--card);color:var(--fg)}}
  .pw{{flex:none;box-sizing:border-box;width:112px;display:flex;flex-direction:column;justify-content:center;padding:4px 12px;border:2px dashed var(--strich);border-radius:10px;font-weight:700;font-size:16px;line-height:1.2}}
  .ver{{flex:none;box-sizing:border-box;width:76px;display:flex;flex-direction:column;justify-content:center;padding:4px 10px;border:2px solid var(--strich);border-radius:10px;font-weight:700;font-size:16px;line-height:1.2}}
  .hz{{flex:none;box-sizing:border-box;width:128px;display:flex;flex-direction:column;justify-content:center;gap:2px;padding:4px 10px;border:2px solid var(--strich);border-radius:10px;font-size:14px;line-height:1.2}}
  .hz small{{font-size:12px;font-weight:600;color:var(--leise);text-transform:uppercase;letter-spacing:.03em}}
  .hz a{{border:none;padding:0;margin:0;background:none;font-weight:700;display:inline;flex:none;color:var(--fg)}}
  .hz a:after{{content:" ↗"}}
  .hz button{{font:inherit;font-size:13px;font-weight:600;padding:0;border:none;background:none;color:var(--fg);text-decoration:underline;cursor:pointer;text-align:left}}
  .ver small{{font-size:12px;font-weight:600;color:var(--leise);text-transform:uppercase;letter-spacing:.03em}}
  .raeume{{display:block;margin:4px 0 10px;padding:6px 14px;border:2px dashed var(--strich);border-radius:10px;font-size:16px;color:var(--fg)}}
  .raeume small{{font-size:12px;font-weight:600;color:var(--leise);text-transform:uppercase;letter-spacing:.03em;margin-right:4px}}
  .leer{{color:var(--leise);margin:8px 0 2px}}
  .pw small{{font-size:12px;font-weight:600;color:var(--leise);text-transform:uppercase;letter-spacing:.03em}}
  .dat{{flex:none;box-sizing:border-box;width:112px;display:flex;flex-direction:column;justify-content:center;padding:4px 10px;border:2px solid var(--strich);border-radius:10px;font-weight:700;font-size:16px;line-height:1.2}}
  .dat small{{font-size:12px;font-weight:600;color:var(--leise);text-transform:uppercase;letter-spacing:.03em}}
  button.umb{{flex:none;width:40px;font:inherit;font-size:18px;padding:0;border:2px dashed var(--strich);border-radius:10px;background:var(--card);color:var(--fg);cursor:pointer}}
  button.umb:hover{{background:var(--hover)}}
  .zeile>input.name{{flex:1;min-width:0;font:inherit;font-weight:600;padding:8px 12px;border:3px solid var(--fc,var(--fg));border-radius:10px;background:var(--card);color:var(--fg)}}
  .zeile>a.neu{{font-style:italic}}
  li.kopfzeile{{display:flex;align-items:center;gap:8px;margin:2px 0 0;font-size:13px}}
  li.kopfzeile .luecke{{flex:1}}
  button.sort{{font:inherit;font-size:13px;font-weight:700;text-transform:uppercase;letter-spacing:.03em;color:var(--leise);background:none;border:none;padding:2px 4px;cursor:pointer}}
  button.sort:hover{{color:var(--fg);text-decoration:underline}}
  button.sort.aktiv{{color:var(--fg)}}
  button.sort.aktiv:after{{content:" ▼"}}
  button.sort.aktiv.auf:after{{content:" ▲"}}
  button.sort[data-sort="datum"]{{width:112px;text-align:left;padding-left:12px;white-space:nowrap}}
  #dlg{{position:fixed;inset:0;background:rgba(0,0,0,.45);display:none;align-items:center;justify-content:center;z-index:9}}
  #dlg.auf{{display:flex}}
  #dlg>div{{background:var(--card);color:var(--fg);border:2px solid var(--fg);border-radius:14px;padding:20px 22px;width:min(420px,90vw)}}
  #dlg h4{{margin:0 0 8px;font-size:20px}}
  #dlg p{{margin:0 0 12px;font-size:15px;color:var(--leise)}}
  #dlg input[type=password]{{width:100%;box-sizing:border-box;font:inherit;padding:8px 10px;border:2px solid var(--fg);border-radius:8px;background:var(--card);color:var(--fg)}}
  #dlg label{{display:block;font-size:15px;margin:10px 0 14px}}
  #dlg .knoepfe{{display:flex;gap:8px;justify-content:flex-end}}
  #dlg button{{font:inherit;font-size:15px;font-weight:700;padding:8px 14px;border:2px solid var(--fg);border-radius:10px;background:var(--card);color:var(--fg);cursor:pointer}}
  #dlg button.haupt{{background:var(--btnbg);color:var(--btnfg)}}
  #dlg .fehl{{color:#c92a2a;font-weight:700;min-height:1.2em;margin:-6px 0 8px;font-size:15px}}
  #meldung{{position:fixed;left:50%;bottom:20px;transform:translateX(-50%);background:var(--btnbg);color:var(--btnfg);padding:10px 18px;border-radius:10px;font-weight:700;font-size:15px;display:none;z-index:10;max-width:90vw}}
  @media(max-width:700px){{.zeile{{flex-wrap:wrap}} .zeile>a,.zeile>input.name{{flex-basis:calc(100% - 48px)}} .pw{{flex:1}} .ver{{flex:none}} .hz{{flex:1}} .dat{{flex:none}} button.sort[data-sort="datum"]{{width:auto}}}}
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
<div id="dlg" role="dialog" aria-modal="true" aria-labelledby="dlgT"><div>
  <h4 id="dlgT">Lehrer-Code</h4>
  <p>Zum Umbenennen einmal den Lehrer-Code eingeben (derselbe wie in der Live-Ansicht).</p>
  <input type="password" id="dlgCode" autocomplete="current-password">
  <label><input type="checkbox" id="dlgMerken" checked> auf diesem Gerät merken</label>
  <div class="fehl" id="dlgFehl"></div>
  <div class="knoepfe"><button type="button" id="dlgAbb">Abbrechen</button><button type="button" class="haupt" id="dlgOk">Speichern</button></div>
</div></div>
<div id="meldung" role="status"></div>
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

/* ---------- Sortieren (wie im Explorer: Klick auf „Name“ oder „Geändert“, erneuter Klick dreht um) ---------- */
var SORT = {{feld: "datum", auf: false}};
try {{ var s = JSON.parse(lade("index-sort") || "null"); if (s && (s.feld === "name" || s.feld === "datum")) SORT = s; }} catch(e) {{}}
function nameVon(li){{ return li.querySelector(".zeile>a").textContent; }}
function ordneListen(){{
  document.querySelectorAll("ul.liste").forEach(function(ul){{
    var e = Array.prototype.slice.call(ul.querySelectorAll(":scope>li.eintrag"));
    e.sort(function(a, b){{
      var r = SORT.feld === "name"
        ? nameVon(a).localeCompare(nameVon(b), "de", {{numeric: true, sensitivity: "base"}})
        : (a.dataset.datum || "").localeCompare(b.dataset.datum || "") || nameVon(a).localeCompare(nameVon(b), "de");
      return SORT.auf ? r : -r;
    }});
    e.forEach(function(li){{ ul.appendChild(li); }});
  }});
  document.querySelectorAll("button.sort").forEach(function(b){{
    b.classList.toggle("aktiv", b.dataset.sort === SORT.feld);
    b.classList.toggle("auf", b.dataset.sort === SORT.feld && SORT.auf);
  }});
}}
function sortiere(btn){{
  var f = btn.dataset.sort;
  if (SORT.feld === f) SORT.auf = !SORT.auf; else SORT = {{feld: f, auf: f === "name"}};
  speichere("index-sort", JSON.stringify(SORT)); ordneListen();
}}
ordneListen();

/* ---------- Umbenennen: Namen liegen auf dem Hetzner-Server (api/?a=titel_*) ----------
   Die Übersicht zeigt neue Namen sofort; der Seitentitel in der Datei wird automatisch
   übernommen (GitHub Action „Titel übernehmen“, stündlich). */
var API = location.hostname === "mued-edu.de" ? "/api/" : "{HETZNER}api/";
function meldung(t){{ var m = document.getElementById("meldung"); m.textContent = t; m.style.display = "block";
  clearTimeout(meldung.z); meldung.z = setTimeout(function(){{ m.style.display = "none"; }}, 3500); }}
function zeigeName(li, name){{
  var a = li.querySelector(".zeile>a"), neu = name && name !== li.dataset.titel;
  a.textContent = neu ? name : li.dataset.titel;
  a.classList.toggle("neu", !!neu);
  a.title = neu ? "Neuer Name – wird in die Seite übernommen (bisher: " + li.dataset.titel + ")" : "";
}}
fetch(API + "?a=titel_liste", {{cache: "no-store"}}).then(function(r){{ return r.json(); }}).then(function(d){{
  var t = (d && d.titel) || {{}};
  document.querySelectorAll("li.eintrag").forEach(function(li){{ if (t[li.dataset.pfad]) zeigeName(li, t[li.dataset.pfad]); }});
  ordneListen();
}}).catch(function(){{}});
function codeLaden(){{ try {{ return localStorage.getItem("lslive-code") || sessionStorage.getItem("lslive-code") || ""; }} catch(e) {{ return ""; }} }}
function codeSpeichern(c, dauerhaft){{ try {{ sessionStorage.setItem("lslive-code", c); if (dauerhaft) localStorage.setItem("lslive-code", c); }} catch(e) {{}} }}
function codeVergessen(){{ try {{ localStorage.removeItem("lslive-code"); sessionStorage.removeItem("lslive-code"); }} catch(e) {{}} }}
function frageCode(fehltext){{
  return new Promise(function(fertig){{
    var d = document.getElementById("dlg"), inp = document.getElementById("dlgCode");
    document.getElementById("dlgFehl").textContent = fehltext || "";
    inp.value = ""; d.classList.add("auf"); inp.focus();
    function zu(w){{ d.classList.remove("auf"); document.getElementById("dlgOk").onclick = null;
      document.getElementById("dlgAbb").onclick = null; inp.onkeydown = null; fertig(w); }}
    document.getElementById("dlgOk").onclick = function(){{ var c = inp.value.trim(); if (!c) return;
      codeSpeichern(c, document.getElementById("dlgMerken").checked); zu(c); }};
    document.getElementById("dlgAbb").onclick = function(){{ zu(null); }};
    inp.onkeydown = function(e){{ if (e.key === "Enter") document.getElementById("dlgOk").click(); if (e.key === "Escape") zu(null); }};
  }});
}}
async function speichereName(pfad, name){{
  var code = codeLaden() || await frageCode();
  for (var versuch = 0; versuch < 3 && code; versuch++) {{
    var r = await fetch(API + "?a=titel_setzen", {{method: "POST", headers: {{"Content-Type": "application/json", "X-Lehrer-Code": code}},
      body: JSON.stringify({{pfad: pfad, titel: name}})}});
    if (r.status === 403) {{ codeVergessen(); code = await frageCode("Der Code stimmt nicht."); continue; }}
    var d = await r.json().catch(function(){{ return {{}}; }});
    if (!r.ok || !d.ok) throw new Error(d.fehler || ("Fehler " + r.status));
    return true;
  }}
  return false;
}}
function umbenennen(btn){{
  var li = btn.closest("li.eintrag"), zeile = li.querySelector(".zeile"), a = zeile.querySelector("a");
  if (zeile.querySelector("input.name")) return;
  var inp = document.createElement("input");
  inp.className = "name"; inp.value = a.textContent; inp.maxLength = 120;
  a.style.display = "none"; zeile.insertBefore(inp, a); inp.focus(); inp.select();
  var fertig = false;
  function ende(){{ fertig = true; inp.remove(); a.style.display = ""; }}
  async function los(){{
    if (fertig) return;
    var name = inp.value.replace(/\\s+/g, " ").trim(), alt = a.textContent;
    if (!name || name === alt) {{ ende(); return; }}
    fertig = true; inp.disabled = true;
    try {{
      if (await speichereName(li.dataset.pfad, name === li.dataset.titel ? "" : name)) {{
        ende(); zeigeName(li, name); ordneListen(); meldung("✓ Umbenannt – der Seitentitel wird automatisch übernommen.");
      }} else {{ ende(); }}
    }} catch(e) {{ ende(); meldung("Nicht gespeichert: " + e.message); }}
  }}
  inp.addEventListener("keydown", function(e){{ if (e.key === "Enter") los(); if (e.key === "Escape") ende(); }});
  inp.addEventListener("blur", function(){{ setTimeout(function(){{ if (!document.getElementById("dlg").classList.contains("auf")) los(); }}, 150); }});
}}
</script>
</body>
</html>
"""
(ROOT / "index.html").write_text(seite, encoding="utf-8")
print("index.html aktualisiert")
