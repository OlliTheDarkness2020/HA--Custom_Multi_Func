# Sicherheitsaudit – GPIO, Command & REST

| | |
|---|---|
| **Integration** | `gpio_command_rest` 0.7.3 |
| **Code-Stand** | Commit `709f442`, 29.11.2026 |
| **Prüfgegenstand** | 13 Python-Module (2.512 Zeilen), `manifest.json`, CI-Workflow |
| **Datum** | 29.11.2026 |
| **Ergebnis** | Keine kritischen Schwachstellen; 2 mittlere, 6 niedrige, 4 informative Befunde |

> [!IMPORTANT]
> Dieses Audit ersetzt die frühere Fassung vollständig. Es bewertet den aktuellen
> Code-Stand und die tatsächlich vorhandenen Schutzmechanismen – auch dort, wo die
> Erwartung an eine Integration über die reale Absicherung hinausgeht.

## 1. Kurzfassung

Die Integration führt drei Arten von Aktionen aus: lokale Prozesse (Command),
HTTP-Anfragen (REST) und GPIO-Zugriffe. Alle drei werden ausschließlich durch
Konfiguration gesteuert, die ein Home-Assistant-Administrator im Options-Flow
anlegt. Es gibt keine HTTP-Views, keine Webhooks und keine Dienste, die
unerprüfte Eingaben von außen annehmen. Die zentrale Sicherheitsgrenze ist
damit der HA-Administrator – wer sie überwindet, kann ohnehin Befehle auf dem
Host ausführen.

Die gefundenen Schwächen betreffen weniger die Ausführungslogik als die
Nachvollziehbarkeit und Datenhygiene: Debug-Attribute können Rohdaten an alle
angemeldeten Benutzer ausliefern, die Redaktion erkennt gängige
Geheimnisformate nicht, und die Befehlsprüfung ist eine Zeichen-Blocklist, keine
Sandbox. Keine dieser Lücken erlaubt einem Benutzer ohne Admin-Rechte, neue
Befehle oder URLs anzulegen.

| ID | Befund | Schweregrad | Status |
|---|---|---|---|
| S-01 | Debug-Rohdaten für alle Entitätsbetrachter sichtbar | Mittel | Offen |
| S-02 | Redaktion übersieht URL-Zugangsdaten, `Bearer`-Werte und API-Keys im Freitext | Mittel | Offen |
| S-03 | Befehlsfilter ist per Shell- und Interpreter-Aufruf umgehbar | Niedrig | Akzeptiert (dokumentiert) |
| S-04 | Geheimnisse auf der Kommandozeile (Debug-Log, `ps`) | Niedrig | Offen |
| S-05 | Zugangsdaten im Klartext in `.storage`; Formular zeigt gespeicherte Werte | Niedrig | Offen |
| S-06 | `verify_ssl: false` ohne Warnung | Niedrig | Offen |
| S-07 | Remote-pigpio unverschlüsselt und unauthentifiziert | Niedrig | Akzeptiert (dokumentiert) |
| S-08 | Unbegrenzte Antwort- und Ausgabegrößen | Niedrig | Offen |
| S-09 | SSRF ist administrativ by Design | Info | Akzeptiert |
| S-10 | Dienstaufrufe lösen konfigurierte Aktionen aus | Info | Akzeptiert |
| S-11 | CI-Actions nicht auf Commit-SHAs gepinnt | Info | Empfehlung |
| S-12 | Manuelle Installation ohne Signatur/Update-Kanal | Info | Akzeptiert |

## 2. Bedrohungsmodell

### 2.1 Vertrauensgrenzen

| Akteur | Rechte | Relevanz |
|---|---|---|
| HA-Administrator | Options-Flow, Integration neu laden, Befehle/URLs/GPIO-Pins definieren | Vollständige Kontrolle über ausgeführte Befehle – entspricht Codeausführung auf dem Host |
| Angemeldeter HA-Benutzer (nicht Admin) | Zustände lesen, Dienste der Entitäten aufrufen | Kann vorhandene Aktionen auslösen und Debug-Attribute lesen |
| Netzwerk | HTTP-Ziele, pigpiod-Port | MITM bei deaktivierter TLS-Prüfung; Klartext bei pigpio |
| REST-Ziel / Gerät | Liefert Antworten und Header | Kann Speicher füllen, Fehlermeldungen mit Geheimnissen zurückgeben |
| Backup / Config-Import | Enthält Befehle und Zugangsdaten | Eingeschleuste Befehle werden beim Wiederherstellen ausgeführt |
| Host / Container | root im HA-Core-Container | Befehle erben diese Rechte, inklusive Gerätezugriff |

