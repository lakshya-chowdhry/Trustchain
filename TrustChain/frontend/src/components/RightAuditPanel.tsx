import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, CheckCircle2, MinusCircle, XCircle } from "lucide-react";
import type { CaseDetail, PolicyResult } from "../types/trustchain";

interface Props {
  detail: CaseDetail | null;
  onJumpCase: (caseCode: string) => void;
}

function verdictColor(decision: string) {
  if (decision === "APPROVE") return "text-approve border-approve/40";
  if (decision === "REJECT") return "text-reject border-reject/40";
  return "text-escalate border-escalate/40";
}

function formatObserved(rule: PolicyResult): string {
  const val = rule.observed_value;
  if (val === null || val === undefined) return "Missing";
  if (rule.rule_id === "LOAN_TO_REVENUE_CAP" && typeof val === "object") {
    const obj = val as { loan_amount_lakhs?: number; annual_revenue_lakhs?: number; ratio?: number };
    const ratioPct = ((obj.ratio ?? 0) * 100).toFixed(1);
    return `₹${obj.loan_amount_lakhs ?? 0}L / ₹${Number(obj.annual_revenue_lakhs ?? 0).toFixed(0)}L (${ratioPct}%)`;
  }
  if (rule.rule_id === "MIN_VINTAGE" && typeof val === "number") return `${val.toFixed(1)} yrs`;
  if (rule.rule_id === "MAX_DEBT_TO_EQUITY" && typeof val === "number") return `${val.toFixed(2)}x`;
  if (rule.rule_id === "MIN_CREDIT_SCORE" && typeof val === "number") return `${Math.round(val)}`;
  if (rule.rule_id === "GST_COMPLIANT") return val ? "Active" : "Inactive";
  if (rule.rule_id === "NO_ACTIVE_LITIGATION") return val ? "Pending / Active" : "None";
  return String(val);
}

