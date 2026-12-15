/* Lernstand – gemeinsamer Baustein für das Lernstands-Tracking mit QR-Code.
   Wird von werkzeuge/lernschutz_einbauen.py (läuft mit build_index.py) automatisch in jede Seite
   eingesetzt, die Lernstand.einrichten(...) aufruft. Nicht in den Seiten selbst bearbeiten, sondern nur hier.

   Datenschutz: Es werden KEINE Namen, Geräte- oder Netzdaten erfasst. Gespeichert wird nur im Browser
   (localStorage, Schlüssel „lernstand|<Pfad>“). Nichts wird gesendet. Am Ende zeigt die Seite ein
   kurzes Feedback und einen QR-Code mit den Bearbeitungsdaten (Raum, zufällige Kennung, Zeiten,
   Fehlversuche, gewählte falsche Antworten, Wahlen, Seite verlassen). Die Lehrkraft fotografiert den
   QR-Code am Gerät der SuS mit ihrem iPad ab (kein Upload).
   Auswertung: werkzeuge/lernstand_auswerten.py.

   Einbindung in einer Seite (am Ende, nach dem Seitenskript):
     Lernstand.einrichten({
       seite: "ak",                                   // Kürzel der Seite (steht im QR-Code)
      qr: false,                                     // optional: nur Rückmeldung, kein QR-Code
       aktiv: () => true,                             // optional: false, solange Start-/Code-Bildschirm offen
       aufgaben: [{ id: "c3", titel: "Verständnis-Check", bereich: "#c3", antworten: true }],
       katalog: () => ({ ... })                       // optional: Texte der Aufgaben für die Auswertung
     });
   Im Seitenskript:
     Lernstand.raum("gew")                 Raum/Gruppe setzen (Wechsel = Neubeginn der Daten)
     Lernstand.falsch("c3", "0", 2)        Aufgabe, Teilaufgabe, gewählte falsche Antwort (Index)
     Lernstand.richtig("c3", "0")          Teilaufgabe gelöst
     Lernstand.erledigt("c3")              Aufgabe vollständig gelöst
     Lernstand.wahl("los", "0-2")          Wahl der SuS (z. B. Glücksrad)
     Lernstand.lehrer()                    Lehrkraft-Modus (Daten werden markiert)
     Lernstand.zeigen(element)             Feedback + QR-Code in ein Element schreiben
     Lernstand.dialog()                    Feedback + QR-Code als Fenster
     Lernstand.zuruecksetzen()             beim Neustart der Seite
*/
(function () {
  "use strict";
  if (window.Lernstand) return;

  /* =================================================================
     QR-Code-Erzeuger (Byte-Modus, Fehlerkorrektur M, Version 1–40)
     ================================================================= */
  var QR = (function () {
    var ECC_M = [-1,10,16,26,18,24,16,18,22,22,26,30,22,22,24,24,28,28,26,26,26,26,28,28,28,28,28,28,28,28,28,28,28,28,28,28,28,28,28,28,28];
    var BLK_M = [-1,1,1,1,2,2,4,4,4,5,5,5,8,9,9,10,10,11,13,14,16,17,17,18,20,21,23,25,26,28,29,31,33,35,37,38,40,43,45,47,49];
    var FORMAT_M = 0;

    function rawModules(v) {
      var r = (16 * v + 128) * v + 64;
      if (v >= 2) { var n = Math.floor(v / 7) + 2; r -= (25 * n - 10) * n - 55; if (v >= 7) r -= 36; }
      return r;
    }
    function dataCodewords(v) { return Math.floor(rawModules(v) / 8) - ECC_M[v] * BLK_M[v]; }
    function mul(x, y) {
      var z = 0;
      for (var i = 7; i >= 0; i--) { z = (z << 1) ^ ((z >>> 7) * 0x11D); z ^= ((y >>> i) & 1) * x; }
      return z & 0xFF;
    }
    function divisor(deg) {
      var r = []; for (var i = 0; i < deg - 1; i++) r.push(0); r.push(1);
      var root = 1;
      for (i = 0; i < deg; i++) {
        for (var j = 0; j < r.length; j++) { r[j] = mul(r[j], root); if (j + 1 < r.length) r[j] ^= r[j + 1]; }
        root = mul(root, 2);
      }
      return r;
    }
    function remainder(data, div) {
      var r = div.map(function () { return 0; });
      data.forEach(function (b) {
        var f = b ^ r.shift(); r.push(0);
        div.forEach(function (c, i) { r[i] ^= mul(c, f); });
      });
      return r;
    }
    function alignPos(v, size) {
      if (v === 1) return [];
      var n = Math.floor(v / 7) + 2;
      var step = Math.floor((v * 8 + n * 3 + 5) / (n * 4 - 4)) * 2;
      var r = [6];
      for (var p = size - 7; r.length < n; p -= step) r.splice(1, 0, p);
      return r;
    }

    function erzeuge(text, maskeFest) {
      var bytes = Array.prototype.slice.call(new TextEncoder().encode(text));
      var v, cap;
      for (v = 1; v <= 40; v++) {
        cap = dataCodewords(v) * 8;
        if (4 + (v <= 9 ? 8 : 16) + bytes.length * 8 <= cap) break;
      }
      if (v > 40) throw new Error("Daten zu lang für einen QR-Code");
      /* Bitfolge */
      var bits = [];
      var put = function (val, len) { for (var i = len - 1; i >= 0; i--) bits.push((val >>> i) & 1); };
      put(4, 4); put(bytes.length, v <= 9 ? 8 : 16);
      bytes.forEach(function (b) { put(b, 8); });
      put(0, Math.min(4, cap - bits.length));
      put(0, (8 - bits.length % 8) % 8);
      var data = [];
      for (var i = 0; i < bits.length; i += 8) { var b = 0; for (var j = 0; j < 8; j++) b = (b << 1) | bits[i + j]; data.push(b); }
      for (var pad = 0xEC; data.length < cap / 8; pad ^= 0xEC ^ 0x11) data.push(pad);
      /* Fehlerkorrektur + Verschachtelung */
      var nb = BLK_M[v], el = ECC_M[v], raw = Math.floor(rawModules(v) / 8);
      var nShort = nb - raw % nb, shortLen = Math.floor(raw / nb), div = divisor(el);
      var blocks = [], k = 0;
      for (i = 0; i < nb; i++) {
        var dat = data.slice(k, k + shortLen - el + (i < nShort ? 0 : 1)); k += dat.length;
        var ecc = remainder(dat, div);
        if (i < nShort) dat.push(0);
        blocks.push(dat.concat(ecc));
      }
      var cw = [];
      for (i = 0; i < blocks[0].length; i++)
        for (j = 0; j < blocks.length; j++)
          if (i !== shortLen - el || j >= nShort) cw.push(blocks[j][i]);
      /* Matrix */
      var size = v * 4 + 17, M = [], F = [];
      for (i = 0; i < size; i++) { M.push(new Array(size).fill(false)); F.push(new Array(size).fill(false)); }
      var set = function (x, y, d) { M[y][x] = d; F[y][x] = true; };
      for (i = 0; i < size; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
      [[3, 3], [size - 4, 3], [3, size - 4]].forEach(function (c) {
        for (var dy = -4; dy <= 4; dy++) for (var dx = -4; dx <= 4; dx++) {
          var d = Math.max(Math.abs(dx), Math.abs(dy)), x = c[0] + dx, y = c[1] + dy;
          if (x >= 0 && x < size && y >= 0 && y < size) set(x, y, d !== 2 && d !== 4);
        }
      });
      var ap = alignPos(v, size), na = ap.length;
      for (i = 0; i < na; i++) for (j = 0; j < na; j++) {
        if ((i === 0 && j === 0) || (i === 0 && j === na - 1) || (i === na - 1 && j === 0)) continue;
        for (var dy2 = -2; dy2 <= 2; dy2++) for (var dx2 = -2; dx2 <= 2; dx2++)
          set(ap[i] + dx2, ap[j] + dy2, Math.max(Math.abs(dx2), Math.abs(dy2)) !== 1);
      }
      var formatBits = function (mask) {
        var d = (FORMAT_M << 3) | mask, r = d;
        for (var q = 0; q < 10; q++) r = (r << 1) ^ ((r >>> 9) * 0x537);
        var fb = ((d << 10) | r) ^ 0x5412, bit = function (n) { return ((fb >>> n) & 1) !== 0; };
        for (q = 0; q <= 5; q++) set(8, q, bit(q));
        set(8, 7, bit(6)); set(8, 8, bit(7)); set(7, 8, bit(8));
        for (q = 9; q < 15; q++) set(14 - q, 8, bit(q));
        for (q = 0; q < 8; q++) set(size - 1 - q, 8, bit(q));
        for (q = 8; q < 15; q++) set(8, size - 15 + q, bit(q));
        set(8, size - 8, true);
      };
      formatBits(0);
      if (v >= 7) {
        var r = v;
        for (i = 0; i < 12; i++) r = (r << 1) ^ ((r >>> 11) * 0x1F25);
        var vb = (v << 12) | r;
        for (i = 0; i < 18; i++) {
          var bt = ((vb >>> i) & 1) !== 0, a = size - 11 + i % 3, c2 = Math.floor(i / 3);
          set(a, c2, bt); set(c2, a, bt);
        }
      }
      /* Datenbits einsetzen */
      var n = 0;
      for (var right = size - 1; right >= 1; right -= 2) {
        if (right === 6) right = 5;
        for (var vert = 0; vert < size; vert++) for (j = 0; j < 2; j++) {
          var x = right - j, up = ((right + 1) & 2) === 0, y = up ? size - 1 - vert : vert;
          if (!F[y][x] && n < cw.length * 8) { M[y][x] = ((cw[n >>> 3] >>> (7 - (n & 7))) & 1) !== 0; n++; }
        }
      }
      var maske = function (m) {
        for (var y = 0; y < size; y++) for (var x = 0; x < size; x++) {
          var inv;
          switch (m) {
            case 0: inv = (x + y) % 2 === 0; break;
            case 1: inv = y % 2 === 0; break;
            case 2: inv = x % 3 === 0; break;
            case 3: inv = (x + y) % 3 === 0; break;
            case 4: inv = (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0; break;
            case 5: inv = x * y % 2 + x * y % 3 === 0; break;
            case 6: inv = (x * y % 2 + x * y % 3) % 2 === 0; break;
            default: inv = ((x + y) % 2 + x * y % 3) % 2 === 0;
          }
          if (!F[y][x] && inv) M[y][x] = !M[y][x];
        }
      };
      var strafe = function () {
        var p = 0, dark = 0, y, x, run, prev;
        for (y = 0; y < size; y++) {
          run = 0; prev = null;
          for (x = 0; x < size; x++) { if (M[y][x] === prev) { run++; if (run === 5) p += 3; else if (run > 5) p++; } else { prev = M[y][x]; run = 1; } if (M[y][x]) dark++; }
        }
        for (x = 0; x < size; x++) {
          run = 0; prev = null;
          for (y = 0; y < size; y++) { if (M[y][x] === prev) { run++; if (run === 5) p += 3; else if (run > 5) p++; } else { prev = M[y][x]; run = 1; } }
        }
        for (y = 0; y < size - 1; y++) for (x = 0; x < size - 1; x++) {
          var c = M[y][x]; if (c === M[y][x + 1] && c === M[y + 1][x] && c === M[y + 1][x + 1]) p += 3;
        }
        var tot = size * size;
        p += (Math.ceil(Math.abs(dark * 20 - tot * 10) / tot) - 1) * 10;
        return p;
      };
      var best = maskeFest, bestP = Infinity;
      if (best == null) {
        for (var m = 0; m < 8; m++) {
          maske(m); formatBits(m);
          var pp = strafe(); if (pp < bestP) { bestP = pp; best = m; }
          maske(m);
        }
      }
      maske(best); formatBits(best);
      return { version: v, maske: best, size: size, module: M };
    }
    function svg(text) {
      var q = erzeuge(text), rand = 4, s = q.size + 2 * rand, d = "";
      for (var y = 0; y < q.size; y++) for (var x = 0; x < q.size; x++)
        if (q.module[y][x]) d += "M" + (x + rand) + " " + (y + rand) + "h1v1h-1z";
      return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + s + " " + s + '" shape-rendering="crispEdges" role="img" aria-label="QR-Code mit deinen Ergebnissen">' +
        '<rect width="' + s + '" height="' + s + '" fill="#fff"/><path d="' + d + '" fill="#000"/></svg>';
    }
    return { erzeuge: erzeuge, svg: svg };
  })();

  /* =================================================================
     Speicher
     ================================================================= */
  var SPEICHER = "lernstand|" + location.pathname;
  var cfg = { seite: "x", aktiv: function () { return true; }, aufgaben: [], katalog: null, qr: true };
  var D = null;

  function neu(raum) {
    var sid = "", z = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    for (var i = 0; i < 4; i++) sid += z[Math.floor(Math.random() * z.length)];
    return { v: 1, sid: sid, t0: 0, tl: 0, raum: raum || "", lehrer: 0, a: {}, i: {}, w: {}, z: 0, r: 0, h: 0, hs: 0 };
  }
  function lade() {
    if (D) return D;
    try { D = JSON.parse(localStorage.getItem(SPEICHER)); } catch (e) { D = null; }
    if (!D || D.v !== 1) D = neu();
    return D;
  }
  function sichere() { try { localStorage.setItem(SPEICHER, JSON.stringify(D)); } catch (e) {} }
  function tick() { var d = lade(), t = Date.now(); if (!d.t0) d.t0 = t; d.tl = t; return d; }
  function aufg(id) { var d = lade(); return d.a[id] || (d.a[id] = {}); }
  function item(aufgabe, it) {
    var d = lade(), k = aufgabe + "-" + it;
    return d.i[k] || (d.i[k] = { f: 0, w: [], s: 0 });
  }
  function rein(s) { return String(s == null ? "" : s).replace(/[;,:=|\/_+\s]/g, "-").slice(0, 24); }

  /* =================================================================
     Sichtbarkeit: Zeit einer Aufgabe läuft ab dem ersten Erscheinen
     ================================================================= */
  function sichtbar(el) {
    if (!el || !el.isConnected || el.closest("[hidden],[inert],[aria-hidden='true']")) return false;
    var r = el.getBoundingClientRect();
    if (!r.width || !r.height) return false;
    var h = window.innerHeight || document.documentElement.clientHeight;
    return Math.min(r.bottom, h) - Math.max(r.top, 0) > Math.min(r.height, h) * 0.2;
  }
  function aktiv() { try { return cfg.aktiv() !== false; } catch (e) { return true; } }
  function pruefe() {
    if (!aktiv() || document.hidden) return;
    var neuGesehen = false;
    cfg.aufgaben.forEach(function (a) {
      if (!a.bereich) return;
      var x = aufg(a.id);
      if (!x.g && sichtbar(document.querySelector(a.bereich))) { tick(); x.g = Date.now(); neuGesehen = true; }
    });
    if (neuGesehen) sichere();
  }

  /* =================================================================
     QR-Inhalt (kompakt, Version „LS1“)
     LS1;seite;raum;kennung;flags;gesamtSek;aufgaben;teilaufgaben;wahlen;lernschutz
       aufgaben:      id.sek.fertig        (z. B. c3.184.1)
       teilaufgaben:  aufgabe/teil±fehler[_falsch_falsch]/teil±fehler…   (+ = gelöst, - = offen)
       wahlen:        name=wert
       lernschutz:    z<zu schnell>r<Rate-Warnungen>h<Seite verlassen>s<Sekunden außerhalb>
     ================================================================= */
  function sek(x, d) {
    if (!x || !x.g) return null;
    return Math.max(0, Math.round(((x.e || d.tl || x.g) - x.g) / 1000));
  }
  function code() {
    var d = lade();
    var aufgaben = cfg.aufgaben.map(function (a) {
      var x = d.a[a.id] || {}, s = sek(x, d);
      return a.id + "." + (s == null ? "-" : s) + "." + (x.e ? 1 : 0);
    }).join(",");
    var gruppen = {}, reihe = [];
    Object.keys(d.i).forEach(function (k) {
      var a = k.split("-")[0], n = k.slice(a.length + 1), x = d.i[k];
      if (!gruppen[a]) { gruppen[a] = []; reihe.push(a); }
      gruppen[a].push(n + (x.s ? "+" : "-") + x.f + (x.w.length ? "_" + x.w.join("_") : ""));
    });
    var teile = reihe.map(function (a) { return a + "/" + gruppen[a].join("/"); }).join(",");
    var wahlen = Object.keys(d.w).map(function (k) { return k + "=" + d.w[k]; }).join(",");
    var gesamt = d.t0 ? Math.round((d.tl - d.t0) / 1000) : 0;
    return ["LS1", rein(cfg.seite), rein(d.raum) || "-", d.sid, d.lehrer ? "L" : "S", gesamt,
      aufgaben, teile, wahlen, "z" + d.z + "r" + d.r + "h" + (d.h || 0) + "s" + Math.round((d.hs || 0) / 1000)].join(";");
  }

  /* =================================================================
     Feedback (Ampel je Aufgabe + drei Sätze)
     ================================================================= */
  var STUFEN = [
    { k: "gut", wort: "sicher", pos: 0 },
    { k: "mittel", wort: "teilweise sicher", pos: 1 },
    { k: "schwach", wort: "noch üben", pos: 2 }
  ];
  function auswertung() {
    var d = lade();
    return cfg.aufgaben.filter(function (a) { return a.antworten; }).map(function (a) {
      var x = d.a[a.id] || {}, teile = 0, fehler = 0, geloest = 0;
      Object.keys(d.i).forEach(function (k) {
        if (k.split("-")[0] !== a.id) return;
        teile++; fehler += d.i[k].f; if (d.i[k].s) geloest++;
      });
      var s = sek(x, d), quote = teile ? fehler / teile : 0, stufe = null;
      if (x.e || geloest) stufe = quote <= 0.2 ? STUFEN[0] : quote <= 0.6 ? STUFEN[1] : STUFEN[2];
      return { id: a.id, titel: a.titel, fertig: !!x.e, teile: teile, fehler: fehler, quote: quote,
        sek: s, proTeil: s != null && teile ? s / teile : null, stufe: stufe };
    });
  }
  function zeitText(s) {
    if (s == null) return "–";
    var m = Math.floor(s / 60), r = s % 60;
    return m ? m + " min " + (r < 10 ? "0" : "") + r + " s" : r + " s";
  }
  function esc(t) { return String(t).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function saetze(ae) {
    var fertig = ae.filter(function (x) { return x.fertig; });
    var out = [];
    var schnell = fertig.filter(function (x) { return x.proTeil != null; }).sort(function (a, b) { return a.proTeil - b.proTeil; });
    if (schnell.length >= 2) out.push(["⚡", "Zügig gearbeitet hast du bei <b>" + esc(schnell[0].titel) + "</b>."]);
    else if (schnell.length === 1) out.push(["⚡", "Für <b>" + esc(schnell[0].titel) + "</b> hast du " + zeitText(schnell[0].sek) + " gebraucht."]);
    var sicher = fertig.slice().sort(function (a, b) { return a.quote - b.quote; });
    if (sicher.length && sicher[0].quote <= 0.2) out.push(["🎯", "Besonders sicher warst du bei <b>" + esc(sicher[0].titel) + "</b>" + (sicher[0].fehler ? "." : ": ohne Fehlversuch.")]);
    else if (sicher.length) out.push(["🎯", "Am sichersten warst du bei <b>" + esc(sicher[0].titel) + "</b>."]);
    var schwach = ae.filter(function (x) { return x.stufe && x.stufe.k !== "gut"; }).sort(function (a, b) { return b.quote - a.quote; });
    var offen = ae.filter(function (x) { return !x.fertig; });
    if (schwach.length) out.push(["🔁", "Wiederhole noch einmal <b>" + esc(schwach[0].titel) + "</b>. Dort hattest du die meisten Fehlversuche."]);
    else if (offen.length) out.push(["🔁", "Noch nicht beendet: <b>" + offen.map(function (x) { return esc(x.titel); }).join(", ") + "</b>."]);
    else if (fertig.length) out.push(["🔁", "Du hast in allen Aufgaben sicher gearbeitet."]);
    return out;
  }
  function stil() {
    if (document.getElementById("lst-stil")) return;
    var s = document.createElement("style");
    s.id = "lst-stil";
    s.textContent =
      ".lst{background:#fff;color:#111;border:3px solid #111;border-radius:14px;padding:18px;font-family:system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;line-height:1.4;max-width:640px;margin:0 auto;text-align:left}" +
      ".lst h3{margin:0 0 10px;font-size:20px;color:#111}" +
      ".lst table{width:100%;border-collapse:collapse;font-size:15px;margin-bottom:12px}" +
      ".lst th,.lst td{border-bottom:1px solid #999;padding:6px 4px;text-align:left;vertical-align:middle;color:#111}" +
      ".lst th{font-size:13px;text-transform:uppercase;letter-spacing:.03em;border-bottom:2px solid #111}" +
      ".lst .lst-amp{display:inline-flex;gap:3px;vertical-align:middle;margin-right:6px}" +
      ".lst .lst-amp i{width:14px;height:14px;border-radius:50%;border:2px solid #111;display:inline-block}" +
      ".lst .lst-amp i.on.p0{background:#1f9d55}.lst .lst-amp i.on.p1{background:#e0a800}.lst .lst-amp i.on.p2{background:#d33}" +
      ".lst .lst-amp i.on{box-shadow:inset 0 0 0 1px #fff;border-width:3px}" +
      ".lst .lst-amp.leer i{border-style:dashed;border-color:#777}" +
      ".lst .lst-w{font-weight:700}" +
      ".lst ul{list-style:none;padding:0;margin:0 0 14px}.lst li{display:flex;gap:8px;margin:6px 0;font-size:16px}" +
      ".lst .lst-qr{border-top:2px dashed #111;padding-top:12px;text-align:center}" +
      ".lst .lst-qr svg{width:min(78vw,340px);height:auto;display:block;margin:8px auto;border:1px solid #111}" +
      ".lst .lst-ds{border:2px solid #111;border-radius:10px;padding:10px 12px;margin-top:12px;font-size:15px}.lst .lst-ds p{margin:4px 0;color:#111}.lst .lst-ds ul{margin:4px 0 6px}.lst .lst-ds li{display:block;margin:3px 0;font-size:15px}" +
      ".lst .lst-qr p{margin:4px 0;font-size:15px;color:#111}.lst .lst-qr .lst-kl{font-size:13px;color:#444}" +
      "#lst-pop{position:fixed;inset:0;z-index:2147482000;background:rgba(0,0,0,.6);overflow:auto;padding:16px}" +
      "#lst-pop .lst-zu{display:block;margin:12px auto 0;font:inherit;font-size:17px;font-weight:700;padding:10px 26px;border-radius:10px;border:2px solid #111;background:#111;color:#fff;cursor:pointer}";
    document.head.appendChild(s);
  }
  function html() {
    var d = lade(), ae = auswertung();
    var zeilen = ae.map(function (x) {
      var amp = '<span class="lst-amp' + (x.stufe ? "" : " leer") + '" aria-hidden="true">' + [0, 1, 2].map(function (p) {
        return '<i class="p' + p + (x.stufe && x.stufe.pos === p ? " on" : "") + '"></i>';
      }).join("") + "</span>";
      var wort = x.stufe ? x.stufe.wort : "nicht beendet";
      return "<tr><td>" + esc(x.titel) + '</td><td>' + amp + '<span class="lst-w">' + wort + "</span></td><td>" + x.fehler +
        "</td><td>" + zeitText(x.sek) + "</td></tr>";
    }).join("");
    var s = saetze(ae).map(function (z) { return '<li><span aria-hidden="true">' + z[0] + "</span><span>" + z[1] + "</span></li>"; }).join("");
    var raum = cfg.raumName ? cfg.raumName(d.raum) : d.raum;
    var qr;
    if (cfg.qr === false) return '<div class="lst"><h3>📊 Deine Rückmeldung</h3>' +
      "<table><thead><tr><th>Aufgabe</th><th>Ampel</th><th>Fehlversuche</th><th>Zeit</th></tr></thead><tbody>" + zeilen + "</tbody></table>" +
      "<ul>" + s + "</ul></div>";
    try { qr = QR.svg(code()); } catch (e) { qr = "<p>Der Code konnte nicht erzeugt werden.</p>"; }
    return '<div class="lst"><h3>📊 Deine Rückmeldung</h3>' +
      "<table><thead><tr><th>Aufgabe</th><th>Ampel</th><th>Fehlversuche</th><th>Zeit</th></tr></thead><tbody>" + zeilen + "</tbody></table>" +
      "<ul>" + s + "</ul>" +
      '<div class="lst-qr"><p><b>Dein Ergebnis-Code</b></p><p>Lass diese Seite offen. Deine Lehrkraft kommt vorbei und <b>fotografiert den Code ab</b>.</p>' + qr +
      '<p class="lst-kl">' + (raum ? esc(raum) + " · " : "") + "Kennung " + d.sid + (d.lehrer ? " · Lehrkraft-Modus" : "") + "</p></div>" +
      '<div class="lst-ds"><p><b>🔒 Was steht in deinem Code?</b></p><ul>' +
      "<li>✓ in welchem Raum du gearbeitet hast</li>" +
      "<li>✓ wie lange du für jede Aufgabe gebraucht hast</li>" +
      "<li>✓ wie viele Versuche du gebraucht hast und welche falschen Antworten du angetippt hast</li>" +
      "<li>✓ was du ausgewählt hast (z. B. beim Glücksrad)</li>" +
      "<li>✓ wie oft du die Lernumgebung verlassen hast (z. B. eine andere App geöffnet)</li>" +
      "<li>✗ <b>kein Name</b>, keine Klasse, keine iPad-Nummer, keine E-Mail-Adresse</li></ul>" +
      "<p><b>Deine Lehrkraft weiß nicht, wer welches Ergebnis hat.</b> Sie sieht nur, wie viele Versuche und wie viel Zeit in einem Raum oder in der ganzen Klasse gebraucht wurden, zum Beispiel welche Fragen vielen schwergefallen sind. So kann sie den Unterricht besser planen.</p>" +
      "<p>Die Kennung (z. B. " + d.sid + ") ist zufällig. Sie sorgt nur dafür, dass kein Code doppelt gezählt wird. Deine Daten bleiben auf diesem iPad. Es wird nichts ins Internet gesendet.</p></div></div>";
  }

  /* =================================================================
     Katalog für die Auswertung (wird beim Laden als JSON in die Seite geschrieben)
     ================================================================= */
  function katalogSchreiben() {
    if (!cfg.katalog) return;
    var k;
    try { k = cfg.katalog(); } catch (e) { return; }
    var el = document.getElementById("lernstand-katalog");
    if (!el) { el = document.createElement("script"); el.type = "application/json"; el.id = "lernstand-katalog"; document.body.appendChild(el); }
    el.textContent = JSON.stringify({ seite: cfg.seite, aufgaben: cfg.aufgaben.map(function (a) { return { id: a.id, titel: a.titel, antworten: !!a.antworten }; }), daten: k });
  }

  /* =================================================================
     Schnittstelle
     ================================================================= */
  window.Lernstand = {
    einrichten: function (c) {
      c = c || {};
      if (c.seite) cfg.seite = c.seite;
      if (typeof c.aktiv === "function") cfg.aktiv = c.aktiv;
      if (c.aufgaben) cfg.aufgaben = cfg.aufgaben.concat(c.aufgaben);
      if (c.katalog) cfg.katalog = c.katalog;
      if (c.raumName) cfg.raumName = c.raumName;
      if (c.qr === false) cfg.qr = false;
      lade();
      katalogSchreiben();
      pruefe();
    },
    raum: function (r) {
      var d = lade();
      r = rein(r);
      if (d.raum && d.raum !== r && (Object.keys(d.i).length || Object.keys(d.a).length)) {
        var l = d.lehrer; D = neu(r); D.lehrer = l; d = D;
      }
      d.raum = r; tick(); sichere();
    },
    lehrer: function () { lade().lehrer = 1; sichere(); },
    falsch: function (aufgabe, it, wahl) {
      tick();
      var x = item(aufgabe, rein(it));
      if (x.s) return;
      x.f++;
      if (wahl != null && x.w.length < 6) x.w.push(rein(wahl));
      if (!aufg(aufgabe).g) aufg(aufgabe).g = Date.now();
      sichere();
    },
    richtig: function (aufgabe, it) {
      tick();
      var x = item(aufgabe, rein(it));
      x.s = 1;
      if (!aufg(aufgabe).g) aufg(aufgabe).g = Date.now();
      sichere();
    },
    erledigt: function (aufgabe) {
      tick();
      var x = aufg(aufgabe);
      if (!x.g) x.g = Date.now();
      if (!x.e) x.e = Date.now();
      sichere();
    },
    wahl: function (name, wert) { tick(); lade().w[rein(name)] = rein(wert); sichere(); },
    lernschutz: function (art) {
      var d = lade();
      if (art === "zuSchnell") d.z++;
      if (art === "raten") d.r++;
      sichere();
    },
    zeigen: function (el) { if (!el) return; stil(); el.innerHTML = html(); },
    dialog: function () {
      stil();
      var p = document.getElementById("lst-pop");
      if (p) p.remove();
      p = document.createElement("div");
      p.id = "lst-pop"; p.setAttribute("role", "dialog"); p.setAttribute("aria-modal", "true");
      p.innerHTML = html() + '<button type="button" class="lst-zu">Schließen</button>';
      document.body.appendChild(p);
      p.querySelector(".lst-zu").addEventListener("click", function () { p.remove(); });
    },
    zuruecksetzen: function () { D = neu(); try { localStorage.removeItem(SPEICHER); } catch (e) {} },
    code: code,
    daten: lade,
    qr: QR
  };

  /* Seite verlassen (App-/Tab-Wechsel, Bildschirm gesperrt): nur Anzahl und Dauer, keine App-Namen */
  var wegSeit = 0, entladen = false;
  /* Neuladen/Schließen: „pagehide“ kommt vor „unsichtbar“ und zählt nicht als Verlassen */
  window.addEventListener("pagehide", function () {
    entladen = true;
    if (wegSeit && Date.now() - wegSeit < 1500) { var d = lade(); d.h = Math.max(0, (d.h || 0) - 1); wegSeit = 0; sichere(); }
  });
  window.addEventListener("pageshow", function () { entladen = false; });
  document.addEventListener("visibilitychange", function () {
    var d = lade();
    if (entladen || !d.t0 || !aktiv()) return;
    if (document.hidden) { wegSeit = Date.now(); d.h = (d.h || 0) + 1; sichere(); }
    else if (wegSeit) { d.hs = (d.hs || 0) + (Date.now() - wegSeit); wegSeit = 0; sichere(); }
  });

  setInterval(pruefe, 500);
  document.addEventListener("scroll", pruefe, { capture: true, passive: true });
})();
