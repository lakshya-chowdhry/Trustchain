from __future__ import annotations

import hashlib
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import VALID_SOURCE_TYPES
from app.database import get_db
from app.engine.attribution import ingest_outcome
from app.engine.audit_chain import verify_chain
from app.engine.pipeline import evaluate_case, get_calibration
from app.models import Case, Claim, DecisionTrace, Document, EvidenceEdge, Outcome, SourceRegistry, utcnow
from app.schemas import CaseCreate, OutcomeIn
from app.seed_data import reset_demo

router = APIRouter(prefix="/api")


def _claim_out(c: Claim) -> dict:
    return {
        "id": c.id,
        "document_id": c.document_id,
        "source_type": c.source_type,
        "attribute": c.attribute,
        "value_str": c.value_str,
        "numeric_value": c.numeric_value,
        "bool_value": c.bool_value,
        "unit": c.unit,
        "raw_quote": c.raw_quote,
        "char_start": c.char_start,
        "char_end": c.char_end,
        "source_weight_snapshot": c.source_weight_snapshot,
    }


def _edge_out(e: EvidenceEdge) -> dict:
    return {
        "id": e.id,
        "source_claim_id": e.source_claim_id,
        "target_claim_id": e.target_claim_id,
        "relation_type": e.relation_type,
        "severity": e.severity,
        "divergence_pct": e.divergence_pct,
        "explanation": e.explanation,
    }


def _trace_detail(db: Session, trace: DecisionTrace) -> dict:
    claims = db.execute(select(Claim).where(Claim.trace_id == trace.id)).scalars().all()
    edges = db.execute(select(EvidenceEdge).where(EvidenceEdge.trace_id == trace.id)).scalars().all()
    breakdown = trace.confidence_breakdown_json or {}
    return {
        "id": trace.id,
        "case_id": trace.case_id,
        "sequence_num": trace.sequence_num,
        "decision": trace.decision,
        "confidence_score": trace.confidence_score,
        "confidence_breakdown": breakdown,
        "policy_results": trace.policy_results_json,
        "missing_information": trace.missing_information_json,
        "precedent_citations": trace.precedent_citations_json,
        "sources_snapshot": trace.sources_snapshot_json,
        "claims": [_claim_out(c) for c in claims],
        "evidence_edges": [_edge_out(e) for e in edges],
        "full_trace_json": trace.full_trace_json,
        "prev_hash": trace.prev_hash,
        "curr_hash": trace.curr_hash,
        "created_at": trace.created_at.isoformat(),
        "routing_reason": breakdown.get("routing_reason", ""),
    }


def _outcome_out(o: Outcome) -> dict:
    return {
        "id": o.id,
        "trace_id": o.trace_id,
        "case_id": o.case_id,
        "actual_outcome": o.actual_outcome,
        "actual_label": o.actual_label,
        "post_mortem_notes": o.post_mortem_notes,
        "failed_attribute": o.failed_attribute,
        "failed_source_type": o.failed_source_type,
        "brier_error": o.brier_error,
        "root_causes": o.root_causes_json,
        "weight_deltas": o.weight_deltas_json,
        "created_at": o.created_at.isoformat(),
    }


def _source_out(s: SourceRegistry) -> dict:
    return {
        "source_type": s.source_type,
        "display_name": s.display_name,
        "alpha": s.alpha,
        "beta": s.beta,
        "reliability": s.reliability,
        "total_claims_audited": s.total_claims_audited,
        "failures_attributed": s.failures_attributed,
        "updated_at": s.updated_at.isoformat(),
    }


