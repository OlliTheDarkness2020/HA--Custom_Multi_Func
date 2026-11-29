# GPIO, Command & REST – Home Assistant Custom Integration

<img src="assets/icon.svg" width="64" height="64" alt="">

Custom Integration für Home Assistant zur Anbindung von **GPIO**, **Command-Line** und **REST**-Quellen – komplett über die GUI konfigurierbar.

Custom Home Assistant integration for **GPIO**, **Command-Line**, and **REST** sources – fully configurable through the UI.

## Funktionen / Features

- **GUI-Konfiguration / UI config flow**: Einrichtung und Verwaltung über Einstellungen → Geräte & Dienste.
- **Drei Quelltypen / Three source types**: `GPIO`, `Command`, `REST`.
- **Entitäten / Entities**: `sensor`, `binary_sensor`, `switch`, `cover`, `button` (je nach Quelltyp sinnvoll verfügbar).
- **Debug-Modus / Debug mode**: Zeigt Rohdaten als Attribute an und **blockiert alle Aktionen** (Schalten, Cover-Befehle, Buttons, Schreibbefehle).
- **Abfrageintervall / Scan interval**: Pro Quelle konfigurierbar.
- **JSON-Auswertung / JSON extraction**: Einfacher Pfad wie `data.temperature`, `items[0].value` oder `$.data.value`.
- **REST-Auth**: Keine, Basic Auth, Bearer Token, API-Key Header.
- **Sichere Commands / Safe commands**: Keine Shell-Ausführung; Shell-Operatoren werden blockiert.

## Installation

1. Kopiere den Ordner `custom_components/gpio_command_rest` in dein Home-Assistant-Konfigurationsverzeichnis:
   ```
   <config>/custom_components/gpio_command_rest/
   ```
2. Home Assistant neu starten.
3. Gehe zu **Einstellungen → Geräte & Dienste → Integration hinzufügen** und suche nach **GPIO, Command & REST**.

### HACS (optional)

Das Repository kann als benutzerdefiniertes Repository in HACS eingebunden werden, sofern die Struktur im Repository-Root liegt.

## Konfiguration über GUI / GUI Configuration

### 1. Quelle anlegen
Beim Hinzufügen wählst du den Typ:

| Typ | Beschreibung |
|---|---|
| **GPIO** | Lokale GPIO-Pins (modern über `gpiod`) oder optional Remote-Pigpio. |
| **Command** | Lokale Befehle/Skripte als Abfrage oder Aktion. |
| **REST** | HTTP-Abfragen und HTTP-Aktionen mit optionaler Authentifizierung. |

### 2. Entitäten hinzufügen
Nach dem Anlegen der Quelle: **Integration öffnen → Konfigurieren → Entität hinzufügen**.

Pro Entität kannst du je nach Typ einstellen:
- Name, Icon, Device Class
- JSON-Pfad / Value-Template
- Werttyp (String, Zahl, Boolean, JSON)
- Payloads für ON/OFF bzw. OPEN/CLOSED
- Invertierung
- Plattformspezifische GPIO/Command/REST-Felder

## Debug-Modus

Der Debug-Modus ist pro Quelle aktivierbar.

- **Aktionen blockiert**: `turn_on`, `turn_off`, `press`, `open`, `close`, `stop` werden abgewiesen.
- **Rohdaten sichtbar**: Antwort/Stdout/Stderr/Statuscode/Fehler werden als Entity-Attribute angezeigt.
- **Sinnvoll zum Testen**: Erst Pfade, Payloads und Befehle prüfen, dann Debug-Modus deaktivieren.

## GPIO

### Lokales GPIO (empfohlen)
- Backend: **Local gpiod** (`/dev/gpiochip*`)
- Modernes Interface über libgpiod / Python-`gpiod`.
- Getestetes Ziel: Raspberry Pi / Home Assistant Supervised (abhängig von Systemzugriff auf GPIO-Chip).

> Hinweis: Das Python-Paket `gpiod` und passende Systembibliotheken müssen auf dem Host verfügbar sein. Je nach Setup kann eine manuelle Installation von `libgpiod`/Python-Bindings nötig sein.

### Optional: Remote Pigpio
- Backend: **Remote pigpio**
- Benötigt einen erreichbaren `pigpiod` und das Python-Paket `pigpio`.
- Als optionale/kompatible Alternative gedacht.

### GPIO-Entitäten
- **Binary Sensor**: liest Eingangspin.
- **Switch**: schaltet Ausgangspin, optional Impulsdauer.
- **Cover**: Open/Close/Stop als Pins, optional Impulsdauer.

## Command

- Befehle werden **direkt** ausgeführt (kein Shell-Modus).
- Aus Sicherheitsgründen blockiert: Shell-Operatoren wie `;`, `|`, `&`, `>`, `<`, Backticks, `$`, Klammern etc.
- Keine Shell-Wrapper wie `bash`, `sh`, `cmd`, `powershell`.

Beispiele:
- Sensor/Binary Sensor: `command` oder `command_state`
- Switch: `command_state`, `command_on`, `command_off`
- Button: `command_payload`
- Cover: `command_open`, `command_close`, `command_stop`, optional `command_state`

## REST

- Unterstützt GET/POST/PUT/PATCH/DELETE.
- Authentifizierung: None / Basic / Bearer / API-Key Header.
- Separate State- und Action-URLs möglich.
- Header als JSON oder `Key: Value` pro Zeile.
- Body kann JSON oder Text sein; `{{value}}` kann in Action-Bodies/Commands als Platzhalter verwendet werden.

Beispiele für State-Pfade:
- `temperature`
- `data.attributes.value`
- `items[0].state`

## Sicherheit / Safety

- Debug-Modus blockiert **alle** Aktionen.
- Command-Ausführung ohne Shell.
- REST-Credentials werden in der UI als Passwortfelder behandelt.
- Externe Antworten werden als Daten behandelt; keine Ausführung aus Response-Inhalten.

## Bekannte Grenzen / Known limitations

- GPIO-Cover haben ohne separaten Statussensor standardmäßig unbekannten Zustand.
- Die GPIO-Verfügbarkeit hängt vom Host, Berechtigungen und installierten gpiod/pigpio-Bibliotheken ab.
- Die Options-UI ist bewusst einfach gehalten (Entitäten pro Quelle verwaltbar).

## Entwicklung / Development

Syntaxcheck:

```bash
python -m py_compile custom_components/gpio_command_rest/*.py
```

## Lizenz / License

Siehe Repository-Lizenz, falls vorhanden.
