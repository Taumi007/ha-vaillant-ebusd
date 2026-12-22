"""Holiday periods."""

from __future__ import annotations

from datetime import date

from homeassistant.components.date import DateEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import PointEntity
from .hub import VaillantConfigEntry
from .protocol import format_date, parse_date

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VaillantConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the dates."""
    hub = entry.runtime_data
    hub.async_add_platform(
        "date",
        lambda points: async_add_entities(PointDate(hub, p) for p in points),
    )


class PointDate(PointEntity, DateEntity):
    """First or last day of the holidays."""

    _attr_entity_category = EntityCategory.CONFIG

    @property
    def native_value(self) -> date | None:
        """Return the date."""
        return parse_date(self.value)

    async def async_set_value(self, value: date) -> None:
        """Write the date."""
        text = format_date(value)
        await self.hub.async_write_point(self.point, text, text)
