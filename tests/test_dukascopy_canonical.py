"""Canonical Dukascopy source selection tests."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest

from kairos.data.dukascopy_canonical import (
    DukascopyCanonicalSelectionInputError,
    build_dukascopy_canonical_source_decision,
    canonical_decision_bytes,
    verify_dukascopy_canonical_source_decision,
    write_dukascopy_canonical_source_decision,
)

RUN_ID = UUID("a050ef31-1133-4afe-b833-aecfc0cb6a1a")
RIGHT_RUN_ID = "ea2f9510-7f20-4c6a-b3f7-c5c04c499685"


def _evidence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    lineage_path = tmp_path / "lineage.json"
    lineage_path.write_text("{}\n", encoding="utf-8")
    lineage = SimpleNamespace(
        source_batch_run_id=RUN_ID,
        source_partition_count=574,
        included_partition_count=522,
        sealed_holdout_partition_count=52,
        lineage_contract_sha256="a" * 64,
    )
    monkeypatch.setattr(
        "kairos.data.dukascopy_canonical.DukascopyDerivedLineagePlanV1.model_validate_json",
        lambda _: lineage,
    )
    partitions = [
        {
            "partition_index": index,
            "revision_status": "BYTE_IDENTICAL",
            "revised_key_rows": 0,
            "left_only_key_rows": 0,
            "right_only_key_rows": 0,
            "callback_sequence_mismatch_rows": 0,
        }
        for index in range(574)
    ]
    comparison = {
        "left_batch_run_id": str(RUN_ID),
        "right_batch_run_id": RIGHT_RUN_ID,
        "revision_status": "BYTE_IDENTICAL",
        "byte_identical_partitions": 574,
        "semantically_identical_partitions": 0,
        "revised_partitions": 0,
        "partitions": partitions,
        "findings": [],
        "comparison_passed": True,
        "revision_gate_passed": True,
    }
    comparison_path = tmp_path / "comparison.json"
    comparison_path.write_text(json.dumps(comparison), encoding="utf-8")
    return comparison_path, lineage_path


def test_selects_lineage_bound_left_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)

    decision = build_dukascopy_canonical_source_decision(comparison, lineage)

    assert decision.canonical_batch_run_id == RUN_ID
    assert str(decision.corroborating_batch_run_id) == RIGHT_RUN_ID
    assert decision.materialization_authorized
    assert not decision.performance_research_ready
    assert decision.holdout_action == "DO_NOT_READ_OR_MATERIALIZE"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("comparison_passed", False),
        ("revision_gate_passed", False),
        ("revision_status", "REVISION_DETECTED"),
        ("byte_identical_partitions", 573),
        ("semantically_identical_partitions", 1),
        ("revised_partitions", 1),
    ],
)
def test_rejects_imperfect_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, value: object
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    document = json.loads(comparison.read_text(encoding="utf-8"))
    document[field] = value
    comparison.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(DukascopyCanonicalSelectionInputError):
        build_dukascopy_canonical_source_decision(comparison, lineage)


def test_rejects_partition_level_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    document = json.loads(comparison.read_text(encoding="utf-8"))
    document["partitions"][17]["revision_status"] = "REVISION_DETECTED"
    comparison.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(DukascopyCanonicalSelectionInputError):
        build_dukascopy_canonical_source_decision(comparison, lineage)


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ("{not-json", "invalid comparison report"),
        ("[]", "expected object"),
    ],
)
def test_rejects_malformed_comparison_document(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    payload: str,
    message: str,
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    comparison.write_text(payload, encoding="utf-8")

    with pytest.raises(DukascopyCanonicalSelectionInputError, match=message):
        build_dukascopy_canonical_source_decision(comparison, lineage)


def test_rejects_unreadable_lineage_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison, _ = _evidence(tmp_path, monkeypatch)
    missing_lineage = tmp_path / "missing-lineage.json"

    with pytest.raises(
        DukascopyCanonicalSelectionInputError, match="invalid lineage plan"
    ):
        build_dukascopy_canonical_source_decision(comparison, missing_lineage)


def test_rejects_missing_partition_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    document = json.loads(comparison.read_text(encoding="utf-8"))
    document.pop("partitions")
    comparison.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(
        DukascopyCanonicalSelectionInputError, match="partition evidence is missing"
    ):
        build_dukascopy_canonical_source_decision(comparison, lineage)


def test_rejects_invalid_corroborating_run_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    document = json.loads(comparison.read_text(encoding="utf-8"))
    document["right_batch_run_id"] = "not-a-uuid"
    comparison.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(
        DukascopyCanonicalSelectionInputError, match="run IDs are invalid"
    ):
        build_dukascopy_canonical_source_decision(comparison, lineage)


def test_write_is_create_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    decision = build_dukascopy_canonical_source_decision(comparison, lineage)
    output = tmp_path / "decision.json"

    digest = write_dukascopy_canonical_source_decision(output, decision)
    assert len(digest) == 64
    assert output.read_bytes() == canonical_decision_bytes(decision)
    assert b"\r\n" not in output.read_bytes()
    with pytest.raises(DukascopyCanonicalSelectionInputError):
        write_dukascopy_canonical_source_decision(output, decision)


def test_verify_accepts_exact_canonical_lf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    decision = build_dukascopy_canonical_source_decision(comparison, lineage)
    output = tmp_path / "canonical-decision.json"
    canonical_bytes = canonical_decision_bytes(decision)
    output.write_bytes(canonical_bytes)

    serialization, digest = verify_dukascopy_canonical_source_decision(output, decision)

    assert serialization == "CANONICAL_LF"
    assert len(digest) == 64
    assert output.read_bytes() == canonical_bytes


def test_verify_accepts_exact_legacy_windows_crlf_without_rewrite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    decision = build_dukascopy_canonical_source_decision(comparison, lineage)
    output = tmp_path / "legacy-windows-decision.json"
    legacy_bytes = canonical_decision_bytes(decision).replace(b"\n", b"\r\n")
    output.write_bytes(legacy_bytes)

    serialization, digest = verify_dukascopy_canonical_source_decision(output, decision)

    assert serialization == "LEGACY_WINDOWS_CRLF_EQUIVALENT"
    assert len(digest) == 64
    assert output.read_bytes() == legacy_bytes


def test_verify_rejects_missing_decision_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    decision = build_dukascopy_canonical_source_decision(comparison, lineage)

    with pytest.raises(
        DukascopyCanonicalSelectionInputError, match="cannot read decision"
    ):
        verify_dukascopy_canonical_source_decision(tmp_path / "missing.json", decision)


def test_verify_rejects_noncanonical_whitespace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    decision = build_dukascopy_canonical_source_decision(comparison, lineage)
    output = tmp_path / "modified-decision.json"
    output.write_bytes(canonical_decision_bytes(decision) + b"\n")

    with pytest.raises(DukascopyCanonicalSelectionInputError):
        verify_dukascopy_canonical_source_decision(output, decision)


def test_verify_rejects_semantic_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison, lineage = _evidence(tmp_path, monkeypatch)
    decision = build_dukascopy_canonical_source_decision(comparison, lineage)
    output = tmp_path / "modified-decision.json"
    output.write_bytes(
        canonical_decision_bytes(decision).replace(
            b'"materialization_authorized": true',
            b'"materialization_authorized": false',
        )
    )

    with pytest.raises(DukascopyCanonicalSelectionInputError):
        verify_dukascopy_canonical_source_decision(output, decision)
