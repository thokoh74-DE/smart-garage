# Smart Garage

🇬🇧 [English Version](README.md)

<!-- Badges -->
<p align="center">

[![HACS Custom][hacs-badge]][hacs-url]
[![GitHub Release][release-badge]][release-url]
[![License][license-badge]][license-url]
[![Hassfest][hassfest-badge]][hassfest-url]
[![HACS Validation][hacs-val-badge]][hacs-val-url]
[![CodeQL][codeql-badge]][codeql-url]
[![Downloads][downloads-badge]][release-url]

</p>

<!-- Logo -->
<p align="center">
  <img src="brand/logo.png" width="300" alt="Smart Garage – Öffnen · Schließen · Belüften · Überwachen"/>
</p>

<p align="center">
  <b>Home Assistant Custom Integration für impulsgesteuerte Garagentore</b><br>
  <sub>Öffnen · Schließen · Belüften · Überwachen — vollautomatisch, vollständig lokal</sub>
</p>

<!-- HACS Install Button -->
<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=thokoh74-DE&repository=smart-garage&category=integration">
    <img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="In HACS öffnen" height="40"/>
  </a>
  &nbsp;&nbsp;
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=smart_garage">
    <img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Integration hinzufügen" height="40"/>
  </a>
</p>

---

## 🏠 Was ist Smart Garage?

Smart Garage steuert **impulsgesteuerte Garagentore** — also Tore, bei denen ein einzelner Relaisimpuls folgenden Zyklus durchläuft:

> **Auf → Stop → Zu → Stop → Auf → …**

Anders als einfache Ein/Aus-Schalter verwendet Smart Garage eine **impulszählende State Machine**, die jederzeit weiß, wo das Tor steht — auch nach einem HA-Neustart, auch bei Bedienung über den physischen Taster, auch bei Stopp mitten in der Fahrt.

Entwickelt für **Homematic IP** Hardware, aber kompatibel mit **jedem impulsgesteuerten Garagentorantrieb**, der eine Home Assistant Switch- oder Button-Entity hat.

---

## ✨ Hauptfunktionen

<table>
<tr>
<td width="60">🚪</td>
<td><b>Impulsbasierte Torsteuerung</b><br>Impulszählende State Machine mit Sync-Punkten von Endschaltern. Kennt den exakten Torzustand jederzeit.</td>
</tr>
<tr>
<td>📍</td>
<td><b>Live-Position</b><br>Schätzt die Position während der Fahrt anhand der Fahrzeit. Zeigt „Position 45%" bei Stopp mitten in der Fahrt.</td>
</tr>
<tr>
<td>💾</td>
<td><b>Zustandsspeicherung</b><br>Überlebt HA-Neustarts. Stellt Sync-Zustand und Impulszähler über RestoreEntity wieder her.</td>
</tr>
<tr>
<td>🌬️</td>
<td><b>Lüftungssteuerung</b> (optional)<br>Öffnet das Tor automatisch einen kleinen Spalt basierend auf absoluter Luftfeuchtigkeit. Berücksichtigt Anwesenheit und Tageslicht. Manueller Schalter inklusive.</td>
</tr>
<tr>
<td>🌧️</td>
<td><b>Regen-Automatik</b> (optional)<br>Schließt das Tor bei Regen. Konfigurierbare Verzögerung. Push-Benachrichtigung vor dem Schließen.</td>
</tr>
<tr>
<td>🛡️</td>
<td><b>Versehentliches-Öffnen-Schutz</b><br>Erkennt, wenn sich das Tor deutlich über den Lüftungsspalt hinaus bewegt — bestätigt durch den oberen Endschalter oder anhaltende Vibration über einem Schwellwert — und schließt automatisch mit Benachrichtigung. Löst nur aus, wenn die Lüftungsstellung automatisch (feuchtebasiert) oder über den manuellen Lüftungsschalter erreicht wurde und das Tor danach übersteuert. Löst nie aus bei einem expliziten Öffnen-Befehl (UI, Service-Call oder physischer Taster), auch nicht aus der Lüftungsstellung heraus.</td>
</tr>
<tr>
<td>📡</td>
<td><b>Aktor-Überwachung</b><br>Warnt, wenn der Schaltaktor nicht erreichbar ist und das Tor geöffnet ist. Alle Entities werden als „nicht verfügbar" markiert.</td>
</tr>
<tr>
<td>🔘</td>
<td><b>Externer Taster</b><br>Erkennt physische Tasterbetätigungen und aktualisiert die State Machine entsprechend.</td>
</tr>
<tr>
<td>📊</td>
<td><b>Diagnose</b><br>Vollständiger State-Dump als Download von der Geräteseite. Spiegel-Sensoren für Dashboard-Anzeige.</td>
</tr>
<tr>
<td>🌍</td>
<td><b>Zweisprachig</b><br>Vollständige Deutsch + Englisch Übersetzungen. Entity-IDs immer auf Englisch. Anzeigenamen folgen der HA-Spracheinstellung.</td>
</tr>
</table>

