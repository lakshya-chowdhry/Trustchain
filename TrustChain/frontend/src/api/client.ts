import type {
  CalibrationOut,
  CaseCreate,
  CaseDetail,
  CaseListItem,
  ChainBlock,
  ChainVerify,
  OutcomeIn,
  OutcomeResponse,
  SourceOut,
} from "../types/trustchain";

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed: ${response.status}`);
  }
  return (await response.json()) as T;
}

export const api = {
  listCases: () => request<CaseListItem[]>("/api/cases"),
  getCase: (id: string) => request<CaseDetail>(`/api/cases/${id}`),
  createCase: (payload: CaseCreate) =>
    request<CaseDetail>("/api/cases", { method: "POST", body: JSON.stringify(payload) }),
  evaluateCase: (id: string) =>
    request<CaseDetail>(`/api/cases/${id}/evaluate`, { method: "POST" }),
  submitOutcome: (traceId: string, payload: OutcomeIn) =>
    request<OutcomeResponse>(`/api/traces/${traceId}/outcome`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listSources: () => request<SourceOut[]>("/api/sources"),
  getCalibration: () => request<CalibrationOut>("/api/calibration"),
  verifyChain: () => request<ChainVerify>("/api/audit/verify-chain"),
  getAuditChain: () => request<ChainBlock[]>("/api/audit/chain"),
  resetDemo: () => request<{ ok: boolean }>("/api/demo/reset", { method: "POST" }),
};
