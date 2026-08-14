"""Deterministic and adversarial tests for the pre-holdout regime-coverage gate."""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import os
import subprocess
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import BinaryIO
from uuid import UUID

import pytest
from pydantic import ValidationError

import kairos.research.regime_coverage as regime_module
from kairos.data.dukascopy_derived import (
    APPROVED_FROM_UTC,
    APPROVED_TO_EXCLUSIVE_UTC,
    DEVELOPMENT_TO_EXCLUSIVE_UTC,
    EXPECTED_HOLDOUT_PARTITIONS,
    EXPECTED_INCLUDED_PARTITIONS,
    HOLDOUT_FROM_UTC,
    DukascopyDerivedPartitionAction,
    DukascopyPartitionResearchRole,
    DukascopyQuarantineTransformV1,
)
from kairos.data.dukascopy_jforex import EXPECTED_HEADER
from kairos.data.dukascopy_materialized import (
    CANONICAL_QUARANTINE_FROM_UTC,
    CANONICAL_QUARANTINE_PARTITION_ID,
    CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC,
    DukascopyMaterializedDatasetManifestV1,
    DukascopyMaterializedDatasetValidationReportV1,
    DukascopyMaterializedPartitionV1,
)
from kairos.data.manifest import sha256_file
from kairos.research.regime_coverage import (
    EXPECTED_DERIVED_CALLBACK_COUNT,
    EXPECTED_QUARANTINED_ROW_COUNT,
    FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256,
    FROZEN_REGIME_COVERAGE_POLICY_SHA256,
    ActivityBand,
    DukascopyRegimeCoverageReportV1,
    RegimeCoverageInputError,
    RegimeCoveragePolicyV1,
    RegimeDailyClassificationV1,
    RegimeDailyObservationV1,
    RegimeDimension,
    RegimeThresholdsV1,
    SpreadBand,
    StressBand,
    TrendBand,
    VolatilityBand,
    _EvidencePins,
    _load_evidence,
    _load_frozen_policy,
    _read_daily_observations,
    _recheck_manifested_sources,
    _review_with_pins,
    _verify_repository,
    _write_dukascopy_regime_coverage_report,
    build_regime_coverage_report,
    classify_regime_observations,
)

HEX_A = "a" * 64
HEX_B = "b" * 64
HEX_C = "c" * 64
REPOSITORY_COMMIT = "d" * 40
RUN_ID = UUID("a050ef31-1133-4afe-b833-aecfc0cb6a1a")
OTHER_RUN_ID = UUID("ea2f9510-7f20-4c6a-b3f7-c5c04c499685")


