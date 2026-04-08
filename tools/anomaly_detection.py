"""
tools/anomaly_detection.py
Detects statistical anomalies in time-series metrics using Z-score and
threshold-based rules.  Called programmatically by the Data Analyst Agent.
"""

from __future__ import annotations

import statistics
from typing import Any

from config.settings import ANOMALY_THRESHOLDS


# ── Public API ────────────────────────────────────────────────────────────────

def detect_anomalies(metrics_data: list[dict]) -> dict[str, Any]:
    """
    Analyse all numeric metric columns for anomalies.

    Parameters
    ----------
    metrics_data : list[dict]
        Rows loaded from metrics.csv (ordered by date ascending).

    Returns
    -------
    dict with keys:
        anomalies        – list of anomaly records
        critical_flags   – list of column names flagged as critical
        summary          – human-readable summary string
    """
    numeric_cols = [
        "signup_conversion", "dau_wau", "d1_retention", "d7_retention",
        "crash_rate", "api_latency_p95_ms", "payment_success_rate",
        "support_tickets", "feature_adoption", "churn_rate",
    ]

    anomalies: list[dict] = []
    critical_flags: list[str] = []

    for col in numeric_cols:
        values = _extract_numeric(metrics_data, col)
        if len(values) < 3:
            continue

        col_anomalies = _zscore_anomalies(col, values, metrics_data)
        threshold_anomalies = _threshold_check(col, values, metrics_data)

        # Merge and deduplicate by date
        seen_dates: set[str] = set()
        for a in col_anomalies + threshold_anomalies:
            key = f"{col}:{a['date']}"
            if key not in seen_dates:
                anomalies.append(a)
                seen_dates.add(key)
                if a.get("severity") == "critical":
                    if col not in critical_flags:
                        critical_flags.append(col)

    summary = _build_summary(anomalies, critical_flags)
    return {
        "anomalies": anomalies,
        "critical_flags": critical_flags,
        "summary": summary,
    }


def detect_spike(series: list[float], threshold_pct: float = 0.5) -> list[int]:
    """
    Return indices where a value spikes by more than `threshold_pct`
    relative to the previous value.
    """
    spikes = []
    for i in range(1, len(series)):
        if series[i - 1] == 0:
            continue
        change = abs(series[i] - series[i - 1]) / abs(series[i - 1])
        if change >= threshold_pct:
            spikes.append(i)
    return spikes


# ── Internal helpers ──────────────────────────────────────────────────────────

def _extract_numeric(rows: list[dict], col: str) -> list[float]:
    out = []
    for r in rows:
        val = r.get(col, "")
        try:
            out.append(float(val))
        except (ValueError, TypeError):
            pass
    return out


def _zscore_anomalies(
    col: str, values: list[float], rows: list[dict]
) -> list[dict]:
    if len(values) < 3:
        return []
    mu = statistics.mean(values)
    sigma = statistics.stdev(values)
    if sigma == 0:
        return []

    threshold = ANOMALY_THRESHOLDS["zscore_threshold"]
    results = []
    val_iter = iter(values)
    for row in rows:
        raw = row.get(col, "")
        try:
            v = float(raw)
        except (ValueError, TypeError):
            continue
        z = (v - mu) / sigma
        if abs(z) >= threshold:
            severity = "critical" if abs(z) >= threshold * 1.5 else "warning"
            results.append({
                "date": row["date"],
                "metric": col,
                "value": v,
                "zscore": round(z, 3),
                "mean": round(mu, 6),
                "type": "statistical_outlier",
                "severity": severity,
                "description": (
                    f"{col} = {v} on {row['date']} "
                    f"(z={z:.2f}, mean={mu:.4f}, sigma={sigma:.4f})"
                ),
            })
        next(val_iter, None)
    return results


def _threshold_check(
    col: str, values: list[float], rows: list[dict]
) -> list[dict]:
    results = []
    thresh = ANOMALY_THRESHOLDS

    for i, row in enumerate(rows):
        raw = row.get(col, "")
        try:
            v = float(raw)
        except (ValueError, TypeError):
            continue

        flag = None
        if col == "crash_rate" and v >= thresh["crash_rate_critical"]:
            flag = {
                "severity": "critical",
                "description": f"Crash rate {v:.4f} exceeds critical threshold {thresh['crash_rate_critical']}",
            }
        elif col == "api_latency_p95_ms" and v >= thresh["api_latency_critical_ms"]:
            flag = {
                "severity": "critical",
                "description": f"API p95 latency {v}ms exceeds critical threshold {thresh['api_latency_critical_ms']}ms",
            }
        elif col == "support_tickets" and i > 0:
            prev_raw = rows[i - 1].get(col, "")
            try:
                prev_v = float(prev_raw)
                if prev_v > 0 and (v - prev_v) / prev_v >= thresh["support_ticket_spike"]:
                    flag = {
                        "severity": "warning",
                        "description": f"Support tickets spiked from {prev_v} to {v} (>{thresh['support_ticket_spike']*100:.0f}% day-over-day)",
                    }
            except (ValueError, TypeError):
                pass

        if flag:
            results.append({
                "date": row["date"],
                "metric": col,
                "value": v,
                "type": "threshold_breach",
                **flag,
            })
    return results


def _build_summary(anomalies: list[dict], critical_flags: list[str]) -> str:
    if not anomalies:
        return "No anomalies detected across all metrics."
    n_critical = sum(1 for a in anomalies if a.get("severity") == "critical")
    n_warning  = len(anomalies) - n_critical
    lines = [
        f"Detected {len(anomalies)} anomaly event(s): "
        f"{n_critical} critical, {n_warning} warning.",
        f"Critical metrics: {', '.join(critical_flags) if critical_flags else 'None'}.",
    ]
    for a in anomalies[:5]:           # show top 5 in summary
        lines.append(f"  • [{a['severity'].upper()}] {a['description']}")
    if len(anomalies) > 5:
        lines.append(f"  … and {len(anomalies) - 5} more.")
    return "\n".join(lines)