---

## 📋 Voraussetzungen

| Komponente | Erforderlich? | Zweck |
|:-----------|:-------------:|:------|
| **Switch- oder Button-Entity** | ✅ Erforderlich | Schaltet den Garagentorantrieb (z.B. HmIP-PCBS) |
| Endschalter — unten | ⭐ Empfohlen | Bestätigt geschlossene Position (z.B. HmIP-FCI6 ch1) |
| Endschalter — oben | ⭐ Empfohlen | Bestätigt geöffnete Position (z.B. HmIP-FCI6 ch2) |
| Erschütterungssensor | 💡 Optional | Bewegungserkennung + Sicherheit (z.B. HmIP-STV) |
| Externer Taster | 💡 Optional | Erkennung physischer Tasterbetätigung |
| Temperatur + Feuchte — innen | 💡 Optional | Aktiviert Lüftungssteuerung |
| Temperatur + Feuchte — außen | 💡 Optional | Aktiviert Lüftungssteuerung |
| Regensensor | 💡 Optional | Aktiviert Regen-Automatik |
| Anwesenheits-Entity | 💡 Optional | Lüftung nur bei Anwesenheit |
| Benachrichtigungs-Service | 💡 Optional | Push-Nachrichten für Sicherheitsereignisse |

> 💡 **Sanfte Degradierung**: Die Integration funktioniert auch nur mit einem Steuerungsschalter. Jeder optionale Sensor fügt Funktionen hinzu. Ohne Klima-Sensoren → keine Lüftung. Ohne Regensensor → keine Regen-Automatik. Die Entities für deaktivierte Funktionen werden einfach nicht erstellt.

---

## 📦 Installation

### Über HACS (empfohlen)

<a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=thokoh74-DE&repository=smart-garage&category=integration">
  <img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="In HACS öffnen"/>
</a>

**Oder manuell:**
1. HACS öffnen → **Integrationen** → ⋮ → **Benutzerdefinierte Repositories**
2. URL: `https://github.com/thokoh74-DE/smart-garage`
3. Kategorie: **Integration**
4. Nach **Smart Garage** suchen → Installieren → HA neustarten

### Manuelle Installation

