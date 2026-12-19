/* LernstandServer – Spaß-Ranking mit Tiernamen und anonyme Lehrer-Insights über den eigenen
   Hetzner-Server (api/index.php). Nur hier bearbeiten, nicht in den Seiten.

   Aktiv nur, wenn die Seite vom eigenen Server geladen wird (nicht github.io, nicht file://).
   Sonst tun alle Aufrufe nichts – die Seite funktioniert wie vorher.

   Datenschutz: keine Namen, keine Geräte- oder Netzdaten. Gesendet werden eine zufällige Kennung,
   ggf. ein zufälliger Tiername (nur bei Ranking), Aufgaben-Kennungen, Fehlversuche, Bearbeitungszeit,
   Punkte. Rohdaten löscht der Server nach 12 Stunden.

   Einbindung (Pfad relativ zur Seite):
     <script src="../../../werkzeuge/lernstand-server.js"></script>
     LernstandServer.einrichten({ ranking: true, fach: "Wirtschaft", jahrgang: "10" });
   Im Seitenskript:
     LernstandServer.start("a3", {typ: "quiz"})    Aufgabe erscheint (Zeitmessung beginnt)
     LernstandServer.falsch("a3", "gewählte Antwort")
     LernstandServer.geloest("a3")                 Dauer seit start() wird mitgeschickt
     LernstandServer.punkte(120)                   aktuelle Gesamtpunktzahl
     LernstandServer.station("Frage 3")            wo die Person gerade ist
     LernstandServer.info()                        -> {aktiv, name, ranking}
   Kurs: optional über die Adresse, z. B. …/seite.html?kurs=10b
*/
(function () {
  "use strict";
  if (window.LernstandServer) return;

  var API = "/api/index.php";
  var GUELTIG_MS = 11 * 3600 * 1000;
  var aktiv = /^https?:$/.test(location.protocol) && !/github\.io$/i.test(location.hostname);
  var umgebung = location.pathname.replace(/^\/+/, "");
  var kurs = (new URLSearchParams(location.search).get("kurs") || "").slice(0, 20);
  var SPEICHER = "lsserver|" + umgebung + "|" + kurs;

  var cfg = { ranking: false, fach: "", jahrgang: "" };
  var sitzung = null;          // {sid, name, ranking, t}
  var warteschlange = [];
  var startzeit = {};
  var aktStation = "", aktPunkte = null;
  var badge = null, rangTimer = null, pulsTimer = null;

  function post(aktion, daten) {
    return fetch(API + "?a=" + aktion, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(daten), keepalive: true
    }).then(function (r) { return r.json(); });
  }

  function speichern() { try { localStorage.setItem(SPEICHER, JSON.stringify(sitzung)); } catch (e) {} }
  function laden() {
    try {
      var s = JSON.parse(localStorage.getItem(SPEICHER) || "null");
      if (s && s.sid && Date.now() - s.t < GUELTIG_MS) return s;
    } catch (e) {}
    return null;
  }

  function senden(daten) {
    if (!aktiv) return;
    if (!sitzung) { warteschlange.push(daten); return; }
    daten.sid = sitzung.sid;
    if (aktStation) daten.station = aktStation;
    if (aktPunkte !== null) daten.punkte = aktPunkte;
    post("ereignis", daten).then(function (r) {
      if (r && r.fehler === "Sitzung unbekannt") { sitzung = null; try { localStorage.removeItem(SPEICHER); } catch (e) {} }
    }).catch(function () {});
  }

  function abarbeiten() { var q = warteschlange; warteschlange = []; q.forEach(senden); }

  /* ---------- Oberfläche ---------- */
  function stil() {
    if (document.getElementById("lss-stil")) return;
    var s = document.createElement("style");
    s.id = "lss-stil";
    s.textContent =
      ".lss-modal{position:fixed;inset:0;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center;z-index:99999;padding:16px}" +
      ".lss-karte{background:#fff;color:#1d1d1d;max-width:440px;width:100%;border-radius:14px;padding:22px 22px 18px;font:16px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;box-shadow:0 10px 40px rgba(0,0,0,.35)}" +
      ".lss-karte h2{margin:0 0 8px;font-size:22px}" +
      ".lss-karte p{margin:8px 0}" +
      ".lss-klein{font-size:13px;color:#555}" +
      ".lss-knoepfe{display:flex;gap:10px;margin-top:16px;flex-wrap:wrap}" +
      ".lss-knoepfe button{flex:1;min-width:150px;padding:12px 14px;border-radius:10px;border:2px solid #1d1d1d;font:600 16px system-ui,sans-serif;cursor:pointer;background:#fff;color:#1d1d1d}" +
      ".lss-knoepfe button.lss-ja{background:#1d1d1d;color:#fff}" +
      ".lss-badge{position:fixed;left:12px;bottom:12px;z-index:9999;background:#fff;color:#1d1d1d;border:2px solid #1d1d1d;border-radius:999px;padding:6px 14px;font:600 14px system-ui,sans-serif;box-shadow:0 3px 12px rgba(0,0,0,.25)}";
    document.head.appendChild(s);
  }

  function rangAktualisieren() {
    if (!badge || !sitzung || !sitzung.ranking) return;
    fetch(API + "?a=rang&sid=" + sitzung.sid).then(function (r) { return r.json(); }).then(function (d) {
      if (d && d.ok) badge.textContent = "🏆 " + d.name + " · Platz " + d.platz + " von " + d.von + " · " + d.punkte + " P";
    }).catch(function () {});
  }

  function zeigeBadge() {
    if (!sitzung || !sitzung.ranking || badge) return;
    stil();
    badge = document.createElement("div");
    badge.className = "lss-badge";
    badge.textContent = "🏆 " + sitzung.name;
    document.body.appendChild(badge);
    rangAktualisieren();
    rangTimer = setInterval(rangAktualisieren, 15000);
  }

  function frageRanking() {
    return new Promise(function (fertig) {
      stil();
      var m = document.createElement("div");
      m.className = "lss-modal";
      m.innerHTML =
        '<div class="lss-karte" role="dialog" aria-modal="true" aria-labelledby="lss-t">' +
        '<h2 id="lss-t">🏆 Spaß-Ranking</h2>' +
        "<p>Willst du beim Ranking mitmachen? Du bekommst einen <b>zufälligen Tiernamen</b>. Niemand sieht deinen echten Namen. Am Ende kannst du selbst entscheiden, ob du verrätst, wer du bist.</p>" +
        '<p class="lss-klein">Gespeichert werden nur Spielname, Punkte und welche Aufgaben gelöst wurden – ohne deinen Namen. Auch ohne Ranking werden anonym Lösungsquoten gespeichert, damit deine Lehrkraft sieht, welche Aufgaben schwer sind. Nach 12 Stunden wird alles gelöscht.</p>' +
        '<div class="lss-knoepfe"><button type="button" class="lss-ja">Mitmachen</button><button type="button" class="lss-nein">Ohne Ranking</button></div>' +
        "</div>";
      document.body.appendChild(m);
      m.querySelector(".lss-ja").focus();
      function wahl(ja) { m.remove(); fertig(ja); }
      m.querySelector(".lss-ja").onclick = function () { wahl(true); };
      m.querySelector(".lss-nein").onclick = function () { wahl(false); };
    });
  }

  function verbinden(ranking) {
    return post("start", { umgebung: umgebung, kurs: kurs, ranking: ranking }).then(function (r) {
      if (!r || !r.ok) throw new Error("start");
      sitzung = { sid: r.sid, name: r.name, ranking: !!r.name, t: Date.now() };
      speichern();
      zeigeBadge();
      abarbeiten();
    });
  }

  var bereitPromise = Promise.resolve();

  window.LernstandServer = {
    einrichten: function (c) {
      c = c || {};
      cfg.ranking = !!c.ranking;
      cfg.fach = c.fach || "";
      cfg.jahrgang = c.jahrgang || "";
      if (!aktiv) return bereitPromise;
      sitzung = laden();
      if (sitzung) { zeigeBadge(); abarbeiten(); }
      else {
        bereitPromise = (cfg.ranking ? frageRanking() : Promise.resolve(false))
          .then(verbinden).catch(function () { aktiv = false; warteschlange = []; });
      }
      pulsTimer = setInterval(function () { if (sitzung) senden({ art: "puls" }); }, 60000);
      return bereitPromise;
    },
    bereit: function () { return bereitPromise; },
    start: function (aufgabe, meta) {
      startzeit[aufgabe] = Date.now();
      meta = meta || {};
      senden({ art: "start", aufgabe: aufgabe, typ: meta.typ || "", afb: meta.afb || "",
               fach: cfg.fach, jahrgang: cfg.jahrgang });
    },
    falsch: function (aufgabe, antwort) {
      senden({ art: "falsch", aufgabe: aufgabe, antwort: antwort == null ? "" : String(antwort).slice(0, 100) });
    },
    geloest: function (aufgabe) {
      var ms = startzeit[aufgabe] ? Date.now() - startzeit[aufgabe] : 0;
      senden({ art: "geloest", aufgabe: aufgabe, ms: ms });
      setTimeout(rangAktualisieren, 800);
    },
    punkte: function (n) { aktPunkte = Math.max(0, Math.round(n)); },
    station: function (name) { aktStation = String(name || "").slice(0, 60); },
    info: function () { return { aktiv: aktiv, name: sitzung && sitzung.name, ranking: !!(sitzung && sitzung.ranking) }; },
    rang: rangAktualisieren
  };
})();
