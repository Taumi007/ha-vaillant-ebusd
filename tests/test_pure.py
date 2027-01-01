"""Tests without Home Assistant: payloads, status groups, energy."""

from datetime import date
import json
from pathlib import Path

import pytest

from custom_components.vaillant_ebusd import catalog, protocol
from custom_components.vaillant_ebusd.energy import EnergyMeter, PowerMeter, Reading

ROOT = Path(__file__).parent.parent / "custom_components" / "vaillant_ebusd"


def test_payloads() -> None:
    assert protocol.parse_payload("") == {}
    assert protocol.parse_payload("23.5;ok") is None
    assert protocol.parse_payload('{"a":{"value":1}}') == {"a": 1}
    broken = '{"temp":{"value":-60},"sensor":{"value":"cutoff"}}'
    assert protocol.parse_payload(broken) == {"temp": None, "sensor": None}
    assert protocol.field_value({"tempv": 5}, "value") == 5
    assert protocol.field_value({"press": 1.5, "sensor": "ok"}, "value") == 1.5
    assert protocol.field_value({"a": 1, "b": 2}, "value") is None


def test_dates() -> None:
    assert protocol.parse_date("24.12.2026") == date(2026, 12, 24)
    assert protocol.parse_date("-") is None
    assert protocol.format_date(date(2026, 1, 2)) == "02.01.2026"


def test_windows() -> None:
    windows = [["06:00", "08:30"], ["16:00", "24:00"]]
    text = protocol.format_windows(windows)
    assert text == "06:00;08:30;16:00;24:00;-:-;-:-"
    fields = dict(enumerate(text.split(";")))
    assert protocol.parse_windows(fields) == windows
    assert protocol.format_windows([]) == "-:-;-:-;-:-;-:-;-:-;-:-"


@pytest.mark.parametrize(
    ("windows", "error"),
    [
        ([["06:00", "07:00"]] * 4, "too_many_windows"),
        ([["06:05", "07:00"]], "invalid_time"),
        ([["07:00", "07:00"]], "windows_overlap"),
        ([["06:00", "09:00"], ["08:00", "10:00"]], "windows_overlap"),
    ],
)
def test_bad_windows(windows: list, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        protocol.format_windows(windows)


def test_status_and_errors() -> None:
    assert catalog.status_text(31) == "no_demand"
    assert catalog.status_text(4) == "heating"
    assert catalog.status_text(99) == "other"
    assert catalog.error_codes({"a": 28, "b": None}) == ["F.28"]
    assert catalog.temperature(-60) is None
    assert catalog.setpoint(0) is None
    assert catalog.setpoint(34) == 34
    assert catalog.positive("on") is True
    assert catalog.positive(0) is False


def reading(meter: float, heating: float, hot_water: float) -> Reading:
    return Reading("t", meter, {"heating": heating, "hot_water": hot_water})


def test_energy_calibration() -> None:
    meter = EnergyMeter()
    meter.add_reading(reading(100, 1000, 500), 10, 0.9)
    assert meter.gas_kwh("heating", 1000) is None
    with pytest.raises(ValueError, match="too_little_gas"):
        meter.add_reading(reading(100.5, 2000, 500), 10, 0.9)
    with pytest.raises(ValueError, match="no_burner_operation"):
        meter.add_reading(reading(110, 1000, 500), 10, 0.9)
    # 10 m³ of 10 kWh/m³ for 1000 counts
    meter.add_reading(reading(110, 1800, 700), 10, 0.9)
    assert meter.gas_kwh("heating", 1800) == 0
    assert meter.gas_kwh("heating", 2800) == pytest.approx(100)
    assert meter.heat_kwh("heating", 2800) == pytest.approx(90)
    # Neither a new factor nor a new efficiency makes the totals jump.
    meter.add_reading(reading(140, 2800, 700), 10, 0.8)
    assert meter.gas_kwh("heating", 2800) == pytest.approx(100)
    assert meter.heat_kwh("heating", 2800) == pytest.approx(90)
    meter.restart()
    restored = EnergyMeter.from_dict(json.loads(json.dumps(meter.as_dict())))
    assert restored == meter
    assert restored.gas_kwh("heating", 2800) == pytest.approx(100)


def test_implausible_reading() -> None:
    """A typing error does not get into the totals."""
    meter = EnergyMeter()
    hours = 3600
    first = reading(100, 1000, 500)
    first.seconds = 0
    meter.add_reading(first, 10, 0.9)
    second = reading(1100, 2000, 500)  # 1000 m³ instead of 10
    second.seconds = 10 * hours
    with pytest.raises(ValueError, match="implausible_reading"):
        meter.add_reading(second, 10, 0.9)
    assert meter.factor is None
    assert meter.burner_power is None
    second.meter = 110
    meter.add_reading(second, 10, 0.9)
    assert meter.burner_power == pytest.approx(10)
    # Readings stored before the burner time was kept.
    old = EnergyMeter.from_dict(
        {"start": {"time": "t", "meter": 1, "sums": {"heating": 1, "hot_water": 1}}}
    )
    assert old.start is not None
    assert old.start.seconds is None


def test_power() -> None:
    power = PowerMeter()
    power.update(0, None)
    power.update(0, 1.0)
    assert power.kilowatts is None
    power.update(10, 1.01)
    assert power.kilowatts is None
    power.update(60, 1.1)
    assert power.kilowatts == pytest.approx(6)


def test_translations_complete() -> None:
    """Every point has a name, every option a text, in both languages."""

    def keys(node: object, path: str = "") -> set[str]:
        if not isinstance(node, dict):
            return {path}
        return {k for name, sub in node.items() for k in keys(sub, f"{path}/{name}")}

    strings = json.loads((ROOT / "strings.json").read_text())
    german = json.loads((ROOT / "translations" / "de.json").read_text())
    assert strings == json.loads((ROOT / "translations" / "en.json").read_text())
    assert keys(strings) == keys(german)
    for point in catalog.base_points(True) + catalog.circuit_points(1):
        entity = strings["entity"][point.platform][point.name_key]
        assert entity["name"]
        if point.options:
            assert set(entity["state"]) == set(point.options)
