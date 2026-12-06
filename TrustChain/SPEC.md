# TrustChain AI — Self-Auditing AI Decision Engine (SME Credit Underwriting)

> **Instructions for Cursor Agent:** Read this entire specification before writing code. Execute in two verified phases:
> 1. **Phase 1 (Backend + Math Engine + Seed Data):** Build `/backend`, install dependencies, start the server, and verify all 4 demo acts + SHA-256 chain verification using automated tests.
> 2. **Phase 2 (Frontend 4-Panel Investigation Cockpit):** Build `/frontend`, verify zero TypeScript/Vite build errors via `npm run build`, and confirm end-to-end integration against the running backend.

---

## 0. Core Architectural Mandate

You are building **TrustChain AI**, a full-stack, self-auditing AI decision engine for **SME Credit Underwriting (Business Loan Approval)**.

**Non-Negotiable Engineering Principle:**
Maintain a **strict separation between probabilistic extraction (LLM) and deterministic verification** (evidence graph conflict math, policy rule evaluation, calibrated confidence computation, cryptographic hash chaining, and closed-loop Bayesian error attribution).
- **NEVER** ask an LLM to self-report a confidence score.
- **NEVER** ask an LLM to output the final `APPROVE` / `REJECT` / `ESCALATE_TO_HUMAN` verdict.
- Every confidence adjustment, conflict edge, missing-info penalty, and post-decision weight update MUST be computed deterministically in Python and logged into an append-only, tamper-evident SHA-256 trace chain.

---

## 1. Tech Stack & Project Structure

### Backend (`/backend`)
- **Runtime:** Python 3.11+
- **Packages:** `fastapi>=0.165.1`, `uvicorn[standard]`, `pydantic>=2.0`, `sqlalchemy>=2.0`, `python-dotenv`, `pytest`, `httpx`
- **Database:** SQLite default (`sqlite:///./trustchain.db`) for zero-config hackathon launch, seamlessly supporting PostgreSQL when `DATABASE_URL` is set.
- **LLM Extraction Layer (Optional Enhancement + Mandatory Offline Fallback):**
  - Provider-agnostic adapter supporting `google-genai` (`GEMINI_API_KEY`; note: `google-genai>=3.7.0` defaults to `v1` API, so pass an explicit stable model version rather than `-latest` aliases) or `openai` (`OPENAI_API_KEY`) using strict Pydantic JSON schema structured outputs.
  - **Mandatory Deterministic Fallback Parser:** Always include a rock-solid regex/rule-based claim extractor so the entire system works deterministically at sub-200ms latency even with no API key configured or no Wi-Fi.

### Frontend (`/frontend`)
- **Framework:** React 18+ + Vite + TypeScript + Tailwind CSS
- **Graph & Charts:**
  - `@xyflow/react@^12.12.0` (pinned to v12 for stable `applyNodeChanges`/`applyEdgeChanges` and `@xyflow/react/dist/style.css`; if upgrading to `^13.0.3`, follow v13 specialized hooks)
  - `recharts>=3.11.3`
  - `lucide-react`

### Exact Monorepo Directory Structure
~~~text
trustchain-ai/
├── SPEC.md
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   ├── tests/
│   │   └── test_pipeline.py          # Automated end-to-end verification of Acts 1-4 & chain integrity
│   └── app/
│       ├── __init__.py
│       ├── main.py                   # FastAPI app, CORS, lifespan startup seed hook
│       ├── config.py                 # Env vars, policy thresholds, default Bayesian priors
│       ├── database.py               # SQLAlchemy engine, SessionLocal, Base
│       ├── models.py                 # All 8 ORM tables
│       ├── schemas.py                # Pydantic v2 API models & canonical DecisionTrace schema
│       ├── seed_data.py              # 4 realistic SME demo cases with full document texts + priors
│       ├── routes.py                 # All REST API endpoints
│       └── engine/
│           ├── __init__.py
│           ├── extractor.py          # Structured LLM extractor + deterministic fallback parser
│           ├── graph_builder.py      # Evidence graph construction + numeric/boolean conflict detector
│           ├── policy_engine.py      # Hard policy rules + mandatory missing-info auditor
│           ├── confidence.py         # Composite confidence formula + waterfall breakdown + router
│           ├── audit_chain.py        # Canonical JSON serializer + SHA-256 hash chaining + verifier
│           ├── attribution.py        # Loop 2: Outcome comparator, graph blame tracer, Bayesian updates
│           └── pipeline.py           # End-to-end Loop 1 orchestrator
└── frontend/
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── tailwind.config.js
    ├── index.html
    └── src/
        ├── main.tsx
        ├── index.css
        ├── App.tsx
        ├── api/
        │   └── client.ts             # Typed fetch wrapper for all backend routes
        ├── types/
        │   └── trustchain.ts         # Exact TypeScript interfaces matching Pydantic schemas
        └── components/
            ├── HeaderBar.tsx         # Brand, SHA-256 Chain Verified badge, New Case, Reset Demo
            ├── LeftSidebar.tsx       # 4-Act Case Switcher + Live Source Trust Registry w/ deltas
            ├── EvidenceGraph.tsx     # Interactive @xyflow/react 3-column graph + Provenance Inspector
            ├── RightAuditPanel.tsx   # Verdict Hero, Precedent Card, Confidence Waterfall, Policy Checklist
            ├── BottomDrawer.tsx      # 3 Tabs: Outcome Time-Travel | Audit JSON Chain | Calibration Telemetry
            └── NewCaseModal.tsx      # Create custom multi-source cases live via form or .txt upload
