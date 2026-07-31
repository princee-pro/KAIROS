"""Freeze the logical lineage for the quarantined pre-holdout Dukascopy view."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data.dukascopy_derived import (
    DukascopyDerivedLineageInputError,
    build_dukascopy_derived_lineage_plan,
    write_dukascopy_derived_lineage_plan,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Create a hash-bound logical lineage plan without modifying raw ticks or opening "
            "the sealed holdout."
        )
    )
    parser.add_argument("batch_directory", type=Path)
    parser.add_argument("adjudication_report", type=Path)
    parser.add_argument(
        "--registry",
        type=Path,
        default=Path("policies/dukascopy-known-anomalies.v1.json"),
    )
    parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        plan = build_dukascopy_derived_lineage_plan(
            args.batch_directory,
            args.adjudication_report,
            args.registry,
        )
        output_sha256 = write_dukascopy_derived_lineage_plan(args.output, plan)
    except DukascopyDerivedLineageInputError as exc:
        print(json.dumps({"lineage_plan_passed": False, "error": str(exc)}, indent=2))
        return 2
    print(
        json.dumps(
            {
                "lineage_plan_passed": True,
                "source_batch_run_id": str(plan.source_batch_run_id),
                "lineage_contract_sha256": plan.lineage_contract_sha256,
                "output_sha256": output_sha256,
                "source_partition_count": plan.source_partition_count,
                "included_partition_count": plan.included_partition_count,
                "sealed_holdout_partition_count": plan.sealed_holdout_partition_count,
                "quarantined_row_count": plan.quarantine_transform.excluded_row_count,
                "included_source_callback_count": plan.included_source_callback_count,
                "derived_callback_count": plan.derived_callback_count,
                "raw_evidence_action": plan.raw_evidence_action,
                "materialization_state": plan.materialization_state,
                "performance_research_ready": plan.performance_research_ready,
                "output": str(args.output),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
