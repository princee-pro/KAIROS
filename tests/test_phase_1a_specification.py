from __future__ import annotations

import hashlib
import json
import unicodedata
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = REPOSITORY_ROOT / "policies/kairos-phase-1a-specification-manifest-v1.json"
DOCUMENT_PATH = REPOSITORY_ROOT / "docs/PHASE_1A_CAUSAL_RESEARCH_SPECIFICATION.md"
EXPECTED_CONTRACT_SHA256 = "20c61e8e526a64aa84c93987aadb6180674ab1587ae3c928c679b87b2e009855"
EXPECTED_MANIFEST_FILE_SHA256 = "3ad00fc5ef2755f96783e5bf55aeacc7ee7e4d2f292db18840ec9e92a145d215"
EXPECTED_DOCUMENT_SHA256 = "f232b716f9c27e13efa4c44393256e8de3627eabf5cfc0ebca95a03ab074f8c2"


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def test_phase_1a_specification_manifest_is_frozen_and_canonical() -> None:
    raw_manifest = MANIFEST_PATH.read_bytes()
    manifest = json.loads(raw_manifest)

    assert manifest["schema_version"] == "kairos_phase_1a_specification_manifest.v1"
    assert manifest["status"] == "FROZEN"
    assert manifest["research_scope"] == "CANONICAL_PRE_HOLDOUT_PERFORMANCE_RESEARCH_ONLY"
    assert manifest["dataset_scope"]["final_holdout"]["in_scope"] is False
    assert manifest["dataset_scope"]["final_holdout"]["status"] == "SEALED"
    assert manifest["foundation"]["holdout_action"] == "DO_NOT_READ_OR_MATERIALIZE"
    assert manifest["foundation"]["negative_authorities"] == {
        "broker_connectivity_authorized": False,
        "capital_deployment_authorized": False,
        "execution_authorized": False,
        "final_holdout_open_authorized": False,
        "live_trading_authorized": False,
        "model_promotion_authorized": False,
        "predictive_value_established": False,
        "profitable_strategy_established": False,
    }
    assert manifest["clock_contract"]["source_clocks"] == [
        "event_time",
        "available_time",
        "ingested_time",
    ]
    assert manifest["clock_contract"]["decision_clock"] == "decision_time"
    assert manifest["execution_randomness"]["adverse_and_stress_common_seed_count"] == 256
    assert "MAX_CALIBRATION_GAP" in manifest["metrics"]["secondary"]
    assert manifest["statistical_gate"]["maximum_development_hypothesis_count"] == 500
    stress_roles = manifest["stress_policy"]["evaluation_roles"]
    assert stress_roles["DEVELOPMENT_OUTER_OOS_ONLY"] == ["CALENDAR_EARLY_MIDDLE_LATE"]
    development_and_pre_holdout = stress_roles["DEVELOPMENT_OUTER_OOS_AND_PRE_HOLDOUT_VALIDATION"]
    assert len(development_and_pre_holdout) == 12
    assert set(development_and_pre_holdout).isdisjoint(stress_roles["DEVELOPMENT_OUTER_OOS_ONLY"])
    assert set(development_and_pre_holdout).union(
        stress_roles["DEVELOPMENT_OUTER_OOS_ONLY"]
    ) == set(manifest["stress_policy"]["required_stress_ids"])
    assert manifest["specification_contract_sha256"] == EXPECTED_CONTRACT_SHA256
    assert _sha256(raw_manifest) == EXPECTED_MANIFEST_FILE_SHA256

    canonical_file = (
        json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=True) + "\n"
    ).encode("utf-8")
    assert raw_manifest == canonical_file

    contract = dict(manifest)
    contract.pop("specification_contract_sha256")
    canonical_contract = json.dumps(
        contract,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    assert _sha256(canonical_contract) == EXPECTED_CONTRACT_SHA256


def test_phase_1a_normative_document_bytes_match_the_manifest() -> None:
    raw_document = DOCUMENT_PATH.read_bytes()
    manifest = json.loads(MANIFEST_PATH.read_bytes())

    assert raw_document.startswith(b"# KAIROS Phase 1A causal research specification\n")
    assert raw_document.endswith(b"\n")
    assert b"\r" not in raw_document
    assert not raw_document.startswith(b"\xef\xbb\xbf")
    assert unicodedata.normalize("NFC", raw_document.decode("utf-8")) == raw_document.decode(
        "utf-8"
    )
    assert _sha256(raw_document) == EXPECTED_DOCUMENT_SHA256
    assert manifest["normative_document"] == {
        "canonical_bytes": "UTF-8_NFC_LF_NO_BOM_ONE_FINAL_NEWLINE",
        "path": "docs/PHASE_1A_CAUSAL_RESEARCH_SPECIFICATION.md",
        "sha256": EXPECTED_DOCUMENT_SHA256,
    }