~~~

---

## 2. Database Schema (`backend/app/models.py`)

Implement these 8 SQLAlchemy ORM tables:

1. **`source_registry`**
   - `source_type` (String PK): `BANK_STATEMENT_API`, `GST_FILING_PORTAL`, `CREDIT_BUREAU`, `COURT_REGISTRY`, `SELF_DECLARATION`, `BROKER_SUMMARY`
   - `display_name` (String)
   - `alpha` (Float)
   - `beta` (Float)
   - `reliability` (Float — always synced to $\frac{\alpha}{\alpha + \beta}$)
   - `total_claims_audited` (Integer, default `0`)
   - `failures_attributed` (Integer, default `0`)
   - `updated_at` (DateTime UTC)
   - **Initial Seed Priors:**
     - `BANK_STATEMENT_API`: `alpha=18.0`, `beta=2.0` (`reliability = 0.900`)
     - `GST_FILING_PORTAL`: `alpha=17.0`, `beta=2.0` (`reliability = 0.895`)
     - `CREDIT_BUREAU`: `alpha=16.0`, `beta=2.0` (`reliability = 0.889`)
     - `COURT_REGISTRY`: `alpha=15.0`, `beta=2.0` (`reliability = 0.882`)
     - `SELF_DECLARATION`: `alpha=6.0`, `beta=4.0` (`reliability = 0.600`)
     - `BROKER_SUMMARY`: `alpha=7.0`, `beta=3.0` (`reliability = 0.700` — starts moderately trusted so Act 3 visibly drops it)

2. **`system_calibration`** (Singleton row `id=1`)
   - `conflict_penalty_lambda` (Float, default `0.22`)
   - `calibration_penalty` (Float, default `0.0`)
   - `rolling_brier_score` (Float, default `0.0`)
   - `evaluated_outcomes_count` (Integer, default `0`)
   - `promoted_mandatory_fields_json` (JSON list of strings, default `[]`)
   - `updated_at` (DateTime UTC)

3. **`cases`**
   - `id` (String PK, e.g., `"case-01"` or UUID)
   - `case_code` (String, e.g., `"CASE-01"`)
   - `act_label` (String, e.g., `"Act 1 · Clean Approval"`)
   - `company_name` (String)
   - `loan_amount_lakhs` (Float)
   - `industry` (String)
   - `description` (Text)
   - `is_seed` (Boolean, default `False`)
   - `created_at` (DateTime UTC)

4. **`documents`**
   - `id` (String PK)
   - `case_id` (String FK -> `cases.id`)
   - `source_type` (String FK -> `source_registry.source_type`)
   - `title` (String)
   - `raw_text` (Text)
   - `content_hash` (String — SHA-256 of `raw_text`)
   - `document_date` (String ISO date)

5. **`claims`**
   - `id` (String PK)
   - `trace_id` (String FK -> `decision_traces.id`)
   - `case_id` (String FK -> `cases.id`)
   - `document_id` (String FK -> `documents.id`)
   - `source_type` (String)
   - `attribute` (String — canonical key)
   - `value_str` (String)
   - `numeric_value` (Float, nullable)
   - `bool_value` (Boolean, nullable)
   - `unit` (String)
   - `raw_quote` (Text — exact verbatim substring from `document.raw_text`)
   - `char_start` (Integer)
   - `char_end` (Integer)
   - `source_weight_snapshot` (Float — reliability weight of `source_type` at evaluation time)

6. **`evidence_edges`**
   - `id` (String PK)
   - `trace_id` (String FK -> `decision_traces.id`)
   - `case_id` (String FK -> `cases.id`)
   - `source_claim_id` (String FK -> `claims.id`)
   - `target_claim_id` (String FK -> `claims.id`)
   - `relation_type` (String: `SUPPORTS` | `CONTRADICTS` | `SUPERSEDES`)
   - `severity` (Float, `0.0` to `1.0`)
   - `divergence_pct` (Float, nullable)
   - `explanation` (Text)

7. **`decision_traces`** (Append-only cryptographic ledger)
   - `id` (String PK)
   - `case_id` (String FK -> `cases.id`)
   - `sequence_num` (Integer, strictly monotonically increasing `1, 2, 3, ...`)
   - `decision` (String: `APPROVE` | `REJECT` | `ESCALATE_TO_HUMAN`)
   - `confidence_score` (Float)
   - `confidence_breakdown_json` (JSON)
   - `policy_results_json` (JSON)
   - `missing_information_json` (JSON)
   - `precedent_citations_json` (JSON)
   - `sources_snapshot_json` (JSON — exact `(alpha, beta, reliability)` of sources at evaluation time)
   - `full_trace_json` (JSON — complete self-contained machine-readable trace)
   - `prev_hash` (String 64-char hex; `"0" * 64` for `sequence_num == 1`)
   - `curr_hash` (String 64-char hex; SHA-256 of `f"{prev_hash}:{canonical_json(full_trace_json)}"`)
   - `created_at` (DateTime UTC)

