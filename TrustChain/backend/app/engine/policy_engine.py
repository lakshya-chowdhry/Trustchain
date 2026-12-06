from __future__ import annotations

from typing import Any

from app.config import (
    ATTRIBUTE_LABELS,
    BASE_MANDATORY_ATTRIBUTES,
    LOAN_TO_REVENUE_HARD,
    LOAN_TO_REVENUE_SOFT,
)


def evaluate_policy(
    consensus: dict[str, Any],
    present_attributes: set[str],
    contested_attributes: set[str],
    loan_amount_lakhs: float,
    promoted_mandatory_fields: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    all_mandatory = list(dict.fromkeys([*BASE_MANDATORY_ATTRIBUTES, *promoted_mandatory_fields]))
    missing: list[dict[str, Any]] = []
    for attr in all_mandatory:
        if attr not in present_attributes:
            missing.append(
                {
                    "attribute": attr,
                    "label": ATTRIBUTE_LABELS.get(attr, attr),
                    "criticality": "CRITICAL",
                    "impact": "Blocks autonomous approval and lowers epistemic coverage",
                }
            )

    vintage = consensus.get("business_vintage_years")
    debt = consensus.get("debt_to_equity")
    score = consensus.get("credit_bureau_score")
    gst = consensus.get("gst_compliance_active")
    litigation = consensus.get("active_litigation")
    revenue = consensus.get("annual_revenue_lakhs")

    rules = [
        _rule(
            "MIN_VINTAGE",
            "Minimum business vintage",
            "HARD",
            "business_vintage_years >= 2.0",
            vintage,
            None if vintage is None else vintage >= 2.0,
            "business_vintage_years" in contested_attributes,
            vintage is None,
        ),
        _rule(
            "MAX_DEBT_TO_EQUITY",
            "Maximum debt-to-equity",
            "HARD",
            "debt_to_equity <= 3.0",
            debt,
            None if debt is None else debt <= 3.0,
            "debt_to_equity" in contested_attributes,
            debt is None,
        ),
        _rule(
            "MIN_CREDIT_SCORE",
            "Minimum credit bureau score",
            "HARD",
            "credit_bureau_score >= 680",
            score,
            None if score is None else score >= 680,
            "credit_bureau_score" in contested_attributes,
            score is None,
        ),
        _rule(
            "GST_COMPLIANT",
            "GST compliance active",
            "HARD",
            "gst_compliance_active is True",
            gst,
            None if gst is None else bool(gst) is True,
            "gst_compliance_active" in contested_attributes,
            gst is None,
        ),
        _rule(
            "NO_ACTIVE_LITIGATION",
            "No active litigation",
            "HARD",
            "active_litigation is False",
            litigation,
            None if litigation is None else bool(litigation) is False,
            "active_litigation" in contested_attributes,
            litigation is None,
        ),
        _loan_rule(revenue, loan_amount_lakhs, "annual_revenue_lakhs" in contested_attributes),
    ]
    return rules, missing, all_mandatory


def _rule(
    rule_id: str,
    label: str,
    severity_type: str,
    expression: str,
    observed: Any,
    passed: bool | None,
    contested: bool,
    missing_data: bool,
) -> dict[str, Any]:
    if missing_data or passed is None:
        status = "MISSING_DATA"
    elif passed:
        status = "PASS"
    else:
        status = "FAIL"
    return {
        "rule_id": rule_id,
        "label": label,
        "severity_type": severity_type,
        "expression": expression,
        "observed_value": observed,
        "status": status,
        "contested": contested,
    }


def _loan_rule(revenue: Any, loan_amount_lakhs: float, contested: bool) -> dict[str, Any]:
    expression = "loan_amount_lakhs <= 0.35 * annual_revenue_lakhs"
    if revenue is None:
        return _rule(
            "LOAN_TO_REVENUE_CAP",
            "Loan-to-revenue cap",
            "HARD",
            expression,
            None,
            None,
            contested,
            True,
        )
    ratio = round(float(loan_amount_lakhs) / max(float(revenue), 1e-6), 4)
    observed = {"loan_amount_lakhs": loan_amount_lakhs, "annual_revenue_lakhs": revenue, "ratio": ratio}
    if ratio > LOAN_TO_REVENUE_HARD:
        return {
            "rule_id": "LOAN_TO_REVENUE_CAP",
            "label": "Loan-to-revenue cap",
            "severity_type": "HARD",
            "expression": expression,
            "observed_value": observed,
            "status": "FAIL",
            "contested": contested,
        }
    if ratio > LOAN_TO_REVENUE_SOFT:
        return {
            "rule_id": "LOAN_TO_REVENUE_CAP",
            "label": "Loan-to-revenue cap",
            "severity_type": "SOFT",
            "expression": expression,
            "observed_value": observed,
            "status": "FAIL",
            "contested": contested,
        }
    return {
        "rule_id": "LOAN_TO_REVENUE_CAP",
        "label": "Loan-to-revenue cap",
        "severity_type": "HARD",
        "expression": expression,
        "observed_value": observed,
        "status": "PASS",
        "contested": contested,
    }
