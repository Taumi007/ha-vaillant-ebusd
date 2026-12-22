"""Which ebusd messages are worth an entity, and what they mean.

Pure Python without Home Assistant imports: everything else (entities, polling,
panel) is derived from this table.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

BOILER = "bai"
CONTROLLER = "700"

type MessageId = tuple[str, str]


class Tier(StrEnum):
    """How often a message is requested from ebusd."""

    PUSH = "push"  # arrives by itself every few seconds
    FAST = "fast"
    MEDIUM = "medium"
    SETTING = "setting"
    SLOW = "slow"


class Device(StrEnum):
    """Device an entity belongs to."""

    BOILER = "boiler"
    CONTROLLER = "controller"
    CIRCUIT = "circuit"
    HOT_WATER = "hot_water"
    VENTILATION = "ventilation"


@dataclass(frozen=True, kw_only=True)
class Point:
    """One value of one ebusd message that becomes an entity."""

    key: str
    platform: str
    message: MessageId
    field: str = "value"
    device: Device
    tier: Tier = Tier.MEDIUM
    translation_key: str = ""
    circuit_number: int | None = None
    convert: Callable[[Any], Any] | None = None
    unit: str | None = None
    device_class: str | None = None
    state_class: str | None = None
    precision: int | None = None
    diagnostic: bool = False
    enabled: bool = True
    options: tuple[str, ...] = ()
    minimum: float = 0
    maximum: float = 100
    step: float = 1
    on_value: str = "on"
    off_value: str = "off"

    @property
    def name_key(self) -> str:
        """Translation key of the entity."""
        return self.translation_key or self.key


OP_MODES = ("off", "auto", "day", "night")
SPECIAL_MODES = ("auto", "ventilation", "party", "onedayaway", "onedayathome")

# Status numbers ("S.xx" on the boiler display) grouped to what is happening.
STATUS_GROUPS: dict[str, tuple[int, ...]] = {
    "no_demand": (0, 30, 31, 36, 39),
    "heating_start": (1, 2, 3),
    "heating": (4,),
    "heating_overrun": (5, 6, 7),
    "heating_blocked": (8,),
    "hot_water_start": (10, 11, 12, 13, 20, 21, 22, 23),
    "hot_water": (14, 24),
    "hot_water_overrun": (15, 16, 17, 25, 26, 27),
    "hot_water_blocked": (28,),
    "waiting": (32, 33),
    "frost_protection": (34,),
    "comfort_protection": (40,),
    "water_pressure_high": (41,),
    "water_shortage": (53, 54),
    "other": (),
}
_STATUS = {number: name for name, nums in STATUS_GROUPS.items() for number in nums}


def number(value: Any) -> float | int | None:
    """Return a number, or None for anything else."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int | float):
        return value
    try:
        return float(value)
    except TypeError, ValueError:
        return None


def temperature(value: Any) -> float | None:
    """Return a temperature; drop what a missing sensor reports."""
    result = number(value)
    return None if result is None or not -50 <= result <= 130 else float(result)


def setpoint(value: Any) -> float | None:
    """Return a calculated target; 0 means that no heat is wanted."""
    return temperature(value) or None


def positive(value: Any) -> bool | None:
    """Return whether a status or percentage value means running."""
    result = number(value)
    if result is not None:
        return result > 0
    return None if value in (None, "") else value not in ("off", "no")


def status_text(value: Any) -> str | None:
    """Return the group of a boiler status number."""
    result = number(value)
    return None if result is None else _STATUS.get(int(result), "other")


def error_codes(fields: dict[str, Any]) -> list[str]:
    """Return the active error codes of the Currenterror message."""
    return [
        f"F.{int(code):02d}"
        for value in fields.values()
        if (code := number(value)) is not None
    ]


def _temp(key: str, message: MessageId, device: Device, **kwargs: Any) -> Point:
    return Point(
        **{
            "key": key,
            "platform": "sensor",
            "message": message,
            "device": device,
            "convert": temperature,
            "unit": "°C",
            "device_class": "temperature",
            "state_class": "measurement",
            "precision": 1,
            **kwargs,
        }
    )


