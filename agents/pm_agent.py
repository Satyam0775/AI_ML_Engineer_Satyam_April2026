"""
agents/pm_agent.py
Product Manager Agent — defines success criteria, evaluates user impact,
and frames the initial go / no-go context for the war room.
"""

from __future__ import annotations

from typing import Any

from config.settings import PM_THRESHOLDS
from utils.logger import log


AGENT_NAME = "PM Agent"


def run(metrics_data: list[dict], release_notes: str) -> dict[str, Any]:
    """
    Evaluate whether current metrics satisfy the product success criteria.

    Parameters
    ----------
    metrics_data   : list of metric row dicts (ordered by date)
    release_notes  : raw text of release_notes.txt

    Returns
    -------
    dict with keys: success_criteria, criteria_results, user_impact,
                    go_nogo_framing, passed_count, failed_count, agent
    """
    log(AGENT_NAME, "Starting evaluation of success criteria and user impact.")

    latest = metrics_data[-1]   # most recent day
    log(AGENT_NAME, f"Evaluating latest metrics snapshot: {latest['date']}")

    # ── Evaluate each success criterion ───────────────────────────────────────
    criteria_results: list[dict] = []

    checks = [
        ("signup_conversion",   float(latest.get("signup_conversion", 0)),
         PM_THRESHOLDS["signup_conversion_min"], ">=", "Signup Conversion Rate"),
        ("d1_retention",        float(latest.get("d1_retention", 0)),
         PM_THRESHOLDS["d1_retention_min"], ">=", "D1 Retention"),
        ("d7_retention",        float(latest.get("d7_retention", 0)),
         PM_THRESHOLDS["d7_retention_min"], ">=", "D7 Retention"),
        ("payment_success_rate", float(latest.get("payment_success_rate", 0)),
         PM_THRESHOLDS["payment_success_min"], ">=", "Payment Success Rate"),
        ("churn_rate",          float(latest.get("churn_rate", 0)),
         PM_THRESHOLDS["churn_max"], "<=", "Churn Rate"),
    ]

    # Feature adoption: only available from release day
    fa_raw = latest.get("feature_adoption", "")
    if fa_raw not in ("", None):
        checks.append(
            ("feature_adoption", float(fa_raw),
             PM_THRESHOLDS["feature_adoption_min"], ">=", "Feature Adoption Funnel Completion")
        )

    passed = 0
    failed = 0
    for col, value, threshold, op, label in checks:
        if op == ">=":
            passed_flag = value >= threshold
        else:
            passed_flag = value <= threshold

        status = "PASS" if passed_flag else "FAIL"
        if passed_flag:
            passed += 1
        else:
            failed += 1

        log(AGENT_NAME,
            f"  Criterion [{status}] {label}: {value:.4f} (threshold {op} {threshold})")

        criteria_results.append({
            "metric": col,
            "label": label,
            "current_value": round(value, 6),
            "threshold": threshold,
            "operator": op,
            "status": status,
        })

    # ── User impact assessment ─────────────────────────────────────────────────
    log(AGENT_NAME, "Assessing user impact and go/no-go framing.")

    user_impact = _assess_user_impact(metrics_data, criteria_results)
    go_nogo_framing = _frame_go_nogo(passed, failed, criteria_results, release_notes)

    log(AGENT_NAME,
        f"PM evaluation complete. Criteria passed: {passed}/{passed + failed}. "
        f"Framing: {go_nogo_framing['recommendation']}")

    return {
        "agent": AGENT_NAME,
        "success_criteria": {k: v for k, v, *_ in [(c["metric"], c["threshold"]) for c in criteria_results]},
        "criteria_results": criteria_results,
        "user_impact": user_impact,
        "go_nogo_framing": go_nogo_framing,
        "passed_count": passed,
        "failed_count": failed,
    }


# ── Internal helpers ──────────────────────────────────────────────────────────

def _assess_user_impact(metrics_data: list[dict], criteria: list[dict]) -> dict:
    """Estimate breadth and severity of user impact."""
    latest = metrics_data[-1]

    crash_rate      = float(latest.get("crash_rate", 0))
    support_tickets = int(latest.get("support_tickets", 0))
    payment_success = float(latest.get("payment_success_rate", 1))

    # Estimate affected users (rough heuristic on crash rate)
    affected_pct = round(crash_rate * 100, 2)
    payment_fail_pct = round((1 - payment_success) * 100, 2)

    severity = "high" if (crash_rate > 0.03 or payment_fail_pct > 2) else (
               "medium" if (crash_rate > 0.01 or support_tickets > 100) else "low")

    return {
        "estimated_affected_pct": affected_pct,
        "payment_failure_pct":    payment_fail_pct,
        "support_ticket_volume":  support_tickets,
        "impact_severity":        severity,
        "notes": (
            f"Approximately {affected_pct}% of sessions experiencing crashes. "
            f"Payment failure rate at {payment_fail_pct}%. "
            f"Support ticket volume: {support_tickets}/day."
        ),
    }


def _frame_go_nogo(
    passed: int, failed: int, criteria: list[dict], release_notes: str
) -> dict:
    """Produce the PM's initial go/no-go framing and recommendation."""
    total = passed + failed
    pass_rate = passed / total if total else 0

    # Hard-stop conditions
    hard_stops = [c for c in criteria
                  if c["status"] == "FAIL" and c["metric"] in
                  ("payment_success_rate", "crash_rate")]

    if hard_stops or pass_rate < 0.5:
        recommendation = "No-Go (Pause or Roll Back)"
        rationale = (
            "Critical success criteria have not been met. "
            f"{failed}/{total} criteria failing. "
            + ("Payment or stability hard-stops triggered." if hard_stops else "")
        )
    elif pass_rate < 0.75:
        recommendation = "Conditional Go (Pause pending fixes)"
        rationale = (
            f"{passed}/{total} criteria met. Some metrics below threshold. "
            "Recommend targeted fixes before full rollout."
        )
    else:
        recommendation = "Go (Proceed with monitoring)"
        rationale = (
            f"{passed}/{total} criteria met. "
            "Risk is manageable. Proceed with heightened monitoring."
        )

    # Extract known risks from release notes
    risk_lines = [
        line.strip() for line in release_notes.split("\n")
        if line.strip().startswith(("1.", "2.", "3.", "4.", "5."))
        and ("RISK" in line or "risk" in line)
    ]

    return {
        "recommendation": recommendation,
        "rationale": rationale,
        "pass_rate": round(pass_rate, 3),
        "known_risks_from_release": risk_lines[:5],
        "escalation_required": failed > 0 and any(
            c["metric"] == "payment_success_rate" for c in criteria if c["status"] == "FAIL"
        ),
    }
