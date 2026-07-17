"""Trial-chain and holdout write-once tests."""

from datetime import UTC, datetime, timedelta

import pytest

from kairos.research import (
    AuditError,
    DatasetKind,
    HoldoutLedger,
    HoldoutStatus,
    TrialIdentityV1,
    TrialRegistry,
)


def _identity(marker: str) -> TrialIdentityV1:
    return TrialIdentityV1(
        dataset_manifest_sha256=marker * 64,
        dataset_kind=DatasetKind.SYNTHETIC,
        feature_config_sha256="1" * 64,
        label_config_sha256="2" * 64,
        walk_forward_config_sha256="3" * 64,
        simulation_config_sha256s=("4" * 64, "5" * 64),
        code_version="0.4.0",
        random_seed=7,
        fold_sha256s=("6" * 64,),
        candidate_sha256s=("7" * 64,),
        metrics_sha256="8" * 64,
    )


def test_trial_registry_is_append_only_verified_and_unique(tmp_path) -> None:
    path = tmp_path / "trials.jsonl"
    registry = TrialRegistry(path)
    now = datetime(2026, 7, 17, 12, 0, tzinfo=UTC)
    first = registry.append(_identity("a"), now)
    second = registry.append(_identity("b"), now + timedelta(seconds=1))
    assert first.sequence == 1
    assert second.previous_record_sha256 == first.record_sha256
    assert registry.read_verified() == (first, second)
    with pytest.raises(AuditError, match="duplicate"):
        registry.append(_identity("a"), now + timedelta(seconds=2))


def test_trial_registry_detects_tampering(tmp_path) -> None:
    path = tmp_path / "trials.jsonl"
    registry = TrialRegistry(path)
    registry.append(_identity("a"), datetime(2026, 7, 17, tzinfo=UTC))
    path.write_text(path.read_text(encoding="utf-8").replace("0.4.0", "9.9.9"), encoding="utf-8")
    with pytest.raises(AuditError, match="hash"):
        registry.read_verified()


def test_holdout_can_be_sealed_and_opened_exactly_once(tmp_path) -> None:
    ledger = HoldoutLedger(tmp_path / "holdout.jsonl")
    sealed_at = datetime(2026, 7, 17, 12, 0, tzinfo=UTC)
    sealed = ledger.seal(
        dataset_manifest_sha256="a" * 64,
        holdout_indices=(38, 39, 40, 41),
        sealed_at=sealed_at,
    )
    assert sealed.status is HoldoutStatus.SEALED
    opened = ledger.open(
        purpose="independent final review", opened_at=sealed_at + timedelta(days=1)
    )
    assert opened.status is HoldoutStatus.OPENED
    assert len(ledger.read()) == 2
    with pytest.raises(AuditError, match="already been opened"):
        ledger.open(purpose="look again", opened_at=sealed_at + timedelta(days=2))
    with pytest.raises(AuditError, match="already sealed"):
        ledger.seal(
            dataset_manifest_sha256="a" * 64,
            holdout_indices=(38, 39, 40, 41),
            sealed_at=sealed_at,
        )


def test_holdout_requires_seal_and_valid_transition(tmp_path) -> None:
    ledger = HoldoutLedger(tmp_path / "missing.jsonl")
    with pytest.raises(AuditError, match="sealed before"):
        ledger.open(purpose="invalid", opened_at=datetime(2026, 7, 17, tzinfo=UTC))