def _counter(key: str, name: str, unit: str | None = None, **kwargs: Any) -> Point:
    return Point(
        **{
            "key": key,
            "platform": "sensor",
            "message": (BOILER, name),
            "device": Device.BOILER,
            "tier": Tier.SLOW,
            "convert": number,
            "unit": unit,
            "device_class": "duration" if unit else None,
            "state_class": "total_increasing",
            "diagnostic": True,
            **kwargs,
        }
    )


_SECONDS_PER_HOUR = 3600

# The two energy counters are seconds of burner operation and an integral of
# the burner output without a unit; see energy.py for the latter.
ENERGY_COUNT = {
    "heating": (BOILER, "PrEnergyCountHc1"),
    "hot_water": (BOILER, "PrEnergyCountHwc1"),
}
ENERGY_SUM = {
    "heating": (BOILER, "PrEnergySumHc1"),
    "hot_water": (BOILER, "PrEnergySumHwc1"),
}


def _burner_hours(value: Any) -> float | None:
    seconds = number(value)
    return None if seconds is None else round(seconds / _SECONDS_PER_HOUR, 2)


_STATUS01 = (BOILER, "Status01")

BOILER_POINTS = (
    Point(
        key="status",
        platform="sensor",
        message=(BOILER, "Statenumber"),
        device=Device.BOILER,
        tier=Tier.FAST,
        convert=status_text,
        device_class="enum",
        options=tuple(STATUS_GROUPS),
    ),
    _temp("flow_temperature", _STATUS01, Device.BOILER, field="temp", tier=Tier.PUSH),
    _temp(
        "return_temperature", _STATUS01, Device.BOILER, field="temp_1", tier=Tier.PUSH
    ),
    _temp(
        "flow_setpoint",
        (BOILER, "SetMode"),
        Device.BOILER,
        field="flowtempdesired",
        convert=setpoint,
        tier=Tier.PUSH,
    ),
    Point(
        key="flame",
        platform="binary_sensor",
        message=(BOILER, "Flame"),
        device=Device.BOILER,
        tier=Tier.FAST,
        convert=positive,
        device_class="running",
    ),
    Point(
        key="pump",
        platform="binary_sensor",
        message=_STATUS01,
        field="pumpstate",
        device=Device.BOILER,
        tier=Tier.PUSH,
        convert=positive,
        device_class="running",
    ),
    Point(
        key="modulation",
        platform="sensor",
        message=(BOILER, "ModulationDesired"),
        device=Device.BOILER,
        tier=Tier.FAST,
        convert=number,
        unit="%",
        state_class="measurement",
        precision=0,
    ),
    Point(
        key="fan_speed",
        platform="sensor",
        message=(BOILER, "FanSpeed"),
        device=Device.BOILER,
        tier=Tier.FAST,
        convert=number,
        unit="rpm",
        state_class="measurement",
        diagnostic=True,
    ),
    Point(
        key="water_pressure",
        platform="sensor",
        message=(BOILER, "WaterPressure"),
        device=Device.BOILER,
        convert=number,
        unit="bar",
        device_class="pressure",
        state_class="measurement",
        precision=1,
    ),
    Point(
        key="burner_block_time",
        platform="sensor",
        message=(BOILER, "RemainingBoilerblocktime"),
        device=Device.BOILER,
        tier=Tier.FAST,
        convert=number,
        unit="min",
        device_class="duration",
        state_class="measurement",
        diagnostic=True,
    ),
    Point(
        key="burner_hours_heating",
        platform="sensor",
        message=ENERGY_COUNT["heating"],
        device=Device.BOILER,
        convert=_burner_hours,
        unit="h",
        device_class="duration",
        state_class="total_increasing",
        precision=1,
    ),
    Point(
        key="burner_hours_hot_water",
        platform="sensor",
        message=ENERGY_COUNT["hot_water"],
        device=Device.BOILER,
        convert=_burner_hours,
        unit="h",
        device_class="duration",
        state_class="total_increasing",
        precision=1,
    ),
    _counter("burner_starts_heating", "HcStarts"),
    _counter("burner_starts_hot_water", "HwcStarts"),
    _counter("pump_hours", "PumpHours", "h"),
    _counter("hours_till_service", "HoursTillService", "h", state_class="measurement"),
    _counter("failed_ignitions_first", "CounterStartattempts1", enabled=False),
    _counter("failed_ignitions_second", "CounterStartattempts2", enabled=False),
    _counter("temperature_limiter_trips", "DeactivationsTemplimiter"),
    _counter("ignition_lockouts", "DeactivationsIFC"),
    Point(
        key="heating_load_limit",
        platform="sensor",
        message=(BOILER, "PartloadHcKW"),
        device=Device.BOILER,
        tier=Tier.SLOW,
        convert=number,
        unit="kW",
        device_class="power",
        diagnostic=True,
    ),
    Point(
        key="hot_water_load_limit",
        platform="sensor",
        message=(BOILER, "PartloadHwcKW"),
        device=Device.BOILER,
        tier=Tier.SLOW,
        convert=number,
        unit="kW",
        device_class="power",
        diagnostic=True,
    ),
)