### 2.2 Außerhalb des Geltungsbereichs

- Home-Assistant-Core, Betriebssystem, Container-Isolation und Netzwerk-Firewall
- TLS-Implementierung, Zertifikatsprüfung durch `aiohttp`/`ssl`
- `pigpiod` selbst sowie physische Zugriffe auf GPIO-Pins und Verkabelung
- Verfügbarkeits- und Funktionstests (separat geprüft)

## 3. Prüfmethode

1. **Vollständige manuelle Durchsicht** aller 13 Module, des Manifests und des
   CI-Workflows; Fokus auf Datenfluss von der Konfiguration zu
   `create_subprocess_exec`, `aiohttp` und der GPIO-Abstraktion.
2. **Suche nach gefährlichen Primitiven:** `shell=True`, `os.system`, `eval`,
   `exec`, `pickle`, `yaml.load`, Registrierung von Views/Diensten – keine Treffer.
3. **Nachstellung der Filter und der Redaktion** mit CPython 3.15.2 (lokale
   Kopie von `helpers.py`/`util.py`, siehe Abschnitt 6).
4. **Syntaxprüfung** aller Module mit `python -m compileall`.
5. **CI-Abgleich:** Hassfest erfolgreich auf `709f442`.

> [!NOTE]
> Ein Live-Pentest gegen eine laufende HA-Instanz wurde in diesem Durchgang nicht
> wiederholt. Die frühere Laufzeitprüfung gegen Home Assistant 2026.11.3 bleibt
> gültig für die unveränderten Code-Pfade, ersetzt aber keine dynamische
> Schwachstellenanalyse.

## 4. Befunde

### S-01 · Debug-Rohdaten für alle Entitätsbetrachter · Mittel

**Ort:** `entity.py:99–109`, `util.py:59–79`

Bei aktivem Debug-Modus werden Rohantwort, `stdout`, `stderr` und Antwort-Header
als Zustandsattribute veröffentlicht. Die Redaktion arbeitet ausschließlich über
Schlüsselnamen und eine kurze Markerliste. Ein Antwortkörper mit
`"note": "api_key=abc"` oder ein Header wie `X-Session-Id` bleibt unverändert.
Home Assistant kennt keine entitätsgenaue Leserechte: Jeder angemeldete Benutzer
kann die Attribute über Zustands-API und Entwicklerwerkzeuge auslesen.

**Auswirkung:** Offenlegung von Sitzungs-IDs, Geräte-Tokens oder personenbezogenen
Daten gegenüber Benutzern, die keine Admin-Rechte besitzen – nur wenn Debug
eingeschaltet ist, aber dann dauerhaft und ohne weitere Hürde.

**Empfehlung:** Debug-Rohdaten nicht als Zustandsattribute, sondern über einen
Admin-geschützten Diagnose-Download bereitstellen; alternativ Markerliste
erweitern, URL-Benutzerinformationen entfernen und im UI ausdrücklich warnen.

**Status:** Offen

### S-02 · Redaktion übersieht gängige Geheimnisformate · Mittel

**Ort:** `util.py:59–64`, `entity.py:92–106`, `coordinator.py:446`

`redact_sensitive()` prüft nur die Teilzeichenketten `token`, `secret`,
`password` und `authorization` und ersetzt dann die **gesamte** Zeichenkette.
Dadurch bleiben andere Formen sichtbar (nachgestellt, Abschnitt 6):

- `https://benutzer:hunter2@example.com/api` – Benutzerinformationen in URLs
- `Bearer abc123` ohne das Wort `authorization`
- `api_key=abc123` im Freitext
- Sitzungs-IDs in Header-Namen, die keinen Marker enthalten

Betroffen sind `last_error` (immer sichtbar) sowie `stdout`/`stderr` und
Rohantworten im Debug-Modus. Umgekehrt werden harmlose Fehlermeldungen, die
zufällig `token` enthalten, vollständig unkenntlich gemacht und erschweren die
Fehlersuche.

