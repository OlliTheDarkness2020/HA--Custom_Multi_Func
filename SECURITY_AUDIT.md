# Sicherheitsaudit – GPIO, Command & REST Integration

**Gegenstand:** `custom_components/gpio_command_rest`
**Stand:** Version `0.7.3`
**Methode:** manuelle Code-Review, Datenflussanalyse (Config-Entry → Coordinator → Entity/Attribut),
gezielte Negativtests, Abgleich mit den Home-Assistant-APIs (`async_get_clientsession`,
`runtime_data`, OptionsFlow). Testbasis: 4 Stub-Suiten mit 241 Checks (kein echtes HA in der
Testumgebung verfügbar, siehe Abschnitt *Grenzen*).

**Bedrohungsmodell:** Angreifer ist (a) ein Nutzer mit HA-Adminrechten, (b) eine Person mit
Lesezugriff auf das HA-Dateisystem oder Backups, (c) eine kompromittierte Gegenstelle im Netz,
(d) ein Angreifer über manipulierte Debug-Ausgaben. Der HA-Kern selbst ist nicht Teil des Modells.

## Übersicht

| ID | Schwere | Befund | Status |
|---|---|---|---|
| S-01 | **Kritisch (by design)** | Command-Backend führt beliebige Programme mit HA-Prozessrechten aus | dokumentieren |
| S-02 | **Hoch** | Secrets im Klartext im Config-Entry und in den Options | offen |
| S-03 | Mittel | Debug-Redaction ist Heuristik: Over- und Under-Redaction | offen |
| S-04 | Mittel | `verify_ssl=False` zulässig | offen (bewusst) |
| S-05 | Mittel | Command-Denylist bricht legitime Befehle, keine Allowlist | offen |
| S-06 | Niedrig | Timeout killt nur den direkten Prozess, keine Prozessgruppe | offen |
| S-07 | Niedrig | Fehler-/Debug-Attribute können interne URLs und Rohdaten zeigen | offen |
| S-08 | Niedrig | GPIO-Pin-Validierung inkonsistent (`0` nur beim Stop-Pin als „unset“) | offen |
| S-09 | Niedrig | CI-Actions nicht auf SHA gepinnt | offen |
| S-10 | Info | Freie URLs (SSRF/HTTP) – admin-konfiguriert, bewusst | akzeptiert |
| S-11 | Info | Keine `!secret`-Unterstützung, kein Secret-Speicher | dokumentieren |
| S-12 | Info | Toter Code (`_optional_int`, `ATTR_LAST_UPDATE`) | offen |

## Befunde

### S-01 · Kritisch (by design): Command-Backend = Codeausführung mit HA-Rechten

`helpers.py` startet über `asyncio.create_subprocess_exec` ein beliebiges Programm. Es gibt
**kein `shell=True`** (gut), aber der Prozess erbt Umgebung und Rechte des HA-Prozesses:
`SUPERVISOR_TOKEN`, `/config/.storage/` (inklusive der Daten aller anderen Integrationen und
`secrets.yaml`), gegebenenfalls den Docker-Socket. Wer eine Command-Entity konfigurieren darf,
hat damit faktisch Add-on-/Host-Rechte.

**Bewertung:** Für diese Integrationsklasse unvermeidbar, muss aber klar dokumentiert sein.
**Empfehlung:** Warnhinweis in README und `strings.json` („Commands laufen mit HA-Rechten; nur
vertrauenswürdige Befehle eintragen“), optional ein Schalter zum Aktivieren des Command-Backends
und ein restriktiver Ausführungspfad (`/usr/bin`, `/usr/local/bin`).

### S-02 · Hoch: Secrets im Klartext

