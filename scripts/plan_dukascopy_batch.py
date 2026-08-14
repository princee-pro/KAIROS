"""Preflight an exact fixed-UTC JForex partition plan without downloading data."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from kairos.data import build_dukascopy_acquisition_plan, write_dukascopy_acquisition_plan


def _utc(value: str) -> datetime:
    try:
        normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
        return datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid UTC timestamp: {value}") from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build the same immutable fixed-day plan used by the JForex batch exporter."
    )
    parser.add_argument("from_utc", type=_utc, help="Inclusive UTC boundary")
    parser.add_argument("to_exclusive_utc", type=_utc, help="Exclusive UTC boundary")
    parser.add_argument("--partition-days", type=int, default=7)
    parser.add_argument("--output", type=Path, help="Optional create-once private plan path")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        plan = build_dukascopy_acquisition_plan(
            args.from_utc,
            args.to_exclusive_utc,
            partition_days=args.partition_days,
        )
        file_hash = write_dukascopy_acquisition_plan(args.output, plan) if args.output else None
    except (OSError, ValueError) as exc:
        print(json.dumps({"plan_valid": False, "error": str(exc)}, indent=2))
        return 2
    if args.output:
        print(
            json.dumps(
                {
                    "plan_valid": True,
                    "output": str(args.output),
                    "partition_count": len(plan.partitions),
                    "plan_file_sha256": file_hash,
                    "plan_contract_sha256": plan.plan_contract_sha256,
                },
                indent=2,
            )
        )
    else:
        print(plan.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
