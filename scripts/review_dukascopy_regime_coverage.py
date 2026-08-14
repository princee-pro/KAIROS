"""Create a deterministic descriptive regime-coverage report for canonical history."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kairos.research.regime_coverage import (
    RegimeCoverageInputError,
    run_and_write_dukascopy_regime_coverage,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Review only the 522-partition canonical pre-holdout dataset. This command accepts "
            "no raw-data or sealed-holdout path and calculates no strategy performance."
        )
    )
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--expected-repository-commit", required=True)
    args = parser.parse_args()

    try:
        report, output_sha256, output_path = run_and_write_dukascopy_regime_coverage(
            repository_root=args.repository_root,
            expected_repository_commit=args.expected_repository_commit,
        )
    except (RegimeCoverageInputError, OSError) as exc:
        print(json.dumps({"review_completed": False, "error": str(exc)}, indent=2))
        return 2

    print(
        json.dumps(
            {
                "review_completed": True,
                "coverage_passed": report.coverage_passed,
                "dataset_manifest_file_sha256": report.dataset_manifest_file_sha256,
                "validation_report_file_sha256": report.validation_report_file_sha256,
                "repository_commit": report.repository_commit,
                "policy_file_sha256": report.policy_file_sha256,
                "policy_contract_sha256": report.policy_contract_sha256,
                "report_contract_sha256": report.report_sha256,
                "reviewed_from_utc": report.reviewed_from_utc.isoformat(),
                "reviewed_to_exclusive_utc": report.reviewed_to_exclusive_utc.isoformat(),
                "daily_observation_count": report.daily_observation_count,
                "underrepresented_regimes": list(report.underrepresented_regimes),
                "warnings": list(report.warnings),
                "findings": list(report.findings),
                "performance_research_ready": report.performance_research_ready,
                "performance_research_blockers": list(report.performance_research_blockers),
                "output": str(output_path),
                "output_sha256": output_sha256,
            },
            indent=2,
        )
    )
    return 0 if report.coverage_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
