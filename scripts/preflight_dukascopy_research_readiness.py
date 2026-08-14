"""Read-only preflight for the proposed final Dukascopy readiness attestation."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from pathlib import Path

from kairos.research.dukascopy_readiness import (
    DukascopyResearchReadinessError,
    preflight_dukascopy_research_readiness,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Reconcile only frozen metadata for the proposed PRE-HOLDOUT readiness record. "
            "This command performs no write and accepts no raw, partition, or holdout path."
        )
    )
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--expected-repository-commit", required=True)
    args = parser.parse_args(argv)

    try:
        repository_root = Path(os.path.abspath(args.repository_root))
        report = preflight_dukascopy_research_readiness(
            repository_root,
            args.expected_repository_commit,
        )
    except (DukascopyResearchReadinessError, OSError) as exc:
        print(json.dumps({"preflight_passed": False, "error": str(exc)}, indent=2))
        return 2

    print(report.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
