"""Deterministic train-only feature standardization."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal

from kairos.research.contracts import (
    FeatureRowV1,
    FeatureStatisticV1,
    NamedValueV1,
    PreprocessorStateV1,
)


class PreprocessingError(ValueError):
    """Raised when preprocessing identity or feature shape is unsafe."""


def fit_standardizer(rows: tuple[FeatureRowV1, ...]) -> PreprocessorStateV1:
    if not rows:
        raise PreprocessingError("cannot fit preprocessing on no rows")
    if len({row.row_id for row in rows}) != len(rows):
        raise PreprocessingError("preprocessing rows must be unique")
    names = tuple(item.name for item in rows[0].values)
    if any(tuple(item.name for item in row.values) != names for row in rows):
        raise PreprocessingError("all preprocessing rows must share the same feature schema")
    statistics: list[FeatureStatisticV1] = []
    for position, name in enumerate(names):
        values = tuple(row.values[position].value for row in rows)
        mean = sum(values, Decimal(0)) / Decimal(len(values))
        variance = sum(((value - mean) ** 2 for value in values), Decimal(0)) / Decimal(len(values))
        scale = variance.sqrt() if variance > 0 else Decimal(1)
        statistics.append(FeatureStatisticV1(name=name, mean=mean, scale=scale))
    document = [row.model_dump(mode="json", exclude_computed_fields=True) for row in rows]
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
    return PreprocessorStateV1(
        statistics=tuple(statistics),
        fitted_row_ids=tuple(row.row_id for row in rows),
        fitted_through=max(row.decision_time for row in rows),
        training_sha256=hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
    )


def transform_row(row: FeatureRowV1, state: PreprocessorStateV1) -> tuple[NamedValueV1, ...]:
    source = {item.name: item.value for item in row.values}
    expected = tuple(item.name for item in state.statistics)
    if tuple(sorted(source)) != expected:
        raise PreprocessingError("feature row does not match fitted preprocessing schema")
    return tuple(
        NamedValueV1(name=item.name, value=(source[item.name] - item.mean) / item.scale)
        for item in state.statistics
    )
