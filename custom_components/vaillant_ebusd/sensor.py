"""Sensors."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .catalog import ENERGY_SUM, Device, field_number
from .energy import KINDS
from .entity import HubEntity, PointEntity
from .hub import EbusdHub, VaillantConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VaillantConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors; the energy ones once the gas meter calibrated them."""
    hub = entry.runtime_data
    hub.async_add_platform(
        "sensor",
        lambda points: async_add_entities(PointSensor(hub, p) for p in points),
    )
    added = False

    @callback
    def add_energy() -> None:
        nonlocal added
        if added or hub.energy.factor is None:
            return
        added = True
        async_add_entities(
            [
                *(
                    EnergySensor(hub, quantity, kind)
                    for quantity in ("gas", "heat")
                    for kind in KINDS
                ),
                *(HeatOutputSensor(hub, kind) for kind in KINDS),
            ]
        )

    entry.async_on_unload(hub.async_add_listener(add_energy))
    add_energy()


class PointSensor(PointEntity, SensorEntity):
    """A value of the catalog."""

    def __init__(self, hub: EbusdHub, point: Any) -> None:
        """Initialize."""
        super().__init__(hub, point)
        self._attr_native_unit_of_measurement = point.unit
        self._attr_suggested_display_precision = point.precision
        if point.device_class:
            self._attr_device_class = SensorDeviceClass(point.device_class)
        if point.state_class:
            self._attr_state_class = SensorStateClass(point.state_class)
        if point.options:
            self._attr_options = list(point.options)

    @property
    def native_value(self) -> Any:
        """Return the value."""
        if self.point.key == "modulation":
            # The boiler keeps the last request while the burner is off.
            flame = self.hub.points["flame"]
            if self.hub.value(flame) is False and self.value is not None:
                return 0
        return self.value

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Add the code the boiler's display shows."""
        if self.point.key != "status":
            return None
        code = field_number(self.hub.values.get(self.point.message))
        return {"code": None if code is None else f"S.{int(code):02d}"}


class EnergySensor(HubEntity, SensorEntity):
    """Gas used or heat delivered, from the calibrated counters."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 1

    def __init__(self, hub: EbusdHub, quantity: str, kind: str) -> None:
        """Initialize."""
        super().__init__(hub, f"{quantity}_energy_{kind}", Device.BOILER)
        self._quantity = quantity
        self._kind = kind

    @property
    def available(self) -> bool:
        """Available as long as the boiler reports its counter."""
        return super().available and self.hub.fresh(ENERGY_SUM[self._kind])

    @property
    def native_value(self) -> float | None:
        """Return the total."""
        value = self.hub.energy_kwh(self._quantity, self._kind)
        return None if value is None else round(value, 3)


class HeatOutputSensor(HubEntity, SensorEntity):
    """Mean heat output of the last minutes."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_suggested_display_precision = 1

    def __init__(self, hub: EbusdHub, kind: str) -> None:
        """Initialize."""
        super().__init__(hub, f"heat_output_{kind}", Device.BOILER)
        self._kind = kind

    @property
    def available(self) -> bool:
        """Available as long as the boiler reports its counter."""
        return super().available and self.hub.fresh(ENERGY_SUM[self._kind])

    @property
    def native_value(self) -> float | None:
        """Return the output."""
        value = self.hub.power[self._kind].kilowatts
        return None if value is None else round(value, 2)
