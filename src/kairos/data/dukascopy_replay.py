"""Fail-closed modeled replay adapter for validated Dukascopy JForex history."""

from __future__ import annotations

import csv
import hashlib
import json
from collections.abc import Iterator
from datetime import datetime, timedelta
from enum import StrEnum
from itertools import pairwise
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field, ValidationError, computed_field, model_validator

from kairos.contracts import HistoricalMarketQuoteV1, SourceStatus, StrictContract
from kairos.contracts.types import NonEmptyString, UtcDatetime
from kairos.data.dukascopy_jforex import (
    DukascopyPilotComparisonV1,
    DukascopyPilotManifestV1,
    DukascopyPilotRevisionStatus,
    validate_dukascopy_pilot,
)
from kairos.data.manifest import sha256_file

DUKASCOPY_HISTORICAL_EVENT_NAMESPACE = UUID("7e7fe41d-2068-56f5-a766-c5fb3a9668e8")


class DukascopyReplayGateError(ValueError):
    """Raised when private pilot evidence is not authorized for modeled offline replay."""


class DukascopyReplayScenarioName(StrEnum):
    LOWER_BOUND = "LOWER_BOUND"
    BASE = "BASE"
    ADVERSE = "ADVERSE"
    SEVERE = "SEVERE"


class DukascopyReplayScenarioV1(StrictContract):
    name: DukascopyReplayScenarioName
    modeled_receipt_delay_ms: int = Field(gt=0)
    modeled_processing_delay_ms: int = Field(ge=0)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_modeled_delay_ms(self) -> int:
        return self.modeled_receipt_delay_ms + self.modeled_processing_delay_ms


class DukascopyHistoricalReplayPolicyV1(StrictContract):
    schema_version: Literal["dukascopy_historical_replay_policy.v1"] = (
        "dukascopy_historical_replay_policy.v1"
    )
    scope: Literal["OFFLINE_RESEARCH_ONLY"] = "OFFLINE_RESEARCH_ONLY"
    timing_basis: Literal["MODELED_FROM_PROVIDER_EVENT_TIME"] = "MODELED_FROM_PROVIDER_EVENT_TIME"
    quote_presence_assumption: Literal["SIMULATION_ELIGIBLE_NOT_FILL_GUARANTEE"] = (
        "SIMULATION_ELIGIBLE_NOT_FILL_GUARANTEE"
    )
    source_health_assumption: Literal["VALIDATED_ACQUISITION_ONLY"] = "VALIDATED_ACQUISITION_ONLY"
    scenarios: tuple[DukascopyReplayScenarioV1, ...] = Field(min_length=4, max_length=4)
    notes: NonEmptyString

    @model_validator(mode="after")
    def validate_scenario_grid(self) -> DukascopyHistoricalReplayPolicyV1:
        expected = tuple(DukascopyReplayScenarioName)
        actual = tuple(scenario.name for scenario in self.scenarios)
        if actual != expected:
            raise ValueError(f"scenarios must appear exactly in this order: {expected}")
        totals = tuple(scenario.total_modeled_delay_ms for scenario in self.scenarios)
        if any(right <= left for left, right in pairwise(totals)):
            raise ValueError("total modeled delays must strictly increase across scenarios")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def policy_sha256(self) -> str:
        document = self.model_dump(
            mode="json",
            exclude={"policy_sha256"},
            exclude_computed_fields=True,
        )
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def scenario(self, name: DukascopyReplayScenarioName) -> DukascopyReplayScenarioV1:
        return next(item for item in self.scenarios if item.name is name)


STANDARD_DUKASCOPY_REPLAY_POLICY_V1 = DukascopyHistoricalReplayPolicyV1(
    scenarios=(
        DukascopyReplayScenarioV1(
            name=DukascopyReplayScenarioName.LOWER_BOUND,
            modeled_receipt_delay_ms=50,
            modeled_processing_delay_ms=5,
        ),
        DukascopyReplayScenarioV1(
            name=DukascopyReplayScenarioName.BASE,
            modeled_receipt_delay_ms=250,
            modeled_processing_delay_ms=10,
        ),
        DukascopyReplayScenarioV1(
            name=DukascopyReplayScenarioName.ADVERSE,
            modeled_receipt_delay_ms=1_000,
            modeled_processing_delay_ms=25,
        ),
        DukascopyReplayScenarioV1(
            name=DukascopyReplayScenarioName.SEVERE,
            modeled_receipt_delay_ms=5_000,
            modeled_processing_delay_ms=50,
        ),
    ),
    notes=(
        "Sensitivity grid, not a measurement of Dukascopy or network latency. Every candidate must "
        "survive every scenario plus separately modeled execution costs and latency."
    ),
)


class DukascopyPilotReplayGateV1(StrictContract):
    schema_version: Literal["dukascopy_pilot_replay_gate.v1"] = "dukascopy_pilot_replay_gate.v1"
    acquisition_run_id: UUID
    source_file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    raw_event_count: int = Field(gt=0)
    first_event_time: UtcDatetime
    last_event_time: UtcDatetime
    revision_status: Literal[
        DukascopyPilotRevisionStatus.BYTE_IDENTICAL,
        DukascopyPilotRevisionStatus.SEMANTICALLY_IDENTICAL,
    ]
    timing_policy_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    required_scenarios: tuple[DukascopyReplayScenarioName, ...] = Field(
        min_length=4,
        max_length=4,
    )
    acquisition_warnings: tuple[NonEmptyString, ...]
    timing_is_modeled_not_observed: Literal[True] = True
    pilot_replay_ready: Literal[True] = True
    performance_research_ready: Literal[False] = False
    performance_research_blockers: tuple[NonEmptyString, ...] = (
        "MULTI_YEAR_HISTORY_NOT_ACQUIRED",
        "PILOT_ONLY_NOT_PERFORMANCE_EVIDENCE",
    )


