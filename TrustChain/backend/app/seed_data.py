from __future__ import annotations

import hashlib

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import (
    CALIBRATION_PENALTY_DEFAULT,
    CONFLICT_PENALTY_LAMBDA_DEFAULT,
    SOURCE_PRIORS,
)
from app.engine.pipeline import evaluate_case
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

SEED_CASES = [
    {
        "id": "case-01",
        "case_code": "CASE-01",
        "act_label": "Act 1 · Clean Approval",
        "company_name": "Apex Logistics Pvt Ltd",
        "loan_amount_lakhs": 60.0,
        "industry": "Cold-Chain Logistics",
        "description": "Working-capital facility against a clean, mutually corroborating evidence graph.",
        "documents": [
            {
                "id": "doc-01-self",
                "source_type": "SELF_DECLARATION",
                "title": "Loan Application Form",
                "raw_text": (
                    "Applicant: Apex Logistics Pvt Ltd. Annual Revenue: ₹420 Lakhs. "
                    "Debt-to-Equity Ratio: 1.2. Business Vintage: 6 years. Active Litigation: None. "
                    "Requested working capital facility: ₹60 Lakhs."
                ),
                "document_date": "2026-01-12",
            },
            {
                "id": "doc-01-bank",
                "source_type": "BANK_STATEMENT_API",
                "title": "Verified 12-Month Bank Cashflow Feed",
                "raw_text": (
                    "Account verified via Bank API. Annual Revenue: ₹405 Lakhs based on net business credits. "
                    "Cash Runway: 9 months."
                ),
                "document_date": "2026-01-10",
            },
            {
                "id": "doc-01-gst",
                "source_type": "GST_FILING_PORTAL",
                "title": "GSTR-3B Annual Summary",
                "raw_text": (
                    "GSTIN Verified. Annual Revenue: ₹412 Lakhs. GST Compliance: Active with 12/12 timely filings."
                ),
                "document_date": "2026-01-08",
            },
            {
                "id": "doc-01-bureau",
                "source_type": "CREDIT_BUREAU",
                "title": "Commercial Bureau Report",
                "raw_text": "Credit Bureau Score: 785. Active Litigation: None. Zero overdue facilities.",
                "document_date": "2026-01-09",
            },
        ],
    },
    {
        "id": "case-02",
        "case_code": "CASE-02",
        "act_label": "Act 2 · Conflicts + Missing Info",
        "company_name": "Orion Textiles Exports",
        "loan_amount_lakhs": 85.0,
        "industry": "Textile Manufacturing",
        "description": "Self-declared revenue and litigation clash with bank and court feeds; bureau file is missing.",
        "documents": [
            {
                "id": "doc-02-self",
                "source_type": "SELF_DECLARATION",
                "title": "Loan Application Form",
                "raw_text": (
                    "Applicant: Orion Textiles Exports. Annual Revenue: ₹380 Lakhs. "
                    "Debt-to-Equity Ratio: 1.8. Business Vintage: 4 years. Active Litigation: None."
                ),
                "document_date": "2026-02-02",
            },
            {
                "id": "doc-02-bank",
                "source_type": "BANK_STATEMENT_API",
                "title": "Verified 12-Month Bank Cashflow Feed",
                "raw_text": (
                    "Account verified via Bank API. Annual Revenue: ₹210 Lakhs based on actual commercial inflows. "
                    "Cash Runway: 4 months."
                ),
                "document_date": "2026-02-01",
            },
            {
                "id": "doc-02-gst",
                "source_type": "GST_FILING_PORTAL",
                "title": "GSTR-3B Annual Summary",
                "raw_text": "GSTIN Verified. GST Compliance: Active.",
                "document_date": "2026-01-28",
            },
            {
                "id": "doc-02-court",
                "source_type": "COURT_REGISTRY",
                "title": "eCourts Litigation Feed",
                "raw_text": (
                    "Active Litigation: Pending commercial arbitration of ₹45 Lakhs filed by raw-material supplier."
                ),
                "document_date": "2026-01-30",
            },
        ],
    },
    {
        "id": "case-03",
        "case_code": "CASE-03",
        "act_label": "Act 3 · Default Attribution",
        "company_name": "Nova Agro Processors",
        "loan_amount_lakhs": 55.0,
        "industry": "Agri-Processing",
        "description": "Initially approved on a trusted broker memo; later defaulted on fabricated revenue.",
        "documents": [
            {
                "id": "doc-03-broker",
                "source_type": "BROKER_SUMMARY",
                "title": "DSA / Channel Partner Credit Memo",
                "raw_text": (
                    "Broker underwriting summary for Nova Agro Processors. Annual Revenue: ₹310 Lakhs. "
                    "Debt-to-Equity Ratio: 1.6. Business Vintage: 4 years. Active Litigation: None."
                ),
                "document_date": "2026-03-04",
            },
            {
                "id": "doc-03-bank",
                "source_type": "BANK_STATEMENT_API",
                "title": "Verified 12-Month Bank Cashflow Feed",
                "raw_text": "Account verified via Bank API. Annual Revenue: ₹250 Lakhs across operating accounts.",
                "document_date": "2026-03-03",
            },
            {
                "id": "doc-03-gst",
                "source_type": "GST_FILING_PORTAL",
                "title": "GSTR-3B Annual Summary",
                "raw_text": "GSTIN Verified. GST Compliance: Active.",
                "document_date": "2026-03-01",
            },
            {
                "id": "doc-03-bureau",
                "source_type": "CREDIT_BUREAU",
                "title": "Commercial Bureau Report",
                "raw_text": "Credit Bureau Score: 740. Active Litigation: None.",
                "document_date": "2026-03-02",
            },
        ],
    },
    {
        "id": "case-04",
        "case_code": "CASE-04",
        "act_label": "Act 4 · Post-Learning Proof",
        "company_name": "Zenith Foods Distributors",
        "loan_amount_lakhs": 58.0,
        "industry": "FMCG Distribution",
        "description": "Structurally similar to Act 3; should auto-flip after broker source failure is learned.",
        "documents": [
            {
                "id": "doc-04-broker",
                "source_type": "BROKER_SUMMARY",
                "title": "DSA / Channel Partner Credit Memo",
                "raw_text": (
                    "Broker underwriting summary for Zenith Foods Distributors. Annual Revenue: ₹320 Lakhs. "
                    "Debt-to-Equity Ratio: 1.5. Business Vintage: 5 years. Active Litigation: None."
                ),
                "document_date": "2026-04-06",
            },
            {
                "id": "doc-04-bank",
                "source_type": "BANK_STATEMENT_API",
                "title": "Verified 12-Month Bank Cashflow Feed",
                "raw_text": (
                    "Account verified via Bank API. Annual Revenue: ₹255 Lakhs across primary current account."
                ),
                "document_date": "2026-04-05",
            },
            {
                "id": "doc-04-gst",
                "source_type": "GST_FILING_PORTAL",
                "title": "GSTR-3B Annual Summary",
                "raw_text": "GSTIN Verified. GST Compliance: Active.",
                "document_date": "2026-04-02",
            },
            {
                "id": "doc-04-bureau",
                "source_type": "CREDIT_BUREAU",
                "title": "Commercial Bureau Report",
                "raw_text": "Credit Bureau Score: 745. Active Litigation: None.",
                "document_date": "2026-04-04",
            },
        ],
    },
]


