"""
agents/marketing_agent.py
Marketing / Comms Agent — calls sentiment analysis tool, assesses customer
perception, and produces internal + external communication guidance.
"""

from __future__ import annotations

from typing import Any

from tools.sentiment_analysis import analyze_sentiment, extract_repeated_issues
from utils.logger import log


AGENT_NAME = "Marketing/Comms Agent"


def run(
    feedback_entries: list[dict],
    pm_output: dict,
    data_output: dict,
) -> dict[str, Any]:
    """
    Analyse user feedback sentiment and build communication strategy.

    Parameters
    ----------
    feedback_entries : list[dict]  — raw feedback from feedback.json
    pm_output        : dict        — output from PM Agent
    data_output      : dict        — output from Data Analyst Agent

    Returns
    -------
    dict with: sentiment_results, repeated_issues, perception_risk,
               communication_plan, messaging_guidance, agent
    """
    log(AGENT_NAME, f"Analysing {len(feedback_entries)} user feedback entries.")

    # ── TOOL CALL: Sentiment Analysis ─────────────────────────────────────────
    log(AGENT_NAME, "TOOL CALL → sentiment_analysis.analyze_sentiment(feedback_entries)")
    sentiment_results = analyze_sentiment(feedback_entries)
    log(AGENT_NAME,
        f"  Overall sentiment: {sentiment_results['overall_sentiment'].upper()} "
        f"| NPS proxy: {sentiment_results['nps_proxy']['nps_estimate']:+.0f}")
    log(AGENT_NAME,
        f"  Breakdown — Positive: {sentiment_results['sentiment_breakdown'].get('positive', 0)} "
        f"| Negative: {sentiment_results['sentiment_breakdown'].get('negative', 0)} "
        f"| Neutral: {sentiment_results['sentiment_breakdown'].get('neutral', 0)}")

    # ── TOOL CALL: Repeated Issue Extraction ──────────────────────────────────
    log(AGENT_NAME, "TOOL CALL → sentiment_analysis.extract_repeated_issues(feedback_entries, min_count=3)")
    repeated_issues = extract_repeated_issues(feedback_entries, min_count=3)
    log(AGENT_NAME, f"  Repeated issues identified: {repeated_issues}")

    # ── Perception risk assessment ─────────────────────────────────────────────
    log(AGENT_NAME, "Assessing brand and customer perception risk.")
    perception_risk = _assess_perception_risk(sentiment_results, repeated_issues, data_output)
    log(AGENT_NAME, f"  Perception risk level: {perception_risk['level']}")

    # ── Build communication plan ───────────────────────────────────────────────
    log(AGENT_NAME, "Building internal and external communication plan.")
    communication_plan = _build_communication_plan(
        sentiment_results, perception_risk, pm_output, data_output
    )

    # ── Messaging guidance ─────────────────────────────────────────────────────
    messaging_guidance = _build_messaging_guidance(
        sentiment_results, repeated_issues, perception_risk
    )

    log(AGENT_NAME, "Marketing/Comms analysis complete.")

    return {
        "agent": AGENT_NAME,
        "sentiment_results": sentiment_results,
        "repeated_issues": repeated_issues,
        "perception_risk": perception_risk,
        "communication_plan": communication_plan,
        "messaging_guidance": messaging_guidance,
    }


# ── Internal helpers ──────────────────────────────────────────────────────────

