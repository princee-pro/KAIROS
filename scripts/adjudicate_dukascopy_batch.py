"""Adjudicate a raw Dukascopy batch against the reviewed anomaly registry."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data.dukascopy_quarantine import (
    DukascopyQuarantineInputError,
    adjudicate_dukascopy_batch_quarantine,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Verify an exact known source anomaly and authorize only its derived exclusion."
        )
    )
    parser.add_argument("batch_directory", type=Path)
    parser.add_argument("validation_report", type=Path)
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
        report = adjudicate_dukascopy_batch_quarantine(
            args.batch_directory,
            args.validation_report,
            args.registry,
        )
    except DukascopyQuarantineInputError as exc:
        print(json.dumps({"adjudication_passed": False, "error": str(exc)}, indent=2))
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
                    {"adjudication_passed": False, "error": f"cannot create output: {exc}"},
                    indent=2,
                )
            )
            return 2
    print(rendered)
    return 0 if report.adjudication_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