CONTROLLER_POINTS = (
    _temp(
        "outdoor_temperature",
        _STATUS01,
        Device.CONTROLLER,
        field="temp_2",
        tier=Tier.PUSH,
    ),
    _temp(
        "outdoor_temperature_average", (CONTROLLER, "OutsideTempAvg"), Device.CONTROLLER
    ),
    Point(
        key="maintenance_due",
        platform="binary_sensor",
        message=(CONTROLLER, "MaintenanceDue"),
        device=Device.CONTROLLER,
        tier=Tier.SLOW,
        convert=positive,
        device_class="problem",
        diagnostic=True,
    ),
)

HOT_WATER_POINTS = (
    _temp(
        "tank_temperature", _STATUS01, Device.HOT_WATER, field="temp_4", tier=Tier.PUSH
    ),
    Point(
        key="tank_charging",
        platform="binary_sensor",
        message=(BOILER, "Storageloadpump"),
        device=Device.HOT_WATER,
        tier=Tier.FAST,
        convert=positive,
        device_class="running",
    ),
    Point(
        key="hot_water_mode",
        platform="select",
        message=(CONTROLLER, "HwcOpMode"),
        device=Device.HOT_WATER,
        tier=Tier.SETTING,
        options=OP_MODES,
    ),
    Point(
        key="hot_water_setpoint",
        platform="number",
        message=(CONTROLLER, "HwcTempDesired"),
        device=Device.HOT_WATER,
        tier=Tier.SETTING,
        convert=temperature,
        unit="°C",
        device_class="temperature",
        minimum=35,
        maximum=65,
    ),
    Point(
        key="hot_water_boost",
        platform="switch",
        message=(CONTROLLER, "HwcSFMode"),
        device=Device.HOT_WATER,
        tier=Tier.SETTING,
        on_value="load",
        off_value="auto",
    ),
)

VENTILATION_POINTS = (
    Point(
        key="ventilation_mode",
        platform="select",
        message=(CONTROLLER, "OpModeVentilation"),
        device=Device.VENTILATION,
        tier=Tier.SETTING,
        options=OP_MODES,
    ),
    Point(
        key="max_room_humidity",
        platform="number",
        message=(CONTROLLER, "MaxRoomHumidity"),
        device=Device.VENTILATION,
        tier=Tier.SETTING,
        convert=number,
        unit="%",
        device_class="humidity",
        minimum=40,
        maximum=70,
    ),
)


def _setting_temp(
    key: str, name: str, minimum: float, maximum: float, step: float
) -> Point:
    return Point(
        key=key,
        platform="number",
        message=(CONTROLLER, name),
        device=Device.CIRCUIT,
        tier=Tier.SETTING,
        convert=temperature,
        unit="°C",
        device_class="temperature",
        minimum=minimum,
        maximum=maximum,
        step=step,
    )


