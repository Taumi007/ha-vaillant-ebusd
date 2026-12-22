"""Switches."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import PointEntity
from .hub import VaillantConfigEntry

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VaillantConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the switches."""
    hub = entry.runtime_data
    hub.async_add_platform(
        "switch",
        lambda points: async_add_entities(PointSwitch(hub, p) for p in points),
    )


class PointSwitch(PointEntity, SwitchEntity):
    """A special mode that is either on or off."""

    @property
    def is_on(self) -> bool:
        """Return whether the mode is active."""
        return self.value == self.point.on_value

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Start the mode."""
        value = self.point.on_value
        await self.hub.async_write_point(self.point, value, value)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """End the mode."""
        value = self.point.off_value
        await self.hub.async_write_point(self.point, value, value)
