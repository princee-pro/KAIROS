"""Parquet adapter round-trip and integrity tests."""

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from kairos.data import ParquetIntegrityError, iter_parquet, write_parquet
from kairos.data.parquet import PARQUET_SCHEMA


def _events(quote_factory):
    return [
        quote_factory(),
        quote_factory(
            event_id="00000000-0000-0000-0000-000000000002",
            sequence_id="2",
            second=1,
        ),
    ]


def test_parquet_round_trip_and_overwrite_policy(tmp_path: Path, quote_factory) -> None:
    path = tmp_path / "events.parquet"
    events = _events(quote_factory)
    assert write_parquet(path, events) == 2
    assert list(iter_parquet(path)) == events
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        write_parquet(path, events)
    assert write_parquet(path, events[:1], overwrite=True) == 1
    assert list(iter_parquet(path)) == events[:1]


def _rewrite(path: Path, mutate) -> None:
    rows = pq.read_table(path).to_pylist()
    mutate(rows)
    pq.write_table(pa.Table.from_pylist(rows, schema=PARQUET_SCHEMA), path)


def test_parquet_rejects_non_contiguous_index(tmp_path: Path, quote_factory) -> None:
    path = tmp_path / "events.parquet"
    write_parquet(path, _events(quote_factory))
    _rewrite(path, lambda rows: rows[1].__setitem__("event_index", 4))
    with pytest.raises(ParquetIntegrityError, match="contiguous"):
        list(iter_parquet(path))


def test_parquet_rejects_payload_hash_mismatch(tmp_path: Path, quote_factory) -> None:
    path = tmp_path / "events.parquet"
    write_parquet(path, _events(quote_factory))
    _rewrite(path, lambda rows: rows[0].__setitem__("payload_sha256", "0" * 64))
    with pytest.raises(ParquetIntegrityError, match="payload hash"):
        list(iter_parquet(path))


def test_parquet_rejects_index_payload_disagreement(tmp_path: Path, quote_factory) -> None:
    path = tmp_path / "events.parquet"
    write_parquet(path, _events(quote_factory))
    _rewrite(path, lambda rows: rows[0].__setitem__("source", "different-source"))
    with pytest.raises(ParquetIntegrityError, match="source"):
        list(iter_parquet(path))
