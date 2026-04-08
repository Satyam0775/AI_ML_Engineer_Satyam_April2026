"""
agents/risk_agent.py
Risk / Critic Agent — challenges assumptions from all prior agents,
builds a risk register, and requests evidence for weak claims.
"""

from __future__ import annotations

from typing import Any

from config.settings import RISK_WEIGHTS
from utils.logger import log


AGENT_NAME = "Risk/Critic Agent"


def run(
    metrics_data: list[dict],
    pm_output: dict,
    data_output: dict,
    marketing_output: dict,
    release_notes: str,
) -> dict[str, Any]:
    """
    Scrutinise all prior agent outputs and produce a structured risk register.

    Returns
    -------
    dict with: risk_register, challenged_assumptions, evidence_gaps,
               overall_risk_score, rollback_recommendation, agent
    """
    log(AGENT_NAME, "Beginning critical review of all agent outputs.")

    # ── Challenge PM assumptions ───────────────────────────────────────────────
    log(AGENT_NAME, "Challenging PM Agent assumptions...")
    pm_challenges = _challenge_pm(pm_output, metrics_data)
    for c in pm_challenges:
        log(AGENT_NAME, f"  ⚠ PM Challenge: {c}")

    # ── Challenge Data Analyst assumptions ────────────────────────────────────
    log(AGENT_NAME, "Challenging Data Analyst Agent assumptions...")
    data_challenges = _challenge_data(data_output)
    for c in data_challenges:
        log(AGENT_NAME, f"  ⚠ Data Challenge: {c}")

    # ── Challenge Marketing assumptions ───────────────────────────────────────
    log(AGENT_NAME, "Challenging Marketing/Comms Agent assumptions...")
    mkt_challenges = _challenge_marketing(marketing_output)
    for c in mkt_challenges:
        log(AGENT_NAME, f"  ⚠ Marketing Challenge: {c}")

    # ── Build risk register ────────────────────────────────────────────────────
    log(AGENT_NAME, "Building risk register from all identified risks.")
    risk_register = _build_risk_register(metrics_data, data_output, marketing_output, release_notes)
    for r in risk_register:
        log(AGENT_NAME,
            f"  [RISK:{r['severity'].upper()}] {r['risk_id']} — {r['description'][:80]}")

    # ── Evidence gaps ──────────────────────────────────────────────────────────
    evidence_gaps = _identify_evidence_gaps(metrics_data, data_output, marketing_output)
    log(AGENT_NAME, f"Evidence gaps identified: {len(evidence_gaps)}")
    for g in evidence_gaps:
        log(AGENT_NAME, f"  Evidence gap: {g}")

    # ── Overall risk score ─────────────────────────────────────────────────────
    overall_risk_score = _compute_overall_risk(metrics_data, data_output, marketing_output)
    log(AGENT_NAME, f"Overall weighted risk score: {overall_risk_score:.3f}")

    # ── Rollback recommendation ────────────────────────────────────────────────
    rollback_rec = _rollback_recommendation(overall_risk_score, risk_register)
    log(AGENT_NAME, f"Risk Agent rollback recommendation: {rollback_rec['verdict']}")

    log(AGENT_NAME, "Risk/Critic analysis complete.")

    return {
        "agent": AGENT_NAME,
        "challenged_assumptions": {
            "pm": pm_challenges,
            "data": data_challenges,
            "marketing": mkt_challenges,
        },
        "risk_register": risk_register,
        "evidence_gaps": evidence_gaps,
        "overall_risk_score": round(overall_risk_score, 3),
        "rollback_recommendation": rollback_rec,
    }


# ── Internal helpers ──────────────────────────────────────────────────────────

def _challenge_pm(pm_output: dict, metrics_data: list[dict]) -> list[str]:
    challenges = []
    framing = pm_output.get("go_nogo_framing", {})

    if "Go" in framing.get("recommendation", "") and pm_output.get("failed_count", 0) > 0:
        challenges.append(
            "PM recommends 'Go' despite failing criteria. "
            "This requires additional justification before being accepted."
        )

    latest = metrics_data[-1]
    crash = float(latest.get("crash_rate", 0))
    if crash > 0.03 and "Roll Back" not in framing.get("recommendation", ""):
        challenges.append(
            f"Crash rate of {crash:.4f} is above 3% — PM framing does not explicitly "
            f"recommend Roll Back. Risk of sustained user harm."
        )

    if pm_output.get("user_impact", {}).get("impact_severity") == "high" and \
            "Proceed" in framing.get("recommendation", ""):
        challenges.append(
            "User impact classified as HIGH but PM frames as Proceed. "
            "Inconsistency must be resolved before final decision."
        )

    return challenges