def _load_manifest(path: Path) -> DukascopyPilotManifestV1:
    try:
        return DukascopyPilotManifestV1.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        raise DukascopyReplayGateError(f"invalid acquisition manifest {path}: {exc}") from exc


def build_dukascopy_pilot_replay_gate(
    ticks_path: Path,
    manifest_path: Path,
    comparison: DukascopyPilotComparisonV1,
    *,
    policy: DukascopyHistoricalReplayPolicyV1 = STANDARD_DUKASCOPY_REPLAY_POLICY_V1,
) -> DukascopyPilotReplayGateV1:
    """Authorize one validated acquisition for modeled pilot replay only."""

    report = validate_dukascopy_pilot(ticks_path, manifest_path)
    manifest = _load_manifest(manifest_path)
    if not report.acquisition_passed:
        raise DukascopyReplayGateError("canonical acquisition failed individual validation")
    if not comparison.comparison_passed:
        raise DukascopyReplayGateError("dual-acquisition comparison did not pass")
    if comparison.revision_status not in {
        DukascopyPilotRevisionStatus.BYTE_IDENTICAL,
        DukascopyPilotRevisionStatus.SEMANTICALLY_IDENTICAL,
    }:
        raise DukascopyReplayGateError("historical revisions must be resolved before replay")

    if manifest.acquisition_run_id == comparison.left_acquisition_run_id:
        expected_sha256 = comparison.left_ticks_sha256
    elif manifest.acquisition_run_id == comparison.right_acquisition_run_id:
        expected_sha256 = comparison.right_ticks_sha256
    else:
        raise DukascopyReplayGateError("canonical acquisition is absent from the comparison")
    if report.ticks_sha256 != expected_sha256:
        raise DukascopyReplayGateError("canonical acquisition hash differs from the comparison")
    if report.first_event_time is None or report.last_event_time is None:
        raise DukascopyReplayGateError("canonical acquisition has no validated event range")

    warnings = tuple(sorted({finding.code.value for finding in report.findings}))
    return DukascopyPilotReplayGateV1(
        acquisition_run_id=manifest.acquisition_run_id,
        source_file_sha256=report.ticks_sha256,
        raw_event_count=report.row_count,
        first_event_time=report.first_event_time,
        last_event_time=report.last_event_time,
        revision_status=comparison.revision_status,
        timing_policy_sha256=policy.policy_sha256,
        required_scenarios=tuple(scenario.name for scenario in policy.scenarios),
        acquisition_warnings=warnings,
    )


def iter_dukascopy_historical_quotes(
    ticks_path: Path,
    gate: DukascopyPilotReplayGateV1,
    scenario_name: DukascopyReplayScenarioName,
    *,
    policy: DukascopyHistoricalReplayPolicyV1 = STANDARD_DUKASCOPY_REPLAY_POLICY_V1,
) -> Iterator[HistoricalMarketQuoteV1]:
    """Project immutable callbacks into one explicitly modeled availability scenario."""

    if policy.policy_sha256 != gate.timing_policy_sha256:
        raise DukascopyReplayGateError("timing policy hash differs from the replay gate")
    if scenario_name not in gate.required_scenarios:
        raise DukascopyReplayGateError("scenario is not required by the replay gate")
    try:
        actual_sha256 = sha256_file(ticks_path)
    except OSError as exc:
        raise DukascopyReplayGateError(f"cannot read canonical ticks file: {exc}") from exc
    if actual_sha256 != gate.source_file_sha256:
        raise DukascopyReplayGateError("canonical ticks changed after replay authorization")

    scenario = policy.scenario(scenario_name)
    policy_short = policy.policy_sha256[:12]
    source = (
        "dukascopy-jforex-history:modeled:"
        f"{policy_short}:{scenario_name.value.casefold().replace('_', '-')}"
    )
    row_count = 0
    with ticks_path.open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            row_count += 1
            callback_sequence = int(row["callback_sequence"])
            event_time = datetime.fromisoformat(row["event_time_utc"][:-1] + "+00:00")
            received_time = event_time + timedelta(milliseconds=scenario.modeled_receipt_delay_ms)
            available_time = received_time + timedelta(
                milliseconds=scenario.modeled_processing_delay_ms
            )
            raw_record_id = f"dukascopy:{gate.source_file_sha256}:{callback_sequence}"
            event_material = (
                f"{raw_record_id}:{gate.acquisition_run_id}:{policy.policy_sha256}:"
                f"{scenario_name.value}"
            )
            yield HistoricalMarketQuoteV1(
                event_id=uuid5(DUKASCOPY_HISTORICAL_EVENT_NAMESPACE, event_material),
                source=source,
                sequence_id=str(callback_sequence),
                event_time=event_time,
                received_time=received_time,
                available_time=available_time,
                raw_record_id=raw_record_id,
                instrument="EUR_USD",
                bid=row["bid"],
                ask=row["ask"],
                tradeable=True,
                source_status=SourceStatus.HEALTHY,
                acquisition_run_id=gate.acquisition_run_id,
                source_file_sha256=gate.source_file_sha256,
                timing_policy_sha256=policy.policy_sha256,
                modeled_receipt_delay_ms=scenario.modeled_receipt_delay_ms,
                modeled_processing_delay_ms=scenario.modeled_processing_delay_ms,
                bid_volume=row["bid_volume"],
                ask_volume=row["ask_volume"],
            )
    if row_count != gate.raw_event_count:
        raise DukascopyReplayGateError(
            f"adapted row count changed: expected {gate.raw_event_count}, got {row_count}"
        )
