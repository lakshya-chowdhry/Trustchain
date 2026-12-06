import { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import BottomDrawer from "./components/BottomDrawer";
import EvidenceGraph from "./components/EvidenceGraph";
import HeaderBar from "./components/HeaderBar";
import LeftSidebar from "./components/LeftSidebar";
import NewCaseModal from "./components/NewCaseModal";
import RightAuditPanel from "./components/RightAuditPanel";
import type {
  CalibrationOut,
  CaseCreate,
  CaseDetail,
  CaseListItem,
  ChainBlock,
  ChainVerify,
  OutcomeIn,
  SourceOut,
} from "./types/trustchain";

export default function App() {
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [sources, setSources] = useState<SourceOut[]>([]);
  const [sourceDeltas, setSourceDeltas] = useState<Record<string, number>>({});
  const [calibration, setCalibration] = useState<CalibrationOut | null>(null);
  const [chain, setChain] = useState<ChainVerify | null>(null);
  const [chainBlocks, setChainBlocks] = useState<ChainBlock[]>([]);
  const [verifying, setVerifying] = useState(false);
  const [flash, setFlash] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(true);
  const [evaluating, setEvaluating] = useState(false);

  const refreshMeta = useCallback(async () => {
    const [caseRows, sourceRows, cal, verified, blocks] = await Promise.all([
      api.listCases(),
      api.listSources(),
      api.getCalibration(),
      api.verifyChain(),
      api.getAuditChain(),
    ]);
    setCases(caseRows);
    setSources(sourceRows);
    setCalibration(cal);
    setChain(verified);
    setChainBlocks(blocks);
    return caseRows;
  }, []);

  const loadCase = useCallback(async (id: string) => {
    const payload = await api.getCase(id);
    setDetail(payload);
    setSelectedId(id);
  }, []);

  useEffect(() => {
    void (async () => {
      try {
        const rows = await refreshMeta();
        if (rows[0]) await loadCase(rows[0].id);
      } catch {
        setChain({ valid: false, total_traces: 0, latest_hash: "", broken_at_sequence: null });
      }
    })();
  }, [loadCase, refreshMeta]);

  async function verify() {
    setVerifying(true);
    try {
      const result = await api.verifyChain();
      setChain(result);
      setFlash(true);
      window.setTimeout(() => setFlash(false), 1200);
    } finally {
      setVerifying(false);
    }
  }

  async function resetDemo() {
    await api.resetDemo();
    setSourceDeltas({});
    const rows = await refreshMeta();
    if (rows[0]) await loadCase(rows[0].id);
  }

  async function evaluate() {
    if (!selectedId) return;
    setEvaluating(true);
    try {
      const payload = await api.evaluateCase(selectedId);
      setDetail(payload);
      await refreshMeta();
    } finally {
      setEvaluating(false);
    }
  }

  async function createCase(payload: CaseCreate) {
    const created = await api.createCase(payload);
    await refreshMeta();
    setDetail(created);
    setSelectedId(created.id);
  }

  async function submitOutcome(payload: OutcomeIn) {
    if (!detail?.latest_trace) return;
    const before = Object.fromEntries(sources.map((s) => [s.source_type, s.reliability]));
    const result = await api.submitOutcome(detail.latest_trace.id, payload);
    const deltas: Record<string, number> = {};
    for (const source of result.updated_sources) {
      const prev = before[source.source_type];
      if (prev !== undefined) {
        const diff = (source.reliability - prev) * 100;
        if (Math.abs(diff) >= 0.05) deltas[source.source_type] = diff;
      }
    }
    setSourceDeltas(deltas);
    setSources(result.updated_sources);
    await refreshMeta();
    await loadCase(detail.id);
  }

  function jumpToCase(caseCode: string) {
    const match = cases.find((c) => c.case_code === caseCode);
    if (match) void loadCase(match.id);
  }

  return (
    <div className="flex h-full flex-col bg-canvas text-neutral-100">
      <HeaderBar
        chain={chain}
        verifying={verifying}
        flash={flash}
        onVerify={() => void verify()}
        onNewCase={() => setModalOpen(true)}
        onReset={() => void resetDemo()}
      />
      <div className="flex min-h-0 flex-1">
        <LeftSidebar
          cases={cases}
          selectedId={selectedId}
          sources={sources}
          sourceDeltas={sourceDeltas}
          evaluating={evaluating}
          onSelect={(id) => void loadCase(id)}
          onEvaluate={() => void evaluate()}
        />
        <EvidenceGraph detail={detail} />
        <RightAuditPanel detail={detail} onJumpCase={jumpToCase} />
      </div>
      <BottomDrawer
        open={drawerOpen}
        onToggle={() => setDrawerOpen((v) => !v)}
        detail={detail}
        calibration={calibration}
        sources={sources}
        chainBlocks={chainBlocks}
        onSelectCase={(id) => void loadCase(id)}
        onSubmitOutcome={submitOutcome}
      />
      <NewCaseModal open={modalOpen} onClose={() => setModalOpen(false)} onCreate={createCase} />
    </div>
  );
}
