# Regeln für dieses Repository

Interaktive HTML-Lernseiten, veröffentlicht über GitHub Pages:
https://yfpysn5r78-svg.github.io/Unterricht/

## Ordnerstruktur
- `gesellschaftslehre/5` … (GL, Sek I), `geschichte/5` … `geschichte/13`, `sozialwissenschaft/11` … `/13`, `wirtschaft/9`, `wirtschaft/10`, `referendariat/` (Material für Referendar*innen, z. B. `kolloquium-training.html`), `testumgebung/`, `4-friends/` (Material von Freunden)
- Jahrgangsordner heißen nur nach der Zahl (`13`, nicht `klasse-13`).
- Darunter Themenordner, klein und mit Bindestrich (`weimarer-republik`, `arbeit`).
- Dateinamen klein, ohne Leerzeichen.

## Lernschutz (Pflicht für jede Lernseite, außer `4-friends/`)
Jede Lernseite (nicht in `4-friends/`, dort bleibt fremdes Material unverändert) nutzt `werkzeuge/lernschutz.js` (setzt `build_index.py` automatisch vor `</head>` ein):
- Eine Aufgabe kann erst 12 Sekunden, nachdem sie sichtbar wurde, beantwortet werden; sonst Sperre + Pop-up „Nimm dir Zeit!“.
- 3 Fehlversuche innerhalb von 30 Sekunden → Pop-up „Hängst du fest?“ (noch einmal nachlesen, sonst Lehrkraft fragen). Zähler nur im Browser, keine Übermittlung.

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

## Übersicht: Änderungsdatum, Sortierung, Umbenennen (seit 20.12.2026)
- Spalte „Geändert“: `build_index.py` (über `werkzeuge/aenderungen.py`) pflegt `werkzeuge/aenderungen.json`. Das Datum springt auf heute, wenn sich die Versionsnummer ändert (bei `4-friends/` der Inhalt). Daher Versionen immer hochzählen.
- Innerhalb jedes Themas Standard „neueste oben“; Klick auf „Name“/„Geändert“ sortiert um (wie im Explorer, Einstellung bleibt im Browser).
- ✎-Knopf je Seite: Daniel benennt Seiten direkt in der Übersicht um (Lehrer-Code). Namen liegen auf dem Server in `api/_daten/titel.json` (`api/?a=titel_liste|titel_setzen|titel_erledigt`, vom Upload ausgenommen). Die Action `titel-sync.yml` übernimmt sie stündlich in die Seiten (`werkzeuge/titel_uebernehmen.py`: `<title>`, sichtbarer Titel vor `version-nr` bzw. `LU.titel`, Version +0.1), pusht und startet den Upload. `4-friends/` bleibt unverändert (Name nur in der Übersicht).
- Vor eigenen Titeländerungen an einer Seite prüfen, ob in der Übersicht ein neuer Name aussteht (sonst überschreibt ihn die Action).

## Gestaltungsstandard Nationalsozialismus (Vorgabe Daniel, 16.12.2026)
Alle Seiten zum Thema Nationalsozialismus (z. B. `geschichte/13/nationalsozialismus/`) nutzen das Farbschema und Design von Kapitel A aus `05_ns-wirtschaftspolitik.html`:
- Hintergrund `#d9d3c4`, Karten/Flächen `#fbf8f1`, Text `#1d1d1d`, gedämpfter Text `#5a5448`, Linien/Rahmen `#b8ae99` (2px)
- Akzent und Buttons `#3d4f6b` (Schrift weiß)
- Überschriften in Georgia (`Georgia,"Times New Roman",serif`), Fließtext in Systemschrift
- Eckenradius 12px, Schatten `0 4px 14px rgba(60,40,20,.14)`
- Graue Hervorhebungen (z. B. Leitfrage) in warmem Grau `#847c6d` / `#ece6da` mit gestricheltem Rahmen `#5a5448` (S/W-tauglich)
Beispiel: `geschichte/13/nationalsozialismus/ns-vokabeln.html`.

## Hetzner-Server (seit 19.12.2026)
- Jeder Push auf `main` lädt das Repo per GitHub Action (`.github/workflows/hetzner-upload.yml`) per SFTP nach `public_html/` auf dem Hetzner-Webhosting (Domain `mued-edu.de`). GitHub Pages läuft vorerst parallel weiter.
- Die Übersicht (`index.html`) zeigt pro Seite ein Feld „Hetzner“ (Link öffnen/kopieren); die QR-Codes in `qr/` verlinken immer auf `https://mued-edu.de/…` (Konstante `HETZNER` in `build_index.py`).
- `api/index.php` = Lernstand-Server (Live-Ranking mit Spielnamen, Lehrer-Insights). Schüler wählen aus drei freien Spielnamen (Adjektiv + Tier mit gleichem Anfangsbuchstaben, z. B. „Starker Stier“; Liste in `namenListe()`). Tracking-Baustein: `werkzeuge/lernstand-server.js`, Live-Testansicht: `werkzeuge/lernstand-live.html`. Datenbank MariaDB. Rohdaten werden nach 12 h gelöscht, dauerhaft nur anonyme Summen je Aufgabe. Keine Namen, keine IP-Adressen speichern.
- Zugangsdaten nur als Repository-Secrets (`FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD`, `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `LEHRER_CODE`). `api/_config.php` wird nur in der Action erzeugt – nie ins Repo committen, nie Passwörter in Dateien schreiben.
- Der Datenbank-Nutzer der API (`DB_USER`, R/W) darf keine Tabellen anlegen oder ändern. Tabellen stehen in `api/_schema.sql` (wird nicht ausgeliefert); Änderungen am Schema über phpMyAdmin (konsoleH → MariaDB → Bearbeiten) mit dem Haupt-Nutzer ausführen.
