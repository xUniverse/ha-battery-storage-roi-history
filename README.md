<img src="custom_components/battery_storage_roi_history/brand/icon.png" width="82" alt="">

# Battery Storage ROI History

[Deutsch](#deutsch) · [English](#english) · [Releases](https://github.com/xUniverse/ha-battery-storage-roi-history/releases) · [Changelog](CHANGELOG.md) · [MIT](LICENSE)

## Deutsch

**Was spart dein Batteriespeicher seit der Inbetriebnahme?** Aus zwei Energiezählern in Home Assistant berechnet die Integration alle fünf Minuten die Ersparnis, den Wirkungsgrad und die voraussichtliche Amortisation. Die Berechnung läuft lokal. Sie steuert den Speicher nicht und benötigt keinen eigenen Cloud-Zugang.

### In HACS installieren

1. [Repository in HACS öffnen](https://my.home-assistant.io/redirect/hacs_repository/?owner=xUniverse&repository=ha-battery-storage-roi-history&category=integration) oder in **HACS → ⋮ → Benutzerdefinierte Repositories** diese URL als **Integration** eintragen.

   `https://github.com/xUniverse/ha-battery-storage-roi-history`

2. **Battery Storage ROI History** herunterladen und Home Assistant neu starten.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **Battery Storage ROI History** suchen.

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

### Verlauf und Grenzen

- 17 Sensoren und der Binärsensor **Inputs OK** gehören zu einem Gerät. 12 Kennzahlen verwenden `measurement`, die beiden Energiemengen seit dem Start `total_increasing`. Für Langzeitstatistiken muss der Recorder die Entitäten erfassen. Das Startdatum erzeugt keine rückwirkenden Messpunkte.
- Bei ungültigen Werten werden die Sensoren unverfügbar und **Inputs OK** schaltet aus. Prüfe Einheit, Startstände und Zählerauswahl. Auch ein Rückgang gegenüber dem letzten gültigen Wertepaar wird während der Laufzeit erkannt. Ein Neustart oder Neuladen löscht diesen Vergleichswert. Echte Zählerwechsel und Resets erfordern eine manuelle Prüfung. Geänderte Startwerte können Sprünge in der Statistik verursachen.
- Die Rechnung setzt PV-Überschuss als Ladequelle und vermiedenen Netzbezug bei der Entladung voraus. Netzladung, wechselnde Tarife und unterschiedliche Ladezustände an den Zeitraumgrenzen können das Ergebnis verzerren. Preisänderungen bewerten die gesamte Energiemenge neu. Gespeicherte Messpunkte bleiben erhalten.
- Die Prognose nutzt die mittlere tägliche Nettoersparnis. Solange die Investition offen und der Tageswert nicht positiv ist, bleibt das Datum unbekannt. Bei bereits erreichter Amortisation zeigt die Integration den heutigen Tag an. Der genaue historische Zeitpunkt wird nicht ermittelt.

**Update von 1.1.1** – Sichere deine Konfiguration und ersetze die Dateien im bestehenden Ordner. Behalte den vorhandenen Eintrag. Domain und eindeutige Entitätskennungen bleiben erhalten. Prüfe nach dem Neustart **Inputs OK**. Die ursprüngliche Integration `battery_storage_roi` bleibt eigenständig.

## English

**How much has your battery saved?** This local Home Assistant integration estimates net savings, efficiency and payback every five minutes. It reads existing sensors and sends no commands to your battery.

1. [Open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=xUniverse&repository=ha-battery-storage-roi-history&category=integration) or add `https://github.com/xUniverse/ha-battery-storage-roi-history` under **HACS → ⋮ → Custom repositories** as an **Integration**.
2. Download **Battery Storage ROI History**, restart Home Assistant and select **Settings → Devices & services → Add integration**. For a manual install, copy the complete `custom_components/battery_storage_roi_history` folder into your Home Assistant configuration before restarting.
3. Select separate lifetime charge and discharge meters in **kWh** measured on the same side of the battery. Avoid daily totals, power, state of charge and stored energy. Your existing battery integration provides the readings.
4. Enter the start date, both meter readings on that date, investment in EUR, usable capacity in kWh and both prices in EUR/kWh. If past readings are unknown, use today's date and current totals. Use **Configure** to edit these values later.

For 100 kWh charged and 85 kWh discharged, efficiency is 85%. At €0.30/kWh retail and €0.08/kWh export, savings are **85 × €0.30 − 100 × €0.08 = €17.50**. The model assumes surplus PV charging and discharge replacing grid purchases. Price changes revalue all energy since the start. Grid charging, variable prices and unequal starting and ending battery levels can distort estimates.

Payback uses average daily savings. An unpaid investment with no positive daily savings has no projected date. Once recovered, the date shows today. The actual historical crossing date is unknown.

**History** – 17 sensors and one binary sensor. Recorder can collect long-term statistics for 12 measurements and two increasing energy counters from installation onward. No history is backfilled. Invalid inputs or a drop relative to the last good pair turn **Inputs OK** off and make sensors unavailable. The comparison resets on reload or restart. Check real meter resets manually. Baseline changes may introduce jumps in statistics.

**Upgrading from 1.1.1** – Back up your configuration, replace the integration files, restart and retain the existing entry. Check **Inputs OK**. Entity unique IDs and domain are unchanged.

## Development and credits

Tested with synthetic meters on Home Assistant Core 2026.2.3 and 2026.12.2. In an environment with Home Assistant Core installed, run `python -m unittest discover -s tests -v` from the repository root.

Based on [Battery Storage ROI by lemuba](https://github.com/lemuba/ha-battery-storage-roi), version 1.4.1, under the [MIT license](LICENSE). This independently maintained version adds statistics metadata, editable inputs and meter validation under the separate domain `battery_storage_roi_history`. It is independent of battery manufacturers.