def circuit_points(n: int) -> tuple[Point, ...]:
    """Points of heating circuit ``n`` and the zone it heats."""
    circuit = Device.CIRCUIT
    points = (
        _temp(
            "flow_temperature", (CONTROLLER, f"Hc{n}FlowTemp"), circuit, tier=Tier.FAST
        ),
        _temp(
            "flow_setpoint",
            (CONTROLLER, f"Hc{n}ActualFlowTempDesired"),
            circuit,
            tier=Tier.FAST,
            convert=setpoint,
        ),
        _temp("room_temperature", (CONTROLLER, f"Z{n}RoomTemp"), circuit),
        _temp(
            "room_setpoint",
            (CONTROLLER, f"Z{n}ActualRoomTempDesired"),
            circuit,
            convert=setpoint,
        ),
        Point(
            key="pump",
            platform="binary_sensor",
            message=(CONTROLLER, f"Hc{n}PumpStatus"),
            device=circuit,
            tier=Tier.FAST,
            convert=positive,
            device_class="running",
        ),
        Point(
            key="mode",
            platform="select",
            message=(CONTROLLER, f"Z{n}OpMode"),
            device=circuit,
            tier=Tier.SETTING,
            options=OP_MODES,
        ),
        Point(
            key="special_mode",
            platform="select",
            message=(CONTROLLER, f"Z{n}SFMode"),
            device=circuit,
            tier=Tier.SETTING,
            options=SPECIAL_MODES,
        ),
        _setting_temp("day_temperature", f"Z{n}DayTemp", 5, 30, 0.5),
        _setting_temp("night_temperature", f"Z{n}NightTemp", 5, 30, 0.5),
        _setting_temp("holiday_temperature", f"Z{n}HolidayTemp", 5, 30, 0.5),
        _setting_temp("summer_limit", f"Hc{n}SummerTempLimit", 10, 30, 1),
        Point(
            key="heat_curve",
            platform="number",
            message=(CONTROLLER, f"Hc{n}HeatCurve"),
            device=circuit,
            tier=Tier.SETTING,
            convert=number,
            minimum=0.1,
            maximum=4,
            step=0.05,
        ),
        Point(
            key="holiday_start",
            platform="date",
            message=(CONTROLLER, f"Z{n}HolidayStartPeriod"),
            device=circuit,
            tier=Tier.SETTING,
        ),
        Point(
            key="holiday_end",
            platform="date",
            message=(CONTROLLER, f"Z{n}HolidayEndPeriod"),
            device=circuit,
            tier=Tier.SETTING,
        ),
        # Read only on purpose: too hot a flow damages floor heating.
        _temp(
            "flow_maximum",
            (CONTROLLER, f"Hc{n}MaxFlowTempDesired"),
            circuit,
            tier=Tier.SLOW,
            state_class=None,
            diagnostic=True,
        ),
        _temp(
            "flow_minimum",
            (CONTROLLER, f"Hc{n}MinFlowTempDesired"),
            circuit,
            tier=Tier.SLOW,
            state_class=None,
            diagnostic=True,
        ),
    )
    return tuple(
        replace(
            point,
            key=f"circuit_{n}_{point.key}",
            translation_key=f"circuit_{point.key}",
            circuit_number=n,
        )
        for point in points
    )


ERROR_MESSAGE: MessageId = (BOILER, "Currenterror")
CIRCUIT_TYPES: dict[int, MessageId] = {
    n: (CONTROLLER, f"Hc{n}CircuitType") for n in (1, 2, 3)
}
HEATING_TYPES = ("mixer", "fixed", "returnincr")

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
WINDOW_COUNT = 3

# Messages needed for more than a single entity, and how often.
EXTRA_MESSAGES: dict[MessageId, Tier] = {
    **dict.fromkeys(CIRCUIT_TYPES.values(), Tier.SLOW),
    ERROR_MESSAGE: Tier.FAST,
    **dict.fromkeys(ENERGY_SUM.values(), Tier.FAST),
}


def programs(circuits: list[int], ventilation: bool) -> dict[str, str]:
    """Return the weekly programs: key to ebusd message name prefix."""
    result = {f"circuit_{n}": f"Z{n}Timer" for n in circuits}
    result["hot_water"] = "HwcTimer"
    result["circulation"] = "CcTimer"
    if ventilation:
        result["ventilation"] = "VentilationTimer"
    return result


def base_points(ventilation: bool) -> tuple[Point, ...]:
    """Points that do not depend on the heating circuits in use."""
    points = BOILER_POINTS + CONTROLLER_POINTS + HOT_WATER_POINTS
    return points + VENTILATION_POINTS if ventilation else points


def field_number(fields: dict[str, Any] | None) -> float | int | None:
    """Return the number of a message with a single field."""
    return number(next(iter(fields.values()))) if fields else None