**Empfehlung:** `_redact_text()` mit gezielten Mustern implementieren
(URL-Benutzerinformationen per `urlsplit`, `Bearer <wert>`, `api_key=`,
`cookie=`, `session=`), Einzelfall-Ersetzung statt Totalschwärzung, dazu
Unit-Tests mit den Beispielen aus Abschnitt 6.

**Status:** Offen

### S-03 · Befehlsfilter ist keine Sandbox · Niedrig

**Ort:** `helpers.py:17–81`

`validate_safe_command()` verbietet Shell-Metazeichen (Semikolon, `&`, `|`, `>`,
`<`, Backtick, `$`), Zeilenumbrüche und Klammern und blockiert einige Shell-Namen. Das verhindert naive Injektion
in einem Shell-Kontext, ist aber keine Ausführungsgrenze: direkte Aufrufe von
`/bin/sh`, `env sh`, `busybox sh`, `python3 -c`, `rm` oder `sudo` werden
akzeptiert, weil der Filter nur das erste Argument gegen eine kurze Liste prüft.

**Auswirkung:** Wer den Options-Flow bearbeiten kann, führt ohnehin beliebigen
Code mit den Rechten des HA-Core-Containers aus (in HAOS: root, inklusive
Gerätezugriff). Das ist by Design, wird aber durch die Formulierung
„safe command“ und „Shell operators are blocked for safety“ leicht
überinterpretiert. Zusätzliches Risiko: eingespielte Backups oder manipulierte
Konfigurationen enthalten Befehle und werden beim Wiederherstellen ausgeführt.

**Empfehlung:** Formulierung auf „keine Shell, keine Sandbox“ korrigieren;
optional eine Positivliste zulässiger Programme einführen; `sudo` und
Interpreter nur bewusst erlauben; Backups wie Zugangsdaten behandeln.

**Status:** Akzeptiert (dokumentiert)

### S-04 · Geheimnisse auf der Kommandozeile · Niedrig

**Ort:** `helpers.py:87`, `helpers.py:90–94`

Der Debug-Logger schreibt die vollständige Argumentliste. Zugleich sind
Argumente über `ps` und `/proc/<pid>/cmdline` für andere Prozesse im Container
sichtbar. Wer ein Token als `curl -H "Authorization: Bearer …"` übergibt,
verbreitet es auf beiden Wegen.

**Empfehlung:** Argumente nicht mehr loggen (oder redigiert); Geheimnisse über
eine Datei mit `0600`, Umgebungsvariablen oder `stdin` übergeben; im README
entsprechend warnen.

**Status:** Offen

### S-05 · Zugangsdaten im Klartext und im Formular · Niedrig

**Ort:** `config_flow.py:396–405`, Speicherung in `core.config_entries`

Passwort, Bearer-Token und API-Key liegen unverschlüsselt in der
Konfigurationsdatei von Home Assistant. Beim Öffnen von „Verbindung bearbeiten“
werden die gespeicherten Werte als Formular-Defaults vorbelegt (Eingabefelder
maskiert, der Wert aber im Request enthalten). Das ist bei
UI-konfigurierten Integrationen üblich, erhöht jedoch die Angriffsfläche von
Backups, Support-Screenshots und Browser-Verlauf.

**Empfehlung:** Geheimnisfelder leer lassen und nur bei Eingabe überschreiben
(„leer = unverändert“); im README auf Backup-Hygiene und minimal berechtigte
Tokens hinweisen.

**Status:** Offen

### S-06 · `verify_ssl: false` ohne Warnung · Niedrig

**Ort:** `coordinator.py:288–289`, `coordinator.py:500–501`, `config_flow.py:384`

Die Option deaktiviert die Zertifikatsprüfung für alle Anfragen der
Konfiguration. Es gibt keinen Hinweis auf die Folge (MITM, gefälschte
Antworten) und keine Möglichkeit, ein eigenes CA-Zertifikat zu hinterlegen.

**Empfehlung:** Warntext im Formular, Standard `true` beibehalten, perspektivisch
eigenes CA-Bundle oder Fingerprint-Pinning anbieten.

**Status:** Offen

### S-07 · Remote-pigpio ohne Transportverschlüsselung · Niedrig

**Ort:** `gpio_backend.py:262–344`

