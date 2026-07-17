"""Validated Parquet interchange with embedded canonical payload hashes."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Iterator
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from kairos.contracts import ReplayEventV1
from kairos.data.codec import event_json, parse_event_json


class ParquetIntegrityError(ValueError):
    """Raised when Parquet index columns disagree with the canonical payload."""


PARQUET_SCHEMA = pa.schema(
    [
        pa.field("event_index", pa.int64(), nullable=False),
        pa.field("schema_version", pa.string(), nullable=False),
        pa.field("event_id", pa.string(), nullable=False),
        pa.field("kind", pa.string(), nullable=False),
        pa.field("source", pa.string(), nullable=False),
        pa.field("sequence_id", pa.string(), nullable=False),
        pa.field("event_time", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("received_time", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("available_time", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("payload_json", pa.large_string(), nullable=False),
        pa.field("payload_sha256", pa.string(), nullable=False),
    ]
)


def _row(index: int, event: ReplayEventV1) -> dict[str, Any]:
    payload = event_json(event)
    import hashlib

    return {
        "event_index": index,
        "schema_version": event.schema_version,
        "event_id": str(event.event_id),
        "kind": str(event.kind),
        "source": event.source,
        "sequence_id": event.sequence_id,
        "event_time": event.event_time,
        "received_time": event.received_time,
        "available_time": event.available_time,
        "payload_json": payload,
        "payload_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
    }


def write_parquet(path: Path, events: Iterable[ReplayEventV1], *, overwrite: bool = False) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise FileExistsError(f"refusing to overwrite existing dataset: {path}")
    rows = [_row(index, event) for index, event in enumerate(events)]
    table = pa.Table.from_pylist(rows, schema=PARQUET_SCHEMA)
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
            temporary_path = Path(temporary.name)
        pq.write_table(
            table,
            temporary_path,
            compression="zstd",
            use_dictionary=["schema_version", "kind", "source"],
            write_statistics=True,
        )
        os.replace(temporary_path, path)
    except BaseException:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise
    return len(rows)


def iter_parquet(path: Path) -> Iterator[ReplayEventV1]:
    import hashlib

    table = pq.read_table(path, schema=PARQUET_SCHEMA)
    for expected_index, row in enumerate(table.to_pylist()):
        if row["event_index"] != expected_index:
            raise ParquetIntegrityError("event_index is not a contiguous zero-based sequence")
        payload = row["payload_json"]
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        if digest != row["payload_sha256"]:
            raise ParquetIntegrityError(f"payload hash mismatch at row {expected_index}")
        event = parse_event_json(payload)
        expected = {
            "schema_version": event.schema_version,
            "event_id": str(event.event_id),
            "kind": str(event.kind),
            "source": event.source,
            "sequence_id": event.sequence_id,
            "event_time": event.event_time,
            "received_time": event.received_time,
            "available_time": event.available_time,
        }
        for column, value in expected.items():
            if row[column] != value:
                actual = json.dumps(row[column], default=str)
                detail = f"row {expected_index}: {actual}"
                raise ParquetIntegrityError(
                    f"index column {column} disagrees with payload at {detail}"
                )
        yield event
