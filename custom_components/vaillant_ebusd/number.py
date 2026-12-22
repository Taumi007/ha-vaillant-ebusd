"""Numeric settings."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import PointEntity
from .hub import EbusdHub, VaillantConfigEntry

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VaillantConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the numbers."""
    hub = entry.runtime_data
    hub.async_add_platform(
        "number",
        lambda points: async_add_entities(PointNumber(hub, p) for p in points),
    )


class PointNumber(PointEntity, NumberEntity):
    """A numeric setting."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, hub: EbusdHub, point: Any) -> None:
        """Initialize."""
        super().__init__(hub, point)
        self._attr_native_unit_of_measurement = point.unit
        self._attr_native_min_value = point.minimum
        self._attr_native_max_value = point.maximum
        self._attr_native_step = point.step
        if point.device_class:
            self._attr_device_class = NumberDeviceClass(point.device_class)

    @property
    def native_value(self) -> float | None:
        """Return the value."""
        return self.value

    async def async_set_native_value(self, value: float) -> None:
        """Write the setting."""
        value = round(value, 2)
        await self.hub.async_write_point(self.point, value, f"{value:g}")
