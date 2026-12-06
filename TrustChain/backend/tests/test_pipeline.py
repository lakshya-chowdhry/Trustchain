from fastapi.testclient import TestClient

from app.main import app


def _reset(client: TestClient) -> None:
    resp = client.post("/api/demo/reset")
    assert resp.status_code == 200


def _case(client: TestClient, case_id: str) -> dict:
    resp = client.get(f"/api/cases/{case_id}")
    assert resp.status_code == 200
    return resp.json()


def test_case_01_clean_approve():
    with TestClient(app) as client:
        _reset(client)
        payload = _case(client, "case-01")
        trace = payload["latest_trace"]
        assert trace is not None
        assert trace["decision"] == "APPROVE"
        assert trace["confidence_score"] >= 0.85
        contradicts = [e for e in trace["evidence_edges"] if e["relation_type"] == "CONTRADICTS"]
        assert len(contradicts) == 0
        assert len(trace["missing_information"]) == 0


def test_case_02_conflicts_and_missing_escalate():
    with TestClient(app) as client:
        _reset(client)
        payload = _case(client, "case-02")
        trace = payload["latest_trace"]
        assert trace is not None
        contradicts = [e for e in trace["evidence_edges"] if e["relation_type"] == "CONTRADICTS"]
        assert len(contradicts) == 2
        claims_by_id = {c["id"]: c for c in trace["claims"]}
        contradicted_attrs = {
            claims_by_id[e["source_claim_id"]]["attribute"] for e in contradicts
        } | {claims_by_id[e["target_claim_id"]]["attribute"] for e in contradicts}
        assert "annual_revenue_lakhs" in contradicted_attrs
        assert "active_litigation" in contradicted_attrs
        missing_attrs = {m["attribute"] for m in trace["missing_information"]}
        assert "credit_bureau_score" in missing_attrs
        assert trace["decision"] == "ESCALATE_TO_HUMAN"


def test_case_03_default_triggers_source_failure_and_conflict_lambda():
    with TestClient(app) as client:
        _reset(client)
        payload = _case(client, "case-03")
        trace = payload["latest_trace"]
        assert trace is not None
        assert trace["decision"] == "APPROVE"
        assert trace["confidence_score"] >= 0.72

        resp = client.post(
            f"/api/traces/{trace['id']}/outcome",
            json={
                "actual_outcome": "DEFAULTED",
                "post_mortem_notes": (
                    "Post-default forensic audit revealed BROKER_SUMMARY revenue figures "
                    "were inflated by 24% using circular invoices."
                ),
                "failed_source_type": "BROKER_SUMMARY",
                "failed_attribute": "annual_revenue_lakhs",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        broker = next(s for s in body["updated_sources"] if s["source_type"] == "BROKER_SUMMARY")
        assert broker["reliability"] < 0.55
        categories = {c["category"] for c in body["outcome"]["root_causes"]}
        assert "SOURCE_FAILURE" in categories
        assert "CONFLICT_MISHANDLING" in categories
        assert abs(body["updated_calibration"]["conflict_penalty_lambda"] - 0.30) < 1e-9


def test_case_04_post_learning_flips_with_precedent():
    with TestClient(app) as client:
        _reset(client)
        case03 = _case(client, "case-03")
        trace03 = case03["latest_trace"]
        client.post(
            f"/api/traces/{trace03['id']}/outcome",
            json={
                "actual_outcome": "DEFAULTED",
                "post_mortem_notes": (
                    "Post-default forensic audit revealed BROKER_SUMMARY revenue figures "
                    "were inflated by 24% using circular invoices."
                ),
                "failed_source_type": "BROKER_SUMMARY",
                "failed_attribute": "annual_revenue_lakhs",
            },
        )
        evaluated = client.post("/api/cases/case-04/evaluate")
        assert evaluated.status_code == 200
        case04 = evaluated.json()
        trace = case04["latest_trace"]
        assert trace["decision"] == "ESCALATE_TO_HUMAN"
        assert trace["confidence_score"] < 0.62
        citations = trace["precedent_citations"]
        assert len(citations) >= 1
        hashes = {c["trace_hash"] for c in citations}
        assert trace03["curr_hash"] in hashes
        codes = {c["case_code"] for c in citations}
        assert "CASE-03" in codes


def test_audit_chain_valid():
    with TestClient(app) as client:
        _reset(client)
        case03 = _case(client, "case-03")
        client.post(
            f"/api/traces/{case03['latest_trace']['id']}/outcome",
            json={
                "actual_outcome": "DEFAULTED",
                "post_mortem_notes": "broker default",
                "failed_source_type": "BROKER_SUMMARY",
                "failed_attribute": "annual_revenue_lakhs",
            },
        )
        client.post("/api/cases/case-04/evaluate")
        verify = client.get("/api/audit/verify-chain")
        assert verify.status_code == 200
        body = verify.json()
        assert body["valid"] is True
        assert body["total_traces"] >= 4

        chain_resp = client.get("/api/audit/chain")
        assert chain_resp.status_code == 200
        blocks = chain_resp.json()
        assert len(blocks) == body["total_traces"]
        assert [b["sequence_num"] for b in blocks] == list(range(1, len(blocks) + 1))


def test_custom_case_reject_and_repaid_outcome():
    with TestClient(app) as client:
        _reset(client)
        # Confirmed REPAID outcome on CASE-01 rewards contributing sources
        case01 = _case(client, "case-01")
        trace01 = case01["latest_trace"]
        repaid = client.post(
            f"/api/traces/{trace01['id']}/outcome",
            json={"actual_outcome": "REPAID", "post_mortem_notes": "Paid in full on schedule."},
        )
        assert repaid.status_code == 200
        assert repaid.json()["outcome"]["root_causes"] == []
        assert len(repaid.json()["outcome"]["weight_deltas"]) >= 1

        # Custom case with Crore normalization and uncontested hard rule failure -> REJECT
        custom = client.post(
            "/api/cases",
            json={
                "company_name": "Delta Foundry Ltd",
                "loan_amount_lakhs": 40.0,
                "industry": "Metalwork",
                "description": "Uncontested low credit score and young vintage",
                "documents": [
                    {
                        "source_type": "SELF_DECLARATION",
                        "title": "Application",
                        "raw_text": "Annual Revenue: ₹3.5 Cr. Debt-to-Equity Ratio: 1.4. Business Vintage: 1.5 years. Active Litigation: None.",
                    },
                    {
                        "source_type": "BANK_STATEMENT_API",
                        "title": "Bank Feed",
                        "raw_text": "Annual Revenue: ₹340 Lakhs.",
                    },
                    {
                        "source_type": "GST_FILING_PORTAL",
                        "title": "GST Summary",
                        "raw_text": "GST Compliance: Active.",
                    },
                    {
                        "source_type": "CREDIT_BUREAU",
                        "title": "Bureau",
                        "raw_text": "Credit Bureau Score: 610. Active Litigation: None.",
                    },
                ],
            },
        )
        assert custom.status_code == 200
        c_trace = custom.json()["latest_trace"]
        assert c_trace["decision"] == "REJECT"
        verify = client.get("/api/audit/verify-chain")
        assert verify.status_code == 200
        assert verify.json()["valid"] is True
        _reset(client)
