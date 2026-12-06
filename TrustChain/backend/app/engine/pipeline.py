from __future__ import annotations

from datetime import timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import SOURCE_PRIORS
from app.engine.audit_chain import compute_curr_hash, latest_chain_state
from app.engine.confidence import compute_confidence
from app.engine.extractor import extract_claims
from app.engine.graph_builder import build_evidence_graph
from app.engine.policy_engine import evaluate_policy
from app.models import (
    Case,
    Claim,
    DecisionTrace,
    Document,
    EvidenceEdge,
    Outcome,
    SourceRegistry,
    SystemCalibration,
    utcnow,
)


def get_calibration(db: Session) -> SystemCalibration:
    cal = db.get(SystemCalibration, 1)
    if cal is None:
        cal = SystemCalibration(id=1)
        db.add(cal)
        db.commit()
        db.refresh(cal)
    return cal


def source_map(db: Session) -> dict[str, SourceRegistry]:
    rows = db.execute(select(SourceRegistry)).scalars().all()
    return {r.source_type: r for r in rows}


def evaluate_case(db: Session, case_id: str) -> DecisionTrace:
    case = db.get(Case, case_id)
    if case is None:
        raise KeyError("case not found")

    documents = db.execute(select(Document).where(Document.case_id == case_id)).scalars().all()
    sources = source_map(db)
    cal = get_calibration(db)

    snapshot = {
        st: {
            "alpha": src.alpha,
            "beta": src.beta,
            "reliability": src.reliability,
            "display_name": src.display_name,
            "failures_attributed": src.failures_attributed,
        }
        for st, src in sources.items()
    }

    claims: list[dict[str, Any]] = []
    for doc in documents:
        extracted = extract_claims(doc.raw_text, doc.source_type)
        weight = sources[doc.source_type].reliability if doc.source_type in sources else 0.5
        sources[doc.source_type].total_claims_audited = sources[doc.source_type].total_claims_audited + len(extracted)
        for item in extracted:
            claims.append(
                {
                    "id": f"clm-{uuid4().hex[:12]}",
                    "document_id": doc.id,
                    "source_type": doc.source_type,
                    "attribute": item["attribute"],
                    "value_str": item["value_str"],
                    "numeric_value": item["numeric_value"],
                    "bool_value": item["bool_value"],
                    "unit": item["unit"],
                    "raw_quote": item["raw_quote"],
                    "char_start": item["char_start"],
                    "char_end": item["char_end"],
                    "source_weight_snapshot": weight,
                }
            )

    edges, consensus = build_evidence_graph(claims)
    present_attributes = {c["attribute"] for c in claims}
    contested_attributes = {e.get("attribute") for e in edges if e["relation_type"] == "CONTRADICTS"}
    promoted = list(cal.promoted_mandatory_fields_json or [])
    policy_results, missing_information, all_mandatory = evaluate_policy(
        consensus,
        present_attributes,
        contested_attributes,
        case.loan_amount_lakhs,
        promoted,
    )

    case_source_types = {d.source_type for d in documents}
    prior_outcomes = _prior_failed_outcomes(db, case.id)
    final_score, breakdown, precedent_citations, decision, routing_reason = compute_confidence(
        claims,
        edges,
        all_mandatory,
        present_attributes,
        cal,
        sources,
        case_source_types,
        prior_outcomes,
        policy_results,
        missing_information,
    )

    hash_by_trace = {
        t.id: t.curr_hash
        for t in db.execute(select(DecisionTrace)).scalars().all()
    }
    for citation in precedent_citations:
        citation["trace_hash"] = hash_by_trace.get(citation["trace_id"], "")

    seq, prev_hash = latest_chain_state(db)
    sequence_num = seq + 1
    trace_id = f"trc-{uuid4().hex[:12]}"
    created = utcnow()
    timestamp = created.astimezone(timezone.utc).isoformat()

    claim_payload = [
        {
            "id": c["id"],
            "document_id": c["document_id"],
            "source_type": c["source_type"],
            "attribute": c["attribute"],
            "value_str": c["value_str"],
            "numeric_value": c["numeric_value"],
            "bool_value": c["bool_value"],
            "unit": c["unit"],
            "raw_quote": c["raw_quote"],
            "char_start": c["char_start"],
            "char_end": c["char_end"],
            "source_weight_snapshot": c["source_weight_snapshot"],
        }
        for c in claims
    ]
    edge_payload = [
        {
            "id": e["id"],
            "source_claim_id": e["source_claim_id"],
            "target_claim_id": e["target_claim_id"],
            "relation_type": e["relation_type"],
            "severity": e["severity"],
            "divergence_pct": e["divergence_pct"],
            "explanation": e["explanation"],
            "attribute": e.get("attribute"),
        }
        for e in edges
    ]

    full_trace = {
        "schema_version": "1.0",
        "trace_id": trace_id,
        "sequence_num": sequence_num,
        "timestamp_utc": timestamp,
        "case_meta": {
            "id": case.id,
            "case_code": case.case_code,
            "company_name": case.company_name,
            "loan_amount_lakhs": case.loan_amount_lakhs,
            "industry": case.industry,
            "act_label": case.act_label,
        },
        "sources_snapshot": snapshot,
        "claims": claim_payload,
        "evidence_edges": edge_payload,
        "policy_results": policy_results,
        "missing_information": missing_information,
        "confidence_breakdown": breakdown,
        "precedent_citations": precedent_citations,
        "decision": decision,
        "routing_reason": routing_reason,
        "consensus": consensus,
    }
    curr_hash = compute_curr_hash(prev_hash, full_trace)

    trace = DecisionTrace(
        id=trace_id,
        case_id=case.id,
        sequence_num=sequence_num,
        decision=decision,
        confidence_score=final_score,
        confidence_breakdown_json=breakdown,
        policy_results_json=policy_results,
        missing_information_json=missing_information,
        precedent_citations_json=precedent_citations,
        sources_snapshot_json=snapshot,
        full_trace_json=full_trace,
        prev_hash=prev_hash,
        curr_hash=curr_hash,
        created_at=created,
    )
    db.add(trace)
    db.flush()

    for c in claims:
        db.add(
            Claim(
                id=c["id"],
                trace_id=trace_id,
                case_id=case.id,
                document_id=c["document_id"],
                source_type=c["source_type"],
                attribute=c["attribute"],
                value_str=c["value_str"],
                numeric_value=c["numeric_value"],
                bool_value=c["bool_value"],
                unit=c["unit"],
                raw_quote=c["raw_quote"],
                char_start=c["char_start"],
                char_end=c["char_end"],
                source_weight_snapshot=c["source_weight_snapshot"],
            )
        )
    db.flush()
    for e in edges:
        db.add(
            EvidenceEdge(
                id=e["id"],
                trace_id=trace_id,
                case_id=case.id,
                source_claim_id=e["source_claim_id"],
                target_claim_id=e["target_claim_id"],
                relation_type=e["relation_type"],
                severity=e["severity"],
                divergence_pct=e["divergence_pct"],
                explanation=e["explanation"],
            )
        )
    db.commit()
    db.refresh(trace)
    return trace


def _prior_failed_outcomes(db: Session, current_case_id: str) -> list[tuple[Outcome, Case]]:
    rows = db.execute(select(Outcome)).scalars().all()
    out: list[tuple[Outcome, Case]] = []
    for outcome in rows:
        if outcome.case_id == current_case_id:
            continue
        if not outcome.failed_source_type:
            continue
        case = db.get(Case, outcome.case_id)
        if case:
            out.append((outcome, case))
    return out


def display_name_for(source_type: str) -> str:
    prior = SOURCE_PRIORS.get(source_type)
    return prior["display_name"] if prior else source_type