`password`, `bearer_token`, `api_key_value` und `headers` (inklusive `Authorization`/`Cookie`)
werden unverschlüsselt in `.storage/core.config_entries` gespeichert – sowohl in `data` als auch
in `options`. Jeder mit Lesezugriff auf Backups, Snapshots oder das Dateisystem liest sie im
Klartext. HA unterstützt `!secret` nur in YAML; der Flow bietet keine Secret-Referenzen, und die
Integration dokumentiert diese Einschränkung nicht.

**Empfehlung:** im README explizit benennen (Secrets liegen im Klartext in HA-Backups), optional
der Hinweis, statt eines Passworts einen kurzlebigen API-Key zu verwenden. Kein Logging von
`entry.data`/`entry.options` (aktuell auch nicht vorhanden – gut).

### S-03 · Mittel: Redaction ist nur eine Heuristik

`util.py` prüft **Werte** auf die Substrings `token|secret|password|authorization`:

- **Over-Redaction:** ein Payload-Feld `{"token_type": "Bearer"}` oder ein Log-Text mit
  „password“ macht den gesamten String zu `***redacted***` – die Diagnose wird unmöglich
  (in den Tests bestätigt).
- **Under-Redaction:** `{"session": "...", "x-auth": "...", "key": "..."}` bleibt sichtbar.
  `redact_debug_value` greift bei Dict-Keys (`api_key`, `cookie`, `credential`), aber Freitext-Bodies
  werden nur per Substring geprüft. Ein Token ohne diese Wörter im Body landet ungeschwärzt als
  `raw_stdout`/`raw_response` im Debug-Attribut.

**Empfehlung:** strikt nach Key redigieren (kein Wert-Substring), Marker-Liste erweitern
(`auth`, `session`, `key`, `x-api-key`); Body-Redaction optional abschalten und im UI-Warntext
auf „Debug enthält Rohdaten“ hinweisen.

### S-04 · Mittel: `verify_ssl=False`

`coordinator.py` übergibt `verify_ssl` an `async_get_clientsession`. Korrekt implementiert
(HA cached Sessions pro `verify_ssl` – geprüft für 2024.6 und 2025.8), aber deaktiviert effektiv
die TLS-Prüfung inklusive Schutz vor Man-in-the-Middle. Standard ist `True`.
**Empfehlung:** beibehalten, im UI-Text deutlicher warnen („nur für selbstsignierte Zertifikate
im LAN“).

### S-05 · Mittel: Denylist statt Allowlist, bricht legitime Befehle