@router.get("/cases")
def list_cases(db: Session = Depends(get_db)):
    cases = db.execute(select(Case).order_by(Case.created_at.asc(), Case.case_code.asc())).scalars().all()
    items = []
    for case in cases:
        traces = (
            db.execute(
                select(DecisionTrace)
                .where(DecisionTrace.case_id == case.id)
                .order_by(DecisionTrace.sequence_num.desc())
            )
            .scalars()
            .all()
        )
        latest = traces[0] if traces else None
        conflict_count = 0
        missing_count = 0
        if latest:
            edges = db.execute(select(EvidenceEdge).where(EvidenceEdge.trace_id == latest.id)).scalars().all()
            conflict_count = len([e for e in edges if e.relation_type == "CONTRADICTS"])
            missing_count = len(latest.missing_information_json or [])
        has_outcome = (
            db.execute(select(func.count(Outcome.id)).where(Outcome.case_id == case.id)).scalar_one() > 0
        )
        items.append(
            {
                "id": case.id,
                "case_code": case.case_code,
                "act_label": case.act_label,
                "company_name": case.company_name,
                "loan_amount_lakhs": case.loan_amount_lakhs,
                "industry": case.industry,
                "description": case.description,
                "is_seed": case.is_seed,
                "decision": latest.decision if latest else None,
                "confidence_score": latest.confidence_score if latest else None,
                "conflict_count": conflict_count,
                "missing_count": missing_count,
                "has_outcome": has_outcome,
                "trace_count": len(traces),
            }
        )
    return items


@router.get("/cases/{case_id}")
def get_case(case_id: str, db: Session = Depends(get_db)):
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(404, "case not found")
    documents = db.execute(select(Document).where(Document.case_id == case_id)).scalars().all()
    traces = (
        db.execute(
            select(DecisionTrace).where(DecisionTrace.case_id == case_id).order_by(DecisionTrace.sequence_num.asc())
        )
        .scalars()
        .all()
    )
    outcomes = db.execute(select(Outcome).where(Outcome.case_id == case_id)).scalars().all()
    latest = traces[-1] if traces else None
    return {
        "id": case.id,
        "case_code": case.case_code,
        "act_label": case.act_label,
        "company_name": case.company_name,
        "loan_amount_lakhs": case.loan_amount_lakhs,
        "industry": case.industry,
        "description": case.description,
        "is_seed": case.is_seed,
        "created_at": case.created_at.isoformat(),
        "documents": [
            {
                "id": d.id,
                "case_id": d.case_id,
                "source_type": d.source_type,
                "title": d.title,
                "raw_text": d.raw_text,
                "content_hash": d.content_hash,
                "document_date": d.document_date,
            }
            for d in documents
        ],
        "latest_trace": _trace_detail(db, latest) if latest else None,
        "traces": [
            {
                "id": t.id,
                "case_id": t.case_id,
                "sequence_num": t.sequence_num,
                "decision": t.decision,
                "confidence_score": t.confidence_score,
                "prev_hash": t.prev_hash,
                "curr_hash": t.curr_hash,
                "created_at": t.created_at.isoformat(),
                "routing_reason": (t.confidence_breakdown_json or {}).get("routing_reason", ""),
            }
            for t in traces
        ],
        "outcomes": [_outcome_out(o) for o in outcomes],
    }


@router.post("/cases")
def create_case(payload: CaseCreate, db: Session = Depends(get_db)):
    if len(payload.documents) < 1:
        raise HTTPException(400, "At least one document is required")
    for doc in payload.documents:
        if doc.source_type not in VALID_SOURCE_TYPES:
            raise HTTPException(400, f"Invalid source_type: {doc.source_type}")
    case_id = f"case-{uuid4().hex[:8]}"
    case = Case(
        id=case_id,
        case_code=case_id.upper(),
        act_label="Custom Case",
        company_name=payload.company_name,
        loan_amount_lakhs=payload.loan_amount_lakhs,
        industry=payload.industry,
        description=payload.description,
        is_seed=False,
        created_at=utcnow(),
    )
    db.add(case)
    db.flush()
    for i, doc in enumerate(payload.documents):
        raw = doc.raw_text
        db.add(
            Document(
                id=f"{case_id}-doc-{i+1}",
                case_id=case_id,
                source_type=doc.source_type,
                title=doc.title,
                raw_text=raw,
                content_hash=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                document_date=doc.document_date,
            )
        )
    db.commit()
    evaluate_case(db, case_id)
    return get_case(case_id, db)


