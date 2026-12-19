"""Integration tests with real HA Core, temporary storage and synthetic meters."""

import asyncio
import tempfile
from unittest import IsolatedAsyncioTestCase

from homeassistant import bootstrap, config_entries, core, loader
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

DOMAIN = "battery_storage_roi_history"
CHARGE = "sensor.test_charge"
DISCHARGE = "sensor.test_discharge"


class BatteryTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.hass = hass = core.HomeAssistant(tmp)
        hass.config.skip_pip = True
        hass.config.language = "de"
        loader.async_setup(hass)
        hass.config_entries = config_entries.ConfigEntries(hass, {})
        self.assertIn(DOMAIN, await loader.async_get_custom_components(hass))
        self.assertIsNot(await bootstrap.async_load_base_functionality(hass), False)
        for platform in ("sensor", "binary_sensor"):
            self.assertTrue(await async_setup_component(hass, platform, {}))
        self.values = {
            "name": "Test battery",
            "start_date": dt_util.now().date().isoformat(),
            "install_cost_eur": 1000,
            "grid_price_eur_per_kwh": 0.30,
            "feedin_price_eur_per_kwh": 0.08,
            "charged_kwh_entity": CHARGE,
            "discharged_kwh_entity": DISCHARGE,
            "baseline_charged_kwh": 5,
            "baseline_discharged_kwh": 2,
            "usable_capacity_kwh": 5,
            "inclusive_days": True,
        }
        self.meter(CHARGE, 105)
        self.meter(DISCHARGE, 87)

    def meter(self, name, value, unit="kWh", kind="total_increasing"):
        self.hass.states.async_set(
            name, str(value), {"unit_of_measurement": unit, "state_class": kind}
        )

    async def asyncTearDown(self):
        for entry in list(self.hass.config_entries.async_entries(DOMAIN)):
            await self.hass.config_entries.async_remove(entry.entry_id)
        await self.hass.async_stop(force=True)

    async def add(self):
        flow = self.hass.config_entries.flow
        form = await flow.async_init(DOMAIN, context={"source": "user"})
        result = await flow.async_configure(form["flow_id"], self.values.copy())
        self.assertEqual(result["type"], "create_entry")
        await self.hass.async_block_till_done()
        self.entry = result["result"]
        self.assertEqual(self.entry.state, config_entries.ConfigEntryState.LOADED)
        self.ids = self.identities()
        self.assertEqual(len(self.ids), 18)

    def identities(self):
        entries = er.async_entries_for_config_entry(
            er.async_get(self.hass), self.entry.entry_id
        )
        return {
            entity.unique_id.removeprefix(self.entry.entry_id + "_"): entity.entity_id
            for entity in entries
        }

    def state(self, key):
        return self.hass.states.get(self.ids[key]).state

    async def test_calculations_statistics_and_options(self):
        await self.add()
        self.assertEqual(self.state("inputs_ok"), "on")
        self.assertEqual(float(self.state("efficiency")), 85)
        self.assertEqual(float(self.state("net_benefit")), 17.5)
        self.assertEqual(float(self.state("charged_since_start")), 100)
        self.assertEqual(float(self.state("discharged_since_start")), 85)
        classes = [
            self.hass.states.get(e).attributes.get("state_class")
            for e in self.ids.values()
        ]
        self.assertEqual(classes.count("measurement"), 12)
        self.assertEqual(classes.count("total_increasing"), 2)
        options = self.hass.config_entries.options
        form = await options.async_init(self.entry.entry_id)
        result = await options.async_configure(
            form["flow_id"], dict(self.values, grid_price_eur_per_kwh=0.4)
        )
        self.assertEqual(result["type"], "create_entry")
        await self.hass.async_block_till_done()
        self.assertEqual(self.identities(), self.ids)
        self.assertEqual(float(self.state("net_benefit")), 26)

    async def test_no_false_reset_and_recovery(self):
        await self.add()
        for value, unit in [
            ("unavailable", "kWh"),
            ("unknown", "kWh"),
            ("nan", "kWh"),
            ("inf", "kWh"),
            (110, "Wh"),
            (0, "kWh"),
            (100, "kWh"),
        ]:
            self.meter(CHARGE, value, unit)
            await self.entry.runtime_data.async_refresh()
            self.assertEqual(self.state("inputs_ok"), "off")
            self.assertEqual(self.state("net_benefit"), "unavailable")
            self.assertEqual(self.state("charged_since_start"), "unavailable")
        self.meter(CHARGE, 106)
        await self.entry.runtime_data.async_refresh()
        self.assertEqual(self.state("inputs_ok"), "on")
        self.assertEqual(float(self.state("charged_since_start")), 101)

    async def test_missing_at_setup_and_real_zero(self):
        self.hass.states.async_remove(CHARGE)
        self.meter(DISCHARGE, 2)
        await self.add()
        self.assertEqual(self.state("inputs_ok"), "off")
        self.meter(CHARGE, 5)
        await self.entry.runtime_data.async_refresh()
        self.assertEqual(float(self.state("charged_since_start")), 0)
        self.assertEqual(self.state("roi_date"), "unknown")

    async def test_duplicate_rejected(self):
        flow = self.hass.config_entries.flow
        form = await flow.async_init(DOMAIN, context={"source": "user"})
        result = await flow.async_configure(
            form["flow_id"], dict(self.values, discharged_kwh_entity=CHARGE)
        )
        self.assertEqual(result["errors"], {"base": "same_sensor"})
        flow.async_abort(form["flow_id"])

    async def test_wrong_unit_rejected(self):
        self.meter(CHARGE, 1000, "W", "measurement")
        flow = self.hass.config_entries.flow
        form = await flow.async_init(DOMAIN, context={"source": "user"})
        result = await flow.async_configure(form["flow_id"], self.values.copy())
        self.assertEqual(result["errors"], {"base": "invalid_meter"})
        flow.async_abort(form["flow_id"])

    async def test_extremely_long_payback(self):
        self.values["install_cost_eur"] = 100000
        self.meter(CHARGE, 5.01)
        self.meter(DISCHARGE, 2.01)
        await self.add()
        self.assertEqual(self.state("inputs_ok"), "on")
        self.assertEqual(self.state("roi_date"), "unknown")
