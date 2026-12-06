import { Plus, RotateCcw, ShieldCheck } from "lucide-react";
import type { ChainVerify } from "../types/trustchain";

interface Props {
  chain: ChainVerify | null;
  verifying: boolean;
  flash: boolean;
  onVerify: () => void;
  onNewCase: () => void;
  onReset: () => void;
}

export default function HeaderBar({ chain, verifying, flash, onVerify, onNewCase, onReset }: Props) {
  const valid = chain?.valid !== false;
  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b border-line bg-panel px-5">
      <div className="flex items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-md border border-line bg-black p-1">
          <img src="/logo.png" alt="TrustChain AI" className="h-full w-full object-contain" />
        </div>
        <div>
          <div className="text-sm font-semibold tracking-tight">TrustChain AI</div>
          <div className="text-[11px] text-neutral-400">Self-Auditing Decision Engine</div>
        </div>
      </div>
      <div className="flex items-center gap-2">
        <button
          onClick={onVerify}
          className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs transition ${
            flash ? "border-approve bg-approve/10" : "border-line hover:border-lineHover"
          }`}
        >
          <span
            className={`h-2 w-2 rounded-full ${valid ? "bg-approve animate-pulse" : "bg-reject"}`}
          />
          <ShieldCheck className="h-3.5 w-3.5 text-approve" />
          <span className="font-mono tabular">
            {verifying
              ? "Verifying…"
              : valid
                ? `Chain Verified · ${chain?.total_traces ?? 0} Traces`
                : "Chain Broken"}
          </span>
        </button>
        <button
          onClick={onNewCase}
          className="flex items-center gap-1.5 rounded-md border border-line bg-canvas px-3 py-1.5 text-xs hover:border-lineHover"
        >
          <Plus className="h-3.5 w-3.5" />
          Custom Case
        </button>
        <button
          onClick={onReset}
          className="flex items-center gap-1.5 rounded-md border border-line px-3 py-1.5 text-xs text-neutral-300 hover:border-lineHover"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset 4-Act Demo
        </button>
      </div>
    </header>
  );
}
