"""
agents/data_agent.py
Data Analyst Agent — analyses quantitative metrics, calls anomaly detection
and trend analysis tools, and produces confidence-weighted insights.
"""

from __future__ import annotations

from typing import Any

from tools.anomaly_detection import detect_anomalies
from tools.trend_analysis import analyze_trends, compute_momentum
from config.settings import ANOMALY_THRESHOLDS
from utils.logger import log


AGENT_NAME = "Data Analyst Agent"


def run(metrics_data: list[dict]) -> dict[str, Any]:
    """
    Perform full quantitative analysis of the metrics dataset.

    Parameters
    ----------
    metrics_data : list[dict]
        Rows loaded from metrics.csv.

    Returns
    -------
    dict with: anomaly_results, trend_results, key_insights,
               confidence_score, agent
    """
    log(AGENT_NAME, f"Received {len(metrics_data)} days of metric data for analysis.")

    # ── TOOL CALL 1: Anomaly Detection ────────────────────────────────────────
    log(AGENT_NAME, "TOOL CALL → anomaly_detection.detect_anomalies()")
    anomaly_results = detect_anomalies(metrics_data)
    log(AGENT_NAME, f"  Anomalies found: {len(anomaly_results['anomalies'])} "
        f"| Critical metrics: {anomaly_results['critical_flags']}")

    # ── TOOL CALL 2: Trend Analysis ───────────────────────────────────────────
    log(AGENT_NAME, "TOOL CALL → trend_analysis.analyze_trends()")
    trend_results = analyze_trends(metrics_data)
    log(AGENT_NAME, f"  Improving: {trend_results['improving']}")
    log(AGENT_NAME, f"  Degrading: {trend_results['degrading']}")

    # ── Momentum computation for crash rate ───────────────────────────────────
    crash_series = [float(r["crash_rate"]) for r in metrics_data if r.get("crash_rate")]
    crash_momentum = compute_momentum(crash_series, window=3)
    log(AGENT_NAME, f"TOOL CALL → trend_analysis.compute_momentum(crash_rate, window=3) = {crash_momentum:.6f}")

    # ── Extract key insights ──────────────────────────────────────────────────
    log(AGENT_NAME, "Extracting key insights from analysis results.")
    key_insights = _extract_key_insights(metrics_data, anomaly_results, trend_results, crash_momentum)

    # ── Confidence score ──────────────────────────────────────────────────────
    confidence_score = _compute_confidence(anomaly_results, trend_results)
    log(AGENT_NAME, f"Data confidence score: {confidence_score:.2f}")

    log(AGENT_NAME, "Analysis complete.")

    return {
        "agent": AGENT_NAME,
        "anomaly_results": anomaly_results,
        "trend_results": trend_results,
        "crash_momentum": round(crash_momentum, 8),
        "key_insights": key_insights,
        "confidence_score": confidence_score,
    }


# ── Internal helpers ──────────────────────────────────────────────────────────

def _extract_key_insights(
    metrics_data: list[dict],
    anomaly_results: dict,
    trend_results: dict,
    crash_momentum: float,
) -> list[dict]:
    insights = []
    latest = metrics_data[-1]
    post_release = trend_results.get("post_release", {})

    # Crash rate insight
    crash_rate = float(latest.get("crash_rate", 0))
    if crash_rate >= ANOMALY_THRESHOLDS["crash_rate_critical"]:
        pct_change = post_release.get("crash_rate", {}).get("pct_change", 0)
        insights.append({
            "metric": "crash_rate",
            "severity": "critical",
            "finding": (
                f"Crash rate is {crash_rate:.4f} ({crash_rate*100:.2f}%) — "
                f"{pct_change:+.0f}% vs pre-release baseline. "
                f"Momentum: {'accelerating' if crash_momentum > 0 else 'decelerating'}."
            ),
        })

    # API latency insight
    latency = float(latest.get("api_latency_p95_ms", 0))
    if latency >= ANOMALY_THRESHOLDS["api_latency_critical_ms"]:
        pct_change = post_release.get("api_latency_p95_ms", {}).get("pct_change", 0)
        insights.append({
            "metric": "api_latency_p95_ms",
            "severity": "critical",
            "finding": (
                f"API p95 latency is {latency:.0f}ms — "
                f"{pct_change:+.0f}% above pre-release baseline of ~220ms."
            ),
        })

    # Payment success insight
    payment_success = float(latest.get("payment_success_rate", 1))
    if payment_success < 0.97:
        insights.append({
            "metric": "payment_success_rate",
            "severity": "high",
            "finding": (
                f"Payment success rate dropped to {payment_success:.4f} "
                f"({(1-payment_success)*100:.2f}% failure rate). "
                f"Financial and trust impact."
            ),
        })

    # Support ticket spike
    support = int(latest.get("support_tickets", 0))
    if support > 100:
        insights.append({
            "metric": "support_tickets",
            "severity": "high",
            "finding": f"Support tickets at {support}/day — well above pre-release average of ~45/day.",
        })

    # D1 retention degradation
    d1 = float(latest.get("d1_retention", 0))
    d1_post = post_release.get("d1_retention", {})
    if d1_post.get("worsened"):
        insights.append({
            "metric": "d1_retention",
            "severity": "medium",
            "finding": (
                f"D1 retention declined {d1_post.get('pct_change', 0):+.1f}% "
                f"post-release (now {d1:.4f})."
            ),
        })

    # Positive: D7 retention improving
    d7_info = trend_results["trends"].get("d7_retention", {})
    if d7_info.get("direction") == "improving":
        insights.append({
            "metric": "d7_retention",
            "severity": "positive",
            "finding": (
                f"D7 retention is trending upward "
                f"(slope={d7_info['slope']:+.6f}), "
                f"suggesting strong core product engagement."
            ),
        })

    return insights


def _compute_confidence(anomaly_results: dict, trend_results: dict) -> float:
    """
    Heuristic confidence score for the data analysis.
    Penalised by: number of anomalies, degrading metrics.
    Boosted by: data coverage, improving metrics.
    """
    base = 0.85
    n_critical = len(anomaly_results.get("critical_flags", []))
    n_degrading = len(trend_results.get("degrading", []))
    n_improving = len(trend_results.get("improving", []))

    penalty  = n_critical * 0.05 + n_degrading * 0.02
    boost    = n_improving * 0.01
    score    = max(0.1, min(1.0, base - penalty + boost))
    return round(score, 3)
