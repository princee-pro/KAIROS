"""Read-only verification of the exact proposed SEALED holdout commitment."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data.dukascopy_holdout import (
    PROPOSED_HOLDOUT_COMMITMENT_PATH,
    DukascopyHoldoutCommitmentError,
    read_dukascopy_holdout_commitment,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Verify the exact frozen-path SEALED holdout commitment against an independently "
            "reviewed file digest while opening metadata only."
        )
    )
    parser.add_argument("--reviewed-file-sha256", required=True)
    parser.add_argument("--expected-gate-repository-commit", required=True)
    args = parser.parse_args(argv)

    commitment_path = Path(PROPOSED_HOLDOUT_COMMITMENT_PATH)
    try:
        commitment = read_dukascopy_holdout_commitment(
            commitment_path,
            args.reviewed_file_sha256,
            args.expected_gate_repository_commit,
        )
    except (DukascopyHoldoutCommitmentError, OSError) as exc:
        print(json.dumps({"holdout_commitment_verified": False, "error": str(exc)}, indent=2))
        return 2

    print(
        json.dumps(
            {
                "holdout_commitment_verified": True,
                "status": commitment.status,
                "commitment_path": str(commitment_path),
                "reviewed_file_sha256": args.reviewed_file_sha256,
                "commitment_contract_sha256": commitment.commitment_contract_sha256,
                "commitment_repository_commit": commitment.commitment_repository_commit,
                "materialization_repository_commit": (commitment.materialization_repository_commit),
                "canonical_batch_run_id": str(commitment.canonical_batch_run_id),
                "holdout_from_utc": commitment.holdout_from_utc.isoformat(),
                "holdout_to_exclusive_utc": (commitment.holdout_to_exclusive_utc.isoformat()),
                "sealed_holdout_partition_count": (commitment.sealed_holdout_partition_count),
                "holdout_payload_read": commitment.holdout_payload_read,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
