from __future__ import annotations

import asyncio
import logging
import math
from dataclasses import asdict
from datetime import date as dt_date
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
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
    CONF_PRICE_ENTITY,
    CONF_START_DATE,
    CONF_USABLE_CAPACITY,
    CONF_VALUATION_RESET,
    DOMAIN,
)
from .pricing import Valuation, price_in_eur

_LOGGER = logging.getLogger(__name__)
UPDATE_INTERVAL = timedelta(minutes=5)
# Price sources may load later than the meters after a restart.
STARTUP_GRACE = timedelta(minutes=10)


def meter_id(hass, entity_id):
    """Return an ID that survives renaming, if the meter is registered."""
    entry = er.async_get(hass).async_get(entity_id)
    return entry.id if entry else entity_id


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
            name="Marstek ROI History",
            update_interval=UPDATE_INTERVAL,
        )
        self.entry = entry
        self.last_valid = None
        self.settings = {**entry.data, **entry.options}
        self.price_id = self.settings.get(CONF_PRICE_ENTITY)
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", atomic_writes=True)
        self.valuation = None
        self.source = {}
        self.restored = False
        self.starting_until = None
        self.unsub = None

    async def async_prepare(self):
        saved = await self.store.async_load()
        base = _num_cfg(self.settings.get(CONF_BASELINE_DISCHARGED))
        if (
            saved
            and saved["baseline"] == base
            and saved.get("reset") == self.settings.get(CONF_VALUATION_RESET)
        ):
            self.valuation = Valuation(**saved)
            if self.valuation.meter is None:
                self.valuation.meter = meter_id(
                    self.hass, self.settings[CONF_DISCHARGED_ENTITY]
                )
            self.restored = True
            if not self.valuation.price_gap:
                self.starting_until = dt_util.utcnow() + STARTUP_GRACE
        ids = [
            self.settings[CONF_CHARGED_ENTITY],
            self.settings[CONF_DISCHARGED_ENTITY],
        ]
        if self.price_id:
            ids.append(self.price_id)
        self.source = {key: self.hass.states.get(key) for key in ids}
        self.unsub = async_track_state_change_event(self.hass, ids, self._changed)
        self.entry.async_on_unload(self._stop)

    @callback
    def _stop(self):
        if self.unsub:
            self.unsub()
            self.unsub = None

    async def async_flush(self):
        self._stop()
        if self.valuation is not None:
            await self.store.async_save(asdict(self.valuation))

    @callback
    def _changed(self, event):
        # Consume events in order, even when multiple state changes share a loop tick.
        key = event.data["entity_id"]
        self.source[key] = event.data["new_state"]
        if not self.unsub:
            return
        if key == self.price_id or not (self.data or {}).get("inputs_ok"):
            self.async_set_updated_data(self._calculate())
        elif key == self.settings[CONF_DISCHARGED_ENTITY]:
            # Keep the latest accepted meter for a tariff change during an outage.
            self._price_energy()

    @callback
    def _price_energy(self, periodic=False):
        s = self.settings
        price = (
            price_in_eur(self.source[self.price_id])
            if self.price_id
            else s.get(CONF_GRID_PRICE)
        )
        base = _num_cfg(s.get(CONF_BASELINE_DISCHARGED))
        reading = _num_state(self.source[s[CONF_DISCHARGED_ENTITY]])
        if self.valuation is None:
            if price is None:
                return None
            self.valuation = Valuation(
                base,
                base,
                0.0,
                float(price),
                meter=meter_id(self.hass, s[CONF_DISCHARGED_ENTITY]),
                reset=s.get(CONF_VALUATION_RESET),
            )
            before = None
        else:
            before = self._tariff_state()
        value = self.valuation
        now = dt_util.utcnow()
        if reading is not None and not value.plausible(
            reading, now.timestamp(), _num_cfg(s.get(CONF_USABLE_CAPACITY, 5.12))
        ):
            reading = None
        if self.starting_until and now >= self.starting_until:
            self.starting_until = None
        if self.restored and reading is not None:
            if (
                price is not None
                and reading > value.reading
                and price != value.rate
            ):
                value.estimated = True
            self.restored = False
        value.advance(
            reading, price, now.timestamp(), starting=self.starting_until is not None
        )
        if price is not None:
            self.starting_until = None
        changed = before != self._tariff_state()
        if changed or periodic:
            # Persist tariff boundaries promptly, batch regular meter checkpoints.
            self.store.async_delay_save(lambda: asdict(value), 0 if changed else 2)
        return price

    def _tariff_state(self):
        value = self.valuation
        return value.rate, value.price_gap, value.pending, value.estimated

    async def _async_update_data(self):
        # Dispatch queued state events in their original order before polling.
        await asyncio.sleep(0)
        return self._calculate(periodic=True)

    @callback
    def _calculate(self, periodic=False):
        s = self.settings
        grid_price = self._price_energy(periodic)
        charged_state = self.source[s[CONF_CHARGED_ENTITY]]
        discharged_state = self.source[s[CONF_DISCHARGED_ENTITY]]

        charged_total = _num_state(charged_state)
        discharged_total = _num_state(discharged_state)

        baseline_charged = _num_cfg(s.get(CONF_BASELINE_CHARGED, 0.0))
        baseline_discharged = _num_cfg(s.get(CONF_BASELINE_DISCHARGED, 0.0))

        if (
            grid_price is None
            or self.valuation is None
            or charged_total is None
            or discharged_total is None
            or s[CONF_CHARGED_ENTITY] == s[CONF_DISCHARGED_ENTITY]
            or charged_total < baseline_charged
            # Accepted readings are already in the valuation.
            or discharged_total != self.valuation.reading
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

        feedin_price = _num_cfg(s[CONF_FEEDIN_PRICE])
        install_cost = _num_cfg(s[CONF_INSTALL_COST])
        capacity = max(0.0, _num_cfg(s.get(CONF_USABLE_CAPACITY, 5.12)))

        efficiency = (discharged / charged * 100.0) if charged > 0 else 0.0

        avoided = self.valuation.avoided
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
        money_eff_out = net_benefit / discharged if discharged > 0 else None
        money_eff_in = net_benefit / charged if charged > 0 else None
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
            "price_entity": self.price_id,
            "estimated": self.valuation.estimated,
            "weighted_price": avoided / discharged if discharged else None,
            "feedin_price": feedin_price,
            "start_date": start.date().isoformat(),
            "capacity_kwh": capacity,
            "money_eff_out_eur_per_kwh_out": money_eff_out,
            "money_eff_in_eur_per_kwh_in": money_eff_in,
            "specific_net_yield_eur_per_kwhcap_day": sny,
            "cycles_per_day": cycles_per_day,
        }