1. [Neuestes Release](https://github.com/thokoh74-DE/smart-garage/releases) herunterladen
2. `custom_components/smart_garage/` nach `config/custom_components/` kopieren
3. Home Assistant neustarten

---

## ⚙️ Einrichtung

<a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=smart_garage">
  <img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Integration hinzufügen"/>
</a>

**Oder:** Einstellungen → Geräte & Dienste → Integration hinzufügen → **Smart Garage**

### 5-Schritte-Assistent

<details>
<summary><b>Schritt 1 — Grundeinstellungen</b></summary>

![Schritt 1: Grundeinstellungen](docs/screenshots/step1_basic.png)

| Feld | Beschreibung |
|:-----|:-------------|
| **Name / Präfix** | Wird zum Gerätenamen und Präfix aller Entity-IDs (z.B. „Garagentor" → `cover.garagentor`, `sensor.garagentor_impulszahler`). Standard je nach HA-Sprache. |
| **Steuerungsschalter** | Die Switch- oder Button-Entity, die den Garagentorantrieb schaltet (z.B. `switch.hm_schaltaktor_garagentor`). |
| **Impulsdauer** | Wie lange das Relais pro Impuls AN bleibt (in ms). Standard: 300 ms. |
| **Impulspause** | Mindest-Wartezeit zwischen zwei aufeinanderfolgenden Impulsen (in Sekunden). Erhöhen, wenn der Aktor Impulse verschluckt. Standard: 1,0 s, empfohlen für Homematic IP: 1,5–2,0 s. |
| **Impulsausführung abwarten** | Wartet, bis der Aktor jeden Schaltbefehl ausgeführt hat, bevor die Impulspause beginnt, und zählt fehlgeschlagene Impulse nicht mit. Einschalten, wenn Impulse zu schnell aufeinander folgen, z.B. bei WLAN-Aktoren wie Shelly. Standard: aus (bisheriges Verhalten). Bei langsamen Aktoren können Impulse und Lüftungsspalt etwas länger werden. |
| **Maximale Wartezeit** | Wie lange höchstens auf einen Schaltbefehl gewartet wird (1–60 s, Standard: 5 s). Danach gilt er als fehlgeschlagen. Ein Stopp-Befehl kann sich dadurch entsprechend verzögern. Wirkt nur, wenn „Impulsausführung abwarten" eingeschaltet ist. |
</details>

<details>
<summary><b>Schritt 2 — Positionssensoren (alle optional)</b></summary>

![Schritt 2: Positionssensoren](docs/screenshots/step2_sensors.png)

| Feld | Beschreibung |
|:-----|:-------------|
| **Endschalter unten** | Binary Sensor, der bestätigt, dass das Tor vollständig geschlossen ist (z.B. HmIP-FCI6 ch1). |
| **Invertieren (OFF = geschlossen)** | Aktivieren, wenn der Sensor OFF meldet, wenn das Tor geschlossen ist (typisch für Homematic IP). |
| **Endschalter oben** | Binary Sensor, der bestätigt, dass das Tor vollständig geöffnet ist (z.B. HmIP-FCI6 ch2). |
| **Invertieren (OFF = offen)** | Aktivieren, wenn der Sensor OFF meldet, wenn das Tor offen ist. |
| **Erschütterungssensor** | Erkennt Torbewegung. Wird für den Versehentliches-Öffnen-Schutz benötigt. |
| **Fahrzeit** | Wie lange das Tor von komplett geschlossen bis komplett geöffnet braucht (in Sekunden). Wird für die Positionsschätzung verwendet. |
| **Externer Taster** | Event- oder Binary-Sensor für die Erkennung physischer Tasterbetätigung. |
</details>

<details>
<summary><b>Schritt 3 — Sicherheit</b></summary>

![Schritt 3: Sicherheit](docs/screenshots/step3_safety.png)

| Feld | Beschreibung |
|:-----|:-------------|
| **Versehentliches-Öffnen-Schutz** | Wenn aktiviert, erkennt er, wenn das Tor sich während der Lüftung zu weit bewegt, und schließt automatisch. |
| **Vibrationsschwelle** | Wie viele Sekunden der Erschütterungssensor aktiv sein muss, bevor die Sicherheitsprüfung auslöst. |
| **Schließverzögerung** | Sekunden Wartezeit vor dem automatischen Schließen nach erkanntem versehentlichen Öffnen. Gibt Zeit für die Benachrichtigung. |

> Benachrichtigungen werden hier nicht konfiguriert — nach der Einrichtung über das ⚙️-Zahnrad → **Benachrichtigungen** einen Kanal wählen (siehe unten).
</details>

<details>
<summary><b>Schritt 4 — Lüftung</b></summary>

![Schritt 4: Lüftung](docs/screenshots/step4_ventilation.png)

Aktiviert oder deaktiviert die Lüftungssteuerung. Wenn aktiviert, erscheint ein fünfter Schritt für Klima-Sensoren.
</details>

<details>
<summary><b>Schritt 5 — Klima-Sensoren & Schwellwerte (alle optional)</b></summary>

![Schritt 5: Klima-Sensoren](docs/screenshots/step5_climate.png)

| Feld | Beschreibung |
|:-----|:-------------|
| **Temperatur innen** | Temperatursensor in der Garage. Wird zusammen mit dem Feuchte-Sensor für die Berechnung der absoluten Luftfeuchtigkeit benötigt. |
| **Feuchte innen** | Relativer Feuchte-Sensor in der Garage (%). |
| **Temperatur außen** | Temperatursensor im Außenbereich. |
| **Feuchte außen** | Relativer Feuchte-Sensor im Außenbereich (%). |
| **Regensensor** | Binary Sensor (ON = es regnet). Wird kein Sensor ausgewählt, ist die Regen-Automatik deaktiviert. |
| **Feuchte-Schwelle** | Mindest-Luftfeuchtigkeit (relativ, %) im Innenraum, ab der gelüftet werden darf. Typisch für Garagen: 50–55%. Niedrigerer Wert = häufiger lüften. |
| **AH-Differenz** | Absolute Feuchte (AH) = tatsächliche Wassermenge in der Luft (g/m³), unabhängig von der Temperatur. Dieser Schwellwert gibt an, um wie viel g/m³ die Innenluft feuchter sein muss als die Außenluft, damit gelüftet wird. Höherer Wert = seltener, aber effektiver. Empfohlen: 3–5 g/m³. Siehe [Wie die Lüftungssteuerung funktioniert](#-wie-die-lüftungssteuerung-funktioniert). |
| **Öffnungsdauer** | Wie lange der Motor beim Öffnen in die Lüftungsstellung läuft (0,1–10 s, in 0,1-s-Schritten). Standard: 1,0 s. 1,5 s ≈ 7–10 cm Spalt. Unter 0,5 s ignorieren manche Antriebe den Stoppimpuls und das Tor fährt weiter auf. Beim Testen deshalb das Tor beobachten. |
| **Bis zum Auslösen des unteren Endschalters öffnen** | Standard: aus. Öffnet beim Lüften, bis der untere Endschalter auslöst (das Tor nicht mehr als geschlossen meldet), und stoppt dann sofort. Die Öffnungsdauer wird dabei nicht beachtet. Löst er nicht innerhalb von 5 s aus, wird das Tor gestoppt und eine Meldung gesendet. Ohne unteren Endschalter oder wenn er beim Start nicht verfügbar ist, gilt die Öffnungsdauer. |
| **Prüfintervall** | Wie oft die Feuchte-Werte geprüft und die Lüftungsempfehlung neu berechnet wird. |
| **Anwesenheit** | Gruppe, Person oder Sensor. Die automatische Lüftung öffnet nur, wenn jemand zuhause ist. Wird keine Entity ausgewählt, wird die Anwesenheit nicht geprüft. |
| **Regen-Schließverzögerung** | Minuten Wartezeit, bevor das Tor bei Regen automatisch geschlossen wird. Verhindert, dass ein gerade erst geöffnetes Tor sofort wieder zugeht. 0 = sofort schließen. Empfohlen: 2–5 Min. |
</details>

### Nachträgliche Konfiguration

Nach der Einrichtung: ⚙️ Zahnrad-Symbol → **Menü mit 5 unabhängigen Bereichen**. Nur bearbeiten, was nötig ist.

| Bereich | Umfasst |
|:--------|:--------|
| **Grundeinstellungen** | Steuerungs-Schalter, Impulsdauer/-pause und die Aktor-Nichterreichbarkeit-Toleranz (siehe unten). |
| **Positionssensoren** | Endschalter, Invertierung, Fahrzeit, externer Taster. |
| **Sicherheit** | Versehentliches-Öffnen-Schutz, Vibrationsschwelle, Schließverzögerung. |
| **Benachrichtigungen** | Benachrichtigungskanal wählen — siehe unten. |
| **Lüftung** | Aktivieren/deaktivieren, danach Klima-Sensoren und Schwellwerte, falls aktiviert. |

#### Benachrichtigungen

Einer von drei Kanälen:

| Kanal | Verhalten |
|:------|:----------|
| **Keine** | Fallback auf eine persistente Home-Assistant-Benachrichtigung. |
| **Standard notify-Service** | Freitext `domain.service` (z.B. `notify.mobile_app_thomas`), erhält `title`/`message`. |
| **[Notify HA Plus](https://github.com/thokoh74-DE/notify_ha_plus)** | Ruft `notify_ha_plus.send_notification` direkt auf, mit eigenen Einstellungen: Zielgruppe(n), Stumm, Priorität, Tag. `critical` wird automatisch je nach Meldung gesetzt (z.B. immer `true` bei versehentlichem Öffnen). |

Alle Benachrichtigungen (beide Kanäle) werden zweisprachig versendet — Deutsch und Englisch gemeinsam in einem Titel/Text, z.B. *"Regen - Tor schließt / Rain - closing door"*.

#### Aktor-Nichterreichbarkeit Toleranz

Homematic-Aktoren kommunizieren per Funk und müssen einen Befehl gelegentlich wiederholen, bevor eine Bestätigung eintrifft — währenddessen kann die Steuerungs-Schalter-Entity kurz „unavailable" melden. Die **Aktor-Nichterreichbarkeit Toleranz** (Standard 5s, einstellbar 0–60s unter *Grundeinstellungen*) verlangt, dass der Aktor so lange ununterbrochen nicht verfügbar ist, bevor er als wirklich nicht erreichbar gilt und eine kritische Benachrichtigung feuert — verhindert Fehlalarme durch normale Funk-Retries. Die Wiederherstellung wird immer sofort erkannt, ohne Verzögerung. Bei `0` verhält es sich wie zuvor (sofortiges Kippen).

---

## 📊 Entities

### Steuerung

| Entity | Typ | Erstellt |
|:-------|:----|:---------|
| *(Gerätename)* | `cover` | Immer |
| Belüftung Automatik | `switch` | Bei aktivierter Lüftung |
| Regen Automatik | `switch` | Bei konfiguriertem Regensensor |
| Manuelle Lüftung | `switch` | Bei aktivierter Lüftung |

### Sensoren

| Entity | Typ | Erstellt |
|:-------|:----|:---------|
| Lüftungsempfehlung | `sensor` | Bei konfigurierten Klima-Sensoren |
| Abs. Feuchte Innen / Außen | `sensor` | Bei konfigurierten Klima-Sensoren |
| Taupunkt Innen / Außen | `sensor` | Bei konfigurierten Klima-Sensoren |
| Belüftung aktiv | `binary_sensor` | Bei aktivierter Lüftung |
| Aktor erreichbar | `binary_sensor` | Immer |

### Diagnose

| Entity | Typ | Beschreibung |
|:-------|:----|:-------------|
| Aktueller Zustand | `sensor` | Menschenlesbarer Zustand mit Position (z.B. „Position 45%") |
| Letzter Fahrbefehl | `sensor` | Letzte Zustandsänderung (übersetzter Enum) |
| Letzter Befehl | `sensor` | Letzter Benutzerbefehl (übersetzter Enum) |
| Impulszähler | `sensor` | Anzahl gesendeter Impulse seit dem letzten bestätigten Endschalter-Sync; setzt sich auf 0 zurück, sobald das Tor vollständig geschlossen oder geöffnet ist |
| Endschalter unten / oben | `binary_sensor` | Spiegelt Hardware-Sensorstatus; Icon-Einfärbung im Dashboard via `state_color` möglich |
| Erschütterungssensor | `sensor` | Spiegelt Hardware-Sensorstatus |
| Schaltaktor | `sensor` | Spiegelt Hardware-Sensorstatus |
| Lüftungsautomatik Status | `sensor` | Bei aktivierter Lüftung mit Klima-Sensoren. Zeigt, was die Automatik tut oder warum sie nicht startet (z.B. „Niemand zuhause“, „Lüften nicht empfohlen“, „Öffnet bei nächster Prüfung“). Die Attribute enthalten Messwerte, Schwellen, den Zustand der Anwesenheits-Entity sowie letzte und nächste Prüfung |

---

## 🔧 Funktionsweise

### Der Impulsmotor-Zyklus

```
Ab GESCHLOSSEN:
  Impuls 1 → ÖFFNET       Impuls 2 → GESTOPPT
  Impuls 3 → SCHLIEẞT     Impuls 4 → GESTOPPT
  Impuls 5 → ÖFFNET       (Zyklus wiederholt sich)

Ab GEÖFFNET:
  Impuls 1 → SCHLIEẞT     Impuls 2 → GESTOPPT
  Impuls 3 → ÖFFNET       Impuls 4 → GESTOPPT
  Impuls 5 → SCHLIEẞT     (Zyklus wiederholt sich)
```

### Impulszählende State Machine

Die Integration speichert zwei Werte:
- **Sync-Zustand** — letzte bestätigte Position vom Endschalter (`GESCHLOSSEN` oder `GEÖFFNET`)
- **Impulszähler** — Anzahl Impulse seit dem letzten Sync

Aktueller Torzustand = **`Sync-Zustand + (Impulszähler - 1) mod 4`**

Wenn ein Endschalter auslöst → Zähler wird auf 0 zurückgesetzt (neuer Sync-Punkt).

### Positionsberechnung

Während der Fahrt: `Position = verstrichene_Zeit ÷ Fahrzeit × 100%`

Die Position wird relativ zu einer **Basislinie berechnet, die zu Beginn jeder Bewegung erfasst wird** — nicht immer ausgehend von 0% oder 100%. Das ist wichtig bei wiederholten Stop-Umkehr-Zyklen: Öffnen, Stoppen, erneut Öffnen setzt die Berechnung korrekt an der zuletzt bekannten Position fort, statt sie auf eine volle 0–100%-Fahrt zurückzusetzen.

Sind Endschalter konfiguriert, nimmt die Integration **niemals** an, dass das Tor seine Endposition erreicht hat — sie wartet auf die Sensorbestätigung.

### Multi-Impuls-Befehle

| Von → Nach | Impulse | Sequenz |
|:-----------|:-------:|:--------|
| Geschlossen → Öffnet | 1 | Auf |
| Öffnet → Gestoppt | 1 | Stop |
| Gestoppt (oben) → Schließt | 1 | Zu |
| Gestoppt (oben) → Öffnet | 3 | Zu → Stop → Auf |
| Gestoppt (unten) → Schließt | 3 | Auf → Stop → Zu |
| Schließt → Öffnet | 2 | Stop → Auf |

Alle Multi-Impuls-Sequenzen laufen einmal gestartet immer vollständig durch — siehe [Befehlsserialisierung](#befehlsserialisierung) unten für den Umgang mit überlappenden Befehlen.

### Befehlsserialisierung

Ein neuer Befehl während einer laufenden Multi-Impuls-Sequenz (z.B. einer Zu→Stop→Auf-Umkehr) konnte früher dazu führen, dass Impulse zweier überlappender Befehle gleichzeitig gesendet wurden — der Impulszähler geriet dadurch außer Sync mit der echten Torposition. Jeder Befehl läuft jetzt unter einer exklusiven Sperre:

1. Ein neuer Befehl wartet, bis ein laufender Befehl vollständig abgeschlossen ist, bevor er startet.
2. Multi-Impuls-Sequenzen laufen immer ungestört bis zum Ende durch — sie werden nie mitten in der Sequenz unterbrochen.
3. Erst wenn der vorherige Befehl vollständig fertig ist, startet der neue Befehl und handelt auf Basis des tatsächlichen, resultierenden Torzustands.

Das garantiert, dass sich Impulse zweier Befehle niemals vermischen können. Der Kompromiss ist eine kleine Verzögerung (höchstens ein paar Impulspausen, typischerweise deutlich unter 2 Sekunden), falls ein neuer Befehl während einer laufenden Multi-Impuls-Sequenz eintrifft — ein deutlich sichereres und vorhersehbareres Verhalten, als zu versuchen, Impulse mitten im Ablauf zu unterbrechen.

Du kannst das am **Impulszähler**-Diagnosesensor live mitverfolgen: Er erhöht sich mit jedem gesendeten Impuls und setzt sich auf 0 zurück, sobald ein Endschalter bestätigt, dass das Tor vollständig geschlossen oder geöffnet ist — so lässt sich jederzeit prüfen, ob die interne Zählung mit der echten Torposition übereinstimmt.

---

## 🔌 Unterstützte Hardware

### Getestet mit

| Gerät | Typ | Zweck |
|:------|:----|:------|
| **HmIP-PCBS** | Schaltaktor | Steuerrelais (Impuls) |
| **HmIP-FCI6** | Kontaktinterface | Endschalter (ch1 = unten, ch2 = oben), Externer Taster (ch3) |
| **HmIP-STV** | Neigungssensor | Erschütterung / Bewegungserkennung |

### Homematic IP Verkabelungshinweise

| Gerät | Kanal | Funktion | Invertieren? |
|:------|:------|:---------|:-------------|
| HmIP-FCI6 | ch1 | Endschalter unten | **Ja** (OFF = geschlossen) |
| HmIP-FCI6 | ch2 | Endschalter oben | **Nein** (ON = offen) |
| HmIP-FCI6 | ch3 | Externer Taster | Betriebsart **„Taster"**, nicht „Kontakt" (siehe unten) |
| HmIP-PCBS | — | Steuerungsschalter | — |
| HmIP-STV | — | Erschütterungssensor | — |

> ⚠️ **Wichtig — potentialfreier Anschluss:** Die Eingangskanäle des HmIP-FCI6 (und vergleichbarer Kontakt-Schnittstellen wie HmIP-FCI1) sind ausschließlich für **potentialfreie** Taster/Kontakte ausgelegt. Es darf **keine externe Spannung** direkt an einen Kanal angeschlossen werden — das kann die Erkennung stören oder das Gerät beschädigen.
>
> Viele Torantriebs-Impulseingänge (z.B. Klemmen 20/21 bei Hörmann Supramatic-Antrieben) liegen intern jedoch dauerhaft auf einer Spannung (typ. ~20–24 V DC über einen internen Pull-up) und schalten beim Tastendruck lediglich auf 0 V — das ist **kein** potentialfreier Kontakt im Sinne des FCI6. In diesem Fall ist eine **galvanische Trennung** erforderlich, z.B. über ein kleines Optokoppler-Modul (PC817-Basis o.ä.) mit ausreichend hochohmigem Vorwiderstand, damit der Eingang der Torsteuerung nicht zu stark belastet wird. Ein zu niedriger Vorwiderstand kann so viel Strom ziehen, dass die Steuerung den Eingang fälschlich als dauerhaft betätigt erkennt und in der Folge gar nicht mehr auf den Taster reagiert.
>
> **Kanal-Betriebsart:** Für den externen Taster sollte der jeweilige FCI6-Kanal in der Homematic IP App/CCU auf **„Taster"** statt „Kontakt" konfiguriert werden. In der Betriebsart „Kontakt" wird jede Betätigung als zwei Zustandswechsel (Öffnen + Schließen) gemeldet, was zu doppelt ausgelösten Impulsen in Smart Garage führen kann. Im Taster-Modus erzeugt das Gerät dagegen ein einzelnes „Tastendruck kurz"-Ereignis pro Betätigung.

### Kompatibel mit

Alle impulsgesteuerten Garagentorantriebe, die über eine Home Assistant `switch`- oder `button`-Entity steuerbar sind. Das umfasst Motoren von Hörmann, Marantec, Chamberlain, Sommer, Novoferm und andere mit einfachem Impuls-/Toggle-Mechanismus.

---

## 🐛 Fehlerbehebung

<details>
<summary><b>Entity-IDs haben falsche Sprache</b></summary>

Entity-IDs werden bei der ersten Erstellung generiert. Bei Altlasten aus früheren Versionen: Integration löschen und neu hinzufügen.
</details>

<details>
<summary><b>Homematic-Aktor verliert Verbindung</b></summary>

Die **Impulspause** in den Einstellungen erhöhen. Homematic IP-Geräte können die Verbindung verlieren, wenn sie zu viele HF-Signale in kurzer Zeit empfangen. Standard ist 1 Sekunde; versuche 2-3 Sekunden.
</details>

<details>
<summary><b>Falscher Zustand nach HA-Neustart</b></summary>

Der Zustand wird über RestoreEntity gespeichert. Falls falsch: Tor einmal betätigen, damit ein Endschalter auslöst und einen Sync triggert (setzt den Impulszähler auf 0).
</details>

<details>
<summary><b>Stop reagiert langsam</b></summary>

In v1.0 behoben: Service-Calls verwenden Fire-and-Forget (kein `blocking=True`), sodass der Stop-Befehl sofort verarbeitet wird.
</details>

<details>
<summary><b>Position wird nach wiederholten Stop-Umkehr-Zyklen ungenau</b></summary>

In v1.0.3 behoben: Die Position wird jetzt relativ zu einer Basislinie berechnet, die zu Beginn jeder Bewegung erfasst wird, statt immer von 0% oder 100% auszugehen. Auf die neueste Version aktualisieren, falls das Problem weiterhin auftritt.
</details>

<details>
<summary><b>Fehlerhafte „Versehentliches Öffnen"-Warnung beim eigenen Öffnen</b></summary>

In v1.0.3 behoben: Die Sicherheitswarnung erscheint nicht mehr bei einem expliziten Öffnen-Befehl (UI, Service-Call oder physischer Taster), auch nicht aus der Lüftungsstellung heraus. Sie erscheint jetzt korrekt nur noch, wenn das Tor nach einer automatischen oder manuellen Lüftungsauslösung über den Spalt hinausfährt, ohne dass ein expliziter Öffnen-Befehl vorlag.
</details>

<details>
<summary><b>Tor reagiert falsch (oder fährt in die falsche Richtung) nach schnellen Auf/Stop/Auf-Klicks</b></summary>

In v1.0.4 behoben: Befehle werden jetzt vollständig serialisiert, indem einfach auf das Ende jeder laufenden Multi-Impuls-Sequenz gewartet wird, statt sie zu unterbrechen. Ein früherer, unterbrechungsbasierter Ansatz (v1.0.3) konnte selbst dazu führen, dass eine Sequenz nach nur 1 von 3 Impulsen abbrach, wenn sich zwei Befehle überlappten — das Tor blieb dann hängen. Auf die neueste Version aktualisieren, falls das Problem weiterhin auftritt. Am **Impulszähler**-Diagnosesensor lässt sich prüfen, ob der interne Zähler mit der physischen Torbewegung übereinstimmt.
</details>

<details>
<summary><b>Diagnosedaten benötigt?</b></summary>

Geräteseite → ⋮ → **Diagnose herunterladen**. Erstellt eine JSON-Datei mit dem vollständigen State-Machine-Zustand, Sensorstatus und Konfiguration (sensible Daten geschwärzt).
</details>

<details>
<summary><b>Externer Taster löst doppelt aus (z.B. bei HmIP-FCI6)</b></summary>

Wird der externe Taster über eine Kontakt-Schnittstelle wie den **HmIP-FCI6** (oder ähnliche Geräte) eingebunden, ist der zugehörige Kanal standardmäßig oft auf die Betriebsart **„Kontakt"** (Fenster-/Türkontakt-Logik) eingestellt. Dabei meldet das Gerät sowohl das Öffnen als auch das Schließen des Kontakts als eigenen Zustandswechsel — ein einzelner Tastendruck erzeugt dadurch zwei Ereignisse (einmal beim Drücken, einmal beim Loslassen).

**Lösung:** Den betroffenen Kanal in der Homematic IP App (bzw. CCU) von „Kontakt" auf **„Taster"** umstellen. In diesem Modus erzeugt das Gerät pro Betätigung nur noch ein einzelnes „Tastendruck kurz"-Ereignis statt eines doppelten Zustandswechsels. Anschließend in Smart Garage unter **Externer Taster** die entsprechende Entity (neu) auswählen, falls sich der Entity-Typ durch die Umstellung geändert hat.

Dieses Verhalten betrifft nicht nur den HmIP-FCI6, sondern grundsätzlich jede Kontakt-Schnittstelle bzw. jeden potentialfreien Eingang, der Tastendrücke als reinen Öffnen-/Schließen-Zustand statt als diskretes Tastenereignis abbildet.
</details>

---

## 💨 Wie die Lüftungssteuerung funktioniert

### Das Problem: Relative vs. Absolute Luftfeuchtigkeit

Relative Luftfeuchtigkeit (%) hängt von der Temperatur ab: warme Luft kann mehr Feuchtigkeit aufnehmen als kalte. Eine Garage bei 22°C / 65% relativer Feuchte enthält **mehr Wasser** (12,6 g/m³) als Außenluft bei 18°C / 72% (11,3 g/m³) — obwohl der Außen-Prozentwert höher ist. Das Tor zu öffnen entzieht der Garage in dieser Situation tatsächlich Feuchtigkeit.

**Absolute Luftfeuchtigkeit** (AH, in g/m³) misst die tatsächliche Wassermenge pro Kubikmeter Luft, unabhängig von der Temperatur. Diesen Wert verwendet die Integration, um zu entscheiden, ob Lüften sinnvoll ist.

### Was berechnet wird

Bei jeder Prüfung (Standard: alle 15 Minuten) werden vier Sensorwerte gelesen und daraus berechnet:

| Wert | Formel | Beispiel |
|:-----|:-------|:---------|
| **AH Innen** | Magnus-Formel aus Innentemp. + Feuchte | 22°C, 65% → **12,62 g/m³** |
| **AH Außen** | Magnus-Formel aus Außentemp. + Feuchte | 18°C, 72% → **11,25 g/m³** |
| **AH Differenz** | AH Innen − AH Außen | 12,62 − 11,25 = **1,37 g/m³** |
| **Taupunkt** | Temperatur, bei der Kondenswasser entsteht | Innen: **15,2°C**, Außen: **13,1°C** |

### Entscheidungslogik

```
WENN AH Außen ≥ AH Innen:
    → "Nicht Lüften" (Außenluft ist feuchter, Lüften macht es schlimmer)

WENN es regnet:
    → "Nicht Lüften" (Regenluft ist zu feucht)

WENN AH-Differenz ≥ Schwellwert (Standard 5,0 g/m³)
   UND relative Innenfeuchte ≥ Schwellwert (Standard 55%):
    → "Lüften" (großer Unterschied + innen tatsächlich feucht)

WENN AH-Differenz ≥ halber Schwellwert (2,5 g/m³):
    → "Neutral" (merklicher Unterschied, aber nicht groß genug)

SONST:
    → "Nicht Lüften"
```

Neue Werte der Klimasensoren werden 5 Sekunden nach dem ersten Eingang gemeinsam ausgewertet. Damit die Empfehlung bei schwankenden Werten nicht flackert, fällt sie erst zurück, wenn die AH-Differenz um 10 % des Schwellwerts (mindestens 0,2 g/m³) oder die Innenfeuchte um 2 Prozentpunkte unter der jeweiligen Grenze liegt. Fällt ein Klimasensor kurz aus, bleibt sie bis zur nächsten Prüfung bestehen.

### Wann öffnet das Tor tatsächlich?

Die Empfehlung allein öffnet das Tor **nicht**. **Alle** Bedingungen müssen gleichzeitig erfüllt sein:

| Bedingung | Prüfung |
|:----------|:--------|
| ✅ Schalter **„Belüftung Automatik"** ist EIN | Nutzer hat automatische Lüftung aktiviert |
| ✅ Empfehlung ist **„Lüften"** | Berechnung ergab, dass Lüften effektiv ist |
| ✅ Tor ist **geschlossen** | Kann nicht lüften wenn bereits offen |
| ✅ Jemand ist **zuhause** | Anwesenheits-Entity zeigt „home" oder „on" (falls konfiguriert) |
| ✅ **Sonne ist aufgegangen** | Zwischen Sonnenauf- und -untergang |
| ✅ Es **regnet nicht** | Regensensor ist OFF (falls konfiguriert) |

Fällt eine Bedingung weg, während das Tor in Lüftungsstellung ist (z.B. alle gehen weg, Sonne geht unter, oder Empfehlung wechselt auf „Nicht Lüften"), wird das Tor automatisch **geschlossen**.

### Empfohlene Einstellungen

| Einstellung | Garage | Keller | Werkstatt |
|:------------|:-------|:-------|:----------|
| Feuchte-Schwelle | 50–55% | 55–60% | 45–50% |
| AH-Differenz | 3–5 g/m³ | 3–5 g/m³ | 3–5 g/m³ |
| Öffnungsdauer | 1,5–2,5 s | 1,5–2,0 s | 2,0–3,0 s |
| Prüfintervall | 15 Min. | 15 Min. | 10 Min. |

---

## 🏆 Quality Scale

Diese Integration zielt auf den [Home Assistant Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/) **Silver**-Tier.

| Regel | Status |
|:------|:------:|
| Config Flow | ✅ |
| Entity Unique ID | ✅ |
| Unique Config Entry | ✅ |
| Test Before Setup | ✅ |
| Config Entry Unloading | ✅ |
| Entity Unavailable | ✅ |
| Action Exceptions | ✅ |
| Parallel Updates | ✅ |
| Integration Owner | ✅ |
| Diagnostics | ✅ |
| Entity Translations | ✅ |
| Devices | ✅ |
| Reconfigure Flow | ✅ |

Details in [`quality_scale.yaml`](custom_components/smart_garage/quality_scale.yaml).

---

## 🤝 Mitwirken

Beiträge sind willkommen! Bitte lies [CONTRIBUTING.md](CONTRIBUTING.md) vor dem Einreichen eines PRs.

## 📄 Lizenz

[MIT](LICENSE) © Thomas

---

<!-- Badge URLs -->
[hacs-badge]: https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge
[hacs-url]: https://github.com/hacs/integration
[release-badge]: https://img.shields.io/github/v/release/thokoh74-DE/smart-garage?style=for-the-badge
[release-url]: https://github.com/thokoh74-DE/smart-garage/releases
[license-badge]: https://img.shields.io/github/license/thokoh74-DE/smart-garage?style=for-the-badge
[license-url]: https://github.com/thokoh74-DE/smart-garage/blob/main/LICENSE
[hassfest-badge]: https://img.shields.io/github/actions/workflow/status/thokoh74-DE/smart-garage/hassfest.yml?label=Hassfest&style=for-the-badge
[hassfest-url]: https://github.com/thokoh74-DE/smart-garage/actions/workflows/hassfest.yml
[hacs-val-badge]: https://img.shields.io/github/actions/workflow/status/thokoh74-DE/smart-garage/hacs.yml?label=HACS&style=for-the-badge
[hacs-val-url]: https://github.com/thokoh74-DE/smart-garage/actions/workflows/hacs.yml
[codeql-badge]: https://img.shields.io/github/actions/workflow/status/thokoh74-DE/smart-garage/codeql.yml?label=CodeQL&style=for-the-badge
[codeql-url]: https://github.com/thokoh74-DE/smart-garage/actions/workflows/codeql.yml
[downloads-badge]: https://img.shields.io/github/downloads/thokoh74-DE/smart-garage/total?style=for-the-badge
