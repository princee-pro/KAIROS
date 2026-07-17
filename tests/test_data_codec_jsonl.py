"""Canonical event codec and JSONL adapter tests."""

import json
from pathlib import Path

import pytest

from kairos.data import (
    EventDecodeError,
    JsonlReadError,
    UnsupportedEventSchemaError,
    event_json,
    event_sha256,
    iter_jsonl,
    parse_event,
    parse_event_json,
    write_jsonl,
)


def test_canonical_codec_round_trip_and_hash(quote_factory) -> None:
    quote = quote_factory()
    encoded = event_json(quote)
    assert "spread_bps" not in encoded
    assert parse_event_json(encoded) == quote
    assert len(event_sha256(quote)) == 64
    assert parse_event(json.loads(encoded)) == quote


def test_codec_rejects_unknown_invalid_and_non_object_events(quote_factory) -> None:
    with pytest.raises(UnsupportedEventSchemaError, match="unsupported"):
        parse_event({"schema_version": "future.v9"})
    document = json.loads(event_json(quote_factory()))
    document["instrument"] = "invalid"
    with pytest.raises(EventDecodeError, match=r"invalid market_quote\.v1"):
        parse_event(document)
    with pytest.raises(EventDecodeError, match="invalid event JSON"):
        parse_event_json("{")
    with pytest.raises(EventDecodeError, match="must contain an object"):
        parse_event_json("[]")


def test_jsonl_atomic_round_trip_and_overwrite_policy(tmp_path: Path, quote_factory) -> None:
    path = tmp_path / "events.jsonl"
    events = [
        quote_factory(),
        quote_factory(
            event_id="00000000-0000-0000-0000-000000000002",
            sequence_id="2",
            second=1,
        ),
    ]
    assert write_jsonl(path, events) == 2
    assert list(iter_jsonl(path)) == events
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        write_jsonl(path, events)
    assert write_jsonl(path, [events[0]], overwrite=True) == 1
    assert list(iter_jsonl(path)) == [events[0]]


@pytest.mark.parametrize("content", ["\n", "{bad}\n", "[]\n"])
def test_jsonl_reports_line_number_for_bad_records(tmp_path: Path, content: str) -> None:
    path = tmp_path / "bad.jsonl"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(JsonlReadError, match="line 1"):
        list(iter_jsonl(path))


def test_jsonl_removes_temporary_file_if_iteration_fails(tmp_path: Path, quote_factory) -> None:
    path = tmp_path / "events.jsonl"

    def broken_events():
        yield quote_factory()
        raise RuntimeError("fixture failure")

    with pytest.raises(RuntimeError, match="fixture failure"):
        write_jsonl(path, broken_events())
    assert not path.exists()
    assert list(tmp_path.iterdir()) == []