`helpers.py` blockiert ``; & | > < ` $ ( ) { }`` sowie CR/LF. Da kein Shell-Interpreter involviert
ist, handelt es sich um Defense-in-Depth, nicht um die eigentliche Injection-Abwehr. Nebenwirkung:
Windows-Pfade (`C:\Program Files (x86)\...`) und Klammern sind nicht ausführbar, `shlex(posix=True)`
zerlegt Backslashes. Nutzer weichen dann erfahrungsgemäß auf Wrapper-Skripte aus – schlecht für
die Nachvollziehbarkeit.

**Empfehlung:** Allowlist konfigurierbarer Executables (Pfadliste), Denylist nur als Zusatz;
plattformspezifisches Splitting (`posix=False` unter Windows) oder Array-Eingabe statt String.

### S-06 · Niedrig: Timeout beendet keine Kindprozesse

`helpers.py` ruft `proc.kill()`; Kindprozesse des gestarteten Programms (zum Beispiel `python` →
Subprozess) laufen weiter. Bei häufig fehlschlagenden Entities sammeln sich Prozesse.
**Empfehlung:** Start in eigener Prozessgruppe (`start_new_session=True`) und `os.killpg`.

### S-07 · Niedrig: Fehlertexte in Attributen

`entity.py` schreibt `last_error` sowie im Debug-Modus `raw_response`, `response_headers`,
`raw_stdout`/`raw_stderr` in die Entity-Attribute. Diese landen in der HA-Datenbank, in Logs und
gegebenenfalls in Dashboards oder Screenshots. Enthalten sie interne URLs, Basic-Auth-Header oder
Payloads, ist das eine Informationsoffenlegung gegenüber allen HA-Nutzern, die die Entity sehen
dürfen (nicht nur Admins).

**Empfehlung:** Debug-Rohdaten nur ins Log (mit Redaction) statt in Attribute; Error-Attribute
auf den Fehlertyp kürzen.

### S-08 · Niedrig: GPIO-Pin-Validierung inkonsistent

`config_flow.py` behandelt nur `gpio_cover_stop_pin` mit `0` als „nicht gesetzt“; `gpio_pin`,
`gpio_cover_open_pin` und `gpio_cover_close_pin` akzeptieren `0`. Das Backend lehnt ungültige Pins
zur Laufzeit ab (`ValueError` → `last_error`), der Flow validiert aber nicht gegen den Chip-Bereich.
**Empfehlung:** einheitliche Regel für `0` plus Bereichsprüfung.

### S-09 · Niedrig: CI-Supply-Chain

`.github/workflows/validate.yml` nutzt `actions/checkout@v4`, `hacs/action@main` und
`home-assistant/actions/hassfest@master` – Tags/Branches, keine SHA-Pins. Ein kompromittiertes
Upstream-Repository (oder ein verschobener Tag) kann den Workflow beeinflussen. Die
`permissions` sind korrekt minimal (`contents: read`). **Empfehlung:** SHAs pinnen (Dependabot
aktualisiert).

### S-10 bis S-12 · Info

- **S-10:** URLs sind frei wählbar (http/https, internes Netz, HTTP ohne TLS). Bewusst und
  admin-konfiguriert; `aiohttp` unterstützt kein `file://`, daher kein lokaler Dateizugriff.
- **S-11:** `!secret` wird nicht unterstützt; Secrets müssen im Flow eingegeben werden (siehe S-02).
- **S-12:** `_optional_int` (`config_flow.py`) und `ATTR_LAST_UPDATE` (`const.py`) sind ungenutzt –
  kein Sicherheitsrisiko, aber irreführend (`last_update` wird nie gesetzt, `EntityResult.timestamp`
  bleibt `None`).

## Positive Feststellungen

- **Keine Shell:** `create_subprocess_exec` ohne `shell=True`, kein `eval`/`exec`, kein dynamischer
  Import, keine Pickles.
- **Kein Netzwerk-Listener:** Die Integration öffnet keinen Port; angreifbar nur über HA-UI und
  Config-Entry.
- **TLS standardmäßig aktiv**, `verify_ssl` explizit pro Entry.
- **Keine Secret-Logs:** `_LOGGER.debug` loggt weder `entry.data` noch Passwörter; das
  Kommando-Log zeigt nur die Argumente (kann Secrets in Argumenten enthalten – Randfall).
- **Header-Redaction nach Key** funktioniert (`Authorization`, `cookie`, `api_key`, `credential`).
- **HA-APIs korrekt:** `runtime_data`, `ConfigEntryNotReady`, `async_config_entry_first_refresh`,
  `async_on_unload`, Session-Cache pro `verify_ssl`.
- **Fehlerbehandlung:** REST-/Command-/GPIO-Fehler werden zu `EntityResult(ok=False)`, ein kaputter
  Endpunkt reißt nicht den gesamten Coordinator mit.
- **Repo privat**, keine Secrets oder Testartefakte im Git-Verlauf, `.gitignore` deckt Caches und
  virtuelle Umgebungen ab.

## Grenzen dieses Audits

- Kein echtes Home Assistant, `aiohttp`, `voluptuous` oder `gpiod` in der Testumgebung verfügbar →
  die Tests laufen gegen Stubs. Flow- und Entity-Verhalten ist damit logisch, nicht im
  HA-Runtime verifiziert. Empfehlung: einmaliger Smoke-Test aller drei Entry-Typen in einer echten
  HA-Instanz (Testcontainer).
