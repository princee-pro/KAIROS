"""Compare two private Dukascopy JForex pilot acquisitions without ingesting either one."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data import DukascopyPilotInputError, compare_dukascopy_pilots


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate and compare two official JForex pilot acquisitions."
    )
    parser.add_argument("left_ticks", type=Path, help="First private ticks.csv")
    parser.add_argument("left_manifest", type=Path, help="First acquisition manifest")
    parser.add_argument("right_ticks", type=Path, help="Second private ticks.csv")
    parser.add_argument("right_manifest", type=Path, help="Second acquisition manifest")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = compare_dukascopy_pilots(
            args.left_ticks,
            args.left_manifest,
            args.right_ticks,
            args.right_manifest,
        )
    except DukascopyPilotInputError as exc:
        print(json.dumps({"comparison_passed": False, "error": str(exc)}, indent=2))
        return 2
    print(report.model_dump_json(indent=2))
    return 0 if report.comparison_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
