<?php
/* Lernstand-Server – Schnittstelle für Live-Ranking (Spaß) und Lehrer-Insights.

   Datenschutz:
   - Keine Namen, keine IP-Adressen, keine Gerätedaten. Schüler bekommen beim Start eine zufällige
     Kennung (sid) und – nur wenn sie das Ranking wollen – einen zufälligen Tiernamen.
   - Rohdaten (Sitzungen, Ereignisse) werden nach 12 Stunden automatisch gelöscht.
   - Dauerhaft bleiben nur anonyme Summen je Aufgabe (ls_aufgabe, ls_dauer, ls_falsch) ohne Bezug zu Sitzungen.

   Aufrufe (alle Antworten JSON):
   Schülerseiten (ohne Code):
     GET  ?a=namen&umgebung=...&kurs=...                         -> {namen: [3 freie Spielnamen]}
     POST ?a=start     {umgebung, kurs, ranking, name?}          -> {sid, name|null}
     POST ?a=ereignis  {sid, aufgabe, art, ms?, antwort?, punkte?, station?, typ?, fach?, jahrgang?, afb?}
                       art: start | falsch | geloest | puls
     GET  ?a=rang&sid=...                                         -> {name, platz, von}
   Lehrkraft (Header X-Lehrer-Code):
     GET  ?a=live[&umgebung=...][&kurs=...]                       -> aktive Umgebungen, Stationen, Ranking, Fehler
     GET  ?a=insights[&umgebung=...]                              -> dauerhafte Auswertung je Aufgabe
   Übersicht (index.html) – neue Namen für Seiten, ohne Datenbank (Datei api/_daten/titel.json):
     GET  ?a=titel_liste                                          -> {titel: {pfad: neuer Name}}
     POST ?a=titel_setzen   {pfad, titel}        (Lehrer-Code)    -> leerer Titel = Eintrag löschen
     POST ?a=titel_erledigt {eintraege:[{pfad, titel}]} (Lehrer-Code, GitHub Action nach Übernahme)
   Technik:
     GET  ?a=ping                                                 -> Datenbank erreichbar?
*/
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
header('Referrer-Policy: no-referrer');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Headers: Content-Type, X-Lehrer-Code');
header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
if (($_SERVER['REQUEST_METHOD'] ?? '') === 'OPTIONS') { http_response_code(204); exit; }

const ROHDATEN_STUNDEN = 12;   // danach werden Sitzungen und Ereignisse gelöscht
const AKTIV_MINUTEN = 3;       // so lange gilt eine Sitzung ohne Lebenszeichen als aktiv

