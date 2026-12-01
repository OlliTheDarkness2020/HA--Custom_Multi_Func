# GPIO, Command & REST

<img src="assets/icon.svg" width="72" align="right" alt="">

**Pins, Shell-Kommandos und REST-APIs als ganz normale Home-Assistant-Entitäten –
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
2. Oben rechts **Add from link** wählen und diese GitHub-URL eintragen:
   `https://github.com/OlliTheDarkness2020/HA--Custom_Multi_Func`
3. **Add** bestätigen. Beim ersten Mal fragt der Marketplace nach einer
   GitHub-Verbindung (Anmeldung über GitHub, kein Passwort in Home Assistant).
4. **GPIO, Command & REST** auswählen, installieren und Home Assistant neu starten.

**Manuell**

1. Ordner `custom_components/gpio_command_rest` nach `<config>/custom_components/` kopieren.
2. Home Assistant neu starten.

> [!NOTE]
> **HACS gibt es nicht mehr:** Seit Home Assistant **2026.11** ist der
> Marketplace fester Bestandteil (Einstellungen → Marketplace) – nichts extra
> installieren. Der Marketplace installiert Integrationen, keine Apps; Apps
> (früher Add-ons) sind eigenständige Programme neben Home Assistant.
>
> Benötigt Home Assistant **2024.6** oder neuer; ältere Versionen installieren
> manuell. Eigene Repositories müssen **öffentlich** auf GitHub liegen und eine
> `hacs.json` enthalten.

---

## Schnellstart

1. **Quelle anlegen:** Einstellungen → Geräte & Dienste → Integration hinzufügen →
   **GPIO, Command & REST**. Typ wählen (`GPIO`, `Command` oder `REST`) und die
   Verbindung konfigurieren.
2. **Entität hinzufügen:** Die Integration öffnen → **Konfigurieren** →
   **Entität hinzufügen** → Plattform wählen.
3. **Felder ausfüllen** – Name, Wertepfad, Befehle bzw. URLs. Die Tabellen unten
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
| Pull | `none`, `up` oder `down` (nur Eingänge) |
| Active Low | Logik invertieren (z. B. Relaisplatinen) |
| Impulsdauer | `0` = Pegel halten, `> 0` = Impuls in ms und zurück |

> [!IMPORTANT]
> Der Home-Assistant-Prozess braucht Zugriff auf `/dev/gpiochip*` (Benutzer in der
> Gruppe `gpio`); im Container muss der Chip mit `--device /dev/gpiochip0`
> durchgereicht werden. Die Python-Pakete installiert Home Assistant automatisch.
> Auf 32-Bit-ARM (armv7) fehlen `gpiod`-Wheels – dort lädt die Integration nicht.

Verfügbare Entitäten: **Binary Sensor** (Eingang lesen), **Switch** (Ausgang
schalten, optional mit Impuls), **Cover** (Öffnen/Schließen/Stopp über Pins).

### Command

Führt lokale Programme und Skripte aus – **direkt, ohne Shell**.

| Feld | Plattform | Bedeutung |
|---|---|---|
| `command` / `command_state` | Sensor, Binary Sensor, Switch, Cover | Abfrage des Zustands |
| `command_on` / `command_off` | Switch | Schalten |
| `command_payload` | Button | Aktion beim Drücken |
| `command_open` / `command_close` / `command_stop` | Cover | Fahrbefehle |

