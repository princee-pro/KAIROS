"""Run the canonical Dukascopy materialization preflight without writing any file."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data.dukascopy_materialized import (
    DukascopyMaterializationInputError,
    preflight_dukascopy_canonical_dataset,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--expected-repository-commit", required=True)
    parser.add_argument("--raw-acquisition-root", type=Path, required=True)
    parser.add_argument("--batch-directory", type=Path, required=True)
    parser.add_argument("--lineage-plan", type=Path, required=True)
    parser.add_argument("--canonical-decision", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--validation-report", type=Path, required=True)
    args = parser.parse_args(argv)

    try:
        report = preflight_dukascopy_canonical_dataset(
            args.repository_root,
            args.expected_repository_commit,
            args.raw_acquisition_root,
            args.batch_directory,
            args.lineage_plan,
            args.canonical_decision,
            args.output,
            args.validation_report,
        )
    except DukascopyMaterializationInputError as exc:
        print(json.dumps({"preflight_passed": False, "error": str(exc)}, indent=2))
        return 2

    print(json.dumps(report.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