8. **`outcomes`** (Loop 2 Post-Decision Feedback & Attribution)
   - `id` (String PK)
   - `trace_id` (String FK -> `decision_traces.id`)
   - `case_id` (String FK -> `cases.id`)
   - `actual_outcome` (String: `REPAID` | `DEFAULTED`)
   - `actual_label` (Float: `1.0` for `REPAID`, `0.0` for `DEFAULTED`)
   - `post_mortem_notes` (Text)
   - `failed_attribute` (String, nullable)
   - `failed_source_type` (String, nullable)
   - `brier_error` (Float)
   - `root_causes_json` (JSON list of `{category, severity, explanation, node_ids, source_type}`)
   - `weight_deltas_json` (JSON list of `{target, metric, before, after}`)
   - `created_at` (DateTime UTC)

---

## 3. Exact 6-Stage Engine Logic & Mathematical Formulas

### Stage 1: Atomic Claim Extraction (`engine/extractor.py`)
Extract atomic claims per document with exact verbatim quote spans (`raw_quote`, `char_start`, `char_end`) mapped to these **7 canonical attributes**:
1. `annual_revenue_lakhs` (`float` — normalize Crores to Lakhs via `value * 100`, e.g., `₹4.2 Cr -> 420.0`)
2. `debt_to_equity` (`float` ratio, e.g., `1.2`)
3. `business_vintage_years` (`float`, e.g., `6.0`)
4. `credit_bureau_score` (`float`, 300–900)
5. `gst_compliance_active` (`bool`)
6. `active_litigation` (`bool`)
7. `cash_runway_months` (`float`, optional unless promoted to mandatory by Loop 2)

**Extraction Strategy:**
- If `GEMINI_API_KEY` or `OPENAI_API_KEY` is present and `USE_LLM_EXTRACTOR=true`, call structured JSON extraction and validate via Pydantic; locate `char_start`/`char_end` by finding `raw_quote` in `raw_text`.
- Otherwise (or on any API timeout/error), run the deterministic regex parser supporting patterns like `Annual Revenue: ₹420 Lakhs`, `Annualized Revenue: ₹3.8 Cr`, `Debt-to-Equity Ratio: 1.8`, `Business Vintage: 4 years`, `Credit Bureau Score: 785`, `GST Compliance: Active / Inactive`, `Active Litigation: None / Pending (₹45L ...)`, `Cash Runway: 9 months`.

### Stage 2: Evidence Graph & Conflict Detection (`engine/graph_builder.py`)
Group extracted claims by `attribute`. For every unordered pair `(c_i, c_j)` from distinct documents sharing the same `attribute`:
- **Numeric Attributes:**
  Compute relative divergence:
  ~~~python
  delta = abs(v_i - v_j) / max(abs(v_i), abs(v_j), 1e-6)
  ~~~
  - If `delta > 0.15`: emit `CONTRADICTS` edge with `severity = min(1.0, round(delta, 4))`, `divergence_pct = round(delta * 100, 1)`, and clear explanation (e.g., `"Revenue diverges by 44.7%: Self-Declaration states ₹380L vs Bank Statement ₹210L"`).
  - Else (`delta <= 0.15`): emit `SUPPORTS` edge with `severity = round(1.0 - delta, 4)`, `divergence_pct = round(delta * 100, 1)`.
- **Boolean Attributes:**
  - If `b_i != b_j`: emit `CONTRADICTS` edge with `severity = 1.0`, `divergence_pct = 100.0`.
  - Else: emit `SUPPORTS` edge with `severity = 1.0`, `divergence_pct = 0.0`.

**Consensus Value Resolution per Attribute:**
- **Numeric:** Reliability-weighted mean $\hat{v}_a = \frac{\sum w_{s_i} v_i}{\sum w_{s_i}}$.
- **Boolean:** Reliability-weighted vote, with a **conservative risk override**: if `attribute == "active_litigation"` and any high-trust source ($w_s \ge 0.80$) asserts `True`, set consensus to `True`. If `attribute == "gst_compliance_active"` and any high-trust source asserts `False`, set consensus to `False`.

### Stage 3: Deterministic Policy Engine & Missing-Info Auditor (`engine/policy_engine.py`)
Base mandatory attributes checklist:
~~~python
BASE_MANDATORY_ATTRIBUTES = [
    "annual_revenue_lakhs",
    "debt_to_equity",
    "business_vintage_years",
    "credit_bureau_score",
    "gst_compliance_active",
    "active_litigation",
]
~~~
Combine with `system_calibration.promoted_mandatory_fields_json` to form `all_mandatory_attributes`.