> [!WARNING]
> Aus Sicherheitsgründen sind Shell-Zeichen (``; & | > < ` $ ( ) { }``), Zeilenumbrüche
> und Shell-Programme (`sh`, `bash`, `cmd`, `powershell`, …) gesperrt. Befehle laufen
> als direkter Prozessaufruf; mehrere Schritte gehören in ein Skript. Weil `$`
> blockiert ist, immer **absolute Pfade** verwenden.

### REST

Holt Werte per HTTP und löst Aktionen per HTTP aus – mit optionaler Authentifizierung.

| Feld | Bedeutung |
|---|---|
| URL / Methode | Standard-URL der Quelle; Status nutzt `GET`, Aktionen `POST` |
| State-URL / -Methode / -Body / -Header | Eigene Abfrage pro Entität (überschreibt die Quelle) |
| ON-/OFF-/Open-/Close-/Stop-URL | Aktionen je Entität, jeweils mit Methode und Body |
| Authentifizierung | `Keine`, `Basic`, `Bearer` oder `API-Key`-Header |
| Header | Als JSON oder `Key: Value` pro Zeile |
| Body | JSON oder Text; JSON wird automatisch erkannt |
| SSL prüfen | Zertifikatsprüfung, standardmäßig aktiv |

Header werden zusammengeführt: Authentifizierung → Quelle → Entität. Ein Body, der
sich als JSON lesen lässt, wird als JSON gesendet – sonst als Text.

---

## Entitäten

| Plattform | GPIO | Command | REST | Wichtige Felder |
|---|:---:|:---:|:---:|---|
| Sensor | – | ✅ | ✅ | Wertepfad, Werttyp, Einheit, Device Class |
| Binary Sensor | ✅ | ✅ | ✅ | Wertepfad, Payload für AN/AUS, Invertieren |
| Switch | ✅ | ✅ | ✅ | Schaltbefehle bzw. -URLs, Statusquelle |
| Cover | ✅ | ✅ | ✅ | Öffnen/Schließen/Stopp, Impulsdauer |
| Button | – | ✅ | ✅ | Payload bzw. URL |

Gemeinsame Felder jeder Entität: **Name**, **Icon**, **Device Class**. Sensoren
zusätzlich **Einheit** und **Wertepfad**; Binary Sensors und Switches zusätzlich
**Payload ON/OFF** und **Invertieren**.

Ein **Switch** gilt als `assumed_state`, wenn keine Statusquelle konfiguriert ist
(nur `command_on`/`command_off` bzw. nur Aktions-URLs). Ein **GPIO-Cover** hat ohne
separate Statusquelle erwartungsgemäß den Zustand `unknown` – es ist ein Relais.

---

## Werte auswerten

Der Wertepfad holt einen einzelnen Wert aus der Antwort. Leer lassen = komplette
Antwort. Punkte und Indizes sind erlaubt, ein führendes `$.` wird ignoriert.

| Pfad | Antwort (Auszug) | Ergebnis |
|---|---|---|
| *(leer)* | `21.5` | `21.5` |
| `temperature` | `{"temperature": 21.5}` | `21.5` |
| `data.attributes.value` | `{"data": {"attributes": {"value": true}}}` | `true` |
| `items[0].state` | `{"items": [{"state": "on"}]}` | `"on"` |
| `$.data.value` | `{"data": {"value": 7}}` | `7` |

**Werttyp** (Sensor): `string`, `number`, `boolean` oder `json`. Bei `boolean`
werden zuerst die konfigurierten Payloads verglichen, danach `true/false`, `1/0`,
`on/off`, `open/closed`, `high/low`, `yes/no`, `up/down`.

---

## Aktionen

- **REST-Fallbacks:** Fehlt eine Aktions-URL, greift die Command-URL und danach die
  Quell-URL. Fehlt die Methode, wird `POST` verwendet.
- **Antworten** werden nur ausgewertet, nie ausgeführt.
- **Debug-Modus** blockiert jede Aktion mit einer klaren Fehlermeldung.

---

## Beispiele

### REST-Sensor: Temperatur aus JSON

| Feld | Wert |
|---|---|
| URL | `http://192.168.178.50/api/status` |
| Wertepfad | `data.temperature` |
| Werttyp | `number` |
| Einheit | `°C` |
| Device Class | `temperature` |

Antwort: `{"data": {"temperature": 21.5}}` → Sensor zeigt `21.5 °C`.

### Command-Switch: Relais schalten

| Feld | Wert |
|---|---|
| Statusbefehl | `cat /etc/relay/state` (Ausgabe `1` oder `0`) |
| Command ON | `/usr/local/bin/relay on` |
| Command OFF | `/usr/local/bin/relay off` |
| Payload ON | `1` |

### GPIO: Schalter mit Impuls und Cover

| Entität | Einstellung |
|---|---|
| Switch | Pin `17`, Richtung `out`, Impulsdauer `200` ms |
| Cover | Öffnen `22`, Schließen `23`, Stopp `27`, Impulsdauer `500` ms |

---

## Debug-Modus

Pro Quelle einschaltbar – ideal beim Einrichten.

- **Alle Aktionen blockiert:** Schalten, Öffnen, Schließen, Stopp und Buttons.
- **Rohdaten als Attribute:** `raw_response`, `raw_stdout`, `raw_stderr`,
  `status_code`, `exit_code`, `response_headers`, `last_error`.
- **Ablauf:** Pfade, Payloads und Befehle prüfen → Debug-Modus ausschalten → fertig.
- Sensible Werte in Headern und Antworten werden vor der Anzeige maskiert.

---

## Sicherheit

- Befehle laufen **ohne Shell**; Shell-Operatoren und Shell-Programme sind gesperrt.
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
| Entität bleibt `unbekannt` | Kein Wertepfad bzw. keine Statusquelle gesetzt – Pfad prüfen, Debug-Modus einschalten |
| `Failed to open GPIO chip` | Chip-Pfad falsch oder fehlende Rechte; Benutzer in Gruppe `gpio`, Container mit `--device` |
| `No module named gpiod` | Paketinstallation fehlgeschlagen (z. B. 32-Bit-ARM) – HA-Log prüfen; `gpiod` ggf. manuell installieren |
| Befehl wird abgelehnt | Shell-Zeichen oder Shell-Programm enthalten – direkten Befehl mit absolutem Pfad verwenden |
| `HTTP 401` / `403` | Authentifizierung prüfen (Basic/Bearer/API-Key) |
| `HTTP 404` | URL prüfen; Status-URL überschreibt die Quell-URL |
| `Request timed out` | Timeout erhöhen, Erreichbarkeit des Ziels prüfen |
| SSL-Fehler | Zertifikat erneuern oder „SSL prüfen“ bewusst deaktivieren |
| Cover zeigt `unknown` | Bei GPIO ohne Statusquelle normal |

---

## Grenzen

- GPIO-Cover sind ohne separaten Statussensor zustandslos (Relaisbetrieb).
- GPIO hängt von Host, Rechten und installierten Bibliotheken ab.
- Ein Abfrageintervall gilt für die ganze Quelle, nicht pro Entität.
- Die Options-Oberfläche bleibt bewusst schlank: Entitäten werden pro Quelle verwaltet.

---

## Entwicklung

```bash
python -m py_compile custom_components/gpio_command_rest/*.py
```

Jeder Push läuft durch **hassfest** (GitHub Actions). Die Integration nutzt den
Config- und Options-Flow, einen `DataUpdateCoordinator` und `runtime_data`.

```text
custom_components/gpio_command_rest/
├── __init__.py          Setup, Coordinator, Plattformen
├── config_flow.py        Einrichtung und Optionen
├── coordinator.py        Polling und Aktionen
├── gpio_backend.py       gpiod / pigpio
├── helpers.py            Befehle, JSON-Pfade, Header
├── util.py               Werte, Redaction
└── sensor.py · binary_sensor.py · switch.py · cover.py · button.py
```

---

## Lizenz

MIT – siehe [LICENSE](LICENSE).

<details>
<summary><strong>English quick start</strong></summary>

One integration, three sources: **GPIO**, **Command**, **REST** – fully configured in
the UI, no YAML.

**Install:** Home Assistant 2026.11+ → **Settings → Marketplace** → **Add from link**
→ paste this repository URL → install → restart. Custom repositories must be public
on GitHub and include a `hacs.json`. HACS no longer exists; the Marketplace replaces
it, and it installs integrations, not apps (apps are separate programs). On older
versions, copy `custom_components/gpio_command_rest` into
`<config>/custom_components/` and restart. Requires Home Assistant 2024.6+.

**Use:** Add the integration, pick a source type, then open it → **Configure** →
**Add entity**. Each entity has its own value path, commands or URLs.

| Platform | GPIO | Command | REST |
|---|:---:|:---:|:---:|
| Sensor | – | ✅ | ✅ |
| Binary Sensor | ✅ | ✅ | ✅ |
| Switch | ✅ | ✅ | ✅ |
| Cover | ✅ | ✅ | ✅ |
| Button | – | ✅ | ✅ |

**Commands** run directly without a shell; shell operators and shells are blocked.
**REST** supports Basic, Bearer and API-key auth. **Debug mode** blocks all actions and
exposes raw responses for setup. Security notes: [SECURITY_AUDIT.md](SECURITY_AUDIT.md).

MIT licensed.

</details>
