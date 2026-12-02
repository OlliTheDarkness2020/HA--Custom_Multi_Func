# GPIO, Command & REST

<img src="assets/icon.svg" width="72" align="right" alt="">

**Pins, Befehle und REST-APIs als ganz normale Home-Assistant-Entitäten –
eingerichtet komplett über die Oberfläche, ohne YAML.**

<p>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2024.6%2B-41BDF5?logo=homeassistant&logoColor=white">
  <img alt="Version" src="https://img.shields.io/github/v/release/OlliTheDarkness2020/HA--Custom_Multi_Func?label=version&color=blue">
  <img alt="Marketplace" src="https://img.shields.io/badge/Marketplace-Custom-41BDF5?logo=homeassistant&logoColor=white">
  <img alt="Lizenz" src="https://img.shields.io/badge/Lizenz-MIT-green">
</p>

Eine Integration, drei Quellen: lokale GPIO-Pins, lokale Befehle und HTTP-APIs.
Jede Quelle wird ein Gerät, jede Funktion darin eine Entität – Sensor, Binary Sensor,
Switch, Cover oder Button. Abfrageintervall, Fehlerbehandlung und Debug-Modus sind
pro Quelle einstellbar.

---

## Inhalt

- [Installation](#installation)
- [Schnellstart](#schnellstart)
- [Die drei Quelltypen](#die-drei-quelltypen)
- [Entitäten](#entitäten)
- [Werte auswerten](#werte-auswerten)
- [Aktionen](#aktionen)
- [Beispiele](#beispiele)
- [Debug-Modus](#debug-modus)
- [Sicherheit](#sicherheit)
- [Fehlerbehebung](#fehlerbehebung)
- [Grenzen](#grenzen)
- [Entwicklung](#entwicklung)
- [English quick start](#english-quick-start)

---

## Installation

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=OlliTheDarkness2020&repository=HA--Custom_Multi_Func&category=integration)

**Über den Marketplace** (Home Assistant 2026.11+)

1. **Einstellungen → Marketplace** öffnen.
2. Nach **GPIO, Command & REST** suchen.
3. Falls die Integration nicht gelistet ist: oben rechts **Add from link** wählen,
   diese GitHub-URL eintragen und **Add** bestätigen:
   `https://github.com/OlliTheDarkness2020/HA--Custom_Multi_Func`
   Beim ersten Mal fragt der Marketplace nach einer GitHub-Verbindung (Anmeldung
   über GitHub, kein Passwort in Home Assistant).
4. Die Integration auswählen, installieren und Home Assistant neu starten.

**Manuell**

1. Ordner `custom_components/gpio_command_rest` nach `<config>/custom_components/` kopieren.
2. Home Assistant neu starten.

> [!NOTE]
> Seit Home Assistant **2026.11** ist der Marketplace fester Bestandteil
> (Einstellungen → Marketplace) – nichts extra installieren. Der Marketplace
> installiert Integrationen, keine Apps; Apps sind eigenständige Programme neben
> Home Assistant.
>
> Benötigt Home Assistant **2024.6** oder neuer. Von **2024.6 bis 2026.10** wird
> die Integration manuell installiert; unter 2024.6 wird sie nicht unterstützt.
> Eigene Repositories müssen **öffentlich** auf GitHub liegen und eine
> `hacs.json` enthalten. Die Datei behält ihren historischen Namen; der
> Marketplace verlangt sie für die Katalogaufnahme.

---

## Schnellstart

1. **Quelle anlegen:** Einstellungen → Geräte & Dienste → Integration hinzufügen →
   **GPIO, Command & REST**. Typ wählen (`GPIO`, `Command` oder `REST`) und die
   Verbindung konfigurieren.
2. **Entität hinzufügen:** Die Integration öffnen → **Konfigurieren** →
   **Entität hinzufügen** → Plattform wählen.
3. **Felder ausfüllen** – Name, JSON-Pfad/Wertpfad, Befehle bzw. URLs. Die Tabellen unten
   zeigen, was je Plattform gebraucht wird.
4. **Speichern.** Die Entität erscheint sofort; Änderungen an den Optionen laden den
   Eintrag automatisch neu.

**Aufbau:** Ein Eintrag steht für eine Quelle (ein Gerät). Alle Entitäten hängen an
diesem Gerät und werden gemeinsam abgefragt – jede Entität mit ihrem eigenen Pfad,
ihren eigenen Befehlen und Aktionen.

| Einstellung | Standard | Bedeutung |
|---|---|---|
| Abfrageintervall | 30 s (5–86 400) | Wie oft Werte gelesen werden |
| Timeout | 10 s (max. 60) | Abbruch für HTTP-Anfragen und Befehle |
| Debug-Modus | aus | Blockiert Aktionen, zeigt Rohdaten |

---

## Die drei Quelltypen

### GPIO (gpiod)

Liest und schaltet Pins direkt auf dem Host – über **libgpiod** (empfohlen) oder
optional über einen entfernten **pigpio**-Dienst.

| Backend | Voraussetzungen |
|---|---|
| Lokal (`gpiod`) | Paket `gpiod` (wird automatisch installiert), Zugriff auf `/dev/gpiochip*` (Gruppe `gpio`), im Container `--device /dev/gpiochip0` |
| Remote (`pigpio`) | Paket `pigpio` (wird automatisch installiert), erreichbarer `pigpiod` auf dem Zielhost (Standardport `8888`, unverschlüsselt) |

| Feld | Bedeutung |
|---|---|
| Backend | `Lokal (gpiod)` oder `Remote (pigpio)` |
| Chip | Pfad zum Chip, Standard `/dev/gpiochip0` |
| pigpio Host/Port | Nur beim Remote-Backend, Standard `localhost:8888` |
| Pin | Leitungsnummer; auf dem Raspberry Pi entspricht sie der BCM-Nummer |
| Richtung | `in` (lesen) oder `out` (schalten) |
| Pull | `none`, `up` oder `down` (sinnvoll für Eingänge) |
| Active Low | Logik invertieren (z. B. Relaisplatinen) |
| Impulsdauer | `0` = Pegel halten, `> 0` = Impuls in ms und zurück (Cover: mindestens 50 ms) |

> [!IMPORTANT]
> Der Home-Assistant-Prozess braucht Zugriff auf `/dev/gpiochip*` (Benutzer in der
> Gruppe `gpio`); im Container muss der Chip mit `--device /dev/gpiochip0`
> durchgereicht werden. Die Python-Pakete installiert Home Assistant automatisch.
> Auf 32-Bit-ARM (armv7) fehlen `gpiod`-Wheels – dort lädt die Integration nicht.
>
> Beim Remote-Backend zeigt `localhost` im Container auf den Container selbst.
> Für einen pigpiod auf einem anderen Host dessen IP-Adresse eintragen.

Verfügbare Entitäten: **Binary Sensor** (Eingang lesen), **Switch** (Ausgang
schalten, optional mit Impuls), **Cover** (Öffnen/Schließen/Stopp über Pins).

Ein **GPIO-Cover** ist ein Relais und hat **immer** den Zustand `unknown`; eine
Statusquelle gibt es dafür nicht.

### Command

Führt lokale Programme und Skripte aus – **direkt, ohne Shell**.

| Feld | Plattform | Bedeutung |
|---|---|---|
| `command` / `command_state` | Sensor, Binary Sensor | Abfrage des Zustands |
| `command_state` | Switch, Cover | Abfrage des Zustands |
| `command_on` / `command_off` | Switch | Schalten |
| `command_payload` / `command_on` | Button | Aktion beim Drücken (`command_on` als Fallback) |
| `command_open` / `command_close` / `command_stop` | Cover | Fahrbefehle |

> [!WARNING]
> Aus Sicherheitsgründen sind Shell-Zeichen (``; & | > < ` $ ( ) { }``), Zeilenumbrüche
> und die üblichen Shell-Programme (`sh`, `bash`, `cmd`, `powershell`, …) als
> direkter Executable-Aufruf gesperrt. Das ist eine Absicherung gegen einfache
> Fehlkonfiguration, **kein Sandbox-Ersatz**: Absolute Pfade wie `/bin/sh` oder
> Wrapper wie `env sh` erfasst die Prüfung nicht. Befehle laufen als direkter
> Prozessaufruf ohne Shell; mehrere Schritte gehören in ein Skript. Da keine Shell
> läuft, werden `$VAR` und `~` nicht expandiert – **absolute Pfade** sind deshalb
> am zuverlässigsten.

### REST

Holt Werte per HTTP und löst Aktionen per HTTP aus – mit optionaler Authentifizierung.

| Feld | Bedeutung |
|---|---|
| URL / Methode | Abfrage-URL für Sensor und Binary Sensor; Status standardmäßig `GET` |
| Status-URL / -Methode / -Body / -Header | Eigene Statusabfrage; bei Switch/Cover für den Zustand erforderlich, bei Sensor/Binary Sensor optional (überschreibt die URL) |
| ON-/OFF-/Open-/Close-/Stop-URL | Aktions-URL je Entität, jeweils mit Methode und Body; ohne URL schlägt die Aktion fehl |
| Befehls-URL | Aktions-URL beim Button, mit Methode, Body und Headern |
| Authentifizierung | `Keine`, `Basic`, `Bearer` oder `API-Key`-Header |
| Header | Als JSON oder `Key: Value` pro Zeile |
| Body | JSON oder Text; JSON wird automatisch erkannt |
| SSL prüfen | Zertifikatsprüfung, standardmäßig aktiv |

> [!IMPORTANT]
> Die im Verbindungsdialog eingegebene **Quell-URL wird derzeit nicht als
> Fallback verwendet**. Setze die URL bei jedem Sensor/Binary Sensor und die
> Status-URL bei Switch/Cover; jede Aktion braucht ihre eigene URL.

Header werden in dieser Reihenfolge zusammengeführt: Authentifizierung → Quelle →
Entität. Bei gesetzter Status-URL gelten deren Header; die allgemeinen
Entity-Header werden dann nicht zusätzlich verwendet. Bei Aktionen kommen die
Befehls-Header der Entität dazu. Ein Body, der sich als JSON lesen lässt, wird als
JSON gesendet – sonst als Text.

---

## Entitäten

| Plattform | GPIO | Command | REST | Wichtige Felder |
|---|:---:|:---:|:---:|---|
| Sensor | – | ✅ | ✅ | JSON-Pfad/Wertpfad, Werttyp, Maßeinheit, Geräteklasse |
| Binary Sensor | ✅ | ✅ | ✅ | JSON-Pfad/Wertpfad, Werttyp, Payload für AN/AUS, Invertieren |
| Switch | ✅ | ✅ | ✅ | GPIO: Pin; Command/REST: Status-/Lese-Befehl bzw. Status-URL; Schaltbefehle/-URLs |
| Cover | ✅ | ✅ | ✅ | GPIO: Pins, Impulsdauer; Command/REST: Status-/Lese-Befehl bzw. Status-URL; Fahrbefehle |
| Button | – | ✅ | ✅ | Befehl/Payload bzw. Befehls-URL |

Gemeinsame Felder jeder Entität: **Name**, **Icon**, **Geräteklasse**. Sensoren
zusätzlich **Maßeinheit**. Sensor, Binary Sensor, Switch und Cover haben
**JSON-Pfad/Wertpfad** und **Werttyp**; Binary Sensor, Switch und Cover zusätzlich
**Payload für AN/AUS** und **Invertieren**. Beim Cover wird „Wert invertieren“
derzeit nicht ausgewertet.

Ein **Command- oder REST-Switch** gilt als `assumed_state`, wenn keine Statusquelle
konfiguriert ist (nur `command_on`/`command_off` bzw. nur Aktions-URLs).
**GPIO-Switches** lesen den Pin und sind nie `assumed_state`. Ein **GPIO-Cover** ist
ein Relais und hat **immer** den Zustand `unknown`; eine Statusquelle gibt es dafür
nicht.

---

## Werte auswerten

Der **JSON-Pfad/Wertpfad** holt einen einzelnen Wert aus der Antwort. Leer lassen =
komplette Antwort. Punkte und Indizes sind erlaubt, ein führendes `$.` wird
ignoriert.

| Pfad | Antwort (Auszug) | Ergebnis |
|---|---|---|
| *(leer)* | `21.5` | `21.5` |
| `temperature` | `{"temperature": 21.5}` | `21.5` |
| `data.attributes.value` | `{"data": {"attributes": {"value": true}}}` | `true` |
| `items[0].state` | `{"items": [{"state": "on"}]}` | `"on"` |
| `$.data.value` | `{"data": {"value": 7}}` | `7` |

**Werttyp** (Sensor, Binary Sensor, Switch, Cover): `string`, `number`,
`boolean` oder `json`. Bei `boolean` werden `true/false`, `1/0`, `on/off`,
`open/closed`, `high/low`, `yes/no`, `up/down` erkannt. Eigene Payloads für AN/AUS
gibt es nur bei Binary Sensor, Switch und Cover. Am zuverlässigsten funktionieren
sie mit dem Standard-Werttyp `string`; andere Werttypen wandeln den Wert vorher um.
Sensoren kennen keine Payloads.

Fehlt die URL bzw. der Befehl, bleibt die Entität `unknown`.

---

## Aktionen

- **REST-URLs:** Jede Aktion braucht ihre eigene URL; fehlt sie, bricht die Aktion
  mit einer Fehlermeldung ab. Die Quell-URL aus dem Verbindungsdialog wird derzeit
  nicht als Fallback verwendet. Fehlt die Methode, wird `POST` verwendet.
- **Antworten** werden nur ausgewertet, nie ausgeführt.
- **Debug-Modus** blockiert jede Aktion mit einer klaren Fehlermeldung.

---

## Beispiele

### REST-Sensor: Temperatur aus JSON

| Feld | Wert |
|---|---|
| URL | `http://192.168.178.50/api/status` |
| JSON-Pfad/Wertpfad | `data.temperature` |
| Werttyp | `number` |
| Maßeinheit | `°C` |
| Geräteklasse | `temperature` |

Antwort: `{"data": {"temperature": 21.5}}` → Sensor zeigt `21.5 °C`.

Die URL wird pro Sensor gesetzt; die Quell-URL des Eintrags wird derzeit nicht
verwendet.

### Command-Switch: Relais schalten

| Feld | Wert |
|---|---|
| Status-/Lese-Befehl | `cat /etc/relay/state` (Ausgabe `1` oder `0`) |
| Befehl AN | `/usr/local/bin/relay on` |
| Befehl AUS | `/usr/local/bin/relay off` |
| Payload für AN | `1` |

### GPIO: Schalter mit Impuls und Cover

| Entität | Einstellung |
|---|---|
| Switch | Pin `17`, Richtung `out`, Impulsdauer `200` ms |
| Cover | Öffnen `22`, Schließen `23`, Stopp `27`, Impulsdauer `500` ms |

Das GPIO-Cover ist ein Relais und bleibt dauerhaft `unknown`; eine
Statusquelle gibt es dafür nicht.

---

## Debug-Modus

Pro Quelle einschaltbar – ideal beim Einrichten.

- **Alle Aktionen blockiert:** Schalten, Öffnen, Schließen, Stopp und Buttons.
- **Attribute:** `debug_mode`, `source` und bei Fehlern `last_error` sind immer
  sichtbar; `status_code` und `exit_code` erscheinen, sobald vorhanden. Nur im
  Debug-Modus: `raw_response`, `raw_stdout`, `raw_stderr`, `response_headers`.
- **Ablauf:** Lesezugriffe, Pfade und Payloads im Debug-Modus prüfen → Debug-Modus
  ausschalten → Aktionen testen. Im Debug-Modus sind alle Aktionen blockiert.
- Sensible Werte in Headern und Antworten werden vor der Anzeige maskiert.

---

## Sicherheit

- Befehle laufen **ohne Shell**; Shell-Operatoren und die üblichen Shell-Programme
  werden blockiert. Das ist eine Absicherung gegen Fehlkonfiguration, **kein
  Sandbox-Ersatz** – absolute Shell-Pfade und Wrapper werden nicht erfasst.
- Debug-Modus verhindert versehentliche Schaltbefehle beim Testen.
- Zugangsdaten werden in der Oberfläche als Passwortfelder behandelt.
- Antworten externer Systeme werden nur als Daten ausgewertet.
- Details, Befunde und Härtung: [`SECURITY_AUDIT.md`](SECURITY_AUDIT.md).

> [!CAUTION]
> Command- und REST-Quellen laufen mit den Rechten von Home Assistant. Wer die
> Konfiguration ändern darf, kann damit auch Befehle ausführen.

---

## Fehlerbehebung

| Problem | Ursache / Lösung |
|---|---|
| Entität bleibt `unbekannt` | Keine URL/kein Befehl konfiguriert, Antwort leer oder Wert nicht als AN/AUS erkennbar – nicht der Wertepfad selbst |
| `Failed to open GPIO chip` | Chip-Pfad falsch oder fehlende Rechte; Benutzer in Gruppe `gpio`, Container mit `--device` |
| `gpiod ... is not available` / `Unable to install package gpiod` | Paketinstallation fehlgeschlagen (z. B. fehlende Wheels/32-Bit-ARM) – HA-Log prüfen; manuelles `pip install` ist auf HA OS nicht dauerhaft |
| Befehl wird abgelehnt | Shell-Zeichen oder eines der blockierten Shell-Programme enthalten – direkten Befehl mit absolutem Pfad verwenden |
| `HTTP 401` / `403` | Authentifizierung prüfen (Basic/Bearer/API-Key) |
| `HTTP 404` | URL/Status-URL prüfen; die Quell-URL aus dem Verbindungsdialog wird nicht als Fallback verwendet |
| `No URL configured for action` | Aktions-URL fehlt; jede Aktion braucht eine eigene URL |
| `Request timed out` | Timeout erhöhen, Erreichbarkeit des Ziels prüfen |
| SSL-Fehler | Zertifikat erneuern oder „SSL prüfen“ bewusst deaktivieren |
| Cover zeigt `unknown` | Bei GPIO immer normal – ein GPIO-Cover ist ein Relais ohne Statusquelle |

---

## Grenzen

- GPIO-Cover sind immer zustandslos (Relaisbetrieb); eine Statusquelle gibt es dafür nicht.
- Die Quell-URL aus dem Verbindungsdialog wird derzeit nicht als Fallback für Status oder Aktionen verwendet.
- „Wert invertieren“ wird beim Cover derzeit nicht ausgewertet.
- GPIO hängt von Host, Rechten und installierten Bibliotheken ab.
- Ein Abfrageintervall gilt für die ganze Quelle, nicht pro Entität.
- Die Options-Oberfläche bleibt bewusst schlank: Entitäten werden pro Quelle verwaltet.

---

## Entwicklung

```bash
python -m py_compile custom_components/gpio_command_rest/*.py
```

Jeder Push läuft durch **hassfest** und die Marketplace-Validierung (GitHub
Actions). Die Integration nutzt den Config- und Options-Flow, einen
`DataUpdateCoordinator` und `runtime_data`.

```text
custom_components/gpio_command_rest/
├── __init__.py          Setup und Plattform-Setup
├── config_flow.py        Einrichtung und Optionen
├── coordinator.py        Polling und Aktionen
├── entity.py             Basis-Entität und Attribute
├── gpio_backend.py       gpiod / pigpio
├── helpers.py            Befehle, JSON-Pfade, Header
├── util.py               Werte, Redaction
├── sensor.py · binary_sensor.py · switch.py · cover.py · button.py
├── translations/         Deutsch und Englisch
└── brand/                Icon und Logo
```

---

## Lizenz

MIT – siehe [LICENSE](LICENSE).

<details>
<summary><strong>English quick start</strong></summary>

One integration, three sources: **GPIO**, **Command**, **REST** – fully configured in
the UI, no YAML.

**Install:** Home Assistant 2026.11+ → **Settings → Marketplace** → search for
**GPIO, Command & REST**, or use **Add from link** with this repository URL →
install → restart. Custom repositories must be public on GitHub and include a
`hacs.json` (historic filename required by the catalog). The Marketplace installs
integrations, not apps. For Home Assistant 2024.6–2026.10, copy
`custom_components/gpio_command_rest` into `<config>/custom_components/` and
restart. Home Assistant older than 2024.6 is not supported.

**Use:** Add the integration, pick a source type, then open it → **Configure** →
**Add entity**. Each entity has its own value path, commands or URLs.

| Platform | GPIO | Command | REST |
|---|:---:|:---:|:---:|
| Sensor | – | ✅ | ✅ |
| Binary Sensor | ✅ | ✅ | ✅ |
| Switch | ✅ | ✅ | ✅ |
| Cover | ✅ | ✅ | ✅ |
| Button | – | ✅ | ✅ |

**GPIO covers** are relays and always show `unknown`; there is no status source for
them.

**Commands** run directly without a shell. Shell operators and common shell programs
are blocked as a safeguard, not as a sandbox; absolute shell paths and wrappers are
not caught. **REST** supports Basic, Bearer and API-key auth. The connection URL is
not used as a fallback: each entity needs its own URL or status URL, and every
action needs its own action URL. **Debug mode** blocks all actions and exposes raw
responses for setup. Security notes:
[SECURITY_AUDIT.md](SECURITY_AUDIT.md).

MIT licensed.

</details>
