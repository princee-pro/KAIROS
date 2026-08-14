"""Verify a create-once canonical Dukascopy source decision without rewriting it."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data.dukascopy_canonical import (
    DukascopyCanonicalSelectionInputError,
    build_dukascopy_canonical_source_decision,
    verify_dukascopy_canonical_source_decision,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("comparison_report", type=Path)
    parser.add_argument("lineage_plan", type=Path)
    parser.add_argument("decision", type=Path)
    args = parser.parse_args(argv)
    try:
        expected = build_dukascopy_canonical_source_decision(
            args.comparison_report, args.lineage_plan
        )
        serialization, output_sha256 = verify_dukascopy_canonical_source_decision(
            args.decision, expected
        )
    except DukascopyCanonicalSelectionInputError as exc:
        print(json.dumps({"decision_verification_passed": False, "error": str(exc)}, indent=2))
        return 2
    result = {
        "decision_verification_passed": True,
        "canonical_selection_passed": True,
        "canonical_batch_run_id": str(expected.canonical_batch_run_id),
        "corroborating_batch_run_id": str(expected.corroborating_batch_run_id),
        "revision_status": expected.revision_status,
        "byte_identical_partition_count": expected.byte_identical_partition_count,
        "decision_contract_sha256": expected.decision_contract_sha256,
        "serialization": serialization,
        "output": str(args.decision),
        "output_sha256": output_sha256,
        "raw_evidence_action": expected.raw_evidence_action,
        "holdout_action": expected.holdout_action,
        "materialization_authorized": expected.materialization_authorized,
        "performance_research_ready": expected.performance_research_ready,
        "performance_research_blockers": list(expected.performance_research_blockers),
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
