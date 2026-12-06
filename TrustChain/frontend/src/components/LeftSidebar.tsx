import type { CaseListItem, SourceOut } from "../types/trustchain";

interface Props {
  cases: CaseListItem[];
  selectedId: string | null;
  sources: SourceOut[];
  sourceDeltas: Record<string, number>;
  evaluating: boolean;
  onSelect: (id: string) => void;
  onEvaluate: () => void;
}

function decisionStyle(decision: string | null) {
  if (decision === "APPROVE") return "bg-approve/15 text-approve";
  if (decision === "REJECT") return "bg-reject/15 text-reject";
  if (decision === "ESCALATE_TO_HUMAN") return "bg-escalate/15 text-escalate";
  return "bg-neutral-800 text-neutral-400";
}

function decisionLabel(decision: string | null) {
  if (decision === "ESCALATE_TO_HUMAN") return "ESCALATE";
  if (decision === "APPROVE") return "APPROVE";
  if (decision === "REJECT") return "REJECT";
  return "PENDING AUDIT";
}

export default function LeftSidebar({
  cases,
  selectedId,
  sources,
  sourceDeltas,
  evaluating,
  onSelect,
  onEvaluate,
}: Props) {
  const selected = cases.find((c) => c.id === selectedId);
  return (
    <aside className="flex w-[280px] shrink-0 flex-col border-r border-line bg-panel">
      <div className="flex max-h-[52%] flex-col border-b border-line px-3 py-3">
        <div className="mb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-neutral-500">
          Underwriting Cases
        </div>
        <div className="flex-1 space-y-2 overflow-y-auto pr-0.5">
          {cases.map((item) => (
            <button
              key={item.id}
              onClick={() => onSelect(item.id)}
              className={`w-full rounded-md border px-3 py-2 text-left transition ${
                selectedId === item.id ? "border-lineHover bg-canvas" : "border-line hover:border-lineHover"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[11px] text-neutral-400">{item.case_code}</span>
                <span className={`rounded px-1.5 py-0.5 text-[9px] font-semibold ${decisionStyle(item.decision)}`}>
                  {decisionLabel(item.decision)}
                </span>
              </div>
              <div className="mt-1 text-[11px] text-neutral-500">{item.act_label}</div>
              <div className="mt-0.5 text-sm font-medium">{item.company_name}</div>
              <div className="mt-1 font-mono text-[11px] tabular text-neutral-400">
                ₹{item.loan_amount_lakhs.toFixed(0)}L
              </div>
            </button>
          ))}
        </div>
        {selected && (
          <button
            onClick={onEvaluate}
            disabled={evaluating}
            className="mt-3 w-full rounded-md border border-approve/40 bg-approve/10 px-3 py-2 text-xs font-medium text-approve hover:border-approve disabled:opacity-50"
          >
            {evaluating
              ? "Running…"
              : selected.trace_count === 0
                ? "Run Audit Engine"
                : "Re-Evaluate with Live Weights"}
          </button>
        )}
      </div>
      <div className="flex-1 overflow-y-auto px-3 py-3">
        <div className="mb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-neutral-500">
          Live Source Trust Registry
        </div>
        <div className="space-y-3">
          {sources.map((source) => {
            const pct = source.reliability * 100;
            const delta = sourceDeltas[source.source_type];
            return (
              <div key={source.source_type} className="rounded-md border border-line p-2">
                <div className="flex items-center justify-between">
                  <div className="text-[11px] font-medium">{source.display_name}</div>
                  {delta !== undefined && (
                    <span
                      className={`rounded px-1 py-0.5 font-mono text-[10px] tabular ${
                        delta < 0 ? "bg-reject/15 text-reject" : "bg-approve/15 text-approve"
                      }`}
                    >
                      {delta > 0 ? "+" : ""}
                      {delta.toFixed(1)}%
                    </span>
                  )}
                </div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-neutral-800">
                  <div
                    className={`h-full transition-all duration-300 ${
                      pct >= 75 ? "bg-approve" : pct >= 55 ? "bg-escalate" : "bg-reject"
                    }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <div className="mt-1 flex justify-between font-mono text-[10px] tabular text-neutral-500">
                  <span>{pct.toFixed(1)}%</span>
                  <span>
                    Beta({source.alpha.toFixed(1)}, {source.beta.toFixed(1)})
                  </span>
                </div>
                <div className="mt-0.5 text-[10px] text-neutral-500">
                  Failures attributed: {source.failures_attributed}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </aside>
  );
}
