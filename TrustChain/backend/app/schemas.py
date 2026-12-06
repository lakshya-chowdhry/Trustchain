from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class DocumentIn(BaseModel):
    source_type: str
    title: str
    raw_text: str
    document_date: str = ""


class CaseCreate(BaseModel):
    company_name: str
    loan_amount_lakhs: float
    industry: str
    description: str = ""
    documents: list[DocumentIn]


class OutcomeIn(BaseModel):
    actual_outcome: str
    post_mortem_notes: str = ""
    failed_attribute: Optional[str] = None
    failed_source_type: Optional[str] = None


class ClaimOut(BaseModel):
    id: str
    document_id: str
    source_type: str
    attribute: str
    value_str: str
    numeric_value: Optional[float] = None
    bool_value: Optional[bool] = None
    unit: str = ""
    raw_quote: str
    char_start: int
    char_end: int
    source_weight_snapshot: float


class EdgeOut(BaseModel):
    id: str
    source_claim_id: str
    target_claim_id: str
    relation_type: str
    severity: float
    divergence_pct: Optional[float] = None
    explanation: str = ""


class DocumentOut(BaseModel):
    id: str
    case_id: str
    source_type: str
    title: str
    raw_text: str
    content_hash: str
    document_date: str


class SourceOut(BaseModel):
    source_type: str
    display_name: str
    alpha: float
    beta: float
    reliability: float
    total_claims_audited: int
    failures_attributed: int
    updated_at: datetime


class CaseListItem(BaseModel):
    id: str
    case_code: str
    act_label: str
    company_name: str
    loan_amount_lakhs: float
    industry: str
    description: str
    is_seed: bool
    decision: Optional[str] = None
    confidence_score: Optional[float] = None
    conflict_count: int = 0
    missing_count: int = 0
    has_outcome: bool = False
    trace_count: int = 0


class TraceSummary(BaseModel):
    id: str
    case_id: str
    sequence_num: int
    decision: str
    confidence_score: float
    prev_hash: str
    curr_hash: str
    created_at: datetime
    routing_reason: str = ""


class TraceDetail(BaseModel):
    id: str
    case_id: str
    sequence_num: int
    decision: str
    confidence_score: float
    confidence_breakdown: dict[str, Any]
    policy_results: list[dict[str, Any]]
    missing_information: list[dict[str, Any]]
    precedent_citations: list[dict[str, Any]]
    sources_snapshot: dict[str, Any]
    claims: list[ClaimOut]
    evidence_edges: list[EdgeOut]
    full_trace_json: dict[str, Any]
    prev_hash: str
    curr_hash: str
    created_at: datetime
    routing_reason: str = ""


class OutcomeOut(BaseModel):
    id: str
    trace_id: str
    case_id: str
    actual_outcome: str
    actual_label: float
    post_mortem_notes: str
    failed_attribute: Optional[str] = None
    failed_source_type: Optional[str] = None
    brier_error: float
    root_causes: list[dict[str, Any]]
    weight_deltas: list[dict[str, Any]]
    created_at: datetime


class CaseDetail(BaseModel):
    id: str
    case_code: str
    act_label: str
    company_name: str
    loan_amount_lakhs: float
    industry: str
    description: str
    is_seed: bool
    created_at: datetime
    documents: list[DocumentOut]
    latest_trace: Optional[TraceDetail] = None
    traces: list[TraceSummary] = Field(default_factory=list)
    outcomes: list[OutcomeOut] = Field(default_factory=list)


class ChainVerifyOut(BaseModel):
    valid: bool
    total_traces: int
    latest_hash: str
    broken_at_sequence: Optional[int] = None


class CalibrationOut(BaseModel):
    conflict_penalty_lambda: float
    calibration_penalty: float
    rolling_brier_score: float
    evaluated_outcomes_count: int
    promoted_mandatory_fields: list[str]
    updated_at: datetime
    telemetry: list[dict[str, Any]]