@router.post("/cases/{case_id}/evaluate")
def evaluate_existing(case_id: str, db: Session = Depends(get_db)):
    if db.get(Case, case_id) is None:
        raise HTTPException(404, "case not found")
    evaluate_case(db, case_id)
    return get_case(case_id, db)


@router.post("/traces/{trace_id}/outcome")
def post_outcome(trace_id: str, payload: OutcomeIn, db: Session = Depends(get_db)):
    try:
        result = ingest_outcome(
            db,
            trace_id=trace_id,
            actual_outcome=payload.actual_outcome,
            post_mortem_notes=payload.post_mortem_notes,
            failed_attribute=payload.failed_attribute,
            failed_source_type=payload.failed_source_type,
        )
    except KeyError:
        raise HTTPException(404, "trace not found")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    cal = result["updated_calibration"]
    return {
        "outcome": _outcome_out(result["outcome"]),
        "updated_sources": [_source_out(s) for s in result["updated_sources"]],
        "updated_calibration": {
            "conflict_penalty_lambda": cal.conflict_penalty_lambda,
            "calibration_penalty": cal.calibration_penalty,
            "rolling_brier_score": cal.rolling_brier_score,
            "evaluated_outcomes_count": cal.evaluated_outcomes_count,
            "promoted_mandatory_fields": cal.promoted_mandatory_fields_json,
        },
    }


@router.get("/sources")
def list_sources(db: Session = Depends(get_db)):
    rows = db.execute(select(SourceRegistry).order_by(SourceRegistry.reliability.desc())).scalars().all()
    return [_source_out(s) for s in rows]


@router.get("/calibration")
def get_calibration_view(db: Session = Depends(get_db)):
    cal = get_calibration(db)
    outcomes = db.execute(select(Outcome).order_by(Outcome.created_at.asc())).scalars().all()
    telemetry = []
    for outcome in outcomes:
        trace = db.get(DecisionTrace, outcome.trace_id)
        case = db.get(Case, outcome.case_id)
        telemetry.append(
            {
                "case_code": case.case_code if case else outcome.case_id,
                "predicted_confidence": trace.confidence_score if trace else None,
                "actual_label": outcome.actual_label,
                "brier_error": outcome.brier_error,
                "created_at": outcome.created_at.isoformat(),
            }
        )
    return {
        "conflict_penalty_lambda": cal.conflict_penalty_lambda,
        "calibration_penalty": cal.calibration_penalty,
        "rolling_brier_score": cal.rolling_brier_score,
        "evaluated_outcomes_count": cal.evaluated_outcomes_count,
        "promoted_mandatory_fields": cal.promoted_mandatory_fields_json or [],
        "updated_at": cal.updated_at.isoformat(),
        "telemetry": telemetry,
    }


@router.get("/audit/verify-chain")
def verify_audit_chain(db: Session = Depends(get_db)):
    return verify_chain(db)


@router.get("/audit/chain")
def get_audit_chain(db: Session = Depends(get_db)):
    traces = db.execute(select(DecisionTrace).order_by(DecisionTrace.sequence_num.asc())).scalars().all()
    cases_by_id = {c.id: c for c in db.execute(select(Case)).scalars().all()}
    return [
        {
            "id": t.id,
            "case_id": t.case_id,
            "case_code": cases_by_id[t.case_id].case_code if t.case_id in cases_by_id else t.case_id,
            "company_name": cases_by_id[t.case_id].company_name if t.case_id in cases_by_id else "",
            "sequence_num": t.sequence_num,
            "decision": t.decision,
            "confidence_score": t.confidence_score,
            "prev_hash": t.prev_hash,
            "curr_hash": t.curr_hash,
            "created_at": t.created_at.isoformat(),
        }
        for t in traces
    ]


@router.post("/demo/reset")
def demo_reset(db: Session = Depends(get_db)):
    reset_demo(db, evaluate_first_three=True)
    return {"ok": True, "message": "Demo reset. Acts 1–3 pre-evaluated."}
