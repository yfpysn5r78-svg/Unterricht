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

## Nach jedem Upload, Verschieben oder Löschen einer HTML-Seite (immer, ohne Nachfrage)
1. `pip install --break-system-packages qrcode pillow` (falls nötig)
2. Hat die Seite einen Lehrkraft-Code/Passwort, ihn in `werkzeuge/passwoerter.json` eintragen (Schlüssel = Pfad der Datei). Ohne Eintrag zeigt die Übersicht „–“.
   Hat die Seite zusätzlich Raum-Codes (z. B. Akteursräume), sie in `werkzeuge/raumcodes.json` eintragen (Schlüssel = Pfad, Wert = {Raumname: Code}); die Übersicht zeigt sie als Zeile unter dem Link.
3. `python3 werkzeuge/build_index.py` – erneuert `index.html` und die QR-Codes in `qr/`
4. Alles committen und pushen.
5. Dem Nutzer die direkten Links zu den neuen Seiten nennen.
