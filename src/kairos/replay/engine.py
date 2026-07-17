"""Deterministic point-in-time event replay."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime

from kairos.contracts import ReplayEventV1
from kairos.replay.clock import ReplayClock


class DuplicateEventError(ValueError):
    """Raised when an event identifier occurs more than once."""


def _sequence_key(sequence_id: str) -> tuple[int, int | str]:
    try:
        return (0, int(sequence_id))
    except ValueError:
        return (1, sequence_id)


def canonical_event_key(
    event: ReplayEventV1,
) -> tuple[datetime, datetime, datetime, str, tuple[int, int | str], str]:
    """Stable event order using availability first, then deterministic tie-breakers."""
    return (
        event.available_time,
        event.received_time,
        event.event_time,
        event.source,
        _sequence_key(event.sequence_id),
        str(event.event_id),
    )


def canonical_event_bytes(event: ReplayEventV1) -> bytes:
    """Serialize a contract in a stable form for audit hashing."""
    document = event.model_dump(mode="json", exclude_none=False, exclude_computed_fields=True)
    return json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")


@dataclass(frozen=True, slots=True)
class ReplayEmission:
    index: int
    clock_time: datetime
    event: ReplayEventV1
    event_sha256: str
    chain_sha256: str


class ReplayEngine:
    """Sort, validate, hash, and emit a finite event stream deterministically."""

    def __init__(self, events: Iterable[ReplayEventV1]) -> None:
        materialized = tuple(events)
        self._assert_unique_ids(materialized)
        self._events = tuple(sorted(materialized, key=canonical_event_key))

    @staticmethod
    def _assert_unique_ids(events: tuple[ReplayEventV1, ...]) -> None:
        seen: set[str] = set()
        duplicates: set[str] = set()
        for event in events:
            event_id = str(event.event_id)
            if event_id in seen:
                duplicates.add(event_id)
            seen.add(event_id)
        if duplicates:
            joined = ", ".join(sorted(duplicates))
            raise DuplicateEventError(f"duplicate event_id values: {joined}")

    @property
    def event_count(self) -> int:
        return len(self._events)

    def replay(self) -> Iterator[ReplayEmission]:
        clock = ReplayClock()
        chain = bytes(32)
        for index, event in enumerate(self._events):
            clock_time = clock.advance_to(event.available_time)
            event_bytes = canonical_event_bytes(event)
            event_digest = hashlib.sha256(event_bytes).hexdigest()
            chain = hashlib.sha256(chain + bytes.fromhex(event_digest)).digest()
            yield ReplayEmission(
                index=index,
                clock_time=clock_time,
                event=event,
                event_sha256=event_digest,
                chain_sha256=chain.hex(),
            )

    def run(self, handler: Callable[[ReplayEmission], None]) -> str:
        """Send every emission to a synchronous handler and return the final chain hash."""
        final_chain = bytes(32).hex()
        for emission in self.replay():
            handler(emission)
            final_chain = emission.chain_sha256
        return final_chain
