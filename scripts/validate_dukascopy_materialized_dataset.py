"""Independently validate a canonical materialized Dukascopy dataset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kairos.data.dukascopy_materialized import (
    DukascopyMaterializationInputError,
    validate_dukascopy_materialized_dataset,
    write_dukascopy_materialized_validation_report,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Validate only derived Dukascopy bytes; this command accepts no raw-batch "
            "or sealed-holdout path."
        )
    )
    parser.add_argument("dataset_directory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        report = validate_dukascopy_materialized_dataset(args.dataset_directory)
        output_sha256 = write_dukascopy_materialized_validation_report(args.output, report)
    except (DukascopyMaterializationInputError, OSError) as exc:
        print(json.dumps({"validation_completed": False, "error": str(exc)}, indent=2))
        return 2

    print(
        json.dumps(
            {
                "validation_completed": True,
                "validation_passed": report.validation_passed,
                "validated_partition_count": report.validated_partition_count,
                "validated_callback_count": report.validated_callback_count,
                "quarantined_row_count": report.quarantined_row_count,
                "findings": list(report.findings),
                "raw_evidence_read": report.raw_evidence_read,
                "holdout_payload_read": report.holdout_payload_read,
                "performance_research_ready": report.performance_research_ready,
                "performance_research_blockers": list(report.performance_research_blockers),
                "output": str(args.output),
                "output_sha256": output_sha256,
            },
            indent=2,
        )
    )
    return 0 if report.validation_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
