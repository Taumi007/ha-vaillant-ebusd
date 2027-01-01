"""Tests of the integration with a fake ebusd."""

import json
import os
from pathlib import Path
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_mqtt_message

from custom_components.vaillant_ebusd.const import DOMAIN
from custom_components.vaillant_ebusd.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import FakeEbusd, tick


def eid(hass: HomeAssistant, platform: str, key: str) -> str | None:
    """Return an entity ID by key."""
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"ebusd_{key}")


def state(hass: HomeAssistant, platform: str, key: str) -> str:
    """Return a state by key."""
    return hass.states.get(eid(hass, platform, key)).state


async def test_entities(
    hass: HomeAssistant, loaded: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    # Deprecated calls are reported while the entities are set up.
    setup_log = "".join(r.getMessage() for r in caplog.get_records("setup"))
    assert "Detected that custom integration" not in setup_log + caplog.text
    assert state(hass, "sensor", "status") == "heating"
    assert state(hass, "sensor", "flow_temperature") == "44.0"
    assert state(hass, "sensor", "outdoor_temperature") == "1.812"
    assert state(hass, "sensor", "burner_hours_heating") == "3354.65"
    assert state(hass, "sensor", "water_pressure") == "1.576"
    assert state(hass, "sensor", "modulation") == "23.3"
    assert state(hass, "binary_sensor", "flame") == "on"
    assert state(hass, "binary_sensor", "boiler_error") == "off"
    assert state(hass, "binary_sensor", "bus_connection") == "on"
    assert state(hass, "number", "circuit_1_heat_curve") == "0.45"
    assert state(hass, "select", "hot_water_mode") == "auto"
    assert state(hass, "switch", "hot_water_boost") == "off"
    assert state(hass, "date", "circuit_1_holiday_start") == "2015-01-01"
    # No room sensor, no second circuit, no raw energy counters.
    assert eid(hass, "sensor", "circuit_1_room_temperature") is None
    assert eid(hass, "climate", "circuit_2_thermostat") is None
    assert eid(hass, "sensor", "gas_energy_heating") is None
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), loaded.entry_id)
    assert {d.name for d in devices} == {
        "Gas boiler",
        "Heating controller",
        "Heating circuit 1",
        "Hot water",
        "Ventilation",
    }
    assert sum(d.via_device_id is not None for d in devices) == 3


async def test_thermostat(
    hass: HomeAssistant, loaded: MockConfigEntry, ebusd: FakeEbusd
) -> None:
    thermostat = eid(hass, "climate", "circuit_1_thermostat")
    now = hass.states.get(thermostat)
    assert now.state == "heat"
    assert now.attributes["preset_mode"] == "scheduled"
    assert now.attributes["hvac_action"] == "heating"
    assert now.attributes["temperature"] == 23
    assert now.attributes["heat_curve"] == 0.45
    assert now.attributes["flow_target"] == 34
    assert now.attributes["comfort_setpoint"] == 23
    assert now.attributes["outdoor_temperature"] == pytest.approx(1.8, abs=0.05)

    async def call(service: str, **data: object) -> None:
        await hass.services.async_call(
            "climate", service, {"entity_id": thermostat, **data}, blocking=True
        )

    await call("set_preset_mode", preset_mode="setback")
    await call("set_temperature", temperature=19.5)
    await call("set_preset_mode", preset_mode="frost_protection")
    assert hass.states.get(thermostat).state == "off"
    await call("turn_on")
    assert ebusd.writes == [
        ("700/Z1OpMode", "night"),
        ("700/Z1NightTemp", "19.5"),
        ("700/Z1OpMode", "off"),
        ("700/Z1OpMode", "auto"),
    ]


