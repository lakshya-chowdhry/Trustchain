from __future__ import annotations

import json
import re
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.config import CANONICAL_ATTRIBUTES, GEMINI_API_KEY, OPENAI_API_KEY, USE_LLM_EXTRACTOR


class ExtractedClaimSchema(BaseModel):
    attribute: Literal[
        "annual_revenue_lakhs",
        "debt_to_equity",
        "business_vintage_years",
        "credit_bureau_score",
        "gst_compliance_active",
        "active_litigation",
        "cash_runway_months",
    ]
    numeric_value: Optional[float] = None
    bool_value: Optional[bool] = None
    unit: str = ""
    raw_quote: str = Field(min_length=1)


class ExtractedClaimsPayload(BaseModel):
    claims: list[ExtractedClaimSchema] = Field(default_factory=list)

BOOL_ATTRIBUTES = {"gst_compliance_active", "active_litigation"}
NUMERIC_ATTRIBUTES = {
    "annual_revenue_lakhs",
    "debt_to_equity",
    "business_vintage_years",
    "credit_bureau_score",
    "cash_runway_months",
}

UNITS = {
    "annual_revenue_lakhs": "lakhs",
    "debt_to_equity": "ratio",
    "business_vintage_years": "years",
    "credit_bureau_score": "score",
    "gst_compliance_active": "bool",
    "active_litigation": "bool",
    "cash_runway_months": "months",
}


def _span_quote(text: str, match: re.Match) -> tuple[str, int, int]:
    start, end = match.span()
    return text[start:end], start, end


def _to_lakhs(value: float, unit: str) -> float:
    unit_l = unit.lower()
    if unit_l.startswith("cr"):
        return round(value * 100.0, 4)
    return float(value)


def _bool_from_token(token: str, attribute: str) -> bool:
    t = token.strip().lower()
    if attribute == "gst_compliance_active":
        if t.startswith("inactive") or t.startswith("non-compliant") or t.startswith("no"):
            return False
        return t.startswith("active") or t.startswith("yes") or t.startswith("compliant")
    if attribute == "active_litigation":
        if t.startswith("none") or t.startswith("no") or t.startswith("false") or t.startswith("nil"):
            return False
        return True
    return False


def parse_document_deterministic(raw_text: str, source_type: str) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    seen_attrs: set[str] = set()

    def add_numeric(attr: str, value: float, match: re.Match) -> None:
        if attr in seen_attrs:
            return
        quote, start, end = _span_quote(raw_text, match)
        seen_attrs.add(attr)
        claims.append(
            {
                "source_type": source_type,
                "attribute": attr,
                "numeric_value": float(value),
                "bool_value": None,
                "value_str": str(value),
                "unit": UNITS[attr],
                "raw_quote": quote,
                "char_start": start,
                "char_end": end,
            }
        )

    def add_bool(attr: str, value: bool, match: re.Match) -> None:
        if attr in seen_attrs:
            return
        quote, start, end = _span_quote(raw_text, match)
        seen_attrs.add(attr)
        claims.append(
            {
                "source_type": source_type,
                "attribute": attr,
                "numeric_value": None,
                "bool_value": value,
                "value_str": "true" if value else "false",
                "unit": "bool",
                "raw_quote": quote,
                "char_start": start,
                "char_end": end,
            }
        )

    number = r"(\d+(?:\.\d+)?)"
    for m in re.finditer(
        rf"Annual(?:ized)?\s+Revenue:\s*(?:₹|Rs\.?\s*)?{number}\s*(Lakhs?|L\b|Cr|Crores?)",
        raw_text,
        flags=re.IGNORECASE,
    ):
        add_numeric("annual_revenue_lakhs", _to_lakhs(float(m.group(1)), m.group(2)), m)

    for m in re.finditer(
        rf"Debt-to-Equity(?:\s+Ratio)?:\s*{number}",
        raw_text,
        flags=re.IGNORECASE,
    ):
        add_numeric("debt_to_equity", float(m.group(1)), m)

    for m in re.finditer(
        rf"Business Vintage:\s*{number}\s*years?",
        raw_text,
        flags=re.IGNORECASE,
    ):
        add_numeric("business_vintage_years", float(m.group(1)), m)

    for m in re.finditer(
        rf"Credit(?:\s+Bureau)?\s+Score:\s*{number}",
        raw_text,
        flags=re.IGNORECASE,
    ):
        add_numeric("credit_bureau_score", float(m.group(1)), m)

    for m in re.finditer(
        rf"Cash Runway:\s*{number}\s*months?",
        raw_text,
        flags=re.IGNORECASE,
    ):
        add_numeric("cash_runway_months", float(m.group(1)), m)

    for m in re.finditer(
        r"GST Compliance:\s*(Active|Inactive|Non-Compliant|Compliant|Yes|No)(?:\b|[.\s])",
        raw_text,
        flags=re.IGNORECASE,
    ):
        add_bool("gst_compliance_active", _bool_from_token(m.group(1), "gst_compliance_active"), m)

    for m in re.finditer(
        r"Active Litigation:\s*(None|Pending|Yes|No|True|False|Nil|Active)(?:\b|[.\s,(])",
        raw_text,
        flags=re.IGNORECASE,
    ):
        add_bool("active_litigation", _bool_from_token(m.group(1), "active_litigation"), m)

    return claims