export default function RightAuditPanel({ detail, onJumpCase }: Props) {
  const trace = detail?.latest_trace;
  if (!detail || !trace) {
    return (
      <aside className="w-[370px] shrink-0 border-l border-line bg-panel p-4 text-sm text-neutral-500">
        No audit trace yet.
      </aside>
    );
  }
  const waterfall = trace.confidence_breakdown.waterfall ?? [];
  let running = 0;
  const chartData = waterfall.map((step) => {
    const isTotal = step.label === "Final Score" || step.label === "Base Evidence";
    if (step.label === "Base Evidence") {
      const val = Number((step.delta * 100).toFixed(1));
      running = val;
      return {
        name: "Base",
        base: 0,
        bar: val,
        rawDelta: val,
        color: "#10B981",
      };
    }
    if (step.label === "Final Score") {
      const val = Number((step.running * 100).toFixed(1));
      return {
        name: "Final",
        base: 0,
        bar: val,
        rawDelta: val,
        color: trace.decision === "APPROVE" ? "#10B981" : trace.decision === "REJECT" ? "#EF4444" : "#FFB700",
      };
    }
    const deltaPct = Number((step.delta * 100).toFixed(1));
    const nextRunning = Math.max(0, Number((running + deltaPct).toFixed(1)));
    const base = isTotal ? 0 : Math.min(running, nextRunning);
    const bar = Math.abs(Number((running - nextRunning).toFixed(1)));
    running = nextRunning;
    return {
      name: step.label.replace(" Info", ""),
      base,
      bar: bar === 0 ? 0.4 : bar,
      rawDelta: deltaPct,
      color: deltaPct === 0 ? "#3A3A3A" : "#EF4444",
    };
  });

  return (
    <aside className="flex w-[370px] shrink-0 flex-col overflow-y-auto border-l border-line bg-panel">
      <div className={`m-3 rounded-md border bg-canvas p-4 ${verdictColor(trace.decision)}`}>
        <div className="text-[10px] uppercase tracking-[0.16em] text-neutral-500">Verdict</div>
        <div className="mt-1 text-xl font-semibold">{trace.decision.replace(/_/g, " ")}</div>
        <div className="mt-2 font-mono text-3xl tabular">
          {(trace.confidence_score * 100).toFixed(1)}%
        </div>
        <div className="mt-2 text-[11px] leading-5 text-neutral-400">{trace.routing_reason}</div>
      </div>

      {trace.precedent_citations.length > 0 && (
        <div className="mx-3 mb-3 rounded-md border border-escalate/40 bg-escalate/5 p-3">
          <div className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wide text-escalate">
            <AlertTriangle className="h-3.5 w-3.5" /> Precedent Citation
          </div>
          {trace.precedent_citations.map((p) => (
            <div key={`${p.trace_id}-${p.source_type}`} className="mt-2 text-[11px] leading-5 text-neutral-300">
              Confidence penalized -{(p.penalty_applied * 100).toFixed(1)}% citing prior SOURCE_FAILURE on{" "}
              {p.case_code} ({p.company_name}) · Hash{" "}
              <code className="rounded bg-canvas px-1 py-0.5 font-mono text-[10px] text-escalate">
                {p.trace_hash.slice(0, 8)}...
              </code>
              <button
                className="mt-2 block text-[11px] text-escalate underline"
                onClick={() => onJumpCase(p.case_code)}
              >
                Jump to cited case
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="mx-3 mb-3 rounded-md border border-line p-3">
        <div className="mb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-neutral-500">
          Confidence Waterfall
        </div>
        <div className="h-48">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} layout="vertical" margin={{ left: 4, right: 12, top: 4, bottom: 4 }}>
              <CartesianGrid stroke="#262626" strokeDasharray="3 3" />
              <XAxis type="number" domain={[0, 100]} stroke="#737373" tick={{ fontSize: 10 }} unit="%" />
              <YAxis type="category" dataKey="name" width={78} stroke="#737373" tick={{ fontSize: 10 }} />
              <Tooltip
                contentStyle={{ background: "#141414", border: "1px solid #262626", fontSize: 12 }}
                formatter={(_value, _name, item) => {
                  const raw = (item?.payload as { rawDelta?: number } | undefined)?.rawDelta ?? 0;
                  return [`${raw > 0 ? "+" : ""}${raw.toFixed(1)}%`, "Step"];
                }}
              />
              <Bar dataKey="base" stackId="wf" fill="transparent" isAnimationActive={false} />
              <Bar dataKey="bar" stackId="wf" radius={3}>
                {chartData.map((entry) => (
                  <Cell key={entry.name} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="mx-3 mb-3 rounded-md border border-line p-3">
        <div className="mb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-neutral-500">
          Policy Constraints
        </div>
        <div className="space-y-2.5">
          {trace.policy_results.map((rule) => {
            const Icon =
              rule.status === "PASS" ? CheckCircle2 : rule.status === "FAIL" ? XCircle : MinusCircle;
            const color =
              rule.status === "PASS" ? "text-approve" : rule.status === "FAIL" ? "text-reject" : "text-escalate";
            return (
              <div key={rule.rule_id} className="flex gap-2 text-[11px]">
                <Icon className={`mt-0.5 h-3.5 w-3.5 shrink-0 ${color}`} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium">{rule.label}</span>
                    <div className="flex items-center gap-1.5">
                      {rule.contested && (
                        <span className="rounded bg-escalate/15 px-1 py-0.5 font-mono text-[9px] text-escalate">
                          CONTESTED
                        </span>
                      )}
                      <span className={`font-mono text-[10px] ${color}`}>{rule.status}</span>
                    </div>
                  </div>
                  <div className="flex items-center justify-between gap-2 font-mono text-[10px] text-neutral-500">
                    <span className="truncate">{rule.expression}</span>
                    <span className="shrink-0 tabular text-neutral-300">{formatObserved(rule)}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
        {trace.missing_information.length > 0 && (
          <div className="mt-3 space-y-1">
            {trace.missing_information.map((m) => (
              <div key={m.attribute} className="rounded border border-escalate/30 px-2 py-1 text-[11px] text-escalate">
                MISSING: {m.label}
              </div>
            ))}
          </div>
        )}
      </div>
    </aside>
  );
}
