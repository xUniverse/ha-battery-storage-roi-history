from __future__ import annotations

import logging
import math
from datetime import date as dt_date
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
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
    CONF_START_DATE,
    CONF_USABLE_CAPACITY,
)

_LOGGER = logging.getLogger(__name__)
UPDATE_INTERVAL = timedelta(minutes=5)


def _num_state(state_obj):
    """Only cumulative readings in kWh can be compared with the baselines."""
    if state_obj is None or state_obj.attributes.get("unit_of_measurement") != "kWh":
        return None
    if state_obj.attributes.get("state_class") == "measurement":
        return None
    try:
        value = float(state_obj.state.replace(",", "."))
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) and value >= 0 else None


def _num_cfg(v, default=0.0):
    try:
        return float(str(v).replace(",", "."))
    except (ValueError, TypeError):
        return default


class RoiCoordinator(DataUpdateCoordinator):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry):
        super().__init__(
            hass,
            _LOGGER,
            name="Battery Storage ROI History",
            update_interval=UPDATE_INTERVAL,
        )
        self.entry = entry
        self.last_valid = None

    async def _async_update_data(self):
        # Options override initial setup values, allowing post-setup editing.
        s = {**self.entry.data, **self.entry.options}

        charged_state = self.hass.states.get(s[CONF_CHARGED_ENTITY])
        discharged_state = self.hass.states.get(s[CONF_DISCHARGED_ENTITY])

        charged_total = _num_state(charged_state)
        discharged_total = _num_state(discharged_state)

        baseline_charged = _num_cfg(s.get(CONF_BASELINE_CHARGED, 0.0))
        baseline_discharged = _num_cfg(s.get(CONF_BASELINE_DISCHARGED, 0.0))

        if (
            charged_total is None
            or discharged_total is None
            or s[CONF_CHARGED_ENTITY] == s[CONF_DISCHARGED_ENTITY]
            or charged_total < baseline_charged
            or discharged_total < baseline_discharged
            or (
                self.last_valid is not None
                and (
                    charged_total < self.last_valid[0]
                    or discharged_total < self.last_valid[1]
                )
            )
        ):
            # A false zero would look like a meter reset in long-term statistics.
            return {"inputs_ok": False}
        self.last_valid = (charged_total, discharged_total)
        charged = charged_total - baseline_charged
        discharged = discharged_total - baseline_discharged

        now = dt_util.now()
        start = datetime.fromisoformat(s[CONF_START_DATE]).replace(tzinfo=now.tzinfo)
        inclusive = s.get(CONF_INCLUSIVE_DAYS, True)

        delta_days = (now.date() - start.date()).days
        days = max(1, delta_days + (1 if inclusive else 0))

        grid_price = _num_cfg(s[CONF_GRID_PRICE])
        feedin_price = _num_cfg(s[CONF_FEEDIN_PRICE])
        install_cost = _num_cfg(s[CONF_INSTALL_COST])
        capacity = max(0.0, _num_cfg(s.get(CONF_USABLE_CAPACITY, 5.12)))

        efficiency = (discharged / charged * 100.0) if charged > 0 else 0.0
        eta = (discharged / charged) if charged > 0 else 0.0

        avoided = discharged * grid_price
        opportunity = charged * feedin_price
        net_benefit = avoided - opportunity
        net_daily = net_benefit / days if days > 0 else 0.0

        remaining = install_cost - net_benefit
        if net_daily > 0 and remaining > 0:
            projection = remaining / net_daily
            roi_days_remaining = (
                math.ceil(projection) if math.isfinite(projection) else None
            )
            roi_date = None
            if (
                roi_days_remaining is not None
                and roi_days_remaining <= (dt_date.max - now.date()).days
            ):
                roi_date = (now.date() + timedelta(days=roi_days_remaining)).isoformat()
        else:
            roi_days_remaining = 0 if remaining <= 0 else None
            roi_date = now.date().isoformat() if remaining <= 0 else None

        # Comparison metrics
        money_eff_out = (grid_price - (feedin_price / eta)) if eta > 0 else None
        money_eff_in = (eta * grid_price - feedin_price) if eta > 0 else None
        sny = (net_daily / capacity) if capacity > 0 else None
        cycles_per_day = (
            (discharged / (capacity * days)) if (capacity > 0 and days > 0) else None
        )

        return {
            "inputs_ok": True,
            "charged_kwh": charged_total,
            "discharged_kwh": discharged_total,
            "charged_since_start_kwh": round(charged, 3),
            "discharged_since_start_kwh": round(discharged, 3),
            "days": days,
            "efficiency": efficiency,
            "avoided_eur": avoided,
            "opportunity_eur": opportunity,
            "net_benefit_eur": net_benefit,
            "net_daily_eur": net_daily,
            "roi_days_remaining": roi_days_remaining,
            "roi_date": roi_date,
            "install_cost_eur": install_cost,
            "grid_price": grid_price,
            "feedin_price": feedin_price,
            "start_date": start.date().isoformat(),
            "capacity_kwh": capacity,
            "money_eff_out_eur_per_kwh_out": money_eff_out,
            "money_eff_in_eur_per_kwh_in": money_eff_in,
            "specific_net_yield_eur_per_kwhcap_day": sny,
            "cycles_per_day": cycles_per_day,
        }
