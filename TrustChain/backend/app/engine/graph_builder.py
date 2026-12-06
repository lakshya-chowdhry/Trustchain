from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4

from app.config import HIGH_TRUST_WEIGHT, NUMERIC_CONFLICT_THRESHOLD
from app.engine.extractor import BOOL_ATTRIBUTES, NUMERIC_ATTRIBUTES


def _fmt_value(claim: dict[str, Any]) -> str:
    attr = claim["attribute"]
    if attr == "annual_revenue_lakhs" and claim.get("numeric_value") is not None:
        return f"₹{claim['numeric_value']:.0f}L"
    if claim.get("bool_value") is not None:
        return "Yes" if claim["bool_value"] else "No"
    if claim.get("numeric_value") is not None:
        return str(claim["numeric_value"])
    return claim.get("value_str", "")


def build_evidence_graph(claims: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    by_attr: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for claim in claims:
        by_attr[claim["attribute"]].append(claim)

    edges: list[dict[str, Any]] = []
    for attr, group in by_attr.items():
        n = len(group)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = group[i], group[j]
                if a["document_id"] == b["document_id"]:
                    continue
                edge = _pair_edge(attr, a, b)
                if edge:
                    edges.append(edge)

    consensus: dict[str, Any] = {}
    for attr, group in by_attr.items():
        consensus[attr] = _consensus(attr, group)
    return edges, consensus


def _pair_edge(attr: str, a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any] | None:
    if attr in NUMERIC_ATTRIBUTES:
        v_i = a.get("numeric_value")
        v_j = b.get("numeric_value")
        if v_i is None or v_j is None:
            return None
        delta = abs(v_i - v_j) / max(abs(v_i), abs(v_j), 1e-6)
        if delta > NUMERIC_CONFLICT_THRESHOLD:
            relation = "CONTRADICTS"
            severity = min(1.0, round(delta, 4))
        else:
            relation = "SUPPORTS"
            severity = round(1.0 - delta, 4)
        divergence_pct = round(delta * 100, 1)
        if relation == "CONTRADICTS":
            explanation = (
                f"{attr} diverges by {divergence_pct}%: {a['source_type']} states {_fmt_value(a)} "
                f"vs {b['source_type']} {_fmt_value(b)}"
            )
        else:
            explanation = (
                f"{attr} corroborates within {divergence_pct}%: {a['source_type']} {_fmt_value(a)} "
                f"and {b['source_type']} {_fmt_value(b)}"
            )
        return {
            "id": f"edge-{uuid4().hex[:12]}",
            "source_claim_id": a["id"],
            "target_claim_id": b["id"],
            "relation_type": relation,
            "severity": severity,
            "divergence_pct": divergence_pct,
            "explanation": explanation,
            "attribute": attr,
        }

    if attr in BOOL_ATTRIBUTES:
        b_i = a.get("bool_value")
        b_j = b.get("bool_value")
        if b_i is None or b_j is None:
            return None
        if b_i != b_j:
            relation = "CONTRADICTS"
            severity = 1.0
            divergence_pct = 100.0
            explanation = (
                f"{attr} boolean clash: {a['source_type']}={b_i} vs {b['source_type']}={b_j}"
            )
        else:
            relation = "SUPPORTS"
            severity = 1.0
            divergence_pct = 0.0
            explanation = f"{attr} corroborates: both sources report {b_i}"
        return {
            "id": f"edge-{uuid4().hex[:12]}",
            "source_claim_id": a["id"],
            "target_claim_id": b["id"],
            "relation_type": relation,
            "severity": severity,
            "divergence_pct": divergence_pct,
            "explanation": explanation,
            "attribute": attr,
        }
    return None


def _consensus(attr: str, group: list[dict[str, Any]]) -> Any:
    if attr in NUMERIC_ATTRIBUTES:
        weighted_sum = 0.0
        weight_total = 0.0
        for claim in group:
            if claim.get("numeric_value") is None:
                continue
            w = float(claim["source_weight_snapshot"])
            weighted_sum += w * float(claim["numeric_value"])
            weight_total += w
        if weight_total <= 0:
            return None
        return round(weighted_sum / weight_total, 4)

    if attr in BOOL_ATTRIBUTES:
        if attr == "active_litigation":
            for claim in group:
                if claim.get("bool_value") is True and float(claim["source_weight_snapshot"]) >= HIGH_TRUST_WEIGHT:
                    return True
        if attr == "gst_compliance_active":
            for claim in group:
                if claim.get("bool_value") is False and float(claim["source_weight_snapshot"]) >= HIGH_TRUST_WEIGHT:
                    return False
        true_w = sum(float(c["source_weight_snapshot"]) for c in group if c.get("bool_value") is True)
        false_w = sum(float(c["source_weight_snapshot"]) for c in group if c.get("bool_value") is False)
        return true_w >= false_w
    return None
