"""Compare two independently adjudicated private JForex batches."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data.dukascopy_adjudicated_comparison import (
    DukascopyAdjudicatedComparisonInputError,
    compare_adjudicated_dukascopy_batches,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=("Recheck exact quarantine adjudications, then compare every raw partition.")
    )
    parser.add_argument("left_batch_directory", type=Path)
    parser.add_argument("left_validation_report", type=Path)
    parser.add_argument("left_adjudication_report", type=Path)
    parser.add_argument("right_batch_directory", type=Path)
    parser.add_argument("right_validation_report", type=Path)
    parser.add_argument("right_adjudication_report", type=Path)
    parser.add_argument(
        "--registry",
        type=Path,
        default=Path("policies/dukascopy-known-anomalies.v1.json"),
    )
    parser.add_argument("--output", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = compare_adjudicated_dukascopy_batches(
            args.left_batch_directory,
            args.left_validation_report,
            args.left_adjudication_report,
            args.right_batch_directory,
            args.right_validation_report,
            args.right_adjudication_report,
            args.registry,
        )
    except DukascopyAdjudicatedComparisonInputError as exc:
        print(json.dumps({"comparison_passed": False, "error": str(exc)}, indent=2))
        return 2
    rendered = report.model_dump_json(indent=2)
    if args.output is not None:
        try:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(rendered + "\n")
        except OSError as exc:
            print(
                json.dumps(
                    {"comparison_passed": False, "error": f"cannot create output: {exc}"},
                    indent=2,
                )
            )
            return 2
    print(rendered)
    return 0 if report.revision_gate_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