- `asyncio.create_subprocess_exec` mit Pipes ist in der Sandbox nicht ausführbar → Subprozess-Pfade
  wurden über einen Fake-Transport getestet, nicht real.
- Kein dynamisches Testen (Fuzzing) der REST-Parser; `parse_headers`/JSON-Handling wurden gezielt,
  aber nicht erschöpfend geprüft.
- GPIO-Hardware (gpiod/pigpio) nur gegen Fakes; reale Pin- und Timing-Semantik ungeprüft.

## Fazit

Die Integration ist handwerklich solide und hat keine klassischen Injection-Lücken (keine Shell,
kein `eval`, kein offener Port). Das strukturelle Risiko liegt in der Natur der Sache:
Command-Entities sind Codeausführung mit HA-Rechten (S-01), Secrets liegen im Klartext (S-02), und
die Debug-Ausgabe ist nur heuristisch geschützt (S-03). Diese drei Punkte sollten vor einer
breiteren Veröffentlichung dokumentiert (S-01/S-02) beziehungsweise verbessert (S-03) werden; die
übrigen Befunde sind Härtung.
## Nachtrag: Live-Verifikation gegen HA 2026.11.3

Zusätzlich gegen die echte Laufzeit geprüft: Wegwerf-Container aus demselben Image wie die
laufende Instanz (`ghcr.io/home-assistant/raspberrypi4-64-homeassistant:2026.11.3`, Python
3.14.10, aiohttp 3.14.5, voluptuous 0.13.0 mit HA-`probatio`-Shim; Host: Raspberry Pi 4, gpiod
2.2.0, Container-gpiod 2.6.0). Die laufende HA-Instanz und `/config` blieben unverändert, es
wurde kein Container der Live-Instanz angefasst.

- **110/110 Runtime-Checks im HA-Image:** Imports, Manifest/HACS, Übersetzungen (en/de deckungsgleich
  mit `strings.json`), echte voluptuous-Schemas (User-Step, 3 Verbindungs- und 15
  Entity-Kombinationen), echte `ConfigEntry`-Objekte, `async_setup_entry`/`async_unload_entry`
  inklusive Plattform-Forwarding und Update-Listener, Entity-Attribute und Redaction, REST-Polling
  und -Aktionen gegen einen echten lokalen aiohttp-Server (Basic-Auth, Header-Merge, Templates,
  404/500, Timeout, Debug-Sperre) sowie das Kommando-Backend über echte Subprozesse (Exit 0/1,
  Shell-Blocklist, Timeout, fehlendes Binary).
- **13/13 GPIO-Checks auf dem Host**, ausschließlich lesend auf einer freien, unbenutzten Leitung:
  Chip öffnen, Chip-Info lesen, Eingang konfigurieren und lesen, Fehlerfälle, Factory,
  Remote-pigpio-Fehlerbild. Es wurde kein Ausgang geschrieben und kein Pin umgeschaltet.
- **GPIO-Backend zusätzlich im Container** mit `--device /dev/gpiochip0` real geprüft (Python 3.14,
  gpiod 2.6.0): Setup, Konfiguration als Eingang, Lesen, Fehlerfall, sauberes Release.
- Beim Live-Test behoben: (1) REST-Timeouts lieferten eine leere Fehlermeldung, weil
  `str(asyncio.TimeoutError())` leer ist – jetzt `Request timed out after Ns`; (2) der Coordinator
  erhält das `config_entry` explizit (HA 2026.11 verlangt das für `async_config_entry_first_refresh`,
  sonst `ConfigEntryError`; bisher griff nur der ContextVar-Fallback).
- Damit sind die früheren Grenzen („nur Stubs“) für REST, Kommandos, Flows, Entities und GPIO
  aufgehoben. Offen bleiben Langzeit-/Lasttests (z. B. mehrtägiges Polling) und das Verhalten
  realer Endgeräte an den Pins.
