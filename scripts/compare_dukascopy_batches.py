"""Compare two complete private JForex batches partition by partition."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data import DukascopyBatchInputError, compare_dukascopy_batches


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate two JForex batches and detect historical revisions."
    )
    parser.add_argument("left_batch_directory", type=Path)
    parser.add_argument("right_batch_directory", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = compare_dukascopy_batches(
            args.left_batch_directory,
            args.right_batch_directory,
        )
    except DukascopyBatchInputError as exc:
        print(json.dumps({"comparison_passed": False, "error": str(exc)}, indent=2))
        return 2
    print(report.model_dump_json(indent=2))
    return 0 if report.revision_gate_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
