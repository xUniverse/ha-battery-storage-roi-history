from __future__ import annotations

from datetime import date, datetime
from math import isfinite
from uuid import uuid4

try:
    import probatio as vol
except ImportError:
    import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BASELINE_CHARGED,
    CONF_BASELINE_DISCHARGED,
    CONF_CHARGED_ENTITY,
    CONF_DISCHARGED_ENTITY,
    CONF_FEEDIN_PRICE,
    CONF_GRID_PRICE,
    CONF_INCLUSIVE_DAYS,
    CONF_INSTALL_COST,
    CONF_PRICE_ENTITY,
    CONF_START_DATE,
    CONF_USABLE_CAPACITY,
    CONF_VALUATION_RESET,
    DOMAIN,
)
from .coordinator import meter_id
from .pricing import price_in_eur

DATE_PATTERNS = [
    "%Y-%m-%d",
    "%d.%m.%Y",
    "%d.%m.%y",
    "%d/%m/%Y",
    "%d/%m/%y",
    "%d-%m-%Y",
    "%d-%m-%y",
]


def _normalize_date(val) -> str | None:
    if val is None:
        return None
    if isinstance(val, (datetime, date)):
        return val.date().isoformat() if isinstance(val, datetime) else val.isoformat()
    if isinstance(val, dict):
        val = val.get("date", val)
        if isinstance(val, (datetime, date)):
            return (
                val.date().isoformat() if isinstance(val, datetime) else val.isoformat()
            )
        if isinstance(val, dict) and all(k in val for k in ("year", "month", "day")):
            try:
                return date(
                    int(val["year"]), int(val["month"]), int(val["day"])
                ).isoformat()
            except (TypeError, ValueError):
                return None
    if isinstance(val, str):
        value = val.strip()
        try:
            return datetime.fromisoformat(value).date().isoformat()
        except ValueError:
            for pattern in DATE_PATTERNS:
                try:
                    return datetime.strptime(value, pattern).date().isoformat()
                except ValueError:
                    continue
    return None


def _num(value, default=0.0):
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return default


def _schema(values, *, options=False):
    fields = {
        vol.Required(
            CONF_NAME, default=values.get(CONF_NAME, "Marstek ROI History")
        ): str,
        vol.Required(
            CONF_START_DATE,
            default=values.get(CONF_START_DATE, dt_util.now().date().isoformat()),
        ): selector.DateSelector(),
        vol.Required(
            CONF_INSTALL_COST, default=_num(values.get(CONF_INSTALL_COST), 1100.0)
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=0, step=1, mode=selector.NumberSelectorMode.BOX
            )
        ),
        vol.Optional(
            CONF_PRICE_ENTITY,
            description={"suggested_value": values[CONF_PRICE_ENTITY]}
            if values.get(CONF_PRICE_ENTITY)
            else {},
        ): selector.EntitySelector(
            selector.EntitySelectorConfig(domain=["sensor", "input_number", "number"])
        ),
        vol.Optional(
            CONF_GRID_PRICE,
            description={"suggested_value": values[CONF_GRID_PRICE]}
            if values.get(CONF_GRID_PRICE) is not None
            else {},
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                step="any", mode=selector.NumberSelectorMode.BOX
            )
        ),
        vol.Required(
            CONF_FEEDIN_PRICE, default=_num(values.get(CONF_FEEDIN_PRICE), 0.075)
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=0, step=0.001, mode=selector.NumberSelectorMode.BOX
            )
        ),
        vol.Required(
            CONF_CHARGED_ENTITY, default=values.get(CONF_CHARGED_ENTITY)
        ): selector.EntitySelector(selector.EntitySelectorConfig(domain=["sensor"])),
        vol.Required(
            CONF_DISCHARGED_ENTITY, default=values.get(CONF_DISCHARGED_ENTITY)
        ): selector.EntitySelector(selector.EntitySelectorConfig(domain=["sensor"])),
        vol.Optional(
            CONF_BASELINE_CHARGED,
            default=_num(values.get(CONF_BASELINE_CHARGED), 0.0),
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=0, step=0.001, mode=selector.NumberSelectorMode.BOX
            )
        ),
        vol.Optional(
            CONF_BASELINE_DISCHARGED,
            default=_num(values.get(CONF_BASELINE_DISCHARGED), 0.0),
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=0, step=0.001, mode=selector.NumberSelectorMode.BOX
            )
        ),
        vol.Required(
            CONF_USABLE_CAPACITY,
            default=_num(values.get(CONF_USABLE_CAPACITY), 5.12),
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=0.1, step=0.01, mode=selector.NumberSelectorMode.BOX
            )
        ),
        vol.Optional(
            CONF_INCLUSIVE_DAYS, default=values.get(CONF_INCLUSIVE_DAYS, True)
        ): selector.BooleanSelector(),
    }
    if options:
        fields[vol.Optional("confirm_revaluation", default=False)] = (
            selector.BooleanSelector()
        )
    return vol.Schema(fields)