Evaluate 6 deterministic rules against consensus values:
1. `MIN_VINTAGE` (HARD): `business_vintage_years >= 2.0`
2. `MAX_DEBT_TO_EQUITY` (HARD): `debt_to_equity <= 3.0`
3. `MIN_CREDIT_SCORE` (HARD): `credit_bureau_score >= 680`
4. `GST_COMPLIANT` (HARD): `gst_compliance_active is True`
5. `NO_ACTIVE_LITIGATION` (HARD): `active_litigation is False`
6. `LOAN_TO_REVENUE_CAP` (HARD if ratio > `0.50`, SOFT warning if `0.35 < ratio <= 0.50`): `loan_amount_lakhs <= 0.35 * annual_revenue_lakhs`

For each rule, record:
- `rule_id`, `label`, `severity_type` (`HARD` | `SOFT`), `expression`, `observed_value`, `status` (`PASS` | `FAIL` | `MISSING_DATA`), `contested` (`bool` — true if the underlying attribute has a `CONTRADICTS` edge).
- Any attribute in `all_mandatory_attributes` absent from extracted claims is appended to `missing_information[]` with `{attribute, label, criticality: "CRITICAL", impact: "Blocks autonomous approval and lowers epistemic coverage"}`.

### Stage 4: Calibrated Confidence & Deterministic Decision Router (`engine/confidence.py`)
Compute every term explicitly and return all intermediate values for the UI Waterfall Chart:

1. **Corroborated Evidence Strength ($S_{\text{evidence}}$):**
   ~~~python
   mean_weight = sum(c.source_weight_snapshot for c in claims) / max(len(claims), 1)
   support_bonus = 0.04 * len([e for e in edges if e.relation_type == "SUPPORTS"])
   S_evidence = min(0.98, round(mean_weight + support_bonus, 4))
   ~~~
2. **Epistemic Coverage Ratio ($R_{\text{coverage}}$) & Missing Penalty ($P_{\text{missing}}$):**
   ~~~python
   present_mandatory = [a for a in all_mandatory_attributes if a in present_attributes]
   R_coverage = len(present_mandatory) / max(len(all_mandatory_attributes), 1)
   P_missing = round(S_evidence * (1.0 - R_coverage), 4)
   ~~~
3. **Conflict Severity Penalty ($P_{\text{conflict}}$):**
   ~~~python
   raw_conflict = 0.0
   for e in edges:
       if e.relation_type == "CONTRADICTS":
           w_i = claim_by_id[e.source_claim_id].source_weight_snapshot
           w_j = claim_by_id[e.target_claim_id].source_weight_snapshot
           raw_conflict += e.severity * (1.0 + abs(w_i - w_j))
   P_conflict = min(0.45, round(calibration.conflict_penalty_lambda * raw_conflict, 4))
   ~~~
4. **Precedent Source-Risk Penalty ($P_{\text{precedent}}$) & Precedent Citations:**
   Inspect all `source_type` values used in the current case. Query `outcomes` for prior failures attributed to any of those `source_type` values (`failures_attributed > 0`):
   ~~~python
   max_prior_failures = max((source_map[s].failures_attributed for s in case_source_types), default=0)
   P_precedent = min(0.18, round(0.08 * max_prior_failures, 4))
   ~~~
   For every prior failed outcome involving one of the active sources, append a structured precedent object to `precedent_citations[]`:
   `{case_code, company_name, trace_id, trace_hash, source_type, reason, penalty_applied}`.
5. **Calibration Drift Penalty ($P_{\text{calibration}}$):**
   `P_calibration = round(calibration.calibration_penalty, 4)`
6. **Final Calibrated Confidence Score ($C$):**
   ~~~python
   final_score = max(0.05, min(0.99, round(S_evidence - P_missing - P_conflict - P_precedent - P_calibration, 4)))
   ~~~

**Deterministic Decision Routing Rules:**
1. If any HARD rule has `status == "FAIL"` AND `contested == False`:
   -> `REJECT`
2. Else if `len(missing_information) > 0` OR `final_score < 0.72` OR any `CONTRADICTS` edge has `severity >= 0.35` OR any HARD rule has `status == "FAIL"` (contested):
   -> `ESCALATE_TO_HUMAN`
3. Else:
   -> `APPROVE`

### Stage 5: Tamper-Evident Audit Chain (`engine/audit_chain.py`)
- Assemble `full_trace_json` containing: `schema_version: "1.0"`, `trace_id`, `sequence_num`, `timestamp_utc`, `case_meta`, `sources_snapshot`, `claims`, `evidence_edges`, `policy_results`, `missing_information`, `confidence_breakdown`, `precedent_citations`, `decision`, `routing_reason`.
- Serialize using `json.dumps(full_trace_json, sort_keys=True, separators=(",", ":"))`.
- Fetch `prev_hash` from the highest `sequence_num` row in `decision_traces` (or `"0" * 64` if none).
- Compute `curr_hash = hashlib.sha256(f"{prev_hash}:{canonical_str}".encode("utf-8")).hexdigest()`.
- `verify_chain(db)` iterates all `decision_traces` ordered by `sequence_num ASC`, checks `trace.prev_hash == expected_prev_hash`, recomputes SHA-256 over `trace.full_trace_json`, and returns `{valid: bool, total_traces: int, latest_hash: str, broken_at_sequence: int | None}`.