def _challenge_data(data_output: dict) -> list[str]:
    challenges = []
    conf = data_output.get("confidence_score", 1.0)

    if conf < 0.7:
        challenges.append(
            f"Data confidence score is {conf:.2f} (< 0.70). "
            "Anomaly detection results should be validated with raw DB queries."
        )

    trend_results = data_output.get("trend_results", {})
    if "d7_retention" in trend_results.get("improving", []):
        challenges.append(
            "D7 retention appears improving — but this may reflect pre-release cohorts, "
            "not the new release cohort. Verify with cohort-level breakdown."
        )

    crash_momentum = data_output.get("crash_momentum", 0)
    if crash_momentum > 0:
        challenges.append(
            f"Crash rate momentum is positive ({crash_momentum:.6f}), "
            "meaning crashes are still accelerating. This is a leading indicator of worsening."
        )

    return challenges


def _challenge_marketing(marketing_output: dict) -> list[str]:
    challenges = []
    perception_risk = marketing_output.get("perception_risk", {})

    if perception_risk.get("level") == "high" and \
            "proactive email" not in str(marketing_output.get("communication_plan", {}).get("external", [])).lower():
        challenges.append(
            "Perception risk is HIGH but proactive email to users is not confirmed. "
            "Passive communication is insufficient at this risk level."
        )

    if perception_risk.get("churn_signals") and \
            "churn" not in str(marketing_output.get("communication_plan", {})).lower():
        challenges.append(
            "Churn signals detected in user feedback but communication plan does not "
            "include retention-specific messaging. Add retention/win-back component."
        )

    nps = perception_risk.get("nps_estimate", 0)
    if nps < -15:
        challenges.append(
            f"NPS proxy is {nps:+.0f}. At this level, viral negative word-of-mouth is a "
            "real risk. Social media escalation plan should be explicitly defined."
        )

    return challenges


def _build_risk_register(
    metrics_data: list[dict],
    data_output: dict,
    marketing_output: dict,
    release_notes: str,
) -> list[dict]:
    latest = metrics_data[-1]
    crash_rate = float(latest.get("crash_rate", 0))
    latency    = float(latest.get("api_latency_p95_ms", 0))
    payment    = float(latest.get("payment_success_rate", 1))

    risks = [
        {
            "risk_id": "R-001",
            "category": "Stability",
            "description": (
                f"Crash rate at {crash_rate*100:.2f}% — above 3% critical threshold. "
                "If not resolved within 24h, risk of app store rating degradation and user churn."
            ),
            "severity": "critical",
            "probability": "high",
            "impact": "high",
            "mitigation": [
                "Immediate hotfix deployment targeting crash surface in iOS chart-renderer.",
                "Feature flag to disable dashboard widget for iOS 16.x until patch is validated.",
                "Monitor crash rate in real-time; trigger rollback if rate exceeds 5%.",
            ],
            "owner": "Engineering Lead",
        },
        {
            "risk_id": "R-002",
            "category": "Performance",
            "description": (
                f"API p95 latency at {latency:.0f}ms — well above 500ms critical threshold. "
                "Degrading steadily post-release due to WebSocket load."
            ),
            "severity": "critical",
            "probability": "high",
            "impact": "high",
            "mitigation": [
                "Rate-limit WebSocket connections per session to reduce server load.",
                "Enable caching layer for dashboard queries (Redis 7.2 available).",
                "Increase connection pool size or throttle new dashboard connections.",
            ],
            "owner": "Infrastructure / SRE",
        },
        {
            "risk_id": "R-003",
            "category": "Financial",
            "description": (
                f"Payment success rate at {payment:.4f} ({(1-payment)*100:.2f}% failure). "
                "DB connection pool contention suspected from release notes."
            ),
            "severity": "high",
            "probability": "medium",
            "impact": "critical",
            "mitigation": [
                "Isolate payment DB connection pool from analytics queries immediately.",
                "Audit all payment transactions since release; issue refunds for failed transactions.",
                "Add circuit breaker to payment module — fail gracefully if pool saturated.",
            ],
            "owner": "Payments Engineering + Finance",
        },
        {
            "risk_id": "R-004",
            "category": "User Retention",
            "description": (
                "D1 retention declining post-release. Combined with negative sentiment "
                "and churn signals in feedback, first-week user loss is elevated."
            ),
            "severity": "high",
            "probability": "medium",
            "impact": "high",
            "mitigation": [
                "Implement targeted re-engagement push notification for users who churned day 8+.",
                "Review onboarding flow for completion drop-off points.",
                "Consider in-app 'help' tooltip on new dashboard to improve activation.",
            ],
            "owner": "Product + Growth",
        },
        {
            "risk_id": "R-005",
            "category": "Reputational",
            "description": (
                f"NPS proxy at {marketing_output.get('perception_risk', {}).get('nps_estimate', 0):+.0f}. "
                "Negative reviews may surface in app stores and social media if not addressed."
            ),
            "severity": "medium",
            "probability": "medium",
            "impact": "medium",
            "mitigation": [
                "Proactive status page update and user communication within 2 hours.",
                "Engage top detractors in feedback directly via Customer Success.",
                "Prepare app store response templates for 1-2 star reviews.",
            ],
            "owner": "Marketing / Customer Success",
        },
        {
            "risk_id": "R-006",
            "category": "Operational",
            "description": (
                "Support ticket volume surging. At current rate, team will be overwhelmed "
                "within 48 hours without additional staffing or ticket deflection."
            ),
            "severity": "medium",
            "probability": "high",
            "impact": "medium",
            "mitigation": [
                "Deploy AI-powered ticket deflection (FAQ auto-response) for top 3 issue types.",
                "Draft and publish self-serve troubleshooting guide within 4 hours.",
                "Temporary support staff augmentation if volume exceeds 200 tickets/day.",
            ],
            "owner": "Customer Support Lead",
        },
    ]

    return risks


