"""A heating circuit as a thermostat.

Presets and attributes match the other heating controller integrations by the
same author (ha-ecl-modbus), so that ClimateMesh can use either as its
heating controller. Nothing here depends on ClimateMesh.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .catalog import Device, Point
from .const import CONF_ROOM_SENSOR
from .entity import HubEntity
from .hub import EbusdHub, VaillantConfigEntry

PARALLEL_UPDATES = 1

# Preset to operating mode of the controller.
PRESETS = {
    "scheduled": "auto",
    "comfort": "day",
    "setback": "night",
    "frost_protection": "off",
}
MODES = {mode: preset for preset, mode in PRESETS.items()}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VaillantConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a thermostat for every heating circuit in use."""
    hub = entry.runtime_data
    added: set[int] = set()

    @callback
    def add_circuits() -> None:
        if new := [n for n in hub.circuits if n not in added]:
            added.update(new)
            async_add_entities(CircuitThermostat(hub, n) for n in new)

    entry.async_on_unload(hub.async_add_listener(add_circuits))
    add_circuits()


class CircuitThermostat(HubEntity, ClimateEntity):
    """Operating mode and room setpoints of a heating circuit."""

    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _attr_name = None
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]  # noqa: RUF012
    _attr_preset_modes = list(PRESETS)  # noqa: RUF012

    def __init__(self, hub: EbusdHub, circuit: int) -> None:
        """Initialize."""
        super().__init__(hub, f"circuit_{circuit}_thermostat", Device.CIRCUIT, circuit)
        self._attr_translation_key = "circuit"
        self._circuit = circuit
        day = self._point("day_temperature")
        self._attr_min_temp = day.minimum
        self._attr_max_temp = day.maximum
        self._attr_target_temperature_step = day.step
        # The option names one room, which is the one of the first circuit.
        self._room_sensor: str | None = (
            hub.entry.options.get(CONF_ROOM_SENSOR)
            if circuit == hub.circuits[0]
            else None
        )

    def _point(self, key: str) -> Point:
        return self.hub.points[f"circuit_{self._circuit}_{key}"]

    def _value(self, key: str) -> Any:
        return self.hub.value(self._point(key))

    async def async_added_to_hass(self) -> None:
        """Follow the room sensor."""
        await super().async_added_to_hass()
        if self._room_sensor:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, [self._room_sensor], self._room_changed
                )
            )

    @callback
    def _room_changed(self, event: Event[EventStateChangedData]) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Available while the mode is known."""
        return super().available and self._value("mode") is not None

    @property
    def preset_mode(self) -> str | None:
        """Return the operating mode."""
        return MODES.get(self._value("mode"))

    @property
    def hvac_mode(self) -> HVACMode:
        """Off is frost protection; every other mode heats."""
        return HVACMode.OFF if self._value("mode") == "off" else HVACMode.HEAT

    @property
    def hvac_action(self) -> HVACAction | None:
        """Heating while the circuit pump runs."""
        pump = self._value("pump")
        if pump is None:
            return None
        if pump:
            return HVACAction.HEATING
        return HVACAction.OFF if self.hvac_mode == HVACMode.OFF else HVACAction.IDLE

    @property
    def _target(self) -> Point:
        night = self._value("mode") == "night"
        return self._point("night_temperature" if night else "day_temperature")

    @property
    def native_target_temperature(self) -> float | None:
        """Return the day temperature, or the night one in constant setback."""
        return self.hub.value(self._target)

    @property
    def native_current_temperature(self) -> float | None:
        """Return the chosen room sensor, else what the controller measures."""
        if self._room_sensor is None:
            return self._value("room_temperature")
        state = self.hass.states.get(self._room_sensor)
        try:
            return float(state.state) if state else None
        except ValueError:
            return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return both setpoints and what the heat curve makes of them."""
        hub = self.hub
        return {
            "comfort_setpoint": self._value("day_temperature"),
            "setback_setpoint": self._value("night_temperature"),
            "flow_temperature": self._value("flow_temperature"),
            "flow_target": self._value("flow_setpoint"),
            "return_temperature": hub.value(hub.points["return_temperature"]),
            "heat_curve": self._value("heat_curve"),
            "outdoor_temperature": hub.value(hub.points["outdoor_temperature"]),
            "room_sensor": self._room_sensor,
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Write the setpoint of the current mode, after changing the mode."""
        if (hvac_mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            await self.async_set_hvac_mode(hvac_mode)
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is not None:
            await self.hub.async_write_point(
                self._target, temperature, f"{temperature:g}"
            )

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Write the operating mode."""
        mode = PRESETS[preset_mode]
        await self.hub.async_write_point(self._point("mode"), mode, mode)

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Off means frost protection; heat returns to the weekly program."""
        if hvac_mode == HVACMode.OFF:
            await self.async_set_preset_mode("frost_protection")
        elif self.hvac_mode == HVACMode.OFF:
            await self.async_set_preset_mode("scheduled")

    async def async_turn_on(self) -> None:
        """Return to the weekly program."""
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self) -> None:
        """Switch to frost protection."""
        await self.async_set_hvac_mode(HVACMode.OFF)
