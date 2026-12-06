import { useEffect, useMemo, useState } from "react";
import {
  Background,
  Controls,
  MarkerType,
  Position,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { CaseDetail, ClaimOut } from "../types/trustchain";
import { ATTRIBUTE_LABELS } from "../types/trustchain";

interface Props {
  detail: CaseDetail | null;
}

const ATTRIBUTE_TO_RULE: Record<string, string> = {
  business_vintage_years: "MIN_VINTAGE",
  debt_to_equity: "MAX_DEBT_TO_EQUITY",
  credit_bureau_score: "MIN_CREDIT_SCORE",
  gst_compliance_active: "GST_COMPLIANT",
  active_litigation: "NO_ACTIVE_LITIGATION",
  annual_revenue_lakhs: "LOAN_TO_REVENUE_CAP",
};

function formatClaim(claim: ClaimOut): string {
  if (claim.attribute === "annual_revenue_lakhs" && claim.numeric_value != null) {
    return `₹${claim.numeric_value.toFixed(0)}L`;
  }
  if (claim.attribute === "cash_runway_months" && claim.numeric_value != null) {
    return `${claim.numeric_value} months`;
  }
  if (claim.bool_value != null) {
    if (claim.attribute === "active_litigation") return claim.bool_value ? "Yes" : "None";
    return claim.bool_value ? "Active" : "Inactive";
  }
  return claim.value_str;
}

export default function EvidenceGraph({ detail }: Props) {
  const [selectedClaimId, setSelectedClaimId] = useState<string | null>(null);

  const { initialNodes, initialEdges } = useMemo(() => {
    if (!detail?.latest_trace) {
      return { initialNodes: [] as Node[], initialEdges: [] as Edge[] };
    }
    const trace = detail.latest_trace;
    const docs = detail.documents;
    const sourceTypes = [...new Set(docs.map((d) => d.source_type))];
    const failedSources = new Set(
      detail.outcomes.flatMap((o) =>
        o.root_causes.filter((c) => c.category === "SOURCE_FAILURE").map((c) => c.source_type),
      ),
    );

    const graphNodes: Node[] = [];
    sourceTypes.forEach((st, idx) => {
      const snap = trace.sources_snapshot[st];
      const trust = snap?.reliability ?? 0;
      const isFault = failedSources.has(st);
      graphNodes.push({
        id: `src-${st}`,
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        position: { x: 40, y: 40 + idx * 120 },
        data: {
          label: (
            <div className="w-[220px]">
              <div className="text-[10px] uppercase tracking-wide text-neutral-500">Source</div>
              <div className="text-xs font-medium">{snap?.display_name ?? st}</div>
              <div className="mt-1 font-mono text-[10px] tabular text-neutral-400">Trust {trust.toFixed(2)}</div>
              {isFault && (
                <div className="mt-1 text-[10px] font-semibold text-reject">FAULT ATTRIBUTED</div>
              )}
            </div>
          ),
        },
        style: {
          background: "#141414",
          border: isFault ? "1px solid #EF4444" : "1px solid #262626",
          borderRadius: 8,
          color: "#f5f5f5",
          boxShadow: isFault ? "0 0 18px rgba(239,68,68,0.4)" : "none",
          padding: 10,
        },
      });
    });

    trace.claims.forEach((claim, idx) => {
      const isSelected = claim.id === selectedClaimId;
      graphNodes.push({
        id: claim.id,
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        position: { x: 340, y: 40 + idx * 96 },
        data: {
          label: (
            <div className="w-[210px]">
              <div className="text-[10px] text-neutral-500">{ATTRIBUTE_LABELS[claim.attribute] ?? claim.attribute}</div>
              <div className="font-mono text-xs tabular">{formatClaim(claim)}</div>
              <div className="mt-1 text-[10px] text-neutral-500">{claim.source_type}</div>
            </div>
          ),
        },
        style: {
          background: "#141414",
          border: isSelected ? "1px solid #10B981" : "1px solid #262626",
          borderRadius: 8,
          color: "#f5f5f5",
          padding: 10,
          cursor: "pointer",
        },
      });
    });

    trace.missing_information.forEach((miss, idx) => {
      graphNodes.push({
        id: `miss-${miss.attribute}`,
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        position: { x: 340, y: 40 + (trace.claims.length + idx) * 96 },
        data: {
          label: (
            <div className="w-[210px]">
              <div className="text-[10px] text-escalate">MISSING · {miss.criticality}</div>
              <div className="text-xs">MISSING: {miss.label}</div>
            </div>
          ),
        },
        style: {
          background: "#141414",
          border: "1px dashed #FFB700",
          borderRadius: 8,
          color: "#FFB700",
          padding: 10,
        },
      });
    });

    trace.policy_results.forEach((rule, idx) => {
      const color =
        rule.status === "PASS" ? "#10B981" : rule.status === "FAIL" ? "#EF4444" : "#FFB700";
      graphNodes.push({
        id: `pol-${rule.rule_id}`,
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        position: { x: 680, y: 24 + idx * 82 },
        data: {
          label: (
            <div className="w-[205px]">
              <div className="flex justify-between text-[10px]">
                <span>{rule.rule_id}</span>
                <span style={{ color }}>{rule.status}</span>
              </div>
              <div className="mt-1 text-[11px] text-neutral-300">{rule.label}</div>
            </div>
          ),
        },
        style: {
          background: "#141414",
          border: `1px solid ${color}`,
          borderRadius: 8,
          color: "#f5f5f5",
          padding: 8,
        },
      });
    });

    const decision = trace.decision;
    const dColor =
      decision === "APPROVE" ? "#10B981" : decision === "REJECT" ? "#EF4444" : "#FFB700";
    graphNodes.push({
      id: "verdict",
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      position: { x: 680, y: 24 + trace.policy_results.length * 82 },
      data: {
        label: (
          <div className="w-[205px]">
            <div className="text-[10px] text-neutral-500">Decision</div>
            <div className="font-mono text-sm" style={{ color: dColor }}>
              {decision}
            </div>
            <div className="font-mono text-xs tabular">{(trace.confidence_score * 100).toFixed(1)}%</div>
          </div>
        ),
      },
      style: {
        background: "#141414",
        border: `1px solid ${dColor}`,
        borderRadius: 8,
        color: "#f5f5f5",
        padding: 10,
      },
    });

    const graphEdges: Edge[] = [];
    const ruleSet = new Set(trace.policy_results.map((r) => r.rule_id));
    for (const claim of trace.claims) {
      graphEdges.push({
        id: `e-${claim.document_id}-${claim.id}`,
        source: `src-${claim.source_type}`,
        target: claim.id,
        style: { stroke: "#525252" },
        markerEnd: { type: MarkerType.ArrowClosed, color: "#525252" },
      });
      const ruleId = ATTRIBUTE_TO_RULE[claim.attribute];
      if (ruleId && ruleSet.has(ruleId)) {
        graphEdges.push({
          id: `e-${claim.id}-${ruleId}`,
          source: claim.id,
          target: `pol-${ruleId}`,
          style: { stroke: "#333333" },
        });
      }
    }
    for (const miss of trace.missing_information) {
      const ruleId = ATTRIBUTE_TO_RULE[miss.attribute];
      if (ruleId && ruleSet.has(ruleId)) {
        graphEdges.push({
          id: `e-miss-${miss.attribute}-${ruleId}`,
          source: `miss-${miss.attribute}`,
          target: `pol-${ruleId}`,
          style: { stroke: "#FFB700", strokeDasharray: "4 4" },
        });
      }
    }
    for (const edge of trace.evidence_edges) {
      const isConflict = edge.relation_type === "CONTRADICTS";
      graphEdges.push({
        id: edge.id,
        source: edge.source_claim_id,
        target: edge.target_claim_id,
        animated: isConflict,
        label: isConflict ? `CONFLICT · ${edge.divergence_pct ?? 0}% GAP` : undefined,
        labelShowBg: isConflict,
        labelBgPadding: [6, 3],
        labelBgBorderRadius: 4,
        labelBgStyle: { fill: "#141414", fillOpacity: 0.95, stroke: "#EF4444", strokeWidth: 1 },
        labelStyle: { fill: "#EF4444", fontSize: 10, fontFamily: "JetBrains Mono", fontWeight: 600 },
        style: {
          stroke: isConflict ? "#EF4444" : "#10B981",
          strokeWidth: isConflict ? 2 : 1.5,
          strokeDasharray: isConflict ? "6 4" : undefined,
        },
        markerEnd: { type: MarkerType.ArrowClosed, color: isConflict ? "#EF4444" : "#10B981" },
      });
    }
    for (const rule of trace.policy_results) {
      graphEdges.push({
        id: `e-${rule.rule_id}-verdict`,
        source: `pol-${rule.rule_id}`,
        target: "verdict",
        style: { stroke: "#3A3A3A" },
      });
    }
    return { initialNodes: graphNodes, initialEdges: graphEdges };
  }, [detail, selectedClaimId]);

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  useEffect(() => {
    setNodes(initialNodes);
    setEdges(initialEdges);
  }, [initialNodes, initialEdges, setNodes, setEdges]);

  useEffect(() => {
    setSelectedClaimId(null);
  }, [detail?.latest_trace?.id]);

  const selectedClaim = detail?.latest_trace?.claims.find((c) => c.id === selectedClaimId) ?? null;
  const selectedDoc = detail?.documents.find((d) => d.id === selectedClaim?.document_id);

  if (!detail) {
    return (
      <div className="flex flex-1 items-center justify-center text-sm text-neutral-500">Select a case</div>
    );
  }
  if (!detail.latest_trace) {
    return (
      <div className="flex flex-1 items-center justify-center text-sm text-neutral-500">
        Case is pending audit. Run the engine to materialize the evidence graph.
      </div>
    );
  }

  return (
    <div className="relative min-h-0 flex-1 bg-canvas">
      <ReactFlow
        key={detail.latest_trace.id}
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        fitView
        fitViewOptions={{ padding: 0.16 }}
        onNodeClick={(_, node) => {
          if (detail.latest_trace?.claims.some((c) => c.id === node.id)) {
            setSelectedClaimId(node.id);
          }
        }}
        proOptions={{ hideAttribution: true }}
      >
        <Background color="#1F1F1F" gap={18} size={1} />
        <Controls />
      </ReactFlow>
      {selectedClaim && selectedDoc && (
        <div className="absolute bottom-4 left-4 z-10 w-[380px] rounded-md border border-line bg-panel p-3 shadow-xl">
          <div className="flex items-center justify-between">
            <div className="text-[10px] uppercase tracking-wide text-neutral-500">Provenance Inspector</div>
            <button className="text-xs text-neutral-500" onClick={() => setSelectedClaimId(null)}>
              Close
            </button>
          </div>
          <div className="mt-1 text-xs">{selectedDoc.title}</div>
          <div className="mt-1 font-mono text-[10px] text-neutral-500">
            chars {selectedClaim.char_start}–{selectedClaim.char_end} · trust{" "}
            {selectedClaim.source_weight_snapshot.toFixed(3)}
          </div>
          <p className="mt-2 text-[12px] leading-5 text-neutral-300">
            {selectedDoc.raw_text.slice(0, selectedClaim.char_start)}
            <mark className="bg-approve/30 text-white">{selectedClaim.raw_quote}</mark>
            {selectedDoc.raw_text.slice(selectedClaim.char_end)}
          </p>
        </div>
      )}
    </div>
  );
}
