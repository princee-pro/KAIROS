"""Validate one private partitioned official-JForex acquisition."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data import DukascopyBatchInputError, validate_dukascopy_batch


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate hashes, rows, ranges, and boundaries for one JForex batch."
    )
    parser.add_argument("batch_directory", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = validate_dukascopy_batch(args.batch_directory)
    except DukascopyBatchInputError as exc:
        print(json.dumps({"batch_passed": False, "error": str(exc)}, indent=2))
        return 2
    print(report.model_dump_json(indent=2))
    return 0 if report.batch_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
