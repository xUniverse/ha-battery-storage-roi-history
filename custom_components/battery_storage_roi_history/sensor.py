from __future__ import annotations

from datetime import date as dt_date

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CURRENCY_EURO, UnitOfEnergy, UnitOfTime
from homeassistant.core import HomeAssistant, callback

from .const import (
    DOMAIN,
)
from .coordinator import RoiCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities
):
    coordinator = entry.runtime_data

    entities = [
        RoiSummarySensor(coordinator, entry),
        EfficiencySensor(coordinator, entry),
        DaysSensor(coordinator, entry),
        SavingsSensor(coordinator, entry),
        OpportunitySensor(coordinator, entry),
        NetBenefitSensor(coordinator, entry),
        NetDailySensor(coordinator, entry),
        RoidaysSensor(coordinator, entry),
        RoiDateSensor(coordinator, entry),
        ChargedSinceStartSensor(coordinator, entry),
        DischargedSinceStartSensor(coordinator, entry),
        MoneyEffOutSensor(coordinator, entry),
        MoneyEffInSensor(coordinator, entry),
        SpecificNetYieldSensor(coordinator, entry),
        CyclesPerDaySensor(coordinator, entry),
        CapacitySensor(coordinator, entry),
        StartDateSensor(coordinator, entry),
    ]

    async_add_entities(entities)


class BaseRoiSensor(SensorEntity):
    _attr_has_entity_name = False

    def __init__(self, coordinator: RoiCoordinator, entry: ConfigEntry):
        self.coordinator = coordinator
        self.entry = entry

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self.entry.entry_id)},
            "name": self.entry.title or "Marstek ROI History",
            "manufacturer": "Custom",
            "model": "Marstek ROI History Virtual Device",
        }

    @property
    def available(self) -> bool:
        return (
            self.coordinator.last_update_success and self.coordinator.data["inputs_ok"]
        )

    @property
    def should_poll(self) -> bool:
        return False

    async def async_added_to_hass(self):
        self.async_on_remove(
            self.coordinator.async_add_listener(self._handle_coordinator_update)
        )

    @callback
    def _handle_coordinator_update(self):
        self.async_write_ha_state()

    @property
    def _prefix(self) -> str:
        return self.entry.title or "Marstek ROI History"


class RoiSummarySensor(BaseRoiSensor):
    @property
    def extra_state_attributes(self):
        d = self.coordinator.data or {}
        return {
            "grid_price_entity": d.get("price_entity"),
            "current_grid_price_eur_per_kwh": d.get("grid_price"),
            "weighted_grid_price_eur_per_kwh": round(d["weighted_price"], 7)
            if d.get("weighted_price") is not None
            else None,
            "estimated_price_intervals": d.get("estimated"),
        }

    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} ROI Summary"

    @property
    def icon(self) -> str:
        return "mdi:cash-clock"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_roi_summary"

    @property
    def native_unit_of_measurement(self):
        return CURRENCY_EURO

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return round(d.get("net_benefit_eur", 0.0), 2)


class EfficiencySensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} Efficiency"

    @property
    def icon(self) -> str:
        return "mdi:percent"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_efficiency"

    @property
    def native_unit_of_measurement(self):
        return "%"

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return round(d.get("efficiency", 0.0), 2)


class DaysSensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} Days in Operation"

    @property
    def icon(self) -> str:
        return "mdi:calendar-range"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_days"

    @property
    def native_unit_of_measurement(self):
        return UnitOfTime.DAYS

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return d.get("days")


class SavingsSensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} Avoided Grid Costs"

    @property
    def icon(self) -> str:
        return "mdi:transmission-tower-export"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_savings_gross"

    @property
    def native_unit_of_measurement(self):
        return CURRENCY_EURO

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return round(d.get("avoided_eur", 0.0), 2)


class OpportunitySensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} Opportunity Costs"

    @property
    def icon(self) -> str:
        return "mdi:cash-minus"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_opportunity"

    @property
    def native_unit_of_measurement(self):
        return CURRENCY_EURO

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return round(d.get("opportunity_eur", 0.0), 2)


class NetBenefitSensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} Net Benefit"

    @property
    def icon(self) -> str:
        return "mdi:cash-plus"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_net_benefit"

    @property
    def native_unit_of_measurement(self):
        return CURRENCY_EURO

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return round(d.get("net_benefit_eur", 0.0), 2)


class NetDailySensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} Net Benefit per Day"

    @property
    def icon(self) -> str:
        return "mdi:calendar-multiselect"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_net_daily"

    @property
    def native_unit_of_measurement(self):
        return "€/day"

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return round(d.get("net_daily_eur", 0.0), 2)


class RoidaysSensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} ROI Days Remaining"

    @property
    def icon(self) -> str:
        return "mdi:calendar-clock"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_roi_days"

    @property
    def native_unit_of_measurement(self):
        return UnitOfTime.DAYS

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return d.get("roi_days_remaining")


class RoiDateSensor(BaseRoiSensor):
    @property
    def name(self) -> str:
        return f"{self._prefix} ROI Date"

    @property
    def icon(self) -> str:
        return "mdi:calendar"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_roi_date"

    @property
    def device_class(self):
        return SensorDeviceClass.DATE

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        v = d.get("roi_date")
        if not v:
            return None
        try:
            return dt_date.fromisoformat(v)
        except (ValueError, TypeError):
            return None


class ChargedSinceStartSensor(BaseRoiSensor):
    @property
    def name(self) -> str:
        return f"{self._prefix} Charged since Start"

    @property
    def icon(self) -> str:
        return "mdi:battery-arrow-up"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_charged_since_start"

    @property
    def device_class(self):
        return SensorDeviceClass.ENERGY

    @property
    def native_unit_of_measurement(self):
        return UnitOfEnergy.KILO_WATT_HOUR

    @property
    def state_class(self):
        return SensorStateClass.TOTAL_INCREASING

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return d.get("charged_since_start_kwh")


class DischargedSinceStartSensor(BaseRoiSensor):
    @property
    def name(self) -> str:
        return f"{self._prefix} Discharged since Start"

    @property
    def icon(self) -> str:
        return "mdi:battery-arrow-down"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_discharged_since_start"

    @property
    def device_class(self):
        return SensorDeviceClass.ENERGY

    @property
    def native_unit_of_measurement(self):
        return UnitOfEnergy.KILO_WATT_HOUR

    @property
    def state_class(self):
        return SensorStateClass.TOTAL_INCREASING

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return d.get("discharged_since_start_kwh")


class MoneyEffOutSensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} Money Efficiency (per kWh_out)"

    @property
    def icon(self) -> str:
        return "mdi:cash-refund"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_money_eff_out"

    @property
    def native_unit_of_measurement(self):
        return "€/kWh"

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        v = d.get("money_eff_out_eur_per_kwh_out")
        return None if v is None else round(v, 3)


class MoneyEffInSensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} Money Efficiency (per kWh_in)"

    @property
    def icon(self) -> str:
        return "mdi:cash-plus"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_money_eff_in"

    @property
    def native_unit_of_measurement(self):
        return "€/kWh"

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        v = d.get("money_eff_in_eur_per_kwh_in")
        return None if v is None else round(v, 3)


class SpecificNetYieldSensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} Specific Net Yield"

    @property
    def icon(self) -> str:
        return "mdi:lightning-bolt"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_sny"

    @property
    def native_unit_of_measurement(self):
        return "€/kWhcap/day"

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        v = d.get("specific_net_yield_eur_per_kwhcap_day")
        return None if v is None else round(v, 4)


class CyclesPerDaySensor(BaseRoiSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def name(self) -> str:
        return f"{self._prefix} Cycles per Day"

    @property
    def icon(self) -> str:
        return "mdi:repeat"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_cycles_per_day"

    @property
    def native_unit_of_measurement(self):
        return "cycles/day"

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        v = d.get("cycles_per_day")
        return None if v is None else round(v, 4)


class CapacitySensor(BaseRoiSensor):
    @property
    def name(self) -> str:
        return f"{self._prefix} Battery Usable Capacity"

    @property
    def icon(self) -> str:
        return "mdi:battery-heart-variant"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_capacity"

    @property
    def native_unit_of_measurement(self):
        return UnitOfEnergy.KILO_WATT_HOUR

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        return d.get("capacity_kwh")


class StartDateSensor(BaseRoiSensor):
    @property
    def name(self) -> str:
        return f"{self._prefix} Start Date"

    @property
    def icon(self) -> str:
        return "mdi:calendar-start"

    @property
    def unique_id(self) -> str:
        return f"{self.entry.entry_id}_start_date"

    @property
    def device_class(self):
        return SensorDeviceClass.DATE

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        v = d.get("start_date")
        try:
            return dt_date.fromisoformat(v) if v else None
        except (ValueError, TypeError):
            return None