def _observation(index: int) -> RegimeDailyObservationV1:
    bucket_from = APPROVED_FROM_UTC + timedelta(days=index)
    spread = Decimal(1 + ((index * 3) % 100))
    return RegimeDailyObservationV1(
        bucket_date=bucket_from.date(),
        bucket_from_utc=bucket_from,
        bucket_to_exclusive_utc=bucket_from + timedelta(days=1),
        first_event_time=bucket_from,
        last_event_time=bucket_from + timedelta(hours=23),
        source_partition_indices=(min(index // 7, EXPECTED_INCLUDED_PARTITIONS - 1),),
        tick_count=100,
        observed_duration_seconds=Decimal(82_800),
        open_mid=Decimal("1.1"),
        close_mid=Decimal("1.1"),
        high_mid=Decimal("1.2"),
        low_mid=Decimal("1.0"),
        mean_spread_bps=spread,
        maximum_spread_bps=spread + 1,
        mean_min_quote_volume=Decimal(1),
        quote_activity=Decimal(1 + ((index * 7) % 100)),
        range_bps=Decimal(1 + (index % 100)),
        absolute_return_bps=Decimal(1 + ((index * 13) % 100)),
        trend_efficiency=Decimal((index * 11) % 100) / Decimal(100),
    )


@pytest.fixture(scope="module")
def full_observations() -> tuple[RegimeDailyObservationV1, ...]:
    return tuple(
        _observation(index) for index in range((HOLDOUT_FROM_UTC - APPROVED_FROM_UTC).days)
    )


def _report(
    observations: tuple[RegimeDailyObservationV1, ...],
) -> DukascopyRegimeCoverageReportV1:
    return build_regime_coverage_report(
        observations=observations,
        dataset_manifest_file_sha256=HEX_A,
        dataset_contract_sha256=HEX_B,
        validation_report_file_sha256=HEX_C,
        repository_commit=REPOSITORY_COMMIT,
    )


def test_frozen_policy_file_and_contract_hashes() -> None:
    repository_root = Path(__file__).parents[1]
    policy, file_sha256 = _load_frozen_policy(repository_root)
    assert file_sha256 == FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256
    assert policy.policy_sha256 == FROZEN_REGIME_COVERAGE_POLICY_SHA256
    assert len(policy.required_regimes) == 15


def test_frozen_policy_loader_rejects_hash_schema_and_contract_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository_root = tmp_path / "repository"
    policy_path = repository_root / "policies" / "dukascopy-regime-coverage-policy-v1.json"
    policy_path.parent.mkdir(parents=True)
    canonical_payload = (
        Path(__file__).parents[1] / "policies" / "dukascopy-regime-coverage-policy-v1.json"
    ).read_bytes()
    policy_path.write_bytes(canonical_payload)

    monkeypatch.setattr(regime_module, "FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256", "0" * 64)
    with pytest.raises(RegimeCoverageInputError, match="policy file hash changed"):
        _load_frozen_policy(repository_root)

    policy_path.write_bytes(b"{broken")
    monkeypatch.setattr(
        regime_module,
        "FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256",
        hashlib.sha256(b"{broken").hexdigest(),
    )
    with pytest.raises(RegimeCoverageInputError, match="invalid frozen regime coverage policy"):
        _load_frozen_policy(repository_root)

    policy_path.write_bytes(canonical_payload)
    monkeypatch.setattr(
        regime_module,
        "FROZEN_REGIME_COVERAGE_POLICY_FILE_SHA256",
        hashlib.sha256(canonical_payload).hexdigest(),
    )
    monkeypatch.setattr(regime_module, "FROZEN_REGIME_COVERAGE_POLICY_SHA256", "0" * 64)
    with pytest.raises(RegimeCoverageInputError, match="policy contract hash changed"):
        _load_frozen_policy(repository_root)


def test_policy_and_daily_contracts_fail_closed() -> None:
    with pytest.raises(ValidationError, match="Input should be 2000"):
        RegimeCoveragePolicyV1(lower_quantile_bps=8000, upper_quantile_bps=2000)
    invalid_order = RegimeCoveragePolicyV1.model_construct(
        lower_quantile_bps=8000,
        upper_quantile_bps=2000,
    )
    with pytest.raises(ValueError, match="strictly ordered"):
        invalid_order.validate_policy()
    with pytest.raises(ValidationError, match="known quarantine interval"):
        RegimeCoveragePolicyV1(
            known_quarantine_from_utc=CANONICAL_QUARANTINE_FROM_UTC + timedelta(seconds=1)
        )
    policy = RegimeCoveragePolicyV1()
    duplicate = policy.model_dump(exclude_computed_fields=True)
    duplicate["required_regimes"] = list(duplicate["required_regimes"])
    duplicate["required_regimes"][-1] = duplicate["required_regimes"][0]
    with pytest.raises(ValidationError, match="unique"):
        RegimeCoveragePolicyV1.model_validate(duplicate)
    missing = policy.model_dump(exclude_computed_fields=True)
    missing["required_regimes"][-1]["regime"] = "MISSING"
    with pytest.raises(ValidationError, match="every declared"):
        RegimeCoveragePolicyV1.model_validate(missing)

    first = _observation(0)
    with pytest.raises(ValidationError, match="one exact UTC"):
        RegimeDailyObservationV1.model_validate(
            {
                **first.model_dump(),
                "bucket_to_exclusive_utc": first.bucket_to_exclusive_utc + timedelta(seconds=1),
            }
        )
    with pytest.raises(ValidationError, match="OHLC"):
        RegimeDailyObservationV1.model_validate({**first.model_dump(), "high_mid": Decimal("1.05")})
    with pytest.raises(ValidationError, match="maximum spread"):
        RegimeDailyObservationV1.model_validate(
            {**first.model_dump(), "maximum_spread_bps": Decimal(0)}
        )
    with pytest.raises(ValidationError, match="partition indices"):
        RegimeDailyObservationV1.model_validate(
            {**first.model_dump(), "source_partition_indices": (1, 0)}
        )
    with pytest.raises(ValidationError, match="sealed-holdout partition"):
        RegimeDailyObservationV1.model_validate(
            {
                **first.model_dump(),
                "source_partition_indices": (EXPECTED_INCLUDED_PARTITIONS,),
            }
        )
    with pytest.raises(ValidationError, match="crosses its bucket"):
        RegimeDailyObservationV1.model_validate(
            {
                **first.model_dump(),
                "first_event_time": first.bucket_from_utc - timedelta(microseconds=1),
            }
        )

    with pytest.raises(RegimeCoverageInputError, match="requires prior observations"):
        regime_module._quantile((), 2000)
    assert regime_module._quantile((Decimal(7),), 2000) == Decimal(7)
    assert (
        regime_module._three_way(Decimal(10), Decimal(1), Decimal(9), ("low", "middle", "high"))
        == "high"
    )
    with pytest.raises(RegimeCoverageInputError, match="must be positive"):
        regime_module._quarantine_affected_dates(APPROVED_FROM_UTC, APPROVED_FROM_UTC)
    with pytest.raises(RegimeCoverageInputError, match="not a decimal"):
        regime_module._parse_decimal("broken", "fixture")
    with pytest.raises(RegimeCoverageInputError, match="must be finite"):
        regime_module._parse_decimal("NaN", "fixture")
    with pytest.raises(RegimeCoverageInputError, match="canonical UTC"):
        regime_module._parse_event_time("broken")
    with pytest.raises(RegimeCoverageInputError, match="invalid"):
        regime_module._parse_event_time("2024-99-99T00:00:00.000Z")


def test_report_is_deterministic_and_passes_meaningful_coverage(
    full_observations: tuple[RegimeDailyObservationV1, ...],
) -> None:
    first = _report(full_observations)
    second = _report(full_observations)
    assert first.coverage_passed is True
    assert not first.findings
    assert not first.underrepresented_regimes
    assert first.model_dump_json(indent=2) == second.model_dump_json(indent=2)
    assert first.report_sha256 == second.report_sha256
    assert first.policy_contract_sha256 == FROZEN_REGIME_COVERAGE_POLICY_SHA256
    assert first.performance_research_ready is False
    assert first.performance_research_blockers == ("SEALED_HOLDOUT_COMMITMENT_REQUIRED",)
    assert first.quarantined_row_count == EXPECTED_QUARANTINED_ROW_COUNT
    assert first.quarantine_affected_utc_dates == (
        date(2024, 10, 9),
        date(2024, 10, 10),
    )
    assert first.incomplete_observation_count == 2
    assert first.daily_observation_count == (
        first.eligible_observation_count + first.incomplete_observation_count
    )
    assert first.eligible_observation_count == len(first.classifications)
    assert not (
        set(first.quarantine_affected_utc_dates)
        & {item.observation.bucket_date for item in first.classifications}
    )
    after_gap = next(
        item for item in first.classifications if item.observation.bucket_date == date(2024, 10, 11)
    )
    assert after_gap.causal_history_through_date == date(2024, 10, 8)
    assert {item.dimension for item in first.regime_summaries} == set(RegimeDimension)
    assert {item.volatility for item in first.classifications[60:]} == {
        item.value for item in VolatilityBand
    }
    assert {item.spread for item in first.classifications[60:]} == {
        item.value for item in SpreadBand
    }
    assert {item.liquidity_activity for item in first.classifications[60:]} == {
        item.value for item in ActivityBand
    }
    assert {item.trend_range for item in first.classifications[60:]} == {
        item.value for item in TrendBand
    }
    assert {item.stress for item in first.classifications[60:]} == {
        item.value for item in StressBand
    }
    assert all(
        item.causal_history_through_date < item.observation.bucket_date
        for item in first.classifications[60:]
        if item.causal_history_through_date is not None
    )


def test_missing_and_sparse_regimes_fail_coverage(
    full_observations: tuple[RegimeDailyObservationV1, ...],
) -> None:
    constant = tuple(
        item.model_copy(
            update={
                "range_bps": Decimal(1),
                "mean_spread_bps": Decimal(1),
                "maximum_spread_bps": Decimal(1),
                "quote_activity": Decimal(1),
                "trend_efficiency": Decimal("0.5"),
                "absolute_return_bps": Decimal(1),
            }
        )
        for item in full_observations
    )
    missing = _report(constant)
    assert missing.coverage_passed is False
    assert any(item.startswith("VOLATILITY:NORMAL") for item in missing.underrepresented_regimes)
    assert "CAUSAL_THRESHOLD_COLLAPSED:VOLATILITY" in missing.findings

    sparse = tuple(
        item.model_copy(update={"trend_efficiency": Decimal(1) if index < 5 else Decimal("0.5")})
        for index, item in enumerate(full_observations)
    )
    sparse_report = _report(sparse)
    assert sparse_report.coverage_passed is False
    assert any(
        item.startswith("TREND_RANGE:TREND") for item in sparse_report.underrepresented_regimes
    )


def test_future_changes_cannot_change_earlier_classifications(
    full_observations: tuple[RegimeDailyObservationV1, ...],
) -> None:
    baseline = classify_regime_observations(full_observations, RegimeCoveragePolicyV1())
    altered_last = full_observations[-1].model_copy(
        update={
            "range_bps": Decimal(99_999),
            "mean_spread_bps": Decimal(99_999),
            "maximum_spread_bps": Decimal(99_999),
            "quote_activity": Decimal("0.001"),
            "absolute_return_bps": Decimal(99_999),
        }
    )
    altered = classify_regime_observations(
        (*full_observations[:-1], altered_last), RegimeCoveragePolicyV1()
    )
    assert baseline[:-1] == altered[:-1]
    assert baseline[-1] != altered[-1]


def test_policy_drift_chronology_and_holdout_rows_are_rejected(
    full_observations: tuple[RegimeDailyObservationV1, ...],
) -> None:
    drifted = RegimeCoveragePolicyV1().model_copy(update={"rolling_history_days": 251})
    with pytest.raises(RegimeCoverageInputError, match="policy drifted"):
        classify_regime_observations(full_observations, drifted)
    with pytest.raises(RegimeCoverageInputError, match="unique and chronological"):
        classify_regime_observations(
            (*full_observations[:2], full_observations[1], *full_observations[2:]),
            RegimeCoveragePolicyV1(),
        )
    holdout = full_observations[-1].model_copy(
        update={
            "bucket_date": HOLDOUT_FROM_UTC.date(),
            "bucket_from_utc": HOLDOUT_FROM_UTC,
            "bucket_to_exclusive_utc": HOLDOUT_FROM_UTC + timedelta(days=1),
            "first_event_time": HOLDOUT_FROM_UTC,
            "last_event_time": HOLDOUT_FROM_UTC + timedelta(hours=1),
        }
    )
    with pytest.raises(RegimeCoverageInputError, match="sealed-holdout rows"):
        classify_regime_observations((*full_observations, holdout), RegimeCoveragePolicyV1())

    original_first = full_observations[0]
    before_approved = original_first.model_copy(
        update={
            "bucket_date": original_first.bucket_date - timedelta(days=1),
            "bucket_from_utc": original_first.bucket_from_utc - timedelta(days=1),
            "bucket_to_exclusive_utc": original_first.bucket_to_exclusive_utc - timedelta(days=1),
            "first_event_time": original_first.first_event_time - timedelta(days=1),
            "last_event_time": original_first.last_event_time - timedelta(days=1),
        }
    )
    with pytest.raises(RegimeCoverageInputError, match="begin outside"):
        classify_regime_observations(
            (before_approved, *full_observations), RegimeCoveragePolicyV1()
        )

    affected_dates = set(
        regime_module._quarantine_affected_dates(
            CANONICAL_QUARANTINE_FROM_UTC, CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC
        )
    )
    without_one_affected_day = tuple(
        item for item in full_observations if item.bucket_date != min(affected_dates)
    )
    with pytest.raises(RegimeCoverageInputError, match="every quarantine-affected"):
        _report(without_one_affected_day)
    only_affected_days = tuple(
        item for item in full_observations if item.bucket_date in affected_dates
    )
    with pytest.raises(RegimeCoverageInputError, match="no observation remains"):
        _report(only_affected_days)


def test_duplicate_and_missing_periods_fail_closed(
    full_observations: tuple[RegimeDailyObservationV1, ...],
) -> None:
    removed = tuple(
        item
        for item in full_observations
        if not (item.bucket_date.year == 2018 and item.bucket_date.month == 1)
    )
    report = _report(removed)
    assert report.coverage_passed is False
    assert "CONSECUTIVE_WEEKDAY_COVERAGE_GAP" in report.findings
    assert "EXCESS_MISSING_WEEKDAYS:2018" in report.findings
    assert report.missing_weekday_dates
    assert f"MISSING_WEEKDAY_BUCKETS:{len(report.missing_weekday_dates)}" in report.warnings


def test_classification_contract_rejects_future_threshold_history() -> None:
    observation = _observation(100)
    thresholds = RegimeThresholdsV1(
        volatility_low_bps=1,
        volatility_high_bps=2,
        spread_low_bps=1,
        spread_high_bps=2,
        activity_low=1,
        activity_high=2,
        efficiency_low=Decimal("0.2"),
        efficiency_high=Decimal("0.8"),
        absolute_return_extreme_bps=2,
    )
    with pytest.raises(ValidationError, match="completed prior-day"):
        RegimeDailyClassificationV1(
            observation=observation,
            causal_history_count=60,
            causal_history_from_date=observation.bucket_date,
            causal_history_through_date=observation.bucket_date,
            thresholds=thresholds,
            volatility="NORMAL",
            spread="TYPICAL",
            liquidity_activity="NORMAL",
            trend_range="MIXED",
            stress="ORDINARY",
        )
    with pytest.raises(ValidationError, match="warm-up"):
        RegimeDailyClassificationV1(
            observation=observation,
            causal_history_count=0,
            volatility="LOW",
            spread="WARMUP",
            liquidity_activity="WARMUP",
            trend_range="WARMUP",
            stress="WARMUP",
        )


def _tick_row(sequence: int, event_time: datetime) -> tuple[str, ...]:
    epoch_ms = int(event_time.timestamp() * 1000)
    return (
        str(sequence),
        str(epoch_ms),
        event_time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "EUR/USD",
        "1.10000",
        "1.10020",
        "1.5",
        "1.4",
    )


def _custom_ticks_bytes(header: tuple[str, ...], rows: tuple[tuple[str, ...], ...]) -> bytes:
    raw = io.StringIO(newline="")
    writer = csv.writer(raw, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    output = io.BytesIO()
    with gzip.GzipFile(fileobj=output, mode="wb", mtime=0) as stream:
        stream.write(raw.getvalue().encode())
    return output.getvalue()


def _ticks_bytes(rows: tuple[tuple[str, ...], ...]) -> bytes:
    return _custom_ticks_bytes(EXPECTED_HEADER, rows)


def _build_canonical_fixture(
    root: Path,
) -> tuple[Path, Path, _EvidencePins, DukascopyMaterializedDatasetManifestV1]:
    dataset = root / "canonical"
    dataset.mkdir()
    partitions: list[DukascopyMaterializedPartitionV1] = []
    included_source_count = 0
    derived_count = 0
    for index in range(EXPECTED_INCLUDED_PARTITIONS):
        partition_from = APPROVED_FROM_UTC + timedelta(days=index * 7)
        partition_to = partition_from + timedelta(days=7)
        partition_id = f"p{index:05d}_{partition_from:%Y%m%d}_{partition_to:%Y%m%d}"
        rows = (_tick_row(1, partition_from + timedelta(seconds=1)),)
        if index == 0:
            rows = (*rows, _tick_row(2, partition_from + timedelta(seconds=2)))
        elif partition_id == CANONICAL_QUARANTINE_PARTITION_ID:
            rows = (
                _tick_row(1, CANONICAL_QUARANTINE_FROM_UTC - timedelta(seconds=1)),
                _tick_row(
                    EXPECTED_QUARANTINED_ROW_COUNT + 2,
                    CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC + timedelta(seconds=1),
                ),
            )
        payload = _ticks_bytes(rows)
        payload_dir = dataset / "partitions" / partition_id
        payload_dir.mkdir(parents=True)
        ticks = payload_dir / "ticks.csv.gz"
        ticks.write_bytes(payload)
        ticks_sha256 = hashlib.sha256(payload).hexdigest()
        action = (
            DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
            if partition_id == CANONICAL_QUARANTINE_PARTITION_ID
            else DukascopyDerivedPartitionAction.PASS_THROUGH
        )
        source_count = len(rows) + (
            EXPECTED_QUARANTINED_ROW_COUNT
            if action is DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
            else 0
        )
        role = (
            DukascopyPartitionResearchRole.DEVELOPMENT
            if partition_to <= DEVELOPMENT_TO_EXCLUSIVE_UTC
            else DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION
        )
        included_source_count += source_count
        derived_count += len(rows)
        partitions.append(
            DukascopyMaterializedPartitionV1(
                partition_index=index,
                partition_id=partition_id,
                requested_from_utc=partition_from,
                requested_to_exclusive_utc=partition_to,
                research_role=role,
                action=action,
                ticks_path=f"partitions/{partition_id}/ticks.csv.gz",
                ticks_size_bytes=len(payload),
                ticks_sha256=ticks_sha256,
                source_ticks_sha256=(
                    HEX_A
                    if action is DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
                    else ticks_sha256
                ),
                source_manifest_sha256=HEX_B,
                source_callback_count=source_count,
                derived_callback_count=len(rows),
            )
        )
    manifest = DukascopyMaterializedDatasetManifestV1(
        canonical_batch_run_id=RUN_ID,
        corroborating_batch_run_id=OTHER_RUN_ID,
        canonical_decision_file_sha256=HEX_A,
        canonical_decision_contract_sha256=HEX_B,
        comparison_report_sha256=HEX_C,
        lineage_plan_sha256="d" * 64,
        lineage_contract_sha256="e" * 64,
        source_batch_manifest_sha256="f" * 64,
        source_plan_file_sha256="1" * 64,
        approved_from_utc=APPROVED_FROM_UTC,
        holdout_from_utc=HOLDOUT_FROM_UTC,
        approved_to_exclusive_utc=APPROVED_TO_EXCLUSIVE_UTC,
        source_partition_count=EXPECTED_INCLUDED_PARTITIONS + EXPECTED_HOLDOUT_PARTITIONS,
        included_partition_count=EXPECTED_INCLUDED_PARTITIONS,
        sealed_holdout_partition_count=EXPECTED_HOLDOUT_PARTITIONS,
        source_batch_callback_count=included_source_count + EXPECTED_HOLDOUT_PARTITIONS,
        included_source_callback_count=included_source_count,
        derived_callback_count=derived_count,
        quarantine_transform=DukascopyQuarantineTransformV1(
            anomaly_id="fixture-anomaly",
            partition_id=CANONICAL_QUARANTINE_PARTITION_ID,
            quarantine_from_utc=CANONICAL_QUARANTINE_FROM_UTC,
            quarantine_to_exclusive_utc=CANONICAL_QUARANTINE_TO_EXCLUSIVE_UTC,
            excluded_row_count=EXPECTED_QUARANTINED_ROW_COUNT,
        ),
        partitions=tuple(partitions),
    )
    manifest_path = dataset / "dataset-manifest.json"
    manifest_path.write_text(
        manifest.model_dump_json(indent=2, exclude_computed_fields=True) + "\n",
        encoding="utf-8",
        newline="",
    )
    manifest_sha256 = sha256_file(manifest_path)
    validation = DukascopyMaterializedDatasetValidationReportV1(
        dataset_manifest_sha256=manifest_sha256,
        dataset_contract_sha256=manifest.dataset_contract_sha256,
        validated_partition_count=EXPECTED_INCLUDED_PARTITIONS,
        validated_callback_count=derived_count,
        quarantined_row_count=EXPECTED_QUARANTINED_ROW_COUNT,
        validation_passed=True,
    )
    validation_path = root / "validation-report.json"
    validation_path.write_text(
        validation.model_dump_json(indent=2, exclude_computed_fields=True) + "\n",
        encoding="utf-8",
        newline="",
    )
    pins = _EvidencePins(
        validation_report_sha256=sha256_file(validation_path),
        derived_callback_count=derived_count,
        quarantined_row_count=EXPECTED_QUARANTINED_ROW_COUNT,
    )
    return dataset, validation_path, pins, manifest


@pytest.fixture(scope="module")
def canonical_fixture(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, Path, _EvidencePins, DukascopyMaterializedDatasetManifestV1]:
    return _build_canonical_fixture(tmp_path_factory.mktemp("regime-canonical"))


@pytest.mark.parametrize(
    ("corruption", "match"),
    [
        ("header", "tick header changed"),
        ("row-shape", "tick row shape changed"),
        ("event-format", "tick event time is not canonical UTC milliseconds"),
        ("event-time", "tick event time is invalid"),
        ("boundary", "tick crossed partition boundary"),
        ("holdout", "sealed-holdout row entered"),
        ("chronology", "tick chronology regressed"),
        ("instrument", "tick instrument changed"),
        ("decimal", "tick bid is not a decimal"),
        ("nonfinite", "tick bid must be finite"),
        ("quote", "tick price or volume invariant failed"),
        ("partition-count", "partition callback count changed"),
        ("total-count", "canonical callback total changed"),
        ("size", "tick size changed"),
        ("hash", "tick hash changed"),
        ("gzip", "cannot read canonical ticks"),
    ],
)
def test_tick_reader_rejects_corrupt_manifested_payloads(
    canonical_fixture: tuple[Path, Path, _EvidencePins, DukascopyMaterializedDatasetManifestV1],
    tmp_path: Path,
    corruption: str,
    match: str,
) -> None:
    _, _, _, canonical_manifest = canonical_fixture
    source_partition = canonical_manifest.partitions[0]
    partition_from = source_partition.requested_from_utc
    rows: tuple[tuple[str, ...], ...] = (_tick_row(1, partition_from + timedelta(seconds=1)),)
    header = EXPECTED_HEADER
    partition_updates: dict[str, object] = {}
    manifest_updates: dict[str, object] = {}

    if corruption == "header":
        header = ("wrong", *EXPECTED_HEADER[1:])
    elif corruption == "row-shape":
        rows = (rows[0][:-1],)
    elif corruption in {"event-format", "event-time"}:
        malformed = list(rows[0])
        malformed[2] = "not-a-time" if corruption == "event-format" else "2022-02-30T00:00:00.000Z"
        rows = (tuple(malformed),)
    elif corruption == "boundary":
        rows = (_tick_row(1, partition_from - timedelta(seconds=1)),)
    elif corruption == "holdout":
        rows = (_tick_row(1, HOLDOUT_FROM_UTC),)
        partition_updates.update(
            requested_from_utc=HOLDOUT_FROM_UTC - timedelta(days=1),
            requested_to_exclusive_utc=HOLDOUT_FROM_UTC + timedelta(days=1),
        )
    elif corruption == "chronology":
        rows = (
            _tick_row(1, partition_from + timedelta(seconds=2)),
            _tick_row(2, partition_from + timedelta(seconds=1)),
        )
    elif corruption == "instrument":
        changed = list(rows[0])
        changed[3] = "GBP/USD"
        rows = (tuple(changed),)
    elif corruption == "decimal":
        changed = list(rows[0])
        changed[4] = "bad"
        rows = (tuple(changed),)
    elif corruption == "nonfinite":
        changed = list(rows[0])
        changed[4] = "NaN"
        rows = (tuple(changed),)
    elif corruption == "quote":
        changed = list(rows[0])
        changed[5] = "1.00000"
        rows = (tuple(changed),)

    payload = b"not-gzip" if corruption == "gzip" else _custom_ticks_bytes(header, rows)
    dataset = tmp_path / "canonical"
    ticks = dataset / source_partition.ticks_path
    ticks.parent.mkdir(parents=True)
    ticks.write_bytes(payload)
    partition_updates.update(
        ticks_size_bytes=len(payload),
        ticks_sha256=hashlib.sha256(payload).hexdigest(),
        derived_callback_count=len(rows),
    )
    if corruption == "partition-count":
        partition_updates["derived_callback_count"] = len(rows) + 1
    elif corruption == "size":
        partition_updates["ticks_size_bytes"] = len(payload) + 1
    elif corruption == "hash":
        partition_updates["ticks_sha256"] = "0" * 64
    if corruption == "total-count":
        manifest_updates["derived_callback_count"] = len(rows) + 1
    else:
        manifest_updates["derived_callback_count"] = len(rows)
    partition = source_partition.model_copy(update=partition_updates)
    manifest = canonical_manifest.model_copy(
        update={"partitions": (partition,), **manifest_updates}
    )

    with pytest.raises(RegimeCoverageInputError, match=match):
        _read_daily_observations(dataset, manifest)


def test_evidence_hashes_and_corrupt_manifest_fail_closed(
    canonical_fixture: tuple[Path, Path, _EvidencePins, DukascopyMaterializedDatasetManifestV1],
    tmp_path: Path,
) -> None:
    dataset, validation_path, pins, manifest = canonical_fixture
    loaded, validation, manifest_sha256, validation_sha256 = _load_evidence(
        dataset, validation_path, pins
    )
    assert loaded == manifest
    assert validation.validation_passed is True
    assert manifest_sha256 == sha256_file(dataset / "dataset-manifest.json")
    assert validation_sha256 == pins.validation_report_sha256

    with pytest.raises(RegimeCoverageInputError, match="validation report hash"):
        _load_evidence(
            dataset,
            validation_path,
            _EvidencePins(
                validation_report_sha256="0" * 64,
                derived_callback_count=pins.derived_callback_count,
                quarantined_row_count=1,
            ),
        )

    with pytest.raises(RegimeCoverageInputError, match="quarantine identity"):
        _load_evidence(
            dataset,
            validation_path,
            _EvidencePins(
                validation_report_sha256=pins.validation_report_sha256,
                derived_callback_count=pins.derived_callback_count,
                quarantined_row_count=EXPECTED_QUARANTINED_ROW_COUNT - 1,
            ),
        )
    with pytest.raises(RegimeCoverageInputError, match="quarantine identity"):
        _load_evidence(
            dataset,
            validation_path,
            _EvidencePins(
                validation_report_sha256=pins.validation_report_sha256,
                derived_callback_count=pins.derived_callback_count,
                quarantined_row_count=EXPECTED_QUARANTINED_ROW_COUNT,
                quarantine_from_utc=CANONICAL_QUARANTINE_FROM_UTC + timedelta(seconds=1),
            ),
        )

    wrong_binding = validation.model_copy(update={"dataset_manifest_sha256": "9" * 64})
    wrong_path = tmp_path / "wrong-validation.json"
    wrong_path.write_text(
        wrong_binding.model_dump_json(indent=2, exclude_computed_fields=True) + "\n",
        encoding="utf-8",
        newline="",
    )
    with pytest.raises(RegimeCoverageInputError, match="different dataset manifest"):
        _load_evidence(
            dataset,
            wrong_path,
            _EvidencePins(
                validation_report_sha256=sha256_file(wrong_path),
                derived_callback_count=pins.derived_callback_count,
                quarantined_row_count=1,
            ),
        )

    evidence_failures = (
        (
            "contract",
            {"dataset_contract_sha256": "8" * 64},
            "different dataset contract",
        ),
        (
            "unclean",
            {"findings": ("fixture finding",), "validation_passed": False},
            "did not pass cleanly",
        ),
        (
            "totals",
            {"validated_callback_count": pins.derived_callback_count + 1},
            "materialization totals changed",
        ),
    )
    for name, updates, match in evidence_failures:
        candidate = validation.model_copy(update=updates)
        candidate_path = tmp_path / f"{name}-validation.json"
        candidate_path.write_text(
            candidate.model_dump_json(indent=2, exclude_computed_fields=True) + "\n",
            encoding="utf-8",
            newline="",
        )
        with pytest.raises(RegimeCoverageInputError, match=match):
            _load_evidence(
                dataset,
                candidate_path,
                _EvidencePins(
                    validation_report_sha256=sha256_file(candidate_path),
                    derived_callback_count=pins.derived_callback_count,
                    quarantined_row_count=pins.quarantined_row_count,
                ),
            )

    corrupt = tmp_path / "corrupt"
    corrupt.mkdir()
    (corrupt / "dataset-manifest.json").write_text("{broken", encoding="utf-8")
    with pytest.raises(RegimeCoverageInputError, match="invalid canonical review evidence"):
        _load_evidence(corrupt, validation_path, pins)


def test_reader_never_opens_unmanifested_holdout_payload(
    canonical_fixture: tuple[Path, Path, _EvidencePins, DukascopyMaterializedDatasetManifestV1],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset, _, _, manifest = canonical_fixture
    holdout = dataset / "partitions" / "p00522_20250106_20250113" / "ticks.csv.gz"
    holdout.parent.mkdir()
    holdout.write_bytes(b"DO NOT OPEN")
    opened: list[Path] = []
    real_open = Path.open

    def tracked_open(path: Path, *args: object, **kwargs: object) -> object:
        opened.append(path)
        if "p00522" in str(path):
            raise AssertionError("holdout payload was opened")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", tracked_open)
    observations = _read_daily_observations(dataset, manifest)
    assert len(observations) == EXPECTED_INCLUDED_PARTITIONS + 1
    assert observations[0].tick_count == 2
    assert all("p00522" not in str(path) for path in opened)


def test_private_end_to_end_review_binds_fixture_evidence(
    canonical_fixture: tuple[Path, Path, _EvidencePins, DukascopyMaterializedDatasetManifestV1],
) -> None:
    dataset, validation_path, pins, manifest = canonical_fixture
    report = _review_with_pins(
        dataset_directory=dataset,
        validation_report_path=validation_path,
        repository_commit=REPOSITORY_COMMIT,
        pins=pins,
    )
    assert report.dataset_contract_sha256 == manifest.dataset_contract_sha256
    assert report.validation_report_file_sha256 == pins.validation_report_sha256
    assert report.coverage_passed is False
    assert "REGIME_COVERAGE_REVIEW_REQUIRED" in report.performance_research_blockers
    assert report.holdout_payload_read is False
    assert report.strategy_metrics_calculated is False


def test_final_source_recheck_and_dataset_root_guards(
    canonical_fixture: tuple[Path, Path, _EvidencePins, DukascopyMaterializedDatasetManifestV1],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset, _, _, manifest = canonical_fixture
    _recheck_manifested_sources(dataset, manifest)
    first_path = dataset / manifest.partitions[0].ticks_path
    original = first_path.read_bytes()
    try:
        first_path.write_bytes(original + b"changed")
        with pytest.raises(RegimeCoverageInputError, match="identity changed"):
            _recheck_manifested_sources(dataset, manifest)
    finally:
        first_path.write_bytes(original)

    with pytest.raises(RegimeCoverageInputError, match="escaping tick path"):
        regime_module._validated_relative_parts("../holdout/ticks.csv.gz")
    real_link_check = regime_module._is_link_or_junction
    monkeypatch.setattr(
        regime_module,
        "_is_link_or_junction",
        lambda path: path == dataset or real_link_check(path),
    )
    with pytest.raises(RegimeCoverageInputError, match="link or junction"):
        regime_module._acquire_dataset_root_lock(dataset)


def test_dataset_root_lock_binds_lexical_identity_and_binary_adapter_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    if os.name == "nt":
        actual_identity = regime_module._materialized_windows_handle_identity

        def changed_identity(handle: int) -> tuple[int, int]:
            device, inode = actual_identity(handle)
            return device, inode + 1

        monkeypatch.setattr(
            regime_module, "_materialized_windows_handle_identity", changed_identity
        )
        with pytest.raises(RegimeCoverageInputError, match="root changed"):
            regime_module._acquire_dataset_root_lock(dataset)
        monkeypatch.setattr(regime_module, "_materialized_windows_handle_identity", actual_identity)
        monkeypatch.delattr(regime_module.os, "O_BINARY")
        with pytest.raises(RegimeCoverageInputError, match="binary-open flag"):
            regime_module._windows_open_osfhandle(-1, os.O_RDONLY)


def test_anchored_source_rejects_post_verification_directory_swap_without_opening_target(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset = tmp_path / "dataset"
    included = dataset / "partitions" / "p00000"
    included.mkdir(parents=True)
    (included / "ticks.csv.gz").write_bytes(b"authorized source")
    parked = dataset / "partitions" / "p00000-parked"
    holdout = tmp_path / "sealed-holdout-target"
    holdout.mkdir()
    holdout_tick = holdout / "ticks.csv.gz"
    holdout_tick.write_bytes(b"DO NOT OPEN OR STAT")
    relative = "partitions/p00000/ticks.csv.gz"
    root_lock = regime_module._acquire_dataset_root_lock(dataset)
    swapped = False
    relative_file_opens: list[str] = []
    real_relative_open = regime_module._materialized_open_windows_relative_payload
    real_os_open = os.open
    real_stat = Path.stat

    def guarded_stat(path: Path, *args: object, **kwargs: object) -> os.stat_result:
        if path in (holdout, holdout_tick):
            raise AssertionError("sealed target was statted by pathname")
        return real_stat(path, *args, **kwargs)

    def tracked_os_open(
        path: os.PathLike[str] | str,
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        if path == "ticks.csv.gz":
            relative_file_opens.append(str(path))
        return real_os_open(path, flags, mode, dir_fd=dir_fd)

    def tracked_windows_relative_open(directory_handle: int, filename: str) -> int:
        relative_file_opens.append(filename)
        return real_relative_open(directory_handle, filename)

    def swap_after_root_anchor(
        lock: regime_module._DatasetRootLock, requested_relative: str
    ) -> None:
        nonlocal swapped
        assert lock is root_lock
        if swapped or requested_relative != relative:
            return
        included.rename(parked)
        if os.name == "nt":
            completed = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(included), str(holdout)],
                check=False,
                capture_output=True,
                text=True,
            )
            assert completed.returncode == 0, completed.stderr
        else:
            included.symlink_to(holdout, target_is_directory=True)
        swapped = True

    monkeypatch.setattr(Path, "stat", guarded_stat)
    monkeypatch.setattr(regime_module.os, "open", tracked_os_open)
    monkeypatch.setattr(
        regime_module,
        "_materialized_open_windows_relative_payload",
        tracked_windows_relative_open,
    )
    monkeypatch.setattr(
        regime_module,
        "_after_source_path_verification_for_test",
        swap_after_root_anchor,
    )
    try:
        with pytest.raises((OSError, RegimeCoverageInputError)):
            regime_module._read_anchored_dataset_bytes(root_lock, relative)
        assert swapped is True
        assert relative_file_opens == []
    finally:
        regime_module._close_dataset_root_lock(root_lock)
        regime_module._close_dataset_root_lock(root_lock)
        if included.is_junction():
            included.rmdir()
        elif included.is_symlink():
            included.unlink()
        if parked.exists():
            parked.rename(included)


def test_report_writer_is_create_once_and_outside_canonical_data(
    full_observations: tuple[RegimeDailyObservationV1, ...],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    report = _report(full_observations)
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    first_sha = _write_dukascopy_regime_coverage_report(first, report, dataset_directory=dataset)
    second_sha = _write_dukascopy_regime_coverage_report(second, report, dataset_directory=dataset)
    assert first.read_bytes() == second.read_bytes()
    assert first_sha == second_sha
    assert first_sha == hashlib.sha256(first.read_bytes()).hexdigest()
    assert b'"report_sha256"' not in first.read_bytes()
    loaded = DukascopyRegimeCoverageReportV1.model_validate_json(first.read_bytes())
    assert loaded == report
    assert loaded.report_sha256 == report.report_sha256
    with pytest.raises(RegimeCoverageInputError, match="already exists"):
        _write_dukascopy_regime_coverage_report(first, report, dataset_directory=dataset)
    with pytest.raises(RegimeCoverageInputError, match="inside canonical data"):
        _write_dukascopy_regime_coverage_report(
            dataset / "report.json", report, dataset_directory=dataset
        )
    with pytest.raises(RegimeCoverageInputError, match="native existing directory"):
        regime_module._acquire_report_parent_lock(tmp_path / "missing" / "report.json")
    parent_lock = regime_module._acquire_report_parent_lock(tmp_path / "unused-report.json")
    regime_module._close_report_parent_lock(parent_lock)
    regime_module._close_report_parent_lock(parent_lock)
    linked_parent = tmp_path / "linked-parent"
    linked_parent.mkdir()
    real_link_check = regime_module._is_link_or_junction
    monkeypatch.setattr(
        regime_module,
        "_is_link_or_junction",
        lambda path: path == linked_parent or real_link_check(path),
    )
    with pytest.raises(RegimeCoverageInputError, match="link or junction"):
        _write_dukascopy_regime_coverage_report(
            linked_parent / "report.json", report, dataset_directory=dataset
        )


def test_report_writer_detects_parent_namespace_swap_after_anchored_create(
    full_observations: tuple[RegimeDailyObservationV1, ...],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    report = _report(full_observations)
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    parent = tmp_path / "publication"
    parent.mkdir()
    moved_parent = tmp_path / "publication-moved"
    destination = parent / "report.json"
    swap_was_blocked = False

    def swap_parent_after_write(
        written_destination: Path, lock: regime_module._ReportParentLock
    ) -> None:
        nonlocal swap_was_blocked
        assert written_destination == destination
        assert lock.closed is False
        try:
            parent.rename(moved_parent)
        except OSError:
            swap_was_blocked = True
            return
        parent.mkdir()

    monkeypatch.setattr(regime_module, "_after_report_write_for_test", swap_parent_after_write)
    try:
        _write_dukascopy_regime_coverage_report(destination, report, dataset_directory=dataset)
    except RegimeCoverageInputError as exc:
        assert "parent changed during publication" in str(exc)
        assert swap_was_blocked is False
        assert not destination.exists()
        assert (moved_parent / "report.json").is_file()
    else:
        assert swap_was_blocked is True
        assert destination.is_file()


def test_report_writer_fails_closed_on_short_or_changed_bytes_and_destination_replacement(
    full_observations: tuple[RegimeDailyObservationV1, ...],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    report = _report(full_observations)
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    parent = tmp_path / "publication"
    parent.mkdir()
    payload = regime_module._render_regime_report(report)

    class ShortWriter(io.BytesIO):
        def write(self, value: bytes, /) -> int:
            super().write(value[:-1])
            return len(value) - 1

    with pytest.raises(RegimeCoverageInputError, match="short write"):
        regime_module._write_exact_report_payload(ShortWriter(), payload)

    changed_destination = parent / "changed.json"
    real_write_exact = regime_module._write_exact_report_payload

    def write_changed_bytes(stream: BinaryIO, value: bytes) -> None:
        real_write_exact(stream, b"x" * len(value))

    monkeypatch.setattr(regime_module, "_write_exact_report_payload", write_changed_bytes)
    with pytest.raises(RegimeCoverageInputError, match="bytes changed"):
        _write_dukascopy_regime_coverage_report(
            changed_destination, report, dataset_directory=dataset
        )
    monkeypatch.setattr(regime_module, "_write_exact_report_payload", real_write_exact)

    replacement_destination = parent / "replacement.json"
    replacement_was_blocked = False

    def replace_destination_after_write(
        written_destination: Path, lock: regime_module._ReportParentLock
    ) -> None:
        nonlocal replacement_was_blocked
        assert written_destination == replacement_destination
        assert lock.closed is False
        try:
            written_destination.unlink()
        except OSError:
            replacement_was_blocked = True
            return
        written_destination.write_bytes(b"replacement")

    monkeypatch.setattr(
        regime_module, "_after_report_write_for_test", replace_destination_after_write
    )
    try:
        _write_dukascopy_regime_coverage_report(
            replacement_destination, report, dataset_directory=dataset
        )
    except RegimeCoverageInputError as exc:
        assert "identity changed" in str(exc)
        assert replacement_was_blocked is False
        assert replacement_destination.read_bytes() == b"replacement"
    else:
        assert replacement_was_blocked is True
        assert (
            DukascopyRegimeCoverageReportV1.model_validate_json(
                replacement_destination.read_bytes()
            )
            == report
        )


def test_repository_guard_rejects_bad_sha_and_unverifiable_root(tmp_path: Path) -> None:
    with pytest.raises(RegimeCoverageInputError, match="lowercase SHA-1"):
        _verify_repository(tmp_path, "BAD")
    with pytest.raises(RegimeCoverageInputError, match="cannot verify repository"):
        _verify_repository(tmp_path, "0" * 40)


def test_repository_guard_strips_inherited_git_redirects_and_rejects_hidden_index_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = tmp_path / "repository"
    code_path = repository / "src" / "kairos" / "research" / "regime_coverage.py"
    policy_path = repository / "policies" / "dukascopy-regime-coverage-policy-v1.json"
    code_path.parent.mkdir(parents=True)
    policy_path.parent.mkdir()
    code_path.write_text("# fixture\n", encoding="utf-8")
    policy_path.write_text("{}\n", encoding="utf-8")
    clean_environment = {
        key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")
    }

    def git(*arguments: str) -> str:
        completed = subprocess.run(
            ["git", "-C", str(repository), *arguments],
            check=True,
            capture_output=True,
            text=True,
            env=clean_environment,
        )
        return completed.stdout.strip()

    git("init")
    git("config", "user.name", "KAIROS Test")
    git("config", "user.email", "kairos-test@example.invalid")
    git("add", ".")
    git("commit", "-m", "fixture")
    commit = git("rev-parse", "HEAD")
    monkeypatch.setattr(regime_module, "__file__", str(code_path))
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "redirected-git-dir"))
    monkeypatch.setenv("GIT_WORK_TREE", str(tmp_path / "redirected-work-tree"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_path / "redirected-index"))
    assert _verify_repository(repository, commit) == commit

    with pytest.raises(RegimeCoverageInputError, match="HEAD differs"):
        _verify_repository(repository, "0" * 40)
    code_path.write_text("# changed fixture\n", encoding="utf-8")
    with pytest.raises(RegimeCoverageInputError, match="repository must be clean"):
        _verify_repository(repository, commit)
    code_path.write_text("# fixture\n", encoding="utf-8")

    git("update-index", "--assume-unchanged", "src/kairos/research/regime_coverage.py")
    with pytest.raises(RegimeCoverageInputError, match="assume-unchanged"):
        _verify_repository(repository, commit)


def test_report_contract_reconciles_state(
    full_observations: tuple[RegimeDailyObservationV1, ...],
) -> None:
    report = _report(full_observations)
    document = report.model_dump(exclude_computed_fields=True)
    document["coverage_passed"] = False
    with pytest.raises(ValidationError, match="coverage_passed"):
        DukascopyRegimeCoverageReportV1.model_validate(document)
    document = report.model_dump(exclude_computed_fields=True)
    document["performance_research_blockers"] = (
        "REGIME_COVERAGE_REVIEW_REQUIRED",
        "SEALED_HOLDOUT_COMMITMENT_REQUIRED",
    )
    with pytest.raises(ValidationError, match="performance blockers"):
        DukascopyRegimeCoverageReportV1.model_validate(document)
    document = report.model_dump(exclude_computed_fields=True)
    document["daily_observation_count"] += 1
    with pytest.raises(ValidationError, match="eligibility counts"):
        DukascopyRegimeCoverageReportV1.model_validate(document)
    document = report.model_dump(exclude_computed_fields=True)
    document["quarantine_interval_duration_seconds"] += Decimal(1)
    with pytest.raises(ValidationError, match="duration does not reconcile"):
        DukascopyRegimeCoverageReportV1.model_validate(document)
    document = report.model_dump(exclude_computed_fields=True)
    document["reviewed_from_utc"] += timedelta(seconds=1)
    with pytest.raises(ValidationError, match="review boundary"):
        DukascopyRegimeCoverageReportV1.model_validate(document)
    document = report.model_dump(exclude_computed_fields=True)
    document["quarantine_from_utc"] += timedelta(seconds=1)
    with pytest.raises(ValidationError, match="quarantine interval"):
        DukascopyRegimeCoverageReportV1.model_validate(document)
    document = report.model_dump(exclude_computed_fields=True)
    document["quarantine_affected_utc_dates"] = tuple(
        reversed(document["quarantine_affected_utc_dates"])
    )
    with pytest.raises(ValidationError, match="affected UTC dates"):
        DukascopyRegimeCoverageReportV1.model_validate(document)
    document = report.model_dump(exclude_computed_fields=True)
    document["incomplete_observations"] = tuple(reversed(document["incomplete_observations"]))
    with pytest.raises(ValidationError, match="incomplete observations"):
        DukascopyRegimeCoverageReportV1.model_validate(document)
    document = report.model_dump(exclude_computed_fields=True)
    document["incomplete_observation_count"] += 1
    with pytest.raises(ValidationError, match="incomplete observation count"):
        DukascopyRegimeCoverageReportV1.model_validate(document)
    document = report.model_dump(exclude_computed_fields=True)
    document["daily_observation_count"] += 1
    document["eligible_observation_count"] += 1
    with pytest.raises(ValidationError, match="differs from classifications"):
        DukascopyRegimeCoverageReportV1.model_validate(document)
    document = report.model_dump(exclude_computed_fields=True)
    document["warmup_observation_count"] += 1
    with pytest.raises(ValidationError, match="warm-up and classified"):
        DukascopyRegimeCoverageReportV1.model_validate(document)


def test_production_count_pin_remains_exact() -> None:
    assert EXPECTED_DERIVED_CALLBACK_COUNT == 280_870_803
