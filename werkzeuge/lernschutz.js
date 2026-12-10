/* Lernschutz – gemeinsamer Baustein für alle Lernseiten im Repository „Unterricht“.
   Wird von werkzeuge/lernschutz_einbauen.py (läuft mit build_index.py) automatisch in jede Seite
   eingesetzt. Nicht in den Seiten selbst bearbeiten, sondern nur hier.

   1. Mindestzeit: Eine Aufgabe kann frühestens MINDESTZEIT ms, nachdem sie auf dem Bildschirm
      erschienen ist, beantwortet werden. Frühere Antworten werden gesperrt (Pop-up „Nimm dir Zeit“).
   2. Raten: RATEN_ANZAHL Fehlversuche innerhalb von RATEN_FENSTER ms lösen das Pop-up
      „Gib dir Mühe“ aus.
   Zähler werden im Browser gespeichert (localStorage, Schlüssel „lernschutz|<Pfad>“).

   Einbindung in einer Seite (am Ende, nach dem Seitenskript):
     Lernschutz.einrichten({
       aktiv: () => true,                // optional: false, solange z. B. ein Startbildschirm offen ist
       aufgaben: [{
         id: "t1",                       // Name der Aufgabe
         bereich: "#t1",                 // Element mit Text + Aufgabe; die Zeit läuft, sobald es sichtbar ist
         antwort: ".mc button",          // Bedienelemente, die als Antwort zählen (innerhalb von bereich)
         schluessel: () => "t1-" + n     // optional: wechselt der Inhalt im selben Bereich (Schritte), neuer Schlüssel = neue Zeit
       }]
     });
   Bei jeder falschen Antwort im Seitenskript:  Lernschutz.falsch("t1");
*/
(function () {
  "use strict";
  if (window.Lernschutz) return;

  var MINDESTZEIT = 20000;
  var RATEN_ANZAHL = 3;
  var RATEN_FENSTER = 30000;
  var GESPERRT = ".tlock,[hidden],[aria-hidden='true'],[inert]";

  var cfg = { aktiv: function () { return true; }, aufgaben: [] };
  var start = {};          // Schlüssel -> Zeitpunkt, ab dem die Aufgabe sichtbar war
  var fehler = [];         // Zeitpunkte der letzten Fehlversuche
  var letzteSperre = 0;
  var pop = null, popTimer = null;
  var SPEICHER = "lernschutz|" + location.pathname;

  /* ---------- Speichern ---------- */
  function lade() {
    try { return JSON.parse(localStorage.getItem(SPEICHER)) || {}; } catch (e) { return {}; }
  }
  function vermerke(art, aufgabe) {
    var d = lade();
    d.zuSchnell = d.zuSchnell || 0; d.fehlversuche = d.fehlversuche || 0; d.ratenWarnungen = d.ratenWarnungen || 0;
    if (art === "zuSchnell") d.zuSchnell++;
    if (art === "falsch") d.fehlversuche++;
    if (art === "raten") d.ratenWarnungen++;
    d.verlauf = (d.verlauf || []).concat([{ t: new Date().toISOString(), art: art, aufgabe: aufgabe }]).slice(-300);
    try { localStorage.setItem(SPEICHER, JSON.stringify(d)); } catch (e) {}
    if (window.Lernstand && window.Lernstand.lernschutz) window.Lernstand.lernschutz(art, aufgabe);
  }

  /* ---------- Sichtbarkeit ---------- */
  function sichtbar(el) {
    if (!el || !el.isConnected || el.closest(GESPERRT)) return false;
    var r = el.getBoundingClientRect();
    if (!r.width || !r.height) return false;
    var h = window.innerHeight || document.documentElement.clientHeight;
    var drin = Math.min(r.bottom, h) - Math.max(r.top, 0);
    return drin >= Math.min(r.height, h) * 0.3 && getComputedStyle(el).visibility !== "hidden";
  }
  function schluessel(a, el, i, anzahl) {
    if (a.schluessel) { try { var k = a.schluessel(el); if (k != null) return a.id + "|" + k; } catch (e) {} }
    return anzahl > 1 ? a.id + "|" + i : a.id;
  }
  function aktiv() { try { return cfg.aktiv() !== false; } catch (e) { return true; } }
  function pruefeSichtbarkeit() {
    if (!aktiv() || document.hidden) return;
    var jetzt = Date.now();
    cfg.aufgaben.forEach(function (a) {
      var els = document.querySelectorAll(a.bereich);
      for (var i = 0; i < els.length; i++) {
        var k = schluessel(a, els[i], i, els.length);
        if (!start[k] && sichtbar(els[i])) start[k] = jetzt;
      }
    });
  }

  /* ---------- Antworten abfangen ---------- */
  function finde(ziel) {
    for (var n = 0; n < cfg.aufgaben.length; n++) {
      var a = cfg.aufgaben[n];
      var ctl = ziel.closest(a.antwort);
      if (!ctl) continue;
      var els = document.querySelectorAll(a.bereich);
      for (var i = 0; i < els.length; i++) {
        if (els[i].contains(ctl)) return { a: a, k: schluessel(a, els[i], i, els.length) };
      }
    }
    return null;
  }
  function abfangen(e) {
    if (pop && pop.contains(e.target)) return;
    if (!(e.target instanceof Element) || !aktiv()) return;
    if (e.type === "keydown" && !(e.key === "Enter" && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName))) return;
    var f = finde(e.target);
    if (!f) return;
    if (!start[f.k]) start[f.k] = Date.now();
    var rest = MINDESTZEIT - (Date.now() - start[f.k]);
    if (rest <= 0) return;
    e.stopImmediatePropagation();
    // pointerdown nur stoppen (Wischen/Scrollen bleibt möglich), Pop-up erst beim Loslassen/Klick
    if (e.type === "pointerdown") return;
    e.preventDefault();
    if (Date.now() - letzteSperre > 1500) vermerke("zuSchnell", f.a.id);
    letzteSperre = Date.now();
    if (!pop) zeigeZeit(f.k);
  }

  /* ---------- Pop-up ---------- */
  function stil() {
    if (document.getElementById("ls-stil")) return;
    var s = document.createElement("style");
    s.id = "ls-stil";
    s.textContent =
      "#ls-pop{position:fixed;inset:0;z-index:2147483000;display:flex;align-items:center;justify-content:center;padding:16px;background:rgba(0,0,0,.55);font-family:system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif}" +
      "#ls-pop .ls-box{background:#fff;color:#111;max-width:440px;width:100%;border:3px solid #111;border-radius:14px;padding:22px 22px 18px;box-shadow:0 10px 40px rgba(0,0,0,.35);text-align:center;animation:ls-in .18s ease-out}" +
      "#ls-pop.ls-raten .ls-box{border-style:double;border-width:6px}" +
      "#ls-pop .ls-sym{font-size:44px;line-height:1;margin-bottom:6px}" +
      "#ls-pop h2{margin:0 0 10px;font-size:24px;font-weight:800;color:#111}" +
      "#ls-pop p{margin:0 0 10px;font-size:17px;line-height:1.45;color:#111}" +
      "#ls-pop .ls-hin{font-weight:700;border-top:2px dashed #111;padding-top:10px}" +
      "#ls-pop .ls-zeit{font-size:15px;color:#444;font-variant-numeric:tabular-nums}" +
      "#ls-pop button{margin-top:6px;font:inherit;font-size:17px;font-weight:700;padding:10px 26px;border-radius:10px;border:2px solid #111;background:#111;color:#fff;cursor:pointer}" +
      "#ls-pop button:focus-visible{outline:3px solid #111;outline-offset:3px}" +
      "@keyframes ls-in{from{transform:scale(.94);opacity:0}to{transform:none;opacity:1}}";
    document.head.appendChild(s);
  }
  function zeige(html, klasse) {
    stil();
    schliessen();
    pop = document.createElement("div");
    pop.id = "ls-pop";
    if (klasse) pop.className = klasse;
    pop.setAttribute("role", "alertdialog");
    pop.setAttribute("aria-modal", "true");
    pop.innerHTML = '<div class="ls-box">' + html + '<button type="button" class="ls-ok">Verstanden</button></div>';
    document.body.appendChild(pop);
    var b = pop.querySelector(".ls-ok");
    b.addEventListener("click", schliessen);
    pop.addEventListener("keydown", function (e) { if (e.key === "Escape") schliessen(); });
    try { b.focus({ preventScroll: true }); } catch (e) { b.focus(); }
  }
  function schliessen() {
    if (popTimer) { clearInterval(popTimer); popTimer = null; }
    if (pop) { pop.remove(); pop = null; }
  }
  function zeigeZeit(k) {
    zeige('<div class="ls-sym" aria-hidden="true">⏳</div><h2>Nimm dir Zeit!</h2>' +
      "<p>Lies den Text genau, denk über die Frage nach und entscheide in Ruhe.</p>" +
      '<p class="ls-zeit"></p>');
    var z = pop.querySelector(".ls-zeit");
    var tick = function () {
      var s = Math.ceil((MINDESTZEIT - (Date.now() - start[k])) / 1000);
      z.textContent = s > 0 ? "Du kannst in " + s + " Sekunde" + (s === 1 ? "" : "n") + " antworten." : "Du kannst jetzt antworten.";
      if (s <= 0 && popTimer) { clearInterval(popTimer); popTimer = null; }
    };
    tick();
    popTimer = setInterval(tick, 250);
  }
  function zeigeRaten() {
    zeige('<div class="ls-sym" aria-hidden="true">✋</div><h2>Gib dir Mühe!</h2>' +
      "<p>Du hast mehrmals kurz hintereinander falsch geantwortet. Raten bringt dich nicht weiter. Lies noch einmal genau nach und überlege, bevor du antwortest.</p>" +
      '<p class="ls-hin">Deine Fehlversuche werden gespeichert. Deine Lehrkraft wird darüber informiert.</p>', "ls-raten");
  }

  /* ---------- Schnittstelle ---------- */
  window.Lernschutz = {
    einrichten: function (c) {
      if (c && typeof c.aktiv === "function") cfg.aktiv = c.aktiv;
      if (c && c.aufgaben) cfg.aufgaben = cfg.aufgaben.concat(c.aufgaben);
      pruefeSichtbarkeit();
    },
    falsch: function (id) {
      var jetzt = Date.now();
      vermerke("falsch", id || "");
      fehler = fehler.filter(function (t) { return jetzt - t < RATEN_FENSTER; });
      fehler.push(jetzt);
      if (fehler.length >= RATEN_ANZAHL) {
        fehler = [];
        vermerke("raten", id || "");
        setTimeout(zeigeRaten, 350);
      }
    },
    daten: lade
  };

  ["pointerdown", "pointerup", "click", "keydown", "dragstart"].forEach(function (t) {
    document.addEventListener(t, abfangen, { capture: true, passive: false });
  });
  setInterval(pruefeSichtbarkeit, 250);
  document.addEventListener("scroll", pruefeSichtbarkeit, { capture: true, passive: true });
})();
