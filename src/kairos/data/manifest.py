"""Dataset provenance manifests for reproducible KAIROS research."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, computed_field, model_validator

from kairos.contracts import ReplayEventV1, StrictContract
from kairos.contracts.types import Instrument, NonEmptyString, UtcDatetime


def sha256_file(path: Path, *, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


class DatasetFileV1(StrictContract):
    path: NonEmptyString
    format: Literal["jsonl", "parquet", "raw-chain"]
    size_bytes: int = Field(ge=0)
    record_count: int = Field(ge=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class DatasetManifestV1(StrictContract):
    schema_version: Literal["dataset_manifest.v1"] = "dataset_manifest.v1"
    dataset_id: UUID
    name: NonEmptyString
    created_at: UtcDatetime
    instrument: Instrument
    sources: tuple[NonEmptyString, ...] = Field(min_length=1)
    event_count: int = Field(gt=0)
    schema_versions: tuple[NonEmptyString, ...] = Field(min_length=1)
    min_event_time: UtcDatetime
    max_event_time: UtcDatetime
    min_available_time: UtcDatetime
    max_available_time: UtcDatetime
    files: tuple[DatasetFileV1, ...] = Field(min_length=1)
    point_in_time_enforced: Literal[True] = True
    license_note: NonEmptyString
    code_version: NonEmptyString
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_ranges_and_counts(self) -> DatasetManifestV1:
        if self.min_event_time > self.max_event_time:
            raise ValueError("event time range is reversed")
        if self.min_available_time > self.max_available_time:
            raise ValueError("availability time range is reversed")
        if any(item.record_count != self.event_count for item in self.files):
            raise ValueError("every interchange file must contain manifest event_count records")
        if tuple(sorted(set(self.sources))) != self.sources:
            raise ValueError("sources must be unique and sorted")
        if tuple(sorted(set(self.schema_versions))) != self.schema_versions:
            raise ValueError("schema_versions must be unique and sorted")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def manifest_sha256(self) -> str:
        document = self.model_dump(
            mode="json", exclude={"manifest_sha256"}, exclude_computed_fields=True
        )
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def build_manifest(
    *,
    dataset_id: UUID,
    name: str,
    created_at: datetime,
    instrument: str,
    events: Iterable[ReplayEventV1],
    files: Iterable[tuple[Path, Literal["jsonl", "parquet", "raw-chain"]]],
    license_note: str,
    code_version: str,
    config_sha256: str,
) -> DatasetManifestV1:
    materialized = tuple(events)
    if not materialized:
        raise ValueError("cannot build a manifest for an empty dataset")
    file_items = tuple(
        DatasetFileV1(
            path=path.name,
            format=format_name,
            size_bytes=path.stat().st_size,
            record_count=len(materialized),
            sha256=sha256_file(path),
        )
        for path, format_name in files
    )
    return DatasetManifestV1(
        dataset_id=dataset_id,
        name=name,
        created_at=created_at,
        instrument=instrument,
        sources=tuple(sorted({event.source for event in materialized})),
        event_count=len(materialized),
        schema_versions=tuple(sorted({event.schema_version for event in materialized})),
        min_event_time=min(event.event_time for event in materialized),
        max_event_time=max(event.event_time for event in materialized),
        min_available_time=min(event.available_time for event in materialized),
        max_available_time=max(event.available_time for event in materialized),
        files=file_items,
        license_note=license_note,
        code_version=code_version,
        config_sha256=config_sha256,
    )
