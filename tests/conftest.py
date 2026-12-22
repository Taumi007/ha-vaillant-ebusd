"""Fixtures: a fake ebusd that answers like the real one."""

from __future__ import annotations

from collections.abc import Generator
from datetime import timedelta
import json
from unittest.mock import patch

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_mqtt_message,
    async_fire_time_changed,
)

from custom_components.vaillant_ebusd.const import (
    CONF_BOILER_MODEL,
    CONF_PREFIX,
    DOMAIN,
)

WEEKDAY = ["06:00", "22:00", "-:-", "-:-", "-:-", "-:-"]

# Field values as read from a VRC 700 with an ecoTEC exclusiv.
VALUES: dict[str, list] = {
    "bai/Status01": [44.0, 38.0, 1.812, None, 47.0, "on"],
    "bai/SetMode": ["auto", 45.0, None],
    "bai/Statenumber": [4],
    "bai/Flame": ["on"],
    "bai/ModulationDesired": [23.3],
    "bai/FanSpeed": [2400],
    "bai/WaterPressure": [1.576, "ok"],
    "bai/Currenterror": [None, None, None, None, None],
    "bai/Storageloadpump": [0],
    "bai/PrEnergyCountHc1": [12076724],
    "bai/PrEnergyCountHwc1": [616811],
    "bai/PrEnergySumHc1": [1539653462],
    "bai/PrEnergySumHwc1": [223038043],
    "bai/HcStarts": [3500],
    "bai/HwcStarts": [1400],
    "bai/PumpHours": [3957],
    "bai/HoursTillService": [3010],
    "bai/PartloadHcKW": [12],
    "bai/PartloadHwcKW": [16],
    "700/OutsideTempAvg": [0.9],
    "700/MaintenanceDue": ["no"],
    "700/Hc1CircuitType": ["mixer"],
    "700/Hc2CircuitType": ["inactive"],
    "700/Hc1FlowTemp": [33.5],
    "700/Hc1ActualFlowTempDesired": [34.0],
    "700/Hc1PumpStatus": [1],
    "700/Hc1HeatCurve": [0.45],
    "700/Hc1SummerTempLimit": [17],
    "700/Hc1MaxFlowTempDesired": [43],
    "700/Hc1MinFlowTempDesired": [15],
    "700/Z1OpMode": ["auto"],
    "700/Z1SFMode": ["auto"],
    "700/Z1DayTemp": [23],
    "700/Z1NightTemp": [20],
    "700/Z1HolidayTemp": [15],
    "700/Z1HolidayStartPeriod": ["01.01.2015"],
    "700/Z1HolidayEndPeriod": ["01.01.2015"],
    "700/Z1RoomTemp": [],
    "700/HwcOpMode": ["auto"],
    "700/HwcTempDesired": [55],
    "700/HwcSFMode": ["auto"],
    "700/OpModeVentilation": ["auto"],
    "700/MaxRoomHumidity": [40],
    **{
        f"700/{timer}Timer_{day}": WEEKDAY
        for timer in ("Z1", "Hwc")
        for day in (
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday",
        )
    },
}
NAMES = {
    "bai/Status01": ["temp", "temp_1", "temp_2", "temp_3", "temp_4", "pumpstate"],
    "bai/SetMode": ["hcmode", "flowtempdesired", "hwctempdesired"],
    "bai/WaterPressure": ["press", "sensor"],
}


class FakeEbusd:
    """Answers requests and accepts writes."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize."""
        self.hass = hass
        self.values = {key: list(value) for key, value in VALUES.items()}
        self.requests: list[str] = []
        self.writes: list[tuple[str, str]] = []
        self.accept_writes = True

    def send(self, key: str) -> None:
        """Publish a message."""
        values = self.values[key]
        names = NAMES.get(key) or ["value", *(f"value_{i}" for i in range(1, 9))]
        payload = {
            name: {"value": value} for name, value in zip(names, values, strict=False)
        }
        async_fire_mqtt_message(
            self.hass, f"ebusd/{key}", json.dumps(payload) if payload else ""
        )

    def running(self, state: str = "true") -> None:
        """Publish the state of ebusd."""
        async_fire_mqtt_message(self.hass, "ebusd/global/running", state)

    async def publish(
        self, hass: HomeAssistant, topic: str, payload: str, *args: object
    ) -> None:
        """Take what the integration publishes."""
        key, action = topic.removeprefix("ebusd/").rsplit("/", 1)
        if action == "get":
            self.requests.append(key)
        else:
            self.writes.append((key, payload))
            if not self.accept_writes:
                return
            old = self.values[key]
            self.values[key] = [
                float(part) if old and not isinstance(old[0], str) else part
                for part in payload.split(";")
            ]
        if key in self.values:
            self.send(key)


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations: None) -> None:
    """Load the integration from this repository."""


@pytest.fixture
def expected_lingering_timers() -> bool:
    """Home Assistant's MQTT client leaves its housekeeping timer behind."""
    return True


@pytest.fixture
def ebusd(hass: HomeAssistant, mqtt_mock: object) -> Generator[FakeEbusd]:
    """A running ebusd."""
    fake = FakeEbusd(hass)
    with patch("custom_components.vaillant_ebusd.hub.mqtt.async_publish", fake.publish):
        yield fake


@pytest.fixture
def entry() -> MockConfigEntry:
    """The configured heating system."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Vaillant ecoTEC exclusiv",
        unique_id="ebusd",
        data={CONF_PREFIX: "ebusd", CONF_BOILER_MODEL: "ecoTEC exclusiv"},
    )


@pytest.fixture
async def loaded(
    hass: HomeAssistant, ebusd: FakeEbusd, entry: MockConfigEntry
) -> MockConfigEntry:
    """The heating system after every value was received."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ebusd.running()
    for _ in range(2):  # circuits are found in the first round
        for key in ebusd.values:
            ebusd.send(key)
        await hass.async_block_till_done()
    return entry


async def tick(hass: HomeAssistant, freezer: object, seconds: int = 1) -> None:
    """Let time pass."""
    for _ in range(seconds):
        freezer.tick(timedelta(seconds=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