### Stage 6: Loop 2 — Outcome Ingestion & Backward Error Attribution (`engine/attribution.py`)
Triggered by `POST /api/traces/{trace_id}/outcome`.
Input payload: `{actual_outcome: "REPAID" | "DEFAULTED", post_mortem_notes: str, failed_attribute?: str, failed_source_type?: str}`.

1. Compute `actual_label = 1.0 if actual_outcome == "REPAID" else 0.0`.
2. Compute predicted repayment probability:
   `p_pred = trace.confidence_score if trace.decision == "APPROVE" else (1.0 - trace.confidence_score)`.
3. Compute **Brier Error**: `brier_error = round((p_pred - actual_label) ** 2, 4)`.
4. Update `system_calibration`:
   ~~~python
   n = cal.evaluated_outcomes_count
   cal.rolling_brier_score = round(((cal.rolling_brier_score * n) + brier_error) / (n + 1), 4)
   cal.evaluated_outcomes_count = n + 1
   if cal.rolling_brier_score > 0.18:
       cal.calibration_penalty = min(0.15, round((cal.rolling_brier_score - 0.18) * 0.5, 4))
   else:
       cal.calibration_penalty = 0.0
   ~~~
5. **If Outcome CONFIRMS Decision** (`APPROVE` + `REPAID`, or `REJECT` + `DEFAULTED`):
   - Reward unique contributing sources: `alpha += 1.0`, recompute `reliability = alpha / (alpha + beta)`.
   - Record positive `weight_deltas` and empty `root_causes`.
6. **If Outcome CONTRADICTS Decision** (e.g., `APPROVE` followed by `DEFAULTED`):
   Run backward attribution across 4 explicit buckets:
   - **Bucket 1 — `SOURCE_FAILURE`:**
     - Find culprit source: use `failed_source_type` if provided; otherwise locate claims matching `failed_attribute` (or any claim participating in a `CONTRADICTS` edge) and pick the claim with the lowest `source_weight_snapshot`.
     - Update that source in `source_registry`: `beta += 4.5`, `failures_attributed += 1`, `reliability = round(alpha / (alpha + beta), 4)`.
     - Record `root_causes` entry with exact culprit `node_ids` and `weight_deltas` (`before -> after`).
   - **Bucket 2 — `CONFLICT_MISHANDLING`:**
     - If the trace contained one or more `CONTRADICTS` edges that did not prevent approval:
       Increase `cal.conflict_penalty_lambda = min(0.45, round(cal.conflict_penalty_lambda + 0.08, 4))`.
       Record `root_causes` entry + lambda delta.
   - **Bucket 3 — `BLIND_SPOT_MISSING_INFO`:**
     - If `missing_information` was non-empty OR `failed_attribute` is a valid attribute not present in the trace's claims (e.g., `cash_runway_months`):
       Add that attribute to `cal.promoted_mandatory_fields_json` and record `root_causes` entry.
   - **Bucket 4 — `CALIBRATION_DRIFT`:**
     - If `brier_error > 0.25`:
       Record `root_causes` entry citing the Brier error and updated `calibration_penalty`.

---

## 4. Pre-Seeded 4-Act Hackathon Demo Data (`backend/app/seed_data.py`)

