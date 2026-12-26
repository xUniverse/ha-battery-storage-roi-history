"""Integration tests with real HA Core, temporary storage and synthetic meters."""

import asyncio
import tempfile
from datetime import timedelta
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from homeassistant import bootstrap, config_entries, core, loader
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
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
        self.assertEqual(float(self.state("net_benefit")), 17.5)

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

    def price(self, value, unit="EUR/kWh"):
        self.hass.states.async_set(
            "input_number.test_tariff", str(value), {"unit_of_measurement": unit}
        )

    async def dynamic(self, value=0.30):
        self.values.pop("grid_price_eur_per_kwh")
        self.values["grid_price_entity"] = "input_number.test_tariff"
        self.price(value)
        await self.add()

    async def settle(self):
        await self.hass.async_block_till_done()
        await self.entry.runtime_data.async_refresh()
        await self.hass.async_block_till_done()
        return self.entry.runtime_data.data

    async def test_tariff_boundaries_in_one_tick_and_reload(self):
        await self.dynamic()
        self.meter(DISCHARGE, 90)
        self.price(40, "ct/kWh")
        self.meter(DISCHARGE, 92)
        self.price(270.5, "EUR/MWh")
        self.meter(DISCHARGE, 94)
        data = await self.settle()
        expected = 88 * 0.30 + 2 * 0.40 + 2 * 0.2705
        self.assertAlmostEqual(data["avoided_eur"], expected)
        self.assertAlmostEqual(data["net_benefit_eur"], expected - 8)
        self.assertAlmostEqual(data["weighted_price"], expected / 92)
        self.assertAlmostEqual(
            data["money_eff_out_eur_per_kwh_out"], (expected - 8) / 92
        )
        self.assertAlmostEqual(
            data["money_eff_in_eur_per_kwh_in"], (expected - 8) / 100
        )
        self.assertFalse(data["estimated"])
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        self.assertEqual(self.identities(), self.ids)
        self.meter(DISCHARGE, 95)
        self.assertAlmostEqual((await self.settle())["avoided_eur"], expected + 0.2705)
        self.assertAlmostEqual((await self.settle())["avoided_eur"], expected + 0.2705)

    async def test_legacy_to_entity_and_back(self):
        await self.add()
        self.price(0.2705)
        options = self.hass.config_entries.options
        for changes in [
            {"grid_price_entity": "input_number.test_tariff"},
            {"grid_price_eur_per_kwh": 0.4},
        ]:
            form = await options.async_init(self.entry.entry_id)
            result = await options.async_configure(
                form["flow_id"], {**self.values, **changes}
            )
            self.assertEqual(result["type"], "create_entry")
            await self.hass.async_block_till_done()
            self.assertEqual(self.identities(), self.ids)
            if "grid_price_entity" in changes:
                self.assertAlmostEqual((await self.settle())["avoided_eur"], 25.5)
                self.meter(DISCHARGE, 97)
                self.assertAlmostEqual((await self.settle())["avoided_eur"], 28.205)
        self.price(0.9)
        self.meter(DISCHARGE, 99)
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 29.005)

    async def test_price_outage_zero_negative_and_meter_rollback(self):
        await self.dynamic()
        self.price("unavailable")
        await self.hass.async_block_till_done()
        self.assertEqual(self.state("inputs_ok"), "off")
        self.meter(DISCHARGE, 90)
        self.price(0)
        self.meter(DISCHARGE, 92)
        self.price(-0.15)
        self.meter(DISCHARGE, 93)
        data = await self.settle()
        self.assertTrue(data["estimated"])
        self.assertAlmostEqual(data["avoided_eur"], 88 * 0.30 - 0.15)
        self.meter(DISCHARGE, 0)
        self.assertFalse((await self.settle())["inputs_ok"])
        self.meter(DISCHARGE, 94)
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 88 * 0.30 - 0.3)

    async def test_price_change_during_meter_gap(self):
        await self.dynamic()
        self.meter(DISCHARGE, 88)
        self.meter(DISCHARGE, "unavailable")
        self.price(0.4)
        self.meter(DISCHARGE, 91)
        data = await self.settle()
        self.assertTrue(data["estimated"])
        self.assertAlmostEqual(data["avoided_eur"], 86 * 0.3 + 3 * 0.4)

    async def test_price_unavailable_at_setup(self):
        await self.dynamic("unavailable")
        self.assertEqual(self.state("inputs_ok"), "off")
        self.price("0,2705", "€/kWh")
        await self.hass.async_block_till_done()
        self.assertEqual(self.state("inputs_ok"), "on")
        self.assertAlmostEqual(self.entry.runtime_data.data["avoided_eur"], 85 * 0.2705)

    async def test_invalid_tariff(self):
        self.price(10, "W")
        flow = self.hass.config_entries.flow
        form = await flow.async_init(DOMAIN, context={"source": "user"})
        self.values.pop("grid_price_eur_per_kwh")
        result = await flow.async_configure(form["flow_id"], self.values.copy())
        self.assertEqual(result["errors"], {"base": "missing_price"})
        result = await flow.async_configure(
            form["flow_id"],
            dict(self.values, grid_price_entity="input_number.test_tariff"),
        )
        self.assertEqual(result["errors"], {"base": "invalid_price"})
        flow.async_abort(form["flow_id"])

    async def test_changed_baseline_requires_confirmation(self):
        await self.dynamic()
        self.price(0.55)
        await self.settle()
        options = self.hass.config_entries.options
        form = await options.async_init(self.entry.entry_id)
        values = {**self.values, "baseline_discharged_kwh": 3}
        result = await options.async_configure(form["flow_id"], values.copy())
        self.assertEqual(result["errors"], {"base": "confirm_revaluation"})
        self.assertAlmostEqual(self.entry.runtime_data.data["avoided_eur"], 25.5)
        result = await options.async_configure(
            form["flow_id"], dict(values, confirm_revaluation=True)
        )
        self.assertEqual(result["type"], "create_entry")
        await self.hass.async_block_till_done()
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 84 * 0.55)

    async def test_price_changed_while_offline(self):
        await self.dynamic()
        self.meter(DISCHARGE, 90)
        await self.settle()
        await self.hass.config_entries.async_unload(self.entry.entry_id)
        self.meter(DISCHARGE, 92)
        self.price(0.45)
        await self.hass.config_entries.async_setup(self.entry.entry_id)
        self.meter(DISCHARGE, 95)
        data = await self.settle()
        self.assertTrue(data["estimated"])
        self.assertAlmostEqual(data["avoided_eur"], 90 * 0.30 + 3 * 0.45)

    async def test_german_names_and_price_attributes(self):
        import json
        from pathlib import Path

        await self.add()
        directory = Path(__file__).resolve().parents[1] / "custom_components" / DOMAIN
        de = json.loads(
            (directory / "translations/de.json").read_text(encoding="utf-8")
        )["entity"]
        en = json.loads(
            (directory / "translations/en.json").read_text(encoding="utf-8")
        )["entity"]
        self.assertEqual(set(self.ids), set(de["sensor"]) | set(de["binary_sensor"]))
        self.assertEqual(de["sensor"]["efficiency"]["name"], "Wirkungsgrad")
        self.assertEqual(
            de["binary_sensor"]["inputs_ok"]["name"], "Eingangswerte gültig"
        )
        for key, eid in self.ids.items():
            domain = eid.split(".")[0]
            label = de[domain][key]["name"]
            self.assertNotEqual(label, en[domain][key]["name"])
            self.assertEqual(self.hass.states.get(eid).name, f"Test battery {label}")
            self.assertEqual(
                er.async_get(self.hass).async_get(eid).translation_key, key
            )
        translations = de["sensor"]["roi_summary"]["state_attributes"]
        self.assertEqual(len(translations), 4)
        self.assertTrue(
            set(translations)
            <= set(self.hass.states.get(self.ids["roi_summary"]).attributes)
        )

    async def test_english_names(self):
        self.hass.config.language = "en"
        await self.add()
        for key, label in (
            ("roi_summary", "ROI Summary"),
            ("efficiency", "Efficiency"),
            ("inputs_ok", "Inputs OK"),
        ):
            self.assertEqual(
                self.hass.states.get(self.ids[key]).name, f"Test battery {label}"
            )

    async def test_custom_label_and_registry_ids_survive_reload(self):
        await self.add()
        registry = er.async_get(self.hass)
        eid = self.ids["efficiency"]
        registry.async_update_entity(eid, name="Mein Speicher")
        await self.hass.async_block_till_done()
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        await self.hass.async_block_till_done()
        self.assertEqual(self.identities(), self.ids)
        self.assertEqual(registry.async_get(eid).name, "Mein Speicher")
        self.assertEqual(registry.async_get(eid).original_name, "Wirkungsgrad")

    async def test_listed_under_integrations(self):
        descriptions = await loader.async_get_integration_descriptions(self.hass)
        custom = descriptions["custom"]
        self.assertNotIn(DOMAIN, custom["helper"])
        info = custom["integration"][DOMAIN]
        self.assertEqual(info["integration_type"], "service")
        self.assertEqual(info["name"], "Marstek ROI History")
        self.assertTrue(info["config_flow"])
        self.assertIn(DOMAIN, await loader.async_get_config_flows(self.hass))
        self.assertNotIn(
            DOMAIN, await loader.async_get_config_flows(self.hass, "helper")
        )
        await self.add()
        self.assertEqual(len(self.hass.config_entries.async_entries(DOMAIN)), 1)

    async def configure(self, **changes):
        options = self.hass.config_entries.options
        form = await options.async_init(self.entry.entry_id)
        result = await options.async_configure(
            form["flow_id"], {**self.values, **changes}
        )
        await self.hass.async_block_till_done()
        if result["type"] == "form":
            options.async_abort(form["flow_id"])
        return result

    async def test_discharge_spike_is_ignored(self):
        await self.add()
        self.meter(DISCHARGE, 8700)
        self.assertFalse((await self.settle())["inputs_ok"])
        self.meter(DISCHARGE, 88)
        data = await self.settle()
        self.assertTrue(data["inputs_ok"])
        self.assertAlmostEqual(data["avoided_eur"], 86 * 0.30)

    async def test_discharge_spike_after_reload_is_ignored(self):
        await self.add()
        await self.hass.config_entries.async_unload(self.entry.entry_id)
        self.meter(DISCHARGE, 8700)
        await self.hass.config_entries.async_setup(self.entry.entry_id)
        self.assertFalse((await self.settle())["inputs_ok"])
        self.meter(DISCHARGE, 88)
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 86 * 0.30)

    async def test_large_increase_after_long_gap_is_accepted(self):
        await self.add()
        self.meter(DISCHARGE, "unavailable")
        await self.settle()
        later = dt_util.utcnow() + timedelta(days=10)
        with patch.object(dt_util, "utcnow", return_value=later):
            self.meter(DISCHARGE, 137)
            data = await self.settle()
        self.assertTrue(data["inputs_ok"])
        self.assertAlmostEqual(data["avoided_eur"], 135 * 0.30)

    async def test_stored_data_from_2_1_is_kept(self):
        await self.add()
        await self.hass.config_entries.async_unload(self.entry.entry_id)
        store = Store(self.hass, 1, f"{DOMAIN}.{self.entry.entry_id}")
        await store.async_save(
            {
                "baseline": 2.0,
                "reading": 87.0,
                "avoided": 20.0,
                "rate": 0.3,
                "estimated": False,
                "price_gap": False,
            }
        )
        self.meter(DISCHARGE, 187)
        await self.hass.config_entries.async_setup(self.entry.entry_id)
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 50)

    async def test_changed_discharge_meter_requires_confirmation(self):
        await self.add()
        self.meter("sensor.new_meter", 20)
        changes = {
            "discharged_kwh_entity": "sensor.new_meter",
            "grid_price_eur_per_kwh": 0.4,
        }
        result = await self.configure(**changes)
        self.assertEqual(result.get("errors"), {"base": "confirm_revaluation"})
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 25.5)
        result = await self.configure(**changes, confirm_revaluation=True)
        self.assertEqual(result["type"], "create_entry")
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 18 * 0.4)
        # Later edits must not restart the valuation again.
        await self.configure(**{**changes, "grid_price_eur_per_kwh": 0.5})
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 18 * 0.4)

    async def test_renamed_discharge_meter_keeps_valuation(self):
        registry = er.async_get(self.hass)
        self.hass.states.async_remove(DISCHARGE)
        meter = registry.async_get_or_create(
            "sensor", "test", "meter", suggested_object_id="test_discharge"
        )
        self.assertEqual(meter.entity_id, DISCHARGE)
        self.meter(DISCHARGE, 87)
        await self.add()
        await self.configure(grid_price_eur_per_kwh=0.4)
        registry.async_update_entity(DISCHARGE, new_entity_id="sensor.renamed")
        self.hass.states.async_remove(DISCHARGE)
        self.meter("sensor.renamed", 87)
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        result = await self.configure(
            discharged_kwh_entity="sensor.renamed", grid_price_eur_per_kwh=0.4
        )
        self.assertEqual(result["type"], "create_entry")
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 25.5)

    async def test_confirmed_reset_with_same_baseline(self):
        await self.add()
        await self.configure(grid_price_eur_per_kwh=0.4)
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 25.5)
        await self.configure(grid_price_eur_per_kwh=0.4, confirm_revaluation=True)
        self.assertAlmostEqual((await self.settle())["avoided_eur"], 85 * 0.4)

    async def restart_without_price(self):
        await self.dynamic()
        await self.settle()
        await self.hass.config_entries.async_unload(self.entry.entry_id)
        self.price("unavailable")
        self.meter(DISCHARGE, 88)
        await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.settle()

    async def test_late_unchanged_price_after_restart_is_not_estimated(self):
        await self.restart_without_price()
        self.price(0.30)
        data = await self.settle()
        self.assertFalse(data["estimated"])
        self.assertAlmostEqual(data["avoided_eur"], 86 * 0.30)

    async def test_late_changed_price_after_two_restarts_is_estimated(self):
        await self.restart_without_price()
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        self.price(0.40)
        self.assertTrue((await self.settle())["estimated"])

    async def test_long_price_outage_after_restart_is_estimated(self):
        await self.restart_without_price()
        later = dt_util.utcnow() + timedelta(minutes=11)
        with patch.object(dt_util, "utcnow", return_value=later):
            await self.settle()
            self.price(0.30)
            self.assertTrue((await self.settle())["estimated"])
