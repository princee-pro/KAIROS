"""Versioned macroeconomic release contracts."""

from decimal import Decimal
from typing import Literal

from pydantic import model_validator

from kairos.contracts.base import TimedEventV1
from kairos.contracts.enums import EventKind
from kairos.contracts.types import NonEmptyString, UtcDatetime


class EconomicReleaseV1(TimedEventV1):
    """A point-in-time economic release with revisions kept separate."""

    schema_version: Literal["economic_release.v1"] = "economic_release.v1"
    kind: Literal[EventKind.ECONOMIC_RELEASE] = EventKind.ECONOMIC_RELEASE
    indicator: NonEmptyString
    geography: NonEmptyString
    unit: NonEmptyString
    release_time: UtcDatetime
    actual: Decimal
    consensus: Decimal | None = None
    prior_as_known: Decimal | None = None
    revised_prior: Decimal | None = None
    revision_id: NonEmptyString

    @model_validator(mode="after")
    def validate_release_time(self) -> "EconomicReleaseV1":
        if self.release_time != self.event_time:
            raise ValueError("release_time and event_time must match for economic releases")
        return self
