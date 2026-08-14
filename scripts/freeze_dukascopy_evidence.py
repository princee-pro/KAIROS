"""Freeze hashes for private Dukascopy permission, terms, and export documentation."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from kairos.data import (
    DukascopyBatchInputError,
    DukascopyEvidenceRole,
    freeze_dukascopy_evidence,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create a private create-once source-evidence manifest without copying files."
    )
    parser.add_argument("--permission", type=Path, required=True)
    parser.add_argument("--terms", type=Path, required=True)
    parser.add_argument("--documentation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    files = {
        DukascopyEvidenceRole.PROVIDER_PERMISSION: args.permission,
        DukascopyEvidenceRole.TERMS_OF_USE: args.terms,
        DukascopyEvidenceRole.HISTORICAL_EXPORT_DOCUMENTATION: args.documentation,
    }
    if any(path.resolve().parent != args.output.resolve().parent for path in files.values()):
        print(
            json.dumps(
                {
                    "evidence_frozen": False,
                    "error": (
                        "all three evidence files and the output manifest must share one private "
                        "directory"
                    ),
                },
                indent=2,
            )
        )
        return 2
    try:
        manifest = freeze_dukascopy_evidence(
            captured_at_utc=datetime.now(UTC),
            files=files,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="") as stream:
            stream.write(manifest.model_dump_json(indent=2, exclude_computed_fields=True) + "\n")
    except (DukascopyBatchInputError, OSError, ValueError) as exc:
        print(json.dumps({"evidence_frozen": False, "error": str(exc)}, indent=2))
        return 2
    print(
        json.dumps(
            {
                "evidence_frozen": True,
                "output": str(args.output),
                "evidence_contract_sha256": manifest.evidence_contract_sha256,
                "legal_opinion": False,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
