"""Diagnostics."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .hub import VaillantConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: VaillantConfigEntry
) -> dict[str, Any]:
    """Return every message received, raw."""
    hub = entry.runtime_data
    return {
        "data": dict(entry.data),
        "options": dict(entry.options),
        "running": hub.running,
        "signal": hub.signal,
        "circuits": hub.circuits,
        "energy": hub.energy.as_dict(),
        "messages": {
            "/".join(message): {
                "fields": fields,
                "updated": hub.updated[message].isoformat(),
            }
            for message, fields in sorted(hub.values.items())
        },
        "outdated": hub.outdated(),
        "never_received": hub.missing(),
    }
