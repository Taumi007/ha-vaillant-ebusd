"""Constants for the Vaillant eBUS integration."""

from __future__ import annotations

import logging

from homeassistant.const import Platform

DOMAIN = "vaillant_ebusd"
LOGGER = logging.getLogger(__package__)

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.CLIMATE,
    Platform.DATE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONF_PREFIX = "topic_prefix"
CONF_BOILER_MODEL = "boiler_model"
CONF_FAST_INTERVAL = "fast_interval"
CONF_VENTILATION = "ventilation"
CONF_ROOM_SENSOR = "room_sensor"

DEFAULT_PREFIX = "ebusd"
DEFAULT_BOILER_MODEL = "ecoTEC exclusiv"
DEFAULT_FAST_INTERVAL = 60
DEFAULT_VENTILATION = True

PANEL_URL_PATH = "vaillant-ebusd"
PANEL_COMPONENT = "vaillant-ebusd-panel"
PANEL_STATIC_URL = f"/{DOMAIN}_static"
