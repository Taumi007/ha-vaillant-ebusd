"""Operating modes."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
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
    """Add the selects."""
    hub = entry.runtime_data
    hub.async_add_platform(
        "select",
        lambda points: async_add_entities(PointSelect(hub, p) for p in points),
    )


class PointSelect(PointEntity, SelectEntity):
    """An operating mode."""

    def __init__(self, hub: EbusdHub, point: Any) -> None:
        """Initialize."""
        super().__init__(hub, point)
        self._attr_options = list(point.options)

    @property
    def current_option(self) -> str | None:
        """Return the mode; None for one that cannot be chosen here."""
        return self.value if self.value in self.options else None

    async def async_select_option(self, option: str) -> None:
        """Write the mode."""
        await self.hub.async_write_point(self.point, option, option)
