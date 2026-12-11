# Regeln für dieses Repository

Interaktive HTML-Lernseiten, veröffentlicht über GitHub Pages:
https://yfpysn5r78-svg.github.io/Unterricht/

## Ordnerstruktur
- `geschichte/5` … `geschichte/13`, `sozialwissenschaft/11` … `/13`, `wirtschaft/9`, `wirtschaft/10`, `testumgebung/`, `4-friends/` (Material von Freunden)
- Jahrgangsordner heißen nur nach der Zahl (`13`, nicht `klasse-13`).
- Darunter Themenordner, klein und mit Bindestrich (`weimarer-republik`, `arbeit`).
- Dateinamen klein, ohne Leerzeichen.

## Lernschutz (Pflicht für jede Lernseite, außer `4-friends/`)
Jede Lernseite (nicht in `4-friends/`, dort bleibt fremdes Material unverändert) nutzt `werkzeuge/lernschutz.js` (setzt `build_index.py` automatisch vor `</head>` ein):
- Eine Aufgabe kann erst 20 Sekunden, nachdem sie sichtbar wurde, beantwortet werden; sonst Sperre + Pop-up „Nimm dir Zeit!“.
- 3 Fehlversuche innerhalb von 30 Sekunden → Pop-up „Gib dir Mühe!“ mit Hinweis, dass Fehlversuche gespeichert werden und die Lehrkraft informiert wird (Zähler nur im Browser; keine echte Übermittlung).

Beim Bau jeder neuen Seite:
1. Am Ende ein Skript mit `Lernschutz.einrichten({aufgaben:[{id, bereich, antwort, schluessel?}], aktiv?})` ergänzen – für jede Aufgabe mit Antwort (Auswahl, Zuordnen, Sortieren, Eingabe). `bereich` = Element mit Text und Aufgabe, `antwort` = Bedienelemente, die als Antwort zählen. Bei Schritt-Ansichten im selben Container `schluessel` setzen. `aktiv` liefert `false`, solange Start-/Code-Bildschirm oder Modal offen ist.
2. In jedem Falsch-Zweig `Lernschutz.falsch("<id>")` aufrufen.
3. Den Baustein nur in `werkzeuge/lernschutz.js` ändern, nie in den Seiten.
`build_index.py` warnt bei Seiten ohne Konfiguration.

Ausnahme: Werkzeuge ohne Aufgaben im Sinne des Lernschutzes (z. B. `werkstatt/werkbank-quellenanalyse.html`) tragen `<meta name="lernschutz" content="aus">` im `<head>`. Dann setzt `build_index.py` keinen Lernschutz ein und warnt nicht. Nur auf ausdrücklichen Wunsch des Nutzers verwenden.

## Versionsnummern (Pflicht für jede Lernseite, außer `4-friends/`)
Format X.Y (z. B. 3.1). Der Dateiname bleibt immer gleich (Links und QR-Codes bleiben gültig).
- Einzige Stelle zum Pflegen: `<meta name="version" content="X.Y">` im `<head>`. Neue Seiten starten mit 1.0 (fehlt der Tag, setzt `build_index.py` 1.0 ein).
- `build_index.py` (über `werkzeuge/version_einbauen.py`) hängt die Version automatisch an den `<title>` an („ · vX.Y“) und schreibt sie in `<span class="version-nr">` in der Kopfzeile (direkt hinter dem sichtbaren Seitentitel; bei neuen Seiten einbauen). Die Übersicht zeigt sie in der Spalte „Version“.
- **Bei JEDER Änderung an einer Seite die Version hochzählen:**
  - Stelle vor dem Punkt (+1, danach .0, z. B. 3.4 → 4.0): neuer Aufbau, also Aufgaben, Phasen, Räume oder Stationen neu/entfernt, Ablauf oder Freischalt-Logik geändert, neue Funktion (z. B. Tracking, Pop-up-Typ).
  - Stelle nach dem Punkt (+1, z. B. 3.1 → 3.2): Korrekturen, Textänderungen, Wortliste, Design, Bugfixes.
  - Mehrere Änderungen in einem Durchgang = ein Schritt (die größere Stufe zählt).
- Änderungen nur an `werkzeuge/` (z. B. `lernschutz.js`) zählen die Seitenversionen nicht hoch.

## Nach jedem Upload, Verschieben oder Löschen einer HTML-Seite (immer, ohne Nachfrage)
1. `pip install --break-system-packages qrcode pillow` (falls nötig)
2. Hat die Seite einen Lehrkraft-Code/Passwort, ihn in `werkzeuge/passwoerter.json` eintragen (Schlüssel = Pfad der Datei). Ohne Eintrag zeigt die Übersicht „–“.
   Hat die Seite zusätzlich Raum-Codes (z. B. Akteursräume), sie in `werkzeuge/raumcodes.json` eintragen (Schlüssel = Pfad, Wert = {Raumname: Code}); die Übersicht zeigt sie als Zeile unter dem Link.
3. `python3 werkzeuge/build_index.py` – erneuert `index.html` und die QR-Codes in `qr/`
4. Alles committen und pushen.
5. Dem Nutzer die direkten Links zu den neuen Seiten nennen.
