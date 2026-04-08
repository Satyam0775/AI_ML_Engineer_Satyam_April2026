"""
tools/trend_analysis.py
Computes linear trends, week-over-week comparisons, and momentum scores
for time-series metrics.  Called programmatically by the Data Analyst Agent.
"""

from __future__ import annotations

from typing import Any


# ── Public API ────────────────────────────────────────────────────────────────

def analyze_trends(metrics_data: list[dict]) -> dict[str, Any]:
    """
    Run trend analysis across all numeric metrics.

    Returns
    -------
    dict with:
        trends          – per-metric trend results
        improving       – list of metrics trending positively
        degrading       – list of metrics trending negatively
        post_release    – comparison of pre vs post release (day 8 split)
        summary         – human-readable summary
    """
    numeric_cols = [
        "signup_conversion", "dau_wau", "d1_retention", "d7_retention",
        "crash_rate", "api_latency_p95_ms", "payment_success_rate",
        "support_tickets", "feature_adoption", "churn_rate",
    ]

    # Metrics where higher = worse (so trend direction is inverted for labelling)
    higher_is_worse = {"crash_rate", "api_latency_p95_ms", "support_tickets", "churn_rate"}

    trends: dict[str, dict] = {}
    improving: list[str] = []
    degrading: list[str] = []

    for col in numeric_cols:
        values, dates = _extract_series(metrics_data, col)
        if len(values) < 2:
            continue

        slope, r2 = _linear_regression(values)
        wow = _wow_change(values)
        recent_delta = values[-1] - values[-2] if len(values) >= 2 else 0.0

        # Determine direction label accounting for metric polarity
        if col in higher_is_worse:
            direction = "degrading" if slope > 0 else ("improving" if slope < 0 else "stable")
        else:
            direction = "improving" if slope > 0 else ("degrading" if slope < 0 else "stable")

        trends[col] = {
            "slope": round(slope, 8),
            "r_squared": round(r2, 4),
            "wow_change_pct": round(wow * 100, 2) if wow is not None else None,
            "recent_delta": round(recent_delta, 6),
            "direction": direction,
            "first_value": round(values[0], 6),
            "last_value": round(values[-1], 6),
            "n_points": len(values),
        }

        if direction == "improving":
            improving.append(col)
        elif direction == "degrading":
            degrading.append(col)

    post_release = _pre_post_release_comparison(metrics_data, numeric_cols, higher_is_worse, split_day=8)
    summary = _build_summary(trends, improving, degrading, post_release)

    return {
        "trends": trends,
        "improving": improving,
        "degrading": degrading,
        "post_release": post_release,
        "summary": summary,
    }


def compute_momentum(values: list[float], window: int = 3) -> float:
    """
    Return average rate of change over the last `window` periods.
    Positive = accelerating upward, negative = accelerating downward.
    """
    if len(values) < window + 1:
        return 0.0
    deltas = [values[i] - values[i - 1] for i in range(len(values) - window, len(values))]
    return sum(deltas) / len(deltas)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _extract_series(rows: list[dict], col: str) -> tuple[list[float], list[str]]:
    values, dates = [], []
    for r in rows:
        raw = r.get(col, "")
        try:
            values.append(float(raw))
            dates.append(r["date"])
        except (ValueError, TypeError):
            pass
    return values, dates


def _linear_regression(values: list[float]) -> tuple[float, float]:
    """Return (slope, r_squared) of OLS fit."""
    n = len(values)
    x = list(range(n))
    x_mean = sum(x) / n
    y_mean = sum(values) / n

    ss_xy = sum((x[i] - x_mean) * (values[i] - y_mean) for i in range(n))
    ss_xx = sum((xi - x_mean) ** 2 for xi in x)
    ss_yy = sum((yi - y_mean) ** 2 for yi in values)

    if ss_xx == 0:
        return 0.0, 0.0

    slope = ss_xy / ss_xx
    r2 = (ss_xy ** 2 / (ss_xx * ss_yy)) if ss_yy != 0 else 0.0
    return slope, r2


def _wow_change(values: list[float]) -> float | None:
    """Week-over-week % change (last 7 vs prior 7 days)."""
    if len(values) < 14:
        return None
    prior_week = sum(values[:7]) / 7
    last_week  = sum(values[7:14]) / 7
    if prior_week == 0:
        return None
    return (last_week - prior_week) / prior_week


def _pre_post_release_comparison(
    rows: list[dict],
    cols: list[str],
    higher_is_worse: set[str],
    split_day: int = 8,
) -> dict[str, dict]:
    """Compare average of each metric before vs after the release day."""
    pre  = rows[:split_day]
    post = rows[split_day:]
    result = {}
    for col in cols:
        pre_vals  = [float(r[col]) for r in pre  if r.get(col) not in ("", None)]
        post_vals = [float(r[col]) for r in post if r.get(col) not in ("", None)]
        if not pre_vals or not post_vals:
            continue
        pre_avg  = sum(pre_vals)  / len(pre_vals)
        post_avg = sum(post_vals) / len(post_vals)
        pct_change = ((post_avg - pre_avg) / pre_avg * 100) if pre_avg != 0 else 0
        worsened = (pct_change > 0) if (col in higher_is_worse) else (pct_change < 0)
        result[col] = {
            "pre_release_avg":  round(pre_avg, 6),
            "post_release_avg": round(post_avg, 6),
            "pct_change":       round(pct_change, 2),
            "worsened":         worsened,
        }
    return result


def _build_summary(
    trends: dict,
    improving: list[str],
    degrading: list[str],
    post_release: dict,
) -> str:
    lines = [
        f"Trend analysis complete. {len(improving)} metric(s) improving, "
        f"{len(degrading)} degrading.",
        f"  Improving : {', '.join(improving) or 'None'}",
        f"  Degrading : {', '.join(degrading) or 'None'}",
        "",
        "Post-release impact (last 6 days vs pre-release baseline):",
    ]
    for col, data in post_release.items():
        status = "▼ WORSE" if data["worsened"] else "▲ BETTER"
        lines.append(
            f"  {col:30s} {status}  {data['pct_change']:+.1f}%  "
            f"(pre={data['pre_release_avg']:.4f} → post={data['post_release_avg']:.4f})"
        )
    return "\n".join(lines)
