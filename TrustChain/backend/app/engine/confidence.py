from __future__ import annotations

from typing import Any

from app.config import APPROVE_CONFIDENCE_FLOOR, ESCALATE_CONFLICT_SEVERITY
from app.models import Outcome, SourceRegistry


def compute_confidence(
    claims: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    all_mandatory_attributes: list[str],
    present_attributes: set[str],
    calibration: Any,
    source_map: dict[str, SourceRegistry],
    case_source_types: set[str],
    prior_outcomes: list[tuple[Outcome, Any]],
    policy_results: list[dict[str, Any]],
    missing_information: list[dict[str, Any]],
) -> tuple[float, dict[str, Any], list[dict[str, Any]], str, str]:
    claim_by_id = {c["id"]: c for c in claims}
    mean_weight = sum(c["source_weight_snapshot"] for c in claims) / max(len(claims), 1)
    support_bonus = 0.04 * len([e for e in edges if e["relation_type"] == "SUPPORTS"])
    s_evidence = min(0.98, round(mean_weight + support_bonus, 4))

    present_mandatory = [a for a in all_mandatory_attributes if a in present_attributes]
    r_coverage = len(present_mandatory) / max(len(all_mandatory_attributes), 1)
    p_missing = round(s_evidence * (1.0 - r_coverage), 4)

    raw_conflict = 0.0
    for edge in edges:
        if edge["relation_type"] != "CONTRADICTS":
            continue
        w_i = claim_by_id[edge["source_claim_id"]]["source_weight_snapshot"]
        w_j = claim_by_id[edge["target_claim_id"]]["source_weight_snapshot"]
        raw_conflict += edge["severity"] * (1.0 + abs(w_i - w_j))
    p_conflict = min(0.45, round(calibration.conflict_penalty_lambda * raw_conflict, 4))

    max_prior_failures = max(
        (source_map[s].failures_attributed for s in case_source_types if s in source_map),
        default=0,
    )
    p_precedent = min(0.18, round(0.08 * max_prior_failures, 4))

    precedent_citations: list[dict[str, Any]] = []
    for outcome, case in prior_outcomes:
        if outcome.failed_source_type and outcome.failed_source_type not in case_source_types:
            continue
        if outcome.actual_outcome != "DEFAULTED" and not outcome.failed_source_type:
            continue
        if outcome.failed_source_type or outcome.actual_outcome == "DEFAULTED":
            if outcome.failed_source_type and outcome.failed_source_type not in case_source_types:
                continue
            if not outcome.failed_source_type:
                continue
            precedent_citations.append(
                {
                    "case_code": case.case_code,
                    "company_name": case.company_name,
                    "trace_id": outcome.trace_id,
                    "trace_hash": "",
                    "source_type": outcome.failed_source_type,
                    "reason": outcome.post_mortem_notes,
                    "penalty_applied": p_precedent,
                }
            )

    p_calibration = round(calibration.calibration_penalty, 4)
    final_score = max(
        0.05,
        min(0.99, round(s_evidence - p_missing - p_conflict - p_precedent - p_calibration, 4)),
    )

    decision, routing_reason = route_decision(
        policy_results, missing_information, final_score, edges
    )
    breakdown = {
        "S_evidence": s_evidence,
        "mean_weight": round(mean_weight, 4),
        "support_bonus": round(support_bonus, 4),
        "R_coverage": round(r_coverage, 4),
        "P_missing": p_missing,
        "P_conflict": p_conflict,
        "raw_conflict": round(raw_conflict, 4),
        "P_precedent": p_precedent,
        "P_calibration": p_calibration,
        "final_score": final_score,
        "routing_reason": routing_reason,
        "waterfall": [
            {"label": "Base Evidence", "delta": s_evidence, "running": s_evidence},
            {"label": "Missing Info", "delta": -p_missing, "running": round(s_evidence - p_missing, 4)},
            {
                "label": "Conflict",
                "delta": -p_conflict,
                "running": round(s_evidence - p_missing - p_conflict, 4),
            },
            {
                "label": "Precedent",
                "delta": -p_precedent,
                "running": round(s_evidence - p_missing - p_conflict - p_precedent, 4),
            },
            {
                "label": "Calibration",
                "delta": -p_calibration,
                "running": round(s_evidence - p_missing - p_conflict - p_precedent - p_calibration, 4),
            },
            {"label": "Final Score", "delta": final_score, "running": final_score},
        ],
    }
    return final_score, breakdown, precedent_citations, decision, routing_reason


def route_decision(
    policy_results: list[dict[str, Any]],
    missing_information: list[dict[str, Any]],
    final_score: float,
    edges: list[dict[str, Any]],
) -> tuple[str, str]:
    hard_fail_uncontested = [
        r for r in policy_results if r["severity_type"] == "HARD" and r["status"] == "FAIL" and not r["contested"]
    ]
    if hard_fail_uncontested:
        rule = hard_fail_uncontested[0]
        return "REJECT", f"Hard policy {rule['rule_id']} failed without contest ({rule['expression']})."

    hard_fail_contested = [
        r for r in policy_results if r["severity_type"] == "HARD" and r["status"] == "FAIL" and r["contested"]
    ]
    severe_conflicts = [
        e for e in edges if e["relation_type"] == "CONTRADICTS" and e["severity"] >= ESCALATE_CONFLICT_SEVERITY
    ]
    if missing_information:
        return "ESCALATE_TO_HUMAN", "Mandatory information missing; autonomous approval blocked."
    if final_score < APPROVE_CONFIDENCE_FLOOR:
        return "ESCALATE_TO_HUMAN", f"Calibrated confidence {final_score:.2f} is below the 0.72 approval floor."
    if severe_conflicts:
        return "ESCALATE_TO_HUMAN", "Material CONTRADICTS edge (severity ≥ 0.35) requires human review."
    if hard_fail_contested:
        return "ESCALATE_TO_HUMAN", f"Contested hard policy {hard_fail_contested[0]['rule_id']} failed."
    return "APPROVE", "All hard policies passed, coverage complete, and calibrated confidence cleared the floor."
