"""Validate a private Dukascopy JForex pilot without ingesting it into KAIROS."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data import DukascopyPilotInputError, validate_dukascopy_pilot


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate the official JForex pilot handoff before KAIROS ingestion."
    )
    parser.add_argument("ticks", type=Path, help="Path to private ticks.csv")
    parser.add_argument("manifest", type=Path, help="Path to private acquisition-manifest.json")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = validate_dukascopy_pilot(args.ticks, args.manifest)
    except DukascopyPilotInputError as exc:
        print(json.dumps({"acquisition_passed": False, "error": str(exc)}, indent=2))
        return 2
    print(report.model_dump_json(indent=2))
    return 0 if report.acquisition_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
