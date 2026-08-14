"""Verify a private frozen Dukascopy source-evidence manifest."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data import DukascopyBatchInputError, validate_dukascopy_evidence


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Verify permission, terms, and export-document hashes without legal interpretation."
        )
    )
    parser.add_argument("manifest", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = validate_dukascopy_evidence(args.manifest)
    except DukascopyBatchInputError as exc:
        print(json.dumps({"evidence_passed": False, "error": str(exc)}, indent=2))
        return 2
    print(report.model_dump_json(indent=2))
    return 0 if report.evidence_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
