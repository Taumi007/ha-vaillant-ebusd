"""Vaillant heating systems on the eBUS, through ebusd and MQTT."""

from __future__ import annotations

from homeassistant.components import mqtt
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .catalog import Device
from .const import DOMAIN, PLATFORMS
from .entity import device_info
from .hub import EbusdHub, VaillantConfigEntry
from .panel import async_register_panel, async_unregister_panel
from .websocket import async_setup_websocket

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the panel's websocket commands."""
    async_setup_websocket(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: VaillantConfigEntry) -> bool:
    """Set up a heating system."""
    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise ConfigEntryNotReady("MQTT is not available")
    hub = EbusdHub(hass, entry)
    await hub.async_load()
    entry.runtime_data = hub
    # The other devices refer to the controller, so it has to exist first.
    controller = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        **device_info(hub, Device.CONTROLLER).as_dict(),
    )
    hub.controller_id = controller.id
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await hub.async_start()
    await async_register_panel(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VaillantConfigEntry) -> bool:
    """Unload a heating system."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_stop()
    if len(hass.config_entries.async_loaded_entries(DOMAIN)) <= 1:
        async_unregister_panel(hass)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: VaillantConfigEntry) -> None:
    """Delete the stored data."""
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
