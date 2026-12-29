# FriesenWerk für Home Assistant

Custom Integration für Kundinnen und Kunden mit **dynamischem Stromtarif** bei [FriesenWerk](https://www.friesen-werk.de "Website von FriesenWerk"). Sie stellt den aktuellen Strompreis je Viertelstunde, die Prognose für heute und morgen sowie alle Preisbestandteile deines Vertrags als Sensoren bereit.

## Installation

Benötigt Home Assistant 2025.3 oder neuer.

### Ab Home Assistant 2026.11: Marketplace

HACS ist seit Version 2026.11 als [Marketplace](https://www.home-assistant.io/integrations/marketplace/ "Marketplace in der Home-Assistant-Dokumentation") fest in Home Assistant enthalten.

1. **Einstellungen → Marketplace** öffnen
2. Oben rechts **Über Link hinzufügen** wählen und `https://github.com/FriesenWerk/HomeAssistant-FriesenWerk` eintragen. Dafür musst du Home Assistant einmalig mit einem kostenlosen GitHub-Konto verbinden.
3. **FriesenWerk** in der Liste öffnen und installieren. Danach startet die Einrichtung.

### Bis Home Assistant 2026.10: HACS

1. [HACS](https://hacs.xyz/ "HACS – Erweiterungen für ältere Home-Assistant-Versionen") öffnen → ⋮ (oben rechts) → **Benutzerdefinierte Repositories**
2. `https://github.com/FriesenWerk/HomeAssistant-FriesenWerk`, Typ **Integration**, hinzufügen
3. **FriesenWerk** installieren und Home Assistant neu starten

### Manuell

Dafür brauchst du kein GitHub-Konto, Updates musst du aber selbst einspielen.

1. [Dateien als ZIP herunterladen](https://github.com/FriesenWerk/HomeAssistant-FriesenWerk/archive/refs/heads/main.zip "FriesenWerk-Integration als ZIP-Datei herunterladen") und entpacken
2. Den Ordner `custom_components/friesenwerk` in den Konfigurationsordner von Home Assistant nach `custom_components/` kopieren. Fehlt der Ordner `custom_components`, lege ihn an.
3. Home Assistant neu starten

## Einrichtung

1. Im FriesenWerk-Kundenportal unter **Energiemanagement** einen API-Key für deinen Vertrag erstellen.
2. Falls die Einrichtung nicht von selbst startet: Einstellungen → Geräte & Dienste → **Integration hinzufügen** → *FriesenWerk*.
3. API-Key eintragen, die API-Adresse unverändert lassen.

Pro Vertrag wird ein eigener Eintrag angelegt. Wird der Key im Kundenportal neu erzeugt, fordert Home Assistant automatisch den neuen Key an.

## Mehrwertsteuer

Die API liefert Nettopreise. Unter *FriesenWerk → Konfigurieren* stellst du den MwSt.-Satz ein (Standard 19 %, wie `tax` in evcc). Mit 0 % zeigt die Integration Nettopreise.

## Sensoren

| Sensor | Einheit |
|---|---|
| Strompreis aktuell (Attribute `prices_today`, `prices_tomorrow`, `raw_today`, `raw_tomorrow`) | EUR/kWh |
| Strompreis nächste Viertelstunde | EUR/kWh |
| Börsenstrompreis aktuell | EUR/kWh |
| Summe Preisbestandteile | EUR/kWh |
| Netzentgelt § 14a Modul 3 aktuell (nur bei Verträgen mit Modul 3) | EUR/kWh |
| Strompreis heute minimal / maximal / Durchschnitt | EUR/kWh |
| Grundpreis | EUR/Monat |
| je Preisbestandteil (Arbeitspreis bzw. Grundpreis), unter „Diagnose“ | EUR/kWh bzw. EUR/Monat |

Die Preise werden alle 15 Minuten abgerufen, die Day-Ahead-Preise für morgen sind ab ca. 13–14 Uhr verfügbar. Ist die API vorübergehend nicht erreichbar, laufen die Sensoren mit den schon bekannten Preisen weiter.

**Energie-Dashboard:** Beim Netzbezug „Entität mit aktuellem Preis“ wählen und *Strompreis aktuell* eintragen.

**Diagramm** (z. B. mit [ApexCharts Card](https://github.com/RomRider/apexcharts-card "ApexCharts Card auf GitHub")):

```yaml
type: custom:apexcharts-card
graph_span: 2d
span:
  start: day
series:
  - entity: sensor.friesenwerk_dynamisch_strompreis_aktuell
    type: column
    data_generator: |
      return [...entity.attributes.prices_today, ...entity.attributes.prices_tomorrow]
        .map((p) => [new Date(p.start).getTime(), p.price]);
```

## Predbat

[Predbat](https://springfall2008.github.io/batpred/energy-rates/#sensor-data-format "Predbat-Dokumentation: Format der Preissensoren") liest die Preise direkt aus *Strompreis aktuell*. In der `apps.yaml`:

```yaml
  metric_spot_import: sensor.friesenwerk_dynamisch_strompreis_aktuell
  plan_interval_minutes: 15
  timezone: Europe/Berlin
  currency_code: EUR
  currency_symbols:
    - "€"
    - "c"
```

Der Name des Sensors hängt vom Tarifnamen ab. Lass die Mehrwertsteuer in der Integration eingestellt, damit Predbat mit Bruttopreisen rechnet.

## Fragen

[moin@friesen-werk.de](mailto:moin@friesen-werk.de "E-Mail an FriesenWerk")

## Lizenz

[MIT](LICENSE "Lizenztext")
