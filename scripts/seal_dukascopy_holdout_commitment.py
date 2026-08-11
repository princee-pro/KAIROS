"""Create the proposed metadata-only SEALED holdout commitment once."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from kairos.data.dukascopy_holdout import (
    PROPOSED_HOLDOUT_COMMITMENT_PATH,
    DukascopyHoldoutCommitmentError,
    seal_dukascopy_holdout_commitment,
)


def _utc_timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("sealed-at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != UTC.utcoffset(parsed):
        raise argparse.ArgumentTypeError("sealed-at must have an explicit UTC offset")
    return parsed.astimezone(UTC)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Create the exact proposed SEALED holdout metadata commitment. The proposed output "
            "still requires separate reviewed approval before production use. No tick payload "
            "path is opened or statted."
        )
    )
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--expected-repository-commit", required=True)
    parser.add_argument("--sealed-at", type=_utc_timestamp, required=True)
    args = parser.parse_args(argv)

    try:
        repository_root = Path(os.path.abspath(args.repository_root))
        result = seal_dukascopy_holdout_commitment(
            repository_root,
            args.expected_repository_commit,
            args.sealed_at,
        )
    except (DukascopyHoldoutCommitmentError, OSError) as exc:
        print(json.dumps({"holdout_sealed": False, "error": str(exc)}, indent=2))
        return 2

    print(
        json.dumps(
            {
                "holdout_sealed": True,
                "status": result.commitment.status,
                "canonical_batch_run_id": str(result.commitment.canonical_batch_run_id),
                "holdout_from_utc": result.commitment.holdout_from_utc.isoformat(),
                "holdout_to_exclusive_utc": (
                    result.commitment.holdout_to_exclusive_utc.isoformat()
                ),
                "sealed_holdout_partition_count": (
                    result.commitment.sealed_holdout_partition_count
                ),
                "first_holdout_partition_index": result.commitment.holdout_partition_indices[0],
                "last_holdout_partition_index": result.commitment.holdout_partition_indices[-1],
                "holdout_payload_read": result.commitment.holdout_payload_read,
                "output": PROPOSED_HOLDOUT_COMMITMENT_PATH,
                "commitment_file_sha256": result.commitment_file_sha256,
                "commitment_contract_sha256": (result.commitment.commitment_contract_sha256),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
