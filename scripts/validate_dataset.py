"""Validate a local KAIROS dataset and print a machine-readable audit summary."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from kairos.contracts.types import normalize_utc
from kairos.data import (
    AppendOnlyEventStore,
    DataQualityGate,
    QualityPolicyV1,
    iter_jsonl,
    iter_parquet,
)
from kairos.replay import ReplayEngine


def _aware_datetime(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return normalize_utc(parsed)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid timezone-aware ISO timestamp: {value}") from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run fail-closed KAIROS data-quality and deterministic-replay checks."
    )
    parser.add_argument("path", type=Path, help="Dataset file to validate")
    parser.add_argument(
        "--format",
        choices=("jsonl", "parquet", "raw-chain"),
        required=True,
        help="Dataset encoding",
    )
    parser.add_argument(
        "--allow-source",
        action="append",
        required=True,
        help="Approved source name; repeat for each allowed source",
    )
    parser.add_argument("--instrument", default="EUR_USD", help="Expected instrument")
    parser.add_argument("--as-of", type=_aware_datetime, help="Assessment time in ISO-8601 UTC")
    parser.add_argument("--max-age-ms", type=int, default=5_000)
    parser.add_argument("--max-spread-bps", type=Decimal, default=Decimal("2.0"))
    parser.add_argument("--max-feed-deviation-bps", type=Decimal, default=Decimal("3.0"))
    parser.add_argument("--max-feed-alignment-ms", type=int, default=50)
    return parser


def _load(path: Path, format_name: str):
    if format_name == "jsonl":
        return tuple(iter_jsonl(path))
    if format_name == "parquet":
        return tuple(iter_parquet(path))
    return tuple(AppendOnlyEventStore(path).iter_events())


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    events = _load(args.path, args.format)
    if not events:
        raise SystemExit("dataset is empty; validation cannot pass")

    as_of = args.as_of or max(event.available_time for event in events)
    policy = QualityPolicyV1(
        expected_instrument=args.instrument,
        allowed_sources=tuple(sorted(set(args.allow_source))),
        max_quote_age_ms=args.max_age_ms,
        max_spread_bps=args.max_spread_bps,
        max_feed_mid_deviation_bps=args.max_feed_deviation_bps,
        max_feed_alignment_ms=args.max_feed_alignment_ms,
    )
    report = DataQualityGate(policy).assess(events, as_of=as_of)
    replay = tuple(ReplayEngine(events).replay())
    output = {
        "dataset": str(args.path),
        "event_count": len(events),
        "final_replay_sha256": replay[-1].chain_sha256,
        "findings": [
            {
                "code": finding.code,
                "event_id": str(finding.event_id) if finding.event_id else None,
                "message": finding.message,
                "severity": finding.severity,
            }
            for finding in report.findings
        ],
        "passed": report.passed,
    }
    print(json.dumps(output, indent=2))
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