async def test_writing(
    hass: HomeAssistant, loaded: MockConfigEntry, ebusd: FakeEbusd
) -> None:
    async def call(domain: str, service: str, key: str, **data: object) -> None:
        await hass.services.async_call(
            domain,
            service,
            {"entity_id": eid(hass, domain, key), **data},
            blocking=True,
        )

    await call("number", "set_value", "circuit_1_heat_curve", value=0.5)
    await call("select", "select_option", "hot_water_mode", option="day")
    await call("switch", "turn_on", "hot_water_boost")
    await call("date", "set_value", "circuit_1_holiday_end", date="2027-01-06")
    assert ebusd.writes == [
        ("700/Hc1HeatCurve", "0.5"),
        ("700/HwcOpMode", "day"),
        ("700/HwcSFMode", "load"),
        ("700/Z1HolidayEndPeriod", "06.01.2027"),
    ]
    assert state(hass, "number", "circuit_1_heat_curve") == "0.5"
    assert state(hass, "switch", "hot_water_boost") == "on"

    ebusd.accept_writes = False
    with (
        patch("custom_components.vaillant_ebusd.hub.WRITE_TIMEOUT", 0.01),
        pytest.raises(HomeAssistantError, match="did not confirm"),
    ):
        await call("number", "set_value", "circuit_1_heat_curve", value=0.6)
    assert state(hass, "number", "circuit_1_heat_curve") == "0.5"


async def test_availability(
    hass: HomeAssistant, loaded: MockConfigEntry, ebusd: FakeEbusd
) -> None:
    ebusd.running("false")
    await hass.async_block_till_done()
    assert state(hass, "sensor", "status") == "unavailable"
    assert state(hass, "binary_sensor", "bus_connection") == "off"
    ebusd.running()
    async_fire_mqtt_message(hass, "ebusd/global/signal", "false")
    await hass.async_block_till_done()
    assert state(hass, "sensor", "status") == "unavailable"


async def test_error(
    hass: HomeAssistant, loaded: MockConfigEntry, ebusd: FakeEbusd
) -> None:
    ebusd.values["bai/Flame"][0] = "off"
    ebusd.send("bai/Flame")
    ebusd.values["bai/Currenterror"][0] = 28
    ebusd.send("bai/Currenterror")
    await hass.async_block_till_done()
    error = hass.states.get(eid(hass, "binary_sensor", "boiler_error"))
    assert error.state == "on"
    assert error.attributes["codes"] == ["F.28"]
    assert state(hass, "sensor", "modulation") == "0"


