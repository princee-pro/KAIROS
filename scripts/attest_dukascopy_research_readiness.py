"""Create the proposed final Dukascopy PRE-HOLDOUT readiness record once."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from kairos.research.dukascopy_readiness import (
    PROPOSED_RESEARCH_READINESS_ATTESTATION_PATH,
    DukascopyResearchReadinessError,
    attest_dukascopy_research_readiness,
)


def _utc_timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("attested-at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != UTC.utcoffset(parsed):
        raise argparse.ArgumentTypeError("attested-at must have an explicit UTC offset")
    return parsed.astimezone(UTC)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Create the exact proposed metadata-only PRE-HOLDOUT readiness attestation once. "
            "The destination and UTC timestamp require separate reviewed approval."
        )
    )
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--expected-repository-commit", required=True)
    parser.add_argument("--attested-at", type=_utc_timestamp, required=True)
    args = parser.parse_args(argv)

    try:
        repository_root = Path(os.path.abspath(args.repository_root))
        result = attest_dukascopy_research_readiness(
            repository_root,
            args.expected_repository_commit,
            args.attested_at,
        )
    except (DukascopyResearchReadinessError, OSError) as exc:
        print(json.dumps({"attestation_created": False, "error": str(exc)}, indent=2))
        return 2

    print(
        json.dumps(
            {
                "attestation_created": True,
                "schema_version": result.attestation.schema_version,
                "readiness_scope": result.attestation.readiness_scope,
                "attestation_repository_commit": (result.attestation.attestation_repository_commit),
                "performance_research_ready": (result.attestation.performance_research_ready),
                "performance_research_blockers": list(
                    result.attestation.performance_research_blockers
                ),
                "holdout_status": result.attestation.holdout_status,
                "holdout_payload_read": result.attestation.holdout_payload_read,
                "final_holdout_open_authorized": (result.attestation.final_holdout_open_authorized),
                "output": PROPOSED_RESEARCH_READINESS_ATTESTATION_PATH,
                "attestation_file_sha256": result.attestation_file_sha256,
                "attestation_contract_sha256": (result.attestation.attestation_contract_sha256),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
