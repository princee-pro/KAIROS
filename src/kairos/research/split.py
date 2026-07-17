"""Purged, embargoed chronological folds with an untouched final holdout."""

from __future__ import annotations

from kairos.research.contracts import ResearchSampleV1, WalkForwardConfigV1, WalkForwardFoldV1


class SplitError(ValueError):
    """Raised when safe chronological folds cannot be created."""


def reserve_holdout(
    samples: tuple[ResearchSampleV1, ...], config: WalkForwardConfigV1
) -> tuple[tuple[ResearchSampleV1, ...], tuple[ResearchSampleV1, ...]]:
    ordered = tuple(sorted(samples, key=lambda item: item.feature.row_index))
    if len({item.feature.row_index for item in ordered}) != len(ordered):
        raise SplitError("sample row indices must be unique")
    minimum = (
        config.initial_train_size
        + config.purge_size
        + config.embargo_size
        + config.test_size
        + config.holdout_size
    )
    if len(ordered) < minimum:
        raise SplitError(f"at least {minimum} samples are required for one safe fold and holdout")
    return ordered[: -config.holdout_size], ordered[-config.holdout_size :]


def build_walk_forward_folds(
    development: tuple[ResearchSampleV1, ...], config: WalkForwardConfigV1
) -> tuple[WalkForwardFoldV1, ...]:
    ordered = tuple(sorted(development, key=lambda item: item.feature.row_index))
    gap = config.purge_size + config.embargo_size
    test_start = config.initial_train_size + gap
    folds: list[WalkForwardFoldV1] = []
    while test_start + config.test_size <= len(ordered):
        test = ordered[test_start : test_start + config.test_size]
        first_test = test[0]
        positional_train_end = test_start - gap
        candidates = ordered[:positional_train_end]
        train = tuple(
            sample
            for sample in candidates
            if sample.label.exit_index < first_test.feature.row_index
            and sample.label.label_available_time < first_test.feature.decision_time
        )
        if len(train) < config.initial_train_size:
            raise SplitError("purging label overlap left too few training observations")
        folds.append(
            WalkForwardFoldV1(
                fold_number=len(folds),
                train_indices=tuple(item.feature.row_index for item in train),
                test_indices=tuple(item.feature.row_index for item in test),
                train_cutoff=max(item.label.label_available_time for item in train),
                test_started_at=first_test.feature.decision_time,
                test_ended_at=test[-1].label.label_available_time,
                purge_size=config.purge_size,
                embargo_size=config.embargo_size,
            )
        )
        test_start += config.step_size
    if not folds:
        raise SplitError("walk-forward configuration produced no development folds")
    return tuple(folds)


def build_inner_folds(
    samples: tuple[ResearchSampleV1, ...], config: WalkForwardConfigV1
) -> tuple[WalkForwardFoldV1, ...]:
    ordered = tuple(sorted(samples, key=lambda item: item.feature.row_index))
    gap = config.purge_size + config.embargo_size
    remaining = len(ordered) - config.inner_min_train_size - gap
    if remaining < 1:
        raise SplitError("outer training block is too small for nested selection")
    inner_test_size = max(1, min(config.test_size, remaining // 2 or 1))
    inner_config = config.model_copy(
        update={
            "initial_train_size": config.inner_min_train_size,
            "test_size": inner_test_size,
            "step_size": inner_test_size,
            "holdout_size": 1,
        }
    )
    return build_walk_forward_folds(ordered, inner_config)


def samples_for_indices(
    samples: tuple[ResearchSampleV1, ...], indices: tuple[int, ...]
) -> tuple[ResearchSampleV1, ...]:
    wanted = set(indices)
    selected = tuple(item for item in samples if item.feature.row_index in wanted)
    if len(selected) != len(indices):
        raise SplitError("fold references unknown or duplicate sample indices")
    return selected