function antwort(array $daten, int $status = 200): void {
    http_response_code($status);
    echo json_encode($daten, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function fehler(string $text, int $status = 400): void { antwort(['ok' => false, 'fehler' => $text], $status); }

$cfgDatei = __DIR__ . '/_config.php';
if (!is_file($cfgDatei)) fehler('Server nicht konfiguriert', 500);
$CFG = require $cfgDatei;

function db(): PDO {
    static $pdo = null;
    global $CFG;
    if ($pdo === null) {
        $pdo = new PDO(
            'mysql:host=' . $CFG['DB_HOST'] . ';dbname=' . $CFG['DB_NAME'] . ';charset=utf8mb4',
            $CFG['DB_USER'], $CFG['DB_PASSWORD'],
            [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
             PDO::ATTR_EMULATE_PREPARES => false]
        );
        $pdo->exec("SET time_zone = '+00:00'");
    }
    return $pdo;
}

function schema(): void {
    $sql = [
        "CREATE TABLE IF NOT EXISTS ls_sitzung (
            sid CHAR(24) CHARACTER SET ascii NOT NULL PRIMARY KEY,
            umgebung VARCHAR(160) CHARACTER SET ascii NOT NULL,
            kurs VARCHAR(20) NOT NULL DEFAULT '',
            name VARCHAR(40) NULL,
            ranking TINYINT NOT NULL DEFAULT 0,
            station VARCHAR(60) NULL,
            punkte INT NOT NULL DEFAULT 0,
            geloest INT NOT NULL DEFAULT 0,
            fehler INT NOT NULL DEFAULT 0,
            erstellt DATETIME NOT NULL,
            zuletzt DATETIME NOT NULL,
            INDEX i_umg (umgebung, kurs), INDEX i_zeit (zuletzt)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4",
        "CREATE TABLE IF NOT EXISTS ls_ereignis (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            sid CHAR(24) CHARACTER SET ascii NOT NULL,
            umgebung VARCHAR(160) CHARACTER SET ascii NOT NULL,
            kurs VARCHAR(20) NOT NULL DEFAULT '',
            aufgabe VARCHAR(80) CHARACTER SET ascii NOT NULL,
            art VARCHAR(10) CHARACTER SET ascii NOT NULL,
            zeit DATETIME NOT NULL,
            INDEX i_umg (umgebung, zeit), INDEX i_sid (sid)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4",
        "CREATE TABLE IF NOT EXISTS ls_aufgabe (
            umgebung VARCHAR(160) CHARACTER SET ascii NOT NULL,
            aufgabe VARCHAR(80) CHARACTER SET ascii NOT NULL,
            typ VARCHAR(30) NOT NULL DEFAULT '',
            fach VARCHAR(30) NOT NULL DEFAULT '',
            jahrgang VARCHAR(10) NOT NULL DEFAULT '',
            afb VARCHAR(5) NOT NULL DEFAULT '',
            starts INT NOT NULL DEFAULT 0,
            fehler INT NOT NULL DEFAULT 0,
            geloest INT NOT NULL DEFAULT 0,
            abbrueche INT NOT NULL DEFAULT 0,
            PRIMARY KEY (umgebung, aufgabe)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4",
        "CREATE TABLE IF NOT EXISTS ls_dauer (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            umgebung VARCHAR(160) CHARACTER SET ascii NOT NULL,
            aufgabe VARCHAR(80) CHARACTER SET ascii NOT NULL,
            ms INT NOT NULL,
            INDEX i_auf (umgebung, aufgabe)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4",
        "CREATE TABLE IF NOT EXISTS ls_falsch (
            umgebung VARCHAR(160) CHARACTER SET ascii NOT NULL,
            aufgabe VARCHAR(80) CHARACTER SET ascii NOT NULL,
            antwort VARCHAR(100) NOT NULL,
            anzahl INT NOT NULL DEFAULT 0,
            PRIMARY KEY (umgebung, aufgabe, antwort)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4",
    ];
    foreach ($sql as $s) db()->exec($s);
}

/* Führt $fn aus; fehlt eine Tabelle, wird das Schema angelegt und einmal wiederholt. */
function mitSchema(callable $fn) {
    try { return $fn(); }
    catch (PDOException $e) {
        if (($e->errorInfo[1] ?? 0) !== 1146) throw $e;   // 1146 = Tabelle fehlt
        schema();
        return $fn();
    }
}

/* Rohdaten älter als ROHDATEN_STUNDEN löschen; vorher nicht gelöste Aufgaben als Abbruch zählen. */
function aufraeumen(): void {
    $grenze = 'UTC_TIMESTAMP() - INTERVAL ' . ROHDATEN_STUNDEN . ' HOUR';
    $pdo = db();
    $pdo->exec("UPDATE ls_aufgabe a JOIN (
            SELECT e.umgebung, e.aufgabe, COUNT(DISTINCT e.sid) n
            FROM ls_ereignis e JOIN ls_sitzung s ON s.sid = e.sid
            WHERE s.zuletzt < $grenze AND e.art = 'start'
              AND NOT EXISTS (SELECT 1 FROM ls_ereignis g WHERE g.sid = e.sid AND g.aufgabe = e.aufgabe AND g.art = 'geloest')
            GROUP BY e.umgebung, e.aufgabe) x
        ON a.umgebung = x.umgebung AND a.aufgabe = x.aufgabe
        SET a.abbrueche = a.abbrueche + x.n");
    $pdo->exec("DELETE e FROM ls_ereignis e JOIN ls_sitzung s ON s.sid = e.sid WHERE s.zuletzt < $grenze");
    $pdo->exec("DELETE FROM ls_ereignis WHERE zeit < $grenze - INTERVAL 1 HOUR");
    $pdo->exec("DELETE FROM ls_sitzung WHERE zuletzt < $grenze");
}

function eingabe(): array {
    $roh = file_get_contents('php://input', false, null, 0, 4096);
    $d = json_decode($roh ?: '[]', true);
    return is_array($d) ? $d : [];
}

function text($wert, int $max, string $muster = ''): string {
    $s = trim((string)($wert ?? ''));
    $s = mb_substr($s, 0, $max);
    if ($muster !== '' && !preg_match($muster, $s)) return '';
    return $s;
}

function lehrerPruefen(): void {
    global $CFG;
    $code = (string)($_SERVER['HTTP_X_LEHRER_CODE'] ?? '');
    if ($code === '' || !hash_equals((string)$CFG['LEHRER_CODE'], $code)) {
        usleep(400000);
        fehler('Lehrer-Code falsch', 403);
    }
}

const ID_MUSTER = '/^[A-Za-z0-9_.\/-]+$/';

/* Spielnamen: Adjektiv und Tier mit demselben Anfangsbuchstaben (z. B. „Starker Stier“, „Grüner Gecko“). */
function namenListe(): array {
    static $liste = null;
    if ($liste !== null) return $liste;
    $d = [
        [['aktiv', 'aufmerksam', 'artig'], [['Affe', 'm'], ['Adler', 'm'], ['Ameise', 'f'], ['Alpaka', 'n']]],
        [['bunt', 'bärtig', 'brav', 'blau'], [['Bär', 'm'], ['Biber', 'm'], ['Biene', 'f'], ['Büffel', 'm']]],
        [['eifrig', 'emsig', 'elegant'], [['Eule', 'f'], ['Elefant', 'm'], ['Esel', 'm'], ['Erdmännchen', 'n'], ['Eichhörnchen', 'n']]],
        [['flink', 'fröhlich', 'frech', 'freundlich'], [['Fuchs', 'm'], ['Falke', 'm'], ['Frosch', 'm'], ['Flamingo', 'm'], ['Faultier', 'n']]],
        [['grün', 'gelb', 'gemütlich', 'gewitzt', 'golden'], [['Gecko', 'm'], ['Giraffe', 'f'], ['Gorilla', 'm'], ['Gans', 'f'], ['Gürteltier', 'n']]],
        [['hungrig', 'heiter', 'hellwach'], [['Hase', 'm'], ['Hamster', 'm'], ['Hai', 'm'], ['Hummel', 'f'], ['Huhn', 'n']]],
        [['klug', 'kühn', 'keck', 'kunterbunt'], [['Koala', 'm'], ['Känguru', 'n'], ['Katze', 'f'], ['Kranich', 'm'], ['Krake', 'm']]],
        [['lustig', 'lässig', 'locker', 'listig'], [['Löwe', 'm'], ['Luchs', 'm'], ['Lama', 'n'], ['Libelle', 'f']]],
        [['mutig', 'munter', 'mächtig'], [['Maulwurf', 'm'], ['Möwe', 'f'], ['Murmeltier', 'n'], ['Marder', 'm']]],
        [['pfiffig', 'prächtig', 'putzig'], [['Pinguin', 'm'], ['Panda', 'm'], ['Papagei', 'm'], ['Pony', 'n']]],
        [['rot', 'rasant', 'ruhig'], [['Rabe', 'm'], ['Robbe', 'f'], ['Rentier', 'n'], ['Reh', 'n']]],
        [['stark', 'schlau', 'schnell', 'sanft', 'stolz'], [['Stier', 'm'], ['Seehund', 'm'], ['Schildkröte', 'f'], ['Schaf', 'n'], ['Schwan', 'm']]],
        [['tapfer', 'toll', 'treu'], [['Tiger', 'm'], ['Tukan', 'm'], ['Taube', 'f'], ['Tapir', 'm']]],
        [['wild', 'wach', 'witzig'], [['Wal', 'm'], ['Wolf', 'm'], ['Waschbär', 'm'], ['Wiesel', 'n']]],
        [['zahm', 'zauberhaft', 'zackig'], [['Zebra', 'n'], ['Ziege', 'f'], ['Zaunkönig', 'm']]],
    ];
    $endung = ['m' => 'er', 'f' => 'e', 'n' => 'es'];
    $liste = [];
    foreach ($d as [$adjektive, $tiere]) {
        foreach ($adjektive as $a) {
            foreach ($tiere as [$tier, $g]) $liste[] = ucfirst($a) . $endung[$g] . ' ' . $tier;
        }
    }
    return $liste;
}

function vergebeneNamen(string $umgebung, string $kurs): array {
    $st = db()->prepare("SELECT name FROM ls_sitzung WHERE umgebung = ? AND kurs = ? AND name IS NOT NULL");
    $st->execute([$umgebung, $kurs]);
    return array_flip(array_column($st->fetchAll(), 'name'));
}

/* $anzahl freie Namen, möglichst mit verschiedenen Anfangsbuchstaben */
function freieNamen(string $umgebung, string $kurs, int $anzahl): array {
    $vergeben = vergebeneNamen($umgebung, $kurs);
    $frei = array_values(array_filter(namenListe(), fn($n) => !isset($vergeben[$n])));
    shuffle($frei);
    $aus = []; $buchstaben = [];
    foreach ($frei as $n) {
        $b = mb_substr($n, 0, 1);
        if (isset($buchstaben[$b])) continue;
        $aus[] = $n; $buchstaben[$b] = true;
        if (count($aus) >= $anzahl) return $aus;
    }
    foreach ($frei as $n) { if (!in_array($n, $aus, true)) $aus[] = $n; if (count($aus) >= $anzahl) break; }
    return $aus;
}

$aktion = (string)($_GET['a'] ?? '');

/* ---------- Neue Seitennamen aus der Übersicht (ohne Datenbank) ----------
   Die Datei liegt in api/_daten/ (vom Upload ausgenommen, also bleibt sie bei jedem Push erhalten).
   Die GitHub Action „Titel übernehmen“ schreibt die Namen in die Seiten und meldet sie dann als erledigt. */
const TITEL_DATEI = __DIR__ . '/_daten/titel.json';

function titelLaden(): array {
    $d = is_file(TITEL_DATEI) ? json_decode((string)file_get_contents(TITEL_DATEI), true) : [];
    return is_array($d) ? $d : [];
}

/* Liest, ändert und schreibt die Datei unter Sperre. */
function titelAendern(callable $fn): array {
    $dir = dirname(TITEL_DATEI);
    if (!is_dir($dir)) {
        if (!mkdir($dir, 0750, true)) fehler('Speicherordner fehlt', 500);
        file_put_contents($dir . '/.htaccess', "Require all denied\n");
    }
    $h = fopen(TITEL_DATEI, 'c+');
    if (!$h || !flock($h, LOCK_EX)) fehler('Speichern nicht möglich', 500);
    $d = json_decode((string)stream_get_contents($h), true);
    $d = $fn(is_array($d) ? $d : []);
    ksort($d);
    ftruncate($h, 0); rewind($h);
    fwrite($h, json_encode($d, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT));
    fflush($h); flock($h, LOCK_UN); fclose($h);
    return $d;
}

function titelPfad($wert): string {
    $p = text($wert, 160, '/^[a-z0-9][a-z0-9_.\/-]*\.html$/');
    if ($p === '' || str_contains($p, '..') || $p === 'index.html' || !is_file(dirname(__DIR__) . '/' . $p)) fehler('Seite unbekannt');
    return $p;
}

function titelText($wert): string {
    return text(preg_replace('/[\x00-\x1F\x7F<>]+/u', ' ', (string)($wert ?? '')) ?? '', 120);
}

if (str_starts_with($aktion, 'titel_')) {
    switch ($aktion) {
        case 'titel_liste':
            antwort(['ok' => true, 'titel' => (object)titelLaden()]);
        case 'titel_setzen': {
            lehrerPruefen();
            $d = eingabe();
            $pfad = titelPfad($d['pfad'] ?? '');
            $titel = preg_replace('/\s+/u', ' ', titelText($d['titel'] ?? ''));
            $alle = titelAendern(function (array $t) use ($pfad, $titel) {
                if ($titel === '') unset($t[$pfad]); else $t[$pfad] = $titel;
                return $t;
            });
            antwort(['ok' => true, 'titel' => (object)$alle]);
        }
        case 'titel_erledigt': {
            lehrerPruefen();
            $roh = json_decode((string)file_get_contents('php://input', false, null, 0, 65536), true);
            $liste = is_array($roh['eintraege'] ?? null) ? $roh['eintraege'] : [];
            $alle = titelAendern(function (array $t) use ($liste) {
                foreach ($liste as $e) {
                    $p = (string)($e['pfad'] ?? '');
                    // nur löschen, wenn der Name seitdem nicht erneut geändert wurde
                    if (isset($t[$p]) && $t[$p] === (string)($e['titel'] ?? '')) unset($t[$p]);
                }
                return $t;
            });
            antwort(['ok' => true, 'titel' => (object)$alle]);
        }
        default:
            fehler('unbekannte Aktion', 404);
    }
}

try {
    if (random_int(1, 50) === 1) mitSchema('aufraeumen');

    switch ($aktion) {
        case 'ping':
            try { db()->query("SELECT COUNT(*) FROM ls_sitzung")->fetchColumn(); }
            catch (PDOException $e) {
                // nur der Fehlercode, keine Details (1045 = Zugang abgelehnt, 2002/2005 = Host nicht erreichbar)
                antwort(['ok' => false, 'datenbank' => false, 'code' => (int)($e->errorInfo[1] ?? 0) ?: (int)$e->getCode()], 500);
            }
            antwort(['ok' => true, 'datenbank' => true, 'php' => PHP_VERSION]);

        case 'namen': {
            $umgebung = text($_GET['umgebung'] ?? '', 160, ID_MUSTER);
            if ($umgebung === '') fehler('umgebung fehlt');
            $kurs = text($_GET['kurs'] ?? '', 20);
            $namen = mitSchema(fn() => freieNamen($umgebung, $kurs, 3));
            antwort(['ok' => true, 'namen' => $namen]);
        }

        case 'start': {
            $d = eingabe();
            $umgebung = text($d['umgebung'] ?? '', 160, ID_MUSTER);
            if ($umgebung === '') fehler('umgebung fehlt');
            $kurs = text($d['kurs'] ?? '', 20);
            $ranking = !empty($d['ranking']);
            $wunsch = text($d['name'] ?? '', 40);
            $sid = bin2hex(random_bytes(12));
            $name = mitSchema(function () use ($umgebung, $kurs, $ranking, $wunsch, $sid) {
                $name = null;
                if ($ranking) {
                    $vergeben = vergebeneNamen($umgebung, $kurs);
                    if ($wunsch !== '' && in_array($wunsch, namenListe(), true) && !isset($vergeben[$wunsch])) $name = $wunsch;
                    else $name = freieNamen($umgebung, $kurs, 1)[0] ?? ('Tier ' . random_int(100, 999));
                }
                db()->prepare("INSERT INTO ls_sitzung (sid, umgebung, kurs, name, ranking, erstellt, zuletzt)
                               VALUES (?, ?, ?, ?, ?, UTC_TIMESTAMP(), UTC_TIMESTAMP())")
                    ->execute([$sid, $umgebung, $kurs, $name, $ranking ? 1 : 0]);
                return $name;
            });
            antwort(['ok' => true, 'sid' => $sid, 'name' => $name]);
        }

        case 'ereignis': {
            $d = eingabe();
            $sid = text($d['sid'] ?? '', 24, '/^[a-f0-9]{24}$/');
            $art = text($d['art'] ?? '', 10, '/^(start|falsch|geloest|puls)$/');
            if ($sid === '' || $art === '') fehler('sid oder art fehlt');
            $aufgabe = text($d['aufgabe'] ?? '', 80, ID_MUSTER);
            if ($art !== 'puls' && $aufgabe === '') fehler('aufgabe fehlt');
            mitSchema(function () use ($d, $sid, $art, $aufgabe) {
                $pdo = db();
                $st = $pdo->prepare("SELECT umgebung, kurs FROM ls_sitzung WHERE sid = ?
                                     AND zuletzt > UTC_TIMESTAMP() - INTERVAL " . ROHDATEN_STUNDEN . " HOUR");
                $st->execute([$sid]);
                $s = $st->fetch();
                if (!$s) fehler('Sitzung unbekannt', 404);
                $umg = $s['umgebung'];

                $station = text($d['station'] ?? '', 60);
                $punkte = isset($d['punkte']) ? max(0, min(1000000, (int)$d['punkte'])) : null;
                $pdo->prepare("UPDATE ls_sitzung SET zuletzt = UTC_TIMESTAMP(),
                                 station = IF(? = '', station, ?),
                                 punkte = IFNULL(GREATEST(punkte, ?), punkte),   -- Punkte sinken nie (z. B. nach Neuladen der Seite)
                                 geloest = geloest + ?, fehler = fehler + ?
                               WHERE sid = ?")
                    ->execute([$station, $station, $punkte, $art === 'geloest' ? 1 : 0, $art === 'falsch' ? 1 : 0, $sid]);
                if ($art === 'puls') return;

                $pdo->prepare("INSERT INTO ls_ereignis (sid, umgebung, kurs, aufgabe, art, zeit)
                               VALUES (?, ?, ?, ?, ?, UTC_TIMESTAMP())")
                    ->execute([$sid, $umg, $s['kurs'], $aufgabe, $art]);

                $typ = text($d['typ'] ?? '', 30);
                $fach = text($d['fach'] ?? '', 30);
                $jg = text($d['jahrgang'] ?? '', 10);
                $afb = text($d['afb'] ?? '', 5);
                $pdo->prepare("INSERT INTO ls_aufgabe (umgebung, aufgabe, typ, fach, jahrgang, afb, starts, fehler, geloest)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                               ON DUPLICATE KEY UPDATE
                                 typ = IF(VALUES(typ) = '', typ, VALUES(typ)),
                                 fach = IF(VALUES(fach) = '', fach, VALUES(fach)),
                                 jahrgang = IF(VALUES(jahrgang) = '', jahrgang, VALUES(jahrgang)),
                                 afb = IF(VALUES(afb) = '', afb, VALUES(afb)),
                                 starts = starts + VALUES(starts), fehler = fehler + VALUES(fehler),
                                 geloest = geloest + VALUES(geloest)")
                    ->execute([$umg, $aufgabe, $typ, $fach, $jg, $afb,
                               $art === 'start' ? 1 : 0, $art === 'falsch' ? 1 : 0, $art === 'geloest' ? 1 : 0]);

                if ($art === 'geloest') {
                    $ms = (int)($d['ms'] ?? 0);
                    if ($ms > 0 && $ms < 2 * 3600 * 1000) {
                        $pdo->prepare("INSERT INTO ls_dauer (umgebung, aufgabe, ms) VALUES (?, ?, ?)")
                            ->execute([$umg, $aufgabe, $ms]);
                    }
                }
                if ($art === 'falsch') {
                    $antw = text($d['antwort'] ?? '', 100);
                    if ($antw !== '') {
                        $pdo->prepare("INSERT INTO ls_falsch (umgebung, aufgabe, antwort, anzahl) VALUES (?, ?, ?, 1)
                                       ON DUPLICATE KEY UPDATE anzahl = anzahl + 1")
                            ->execute([$umg, $aufgabe, $antw]);
                    }
                }
            });
            antwort(['ok' => true]);
        }

        case 'rang': {
            $sid = text($_GET['sid'] ?? '', 24, '/^[a-f0-9]{24}$/');
            if ($sid === '') fehler('sid fehlt');
            $r = mitSchema(function () use ($sid) {
                $st = db()->prepare("SELECT umgebung, kurs, name, punkte, ranking FROM ls_sitzung WHERE sid = ?");
                $st->execute([$sid]);
                $s = $st->fetch();
                if (!$s || !$s['ranking']) return null;
                $st = db()->prepare("SELECT COUNT(*) n, SUM(punkte > ?) besser FROM ls_sitzung
                                     WHERE umgebung = ? AND kurs = ? AND ranking = 1");
                $st->execute([$s['punkte'], $s['umgebung'], $s['kurs']]);
                $x = $st->fetch();
                return ['name' => $s['name'], 'punkte' => (int)$s['punkte'],
                        'platz' => (int)$x['besser'] + 1, 'von' => (int)$x['n']];
            });
            if ($r === null) fehler('kein Ranking für diese Sitzung', 404);
            antwort(['ok' => true] + $r);
        }

        case 'live': {
            lehrerPruefen();
            $umgebung = text($_GET['umgebung'] ?? '', 160, ID_MUSTER);
            $kurs = text($_GET['kurs'] ?? '', 20);
            $daten = mitSchema(function () use ($umgebung, $kurs) {
                $pdo = db();
                $liste = $pdo->query("SELECT umgebung, kurs, COUNT(*) gesamt,
                        SUM(zuletzt > UTC_TIMESTAMP() - INTERVAL " . AKTIV_MINUTEN . " MINUTE) aktiv,
                        MAX(zuletzt) zuletzt
                    FROM ls_sitzung GROUP BY umgebung, kurs ORDER BY aktiv DESC, zuletzt DESC")->fetchAll();
                foreach ($liste as &$z) { $z['gesamt'] = (int)$z['gesamt']; $z['aktiv'] = (int)$z['aktiv']; }
                unset($z);
                $out = ['umgebungen' => $liste];
                if ($umgebung !== '') {
                    $w = "umgebung = ?" . ($kurs !== '' ? " AND kurs = ?" : "");
                    $p = $kurs !== '' ? [$umgebung, $kurs] : [$umgebung];
                    $st = $pdo->prepare("SELECT IFNULL(station, '–') station, COUNT(*) n FROM ls_sitzung
                        WHERE $w AND zuletzt > UTC_TIMESTAMP() - INTERVAL " . AKTIV_MINUTEN . " MINUTE
                        GROUP BY station ORDER BY n DESC");
                    $st->execute($p);
                    $out['stationen'] = $st->fetchAll();
                    $st = $pdo->prepare("SELECT name, kurs, punkte, geloest, fehler,
                            zuletzt > UTC_TIMESTAMP() - INTERVAL " . AKTIV_MINUTEN . " MINUTE aktiv
                        FROM ls_sitzung WHERE $w AND ranking = 1 ORDER BY punkte DESC, geloest DESC LIMIT 50");
                    $st->execute($p);
                    $out['ranking'] = array_map(fn($r) => ['name' => $r['name'], 'kurs' => $r['kurs'],
                        'punkte' => (int)$r['punkte'], 'geloest' => (int)$r['geloest'], 'fehler' => (int)$r['fehler'],
                        'aktiv' => (bool)$r['aktiv']], $st->fetchAll());
                    $st = $pdo->prepare("SELECT aufgabe, SUM(art = 'start') starts, SUM(art = 'falsch') fehler,
                            SUM(art = 'geloest') geloest
                        FROM ls_ereignis WHERE $w GROUP BY aufgabe ORDER BY fehler DESC, aufgabe");
                    $st->execute($p);
                    $out['aufgaben'] = array_map(fn($r) => ['aufgabe' => $r['aufgabe'], 'starts' => (int)$r['starts'],
                        'fehler' => (int)$r['fehler'], 'geloest' => (int)$r['geloest']], $st->fetchAll());
                }
                return $out;
            });
            antwort(['ok' => true, 'zeit' => gmdate('c')] + $daten);
        }

        case 'insights': {
            lehrerPruefen();
            $umgebung = text($_GET['umgebung'] ?? '', 160, ID_MUSTER);
            $daten = mitSchema(function () use ($umgebung) {
                $pdo = db();
                $w = $umgebung !== '' ? "WHERE umgebung = ?" : "";
                $p = $umgebung !== '' ? [$umgebung] : [];
                $st = $pdo->prepare("SELECT * FROM ls_aufgabe $w ORDER BY umgebung, aufgabe");
                $st->execute($p);
                $aufgaben = $st->fetchAll();
                $st = $pdo->prepare("SELECT umgebung, aufgabe, ms FROM ls_dauer $w ORDER BY umgebung, aufgabe, ms");
                $st->execute($p);
                $dauer = [];
                foreach ($st->fetchAll() as $r) $dauer[$r['umgebung'] . '|' . $r['aufgabe']][] = (int)$r['ms'];
                $st = $pdo->prepare("SELECT umgebung, aufgabe, antwort, anzahl FROM ls_falsch $w ORDER BY anzahl DESC");
                $st->execute($p);
                $falsch = [];
                foreach ($st->fetchAll() as $r) {
                    $k = $r['umgebung'] . '|' . $r['aufgabe'];
                    if (count($falsch[$k] ?? []) < 3) $falsch[$k][] = ['antwort' => $r['antwort'], 'anzahl' => (int)$r['anzahl']];
                }
                foreach ($aufgaben as &$a) {
                    $k = $a['umgebung'] . '|' . $a['aufgabe'];
                    foreach (['starts', 'fehler', 'geloest', 'abbrueche'] as $f) $a[$f] = (int)$a[$f];
                    $ms = $dauer[$k] ?? [];
                    $n = count($ms);
                    $a['median_ms'] = $n ? ($n % 2 ? $ms[intdiv($n, 2)] : intdiv($ms[$n / 2 - 1] + $ms[$n / 2], 2)) : null;
                    $a['loesungsquote'] = $a['starts'] ? round($a['geloest'] / $a['starts'], 3) : null;
                    $a['fehler_pro_loesung'] = $a['geloest'] ? round($a['fehler'] / $a['geloest'], 2) : null;
                    $a['haeufigste_falsch'] = $falsch[$k] ?? [];
                }
                unset($a);
                return ['aufgaben' => $aufgaben];
            });
            antwort(['ok' => true] + $daten);
        }

        default:
            fehler('unbekannte Aktion', 404);
    }
} catch (PDOException $e) {
    error_log('Lernstand-DB: ' . $e->getMessage());
    fehler('Datenbankfehler', 500);
}
