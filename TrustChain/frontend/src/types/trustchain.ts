export type Decision = "APPROVE" | "REJECT" | "ESCALATE_TO_HUMAN";

export interface CaseListItem {
  id: string;
  case_code: string;
  act_label: string;
  company_name: string;
  loan_amount_lakhs: number;
  industry: string;
  description: string;
  is_seed: boolean;
  decision: Decision | null;
  confidence_score: number | null;
  conflict_count: number;
  missing_count: number;
  has_outcome: boolean;
  trace_count: number;
}

export interface DocumentOut {
  id: string;
  case_id: string;
  source_type: string;
  title: string;
  raw_text: string;
  content_hash: string;
  document_date: string;
}

export interface ClaimOut {
  id: string;
  document_id: string;
  source_type: string;
  attribute: string;
  value_str: string;
  numeric_value: number | null;
  bool_value: boolean | null;
  unit: string;
  raw_quote: string;
  char_start: number;
  char_end: number;
  source_weight_snapshot: number;
}

export interface EdgeOut {
  id: string;
  source_claim_id: string;
  target_claim_id: string;
  relation_type: "SUPPORTS" | "CONTRADICTS" | "SUPERSEDES";
  severity: number;
  divergence_pct: number | null;
  explanation: string;
}

export interface PolicyResult {
  rule_id: string;
  label: string;
  severity_type: "HARD" | "SOFT";
  expression: string;
  observed_value: unknown;
  status: "PASS" | "FAIL" | "MISSING_DATA";
  contested: boolean;
}

export interface MissingInfo {
  attribute: string;
  label: string;
  criticality: string;
  impact: string;
}

export interface PrecedentCitation {
  case_code: string;
  company_name: string;
  trace_id: string;
  trace_hash: string;
  source_type: string;
  reason: string;
  penalty_applied: number;
}

export interface WaterfallStep {
  label: string;
  delta: number;
  running: number;
}

export interface ConfidenceBreakdown {
  S_evidence: number;
  mean_weight: number;
  support_bonus: number;
  R_coverage: number;
  P_missing: number;
  P_conflict: number;
  raw_conflict: number;
  P_precedent: number;
  P_calibration: number;
  final_score: number;
  routing_reason: string;
  waterfall: WaterfallStep[];
}

export interface TraceDetail {
  id: string;
  case_id: string;
  sequence_num: number;
  decision: Decision;
  confidence_score: number;
  confidence_breakdown: ConfidenceBreakdown;
  policy_results: PolicyResult[];
  missing_information: MissingInfo[];
  precedent_citations: PrecedentCitation[];
  sources_snapshot: Record<string, SourceSnapshot>;
  claims: ClaimOut[];
  evidence_edges: EdgeOut[];
  full_trace_json: Record<string, unknown>;
  prev_hash: string;
  curr_hash: string;
  created_at: string;
  routing_reason: string;
}

export interface SourceSnapshot {
  alpha: number;
  beta: number;
  reliability: number;
  display_name: string;
  failures_attributed: number;
}

export interface TraceSummary {
  id: string;
  case_id: string;
  sequence_num: number;
  decision: Decision;
  confidence_score: number;
  prev_hash: string;
  curr_hash: string;
  created_at: string;
  routing_reason: string;
}

export interface RootCause {
  category: string;
  severity: number;
  explanation: string;
  node_ids: string[];
  source_type: string | null;
}

export interface WeightDelta {
  target: string;
  metric: string;
  before: number;
  after: number;
}

export interface OutcomeOut {
  id: string;
  trace_id: string;
  case_id: string;
  actual_outcome: "REPAID" | "DEFAULTED";
  actual_label: number;
  post_mortem_notes: string;
  failed_attribute: string | null;
  failed_source_type: string | null;
  brier_error: number;
  root_causes: RootCause[];
  weight_deltas: WeightDelta[];
  created_at: string;
}

export interface CaseDetail {
  id: string;
  case_code: string;
  act_label: string;
  company_name: string;
  loan_amount_lakhs: number;
  industry: string;
  description: string;
  is_seed: boolean;
  created_at: string;
  documents: DocumentOut[];
  latest_trace: TraceDetail | null;
  traces: TraceSummary[];
  outcomes: OutcomeOut[];
}

export interface SourceOut {
  source_type: string;
  display_name: string;
  alpha: number;
  beta: number;
  reliability: number;
  total_claims_audited: number;
  failures_attributed: number;
  updated_at: string;
}

export interface CalibrationOut {
  conflict_penalty_lambda: number;
  calibration_penalty: number;
  rolling_brier_score: number;
  evaluated_outcomes_count: number;
  promoted_mandatory_fields: string[];
  updated_at: string;
  telemetry: Array<{
    case_code: string;
    predicted_confidence: number | null;
    actual_label: number;
    brier_error: number;
    created_at: string;
  }>;
}

export interface ChainVerify {
  valid: boolean;
  total_traces: number;
  latest_hash: string;
  broken_at_sequence: number | null;
}

export interface ChainBlock {
  id: string;
  case_id: string;
  case_code: string;
  company_name: string;
  sequence_num: number;
  decision: Decision;
  confidence_score: number;
  prev_hash: string;
  curr_hash: string;
  created_at: string;
}

export interface DocumentIn {
  source_type: string;
  title: string;
  raw_text: string;
}

export interface CaseCreate {
  company_name: string;
  loan_amount_lakhs: number;
  industry: string;
  description: string;
  documents: DocumentIn[];
}

export interface OutcomeIn {
  actual_outcome: "REPAID" | "DEFAULTED";
  post_mortem_notes: string;
  failed_attribute?: string;
  failed_source_type?: string;
}

export interface OutcomeResponse {
  outcome: OutcomeOut;
  updated_sources: SourceOut[];
  updated_calibration: {
    conflict_penalty_lambda: number;
    calibration_penalty: number;
    rolling_brier_score: number;
    evaluated_outcomes_count: number;
    promoted_mandatory_fields: string[];
  };
}

export const SOURCE_TYPES = [
  "BANK_STATEMENT_API",
  "GST_FILING_PORTAL",
  "CREDIT_BUREAU",
  "COURT_REGISTRY",
  "SELF_DECLARATION",
  "BROKER_SUMMARY",
] as const;

export const ATTRIBUTE_LABELS: Record<string, string> = {
  annual_revenue_lakhs: "Annual Revenue",
  debt_to_equity: "Debt-to-Equity",
  business_vintage_years: "Business Vintage",
  credit_bureau_score: "Credit Bureau Score",
  gst_compliance_active: "GST Compliance",
  active_litigation: "Active Litigation",
  cash_runway_months: "Cash Runway",
};
