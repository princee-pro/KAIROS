"""Modeled historical timing policy and Dukascopy replay adapter tests."""

from __future__ import annotations

import csv
import json
from datetime import timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from kairos.data import (
    STANDARD_DUKASCOPY_REPLAY_POLICY_V1,
    DataQualityGate,
    DukascopyHistoricalReplayPolicyV1,
    DukascopyReplayGateError,
    DukascopyReplayScenarioName,
    DukascopyReplayScenarioV1,
    QualityPolicyV1,
    build_dukascopy_pilot_replay_gate,
    compare_dukascopy_pilots,
    iter_dukascopy_historical_quotes,
    iter_jsonl,
    iter_parquet,
    sha256_file,
    write_jsonl,
    write_parquet,
)
from kairos.replay import ReplayEngine
from kairos.research import FeatureConfigV1, ResearchDataError, build_feature_rows

HEADER = (
    "callback_sequence",
    "event_time_epoch_ms",
    "event_time_utc",
    "instrument",
    "bid",
    "ask",
    "bid_volume",
    "ask_volume",
)
ROWS = (
    {
        "callback_sequence": "1",
        "event_time_epoch_ms": "1704672000000",
        "event_time_utc": "2024-01-08T00:00:00.000Z",
        "instrument": "EUR/USD",
        "bid": "1.10000",
        "ask": "1.10010",
        "bid_volume": "1.5",
        "ask_volume": "2.5",
    },
    {
        "callback_sequence": "2",
        "event_time_epoch_ms": "1704672001000",
        "event_time_utc": "2024-01-08T00:00:01.000Z",
        "instrument": "EUR/USD",
        "bid": "1.10001",
        "ask": "1.10011",
        "bid_volume": "1.6",
        "ask_volume": "2.6",
    },
)


def _write_pilot(
    tmp_path: Path,
    name: str,
    run_id: str,
    *,
    rows=ROWS,
    all_data_loaded: bool = True,
) -> tuple[Path, Path]:
    folder = tmp_path / name
    folder.mkdir()
    ticks = folder / "ticks.csv"
    with ticks.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)
    manifest = {
        "schema_version": "dukascopy_jforex_acquisition.v1",
        "source": "dukascopy-jforex-history",
        "instrument": "EUR/USD",
        "acquisition_run_id": run_id,
        "requested_from_utc": "2024-01-08T00:00:00.000Z",
        "requested_to_inclusive_utc": "2024-01-14T23:59:59.999Z",
        "acquisition_started_utc": "2026-07-22T10:00:00.000Z",
        "acquisition_finished_utc": "2026-07-22T10:01:00.000Z",
        "jforex_version": "4.0-test",
        "jforex_api_version": "4.8.13-test",
        "all_data_loaded": all_data_loaded,
        "callback_count": len(rows),
        "ticks_csv_sha256": sha256_file(ticks),
        "notes": "Unmodified test callback stream.",
    }
    manifest_path = folder / "acquisition-manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return ticks, manifest_path


def _comparison(tmp_path: Path):
    left = _write_pilot(
        tmp_path,
        "left",
        "32000000-0000-0000-0000-000000000001",
    )
    right = _write_pilot(
        tmp_path,
        "right",
        "32000000-0000-0000-0000-000000000002",
    )
    return left, right, compare_dukascopy_pilots(*left, *right)


def test_standard_policy_is_explicit_ordered_and_hashed() -> None:
    policy = STANDARD_DUKASCOPY_REPLAY_POLICY_V1

    assert tuple(item.name for item in policy.scenarios) == tuple(DukascopyReplayScenarioName)
    assert tuple(item.total_modeled_delay_ms for item in policy.scenarios) == (
        55,
        260,
        1_025,
        5_050,
    )
    assert len(policy.policy_sha256) == 64
    assert policy.scenario(DukascopyReplayScenarioName.ADVERSE).modeled_receipt_delay_ms == 1_000


def test_policy_rejects_missing_order_or_non_increasing_delays() -> None:
    policy = STANDARD_DUKASCOPY_REPLAY_POLICY_V1
    document = policy.model_dump(exclude_computed_fields=True)
    with pytest.raises(ValidationError, match="scenarios must appear exactly"):
        DukascopyHistoricalReplayPolicyV1(
            **{**document, "scenarios": tuple(reversed(policy.scenarios))}
        )

    changed = list(policy.scenarios)
    changed[-1] = DukascopyReplayScenarioV1(
        name=DukascopyReplayScenarioName.SEVERE,
        modeled_receipt_delay_ms=500,
        modeled_processing_delay_ms=10,
    )
    with pytest.raises(ValidationError, match="strictly increase"):
        DukascopyHistoricalReplayPolicyV1(**{**document, "scenarios": tuple(changed)})


