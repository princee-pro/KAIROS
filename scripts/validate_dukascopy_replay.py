"""Validate the modeled replay gate and every required private pilot timing scenario."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

from kairos.data import (
    STANDARD_DUKASCOPY_REPLAY_POLICY_V1,
    DukascopyPilotInputError,
    DukascopyReplayGateError,
    build_dukascopy_pilot_replay_gate,
    compare_dukascopy_pilots,
    iter_dukascopy_historical_quotes,
)
from kairos.replay import canonical_event_bytes


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate all modeled timing scenarios for two official JForex pilots."
    )
    parser.add_argument("canonical_ticks", type=Path)
    parser.add_argument("canonical_manifest", type=Path)
    parser.add_argument("second_ticks", type=Path)
    parser.add_argument("second_manifest", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        comparison = compare_dukascopy_pilots(
            args.canonical_ticks,
            args.canonical_manifest,
            args.second_ticks,
            args.second_manifest,
        )
        gate = build_dukascopy_pilot_replay_gate(
            args.canonical_ticks,
            args.canonical_manifest,
            comparison,
        )
        scenario_reports: list[dict[str, object]] = []
        for scenario_name in gate.required_scenarios:
            chain = bytes(32)
            count = 0
            first_available_time = None
            last_available_time = None
            for event in iter_dukascopy_historical_quotes(
                args.canonical_ticks,
                gate,
                scenario_name,
            ):
                event_digest = hashlib.sha256(canonical_event_bytes(event)).digest()
                chain = hashlib.sha256(chain + event_digest).digest()
                count += 1
                if first_available_time is None:
                    first_available_time = event.available_time
                last_available_time = event.available_time
            scenario_reports.append(
                {
                    "scenario": scenario_name,
                    "event_count": count,
                    "first_available_time": first_available_time,
                    "last_available_time": last_available_time,
                    "replay_chain_sha256": chain.hex(),
                }
            )
    except (DukascopyPilotInputError, DukascopyReplayGateError) as exc:
        print(json.dumps({"pilot_replay_ready": False, "error": str(exc)}, indent=2))
        return 2

    print(
        json.dumps(
            {
                "gate": gate.model_dump(mode="json"),
                "policy": STANDARD_DUKASCOPY_REPLAY_POLICY_V1.model_dump(mode="json"),
                "scenario_reports": scenario_reports,
            },
            indent=2,
            default=str,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
