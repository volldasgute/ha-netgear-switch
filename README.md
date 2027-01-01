# Netgear Smart Switch für Home Assistant

Liest Netgear-Switches der Smart-Managed-Reihe per SNMP aus. Entwickelt für den
**GS724TPv2** und dort mit Firmware 2.0.8.21 getestet. Andere Modelle mit SNMP können funktionieren,
sind aber nicht getestet.

Die Integration **liest nur**. Sie kann am Switch nichts verändern.

## Was angezeigt wird

| Je Port | Für den Switch |
|---|---|
| Verbindung | Zahl der verbundenen Ports |
| Empfang und Senden in Mbit/s | PoE-Leistung und PoE-Budget |
| PoE-Status | letzter Neustart |
| PoE-Leistung, falls der Switch sie per SNMP liefert (GS724TPv2: nein) | |
| Geschwindigkeit und Gesamtmenge (zunächst deaktiviert) | |

Eine Port-Beschreibung im Switch erscheint im Namen, zum Beispiel
„Port 2 (Kamera) Verbindung“. Nach einer Änderung die Integration neu laden.

## Ansicht „Switch“

Nach der Einrichtung erscheint in der Seitenleiste **Switch**: Port-Grafik wie am
Gerät, PoE-Auslastung, Durchsatz der letzten zwei Stunden, aktivste Ports und
eine Tabelle aller Ports. Nur Administratoren sehen die Seite. Ausblenden:
**Geräte & Dienste → Netgear Smart Switch → Konfigurieren**.

Dieselbe Ansicht gibt es als Karte für eigene Dashboards:

```yaml
type: custom:netgear-switch-card
```

## Switch vorbereiten

**SNMP v2c mit Lesezugriff** ist beim GS724TPv2 der passende Weg:

1. **System → SNMP → SNMPv1/v2 → Community Configuration** öffnen.
2. Eine eigene, schwer zu erratende Community mit **Read Only** anlegen.
3. Als **Management Station IP** die Adresse von Home Assistant und als Maske
   `255.255.255.255` eintragen.

v2c überträgt unverschlüsselt. Die Community deshalb nirgends sonst verwenden.

**SNMP v3** wird unterstützt, ist bei diesem Modell aber nicht zu empfehlen: Der
Switch kennt dafür nur den Benutzer `admin`, immer mit Schreibzugriff. Als
Anmeldeschlüssel dient dessen Login-Passwort, das dann in Home Assistant läge.

## Installation

1. Den Ordner `custom_components/netgear_smart_switch` nach
   `/config/custom_components/` kopieren. Alternativ in HACS dieses Repository
   als benutzerdefiniertes Repository vom Typ „Integration“ hinzufügen.
2. Home Assistant neu starten.
3. **Einstellungen → Geräte & Dienste → Integration hinzufügen** und
   „Netgear Smart Switch“ wählen.

Das Abfrageintervall (Standard: 30 Sekunden) lässt sich dort später ändern.

## Fehler melden

Unter **Geräte & Dienste → Netgear Smart Switch → ⋮ → Diagnose herunterladen**.
Zugangsdaten, IP- und MAC-Adresse, Gerätename und Port-Beschreibungen sind darin
entfernt.