Seed these exact 4 cases on startup (and on `POST /api/demo/reset`). On startup/reset, automatically evaluate **CASE-01**, **CASE-02**, and **CASE-03** in sequence so the audit chain starts with 3 verified blocks, while leaving **CASE-04** unevaluated (ready for the user to click **"Run Audit Engine"** live during Act 4 after injecting Act 3's default—OR allow evaluating/re-evaluating any case anytime).

### Act 1 — `CASE-01`: Apex Logistics Pvt Ltd (Clean `APPROVE`)
- **Loan Requested:** `₹60 Lakhs` | **Industry:** Cold-Chain Logistics
- **Documents:**
  1. `SELF_DECLARATION` (*Loan Application Form*):
     `"Applicant: Apex Logistics Pvt Ltd. Annual Revenue: ₹420 Lakhs. Debt-to-Equity Ratio: 1.2. Business Vintage: 6 years. Active Litigation: None. Requested working capital facility: ₹60 Lakhs."`
  2. `BANK_STATEMENT_API` (*Verified 12-Month Bank Cashflow Feed*):
     `"Account verified via Bank API. Annual Revenue: ₹405 Lakhs based on net business credits. Cash Runway: 9 months."`
  3. `GST_FILING_PORTAL` (*GSTR-3B Annual Summary*):
     `"GSTIN Verified. Annual Revenue: ₹412 Lakhs. GST Compliance: Active with 12/12 timely filings."`
  4. `CREDIT_BUREAU` (*Commercial Bureau Report*):
     `"Credit Bureau Score: 785. Active Litigation: None. Zero overdue facilities."`
- **Expected Outcome:** All green `SUPPORTS` edges, 0 conflicts, 0 missing fields, Confidence ~`0.89–0.94`, Verdict **`APPROVE`**.

### Act 2 — `CASE-02`: Orion Textiles Exports (Conflicts + Missing Info -> `ESCALATE_TO_HUMAN`)
- **Loan Requested:** `₹85 Lakhs` | **Industry:** Textile Manufacturing
- **Documents:**
  1. `SELF_DECLARATION` (*Loan Application Form*):
     `"Applicant: Orion Textiles Exports. Annual Revenue: ₹380 Lakhs. Debt-to-Equity Ratio: 1.8. Business Vintage: 4 years. Active Litigation: None."`
  2. `BANK_STATEMENT_API` (*Verified 12-Month Bank Cashflow Feed*):
     `"Account verified via Bank API. Annual Revenue: ₹210 Lakhs based on actual commercial inflows. Cash Runway: 4 months."`
  3. `GST_FILING_PORTAL` (*GSTR-3B Annual Summary*):
     `"GSTIN Verified. GST Compliance: Active."`
  4. `COURT_REGISTRY` (*eCourts Litigation Feed*):
     `"Active Litigation: Pending commercial arbitration of ₹45 Lakhs filed by raw-material supplier."`
  *(Intentionally OMIT `CREDIT_BUREAU` document!)*
- **Expected Outcome:** 2 crimson `CONTRADICTS` edges (`annual_revenue_lakhs` 44.7% gap; `active_litigation` boolean clash), `credit_bureau_score` flagged as `CRITICAL MISSING`, Confidence drops to ~`0.35–0.48`, Verdict **`ESCALATE_TO_HUMAN`**.

### Act 3 — `CASE-03`: Nova Agro Processors (Initially `APPROVE` -> Inject `DEFAULTED` -> Loop 2 Attribution)
- **Loan Requested:** `₹55 Lakhs` | **Industry:** Agri-Processing
- **Documents:**
  1. `BROKER_SUMMARY` (*DSA / Channel Partner Credit Memo*):
     `"Broker underwriting summary for Nova Agro Processors. Annual Revenue: ₹310 Lakhs. Debt-to-Equity Ratio: 1.6. Business Vintage: 4 years. Active Litigation: None."`
  2. `BANK_STATEMENT_API` (*Verified 12-Month Bank Cashflow Feed*):
     `"Account verified via Bank API. Annual Revenue: ₹250 Lakhs across operating accounts."`
  3. `GST_FILING_PORTAL` (*GSTR-3B Annual Summary*):
     `"GSTIN Verified. GST Compliance: Active."`
  4. `CREDIT_BUREAU` (*Commercial Bureau Report*):
     `"Credit Bureau Score: 740. Active Litigation: None."`
- **Expected Initial Evaluation:** Mild revenue conflict (19.4%, below the 35% hard-escalation severity cap) with initially trusted `BROKER_SUMMARY` (0.70) -> Confidence clears ~`0.75–0.79` -> Verdict **`APPROVE`**.
- **Act 3 Demo Trigger:** User injects `DEFAULTED` with preset post-mortem: `"Post-default forensic audit revealed BROKER_SUMMARY revenue figures were inflated by 24% using circular invoices."` (`failed_source_type: "BROKER_SUMMARY"`, `failed_attribute: "annual_revenue_lakhs"`).
  - Loop 2 fires `SOURCE_FAILURE (BROKER_SUMMARY)` + `CONFLICT_MISHANDLING` + `CALIBRATION_DRIFT`.
  - `BROKER_SUMMARY` reliability drops visibly (`0.70 -> 0.483`).
  - `conflict_penalty_lambda` increases (`0.22 -> 0.30`).

### Act 4 — `CASE-04`: Zenith Foods Distributors (Post-Learning Proof -> Auto-Flips to `ESCALATE_TO_HUMAN`)
- **Loan Requested:** `₹58 Lakhs` | **Industry:** FMCG Distribution
- **Documents:**
  1. `BROKER_SUMMARY` (*DSA / Channel Partner Credit Memo*):
     `"Broker underwriting summary for Zenith Foods Distributors. Annual Revenue: ₹320 Lakhs. Debt-to-Equity Ratio: 1.5. Business Vintage: 5 years. Active Litigation: None."`
  2. `BANK_STATEMENT_API` (*Verified 12-Month Bank Cashflow Feed*):
     `"Account verified via Bank API. Annual Revenue: ₹255 Lakhs across primary current account."`
  3. `GST_FILING_PORTAL` (*GSTR-3B Annual Summary*):
     `"GSTIN Verified. GST Compliance: Active."`
  4. `CREDIT_BUREAU` (*Commercial Bureau Report*):
     `"Credit Bureau Score: 745. Active Litigation: None."`
- **Expected Post-Act-3 Evaluation:** Using the updated `BROKER_SUMMARY` trust (`0.483`), higher `conflict_penalty_lambda` (`0.30`), `P_precedent` (`0.08`), and `P_calibration`, confidence automatically drops from ~`0.77` to ~`0.48–0.56`, flipping the decision from `APPROVE` to **`ESCALATE_TO_HUMAN`**, and rendering a **Precedent Citation Banner** linking `CASE-03 (Nova Agro Processors)` and its SHA-256 hash!

---

## 5. REST API Specification (`backend/app/routes.py`)

Expose under `/api` with CORS enabled for `http://localhost:5173` and `*`:
- `GET /api/cases` — List all cases with latest trace summary (`decision`, `confidence_score`, `conflict_count`, `missing_count`, `has_outcome`, `trace_count`).
- `GET /api/cases/{case_id}` — Full case payload: metadata, documents, latest trace (with `claims`, `evidence_edges`, `confidence_breakdown`, `policy_results`, `missing_information`, `precedent_citations`, `full_trace_json`), all trace history for that case, and linked `outcomes`.
- `POST /api/cases` — Create a custom case `{company_name, loan_amount_lakhs, industry, description, documents: [{source_type, title, raw_text}]}` and immediately run Loop 1.
- `POST /api/cases/{case_id}/evaluate` — Execute Loop 1 on an existing case using CURRENT `source_registry` and `system_calibration`, appending a new hash-chained `decision_trace`.
- `POST /api/traces/{trace_id}/outcome` — Execute Loop 2 outcome ingestion + backward error attribution; return `{outcome, updated_sources, updated_calibration}`.
- `GET /api/sources` — Return all rows in `source_registry` sorted by reliability descending.
- `GET /api/calibration` — Return `system_calibration` + array of all historical outcome telemetry points (`case_code`, `predicted_confidence`, `actual_label`, `brier_error`, `created_at`).
- `GET /api/audit/verify-chain` — Cryptographically verify every trace from `sequence_num = 1` to `N`.
- `POST /api/demo/reset` — Wipe tables, restore default Bayesian priors & calibration, re-seed Acts 1–4, and pre-evaluate Acts 1–3 cleanly.

---

## 6. Frontend UI & Design System (`/frontend`)

Build an executive, financial-grade dark-mode investigation cockpit—crisp borders, zero cluttered boilerplate, tabular numbers, immediate visual hierarchy:

### Visual Tokens
- **Background Canvas:** `#0A0A0A`
- **Elevated Surface / Panels:** `#141414` with `1px solid #262626` borders (hover border `#3A3A3A`)
- **Typography:** Clean sans-serif (`Inter`) for labels/prose; monospace (`JetBrains Mono` / `ui-monospace`, `tabular-nums`) for all confidence scores, INR currency, percentages, rule thresholds, and SHA-256 digests.
- **Semantic Accents:**
  - `APPROVE` / `SUPPORTS` / `PASS` / Verified Chain: Emerald `#10B981`
  - `ESCALATE_TO_HUMAN` / `MISSING_DATA` / Precedent Warning: Amber `#FFB700` & Deep Amber `#FF6F00`
  - `REJECT` / `CONTRADICTS` / `SOURCE_FAILURE` / Fault Ring: Crimson `#EF4444`

### 4-Panel Cockpit Layout
1. **Top Header Bar (`HeaderBar.tsx`):**
   - Brand mark: **TrustChain AI** + subtitle `Self-Auditing Decision Engine`
   - Clickable **SHA-256 Chain Status Pill**: green pulsing dot + `Chain Verified · N Traces` (click triggers `GET /api/audit/verify-chain` and flashes verification confirmation)
   - **`+ Custom Case`** button (opens `NewCaseModal.tsx`)
   - **`Reset 4-Act Demo`** button (calls `POST /api/demo/reset` and resets UI state cleanly)

2. **Left Sidebar (`LeftSidebar.tsx`, ~280px fixed width):**
   - **Section A — Underwriting Cases (Acts 1–4 + Custom):**
     - Clickable cards showing `case_code`, `act_label`, `company_name`, loan amount (`₹60L`), and color-coded decision pill (`APPROVE` / `ESCALATE` / `REJECT` / `PENDING AUDIT`).
     - Prominent action button on the selected case: **`Run Audit Engine`** (for unevaluated cases like Act 4) or **`Re-Evaluate with Live Weights`** (to visually prove how updated weights change decisions).
   - **Section B — Live Source Trust Registry:**
     - Displays all 6 sources with progress bar, reliability percentage (`90.0%`), Beta parameters `Beta(18.0, 2.0)`, and `failures_attributed` count.
     - Whenever Loop 2 changes a source's reliability, animate a crisp crimson/emerald delta pill (e.g., `-21.7%`) next to that source.

3. **Center Interactive Evidence Graph (`EvidenceGraph.tsx`, flex-grow):**
   - Powered by `@xyflow/react` with pan/zoom, `Background` dot grid (`#1F1F1F`), and `Controls`.
   - Deterministic 3-column left-to-right layout (no overlapping nodes):
     - **Column 1 (x = 40): Source Nodes** — displays source display name + snapshot trust badge (`Trust 0.70`). If Loop 2 attributed `SOURCE_FAILURE` to this source on the current trace, render a glowing red `FAULT ATTRIBUTED` border.
     - **Column 2 (x = 340): Atomic Claim Nodes** — displays attribute label, formatted value (`₹380L`, `Active Litigation: Yes`), and source badge. Also renders **dashed amber Phantom Nodes** for every entry in `missing_information[]` (`MISSING: Credit Bureau Score`).
     - **Column 3 (x = 680): Policy & Verdict Hub Nodes** — displays each policy rule (`PASS` / `FAIL` / `MISSING`) converging into the final Decision Node.
   - **Edges:**
     - Source -> Claim: subtle slate `#525252` provenance edge.
     - Claim <-> Claim (`SUPPORTS`): solid emerald `#10B981` edge.
     - Claim <-> Claim (`CONTRADICTS`): **animated crimson `#EF4444` dashed edge** with a high-contrast floating label badge (e.g., `CONFLICT · 44.7% GAP`).
   - **Floating Provenance Inspector:** Clicking any Claim Node slides open a compact overlay card displaying exact `raw_quote` highlighted inside its parent document context, character offsets (`chars 41–68`), document title, and source reliability snapshot.

4. **Right Audit Panel (`RightAuditPanel.tsx`, ~370px fixed width):**
   - **Verdict Hero Card:** Large semantic verdict badge (`APPROVE` / `ESCALATE_TO_HUMAN` / `REJECT`), large monospace Calibrated Confidence readout (`76.2%`), and one-line deterministic routing reason.
   - **Precedent Citation Banner** (conditionally rendered whenever `precedent_citations.length > 0`): Amber-bordered alert card showing *"Confidence penalized -8.0% citing prior SOURCE_FAILURE on CASE-03 (Nova Agro Processors) · Hash `a4f9c2...`"* with a button to jump directly to the cited case.
   - **Confidence Waterfall Chart (`recharts`):** Horizontal or vertical waterfall bar chart cleanly breaking down:
     `Base Evidence` -> `- Missing Info` -> `- Conflict` -> `- Precedent` -> `- Calibration` -> `= Final Score`.
   - **Policy Constraints & Missing Info Checklist:** Compact rows showing Pass (green), Fail (red), or Missing (amber) icons, rule expression, and consensus observed value.

5. **Bottom Collapsible Drawer (`BottomDrawer.tsx`, toggleable height):**
   - **Tab 1 — Outcome Time-Travel & Error Attribution:**
     - One-click Act 3 Demo Preset button (shown on `CASE-03` when no outcome is recorded yet): **`Simulate Post-Decision Default (Fabricated Broker Revenue)`**.
     - General outcome form: `REPAID` vs `DEFAULTED` toggle, optional culprit source/attribute selector, post-mortem notes input, and **`Submit Outcome & Run Attribution`** button.
     - Once an outcome is recorded, renders the **Error Attribution Report**: Brier Error score, Root Cause classification badges (`SOURCE_FAILURE`, `CONFLICT_MISHANDLING`, `BLIND_SPOT_MISSING_INFO`, `CALIBRATION_DRIFT`), and a **Before -> After Weight Diff Table**.
   - **Tab 2 — Tamper-Evident Audit Trail (JSON & Hash Chain):**
     - Visual horizontal hash-chain strip (`#1 prev -> curr` -> `#2 prev -> curr` -> `#3 ...`) highlighting the active trace.
     - Pretty-printed machine-readable `full_trace_json` viewer with **`Copy JSON`** and **`Download .json`** buttons.
   - **Tab 3 — Calibration Telemetry:**
     - Summary KPI pills: `Rolling Brier Score`, `Conflict Penalty (λ)`, `Calibration Drift Penalty`, `Outcomes Audited`.
     - Recharts chart comparing Predicted Confidence vs. Actual Outcome across recorded outcomes.

6. **Custom Case Modal (`NewCaseModal.tsx`):**
   - Lets judges/users enter a company name, loan amount, and add 2–4 source documents (choosing `source_type` + pasting text or uploading `.txt` files), then submits to `POST /api/cases` and immediately visualizes the generated Evidence Graph and Audit Trail.

---

## 7. Automated Verification Checklist

Before concluding, run `pytest backend/tests/test_pipeline.py` and confirm every assertion passes:
1. `CASE-01` evaluates to `APPROVE` with `confidence_score >= 0.85`, `0` conflicts, `0` missing fields.
2. `CASE-02` detects `2` `CONTRADICTS` edges (`annual_revenue_lakhs` and `active_litigation`), flags `credit_bureau_score` as missing, and outputs `ESCALATE_TO_HUMAN`.
3. `CASE-03` initially evaluates to `APPROVE` (`confidence_score >= 0.72`). Injecting `DEFAULTED` triggers `SOURCE_FAILURE` on `BROKER_SUMMARY` (dropping its reliability below `0.55`) and `CONFLICT_MISHANDLING` (increasing `conflict_penalty_lambda` from `0.22` to `0.30`).
4. Evaluating `CASE-04` *after* `CASE-03`'s default produces `ESCALATE_TO_HUMAN`, drops `confidence_score` below `0.62`, and populates `precedent_citations` with `CASE-03`'s exact trace hash.
5. `GET /api/audit/verify-chain` returns `valid == True` across all traces.
6. Frontend compiles cleanly via `cd frontend && npm run build` with zero TypeScript or bundler errors.