def _normalize_input(hass, user_input):
    result = dict(user_input)
    normalized_date = _normalize_date(result.get(CONF_START_DATE))
    if not normalized_date or normalized_date > dt_util.now().date().isoformat():
        raise ValueError("invalid_date")
    if result[CONF_CHARGED_ENTITY] == result[CONF_DISCHARGED_ENTITY]:
        raise ValueError("same_sensor")
    for key in (CONF_CHARGED_ENTITY, CONF_DISCHARGED_ENTITY):
        state = hass.states.get(result[key])
        if (
            state is not None
            and state.state not in ("unknown", "unavailable")
            and (
                state.attributes.get("unit_of_measurement") != "kWh"
                or state.attributes.get("state_class") == "measurement"
            )
        ):
            raise ValueError("invalid_meter")
    price_entity = result.get(CONF_PRICE_ENTITY) or None
    # Explicit None clears a previous selection when options override entry.data.
    result[CONF_PRICE_ENTITY] = price_entity
    if price_entity:
        state = hass.states.get(price_entity)
        if price_entity in (
            result[CONF_CHARGED_ENTITY],
            result[CONF_DISCHARGED_ENTITY],
        ) or (
            state is not None
            and state.state not in ("unknown", "unavailable")
            and price_in_eur(state) is None
        ):
            raise ValueError("invalid_price")
    elif result.get(CONF_GRID_PRICE) is None:
        raise ValueError("missing_price")
    fixed = result.get(CONF_GRID_PRICE)
    if fixed is not None and not isfinite(_num(fixed, float("nan"))):
        raise ValueError("invalid_price")
    result[CONF_GRID_PRICE] = _num(fixed) if fixed is not None else None
    result[CONF_START_DATE] = normalized_date
    defaults = {
        CONF_INSTALL_COST: 1100.0,
        CONF_FEEDIN_PRICE: 0.075,
        CONF_BASELINE_CHARGED: 0.0,
        CONF_BASELINE_DISCHARGED: 0.0,
        CONF_USABLE_CAPACITY: 5.12,
    }
    for key, default in defaults.items():
        result[key] = _num(result.get(key), default)
    result[CONF_INCLUSIVE_DAYS] = bool(result.get(CONF_INCLUSIVE_DAYS, True))
    return result


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                values = _normalize_input(self.hass, user_input)
            except ValueError as err:
                errors["base"] = str(err)
            else:
                title = values.pop(CONF_NAME, "Marstek ROI History")
                return self.async_create_entry(title=title, data=values)
        defaults = {
            CONF_NAME: "Marstek ROI History",
            CONF_INSTALL_COST: 1100.0,
            CONF_FEEDIN_PRICE: 0.075,
            CONF_BASELINE_CHARGED: 0.0,
            CONF_BASELINE_DISCHARGED: 0.0,
            CONF_USABLE_CAPACITY: 5.12,
            CONF_INCLUSIVE_DAYS: True,
        }
        defaults.update(user_input or {})
        return self.async_show_form(
            step_id="user", data_schema=_schema(defaults), errors=errors
        )

    async def async_step_import(self, import_config):
        return await self.async_step_user(import_config)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return BatteryRoiOptionsFlow()


class BatteryRoiOptionsFlow(config_entries.OptionsFlow):
    """Edit calculation inputs after initial setup."""

    def _meter_replaced(self, previous, values):
        """A renamed entity is still the same meter."""
        new = values[CONF_DISCHARGED_ENTITY]
        if new == previous[CONF_DISCHARGED_ENTITY]:
            return False
        coordinator = getattr(self.config_entry, "runtime_data", None)
        valuation = coordinator.valuation if coordinator else None
        return valuation is None or valuation.meter != meter_id(self.hass, new)

    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                values = _normalize_input(self.hass, user_input)
            except ValueError as err:
                errors["base"] = str(err)
            else:
                previous = {**self.config_entry.data, **self.config_entry.options}
                confirmed = values.pop("confirm_revaluation", False)
                if not confirmed and (
                    values[CONF_BASELINE_DISCHARGED]
                    != _num(previous.get(CONF_BASELINE_DISCHARGED))
                    or self._meter_replaced(previous, values)
                ):
                    return self.async_show_form(
                        step_id="init",
                        data_schema=_schema(user_input, options=True),
                        errors={"base": "confirm_revaluation"},
                    )
                values[CONF_VALUATION_RESET] = (
                    uuid4().hex if confirmed else previous.get(CONF_VALUATION_RESET)
                )
                title = values.pop(CONF_NAME, self.config_entry.title)
                if title != self.config_entry.title:
                    self.hass.config_entries.async_update_entry(
                        self.config_entry, title=title
                    )
                return self.async_create_entry(title="", data=values)
        current = {
            **self.config_entry.data,
            **self.config_entry.options,
            CONF_NAME: self.config_entry.title,
        }
        return self.async_show_form(
            step_id="init",
            data_schema=_schema({**current, **(user_input or {})}, options=True),
            errors=errors,
        )
