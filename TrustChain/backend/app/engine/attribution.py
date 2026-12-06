from __future__ import annotations

from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import CANONICAL_ATTRIBUTES
from app.engine.pipeline import get_calibration
from app.models import Case, Claim, DecisionTrace, EvidenceEdge, Outcome, SourceRegistry, utcnow


def _reliability(alpha: float, beta: float) -> float:
    return round(alpha / (alpha + beta), 4)


def ingest_outcome(
    db: Session,
    trace_id: str,
    actual_outcome: str,
    post_mortem_notes: str = "",
    failed_attribute: str | None = None,
    failed_source_type: str | None = None,
) -> dict[str, Any]:
    if actual_outcome not in {"REPAID", "DEFAULTED"}:
        raise ValueError("actual_outcome must be REPAID or DEFAULTED")

    existing = db.execute(select(Outcome).where(Outcome.trace_id == trace_id)).scalar_one_or_none()
    if existing:
        raise ValueError("Outcome already recorded for this trace")

    trace = db.get(DecisionTrace, trace_id)
    if trace is None:
        raise KeyError("trace not found")

    case = db.get(Case, trace.case_id)
    claims = db.execute(select(Claim).where(Claim.trace_id == trace_id)).scalars().all()
    edges = db.execute(select(EvidenceEdge).where(EvidenceEdge.trace_id == trace_id)).scalars().all()
    cal = get_calibration(db)

    actual_label = 1.0 if actual_outcome == "REPAID" else 0.0
    p_pred = trace.confidence_score if trace.decision == "APPROVE" else (1.0 - trace.confidence_score)
    brier_error = round((p_pred - actual_label) ** 2, 4)

    n = cal.evaluated_outcomes_count
    before_cal_penalty = cal.calibration_penalty
    cal.rolling_brier_score = round(((cal.rolling_brier_score * n) + brier_error) / (n + 1), 4)
    cal.evaluated_outcomes_count = n + 1
    if cal.rolling_brier_score > 0.18:
        cal.calibration_penalty = min(0.15, round((cal.rolling_brier_score - 0.18) * 0.5, 4))
    else:
        cal.calibration_penalty = 0.0
    cal.updated_at = utcnow()

    confirms = (trace.decision == "APPROVE" and actual_outcome == "REPAID") or (
        trace.decision == "REJECT" and actual_outcome == "DEFAULTED"
    )

    root_causes: list[dict[str, Any]] = []
    weight_deltas: list[dict[str, Any]] = []
    effective_failed_source = failed_source_type

    if confirms:
        seen_sources: set[str] = set()
        for claim in claims:
            if claim.source_type in seen_sources:
                continue
            seen_sources.add(claim.source_type)
            source = db.get(SourceRegistry, claim.source_type)
            if source is None:
                continue
            before = source.reliability
            before_alpha = source.alpha
            source.alpha = round(source.alpha + 1.0, 4)
            source.reliability = _reliability(source.alpha, source.beta)
            source.updated_at = utcnow()
            weight_deltas.append(
                {
                    "target": source.source_type,
                    "metric": "reliability",
                    "before": before,
                    "after": source.reliability,
                }
            )
            weight_deltas.append(
                {
                    "target": source.source_type,
                    "metric": "alpha",
                    "before": before_alpha,
                    "after": source.alpha,
                }
            )
    else:
        culprit_source_type, culprit_node_ids = _resolve_culprit(
            claims, edges, failed_source_type, failed_attribute
        )
        if culprit_source_type:
            effective_failed_source = culprit_source_type
            source = db.get(SourceRegistry, culprit_source_type)
            if source:
                before_rel = source.reliability
                before_beta = source.beta
                before_fail = source.failures_attributed
                source.beta = round(source.beta + 4.5, 4)
                source.failures_attributed = source.failures_attributed + 1
                source.reliability = _reliability(source.alpha, source.beta)
                source.updated_at = utcnow()
                root_causes.append(
                    {
                        "category": "SOURCE_FAILURE",
                        "severity": 1.0,
                        "explanation": (
                            f"Outcome contradicted {trace.decision}; attributed to {culprit_source_type}"
                            + (f" on {failed_attribute}" if failed_attribute else "")
                        ),
                        "node_ids": culprit_node_ids,
                        "source_type": culprit_source_type,
                    }
                )
                weight_deltas.append(
                    {
                        "target": culprit_source_type,
                        "metric": "reliability",
                        "before": before_rel,
                        "after": source.reliability,
                    }
                )
                weight_deltas.append(
                    {
                        "target": culprit_source_type,
                        "metric": "beta",
                        "before": before_beta,
                        "after": source.beta,
                    }
                )
                weight_deltas.append(
                    {
                        "target": culprit_source_type,
                        "metric": "failures_attributed",
                        "before": before_fail,
                        "after": source.failures_attributed,
                    }
                )

        contradict_edges = [e for e in edges if e.relation_type == "CONTRADICTS"]
        if contradict_edges and trace.decision == "APPROVE":
            before_lambda = cal.conflict_penalty_lambda
            cal.conflict_penalty_lambda = min(0.45, round(cal.conflict_penalty_lambda + 0.08, 4))
            root_causes.append(
                {
                    "category": "CONFLICT_MISHANDLING",
                    "severity": 0.8,
                    "explanation": (
                        "CONTRADICTS edges were present but did not prevent approval; "
                        "conflict_penalty_lambda increased."
                    ),
                    "node_ids": [e.id for e in contradict_edges],
                    "source_type": None,
                }
            )
            weight_deltas.append(
                {
                    "target": "system_calibration",
                    "metric": "conflict_penalty_lambda",
                    "before": before_lambda,
                    "after": cal.conflict_penalty_lambda,
                }
            )

        missing = list(trace.missing_information_json or [])
        present_attrs = {c.attribute for c in claims}
        promote_attr = None
        if missing:
            promote_attr = missing[0].get("attribute")
        elif failed_attribute and failed_attribute in CANONICAL_ATTRIBUTES and failed_attribute not in present_attrs:
            promote_attr = failed_attribute
        if promote_attr:
            promoted = list(cal.promoted_mandatory_fields_json or [])
            if promote_attr not in promoted:
                promoted.append(promote_attr)
                cal.promoted_mandatory_fields_json = promoted
            root_causes.append(
                {
                    "category": "BLIND_SPOT_MISSING_INFO",
                    "severity": 0.7,
                    "explanation": f"Promoted {promote_attr} to mandatory after post-decision miss.",
                    "node_ids": [],
                    "source_type": None,
                }
            )

        if brier_error > 0.25:
            root_causes.append(
                {
                    "category": "CALIBRATION_DRIFT",
                    "severity": round(brier_error, 4),
                    "explanation": (
                        f"Brier error {brier_error} exceeded 0.25; "
                        f"calibration_penalty is now {cal.calibration_penalty}."
                    ),
                    "node_ids": [],
                    "source_type": None,
                }
            )
            weight_deltas.append(
                {
                    "target": "system_calibration",
                    "metric": "calibration_penalty",
                    "before": before_cal_penalty,
                    "after": cal.calibration_penalty,
                }
            )

    outcome = Outcome(
        id=f"out-{uuid4().hex[:12]}",
        trace_id=trace.id,
        case_id=trace.case_id,
        actual_outcome=actual_outcome,
        actual_label=actual_label,
        post_mortem_notes=post_mortem_notes,
        failed_attribute=failed_attribute,
        failed_source_type=effective_failed_source,
        brier_error=brier_error,
        root_causes_json=root_causes,
        weight_deltas_json=weight_deltas,
    )
    db.add(outcome)
    db.commit()
    db.refresh(outcome)

    sources = db.execute(select(SourceRegistry).order_by(SourceRegistry.reliability.desc())).scalars().all()
    return {
        "outcome": outcome,
        "updated_sources": sources,
        "updated_calibration": cal,
        "case": case,
    }


def _resolve_culprit(
    claims: list[Claim],
    edges: list[EvidenceEdge],
    failed_source_type: str | None,
    failed_attribute: str | None,
) -> tuple[str | None, list[str]]:
    if failed_source_type:
        node_ids = [c.id for c in claims if c.source_type == failed_source_type]
        if failed_attribute:
            node_ids = [c.id for c in claims if c.source_type == failed_source_type and c.attribute == failed_attribute] or node_ids
        return failed_source_type, node_ids

    candidates = list(claims)
    if failed_attribute:
        attr_matches = [c for c in claims if c.attribute == failed_attribute]
        if attr_matches:
            candidates = attr_matches
    else:
        conflict_ids = set()
        for edge in edges:
            if edge.relation_type == "CONTRADICTS":
                conflict_ids.add(edge.source_claim_id)
                conflict_ids.add(edge.target_claim_id)
        conflict_claims = [c for c in claims if c.id in conflict_ids]
        if conflict_claims:
            candidates = conflict_claims
    if not candidates:
        return None, []
    culprit = min(candidates, key=lambda c: c.source_weight_snapshot)
    return culprit.source_type, [culprit.id]
