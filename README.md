<img src="custom_components/battery_storage_roi_history/brand/icon.png" width="82" alt="">

# Marstek ROI History

[Deutsch](#deutsch) · [English](#english) · [Releases](https://github.com/xUniverse/ha-battery-storage-roi-history/releases) · [Changelog](CHANGELOG.md) · [MIT](LICENSE)

## Deutsch

**Was spart dein Batteriespeicher seit der Inbetriebnahme?** Aus zwei Energiezählern in Home Assistant berechnet die Integration alle fünf Minuten die Ersparnis, den Wirkungsgrad und die voraussichtliche Amortisation. Die Berechnung läuft lokal. Sie steuert den Speicher nicht und benötigt keinen eigenen Cloud-Zugang.

### Neu in Version 2.2

- Einzelne unplausibel hohe Werte des Entladezählers verfälschen die Ersparnis nicht mehr und blockieren keine späteren Messwerte.
- Ein Wechsel des Entladezählers muss bestätigt werden. Die Preisberechnung lässt sich unter **Konfigurieren** auch einzeln zurücksetzen.
- Ein verspäteter, unveränderter Preis nach einem Neustart gilt nicht mehr als Schätzung.

**Update von 2.1** – Erstelle zuerst eine Sicherung. Aktualisiere über HACS und starte Home Assistant neu. Behalte den vorhandenen Eintrag. Die gespeicherte Tarifberechnung wird übernommen. Version 2.1 kann sie danach nicht mehr lesen.

### Neu in Version 2.1

**Marstek ROI History** erscheint jetzt unter **Einstellungen → Geräte & Dienste → Integrationen**. Der bisherige Eintrag aus **Helfer** wird nach dem Neustart dort angezeigt. Bitte den vorhandenen Eintrag behalten. Eine erneute Einrichtung ist nicht erforderlich.

Bei deutscher Systemsprache in Home Assistant erscheinen alle 17 Sensoren und der Binärsensor auf Deutsch. Auch die vier Zusatzangaben in der **Amortisationsübersicht** haben deutsche Bezeichnungen. Eigene Anzeigenamen und feste Kartentitel haben Vorrang.

**Update von 2.0** – Aktualisiere die Integration über HACS und starte Home Assistant neu. Behalte den vorhandenen Eintrag. Bestehende Entitäts-IDs, Maßeinheiten und die gespeicherte Tarifberechnung bleiben erhalten. Dadurch können technische IDs und Einheiten wie `cycles/day` weiterhin englisch aussehen.

### In HACS installieren

1. [Repository in HACS öffnen](https://my.home-assistant.io/redirect/hacs_repository/?owner=xUniverse&repository=ha-battery-storage-roi-history&category=integration) oder in **HACS → ⋮ → Benutzerdefinierte Repositories** diese URL als **Integration** eintragen.

   `https://github.com/xUniverse/ha-battery-storage-roi-history`

2. **Marstek ROI History** herunterladen und Home Assistant neu starten.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **Marstek ROI History** suchen.

Manuell kannst du aus dem [aktuellen Release](https://github.com/xUniverse/ha-battery-storage-roi-history/releases/latest) den Ordner `custom_components/battery_storage_roi_history` vollständig in das gleichnamige Verzeichnis unter deiner Home-Assistant-Konfiguration kopieren. Anschließend neu starten und Schritt 3 ausführen.

### Die richtigen Zähler wählen

Die Geräteintegration deines Speichers, etwa Marstek Venus Modbus, muss bereits zwei getrennte, fortlaufende Zähler in **kWh** liefern. Geeignet sind Gesamtladung und Gesamtentladung auf derselben Messseite. Ungeeignet sind Tageszähler, Ladezustand, aktueller Speicherinhalt, Netzbezug, Einspeisung oder Momentanleistung.

| Eingabe | Beispiel | Bedeutung |
| --- | ---: | --- |
| Gesamt geladen | 105 kWh | Aktueller Wert des ersten Sensors |
| Gesamt entladen | 87 kWh | Aktueller Wert des zweiten Sensors |
| Zählerstände am Starttag | 5 und 2 kWh | Werte zu Beginn desselben Zeitraums |
| Bezug und Vergütung | 0,30 und 0,08 €/kWh | Preise in Euro je kWh |
| Investition und nutzbare Kapazität | 1.000 € und 5 kWh | Gesamtkosten und nutzbarer Energieinhalt |

Im Beispiel wurden seit dem Start 100 kWh geladen und 85 kWh entladen. Das ergibt **85 % Wirkungsgrad**. Die vermiedenen Bezugskosten betragen 25,50 €. Nach Abzug von 8,00 € entgangener Einspeisevergütung bleiben **17,50 € Nettoersparnis**.

Wähle das Datum passend zu den beiden Startständen. Sind frühere Stände unbekannt, starte heute mit den aktuellen Zählerständen. Nur bei damals leeren Zählern ist null der richtige Startwert. Unter **Konfigurieren** kannst du Eingaben später ändern.

### Strompreis automatisch übernehmen

Wähle bei der Einrichtung oder unter **Konfigurieren → Bezugspreis aus Entität** einen Sensor, einen Zahlen-Helfer oder eine Zahlen-Entität. Die Entität hat Vorrang vor dem optionalen Festpreis. Verwende den Verbrauchspreis pro kWh einschließlich Steuern und Abgaben. Der monatliche Grundpreis gehört hier nicht hinein.

| Einheit der Preisquelle | Beispielwert | Angesetzter Bezugspreis |
| --- | ---: | ---: |
| EUR/kWh oder €/kWh | 0,2705 | 0,2705 €/kWh |
| ct/kWh | 27,05 | 0,2705 €/kWh |
| EUR/MWh oder €/MWh | 270,50 | 0,2705 €/kWh |

Werte ohne Einheit oder mit € bzw. EUR gelten als Euro je kWh. Auch null und negative Strompreise sind gültig. Ohne Preisentität ist ein Festpreis erforderlich.

**Beispiel für einen Tarifwechsel** – Für 100 kWh Entladung zu 0,30 €/kWh wurden 30 € vermiedene Bezugskosten erfasst. Nach dem Wechsel auf 0,40 €/kWh kommen für weitere 10 kWh genau 4 € hinzu. Die Summe beträgt **34 €**. Die entgangene Einspeisevergütung wird davon gesondert abgezogen.

Die Integration verarbeitet Preisänderungen sofort anhand des zuletzt gemeldeten Entladezählers. Sie speichert Zählerstand, bisherige Bezugskostenersparnis und Tarif lokal pro Eintrag. Der nächste Zählerzuwachs zählt zum neuen Preis. Auch bei einer Änderung des Festpreises oder einem Wechsel der Preisquelle bleiben frühere Beträge erhalten. Die reguläre Anzeige aktualisiert sich alle fünf Minuten sowie bei einem Preiswechsel.

- **Erste Einrichtung** – Bereits entladene Energie seit dem Startstand wird einmalig mit dem ersten gültigen Tarif bewertet. Frühere Tarife lassen sich daraus nicht rekonstruieren. Für einen genauen Neustart wähle die heutigen Zählerstände und das heutige Datum.
- **Messgrenzen** – Innerhalb eines Zählerintervalls ist der genaue Zeitpunkt der Entladung unbekannt. Bei fehlendem Preis zeigt **Eingangswerte gültig** den Fehler an. Für den Ausfall gilt der letzte gültige Tarif. Ohne ersten gültigen Preis wartet die Auswertung. Ändert sich der Preis bei fehlendem Zähler, gilt ab dem letzten Stand der neue Preis. Bei einem während eines Neustarts erkannten Preiswechsel wird die Differenz bis zum ersten empfangenen Stand zum zuletzt gespeicherten Preis geschätzt, sofern der Stand schon beim Neustart vorliegt. Mehrere Wechsel während der Offlinezeit sind nicht rekonstruierbar.
- **Amortisationsübersicht** – In den Attributen stehen die Preisquelle, der aktuelle Preis und der nach entladenen kWh gewichtete Durchschnitt. `estimated_price_intervals` bleibt bei erkannten Schätzungen aktiv. Meldet sich die Preisquelle innerhalb von zehn Minuten nach einem Neustart mit unverändertem Preis, zählt das nicht als Schätzung. Das Attribut erfasst keine unbemerkten Lücken und keine Zeit vor der Einrichtung.

### Verlauf und Grenzen

- 17 Sensoren und der Binärsensor **Eingangswerte gültig** gehören zu einem Gerät. 12 Kennzahlen verwenden `measurement`, die beiden Energiemengen seit dem Start `total_increasing`. Für Langzeitstatistiken muss der Recorder die Entitäten erfassen. Das Startdatum erzeugt keine rückwirkenden Messpunkte.
- Bei ungültigen Werten werden die Sensoren unverfügbar und **Eingangswerte gültig** schaltet aus. Prüfe Einheit, Startstände und Zählerauswahl. Auch ein Rückgang gegenüber dem letzten gültigen Wertepaar wird während der Laufzeit erkannt. Unplausible Sprünge des Entladezählers nach oben werden ignoriert: Erlaubt sind zwei Speicherkapazitäten plus zwei weitere je Stunde seit dem letzten gültigen Stand, gerechnet mit mindestens 5 kWh Kapazität. Kleinere Ausreißer und ein Fehler beim allerersten Messwert werden nicht erkannt. Der letzte gespeicherte Entladestand bleibt auch nach einem Neustart maßgeblich. Echte Zählerwechsel und Resets erfordern eine manuelle Prüfung. Ein anderer Entladezähler oder ein geänderter Entlade-Startstand setzt nach ausdrücklicher Bestätigung die Tarifberechnung zurück. Umbenannte Entitäten gelten weiter als derselbe Zähler, sofern sie in Home Assistant registriert sind. Unter **Konfigurieren** kannst du die Berechnung auch ohne andere Änderungen zurücksetzen. Geänderte Startwerte können Sprünge in der Statistik verursachen.
- Die Rechnung setzt PV-Überschuss als Ladequelle und vermiedenen Netzbezug bei der Entladung voraus. Netzladung und unterschiedliche Ladezustände an den Zeitraumgrenzen können das Ergebnis verzerren. Die Einspeisevergütung ist weiterhin ein fester Satz für die gesamte geladene Energie. Gespeicherte Messpunkte bleiben erhalten.
- Die Prognose nutzt die mittlere tägliche Nettoersparnis. Solange die Investition offen und der Tageswert nicht positiv ist, bleibt das Datum unbekannt. Bei bereits erreichter Amortisation zeigt die Integration den heutigen Tag an. Der genaue historische Zeitpunkt wird nicht ermittelt.

**Update von Battery Storage ROI History 1.x** – Sichere deine Konfiguration und ersetze die Dateien im bestehenden Ordner. Behalte den vorhandenen Eintrag. Nach dem ersten gültigen Messwert mit dem bisherigen Festpreis kannst du die Preisentität unter **Konfigurieren** auswählen. Löschen des Eintrags entfernt auch die gespeicherte Tarifberechnung. Domain und eindeutige Entitätskennungen bleiben erhalten. Prüfe nach dem Neustart **Eingangswerte gültig**. Die ursprüngliche Integration `battery_storage_roi` bleibt eigenständig.

## English

**How much has your battery saved?** This local Home Assistant integration estimates net savings, efficiency and payback every five minutes. It reads existing sensors and sends no commands to your battery.

**Upgrading from 2.1** – Back up first, update via HACS and restart Home Assistant. Keep the existing entry. Stored savings are preserved, but version 2.1 cannot read them after the update.

**Upgrading from 2.0** – Update via HACS and restart Home Assistant. Find the existing entry under **Settings → Devices & services → Integrations**. It was listed under **Helpers** in 2.0. Keep it and avoid adding a duplicate. All 18 entities and the four ROI Summary attribute labels support German and English. Existing entity IDs, units, custom names and accumulated savings are preserved.

1. [Open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=xUniverse&repository=ha-battery-storage-roi-history&category=integration) or add `https://github.com/xUniverse/ha-battery-storage-roi-history` under **HACS → ⋮ → Custom repositories** as an **Integration**.
2. Download **Marstek ROI History**, restart Home Assistant and select **Settings → Devices & services → Add integration**. For a manual install, copy the complete `custom_components/battery_storage_roi_history` folder into your Home Assistant configuration before restarting.
3. Select separate lifetime charge and discharge meters in **kWh** measured on the same side of the battery. Avoid daily totals, power, state of charge and stored energy. Your existing battery integration provides the readings.
4. Enter the start date, both meter readings on that date, investment in EUR, usable capacity in kWh and the feed-in tariff in EUR/kWh. Choose a grid price entity or a fixed price. If past readings are unknown, use today's date and current totals. Use **Configure** to edit these values later.

For 100 kWh charged and 85 kWh discharged, efficiency is 85%. At €0.30/kWh retail and €0.08/kWh export, savings are **85 × €0.30 − 100 × €0.08 = €17.50**. The model assumes surplus PV charging and discharge replacing grid purchases. The feed-in rate applies to all charged energy. Grid charging, variable prices and unequal starting and ending battery levels can distort estimates.

Payback uses average daily savings. An unpaid investment with no positive daily savings has no projected date. Once recovered, the date shows today. The actual historical crossing date is unknown.

### Automatic grid price

Under **Configure**, select a sensor, number or input number. An entity takes priority over the fixed price. Supported units include EUR/kWh, €/kWh, ct/kWh and EUR/MWh. Unitless values and EUR mean EUR/kWh. Zero and negative rates are valid.

A rate change closes the previous interval at the last reported discharge reading. Only new kWh use the new rate. For example, 100 kWh at €0.30 plus 10 kWh at €0.40 saves **€34** before feed-in costs. Manual changes and switching sources follow the same rule. The integration stores the reading, accumulated savings and price locally per entry. Initial discharge since the baseline uses the first valid price. No earlier tariffs are reconstructed.

Meter resolution limits accuracy. During price outages the last valid price is used and **Inputs OK** turns off. Without a first price the integration waits. When the meter is missing at a change, subsequent discharge uses the new tariff. Unobserved offline changes cannot be reconstructed. **ROI Summary** shows the source, current rate, energy-weighted rate and a persistent flag for detected estimates (`estimated_price_intervals`). An unchanged price arriving within ten minutes of a restart does not set it.

**History** – 17 sensors and one binary sensor. Recorder can collect long-term statistics for 12 measurements and two increasing energy counters from installation onward. No history is backfilled. Invalid inputs or a drop relative to the last good pair turn **Inputs OK** off and make sensors unavailable. The saved discharge checkpoint survives reloads. Changing the discharge meter or baseline requires confirmation and restarts the valuation. A renamed registered entity remains the same meter. You can also reset the valuation on its own under **Configure**. Implausible upward jumps of the discharge meter are ignored. The limit is two battery capacities plus two more per hour since the last valid reading, based on at least 5 kWh. Smaller outliers and a wrong first reading are not detected. Check real meter resets manually. Baseline changes may introduce jumps in statistics.

**Upgrading from Battery Storage ROI History 1.x** – Back up your configuration, replace the integration files, restart and retain the existing entry. Wait for **Inputs OK** under the old fixed rate before switching to an entity in **Configure**. Removing the entry deletes its valuation. Entity unique IDs and domain are unchanged.

## Development and credits

Tested with synthetic meters on Home Assistant Core 2026.2.3 and 2026.12.2. In an environment with Home Assistant Core installed, run `python -m unittest discover -s tests -v` from the repository root.

Based on [Battery Storage ROI by lemuba](https://github.com/lemuba/ha-battery-storage-roi), version 1.4.1, under the [MIT license](LICENSE). This independently maintained version adds statistics metadata, editable inputs and meter validation under the separate domain `battery_storage_roi_history`. It is independent of battery manufacturers.