def _identify_evidence_gaps(
    metrics_data: list[dict],
    data_output: dict,
    marketing_output: dict,
) -> list[str]:
    gaps = []

    gaps.append(
        "Cohort-level retention breakdown not available — D1/D7 data is aggregate, "
        "not segmented by new vs existing users."
    )
    gaps.append(
        "Root cause of crash not yet confirmed — crash logs and stack traces needed "
        "to confirm whether iOS chart-renderer or another component is responsible."
    )
    gaps.append(
        "Payment failure details unclear — need transaction-level logs to confirm "
        "DB pool contention is the cause vs a separate payment gateway issue."
    )
    gaps.append(
        "WebSocket load vs crash rate correlation not yet statistically validated "
        "— need server-side metric correlation analysis."
    )
    if marketing_output.get("sentiment_results", {}).get("sentiment_breakdown", {}).get("negative", 0) > 15:
        gaps.append(
            "High volume of negative feedback — geographic or device segmentation "
            "could reveal whether issue is localised (e.g., iOS only)."
        )

    return gaps


def _compute_overall_risk(
    metrics_data: list[dict],
    data_output: dict,
    marketing_output: dict,
) -> float:
    """Compute a weighted risk score from 0 (no risk) to 1 (maximum risk)."""
    latest = metrics_data[-1]
    weights = RISK_WEIGHTS

    crash_rate    = float(latest.get("crash_rate", 0))
    payment_fail  = 1 - float(latest.get("payment_success_rate", 1))
    latency       = float(latest.get("api_latency_p95_ms", 0))
    churn         = float(latest.get("churn_rate", 0))

    nps = marketing_output.get("perception_risk", {}).get("nps_estimate", 0)
    sentiment_risk = max(0, (-nps) / 100)   # normalise NPS range [-100, +100]

    # Normalise each metric to [0, 1]
    crash_norm   = min(crash_rate / 0.10, 1.0)       # 10% = max risk
    payment_norm = min(payment_fail / 0.05, 1.0)      # 5% failure = max risk
    latency_norm = min(latency / 1000, 1.0)           # 1000ms = max risk
    churn_norm   = min(churn / 0.05, 1.0)             # 5% churn = max risk

    score = (
        weights["crash_rate"]      * crash_norm +
        weights["payment_failure"] * payment_norm +
        weights["api_latency"]     * latency_norm +
        weights["user_sentiment"]  * sentiment_risk +
        weights["churn_trend"]     * churn_norm
    )
    return round(score, 4)


def _rollback_recommendation(risk_score: float, risk_register: list[dict]) -> dict:
    critical_risks = [r for r in risk_register if r["severity"] == "critical"]
    n_critical = len(critical_risks)

    if risk_score >= 0.65 or n_critical >= 2:
        verdict = "Roll Back"
        rationale = (
            f"Risk score {risk_score:.3f} with {n_critical} critical risks. "
            "Immediate rollback recommended to protect users and revenue."
        )
    elif risk_score >= 0.40 or n_critical >= 1:
        verdict = "Pause"
        rationale = (
            f"Risk score {risk_score:.3f} with {n_critical} critical risk(s). "
            "Pause rollout, implement targeted mitigations, then re-evaluate in 24h."
        )
    else:
        verdict = "Proceed with caution"
        rationale = (
            f"Risk score {risk_score:.3f}. No critical risks. "
            "Proceed with heightened monitoring and clear rollback triggers."
        )

    return {
        "verdict": verdict,
        "rationale": rationale,
        "risk_score": risk_score,
        "critical_risk_count": n_critical,
        "rollback_trigger": "Trigger automatic rollback if crash rate > 5% OR payment failures > 3%.",
    }