def _locate_quote(raw_text: str, quote: str) -> tuple[int, int]:
    idx = raw_text.find(quote)
    if idx < 0:
        return 0, min(len(raw_text), len(quote))
    return idx, idx + len(quote)


def _normalize_llm_claims(raw_text: str, source_type: str, payload: Any) -> list[dict[str, Any]]:
    validated = ExtractedClaimsPayload.model_validate(payload if isinstance(payload, dict) else {"claims": payload})
    out: list[dict[str, Any]] = []
    seen_attrs: set[str] = set()
    for item in validated.claims:
        attr = item.attribute
        if attr not in CANONICAL_ATTRIBUTES or attr in seen_attrs:
            continue
        quote = item.raw_quote
        start, end = _locate_quote(raw_text, quote)
        numeric = item.numeric_value
        boolean = item.bool_value
        if attr in NUMERIC_ATTRIBUTES and numeric is not None:
            numeric = float(numeric)
            if attr == "annual_revenue_lakhs" and item.unit.lower().startswith("cr"):
                numeric = round(numeric * 100.0, 4)
            boolean = None
            value_str = str(numeric)
        elif attr in BOOL_ATTRIBUTES and boolean is not None:
            boolean = bool(boolean)
            numeric = None
            value_str = "true" if boolean else "false"
        else:
            continue
        seen_attrs.add(attr)
        out.append(
            {
                "source_type": source_type,
                "attribute": attr,
                "numeric_value": numeric,
                "bool_value": boolean,
                "value_str": value_str,
                "unit": UNITS[attr],
                "raw_quote": raw_text[start:end] if raw_text[start:end] else quote,
                "char_start": start,
                "char_end": end,
            }
        )
    return out


def _llm_extract(raw_text: str, source_type: str) -> list[dict[str, Any]] | None:
    prompt = (
        "Extract atomic credit-underwriting claims from the document. "
        "Return JSON {\"claims\":[...]} with fields attribute, numeric_value, bool_value, unit, raw_quote. "
        "raw_quote MUST be an exact verbatim substring from the document. "
        f"Allowed attributes: {CANONICAL_ATTRIBUTES}. Document:\n{raw_text}"
    )
    try:
        if GEMINI_API_KEY:
            from google import genai

            client = genai.Client(api_key=GEMINI_API_KEY)
            response = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": ExtractedClaimsPayload,
                },
            )
            payload = json.loads(response.text)
            return _normalize_llm_claims(raw_text, source_type, payload)
        if OPENAI_API_KEY:
            from openai import OpenAI

            client = OpenAI(api_key=OPENAI_API_KEY)
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                timeout=12,
            )
            payload = json.loads(response.choices[0].message.content or "{}")
            return _normalize_llm_claims(raw_text, source_type, payload)
    except Exception:
        return None
    return None


def extract_claims(raw_text: str, source_type: str) -> list[dict[str, Any]]:
    if USE_LLM_EXTRACTOR and (GEMINI_API_KEY or OPENAI_API_KEY):
        llm_claims = _llm_extract(raw_text, source_type)
        if llm_claims:
            return llm_claims
    return parse_document_deterministic(raw_text, source_type)
