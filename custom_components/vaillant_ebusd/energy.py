"""Turn the boiler's unitless energy counters into kWh (pure Python).

``PrEnergySum*`` integrates the burner output over the burner seconds, but
Vaillant does not document the unit. Two gas meter readings give the factor.
Whenever the factor or the efficiency changes, the totals continue from their
last value, so that recalibrating never causes a jump in the statistics.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

KINDS = ("heating", "hot_water")
MIN_CUBIC_METRES = 1.0
DEFAULT_EFFICIENCY = 0.95
# Mean gas input in kW while the burner runs; anything else is a typing error.
PLAUSIBLE_POWER = (1.5, 60.0)


@dataclass
class Reading:
    """A gas meter reading with the counters at that moment."""

    time: str
    meter: float
    sums: dict[str, float]
    seconds: float | None = None  # burner operation

    @property
    def total(self) -> float:
        """Sum of all counters."""
        return sum(self.sums.values())


def _mean_power(start: Reading, end: Reading, factor: float) -> float | None:
    if start.seconds is None or end.seconds is None or end.seconds <= start.seconds:
        return None
    hours = (end.seconds - start.seconds) / 3600
    return (end.total - start.total) * factor / hours


@dataclass
class EnergyMeter:
    """Calibration state and the kWh totals derived from it."""

    start: Reading | None = None
    last: Reading | None = None
    factor: float | None = None
    efficiency: float = DEFAULT_EFFICIENCY
    base_sums: dict[str, float] = field(default_factory=dict)
    base_gas: dict[str, float] = field(default_factory=dict)
    base_heat: dict[str, float] = field(default_factory=dict)

    def add_reading(
        self, reading: Reading, kwh_per_m3: float, efficiency: float
    ) -> None:
        """Store a reading; the second one yields the factor."""
        if self.start is None:
            self.start = reading
            if self.factor is None:
                self.efficiency = efficiency
            return
        cubic_metres = reading.meter - self.start.meter
        counted = reading.total - self.start.total
        if cubic_metres < MIN_CUBIC_METRES:
            raise ValueError("too_little_gas")
        if counted <= 0:
            raise ValueError("no_burner_operation")
        factor = cubic_metres * kwh_per_m3 / counted
        power = _mean_power(self.start, reading, factor)
        low, high = PLAUSIBLE_POWER
        if power is not None and not low <= power <= high:
            raise ValueError("implausible_reading")
        gas = {k: self.gas_kwh(k, reading.sums[k]) or 0.0 for k in KINDS}
        heat = {k: self.heat_kwh(k, reading.sums[k]) or 0.0 for k in KINDS}
        self.base_gas, self.base_heat = gas, heat
        self.base_sums = dict(reading.sums)
        self.factor = factor
        self.efficiency = efficiency
        self.last = reading

    @property
    def burner_power(self) -> float | None:
        """Return the mean gas input in kW between the two readings."""
        if self.start is None or self.last is None or self.factor is None:
            return None
        return _mean_power(self.start, self.last, self.factor)

    def _delta(self, kind: str, counter: float | None) -> float | None:
        if self.factor is None or counter is None or kind not in self.base_sums:
            return None
        return max(0.0, counter - self.base_sums[kind]) * self.factor

    def gas_kwh(self, kind: str, counter: float | None) -> float | None:
        """Return the gas used, None before calibration."""
        delta = self._delta(kind, counter)
        return None if delta is None else self.base_gas[kind] + delta

    def heat_kwh(self, kind: str, counter: float | None) -> float | None:
        """Return the heat delivered (gas times efficiency)."""
        delta = self._delta(kind, counter)
        return None if delta is None else self.base_heat[kind] + delta * self.efficiency

    def restart(self) -> None:
        """Forget the readings but keep counting with the old factor."""
        self.start = None
        self.last = None

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable copy."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> EnergyMeter:
        """Restore from :meth:`as_dict`."""
        data = dict(data or {})
        for key in ("start", "last"):
            if data.get(key):
                data[key] = Reading(**data[key])
        return cls(**data)


@dataclass
class PowerMeter:
    """Mean heat output between two readings of a counter."""

    minimum_seconds: float = 45
    _time: float | None = None
    _kwh: float = 0.0
    kilowatts: float | None = None

    def update(self, time: float, kwh: float | None) -> None:
        """Feed the current total."""
        if kwh is None:
            self._time = self.kilowatts = None
            return
        if self._time is not None:
            elapsed = time - self._time
            if elapsed < self.minimum_seconds:
                return
            self.kilowatts = max(0.0, kwh - self._kwh) * 3600 / elapsed
        self._time, self._kwh = time, kwh
