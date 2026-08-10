"""Create the canonical pre-holdout Dukascopy research dataset once."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data.dukascopy_materialized import (
    DukascopyMaterializationInputError,
    materialize_dukascopy_canonical_dataset,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the lineage-bound 522-partition Dukascopy research view "
            "without reading or materializing the sealed holdout."
        )
    )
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
        manifest = materialize_dukascopy_canonical_dataset(
            args.repository_root,
            args.expected_repository_commit,
            args.raw_acquisition_root,
            args.batch_directory,
            args.lineage_plan,
            args.canonical_decision,
            args.output,
            args.validation_report,
        )
    except (DukascopyMaterializationInputError, OSError) as exc:
        print(json.dumps({"materialization_passed": False, "error": str(exc)}, indent=2))
        return 2

    print(
        json.dumps(
            {
                "materialization_passed": True,
                "canonical_batch_run_id": str(manifest.canonical_batch_run_id),
                "included_partition_count": manifest.included_partition_count,
                "sealed_holdout_partition_count": manifest.sealed_holdout_partition_count,
                "derived_callback_count": manifest.derived_callback_count,
                "quarantined_row_count": manifest.quarantine_transform.excluded_row_count,
                "holdout_action": manifest.holdout_action,
                "performance_research_ready": manifest.performance_research_ready,
                "performance_research_blockers": list(manifest.performance_research_blockers),
                "output": str(args.output),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