async def test_polling(
    hass: HomeAssistant, ebusd: FakeEbusd, entry: MockConfigEntry, freezer: object
) -> None:
    """One request per second; what never answers is asked rarely."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await tick(hass, freezer, 3)
    assert ebusd.requests == []
    ebusd.running()
    await tick(hass, freezer, 20)
    assert 15 <= len(ebusd.requests) <= 21
    assert len(set(ebusd.requests)) == len(ebusd.requests)


async def test_restart_keeps_entities(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    before = len(hass.states.async_all())
    assert await hass.config_entries.async_reload(loaded.entry_id)
    await hass.async_block_till_done()
    assert len(hass.states.async_all()) == before
    assert await hass.config_entries.async_unload(loaded.entry_id)
    assert loaded.state is ConfigEntryState.NOT_LOADED
    assert "vaillant-ebusd" not in hass.data["frontend_panels"]


async def test_panel_commands(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    ebusd: FakeEbusd,
    hass_ws_client: object,
) -> None:
    client = await hass_ws_client(hass)

    async def ws(command: str, **data: object) -> dict:
        await client.send_json_auto_id({"type": f"{DOMAIN}/{command}", **data})
        return await client.receive_json()

    system = (await ws("get"))["result"]["systems"][0]
    assert system["programs"]["circuit_1"]["Monday"] == [["06:00", "22:00"]]
    assert system["programs"]["circulation"]["Monday"] is None
    assert system["entities"]["flame"] == eid(hass, "binary_sensor", "flame")

    target = {"entry_id": loaded.entry_id}
    answer = await ws(
        "set_program",
        **target,
        program="circuit_1",
        days=["Saturday", "Sunday"],
        windows=[["08:00", "24:00"]],
    )
    assert answer["success"]
    assert ebusd.writes == [
        ("700/Z1Timer_Saturday", "08:00;24:00;-:-;-:-;-:-;-:-"),
        ("700/Z1Timer_Sunday", "08:00;24:00;-:-;-:-;-:-;-:-"),
    ]
    answer = await ws(
        "set_program",
        **target,
        program="circuit_1",
        days=["Monday"],
        windows=[["08:05", "09:00"]],
    )
    assert answer["error"]["code"] == "invalid_time"

    gas = {"kwh_per_m3": 11.2, "efficiency": 0.95}
    assert (await ws("add_reading", **target, meter=1000, **gas))["success"]
    answer = await ws("add_reading", **target, meter=1000.2, **gas)
    assert answer["error"]["code"] == "too_little_gas"
    ebusd.values["bai/PrEnergySumHc1"][0] += 1_000_000
    ebusd.send("bai/PrEnergySumHc1")
    answer = await ws("add_reading", **target, meter=1010, **gas)
    assert answer["result"]["calibrated"] is True
    ebusd.values["bai/PrEnergySumHc1"][0] += 500_000
    ebusd.send("bai/PrEnergySumHc1")
    await hass.async_block_till_done()
    assert state(hass, "sensor", "gas_energy_heating") == "56.0"
    assert state(hass, "sensor", "heat_energy_heating") == "53.2"
    assert (await ws("restart_calibration", **target))["result"]["start"] is None
    assert state(hass, "sensor", "gas_energy_heating") == "56.0"

    # Real data for the screenshots of tests/ui.
    if os.environ.get("UI_DUMP"):
        dump = {
            "get": (await ws("get"))["result"],
            "states": {s.entity_id: s.as_dict() for s in hass.states.async_all()},
        }
        path = Path(__file__).parent / "ui" / "data.json"
        path.write_text(json.dumps(dump, default=str))


async def test_diagnostics(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    result = await async_get_config_entry_diagnostics(hass, loaded)
    assert result["messages"]["bai/Flame"]["fields"] == {"value": "on"}
    assert "700/CcTimer_Monday" in result["never_received"]
    json.dumps(result)


async def test_config_flow(hass: HomeAssistant, mqtt_mock: object) -> None:
    flow = hass.config_entries.flow
    data = {"topic_prefix": "ebusd", "boiler_model": "ecoTEC exclusiv"}
    result = await flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.FORM
    with patch("custom_components.vaillant_ebusd.config_flow.PROBE_TIMEOUT", 0.01):
        result = await flow.async_configure(result["flow_id"], data)
    assert result["errors"] == {"base": "ebusd_not_found"}

    with patch(
        "custom_components.vaillant_ebusd.config_flow._async_find_ebusd",
        return_value=True,
    ):
        result = await flow.async_configure(result["flow_id"], data)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Vaillant ecoTEC exclusiv"

    options = hass.config_entries.options
    result = await options.async_init(result["result"].entry_id)
    result = await options.async_configure(
        result["flow_id"], {"fast_interval": 90, "ventilation": False}
    )
    assert result["data"] == {"fast_interval": 90, "ventilation": False}
    await hass.async_block_till_done()


async def test_silent_device(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    ebusd: FakeEbusd,
    freezer: object,
) -> None:
    """Old values are not shown as current and come back soon."""
    boiler = {k: ebusd.values.pop(k) for k in list(ebusd.values) if k[:3] == "bai"}
    await tick(hass, freezer, 200)
    assert state(hass, "binary_sensor", "flame") == "on"
    await tick(hass, freezer, 150)
    assert state(hass, "binary_sensor", "flame") == "unavailable"
    assert state(hass, "binary_sensor", "boiler_error") == "unavailable"
    assert state(hass, "binary_sensor", "bus_connection") == "on"
    assert state(hass, "sensor", "circuit_1_flow_temperature") == "33.5"
    result = await async_get_config_entry_diagnostics(hass, loaded)
    assert "bai/Flame" in result["outdated"]
    assert "700/Hc1FlowTemp" not in result["outdated"]

    # The same values as before, so nothing but their age has changed.
    ebusd.values.update(boiler)
    await tick(hass, freezer, 90)
    assert state(hass, "binary_sensor", "flame") == "on"
    assert state(hass, "binary_sensor", "boiler_error") == "off"


async def test_device_away_at_start(
    hass: HomeAssistant, ebusd: FakeEbusd, entry: MockConfigEntry, freezer: object
) -> None:
    """What was never answered is asked again when the device appears."""
    boiler = {k: ebusd.values.pop(k) for k in list(ebusd.values) if k[:3] == "bai"}
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    ebusd.running()
    await tick(hass, freezer, 420)
    ebusd.requests.clear()
    await tick(hass, freezer, 120)
    assert "bai/Flame" not in ebusd.requests
    ebusd.values.update(boiler)
    ebusd.send("bai/Status01")  # sent by the devices themselves
    await tick(hass, freezer, 60)
    assert state(hass, "binary_sensor", "flame") == "on"


async def test_unchanged_values_stay(
    hass: HomeAssistant, loaded: MockConfigEntry, freezer: object
) -> None:
    await tick(hass, freezer, 900)
    result = await async_get_config_entry_diagnostics(hass, loaded)
    assert result["outdated"] == []


async def test_temperature_with_mode(
    hass: HomeAssistant, loaded: MockConfigEntry, ebusd: FakeEbusd
) -> None:
    await hass.services.async_call(
        "climate",
        "set_temperature",
        {
            "entity_id": eid(hass, "climate", "circuit_1_thermostat"),
            "temperature": 22,
            "hvac_mode": "off",
        },
        blocking=True,
    )
    assert ebusd.writes == [("700/Z1OpMode", "off"), ("700/Z1DayTemp", "22")]


async def test_panel_with_two_systems(
    hass: HomeAssistant, loaded: MockConfigEntry, ebusd: FakeEbusd
) -> None:
    other = MockConfigEntry(
        domain=DOMAIN,
        unique_id="other",
        data={"topic_prefix": "other", "boiler_model": "ecoTEC"},
    )
    other.add_to_hass(hass)
    assert await hass.config_entries.async_setup(other.entry_id)
    assert await hass.config_entries.async_unload(other.entry_id)
    assert "vaillant-ebusd" in hass.data["frontend_panels"]
    assert await hass.config_entries.async_unload(loaded.entry_id)
    assert "vaillant-ebusd" not in hass.data["frontend_panels"]


async def test_panel_files(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_client: object
) -> None:
    """The panel and its modules are served below a path with the version."""
    panel = hass.data["frontend_panels"]["vaillant-ebusd"]
    url = panel.config["_panel_custom"]["module_url"]
    manifest = Path(__file__).parents[1] / "custom_components" / DOMAIN
    version = json.loads((manifest / "manifest.json").read_text())["version"]
    assert f"/{version}/" in url
    client = await hass_client()
    for name in ("vaillant-ebusd-panel.js", "views.js"):
        answer = await client.get(f"{url.rsplit('/', 1)[0]}/{name}")
        assert answer.status == 200


async def test_ventilation_off_and_on(
    hass: HomeAssistant, loaded: MockConfigEntry, ebusd: FakeEbusd
) -> None:
    def devices() -> set[str]:
        registry = dr.async_get(hass)
        entries = dr.async_entries_for_config_entry(registry, loaded.entry_id)
        return {device.name for device in entries}

    assert "Ventilation" in devices()
    for enabled in (False, True):
        hass.config_entries.async_update_entry(loaded, options={"ventilation": enabled})
        assert await hass.config_entries.async_reload(loaded.entry_id)
        await hass.async_block_till_done()
        assert ("Ventilation" in devices()) is enabled
        found = eid(hass, "select", "ventilation_mode") is not None
        assert found is enabled
    assert "Hot water" in devices()
