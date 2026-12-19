# Battery Storage ROI History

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
