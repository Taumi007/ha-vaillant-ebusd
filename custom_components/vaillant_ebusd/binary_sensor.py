"""Binary sensors."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .catalog import ERROR_MESSAGE, Device, error_codes
from .entity import HubEntity, PointEntity
from .hub import EbusdHub, VaillantConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VaillantConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the binary sensors."""
    hub = entry.runtime_data
    async_add_entities([ConnectionSensor(hub), ErrorSensor(hub)])
    hub.async_add_platform(
        "binary_sensor",
        lambda points: async_add_entities(PointBinarySensor(hub, p) for p in points),
    )


class PointBinarySensor(PointEntity, BinarySensorEntity):
    """A value of the catalog."""

    def __init__(self, hub: EbusdHub, point: Any) -> None:
        """Initialize."""
        super().__init__(hub, point)
        self._attr_device_class = BinarySensorDeviceClass(point.device_class)

    @property
    def is_on(self) -> bool | None:
        """Return the value."""
        return self.value


class ConnectionSensor(HubEntity, BinarySensorEntity):
    """Whether ebusd runs and hears the bus."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_available = True

    def __init__(self, hub: EbusdHub) -> None:
        """Initialize."""
        super().__init__(hub, "bus_connection", Device.CONTROLLER)

    @property
    def available(self) -> bool:
        """Always available: it tells why the others are not."""
        return True

    @property
    def is_on(self) -> bool:
        """Return the state."""
        return self.hub.available


class ErrorSensor(HubEntity, BinarySensorEntity):
    """Whether the boiler reports an error."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, hub: EbusdHub) -> None:
        """Initialize."""
        super().__init__(hub, "boiler_error", Device.BOILER)

    @property
    def available(self) -> bool:
        """Unavailable once the boiler is silent; unknown before the first value."""
        hub = self.hub
        return super().available and (
            ERROR_MESSAGE not in hub.values or hub.fresh(ERROR_MESSAGE)
        )

    @property
    def _codes(self) -> list[str] | None:
        fields = self.hub.values.get(ERROR_MESSAGE)
        return None if fields is None else error_codes(fields)

    @property
    def is_on(self) -> bool | None:
        """Return whether there is an error."""
        return None if self._codes is None else bool(self._codes)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the codes as shown on the display."""
        return {"codes": self._codes or []}