Das pigpio-Protokoll bietet weder TLS noch Authentifizierung. Wer den Port
(Standard 8888) erreicht, kann Pins lesen und schreiben. Die Integration
verbindet sich unverschlüsselt zu `gpio_host:gpio_port`.

**Empfehlung:** Nur `localhost` oder ein dediziertes, per Firewall getrenntes
Netz verwenden; niemals ins Internet veröffentlichen; im README als
Vertrauensgrenze benennen.

**Status:** Akzeptiert (dokumentiert)

### S-08 · Unbegrenzte Antwort- und Ausgabegrößen · Niedrig

**Ort:** `coordinator.py:321–322`, `helpers.py:102–111`

`resp.text()` liest den vollständigen Antwortkörper, `proc.communicate()`
sammelt die komplette Standardausgabe. Ein kompromittiertes REST-Ziel oder ein
fehlgeleiteter Befehl kann damit den Speicher des HA-Prozesses füllen und einen
Neustart erzwingen.

**Empfehlung:** Größenlimit (z. B. 1 MiB) beim Lesen, Abbruch mit klarer
Fehlermeldung und Kürzung der Debug-Ausgabe.

**Status:** Offen

### S-09 · SSRF ist administrativ by Design · Info

**Ort:** `coordinator.py:456–536`

REST-Ziele sind frei wählbar, einschließlich interner Adressen und
Metadaten-Endpunkten. Da nur Administratoren URLs anlegen und keine
benutzergesteuerten URLs verarbeitet werden, ist das kein eigenständiger
Angriffsvektor – wohl aber ein mächtiges Werkzeug für einen kompromittierten
Admin-Account.

**Empfehlung:** Im README als bewusste Funktion dokumentieren; bei Bedarf
Zielhosts per Firewall/Netzsegment begrenzen.

**Status:** Akzeptiert

### S-10 · Dienstaufrufe lösen konfigurierte Aktionen aus · Info

**Ort:** `switch.py`, `button.py`, `cover.py`

Jeder Benutzer, der die Entität bedienen darf, kann `switch.turn_on`,
`button.press` oder Cover-Aktionen auslösen – und damit Befehle, HTTP-Aufrufe
oder GPIO-Schaltungen. Das entspricht dem HA-Berechtigungsmodell, sollte aber
beim Teilen eines Dashboards bedacht werden.

**Empfehlung:** Benutzerkonten und Dashboard-Freigaben restriktiv halten;
Debug-Modus beim Testen aktiv lassen.

**Status:** Akzeptiert

### S-11 · CI-Actions nicht auf Commit-SHAs gepinnt · Info

**Ort:** `.github/workflows/validate.yml:22–34`

`actions/checkout@v4`, `hacs/action@main` und
`home-assistant/actions/hassfest@master` verweisen auf bewegliche Referenzen.
Ein kompromittiertes Upstream-Tag oder ein Force-Push auf `main`/`master`
könnte den Workflow beeinflussen.

**Empfehlung:** Auf vollständige Commit-SHAs pinnen und Aktualisierungen über
Dependabot/Renovate steuern.

**Status:** Empfehlung

### S-12 · Manuelle Installation ohne Signatur · Info

**Ort:** `README.md` (Installation), `manifest.json`

Die Installation erfolgt durch Kopieren des Ordners; es gibt keine Signatur,
keine Prüfsumme und keinen automatischen Update-Kanal. Solange das Repository
privat ist, ist auch der Marketplace-Weg nicht verfügbar.

**Empfehlung:** Releases mit Prüfsummen veröffentlichen, Commit-Hash im README
nennen, Updates bewusst einspielen.

**Status:** Akzeptiert

## 5. Bestätigte Schutzmaßnahmen

- **Keine Shell:** `create_subprocess_exec` mit Argumentliste
  (`helpers.py:90–94`); kein `shell=True`, kein `os.system`.
- **Zentrale Aktionssperre im Debug-Modus:** `coordinator.py:389–394` blockiert
  alle Schreibaktionen, bevor ein Backend aufgerufen wird.
- **Keine dynamische Codeausführung:** kein `eval`, `exec`, `pickle` oder
  `yaml.load`; Wertepfade werden über einen eigenen Tokenizer aufgelöst
  (`helpers.py:130–208`) und nur für Dict-/Listen-Zugriffe verwendet.
- **Keine externen Laufzeitabhängigkeiten:** `requirements: []` im Manifest;
  nur HA-Bordmittel und `aiohttp`.
