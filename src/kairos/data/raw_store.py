"""Single-writer append-only raw event store with a verifiable hash chain."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from kairos.contracts import ReplayEventV1, StrictContract
from kairos.contracts.types import NonEmptyString, UtcDatetime
from kairos.data.codec import event_json, parse_event_json

ZERO_HASH = bytes(32).hex()
HashHex = str


class RawStoreIntegrityError(ValueError):
    """Raised when a stored record or its history has been altered."""


class DuplicateStoredEventError(ValueError):
    """Raised when an event identifier is appended more than once."""


class RawStoreLockedError(RuntimeError):
    """Raised when another process owns the store's writer lock."""


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class RawRecordV1(StrictContract):
    schema_version: Literal["raw_record.v1"] = "raw_record.v1"
    position: int = Field(ge=0)
    event_id: UUID
    event_schema_version: NonEmptyString
    appended_at: UtcDatetime
    payload_json: str = Field(min_length=1)
    payload_sha256: HashHex = Field(pattern=r"^[0-9a-f]{64}$")
    previous_record_sha256: HashHex = Field(pattern=r"^[0-9a-f]{64}$")
    record_sha256: HashHex = Field(pattern=r"^[0-9a-f]{64}$")

    def hash_material(self) -> str:
        document = self.model_dump(mode="json", exclude={"record_sha256"})
        return json.dumps(document, sort_keys=True, separators=(",", ":"))

    @model_validator(mode="after")
    def validate_hashes(self) -> RawRecordV1:
        if _sha256(self.payload_json) != self.payload_sha256:
            raise ValueError("payload_sha256 does not match payload_json")
        if _sha256(self.hash_material()) != self.record_sha256:
            raise ValueError("record_sha256 does not match record material")
        return self


class StoreVerificationV1(StrictContract):
    schema_version: Literal["store_verification.v1"] = "store_verification.v1"
    path: str
    record_count: int = Field(ge=0)
    final_record_sha256: HashHex = Field(pattern=r"^[0-9a-f]{64}$")
    event_ids: tuple[UUID, ...]


@contextmanager
def _exclusive_lock(lock_path: Path) -> Iterator[None]:
    try:
        descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise RawStoreLockedError(f"raw store is locked: {lock_path}") from exc
    try:
        os.write(descriptor, str(os.getpid()).encode("ascii"))
        os.fsync(descriptor)
        yield
    finally:
        os.close(descriptor)
        lock_path.unlink(missing_ok=True)


class AppendOnlyEventStore:
    """Append and verify canonical events in a chained JSONL file.

    The store coordinates writers with an exclusive lock file. It detects mutation, deletion,
    reordering, duplicate event identifiers, and broken record links when verified.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock_path = path.with_suffix(path.suffix + ".lock")

    def verify(self) -> StoreVerificationV1:
        if not self.path.exists():
            return StoreVerificationV1(
                path=str(self.path),
                record_count=0,
                final_record_sha256=ZERO_HASH,
                event_ids=(),
            )

        previous = ZERO_HASH
        event_ids: list[UUID] = []
        seen: set[UUID] = set()
        with self.path.open("r", encoding="utf-8", newline="") as stream:
            for expected_position, line in enumerate(stream):
                try:
                    record = RawRecordV1.model_validate_json(line)
                except ValueError as exc:
                    raise RawStoreIntegrityError(
                        f"invalid raw record at position {expected_position}: {exc}"
                    ) from exc
                if record.position != expected_position:
                    detail = f"expected {expected_position}, got {record.position}"
                    raise RawStoreIntegrityError(f"record position mismatch: {detail}")
                if record.previous_record_sha256 != previous:
                    raise RawStoreIntegrityError(
                        f"record chain mismatch at position {expected_position}"
                    )
                if record.event_id in seen:
                    detail = f"position {expected_position}: {record.event_id}"
                    raise RawStoreIntegrityError(f"duplicate stored event_id at {detail}")
                event = parse_event_json(record.payload_json)
                if event.event_id != record.event_id:
                    raise RawStoreIntegrityError(
                        f"event_id index mismatch at position {expected_position}"
                    )
                if event.schema_version != record.event_schema_version:
                    raise RawStoreIntegrityError(
                        f"schema index mismatch at position {expected_position}"
                    )
                seen.add(record.event_id)
                event_ids.append(record.event_id)
                previous = record.record_sha256

        return StoreVerificationV1(
            path=str(self.path),
            record_count=len(event_ids),
            final_record_sha256=previous,
            event_ids=tuple(event_ids),
        )

    def append(self, event: ReplayEventV1, *, appended_at: datetime | None = None) -> RawRecordV1:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _exclusive_lock(self.lock_path):
            verification = self.verify()
            if event.event_id in verification.event_ids:
                raise DuplicateStoredEventError(f"event already stored: {event.event_id}")
            timestamp = appended_at if appended_at is not None else datetime.now(UTC)
            payload = event_json(event)
            unsigned = {
                "position": verification.record_count,
                "event_id": event.event_id,
                "event_schema_version": event.schema_version,
                "appended_at": timestamp,
                "payload_json": payload,
                "payload_sha256": _sha256(payload),
                "previous_record_sha256": verification.final_record_sha256,
            }
            provisional = RawRecordV1.model_construct(
                schema_version="raw_record.v1",
                position=verification.record_count,
                event_id=event.event_id,
                event_schema_version=event.schema_version,
                appended_at=timestamp,
                payload_json=payload,
                payload_sha256=_sha256(payload),
                previous_record_sha256=verification.final_record_sha256,
                record_sha256=ZERO_HASH,
            )
            record = RawRecordV1(**unsigned, record_sha256=_sha256(provisional.hash_material()))
            encoded = record.model_dump_json().encode("utf-8") + b"\n"
            descriptor = os.open(self.path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
            try:
                os.write(descriptor, encoded)
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            return record

    def iter_events(self) -> Iterator[ReplayEventV1]:
        self.verify()
        if not self.path.exists():
            return
        with self.path.open("r", encoding="utf-8", newline="") as stream:
            for line in stream:
                record = RawRecordV1.model_validate_json(line)
                yield parse_event_json(record.payload_json)