def wipe_all(db: Session) -> None:
    db.execute(delete(Outcome))
    db.execute(delete(EvidenceEdge))
    db.execute(delete(Claim))
    db.execute(delete(DecisionTrace))
    db.execute(delete(Document))
    db.execute(delete(Case))
    db.execute(delete(SourceRegistry))
    db.execute(delete(SystemCalibration))
    db.commit()


def seed_priors(db: Session) -> None:
    now = utcnow()
    for source_type, prior in SOURCE_PRIORS.items():
        db.add(
            SourceRegistry(
                source_type=source_type,
                display_name=prior["display_name"],
                alpha=prior["alpha"],
                beta=prior["beta"],
                reliability=prior["reliability"],
                total_claims_audited=0,
                failures_attributed=0,
                updated_at=now,
            )
        )
    db.add(
        SystemCalibration(
            id=1,
            conflict_penalty_lambda=CONFLICT_PENALTY_LAMBDA_DEFAULT,
            calibration_penalty=CALIBRATION_PENALTY_DEFAULT,
            rolling_brier_score=0.0,
            evaluated_outcomes_count=0,
            promoted_mandatory_fields_json=[],
            updated_at=now,
        )
    )
    db.commit()


def seed_cases(db: Session) -> None:
    now = utcnow()
    for spec in SEED_CASES:
        db.add(
            Case(
                id=spec["id"],
                case_code=spec["case_code"],
                act_label=spec["act_label"],
                company_name=spec["company_name"],
                loan_amount_lakhs=spec["loan_amount_lakhs"],
                industry=spec["industry"],
                description=spec["description"],
                is_seed=True,
                created_at=now,
            )
        )
        for doc in spec["documents"]:
            raw = doc["raw_text"]
            db.add(
                Document(
                    id=doc["id"],
                    case_id=spec["id"],
                    source_type=doc["source_type"],
                    title=doc["title"],
                    raw_text=raw,
                    content_hash=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                    document_date=doc["document_date"],
                )
            )
    db.commit()


def reset_demo(db: Session, evaluate_first_three: bool = True) -> None:
    wipe_all(db)
    seed_priors(db)
    seed_cases(db)
    if evaluate_first_three:
        for case_id in ("case-01", "case-02", "case-03"):
            evaluate_case(db, case_id)


def seed_if_empty(db: Session) -> None:
    existing = db.get(Case, "case-01")
    if existing is None:
        reset_demo(db, evaluate_first_three=True)
