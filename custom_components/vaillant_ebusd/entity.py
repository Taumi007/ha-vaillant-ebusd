"""Base entities."""

from __future__ import annotations

from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .catalog import Device, Point
from .const import CONF_BOILER_MODEL, DEFAULT_BOILER_MODEL, DOMAIN
from .hub import EbusdHub

MANUFACTURER = "Vaillant"


def unique_id(hub: EbusdHub, key: str) -> str:
    """Return the unique ID of the entity with ``key``."""
    return f"{hub.prefix}_{key}"


def device_info(
    hub: EbusdHub, device: Device, circuit: int | None = None
) -> DeviceInfo:
    """Describe a device; the parts of the system hang below the controller."""
    suffix = f"{device}_{circuit}" if circuit else str(device)
    info = DeviceInfo(
        identifiers={(DOMAIN, f"{hub.prefix}_{suffix}")},
        translation_key=device,
        manufacturer=MANUFACTURER,
    )
    if circuit:
        info["translation_placeholders"] = {"number": str(circuit)}
    if device is Device.BOILER:
        info["model"] = hub.entry.data.get(CONF_BOILER_MODEL, DEFAULT_BOILER_MODEL)
    elif device is Device.CONTROLLER:
        info["model"] = "VRC 700"
    else:
        info["via_device"] = (DOMAIN, f"{hub.prefix}_{Device.CONTROLLER}")
    return info


class HubEntity(Entity):
    """An entity that follows the hub."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, hub: EbusdHub, key: str, device: Device, circuit: int | None = None
    ) -> None:
        """Initialize."""
        self.hub = hub
        self._attr_unique_id = unique_id(hub, key)
        self._attr_translation_key = key
        self._attr_device_info = device_info(hub, device, circuit)

    async def async_added_to_hass(self) -> None:
        """Follow the hub."""
        self.async_on_remove(self.hub.async_add_listener(self.async_write_ha_state))

    @property
    def available(self) -> bool:
        """Return whether ebusd is there."""
        return self.hub.available


class PointEntity(HubEntity):
    """An entity that shows one value of the catalog."""

    def __init__(self, hub: EbusdHub, point: Point) -> None:
        """Initialize."""
        super().__init__(hub, point.key, point.device, point.circuit_number)
        self.point = point
        self._attr_translation_key = point.name_key
        self._attr_entity_registry_enabled_default = point.enabled
        if point.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def value(self) -> Any:
        """Return the current value."""
        return self.hub.value(self.point)

    @property
    def available(self) -> bool:
        """Settings are only shown as available once they were read."""
        return super().available and self.point.message in self.hub.values
