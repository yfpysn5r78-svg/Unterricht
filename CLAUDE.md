# Regeln für dieses Repository

Interaktive HTML-Lernseiten, veröffentlicht über GitHub Pages:
https://yfpysn5r78-svg.github.io/Unterricht/

## Ordnerstruktur
- `geschichte/5` … `geschichte/13`, `sozialwissenschaft/11` … `/13`, `wirtschaft/9`, `wirtschaft/10`, `testumgebung/`
- Jahrgangsordner heißen nur nach der Zahl (`13`, nicht `klasse-13`).
- Darunter Themenordner, klein und mit Bindestrich (`weimarer-republik`, `arbeit`).
- Dateinamen klein, ohne Leerzeichen.

## Nach jedem Upload, Verschieben oder Löschen einer HTML-Seite (immer, ohne Nachfrage)
1. `pip install --break-system-packages qrcode pillow` (falls nötig)
2. Hat die Seite einen Lehrkraft-Code/Passwort, ihn in `werkzeuge/passwoerter.json` eintragen (Schlüssel = Pfad der Datei). Ohne Eintrag zeigt die Übersicht „–“.
3. `python3 werkzeuge/build_index.py` – erneuert `index.html` und die QR-Codes in `qr/`
4. Alles committen und pushen.
5. Dem Nutzer die direkten Links zu den neuen Seiten nennen.
