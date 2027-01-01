"""Websocket commands of the panel."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
import voluptuous as vol

from .catalog import DAYS, WINDOW_COUNT
from .const import DOMAIN
from .entity import unique_id
from .hub import EbusdHub


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_get)
    websocket_api.async_register_command(hass, ws_set_program)
    websocket_api.async_register_command(hass, ws_add_reading)
    websocket_api.async_register_command(hass, ws_restart_calibration)


def _hub(hass: HomeAssistant, entry_id: str) -> EbusdHub:
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        if entry.entry_id == entry_id:
            return entry.runtime_data
    raise HomeAssistantError(translation_domain=DOMAIN, translation_key="not_available")


def _calibration(hub: EbusdHub) -> dict[str, Any]:
    meter = hub.energy
    return {
        "calibrated": meter.factor is not None,
        "efficiency": meter.efficiency,
        "burner_power": meter.burner_power,
        "ready": hub.energy_sums() is not None,
        "start": meter.start and {"time": meter.start.time, "meter": meter.start.meter},
        "last": meter.last and {"time": meter.last.time, "meter": meter.last.meter},
    }


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/get"})
@callback
def ws_get(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the heating systems: entity IDs by key, programs, calibration."""
    registry = er.async_get(hass)
    systems = []
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        hub = entry.runtime_data
        prefix = unique_id(hub, "")
        systems.append(
            {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "available": hub.available,
                "circuits": hub.circuits,
                "ventilation": hub.ventilation,
                "entities": {
                    item.unique_id.removeprefix(prefix): item.entity_id
                    for item in er.async_entries_for_config_entry(
                        registry, entry.entry_id
                    )
                    if item.disabled_by is None
                },
                "programs": {key: hub.windows(key) for key in hub.program_keys()},
                "calibration": _calibration(hub),
            }
        )
    connection.send_result(msg["id"], {"systems": systems})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_program",
        vol.Required("entry_id"): str,
        vol.Required("program"): str,
        vol.Required("days"): vol.All([vol.In(DAYS)], vol.Length(min=1, max=7)),
        vol.Required("windows"): vol.All(
            [vol.All([str], vol.Length(min=2, max=2))], vol.Length(max=WINDOW_COUNT)
        ),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_program(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Write some days of a weekly program."""
    try:
        await _hub(hass, msg["entry_id"]).async_write_program(
            msg["program"], msg["days"], msg["windows"]
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], err.translation_key or "failed", str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/add_reading",
        vol.Required("entry_id"): str,
        vol.Required("meter"): vol.All(vol.Coerce(float), vol.Range(min=0)),
        vol.Required("kwh_per_m3"): vol.All(
            vol.Coerce(float), vol.Range(min=5, max=15)
        ),
        vol.Required("efficiency"): vol.All(
            vol.Coerce(float), vol.Range(min=0.5, max=1.1)
        ),
    }
)
@websocket_api.require_admin
@callback
def ws_add_reading(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store a gas meter reading."""
    try:
        hub = _hub(hass, msg["entry_id"])
        hub.async_add_reading(msg["meter"], msg["kwh_per_m3"], msg["efficiency"])
    except HomeAssistantError as err:
        connection.send_error(msg["id"], err.translation_key or "failed", str(err))
        return
    connection.send_result(msg["id"], _calibration(hub))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/restart_calibration",
        vol.Required("entry_id"): str,
    }
)
@websocket_api.require_admin
@callback
def ws_restart_calibration(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Forget the gas meter readings."""
    try:
        hub = _hub(hass, msg["entry_id"])
    except HomeAssistantError as err:
        connection.send_error(msg["id"], err.translation_key or "failed", str(err))
        return
    hub.async_restart_calibration()
    connection.send_result(msg["id"], _calibration(hub))
