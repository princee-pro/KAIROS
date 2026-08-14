"""Freeze the canonical Dukascopy source after an adjudicated comparison."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data.dukascopy_canonical import (
    DukascopyCanonicalSelectionInputError,
    build_dukascopy_canonical_source_decision,
    write_dukascopy_canonical_source_decision,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("comparison_report", type=Path)
    parser.add_argument("lineage_plan", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        decision = build_dukascopy_canonical_source_decision(
            args.comparison_report, args.lineage_plan
        )
        output_sha256 = write_dukascopy_canonical_source_decision(args.output, decision)
    except DukascopyCanonicalSelectionInputError as exc:
        print(json.dumps({"canonical_selection_passed": False, "error": str(exc)}, indent=2))
        return 2
    result = decision.model_dump(mode="json")
    result["canonical_selection_passed"] = True
    result["output"] = str(args.output)
    result["output_sha256"] = output_sha256
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