- **Keine eigenen HTTP-Endpunkte, Views oder Dienste:** Angriffsfläche reduziert
  auf den Options-Flow (Admin) und Entitätsaktionen (HA-Auth).
- **Begrenzte Eingaben:** Intervall 5–86.400 s, Timeout 1–60 s, Pins 0–1.024,
  Puls 0–10.000 ms, Cover-Puls 50–10.000 ms, pigpio-Port 1–65.535
  (`config_flow.py`).
- **Aufräumen:** Beim Entladen werden GPIO-Leitungen freigegeben
  (`__init__.py:142–154`, `gpio_backend.py:93–109`).
- **Eindeutige IDs:** zufällige `uuid4`-Hex-Werte für Entitäten und
  Konfigurationseinträge (`config_flow.py:208`, `config_flow.py:520`).
- **Keine Standard-Logausgabe von Geheimnissen:** Auth-Header werden nicht
  geloggt; die Argumentliste erscheint nur bei Debug-Logging (siehe S-04).

## 6. Nachweise

Lokale Nachstellung mit CPython 3.15.2 gegen eine Kopie von
`helpers.py`/`util.py` (Auszug):

```text
== command validation
ALLOW  /bin/sh -c id
ALLOW  env sh -c id
ALLOW  busybox sh -c id
ALLOW  python3 -c "import os"
ALLOW  rm -rf --no-preserve-root /
ALLOW  sudo systemctl restart home-assistant
BLOCK  echo hi; id              (forbidden shell pattern)
BLOCK  echo $(id)               (forbidden shell pattern)
BLOCK  echo `id`                (forbidden shell pattern)
BLOCK  sh -c id                 (shell executable)

== redaction
'https://user:hunter2@example.com/api' -> unchanged
'Authorization: Bearer abc123'         -> ***redacted***
'Bearer abc123'                        -> unchanged
'api_key=abc123'                       -> unchanged
'password=abc123'                      -> ***redacted***
{'Authorization': ..., 'X-Api-Key': ..., 'Cookie': ...} -> redacted
{'url': 'https://user:hunter2@example.com/x'} -> unchanged
```

Syntaxprüfung:

```text
python -m compileall -q custom_components/gpio_command_rest
compile exit=0
```

CI: Hassfest erfolgreich auf Commit `709f442`; der HACS-Job ist für private
Repositories übersprungen.

## 7. Restrisiken

- Ein kompromittierter HA-Admin-Account bedeutet Codeausführung auf dem Host –
  unabhängig von diesem Audit.
- Debug-Modus bleibt eine bewusste Datenfreigabe; er sollte nach der
  Fehlersuche abgeschaltet werden.
- GPIO- und pigpio-Zugriffe umgehen die HA-Authentifizierung auf Hardware-Ebene.
- Backups enthalten Klartext-Zugangsdaten und ausführbare Befehle.
- Keine unabhängige Krypto- oder Penetrationsprüfung; dieses Audit ist eine
  Code- und Konfigurationsprüfung.

## 8. Empfehlungen (priorisiert)

| Priorität | Maßnahme | Befund |
|---|---|---|
| P1 | Redaktion um URL-Benutzerinformationen, `Bearer`-Werte und API-Keys im Freitext erweitern | S-02 |
| P1 | Debug-Rohdaten nur noch Admin-geschützt (Diagnose) oder deutlich restriktiver | S-01 |
| P2 | Geheimnisfelder im Options-Flow leer lassen („leer = unverändert“) | S-05 |
| P2 | Größenlimits für HTTP-Antworten und Befehlsausgaben | S-08 |
| P2 | Warnung bei `verify_ssl: false`, Standard `true` belassen | S-06 |
| P3 | Formulierung „safe command“ durch „keine Shell, keine Sandbox“ ersetzen | S-03 |
| P3 | Argumente nicht loggen; Geheimnisse über Datei/`stdin` übergeben | S-04 |
| P3 | CI-Actions auf Commit-SHAs pinnen | S-11 |
| P3 | pigpio-Hinweis (nur lokal/Firewall) im README | S-07 |

## 9. Änderungshistorie

| Datum | Änderung |
|---|---|
| 29.11.2026 | Vollständig neu erstellt; Vorgängerfassung gelöscht. Geprüfter Code-Stand: `709f442`. |
