"""Append-only raw store tests."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest

from kairos.data import (
    AppendOnlyEventStore,
    DuplicateStoredEventError,
    RawStoreIntegrityError,
    RawStoreLockedError,
)
from kairos.data.raw_store import ZERO_HASH, RawRecordV1


def _resign(row: dict) -> None:
    typed_row = dict(row)
    typed_row["event_id"] = UUID(str(typed_row["event_id"]))
    typed_row["appended_at"] = datetime.fromisoformat(
        str(typed_row["appended_at"]).replace("Z", "+00:00")
    )
    provisional = RawRecordV1.model_construct(**typed_row)
    row["record_sha256"] = hashlib.sha256(provisional.hash_material().encode("utf-8")).hexdigest()


def test_missing_store_verifies_empty_and_iterates_empty(tmp_path: Path) -> None:
    store = AppendOnlyEventStore(tmp_path / "raw.jsonl")
    result = store.verify()
    assert result.record_count == 0
    assert result.final_record_sha256 == ZERO_HASH
    assert list(store.iter_events()) == []


def test_append_reopen_verify_and_iterate(tmp_path: Path, quote_factory) -> None:
    path = tmp_path / "raw.jsonl"
    store = AppendOnlyEventStore(path)
    first = quote_factory()
    second = quote_factory(
        event_id="00000000-0000-0000-0000-000000000002",
        sequence_id="2",
        second=1,
    )
    base_time = datetime(2026, 7, 15, 10, 5, tzinfo=UTC)
    first_record = store.append(first, appended_at=base_time)
    second_record = store.append(second, appended_at=base_time + timedelta(seconds=1))
    assert first_record.position == 0
    assert second_record.previous_record_sha256 == first_record.record_sha256

    reopened = AppendOnlyEventStore(path)
    verification = reopened.verify()
    assert verification.record_count == 2
    assert verification.final_record_sha256 == second_record.record_sha256
    assert list(reopened.iter_events()) == [first, second]


def test_append_rejects_duplicate_event(tmp_path: Path, quote_factory) -> None:
    store = AppendOnlyEventStore(tmp_path / "raw.jsonl")
    quote = quote_factory()
    store.append(quote)
    with pytest.raises(DuplicateStoredEventError, match="already stored"):
        store.append(quote)


def test_append_rejects_existing_writer_lock(tmp_path: Path, quote_factory) -> None:
    store = AppendOnlyEventStore(tmp_path / "raw.jsonl")
    store.lock_path.write_text("123", encoding="ascii")
    with pytest.raises(RawStoreLockedError, match="locked"):
        store.append(quote_factory())


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (
            lambda rows: (rows[0].__setitem__("position", 2), _resign(rows[0])),
            "position mismatch",
        ),
        (
            lambda rows: (
                rows[1].__setitem__("previous_record_sha256", "0" * 64),
                _resign(rows[1]),
            ),
            "chain mismatch",
        ),
        (
            lambda rows: (
                rows[1].__setitem__("event_id", rows[0]["event_id"]),
                _resign(rows[1]),
            ),
            "duplicate stored",
        ),
        (lambda rows: rows[0].__setitem__("payload_json", "{}"), "invalid raw"),
    ],
)
def test_verification_detects_tampering(
    tmp_path: Path, quote_factory, mutation, message: str
) -> None:
    path = tmp_path / "raw.jsonl"
    store = AppendOnlyEventStore(path)
    store.append(quote_factory(), appended_at=datetime(2026, 7, 15, 10, 5, tzinfo=UTC))
    store.append(
        quote_factory(
            event_id="00000000-0000-0000-0000-000000000002",
            sequence_id="2",
            second=1,
        ),
        appended_at=datetime(2026, 7, 15, 10, 5, 1, tzinfo=UTC),
    )
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    mutation(rows)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    with pytest.raises(RawStoreIntegrityError, match=message):
        store.verify()
