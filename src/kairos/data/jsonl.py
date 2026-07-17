"""Atomic canonical JSONL import and export for validated events."""

from __future__ import annotations

import os
from collections.abc import Iterable, Iterator
from pathlib import Path
from tempfile import NamedTemporaryFile

from kairos.contracts import ReplayEventV1
from kairos.data.codec import EventDecodeError, event_json, parse_event_json


class JsonlReadError(ValueError):
    """Raised with a source line number when a JSONL event is invalid."""


def iter_jsonl(path: Path) -> Iterator[ReplayEventV1]:
    with path.open("r", encoding="utf-8", newline="") as stream:
        for line_number, line in enumerate(stream, start=1):
            value = line.rstrip("\r\n")
            if not value:
                raise JsonlReadError(f"blank JSONL record at line {line_number}")
            try:
                yield parse_event_json(value)
            except (EventDecodeError, ValueError) as exc:
                raise JsonlReadError(f"invalid JSONL record at line {line_number}: {exc}") from exc


def write_jsonl(path: Path, events: Iterable[ReplayEventV1], *, overwrite: bool = False) -> int:
    """Atomically write canonical records and return the record count."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise FileExistsError(f"refusing to overwrite existing dataset: {path}")

    count = 0
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            for event in events:
                temporary.write(event_json(event))
                temporary.write("\n")
                count += 1
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    except BaseException:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise
    return count
