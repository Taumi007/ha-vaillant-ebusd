"""Sidebar panel."""

from __future__ import annotations

import json
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN, PANEL_COMPONENT, PANEL_STATIC_URL, PANEL_URL_PATH

FRONTEND_DIR = Path(__file__).parent / "frontend"
_STATIC_REGISTERED: HassKey[bool] = HassKey(f"{DOMAIN}_static_registered")
_PANEL_REGISTERED: HassKey[bool] = HassKey(f"{DOMAIN}_panel_registered")


def _version() -> str:
    manifest = json.loads((Path(__file__).parent / "manifest.json").read_text())
    return str(manifest["version"])


async def async_register_panel(hass: HomeAssistant) -> None:
    """Serve the panel files and add the sidebar entry (once)."""
    version = await hass.async_add_executor_job(_version)
    # The version is part of the path, so that an update also replaces the
    # modules the panel imports in the browser's cache.
    url = f"{PANEL_STATIC_URL}/{version}"
    if not hass.data.get(_STATIC_REGISTERED):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(url, str(FRONTEND_DIR), False)]
        )
        hass.data[_STATIC_REGISTERED] = True
    if hass.data.get(_PANEL_REGISTERED):
        return
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_COMPONENT,
        sidebar_title="Vaillant",
        sidebar_icon="mdi:water-boiler",
        module_url=f"{url}/vaillant-ebusd-panel.js",
        require_admin=False,
    )
    hass.data[_PANEL_REGISTERED] = True


@callback
def async_unregister_panel(hass: HomeAssistant) -> None:
    """Remove the sidebar entry once no heating system is loaded."""
    if hass.data.pop(_PANEL_REGISTERED, False):
        frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
