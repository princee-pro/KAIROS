"""Base contract and common event invariants."""

from datetime import timedelta
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from kairos.contracts.enums import EventKind
from kairos.contracts.types import NonEmptyString, UtcDatetime

MAX_NEGATIVE_SOURCE_CLOCK_SKEW = timedelta(seconds=5)


class StrictContract(BaseModel):
    """Immutable, strict-by-shape base for versioned messages."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class TimedEventV1(StrictContract):
    """Common event envelope for deterministic point-in-time replay."""

    event_id: UUID
    kind: EventKind
    source: NonEmptyString
    sequence_id: NonEmptyString
    event_time: UtcDatetime
    received_time: UtcDatetime
    available_time: UtcDatetime
    raw_record_id: NonEmptyString

    @model_validator(mode="after")
    def validate_temporal_order(self) -> "TimedEventV1":
        if self.received_time + MAX_NEGATIVE_SOURCE_CLOCK_SKEW < self.event_time:
            raise ValueError("event_time is too far after received_time; check source clocks")
        if self.available_time < self.received_time:
            raise ValueError("available_time cannot precede received_time")
        return self
