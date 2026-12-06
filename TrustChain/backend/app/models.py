from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SourceRegistry(Base):
    __tablename__ = "source_registry"

    source_type: Mapped[str] = mapped_column(String, primary_key=True)
    display_name: Mapped[str] = mapped_column(String, nullable=False)
    alpha: Mapped[float] = mapped_column(Float, nullable=False)
    beta: Mapped[float] = mapped_column(Float, nullable=False)
    reliability: Mapped[float] = mapped_column(Float, nullable=False)
    total_claims_audited: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failures_attributed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SystemCalibration(Base):
    __tablename__ = "system_calibration"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conflict_penalty_lambda: Mapped[float] = mapped_column(Float, default=0.22, nullable=False)
    calibration_penalty: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rolling_brier_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    evaluated_outcomes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    promoted_mandatory_fields_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    case_code: Mapped[str] = mapped_column(String, nullable=False)
    act_label: Mapped[str] = mapped_column(String, nullable=False)
    company_name: Mapped[str] = mapped_column(String, nullable=False)
    loan_amount_lakhs: Mapped[float] = mapped_column(Float, nullable=False)
    industry: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_seed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    case_id: Mapped[str] = mapped_column(String, ForeignKey("cases.id"), nullable=False)
    source_type: Mapped[str] = mapped_column(String, ForeignKey("source_registry.source_type"), nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String, nullable=False)
    document_date: Mapped[str] = mapped_column(String, default="", nullable=False)


class DecisionTrace(Base):
    __tablename__ = "decision_traces"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    case_id: Mapped[str] = mapped_column(String, ForeignKey("cases.id"), nullable=False)
    sequence_num: Mapped[int] = mapped_column(Integer, nullable=False)
    decision: Mapped[str] = mapped_column(String, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_breakdown_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    policy_results_json: Mapped[list] = mapped_column(JSON, nullable=False)
    missing_information_json: Mapped[list] = mapped_column(JSON, nullable=False)
    precedent_citations_json: Mapped[list] = mapped_column(JSON, nullable=False)
    sources_snapshot_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    full_trace_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    curr_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    trace_id: Mapped[str] = mapped_column(String, ForeignKey("decision_traces.id"), nullable=False)
    case_id: Mapped[str] = mapped_column(String, ForeignKey("cases.id"), nullable=False)
    document_id: Mapped[str] = mapped_column(String, ForeignKey("documents.id"), nullable=False)
    source_type: Mapped[str] = mapped_column(String, nullable=False)
    attribute: Mapped[str] = mapped_column(String, nullable=False)
    value_str: Mapped[str] = mapped_column(String, nullable=False)
    numeric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    bool_value: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    unit: Mapped[str] = mapped_column(String, default="", nullable=False)
    raw_quote: Mapped[str] = mapped_column(Text, nullable=False)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False)
    source_weight_snapshot: Mapped[float] = mapped_column(Float, nullable=False)


class EvidenceEdge(Base):
    __tablename__ = "evidence_edges"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    trace_id: Mapped[str] = mapped_column(String, ForeignKey("decision_traces.id"), nullable=False)
    case_id: Mapped[str] = mapped_column(String, ForeignKey("cases.id"), nullable=False)
    source_claim_id: Mapped[str] = mapped_column(String, ForeignKey("claims.id"), nullable=False)
    target_claim_id: Mapped[str] = mapped_column(String, ForeignKey("claims.id"), nullable=False)
    relation_type: Mapped[str] = mapped_column(String, nullable=False)
    severity: Mapped[float] = mapped_column(Float, nullable=False)
    divergence_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)


class Outcome(Base):
    __tablename__ = "outcomes"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    trace_id: Mapped[str] = mapped_column(String, ForeignKey("decision_traces.id"), nullable=False)
    case_id: Mapped[str] = mapped_column(String, ForeignKey("cases.id"), nullable=False)
    actual_outcome: Mapped[str] = mapped_column(String, nullable=False)
    actual_label: Mapped[float] = mapped_column(Float, nullable=False)
    post_mortem_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    failed_attribute: Mapped[str | None] = mapped_column(String, nullable=True)
    failed_source_type: Mapped[str | None] = mapped_column(String, nullable=True)
    brier_error: Mapped[float] = mapped_column(Float, nullable=False)
    root_causes_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    weight_deltas_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
