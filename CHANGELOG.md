# Marstek ROI History

## Unreleased

- Ignore implausible upward jumps of the discharge meter instead of storing them. Sensors recover with the next valid reading.
- Require confirmation before switching to a different discharge meter. Renamed registered entities keep their valuation. The valuation can also be reset without changing the baseline.
- Stop marking prices as estimated when the price source merely loads late after a restart and the price is unchanged.
- Existing stored valuations are kept. Going back to 2.1.0 afterwards requires a backup because it cannot read the extended data.

## 2.1.0

- Show Marstek ROI History under Integrations in the solar and batteries category. Existing entries keep the same domain and no new setup is required.
- Use Home Assistant entity translations for all 17 sensors and the binary sensor. Provide German and English names for the four ROI Summary attributes.
- Keep existing unique IDs, statistics units, calculations and stored tariff values. User-defined names still take precedence.
- Add tests for German and English names, translation keys and custom names after reload.

## 2.0.0

- Renamed Battery Storage ROI History while preserving the repository, integration domain, config entries and entity unique IDs.
- Select a grid price entity during setup or in options. Fixed rates remain supported.
- Value new discharge using the active tariff. Store cumulative avoided costs, meter reading and rate locally across reloads. No retrospective tariff lookup.
- Report current and weighted rates and flag estimated intervals on ROI Summary. Require confirmation before resetting pricing with a different discharge baseline.
- Include 14 integration tests covering tariff transitions, input gaps, reload, options and statistics metadata.

## 1.1.2

- First public HACS custom repository release, with German and English setup instructions.
- Use one five-minute calculation for all 17 sensors and the input status.
- Treat missing, invalid or decreasing readings as unavailable. Reject duplicate inputs and incompatible units. The last valid pair is held in memory only.
- Leave out-of-range payback dates unknown.
- Keep existing entry data, options, domain and unique IDs. Retain the original MIT notice.
- Test setup, options, meter validation and calculations on two Home Assistant Core versions.

## 1.1.1

- Fixed the options flow when opening the settings dialog.

## 1.1.0

- Made costs, tariffs, dates, source sensors, baselines and capacity editable after setup.

## 1.0.0

- Created a separate integration based on Battery Storage ROI 1.4.1 with long-term statistics support.
