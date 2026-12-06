from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DecisionTrace

GENESIS_HASH = "0" * 64


def canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def compute_curr_hash(prev_hash: str, full_trace: dict[str, Any]) -> str:
    canonical = canonical_json(full_trace)
    return hashlib.sha256(f"{prev_hash}:{canonical}".encode("utf-8")).hexdigest()


def latest_chain_state(db: Session) -> tuple[int, str]:
    stmt = select(DecisionTrace).order_by(DecisionTrace.sequence_num.desc()).limit(1)
    row = db.execute(stmt).scalar_one_or_none()
    if row is None:
        return 0, GENESIS_HASH
    return row.sequence_num, row.curr_hash


def verify_chain(db: Session) -> dict[str, Any]:
    traces = db.execute(select(DecisionTrace).order_by(DecisionTrace.sequence_num.asc())).scalars().all()
    expected_prev = GENESIS_HASH
    latest_hash = GENESIS_HASH
    for trace in traces:
        if trace.prev_hash != expected_prev:
            return {
                "valid": False,
                "total_traces": len(traces),
                "latest_hash": traces[-1].curr_hash if traces else GENESIS_HASH,
                "broken_at_sequence": trace.sequence_num,
            }
        recomputed = compute_curr_hash(trace.prev_hash, trace.full_trace_json)
        if recomputed != trace.curr_hash:
            return {
                "valid": False,
                "total_traces": len(traces),
                "latest_hash": traces[-1].curr_hash,
                "broken_at_sequence": trace.sequence_num,
            }
        expected_prev = trace.curr_hash
        latest_hash = trace.curr_hash
    return {
        "valid": True,
        "total_traces": len(traces),
        "latest_hash": latest_hash,
        "broken_at_sequence": None,
    }