def _assess_perception_risk(
    sentiment: dict,
    repeated_issues: list[str],
    data_output: dict,
) -> dict:
    """Score the brand/reputation risk based on sentiment and known issues."""
    nps = sentiment["nps_proxy"]["nps_estimate"]
    neg_pct = (
        sentiment["sentiment_breakdown"].get("negative", 0) /
        max(sum(sentiment["sentiment_breakdown"].values()), 1) * 100
    )

    # Risk factors
    churn_risk_mentioned = "churn_risk" in sentiment.get("themes", {})
    payment_mentioned    = "payment" in repeated_issues
    crash_repeated       = "crash_stability" in repeated_issues

    risk_score = 0
    risk_score += 3 if neg_pct > 50 else (2 if neg_pct > 35 else 1)
    risk_score += 2 if nps < -20 else (1 if nps < 0 else 0)
    risk_score += 2 if churn_risk_mentioned else 0
    risk_score += 2 if payment_mentioned else 0
    risk_score += 1 if crash_repeated else 0

    level = "critical" if risk_score >= 7 else ("high" if risk_score >= 5 else (
            "medium" if risk_score >= 3 else "low"))

    return {
        "level": level,
        "risk_score": risk_score,
        "negative_pct": round(neg_pct, 1),
        "nps_estimate": nps,
        "churn_signals": churn_risk_mentioned,
        "payment_complaints": payment_mentioned,
        "crash_complaints_repeated": crash_repeated,
        "notes": (
            f"Negative sentiment at {neg_pct:.0f}% of entries. "
            f"NPS proxy: {nps:+.0f}. "
            + ("Churn signals detected in feedback. " if churn_risk_mentioned else "")
            + ("Repeated payment complaints requiring urgent comms. " if payment_mentioned else "")
        ),
    }


def _build_communication_plan(
    sentiment: dict,
    perception_risk: dict,
    pm_output: dict,
    data_output: dict,
) -> dict:
    risk_level = perception_risk["level"]

    internal_messages = [
        "All-hands Slack update from Engineering: current status, known issues, ETA for fixes.",
        "Customer Success briefing: talking points for inbound complaints about crashes and payment failures.",
        "Executive escalation if payment failure rate remains above 2% for more than 4 hours.",
        "Support team to acknowledge all tickets within 1 hour with templated response.",
    ]

    external_messages_by_risk = {
        "critical": [
            "Publish status page incident immediately acknowledging the issue.",
            "Proactive email to all affected users within 2 hours (use segment: active last 7 days).",
            "Offer service credits or refunds for users who experienced payment failures.",
            "Social media monitoring on Twitter/X and Reddit — respond to top complaints within 30 mins.",
            "Do NOT announce new features until stability is restored.",
        ],
        "high": [
            "Update status page with 'Investigating' banner on dashboard feature.",
            "In-app notification to affected users acknowledging known issues.",
            "Proactive email to power users (DAU segment) with fix timeline.",
            "Hold all new feature marketing announcements.",
        ],
        "medium": [
            "Update FAQ / help centre with known issues and workarounds.",
            "In-app banner for impacted feature with estimated fix time.",
            "Monitor social media — respond reactively.",
        ],
        "low": [
            "Standard support channel responses.",
            "No proactive external communication required at this time.",
        ],
    }

    return {
        "internal": internal_messages,
        "external": external_messages_by_risk.get(risk_level, external_messages_by_risk["low"]),
        "escalation_threshold": "Escalate to C-suite if payment failure rate > 3% or churn spikes > 40% WoW.",
        "spokesperson": "Head of Customer Success (external) / VP Engineering (internal).",
        "response_sla_minutes": 30 if risk_level in ("critical", "high") else 120,
    }


def _build_messaging_guidance(
    sentiment: dict,
    repeated_issues: list[str],
    perception_risk: dict,
) -> dict:
    top_themes = list(sentiment.get("themes", {}).keys())[:4]
    pos_count = sentiment["sentiment_breakdown"].get("positive", 0)
    neg_count = sentiment["sentiment_breakdown"].get("negative", 0)

    return {
        "headline_issue": (
            "Crash stability and payment reliability are the top user concerns. "
            "Address these directly and transparently."
        ),
        "tone_guidance": (
            "Empathetic, transparent, and action-oriented. "
            "Avoid minimising language. Acknowledge the impact on users."
        ),
        "key_messages": [
            "We are aware of the issues and are actively working on a fix.",
            "Your payments and data are safe.",
            "We will provide an update within [X] hours.",
            "Affected users will be proactively compensated.",
        ],
        "avoid": [
            "Avoid: 'minor glitch', 'working as expected', 'edge case only'.",
            "Do not publish any positive feature announcements until stability is confirmed.",
        ],
        "positive_narrative_available": pos_count > 0,
        "positive_signal": (
            f"{pos_count} users expressed genuine appreciation for the new feature. "
            "Once stable, this can be leveraged in re-engagement messaging."
            if pos_count > 0 else ""
        ),
    }
