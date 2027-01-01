"""Talks to ebusd over MQTT and keeps the latest values."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .catalog import (
    CIRCUIT_TYPES,
    CONTROLLER,
    DAYS,
    ENERGY_COUNT,
    ENERGY_SUM,
    EXTRA_MESSAGES,
    HEATING_TYPES,
    MessageId,
    Point,
    Tier,
    base_points,
    circuit_points,
    number,
    programs,
)
from .const import (
    CONF_FAST_INTERVAL,
    CONF_PREFIX,
    CONF_VENTILATION,
    DEFAULT_FAST_INTERVAL,
    DEFAULT_VENTILATION,
    DOMAIN,
    LOGGER,
)
from .energy import KINDS, EnergyMeter, PowerMeter, Reading
from .protocol import Windows, field_value, format_windows, parse_payload, parse_windows

type VaillantConfigEntry = ConfigEntry[EbusdHub]

TICK = timedelta(seconds=1)
WRITE_TIMEOUT = 15
SAVE_DELAY = 10
# Requests without an answer before a message counts as unsupported.
MAX_UNANSWERED = 3
UNSUPPORTED_INTERVAL = 6 * 3600
# A value is outdated after this many requests in vain, plus the time a
# request may wait for its turn.
MAX_MISSED = 3
QUEUE_TIME = 120
# A device that was silent for longer has been away, e.g. switched off.
AWAY = timedelta(minutes=5)
_INTERVALS = {
    Tier.PUSH: 600,
    Tier.MEDIUM: 300,
    Tier.SETTING: 600,
    Tier.SLOW: 6 * 3600,
}


class EbusdHub:
    """State of the heating system as published by ebusd."""

    def __init__(self, hass: HomeAssistant, entry: VaillantConfigEntry) -> None:
        """Initialize."""
        self.hass = hass
        self.entry = entry
        self.prefix: str = entry.data[CONF_PREFIX]
        self.ventilation: bool = entry.options.get(
            CONF_VENTILATION, DEFAULT_VENTILATION
        )
        self._intervals = {
            **_INTERVALS,
            Tier.FAST: entry.options.get(CONF_FAST_INTERVAL, DEFAULT_FAST_INTERVAL),
        }
        self.values: dict[MessageId, dict[str, Any]] = {}
        self.updated: dict[MessageId, datetime] = {}
        self.running = False
        self.signal = True
        self.controller_id: str | None = None  # in the device registry
        self.circuits: list[int] = []
        self.points: dict[str, Point] = {}
        self.seen: set[str] = set()
        self.energy = EnergyMeter()
        self.power = {kind: PowerMeter() for kind in KINDS}

        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{entry.entry_id}"
        )
        self._tiers: dict[MessageId, Tier] = {}
        self._due: dict[MessageId, float] = {}
        self._unanswered: dict[MessageId, int] = {}
        self._heard: dict[str, datetime] = {}  # by ebusd circuit
        self._outdated: set[MessageId] = set()
        self._listeners: set[CALLBACK_TYPE] = set()
        self._adders: dict[str, Callable[[list[Point]], None]] = {}
        self._waiting: dict[MessageId, list[Callable[[dict[str, Any]], None]]] = {}
        self._json_warned = False
        self._write_lock = asyncio.Lock()

    # Setup

    async def async_load(self) -> None:
        """Restore what is known from the last run."""
        data = await self._store.async_load() or {}
        self.seen = set(data.get("seen", []))
        self.energy = EnergyMeter.from_dict(data.get("energy"))
        for point in base_points(self.ventilation):
            self._add_point(point)
        for message, tier in EXTRA_MESSAGES.items():
            self._add_message(message, tier)
        for circuit in data.get("circuits", []):
            self._add_circuit(circuit)
        self._add_programs()

    async def async_start(self) -> None:
        """Subscribe and begin to request values."""
        self.entry.async_on_unload(
            await mqtt.async_subscribe(
                self.hass, f"{self.prefix}/#", self._handle_message
            )
        )
        self.entry.async_on_unload(
            mqtt.async_subscribe_connection_status(self.hass, self._handle_connection)
        )
        self.entry.async_on_unload(
            async_track_time_interval(self.hass, self._handle_tick, TICK)
        )

    async def async_stop(self) -> None:
        """Write pending data."""
        await self._store.async_save(self._data_to_store())

    def _data_to_store(self) -> dict[str, Any]:
        return {
            "seen": sorted(self.seen),
            "circuits": self.circuits,
            "energy": self.energy.as_dict(),
        }

    def _save(self) -> None:
        self._store.async_delay_save(self._data_to_store, SAVE_DELAY)

    def _add_message(self, message: MessageId, tier: Tier) -> None:
        current = self._tiers.get(message)
        if current is None or self._intervals[tier] < self._intervals[current]:
            self._tiers[message] = tier
        self._due.setdefault(message, 0)

    def _add_point(self, point: Point) -> None:
        self.points[point.key] = point
        self._add_message(point.message, point.tier)

    def _add_circuit(self, circuit: int) -> None:
        if circuit in self.circuits:
            return
        self.circuits = sorted([*self.circuits, circuit])
        for point in circuit_points(circuit):
            self._add_point(point)
        self._add_programs()

    def _add_programs(self) -> None:
        for name in programs(self.circuits, self.ventilation).values():
            for day in DAYS:
                self._add_message((CONTROLLER, f"{name}_{day}"), Tier.SLOW)

    @callback
    def async_add_platform(
        self, platform: str, adder: Callable[[list[Point]], None]
    ) -> None:
        """Create the known entities now and new ones once they have a value."""
        self._adders[platform] = adder
        adder(
            [
                point
                for point in self.points.values()
                if point.platform == platform and point.key in self.seen
            ]
        )

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Call ``listener`` whenever anything changed."""
        self._listeners.add(listener)

        @callback
        def remove() -> None:
            self._listeners.discard(listener)

        return remove

    @callback
    def _notify(self) -> None:
        for listener in tuple(self._listeners):
            listener()

    # Reading

    @property
    def available(self) -> bool:
        """Return whether ebusd runs and hears the bus."""
        return self.running and self.signal and mqtt.is_connected(self.hass)

    def fresh(self, message: MessageId) -> bool:
        """Return whether the device still reports the message.

        ebusd answers a request even if the value is the same as before, but
        publishes nothing when the device is silent.
        """
        if (updated := self.updated.get(message)) is None:
            return False
        seconds = MAX_MISSED * self._intervals[self._tiers[message]] + QUEUE_TIME
        return dt_util.utcnow() - updated <= timedelta(seconds=seconds)

    def value(self, point: Point) -> Any:
        """Return the converted value of a point, None if there is none."""
        if not self.fresh(point.message):
            return None
        fields = self.values[point.message]
        value = field_value(fields, point.field)
        return point.convert(value) if point.convert else value

    def missing(self) -> list[str]:
        """Return the messages requested in vain."""
        return sorted("/".join(m) for m in self._tiers if m not in self.values)

    def outdated(self) -> list[str]:
        """Return the messages the device no longer reports."""
        return sorted("/".join(m) for m in self.values if not self.fresh(m))

    def program_keys(self) -> list[str]:
        """Return the weekly programs of this system."""
        return list(programs(self.circuits, self.ventilation))

    def windows(self, program: str) -> dict[str, Windows | None]:
        """Return the weekly program by day; None for a day not read yet."""
        name = programs(self.circuits, self.ventilation)[program]
        return {
            day: None
            if (fields := self.values.get((CONTROLLER, f"{name}_{day}"))) is None
            else parse_windows(fields)
            for day in DAYS
        }

    @callback
    def _handle_connection(self, connected: bool) -> None:
        self._notify()

    @callback
    def _handle_message(self, msg: mqtt.ReceiveMessage) -> None:
        parts = msg.topic.removeprefix(f"{self.prefix}/").split("/")
        if len(parts) != 2 or not isinstance(msg.payload, str):
            return  # includes our own .../get and .../set
        if parts[0] == "global":
            self._handle_global(parts[1], msg.payload.strip('" '))
            return
        message = (parts[0], parts[1])
        if message not in self._tiers:
            return
        fields = parse_payload(msg.payload)
        if fields is None:
            if not self._json_warned:
                self._json_warned = True
                LOGGER.warning(
                    "ebusd does not publish JSON (%s); start it with --mqttjson",
                    msg.topic,
                )
            return
        self._unanswered.pop(message, None)
        now = dt_util.utcnow()
        heard = self._heard.get(message[0])
        if heard is None or now - heard > AWAY:
            self._retry(message[0])
        self._heard[message[0]] = now
        # A value that was outdated counts as changed, even if it is the same.
        changed = self.values.get(message) != fields or message in self._outdated
        self._outdated.discard(message)
        self.updated[message] = now
        self.values[message] = fields
        for waiter in tuple(self._waiting.get(message, ())):
            waiter(fields)
        changed |= self._update_power(message)
        if not changed:
            return
        self._detect_circuits(message)
        self._detect_points()
        self._notify()

    @callback
    def _handle_global(self, name: str, payload: str) -> None:
        if name == "running":
            running = payload == "true"
            if running and not self.running:
                self._request_all()
            self.running = running
        elif name == "signal":
            self.signal = payload == "true"
        elif name == "scan" and payload == "finished":
            # Messages exist only after ebusd recognised the devices.
            self._request_all()
        else:
            return
        self._notify()

    def _detect_circuits(self, message: MessageId) -> None:
        for circuit, type_message in CIRCUIT_TYPES.items():
            if message != type_message or circuit in self.circuits:
                continue
            if field_value(self.values[message], "value") in HEATING_TYPES:
                self._add_circuit(circuit)
                self._save()

    def _detect_points(self) -> None:
        new = [
            point
            for key, point in self.points.items()
            if key not in self.seen and self.value(point) is not None
        ]
        if not new:
            return
        self.seen.update(point.key for point in new)
        self._save()
        for platform, adder in self._adders.items():
            if points := [p for p in new if p.platform == platform]:
                adder(points)

    # Requesting

    @callback
    def _request_all(self) -> None:
        self._unanswered.clear()
        for message in self._due:
            self._due[message] = 0

    def _retry(self, circuit: str) -> None:
        """Ask a device that is back for what it did not answer before."""
        for message, count in tuple(self._unanswered.items()):
            if message[0] == circuit and count > MAX_UNANSWERED:
                del self._unanswered[message]
                self._due[message] = 0

    @callback
    def _check_age(self) -> None:
        """Update the entities when values became outdated."""
        outdated = {message for message in self.values if not self.fresh(message)}
        if outdated != self._outdated:
            self._outdated = outdated
            self._notify()

    @callback
    def async_request(self, message: MessageId) -> None:
        """Read a message from the bus as soon as possible."""
        self._due[message] = -1

    async def _handle_tick(self, now: datetime) -> None:
        """Request at most one overdue message per second."""
        self._check_age()
        if not self.available or not self._due:
            return
        time = self.hass.loop.time()
        message = min(
            self._due, key=lambda m: (self._due[m], self._intervals[self._tiers[m]])
        )
        if self._due[message] > time:
            return
        unanswered = self._unanswered.get(message, 0)
        self._unanswered[message] = unanswered + 1
        interval = self._intervals[self._tiers[message]]
        if unanswered >= MAX_UNANSWERED and message not in self.values:
            interval = max(interval, UNSUPPORTED_INTERVAL)
        self._due[message] = time + interval
        try:
            await self._publish(message, "get", "")
        except HomeAssistantError as err:
            LOGGER.debug("Could not request %s: %s", message, err)

    async def _publish(self, message: MessageId, action: str, payload: str) -> None:
        await mqtt.async_publish(
            self.hass, f"{self.prefix}/{message[0]}/{message[1]}/{action}", payload
        )

    # Writing

    async def async_write(
        self,
        message: MessageId,
        payload: str,
        accepted: Callable[[dict[str, Any]], bool],
    ) -> None:
        """Write a message and wait until ebusd reports the new value."""
        if not self.available:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="not_available"
            )
        async with self._write_lock:
            done: asyncio.Future[None] = self.hass.loop.create_future()

            @callback
            def check(fields: dict[str, Any]) -> None:
                if not done.done() and accepted(fields):
                    done.set_result(None)

            waiters = self._waiting.setdefault(message, [])
            waiters.append(check)
            try:
                await self._publish(message, "set", payload)
                async with asyncio.timeout(WRITE_TIMEOUT):
                    await done
            except TimeoutError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="not_confirmed",
                    translation_placeholders={"message": message[1]},
                ) from err
            finally:
                waiters.remove(check)
                # Show what the controller really holds now.
                self.async_request(message)

    async def async_write_point(self, point: Point, value: Any, payload: str) -> None:
        """Write the value of an entity."""

        def accepted(fields: dict[str, Any]) -> bool:
            raw = field_value(fields, point.field)
            wanted, got = number(value), number(raw)
            if wanted is not None and got is not None:
                return abs(wanted - got) < 0.011
            return str(raw) == payload

        await self.async_write(point.message, payload, accepted)

    async def async_write_program(
        self, program: str, days: list[str], windows: Windows
    ) -> None:
        """Write the same windows to some days of a weekly program."""
        name = programs(self.circuits, self.ventilation).get(program)
        if name is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="unknown_program"
            )
        try:
            payload = format_windows(windows)
        except ValueError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=str(err)
            ) from err
        for day in days:
            await self.async_write(
                (CONTROLLER, f"{name}_{day}"),
                payload,
                lambda fields: parse_windows(fields) == windows,
            )

    # Energy

    def energy_sums(self) -> dict[str, float] | None:
        """Return the raw energy counters, None unless all are current."""
        return self._counters(ENERGY_SUM)

    def _counters(self, messages: dict[str, MessageId]) -> dict[str, float] | None:
        counters = {
            kind: number(field_value(self.values[message], "value"))
            if self.fresh(message)
            else None
            for kind, message in messages.items()
        }
        return None if None in counters.values() else counters

    def energy_kwh(self, quantity: str, kind: str) -> float | None:
        """Return the kWh of ``quantity`` (gas or heat), None before calibration."""
        fields = self.values.get(ENERGY_SUM[kind])
        if fields is None:
            return None
        counter = number(field_value(fields, "value"))
        if quantity == "gas":
            return self.energy.gas_kwh(kind, counter)
        return self.energy.heat_kwh(kind, counter)

    def _update_power(self, message: MessageId) -> bool:
        """Follow the output of the burner; return whether it changed."""
        changed = False
        for kind, power in self.power.items():
            if message == ENERGY_SUM[kind]:
                before = power.kilowatts
                power.update(self.hass.loop.time(), self.energy_kwh("heat", kind))
                changed = power.kilowatts != before
        return changed

    @callback
    def async_add_reading(
        self, meter: float, kwh_per_m3: float, efficiency: float
    ) -> None:
        """Store a gas meter reading for the calibration."""
        if (sums := self.energy_sums()) is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="no_counters"
            )
        seconds = self._counters(ENERGY_COUNT)
        reading = Reading(
            time=dt_util.utcnow().isoformat(),
            meter=meter,
            sums=sums,
            seconds=None if seconds is None else sum(seconds.values()),
        )
        try:
            self.energy.add_reading(reading, kwh_per_m3, efficiency)
        except ValueError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=str(err)
            ) from err
        self._save()
        self._notify()

    @callback
    def async_restart_calibration(self) -> None:
        """Start over with the first reading."""
        self.energy.restart()
        self._save()
        self._notify()
