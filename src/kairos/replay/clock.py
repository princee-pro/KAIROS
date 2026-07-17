"""Logical UTC clock for deterministic event replay."""

from datetime import datetime

from kairos.contracts.types import normalize_utc


class ClockRegressionError(ValueError):
    """Raised when replay attempts to move logical time backwards."""


class ReplayClock:
    """A logical clock that advances only when an event becomes available."""

    def __init__(self) -> None:
        self._now: datetime | None = None

    @property
    def now(self) -> datetime | None:
        return self._now

    def advance_to(self, value: datetime) -> datetime:
        next_time = normalize_utc(value)
        if self._now is not None and next_time < self._now:
            detail = f"{next_time.isoformat()} < {self._now.isoformat()}"
            raise ClockRegressionError(f"replay clock cannot move backwards: {detail}")
        self._now = next_time
        return next_time

    def reset(self) -> None:
        self._now = None
