# Netgear Smart Switch für Home Assistant

Liest Netgear-Switches der Smart-Managed-Reihe per SNMP aus. Entwickelt für den
**GS724TPv2** (Firmware 2.0.8.21). Andere Modelle mit SNMP können funktionieren,
sind aber nicht getestet.

Die Integration **liest nur**. Sie kann am Switch nichts verändern.

## Was angezeigt wird

| Je Port | Für den Switch |
|---|---|
| Verbindung | Zahl der verbundenen Ports |
| Empfang und Senden in Mbit/s | PoE-Leistung und PoE-Budget |
| PoE-Status | letzter Neustart |
| PoE-Leistung, falls der Switch sie per SNMP liefert | |
| Geschwindigkeit und Gesamtmenge (zunächst deaktiviert) | |

Eine Port-Beschreibung im Switch erscheint im Namen, zum Beispiel
„Port 2 (Kamera) Verbindung“. Nach einer Änderung die Integration neu laden.

## Switch vorbereiten

In der Weboberfläche unter **System → SNMP**:

- **SNMP v3 (empfohlen):** einen Benutzer mit Anmeldung und Verschlüsselung und
  nur Lesezugriff einrichten.
- **SNMP v2c:** eine eigene Community mit **Read Only** anlegen und auf die
  IP-Adresse von Home Assistant beschränken. v2c überträgt unverschlüsselt.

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
