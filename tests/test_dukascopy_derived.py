"""Quarantined Dukascopy logical-lineage tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from pydantic import ValidationError

from kairos.data.dukascopy_batch import (
    DukascopyBatchFindingCode,
    DukascopyBatchManifestV1,
    DukascopyBatchPartitionV1,
    build_dukascopy_acquisition_plan,
    write_dukascopy_acquisition_plan,
)
from kairos.data.dukascopy_derived import (
    APPROVED_FROM_UTC,
    APPROVED_TO_EXCLUSIVE_UTC,
    DEVELOPMENT_TO_EXCLUSIVE_UTC,
    EXPECTED_DEVELOPMENT_PARTITIONS,
    EXPECTED_HOLDOUT_PARTITIONS,
    EXPECTED_INCLUDED_PARTITIONS,
    EXPECTED_PRE_HOLDOUT_PARTITIONS,
    HOLDOUT_FROM_UTC,
    DukascopyDerivedLineageInputError,
    DukascopyDerivedLineagePlanV1,
    DukascopyDerivedPartitionAction,
    DukascopyDerivedPartitionLineageV1,
    DukascopyPartitionResearchRole,
    DukascopyQuarantineTransformV1,
    DukascopySourceIntegrityState,
    build_dukascopy_derived_lineage_plan,
    load_dukascopy_derived_lineage_plan,
    write_dukascopy_derived_lineage_plan,
)
from kairos.data.dukascopy_jforex import DukascopyPilotFindingSeverity
from kairos.data.dukascopy_quarantine import (
    DukascopyAnomalyObservationKind,
    DukascopyAnomalyObservationV1,
    DukascopyBatchQuarantineReportV1,
    DukascopyKnownAnomalyFindingV1,
    DukascopyKnownAnomalyRegistryV1,
    DukascopyKnownAnomalyV1,
    DukascopyQuarantineInputError,
    load_dukascopy_quarantine_report,
)
from kairos.data.manifest import sha256_file

RUN_ID = UUID("a050ef31-1133-4afe-b833-aecfc0cb6a1a")
ANOMALY_ID = "dukascopy-eurusd-test-source-quote-anomaly"
ANOMALY_INDEX = 509


def _write_json(path: Path, model, *, computed: bool = False) -> None:
    path.write_text(
        model.model_dump_json(indent=2, exclude_computed_fields=not computed) + "\n",
        encoding="utf-8",
    )


def _write_lineage_fixture(
    tmp_path: Path,
) -> tuple[Path, Path, Path, DukascopyBatchQuarantineReportV1]:
    batch_directory = tmp_path / "batch"
    partition_root = batch_directory / "partitions"
    partition_root.mkdir(parents=True)
    plan = build_dukascopy_acquisition_plan(
        APPROVED_FROM_UTC,
        APPROVED_TO_EXCLUSIVE_UTC,
    )
    plan_path = batch_directory / "acquisition-plan.json"
    plan_file_sha256 = write_dukascopy_acquisition_plan(plan_path, plan)
    summaries: list[DukascopyBatchPartitionV1] = []
    for partition in plan.partitions:
        partition_directory = partition_root / partition.partition_id
        partition_directory.mkdir()
        ticks_path = partition_directory / "ticks.csv.gz"
        ticks_path.write_bytes(f"ticks:{partition.partition_id}\n".encode())
        manifest_path = partition_directory / "partition-manifest.json"
        manifest_path.write_bytes(f"manifest:{partition.partition_id}\n".encode())
        callback_count = 5 if partition.partition_index == ANOMALY_INDEX else 1
        event_time = partition.requested_from_utc + timedelta(seconds=1)
        summaries.append(
            DukascopyBatchPartitionV1(
                partition_index=partition.partition_index,
                partition_id=partition.partition_id,
                ticks_path=f"partitions/{partition.partition_id}/ticks.csv.gz",
                manifest_path=f"partitions/{partition.partition_id}/partition-manifest.json",
                ticks_size_bytes=ticks_path.stat().st_size,
                ticks_sha256=sha256_file(ticks_path),
                partition_manifest_sha256=sha256_file(manifest_path),
                callback_count=callback_count,
                first_event_time_utc=event_time,
                last_event_time_utc=event_time,
                all_data_loaded=True,
            )
        )
    acquired = datetime(2026, 7, 31, 9, 21, tzinfo=UTC)
    batch = DukascopyBatchManifestV1(
        schema_version="dukascopy_jforex_batch.v1",
        source="dukascopy-jforex-history",
        instrument="EUR/USD",
        batch_run_id=RUN_ID,
        plan_file="acquisition-plan.json",
        plan_file_sha256=plan_file_sha256,
        requested_from_utc=plan.requested_from_utc,
        requested_to_exclusive_utc=plan.requested_to_exclusive_utc,
        partition_days=7,
        compression="GZIP",
        acquisition_started_utc=acquired,
        acquisition_finished_utc=acquired + timedelta(hours=1),
        jforex_version="4.8-test",
        jforex_api_version="4.8-test",
        all_partitions_loaded=True,
        partition_count=len(summaries),
        total_callback_count=sum(item.callback_count for item in summaries),
        partitions=tuple(summaries),
    )
    batch_manifest_path = batch_directory / "batch-manifest.json"
    _write_json(batch_manifest_path, batch)

    anomaly_summary = summaries[ANOMALY_INDEX]
    quarantine_from = datetime(2024, 10, 9, 23, 5, tzinfo=UTC)
    quarantine_to = datetime(2024, 10, 10, 1, 0, 0, 55_000, tzinfo=UTC)
    csv_sha256 = "c" * 64
    observations = tuple(
        DukascopyAnomalyObservationV1(
            batch_run_id=UUID(f"00000000-0000-0000-0000-{index:012d}"),
            kind=kind,
            callback_count=anomaly_summary.callback_count,
            ticks_sha256=anomaly_summary.ticks_sha256,
            csv_sha256=csv_sha256,
            evidence_container_sha256=str(index) * 64,
            cache_purge_evidence_sha256="4" * 64
            if kind is DukascopyAnomalyObservationKind.TARGETED_REPEAT_AFTER_CACHE_PURGE
            else None,
        )
        for index, kind in enumerate(
            (
                DukascopyAnomalyObservationKind.FULL_BATCH,
                DukascopyAnomalyObservationKind.TARGETED_REPEAT,
                DukascopyAnomalyObservationKind.TARGETED_REPEAT_AFTER_CACHE_PURGE,
            ),
            start=1,
        )
    )
    registry = DukascopyKnownAnomalyRegistryV1(
        reviewed_at_utc=datetime(2026, 7, 31, 16, 15, tzinfo=UTC),
        entries=(
            DukascopyKnownAnomalyV1(
                anomaly_id=ANOMALY_ID,
                approved_plan_contract_sha256=plan.plan_contract_sha256,
                partition_id=anomaly_summary.partition_id,
                partition_requested_from_utc=plan.partitions[ANOMALY_INDEX].requested_from_utc,
                partition_requested_to_exclusive_utc=plan.partitions[
                    ANOMALY_INDEX
                ].requested_to_exclusive_utc,
                partition_ticks_size_bytes=anomaly_summary.ticks_size_bytes,
                partition_ticks_sha256=anomaly_summary.ticks_sha256,
                partition_csv_sha256=csv_sha256,
                partition_callback_count=anomaly_summary.callback_count,
                quarantine_from_utc=quarantine_from,
                quarantine_to_exclusive_utc=quarantine_to,
                first_invalid_event_time_utc=quarantine_from,
                last_invalid_event_time_utc=quarantine_to - timedelta(milliseconds=1),
                first_post_quarantine_event_time_utc=quarantine_to,
                invalid_unique_row_count=2,
                expected_report_findings=(
                    DukascopyKnownAnomalyFindingV1(
                        code=DukascopyBatchFindingCode.CROSSED_QUOTE,
                        severity=DukascopyPilotFindingSeverity.BLOCK,
                        count=1,
                    ),
                    DukascopyKnownAnomalyFindingV1(
                        code=DukascopyBatchFindingCode.NON_POSITIVE_VALUE,
                        severity=DukascopyPilotFindingSeverity.BLOCK,
                        count=2,
                    ),
                ),
                observations=observations,
                rationale="Three deterministic fixture observations reproduce the anomaly.",
            ),
        ),
    )
    registry_path = tmp_path / "registry.json"
    _write_json(registry_path, registry)
    report = DukascopyBatchQuarantineReportV1(
        batch_directory=str(batch_directory),
        batch_run_id=RUN_ID,
        batch_manifest_sha256=sha256_file(batch_manifest_path),
        validation_report_sha256="d" * 64,
        registry_contract_sha256=registry.registry_contract_sha256,
        anomaly_id=ANOMALY_ID,
        partition_id=anomaly_summary.partition_id,
        partition_ticks_sha256=anomaly_summary.ticks_sha256,
        raw_batch_passed=False,
        observation_count=3,
        quarantine_from_utc=quarantine_from,
        quarantine_to_exclusive_utc=quarantine_to,
        quarantined_row_count=2,
        invalid_unique_row_count=2,
        remaining_callback_count=batch.total_callback_count - 2,
        findings=(),
    )
    report_path = tmp_path / "adjudication.json"
    _write_json(report_path, report, computed=True)
    return batch_directory, report_path, registry_path, report


def test_load_quarantine_report_verifies_serialized_computed_results(tmp_path: Path) -> None:
    _, report_path, _, report = _write_lineage_fixture(tmp_path)

    loaded = load_dukascopy_quarantine_report(report_path)

    assert loaded == report
    assert loaded.adjudication_passed
    assert loaded.derived_quarantine_authorized


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        (
            "adjudication_passed",
            False,
            "does not match the independently recomputed result",
        ),
        ("derived_quarantine_authorized", "true", "must be a JSON boolean"),
        ("unexpected", True, "Extra inputs are not permitted"),
    ],
)
def test_load_quarantine_report_rejects_forged_or_extra_fields(
    tmp_path: Path,
    field: str,
    value: object,
    message: str,
) -> None:
    _, report_path, _, _ = _write_lineage_fixture(tmp_path)
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    payload[field] = value
    report_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(DukascopyQuarantineInputError, match=message):
        load_dukascopy_quarantine_report(report_path)


def test_build_lineage_excludes_anomaly_and_never_includes_holdout(tmp_path: Path) -> None:
    batch_directory, report_path, registry_path, _ = _write_lineage_fixture(tmp_path)

    plan = build_dukascopy_derived_lineage_plan(
        batch_directory,
        report_path,
        registry_path,
    )

    assert plan.source_partition_count == 574
    assert plan.included_partition_count == EXPECTED_INCLUDED_PARTITIONS
    assert plan.sealed_holdout_partition_count == EXPECTED_HOLDOUT_PARTITIONS
    assert len(plan.partitions) == EXPECTED_INCLUDED_PARTITIONS
    assert plan.partitions[-1].requested_to_exclusive_utc == HOLDOUT_FROM_UTC
    assert all(item.requested_from_utc < HOLDOUT_FROM_UTC for item in plan.partitions)
    assert (
        sum(
            item.research_role is DukascopyPartitionResearchRole.DEVELOPMENT
            for item in plan.partitions
        )
        == EXPECTED_DEVELOPMENT_PARTITIONS
    )
    assert (
        sum(
            item.research_role is DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION
            for item in plan.partitions
        )
        == EXPECTED_PRE_HOLDOUT_PARTITIONS
    )
    transformed = tuple(
        item
        for item in plan.partitions
        if item.action is DukascopyDerivedPartitionAction.EXCLUDE_HALF_OPEN_INTERVAL
    )
    assert len(transformed) == 1
    assert transformed[0].partition_index == ANOMALY_INDEX
    assert transformed[0].source_integrity_state is (
        DukascopySourceIntegrityState.TICKS_SHA256_VERIFIED
    )
    assert transformed[0].source_callback_count == 5
    assert transformed[0].derived_callback_count == 3
    assert plan.included_source_callback_count == 526
    assert plan.derived_callback_count == 524
    assert not plan.performance_research_ready
    assert plan.materialization_state == "NOT_MATERIALIZED"
    assert len(plan.lineage_contract_sha256) == 64


def test_lineage_output_is_create_once_and_loadable(tmp_path: Path) -> None:
    batch_directory, report_path, registry_path, _ = _write_lineage_fixture(tmp_path)
    plan = build_dukascopy_derived_lineage_plan(
        batch_directory,
        report_path,
        registry_path,
    )
    output = tmp_path / "lineage" / "plan.json"

    digest = write_dukascopy_derived_lineage_plan(output, plan)

    assert digest == sha256_file(output)
    assert load_dukascopy_derived_lineage_plan(output) == plan
    with pytest.raises(DukascopyDerivedLineageInputError, match="cannot create lineage plan"):
        write_dukascopy_derived_lineage_plan(output, plan)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("batch_path", "batch directory differs"),
        ("registry", "registry contract differs"),
        ("ticks", "tick SHA-256 changed"),
        ("manifest", "manifest hash changed"),
        ("missing_ticks", "source ticks are missing"),
        ("missing_manifest", "source partition manifest is missing"),
    ],
)
def test_lineage_builder_fails_closed_on_evidence_changes(
    tmp_path: Path,
    mutation: str,
    message: str,
) -> None:
    batch_directory, report_path, registry_path, _ = _write_lineage_fixture(tmp_path)
    anomaly_directory = batch_directory / "partitions" / ("p00509_20241007_20241014")
    if mutation == "batch_path":
        payload = json.loads(report_path.read_text(encoding="utf-8"))
        payload["batch_directory"] = str(tmp_path / "different")
        report_path.write_text(json.dumps(payload), encoding="utf-8")
    elif mutation == "registry":
        payload = json.loads(registry_path.read_text(encoding="utf-8"))
        payload["reviewed_at_utc"] = "2026-08-01T00:00:00Z"
        registry_path.write_text(json.dumps(payload), encoding="utf-8")
    elif mutation == "ticks":
        ticks_path = anomaly_directory / "ticks.csv.gz"
        original = ticks_path.read_bytes()
        ticks_path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
    elif mutation == "manifest":
        (anomaly_directory / "partition-manifest.json").write_bytes(b"changed")
    elif mutation == "missing_ticks":
        (batch_directory / "partitions" / "p00000_20150105_20150112" / "ticks.csv.gz").unlink()
    else:
        (
            batch_directory / "partitions" / "p00000_20150105_20150112" / "partition-manifest.json"
        ).unlink()

    with pytest.raises(DukascopyDerivedLineageInputError, match=message):
        build_dukascopy_derived_lineage_plan(
            batch_directory,
            report_path,
            registry_path,
        )


def test_lineage_contract_rejects_changed_holdout_boundary(tmp_path: Path) -> None:
    batch_directory, report_path, registry_path, _ = _write_lineage_fixture(tmp_path)
    plan = build_dukascopy_derived_lineage_plan(
        batch_directory,
        report_path,
        registry_path,
    )
    payload = plan.model_dump(mode="json", exclude_computed_fields=True)
    payload["holdout_from_utc"] = DEVELOPMENT_TO_EXCLUSIVE_UTC.isoformat()

    with pytest.raises(
        ValidationError, match="approved development and holdout boundaries changed"
    ):
        DukascopyDerivedLineagePlanV1.model_validate(payload)


def test_partition_and_transform_contracts_reject_inconsistent_state(
    tmp_path: Path,
) -> None:
    batch_directory, report_path, registry_path, _ = _write_lineage_fixture(tmp_path)
    plan = build_dukascopy_derived_lineage_plan(
        batch_directory,
        report_path,
        registry_path,
    )
    pass_through = plan.partitions[0]
    quarantined = plan.partitions[ANOMALY_INDEX]
    invalid_contracts: tuple[tuple[object, str], ...] = (
        (
            pass_through.model_copy(update={"partition_id": "p00000_20150105_20150113"}),
            "partition_id must be",
        ),
        (
            pass_through.model_copy(update={"derived_callback_count": 0}),
            "pass-through partition callback counts must match",
        ),
        (
            quarantined.model_copy(
                update={"derived_callback_count": quarantined.source_callback_count}
            ),
            "quarantined partition must exclude at least one callback",
        ),
        (
            plan.quarantine_transform.model_copy(
                update={
                    "quarantine_to_exclusive_utc": (plan.quarantine_transform.quarantine_from_utc)
                }
            ),
            "quarantine interval must be positive",
        ),
    )

    for contract, message in invalid_contracts:
        with pytest.raises(ValueError, match=message):
            if isinstance(contract, DukascopyDerivedPartitionLineageV1):
                contract.validate_partition()
            else:
                assert isinstance(contract, DukascopyQuarantineTransformV1)
                contract.validate_interval()


def test_lineage_contract_rejects_every_aggregate_inconsistency(tmp_path: Path) -> None:
    batch_directory, report_path, registry_path, _ = _write_lineage_fixture(tmp_path)
    plan = build_dukascopy_derived_lineage_plan(
        batch_directory,
        report_path,
        registry_path,
    )

    def replace_partition(
        index: int,
        **changes: object,
    ) -> DukascopyDerivedLineagePlanV1:
        partitions = list(plan.partitions)
        partitions[index] = partitions[index].model_copy(update=changes)
        return plan.model_copy(update={"partitions": tuple(partitions)})

    swapped_indexes = list(plan.partitions)
    swapped_indexes[0], swapped_indexes[1] = swapped_indexes[1], swapped_indexes[0]
    swapped_roles = list(plan.partitions)
    swapped_roles[0] = swapped_roles[0].model_copy(
        update={"research_role": DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION}
    )
    swapped_roles[EXPECTED_DEVELOPMENT_PARTITIONS] = swapped_roles[
        EXPECTED_DEVELOPMENT_PARTITIONS
    ].model_copy(update={"research_role": DukascopyPartitionResearchRole.DEVELOPMENT})
    no_transform = replace_partition(
        ANOMALY_INDEX,
        action=DukascopyDerivedPartitionAction.PASS_THROUGH,
    )
    invalid_plans = (
        (
            plan.model_copy(update={"source_partition_count": 573}),
            "approved partition counts changed",
        ),
        (
            plan.model_copy(update={"partitions": plan.partitions[:-1]}),
            "included_partition_count must match lineage entries",
        ),
        (
            plan.model_copy(update={"partitions": tuple(swapped_indexes)}),
            "included lineage must be contiguous",
        ),
        (
            replace_partition(
                0,
                requested_from_utc=plan.partitions[0].requested_from_utc
                + timedelta(milliseconds=1),
            ),
            "does not begin at the approved start",
        ),
        (
            replace_partition(
                EXPECTED_INCLUDED_PARTITIONS - 1,
                requested_to_exclusive_utc=HOLDOUT_FROM_UTC - timedelta(milliseconds=1),
            ),
            "must end exactly at the sealed holdout",
        ),
        (
            replace_partition(
                1,
                requested_from_utc=plan.partitions[1].requested_from_utc
                + timedelta(milliseconds=1),
            ),
            "partitions must be exactly adjacent",
        ),
        (
            replace_partition(
                0,
                research_role=DukascopyPartitionResearchRole.PRE_HOLDOUT_VALIDATION,
            ),
            "research-role partition counts changed",
        ),
        (
            plan.model_copy(update={"partitions": tuple(swapped_roles)}),
            "research role does not match its interval",
        ),
        (no_transform, "exactly the approved quarantine transform"),
        (
            replace_partition(
                ANOMALY_INDEX,
                source_integrity_state=(DukascopySourceIntegrityState.MANIFEST_AND_SIZE_VERIFIED),
            ),
            "quarantined partition ticks must be SHA-256 verified",
        ),
        (
            replace_partition(
                ANOMALY_INDEX,
                derived_callback_count=(plan.partitions[ANOMALY_INDEX].source_callback_count - 1),
            ),
            "exclusion count differs",
        ),
        (
            plan.model_copy(
                update={"included_source_callback_count": (plan.included_source_callback_count + 1)}
            ),
            "included source callback total is inconsistent",
        ),
        (
            plan.model_copy(update={"derived_callback_count": plan.derived_callback_count + 1}),
            "derived callback total is inconsistent",
        ),
        (
            plan.model_copy(
                update={
                    "source_batch_after_quarantine_callback_count": (
                        plan.source_batch_after_quarantine_callback_count + 1
                    )
                }
            ),
            "full-batch quarantine callback total is inconsistent",
        ),
    )

    for invalid, message in invalid_plans:
        with pytest.raises(ValueError, match=message):
            invalid.validate_lineage()


def test_lineage_loaders_fail_closed_on_invalid_json_shapes(tmp_path: Path) -> None:
    batch_directory, report_path, registry_path, report = _write_lineage_fixture(tmp_path)
    payload = report.model_dump(mode="json", exclude_computed_fields=True)
    report_path.write_text(json.dumps(payload), encoding="utf-8")
    assert load_dukascopy_quarantine_report(report_path) == report

    report_path.write_text("[]", encoding="utf-8")
    with pytest.raises(DukascopyQuarantineInputError, match="root must be a JSON object"):
        load_dukascopy_quarantine_report(report_path)
    with pytest.raises(DukascopyDerivedLineageInputError, match="invalid quarantine"):
        build_dukascopy_derived_lineage_plan(
            batch_directory,
            report_path,
            registry_path,
        )
    with pytest.raises(DukascopyDerivedLineageInputError, match="invalid derived lineage plan"):
        load_dukascopy_derived_lineage_plan(tmp_path / "missing.json")