def test_gate_and_adapter_preserve_lineage_and_model_timing(tmp_path: Path) -> None:
    left, _, comparison = _comparison(tmp_path)
    gate = build_dukascopy_pilot_replay_gate(*left, comparison)

    assert gate.pilot_replay_ready
    assert not gate.performance_research_ready
    assert gate.raw_event_count == 2
    assert gate.acquisition_warnings == ()
    assert gate.timing_is_modeled_not_observed
    assert gate.required_scenarios == tuple(DukascopyReplayScenarioName)

    events = tuple(
        iter_dukascopy_historical_quotes(
            left[0],
            gate,
            DukascopyReplayScenarioName.BASE,
        )
    )
    repeated = tuple(
        iter_dukascopy_historical_quotes(
            left[0],
            gate,
            DukascopyReplayScenarioName.BASE,
        )
    )
    severe = next(
        iter_dukascopy_historical_quotes(
            left[0],
            gate,
            DukascopyReplayScenarioName.SEVERE,
        )
    )

    assert events == repeated
    assert len(events) == 2
    assert events[0].schema_version == "historical_market_quote.v1"
    assert events[0].received_time == events[0].event_time + timedelta(milliseconds=250)
    assert events[0].available_time == events[0].received_time + timedelta(milliseconds=10)
    assert str(events[0].bid_volume) == "1.5"
    assert str(events[0].ask_volume) == "2.5"
    assert events[0].raw_record_id == severe.raw_record_id
    assert events[0].event_id != severe.event_id
    assert ":modeled:" in events[0].source
    assert events[0].timing_policy_sha256 == STANDARD_DUKASCOPY_REPLAY_POLICY_V1.policy_sha256

    replay = ReplayEngine(events)
    assert replay.event_count == 2
    assert len(tuple(replay.replay())) == 2
    quality = DataQualityGate(
        QualityPolicyV1(
            expected_instrument="EUR_USD",
            allowed_sources=(events[0].source,),
            max_quote_age_ms=2_000,
            max_spread_bps="2",
            max_feed_mid_deviation_bps="2",
            max_feed_alignment_ms=100,
        )
    ).assess(events, as_of=events[-1].available_time)
    assert quality.passed

    with pytest.raises(ResearchDataError, match="pilot-replay evidence only"):
        build_feature_rows(events, FeatureConfigV1(lookback_quotes=2))


def test_historical_quote_codec_jsonl_and_parquet_round_trip(tmp_path: Path) -> None:
    left, _, comparison = _comparison(tmp_path)
    gate = build_dukascopy_pilot_replay_gate(*left, comparison)
    events = tuple(
        iter_dukascopy_historical_quotes(
            left[0],
            gate,
            DukascopyReplayScenarioName.LOWER_BOUND,
        )
    )

    jsonl_path = tmp_path / "derived.jsonl"
    parquet_path = tmp_path / "derived.parquet"
    assert write_jsonl(jsonl_path, events) == 2
    assert write_parquet(parquet_path, events) == 2
    assert tuple(iter_jsonl(jsonl_path)) == events
    assert tuple(iter_parquet(parquet_path)) == events

    invalid = events[0].model_dump(exclude_computed_fields=True)
    invalid["received_time"] = events[0].event_time
    with pytest.raises(ValidationError, match="modeled receipt delay"):
        type(events[0]).model_validate(invalid)
    invalid = events[0].model_dump(exclude_computed_fields=True)
    invalid["available_time"] = events[0].received_time
    with pytest.raises(ValidationError, match="modeled processing delay"):
        type(events[0]).model_validate(invalid)


def test_replay_gate_rejects_revisions_and_uncompared_acquisitions(tmp_path: Path) -> None:
    left, right, _ = _comparison(tmp_path)
    revised_rows = (ROWS[0], {**ROWS[1], "ask": "1.10021"})
    revised = _write_pilot(
        tmp_path,
        "revised",
        "32000000-0000-0000-0000-000000000003",
        rows=revised_rows,
    )
    revised_comparison = compare_dukascopy_pilots(*left, *revised)
    with pytest.raises(DukascopyReplayGateError, match="revisions must be resolved"):
        build_dukascopy_pilot_replay_gate(*left, revised_comparison)

    valid_comparison = compare_dukascopy_pilots(*left, *right)
    third = _write_pilot(
        tmp_path,
        "third",
        "32000000-0000-0000-0000-000000000004",
    )
    with pytest.raises(DukascopyReplayGateError, match="absent from the comparison"):
        build_dukascopy_pilot_replay_gate(*third, valid_comparison)


def test_adapter_rejects_changed_file_policy_or_row_count(tmp_path: Path) -> None:
    left, _, comparison = _comparison(tmp_path)
    gate = build_dukascopy_pilot_replay_gate(*left, comparison)

    changed_policy_document = STANDARD_DUKASCOPY_REPLAY_POLICY_V1.model_dump(
        exclude_computed_fields=True
    )
    changed_scenarios = list(STANDARD_DUKASCOPY_REPLAY_POLICY_V1.scenarios)
    changed_scenarios[0] = DukascopyReplayScenarioV1(
        name=DukascopyReplayScenarioName.LOWER_BOUND,
        modeled_receipt_delay_ms=60,
        modeled_processing_delay_ms=5,
    )
    changed_policy = DukascopyHistoricalReplayPolicyV1(
        **{**changed_policy_document, "scenarios": tuple(changed_scenarios)}
    )
    with pytest.raises(DukascopyReplayGateError, match="policy hash"):
        next(
            iter_dukascopy_historical_quotes(
                left[0],
                gate,
                DukascopyReplayScenarioName.BASE,
                policy=changed_policy,
            )
        )

    wrong_count = gate.model_copy(update={"raw_event_count": 3})
    with pytest.raises(DukascopyReplayGateError, match="adapted row count changed"):
        tuple(
            iter_dukascopy_historical_quotes(
                left[0],
                wrong_count,
                DukascopyReplayScenarioName.BASE,
            )
        )

    left[0].write_text(left[0].read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(DukascopyReplayGateError, match="changed after"):
        next(
            iter_dukascopy_historical_quotes(
                left[0],
                gate,
                DukascopyReplayScenarioName.BASE,
            )
        )
