"""Calibration and regime diagnostics for out-of-sample predictions."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from kairos.research.contracts import (
    CalibrationBinV1,
    CalibrationReportV1,
    MarketRegime,
    PredictionV1,
    RegimeMetricV1,
    ResearchSampleV1,
)


class DiagnosticError(ValueError):
    """Raised when predictions and labels cannot be reconciled."""


def _targets(samples: tuple[ResearchSampleV1, ...]) -> dict[UUID, Decimal]:
    return {item.feature.row_id: item.label.target_probability_up for item in samples}


def calibration_report(
    predictions: tuple[PredictionV1, ...],
    samples: tuple[ResearchSampleV1, ...],
    bin_count: int,
) -> CalibrationReportV1:
    if not predictions:
        raise DiagnosticError("calibration requires predictions")
    if bin_count < 2:
        raise DiagnosticError("calibration requires at least two bins")
    targets = _targets(samples)
    if any(item.row_id not in targets for item in predictions):
        raise DiagnosticError("calibration prediction has no matching label")
    width = Decimal(1) / Decimal(bin_count)
    bins: list[CalibrationBinV1] = []
    ece = Decimal(0)
    for index in range(bin_count):
        lower = Decimal(index) * width
        upper = Decimal(index + 1) * width
        selected = tuple(
            item
            for item in predictions
            if item.probability_up >= lower
            and (item.probability_up < upper or index == bin_count - 1)
        )
        if not selected:
            bins.append(CalibrationBinV1(lower=lower, upper=upper, count=0))
            continue
        mean_probability = sum((item.probability_up for item in selected), Decimal(0)) / Decimal(
            len(selected)
        )
        frequency = sum((targets[item.row_id] for item in selected), Decimal(0)) / Decimal(
            len(selected)
        )
        ece += (
            abs(mean_probability - frequency) * Decimal(len(selected)) / Decimal(len(predictions))
        )
        bins.append(
            CalibrationBinV1(
                lower=lower,
                upper=upper,
                count=len(selected),
                mean_probability=mean_probability,
                empirical_frequency=frequency,
            )
        )
    brier = sum(
        ((item.probability_up - targets[item.row_id]) ** 2 for item in predictions), Decimal(0)
    ) / Decimal(len(predictions))
    return CalibrationReportV1(
        observation_count=len(predictions),
        brier_score=brier,
        expected_calibration_error=ece,
        bins=tuple(bins),
    )


def regime_metrics(
    predictions: tuple[PredictionV1, ...], samples: tuple[ResearchSampleV1, ...]
) -> tuple[RegimeMetricV1, ...]:
    targets = _targets(samples)
    result: list[RegimeMetricV1] = []
    for regime in MarketRegime:
        selected = tuple(item for item in predictions if item.regime is regime)
        if not selected:
            result.append(RegimeMetricV1(regime=regime, observation_count=0))
            continue
        count = Decimal(len(selected))
        result.append(
            RegimeMetricV1(
                regime=regime,
                observation_count=len(selected),
                mean_probability_up=sum((item.probability_up for item in selected), Decimal(0))
                / count,
                observed_up_frequency=sum((targets[item.row_id] for item in selected), Decimal(0))
                / count,
            )
        )
    return tuple(result)
