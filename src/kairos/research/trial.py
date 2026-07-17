"""Deterministic trial identity construction."""

from __future__ import annotations

import hashlib
import json

from kairos.research.contracts import (
    CandidateSpecV1,
    DatasetKind,
    FeatureConfigV1,
    LabelConfigV1,
    ResearchReportV1,
    TrialIdentityV1,
    WalkForwardConfigV1,
)
from kairos.simulator import SimulationConfigV1


def build_trial_identity(
    *,
    dataset_manifest_sha256: str,
    dataset_kind: DatasetKind,
    feature_config: FeatureConfigV1,
    label_config: LabelConfigV1,
    walk_forward_config: WalkForwardConfigV1,
    simulation_configs: tuple[SimulationConfigV1, ...],
    candidates: tuple[CandidateSpecV1, ...],
    report: ResearchReportV1,
    code_version: str,
    random_seed: int,
) -> TrialIdentityV1:
    metrics = {
        "report_sha256": report.report_sha256,
        "folds": [
            {
                "fold_sha256": item.fold.fold_sha256,
                "selected_candidate_id": item.selected_candidate_id,
                "inner_brier_score": item.inner_brier_score,
                "calibration": item.calibration.model_dump(mode="json"),
                "scenarios": [
                    {
                        "name": scenario.scenario_name,
                        "candidate_audit": scenario.candidate_report.audit_sha256,
                        "candidate_net_pnl": scenario.candidate_report.net_pnl_usd,
                        "baseline_audits": [
                            (kind, baseline.audit_sha256)
                            for kind, baseline in scenario.baseline_reports
                        ],
                    }
                    for scenario in item.scenarios
                ],
            }
            for item in report.folds
        ],
    }
    encoded = json.dumps(metrics, sort_keys=True, separators=(",", ":"), default=str)
    return TrialIdentityV1(
        dataset_manifest_sha256=dataset_manifest_sha256,
        dataset_kind=dataset_kind,
        feature_config_sha256=feature_config.config_sha256,
        label_config_sha256=label_config.config_sha256,
        walk_forward_config_sha256=walk_forward_config.config_sha256,
        simulation_config_sha256s=tuple(item.config_sha256 for item in simulation_configs),
        code_version=code_version,
        random_seed=random_seed,
        fold_sha256s=tuple(item.fold.fold_sha256 for item in report.folds),
        candidate_sha256s=tuple(sorted(item.candidate_sha256 for item in candidates)),
        metrics_sha256=hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
    )
