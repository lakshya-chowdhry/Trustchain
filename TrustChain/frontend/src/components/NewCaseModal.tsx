import { useState } from "react";
import type { CaseCreate } from "../types/trustchain";
import { SOURCE_TYPES } from "../types/trustchain";

interface Props {
  open: boolean;
  onClose: () => void;
  onCreate: (payload: CaseCreate) => Promise<void>;
}

interface DocDraft {
  source_type: string;
  title: string;
  raw_text: string;
}

const emptyDoc = (): DocDraft => ({
  source_type: "SELF_DECLARATION",
  title: "Document",
  raw_text: "",
});

export default function NewCaseModal({ open, onClose, onCreate }: Props) {
  const [company, setCompany] = useState("");
  const [loan, setLoan] = useState("50");
  const [industry, setIndustry] = useState("");
  const [description, setDescription] = useState("");
  const [docs, setDocs] = useState<DocDraft[]>([emptyDoc(), emptyDoc()]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (!open) return null;

  function updateDoc(index: number, patch: Partial<DocDraft>) {
    setDocs((prev) => prev.map((d, i) => (i === index ? { ...d, ...patch } : d)));
  }

  async function onFile(index: number, file: File | null) {
    if (!file) return;
    const text = await file.text();
    updateDoc(index, { raw_text: text, title: file.name });
  }

  function fillSample() {
    setCompany("Kaveri Precision Components");
    setLoan("45");
    setIndustry("Precision Engineering");
    setDescription("Live judge test case with multi-source verification.");
    setDocs([
      {
        source_type: "SELF_DECLARATION",
        title: "Loan Application Form",
        raw_text:
          "Annual Revenue: ₹360 Lakhs. Debt-to-Equity Ratio: 1.4. Business Vintage: 5 years. Active Litigation: None.",
      },
      {
        source_type: "BANK_STATEMENT_API",
        title: "Bank Cashflow Feed",
        raw_text: "Annual Revenue: ₹345 Lakhs. Cash Runway: 8 months.",
      },
      {
        source_type: "GST_FILING_PORTAL",
        title: "GSTR-3B Summary",
        raw_text: "Annual Revenue: ₹352 Lakhs. GST Compliance: Active.",
      },
      {
        source_type: "CREDIT_BUREAU",
        title: "Commercial Bureau Report",
        raw_text: "Credit Bureau Score: 762. Active Litigation: None.",
      },
    ]);
  }

  async function submit() {
    setError("");
    const loanNum = Number(loan);
    if (!company.trim()) {
      setError("Company name is required.");
      return;
    }
    if (!Number.isFinite(loanNum) || loanNum <= 0) {
      setError("Loan amount must be a positive number.");
      return;
    }
    const filled = docs.filter((d) => d.raw_text.trim());
    if (filled.length < 2) {
      setError("Add at least two source documents.");
      return;
    }
    setBusy(true);
    try {
      await onCreate({
        company_name: company.trim(),
        loan_amount_lakhs: loanNum,
        industry: industry.trim() || "General SME",
        description: description.trim(),
        documents: filled,
      });
      setCompany("");
      setLoan("50");
      setIndustry("");
      setDescription("");
      setDocs([emptyDoc(), emptyDoc()]);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Create failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-6">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-lg border border-line bg-panel p-5">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <div className="text-sm font-semibold">Custom Case</div>
            <div className="text-[11px] text-neutral-500">2–4 source documents, then Loop 1 runs immediately.</div>
          </div>
          <div className="flex items-center gap-3">
            <button onClick={fillSample} type="button" className="text-xs text-approve hover:underline">
              Fill Sample
            </button>
            <button onClick={onClose} className="text-xs text-neutral-400">
              Close
            </button>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-2">
          <input
            value={company}
            onChange={(e) => setCompany(e.target.value)}
            placeholder="Company name"
            className="rounded border border-line bg-canvas px-3 py-2 text-sm"
          />
          <input
            value={loan}
            onChange={(e) => setLoan(e.target.value)}
            placeholder="Loan amount (₹ Lakhs)"
            className="rounded border border-line bg-canvas px-3 py-2 font-mono text-sm"
          />
          <input
            value={industry}
            onChange={(e) => setIndustry(e.target.value)}
            placeholder="Industry"
            className="rounded border border-line bg-canvas px-3 py-2 text-sm"
          />
          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Description"
            className="rounded border border-line bg-canvas px-3 py-2 text-sm"
          />
        </div>
        <div className="mt-4 space-y-3">
          {docs.map((doc, idx) => (
            <div key={idx} className="rounded-md border border-line p-3">
              <div className="mb-2 flex gap-2">
                <select
                  value={doc.source_type}
                  onChange={(e) => updateDoc(idx, { source_type: e.target.value })}
                  className="rounded border border-line bg-canvas px-2 py-1 text-xs"
                >
                  {SOURCE_TYPES.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
                <input
                  value={doc.title}
                  onChange={(e) => updateDoc(idx, { title: e.target.value })}
                  className="flex-1 rounded border border-line bg-canvas px-2 py-1 text-xs"
                />
                <input
                  type="file"
                  accept=".txt"
                  onChange={(e) => void onFile(idx, e.target.files?.[0] ?? null)}
                  className="text-[10px]"
                />
              </div>
              <textarea
                value={doc.raw_text}
                onChange={(e) => updateDoc(idx, { raw_text: e.target.value })}
                className="h-20 w-full rounded border border-line bg-canvas px-2 py-1 text-xs"
                placeholder="Paste source text…"
              />
            </div>
          ))}
        </div>
        <div className="mt-3 flex items-center justify-between">
          <button
            disabled={docs.length >= 4}
            onClick={() => setDocs((d) => [...d, emptyDoc()])}
            className="text-xs text-neutral-400"
          >
            + Add document
          </button>
          <button
            disabled={busy}
            onClick={() => void submit()}
            className="rounded-md border border-approve/40 bg-approve/10 px-4 py-2 text-xs text-approve"
          >
            {busy ? "Evaluating…" : "Create & Run Audit"}
          </button>
        </div>
        {error && <div className="mt-2 text-xs text-reject">{error}</div>}
      </div>
    </div>
  );
}
