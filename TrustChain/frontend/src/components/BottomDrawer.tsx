import { useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChevronDown, ChevronUp, Copy, Download } from "lucide-react";
import type { CalibrationOut, CaseDetail, ChainBlock, OutcomeIn, SourceOut } from "../types/trustchain";
import { ATTRIBUTE_LABELS } from "../types/trustchain";

interface Props {
  open: boolean;
  onToggle: () => void;
  detail: CaseDetail | null;
  calibration: CalibrationOut | null;
  sources: SourceOut[];
  chainBlocks: ChainBlock[];
  onSelectCase: (caseId: string) => void;
  onSubmitOutcome: (payload: OutcomeIn) => Promise<void>;
}

export default function BottomDrawer({
  open,
  onToggle,
  detail,
  calibration,
  sources,
  chainBlocks,
  onSelectCase,
  onSubmitOutcome,
}: Props) {
  const [tab, setTab] = useState<"outcome" | "audit" | "cal">("outcome");
  const [actual, setActual] = useState<"REPAID" | "DEFAULTED">("DEFAULTED");
  const [notes, setNotes] = useState("");
  const [failedSource, setFailedSource] = useState("");
  const [failedAttr, setFailedAttr] = useState("");
  const [busy, setBusy] = useState(false);

  const trace = detail?.latest_trace;
  const outcome =
    detail?.outcomes.find((o) => o.trace_id === trace?.id) ?? detail?.outcomes[0];
  const isCase03 = detail?.id === "case-03";

  async function submit(payload: OutcomeIn) {
    setBusy(true);
    try {
      await onSubmitOutcome(payload);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={`border-t border-line bg-panel ${open ? "h-[280px]" : "h-10"} flex flex-col`}>
      <button
        onClick={onToggle}
        className="flex h-10 items-center justify-between px-4 text-[11px] uppercase tracking-[0.14em] text-neutral-400"
      >
        Investigation Drawer
        {open ? <ChevronDown className="h-4 w-4" /> : <ChevronUp className="h-4 w-4" />}
      </button>
      {open && (
        <div className="flex min-h-0 flex-1 flex-col">
          <div className="flex gap-1 border-b border-line px-3">
            {(
              [
                ["outcome", "Outcome Time-Travel"],
                ["audit", "Audit JSON Chain"],
                ["cal", "Calibration Telemetry"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                onClick={() => setTab(id)}
                className={`px-3 py-2 text-xs ${tab === id ? "border-b border-approve text-white" : "text-neutral-500"}`}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="min-h-0 flex-1 overflow-auto p-3">
            {tab === "outcome" && (
              <div className="grid gap-3 md:grid-cols-2">
                <div>
                  {isCase03 && !outcome && (
                    <button
                      disabled={busy || !trace}
                      onClick={() =>
                        submit({
                          actual_outcome: "DEFAULTED",
                          post_mortem_notes:
                            "Post-default forensic audit revealed BROKER_SUMMARY revenue figures were inflated by 24% using circular invoices.",
                          failed_source_type: "BROKER_SUMMARY",
                          failed_attribute: "annual_revenue_lakhs",
                        })
                      }
                      className="mb-3 w-full rounded-md border border-reject/40 bg-reject/10 px-3 py-2 text-xs text-reject"
                    >
                      Simulate Post-Decision Default (Fabricated Broker Revenue)
                    </button>
                  )}
                  {!outcome && (
                    <div className="space-y-2">
                      <div className="flex gap-2">
                        {(["REPAID", "DEFAULTED"] as const).map((opt) => (
                          <button
                            key={opt}
                            onClick={() => setActual(opt)}
                            className={`rounded border px-3 py-1 text-xs ${
                              actual === opt ? "border-lineHover bg-canvas" : "border-line"
                            }`}
                          >
                            {opt}
                          </button>
                        ))}
                      </div>
                      <select
                        value={failedSource}
                        onChange={(e) => setFailedSource(e.target.value)}
                        className="w-full rounded border border-line bg-canvas px-2 py-1 text-xs"
                      >
                        <option value="">Culprit source (optional)</option>
                        {sources.map((s) => (
                          <option key={s.source_type} value={s.source_type}>
                            {s.display_name}
                          </option>
                        ))}
                      </select>
                      <select
                        value={failedAttr}
                        onChange={(e) => setFailedAttr(e.target.value)}
                        className="w-full rounded border border-line bg-canvas px-2 py-1 text-xs"
                      >
                        <option value="">Failed attribute (optional)</option>
                        {Object.entries(ATTRIBUTE_LABELS).map(([key, label]) => (
                          <option key={key} value={key}>
                            {label} ({key})
                          </option>
                        ))}
                      </select>
                      <textarea
                        value={notes}
                        onChange={(e) => setNotes(e.target.value)}
                        placeholder="Post-mortem notes"
                        className="h-16 w-full rounded border border-line bg-canvas px-2 py-1 text-xs"
                      />
                      <button
                        disabled={busy || !trace}
                        onClick={() =>
                          submit({
                            actual_outcome: actual,
                            post_mortem_notes: notes,
                            failed_source_type: failedSource || undefined,
                            failed_attribute: failedAttr || undefined,
                          })
                        }
                        className="rounded-md border border-line px-3 py-2 text-xs"
                      >
                        Submit Outcome & Run Attribution
                      </button>
                    </div>
                  )}
                  {outcome && (
                    <div className="rounded-md border border-line bg-canvas p-3">
                      <div className="flex items-center justify-between">
                        <div className="text-[10px] uppercase tracking-wide text-neutral-500">
                          Recorded Outcome
                        </div>
                        <span
                          className={`rounded px-2 py-0.5 font-mono text-[10px] font-semibold ${
                            outcome.actual_outcome === "REPAID"
                              ? "bg-approve/15 text-approve"
                              : "bg-reject/15 text-reject"
                          }`}
                        >
                          {outcome.actual_outcome}
                        </span>
                      </div>
                      {outcome.post_mortem_notes && (
                        <p className="mt-2 text-xs leading-5 text-neutral-300">{outcome.post_mortem_notes}</p>
                      )}
                      {(outcome.failed_source_type || outcome.failed_attribute) && (
                        <div className="mt-2 font-mono text-[10px] text-neutral-400">
                          Attribution target: {outcome.failed_source_type ?? "auto"} ·{" "}
                          {outcome.failed_attribute ?? "n/a"}
                        </div>
                      )}
                    </div>
                  )}
                </div>
                {outcome && (
                  <div className="rounded-md border border-line p-3">
                    <div className="flex items-center justify-between">
                      <div className="text-[10px] uppercase tracking-wide text-neutral-500">Error Attribution Report</div>
                      <div className="font-mono text-xs tabular text-neutral-300">
                        Brier Error {outcome.brier_error.toFixed(4)}
                      </div>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1">
                      {outcome.root_causes.length === 0 ? (
                        <span className="rounded bg-approve/15 px-2 py-0.5 text-[10px] text-approve">
                          DECISION_CONFIRMED
                        </span>
                      ) : (
                        outcome.root_causes.map((c) => (
                          <span
                            key={c.category}
                            title={c.explanation}
                            className="rounded bg-reject/15 px-2 py-0.5 text-[10px] text-reject"
                          >
                            {c.category}
                          </span>
                        ))
                      )}
                    </div>
                    <table className="mt-2 w-full text-left font-mono text-[10px] tabular">
                      <thead className="text-neutral-500">
                        <tr>
                          <th>Target</th>
                          <th>Metric</th>
                          <th>Before</th>
                          <th>After</th>
                        </tr>
                      </thead>
                      <tbody>
                        {outcome.weight_deltas.map((d, i) => {
                          const improved =
                            (d.metric === "reliability" && d.after > d.before) ||
                            (d.metric === "alpha" && d.after > d.before);
                          return (
                            <tr key={`${d.target}-${d.metric}-${i}`} className="border-t border-line/50">
                              <td className="py-1">{d.target}</td>
                              <td className="py-1">{d.metric}</td>
                              <td className="py-1 text-neutral-400">{d.before}</td>
                              <td className={`py-1 ${improved ? "text-approve" : "text-reject"}`}>{d.after}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
            {tab === "audit" && trace && (
              <div>
                <div className="mb-3 flex items-center gap-1.5 overflow-x-auto pb-1">
                  {chainBlocks.map((b, idx) => (
                    <div key={b.id} className="flex shrink-0 items-center gap-1.5">
                      <button
                        onClick={() => onSelectCase(b.case_id)}
                        className={`rounded border px-2 py-1 text-left font-mono text-[10px] transition ${
                          b.id === trace.id
                            ? "border-approve bg-approve/10 text-approve"
                            : "border-line text-neutral-400 hover:border-lineHover"
                        }`}
                      >
                        <div>
                          #{b.sequence_num} · {b.case_code}
                        </div>
                        <div className="text-[9px] text-neutral-500">
                          {b.prev_hash.slice(0, 6)}→{b.curr_hash.slice(0, 6)}
                        </div>
                      </button>
                      {idx < chainBlocks.length - 1 && <span className="text-xs text-neutral-600">→</span>}
                    </div>
                  ))}
                </div>
                <div className="mb-2 flex gap-2">
                  <button
                    className="flex items-center gap-1 rounded border border-line px-2 py-1 text-[11px]"
                    onClick={() => navigator.clipboard.writeText(JSON.stringify(trace.full_trace_json, null, 2))}
                  >
                    <Copy className="h-3 w-3" /> Copy JSON
                  </button>
                  <button
                    className="flex items-center gap-1 rounded border border-line px-2 py-1 text-[11px]"
                    onClick={() => {
                      const blob = new Blob([JSON.stringify(trace.full_trace_json, null, 2)], {
                        type: "application/json",
                      });
                      const url = URL.createObjectURL(blob);
                      const a = document.createElement("a");
                      a.href = url;
                      a.download = `${trace.id}.json`;
                      a.click();
                      URL.revokeObjectURL(url);
                    }}
                  >
                    <Download className="h-3 w-3" /> Download .json
                  </button>
                </div>
                <pre className="max-h-40 overflow-auto rounded border border-line bg-canvas p-2 font-mono text-[10px] text-neutral-300">
                  {JSON.stringify(trace.full_trace_json, null, 2)}
                </pre>
              </div>
            )}
            {tab === "cal" && calibration && (
              <div>
                <div className="mb-3 flex flex-wrap gap-2">
                  {[
                    ["Rolling Brier Score", calibration.rolling_brier_score.toFixed(4)],
                    ["Conflict Penalty (λ)", calibration.conflict_penalty_lambda.toFixed(2)],
                    ["Calibration Drift Penalty", calibration.calibration_penalty.toFixed(4)],
                    ["Outcomes Audited", String(calibration.evaluated_outcomes_count)],
                  ].map(([k, v]) => (
                    <div key={k} className="rounded border border-line px-3 py-2">
                      <div className="text-[10px] text-neutral-500">{k}</div>
                      <div className="font-mono text-sm tabular">{v}</div>
                    </div>
                  ))}
                  {calibration.promoted_mandatory_fields.length > 0 && (
                    <div className="rounded border border-escalate/40 bg-escalate/5 px-3 py-2">
                      <div className="text-[10px] text-escalate">Promoted Mandatory Fields</div>
                      <div className="font-mono text-xs text-neutral-200">
                        {calibration.promoted_mandatory_fields.join(", ")}
                      </div>
                    </div>
                  )}
                </div>
                {calibration.telemetry.length === 0 ? (
                  <div className="rounded border border-line bg-canvas p-4 text-xs text-neutral-500">
                    No post-decision outcomes recorded yet. Submit an outcome in Outcome Time-Travel to populate
                    predicted vs. actual calibration telemetry.
                  </div>
                ) : (
                  <div className="h-36">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={calibration.telemetry}>
                        <CartesianGrid stroke="#262626" />
                        <XAxis dataKey="case_code" stroke="#737373" tick={{ fontSize: 10 }} />
                        <YAxis stroke="#737373" tick={{ fontSize: 10 }} domain={[0, 1]} />
                        <Tooltip contentStyle={{ background: "#141414", border: "1px solid #262626" }} />
                        <Legend />
                        <Line type="monotone" dataKey="predicted_confidence" stroke="#10B981" name="Predicted" />
                        <Line type="monotone" dataKey="actual_label" stroke="#FFB700" name="Actual" />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
