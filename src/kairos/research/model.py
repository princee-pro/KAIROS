"""Transparent synthetic candidates and nested train-only selection."""

from __future__ import annotations

from decimal import Decimal

from kairos.research.contracts import (
    CandidateSpecV1,
    FeatureRowV1,
    LabelDirection,
    PredictionV1,
    PreprocessorStateV1,
    ResearchSampleV1,
    WalkForwardConfigV1,
)
from kairos.research.preprocess import fit_standardizer, transform_row
from kairos.research.split import build_inner_folds, samples_for_indices


class CandidateError(ValueError):
    """Raised when a research candidate is missing inputs or sees unsafe data."""


def _probability(score: Decimal) -> Decimal:
    clamped = max(Decimal(-40), min(Decimal(40), score))
    return Decimal(1) / (Decimal(1) + (-clamped).exp())


def predict_candidate(
    candidate: CandidateSpecV1,
    rows: tuple[FeatureRowV1, ...],
    state: PreprocessorStateV1,
) -> tuple[PredictionV1, ...]:
    weights = {item.name: item.value for item in candidate.weights}
    predictions: list[PredictionV1] = []
    for row in rows:
        standardized = {item.name: item.value for item in transform_row(row, state)}
        missing = set(weights) - set(standardized)
        if missing:
            raise CandidateError(f"candidate references missing features: {sorted(missing)}")
        score = candidate.bias + sum(
            (weight * standardized[name] for name, weight in weights.items()), Decimal(0)
        )
        probability = _probability(score)
        if probability >= candidate.entry_probability:
            direction = LabelDirection.BUY
        elif probability <= Decimal(1) - candidate.entry_probability:
            direction = LabelDirection.SELL
        else:
            direction = LabelDirection.HOLD
        predictions.append(
            PredictionV1(
                row_id=row.row_id,
                row_index=row.row_index,
                candidate_id=candidate.candidate_id,
                decision_time=row.decision_time,
                evidence_event_id=row.evidence_event_id,
                probability_up=probability,
                direction=direction,
                regime=row.regime,
            )
        )
    return tuple(predictions)


def brier_score(
    predictions: tuple[PredictionV1, ...], samples: tuple[ResearchSampleV1, ...]
) -> Decimal:
    if not predictions:
        raise CandidateError("cannot score no predictions")
    targets = {item.feature.row_id: item.label.target_probability_up for item in samples}
    if any(item.row_id not in targets for item in predictions):
        raise CandidateError("prediction has no matching causal label")
    return sum(
        ((item.probability_up - targets[item.row_id]) ** 2 for item in predictions), Decimal(0)
    ) / Decimal(len(predictions))


def select_candidate_nested(
    outer_train: tuple[ResearchSampleV1, ...],
    candidates: tuple[CandidateSpecV1, ...],
    config: WalkForwardConfigV1,
) -> tuple[CandidateSpecV1, Decimal]:
    if not candidates:
        raise CandidateError("nested selection requires at least one candidate")
    if len({item.candidate_id for item in candidates}) != len(candidates):
        raise CandidateError("candidate identifiers must be unique")
    inner_folds = build_inner_folds(outer_train, config)
    scored: list[tuple[Decimal, str, CandidateSpecV1]] = []
    for candidate in candidates:
        fold_scores: list[Decimal] = []
        for fold in inner_folds:
            train = samples_for_indices(outer_train, fold.train_indices)
            validation = samples_for_indices(outer_train, fold.test_indices)
            if max(item.label.label_available_time for item in train) > fold.train_cutoff:
                raise CandidateError("inner training includes a label unavailable at its cutoff")
            state = fit_standardizer(tuple(item.feature for item in train))
            predictions = predict_candidate(
                candidate, tuple(item.feature for item in validation), state
            )
            fold_scores.append(brier_score(predictions, validation))
        mean_score = sum(fold_scores, Decimal(0)) / Decimal(len(fold_scores))
        scored.append((mean_score, candidate.candidate_id, candidate))
    selected_score, _, selected = min(scored, key=lambda item: (item[0], item[1]))
    return selected, selected_score
