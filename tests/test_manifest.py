"""Dataset provenance manifest tests."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
from pydantic import ValidationError

from kairos.data import DatasetManifestV1, build_manifest, write_jsonl, write_parquet


def _events(quote_factory):
    return [
        quote_factory(),
        quote_factory(
            event_id="00000000-0000-0000-0000-000000000002",
            sequence_id="2",
            second=1,
            source="reference-feed",
        ),
    ]


def test_manifest_builds_complete_stable_provenance(tmp_path: Path, quote_factory) -> None:
    events = _events(quote_factory)
    jsonl = tmp_path / "events.jsonl"
    parquet = tmp_path / "events.parquet"
    write_jsonl(jsonl, events)
    write_parquet(parquet, events)
    kwargs = {
        "dataset_id": UUID("40000000-0000-0000-0000-000000000001"),
        "name": "eurusd-golden",
        "created_at": datetime(2026, 7, 15, 12, 0, tzinfo=UTC),
        "instrument": "EUR_USD",
        "events": events,
        "files": [(jsonl, "jsonl"), (parquet, "parquet")],
        "license_note": "Synthetic test data only",
        "code_version": "0.2.0",
        "config_sha256": "a" * 64,
    }
    manifest = build_manifest(**kwargs)
    repeated = build_manifest(**kwargs)
    assert manifest.sources == ("practice-broker", "reference-feed")
    assert manifest.event_count == 2
    assert manifest.manifest_sha256 == repeated.manifest_sha256
    assert len(manifest.manifest_sha256) == 64


def test_manifest_rejects_empty_dataset(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="empty dataset"):
        build_manifest(
            dataset_id=UUID("40000000-0000-0000-0000-000000000001"),
            name="empty",
            created_at=datetime(2026, 7, 15, 12, 0, tzinfo=UTC),
            instrument="EUR_USD",
            events=[],
            files=[],
            license_note="Synthetic",
            code_version="0.2.0",
            config_sha256="a" * 64,
        )


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"min_event_time": datetime(2026, 7, 16, tzinfo=UTC)}, "event time range"),
        (
            {"min_available_time": datetime(2026, 7, 16, tzinfo=UTC)},
            "availability time range",
        ),
        ({"event_count": 3}, "manifest event_count"),
        ({"sources": ("z", "a")}, "sources must be"),
        ({"schema_versions": ("z", "a")}, "schema_versions must be"),
    ],
)
def test_manifest_invariants(tmp_path: Path, quote_factory, changes, message: str) -> None:
    events = _events(quote_factory)
    jsonl = tmp_path / "events.jsonl"
    write_jsonl(jsonl, events)
    manifest = build_manifest(
        dataset_id=UUID("40000000-0000-0000-0000-000000000001"),
        name="eurusd",
        created_at=datetime(2026, 7, 15, 12, 0, tzinfo=UTC),
        instrument="EUR_USD",
        events=events,
        files=[(jsonl, "jsonl")],
        license_note="Synthetic",
        code_version="0.2.0",
        config_sha256="a" * 64,
    )
    payload = manifest.model_dump(exclude={"manifest_sha256"})
    payload.update(changes)
    with pytest.raises(ValidationError, match=message):
        DatasetManifestV1(**payload)
