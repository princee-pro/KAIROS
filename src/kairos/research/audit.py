"""Append-only trial registry and write-once holdout ledger."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from kairos.research.contracts import (
    HoldoutRecordV1,
    HoldoutStatus,
    TrialIdentityV1,
    TrialRecordV1,
)

ZERO_HASH = "0" * 64
# Compatibility boundary: existing HoldoutRecordV1 ledgers retain their schema and behavior under
# every other filename. This name belongs exclusively to the dedicated metadata-rich Dukascopy
# commitment contract; the generic ledger must never create, parse, or append to it.
RESERVED_DUKASCOPY_HOLDOUT_COMMITMENT_FILENAME = "holdout-commitment.jsonl"


class AuditError(ValueError):
    """Raised when an audit chain, identity, or write-once rule is violated."""


def _canonical(document: object) -> str:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), default=str)


@contextmanager
def _single_writer(path: Path) -> Iterator[None]:
    lock = path.with_suffix(path.suffix + ".lock")
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise AuditError(f"audit file is locked by another writer: {path}") from exc
    os.close(descriptor)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


class TrialRegistry:
    def __init__(self, path: Path) -> None:
        self.path = path

    def read_verified(self) -> tuple[TrialRecordV1, ...]:
        if not self.path.exists():
            return ()
        records: list[TrialRecordV1] = []
        previous = ZERO_HASH
        for line_number, line in enumerate(self.path.read_text(encoding="utf-8").splitlines(), 1):
            try:
                record = TrialRecordV1.model_validate_json(line)
            except ValueError as exc:
                raise AuditError(f"invalid trial registry record on line {line_number}") from exc
            document = record.model_dump(
                mode="json", exclude={"record_sha256"}, exclude_computed_fields=True
            )
            expected = hashlib.sha256(_canonical(document).encode("utf-8")).hexdigest()
            if record.sequence != line_number:
                raise AuditError("trial registry sequence is not contiguous")
            if record.previous_record_sha256 != previous:
                raise AuditError("trial registry previous hash is broken")
            if record.record_sha256 != expected:
                raise AuditError("trial registry record hash is broken")
            records.append(record)
            previous = record.record_sha256
        return tuple(records)

    def append(self, identity: TrialIdentityV1, recorded_at: datetime) -> TrialRecordV1:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _single_writer(self.path):
            records = self.read_verified()
            if identity.trial_sha256 in {item.identity.trial_sha256 for item in records}:
                raise AuditError("duplicate trial identity")
            previous = records[-1].record_sha256 if records else ZERO_HASH
            provisional = TrialRecordV1(
                sequence=len(records) + 1,
                recorded_at=recorded_at,
                identity=identity,
                previous_record_sha256=previous,
                record_sha256=ZERO_HASH,
            )
            document = provisional.model_dump(
                mode="json", exclude={"record_sha256"}, exclude_computed_fields=True
            )
            record_hash = hashlib.sha256(_canonical(document).encode("utf-8")).hexdigest()
            record = provisional.model_copy(update={"record_sha256": record_hash})
            with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(record.model_dump_json(exclude_computed_fields=True) + "\n")
            return record


class HoldoutLedger:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _reject_reserved_commitment_path(self) -> None:
        candidate = self.path.name.rstrip(" .").casefold()
        reserved = RESERVED_DUKASCOPY_HOLDOUT_COMMITMENT_FILENAME.casefold()
        if candidate == reserved:
            raise AuditError(
                "reserved Dukascopy holdout commitment requires its dedicated versioned gate"
            )

    def read(self) -> tuple[HoldoutRecordV1, ...]:
        self._reject_reserved_commitment_path()
        if not self.path.exists():
            return ()
        try:
            records = tuple(
                HoldoutRecordV1.model_validate_json(line)
                for line in self.path.read_text(encoding="utf-8").splitlines()
            )
        except ValueError as exc:
            raise AuditError("invalid holdout ledger") from exc
        if not records or records[0].status is not HoldoutStatus.SEALED:
            raise AuditError("holdout ledger must begin with a sealed record")
        if len(records) > 2 or (
            len(records) == 2 and records[1].status is not HoldoutStatus.OPENED
        ):
            raise AuditError("holdout ledger state transition is invalid")
        if len(records) == 2 and (
            records[0].dataset_manifest_sha256 != records[1].dataset_manifest_sha256
            or records[0].holdout_indices_sha256 != records[1].holdout_indices_sha256
            or records[0].sealed_at != records[1].sealed_at
        ):
            raise AuditError("holdout identity changed while opening")
        return records

    def seal(
        self,
        *,
        dataset_manifest_sha256: str,
        holdout_indices: tuple[int, ...],
        sealed_at: datetime,
    ) -> HoldoutRecordV1:
        self._reject_reserved_commitment_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        indices_hash = hashlib.sha256(_canonical(holdout_indices).encode("utf-8")).hexdigest()
        with _single_writer(self.path):
            if self.path.exists():
                raise AuditError("holdout is already sealed")
            record = HoldoutRecordV1(
                dataset_manifest_sha256=dataset_manifest_sha256,
                holdout_indices_sha256=indices_hash,
                status=HoldoutStatus.SEALED,
                sealed_at=sealed_at,
            )
            self.path.write_text(record.model_dump_json() + "\n", encoding="utf-8")
            return record

    def open(self, *, purpose: str, opened_at: datetime) -> HoldoutRecordV1:
        self._reject_reserved_commitment_path()
        with _single_writer(self.path):
            records = self.read()
            if not records:
                raise AuditError("holdout must be sealed before opening")
            if len(records) > 1:
                raise AuditError("holdout has already been opened")
            sealed = records[0]
            record = HoldoutRecordV1(
                dataset_manifest_sha256=sealed.dataset_manifest_sha256,
                holdout_indices_sha256=sealed.holdout_indices_sha256,
                status=HoldoutStatus.OPENED,
                sealed_at=sealed.sealed_at,
                opened_at=opened_at,
                purpose=purpose,
            )
            with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(record.model_dump_json() + "\n")
            return record
