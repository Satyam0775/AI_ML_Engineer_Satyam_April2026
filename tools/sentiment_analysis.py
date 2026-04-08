"""
tools/sentiment_analysis.py
Rule-based sentiment analysis and theme extraction for user feedback.
Called programmatically by the Marketing / Comms Agent.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any


# ── Keyword dictionaries ──────────────────────────────────────────────────────

_POSITIVE_KEYWORDS = {
    "love", "great", "excellent", "amazing", "fantastic", "best", "awesome",
    "good", "nice", "perfect", "helpful", "innovative", "useful", "fast",
    "impressive", "solid", "easy", "clean", "intuitive", "brilliant",
}

_NEGATIVE_KEYWORDS = {
    "crash", "crashes", "crashing", "broken", "terrible", "awful", "slow",
    "bug", "bugs", "error", "fail", "failing", "failed", "issue", "problem",
    "horrible", "worst", "terrible", "unusable", "frustrating", "annoying",
    "refund", "switching", "competitor", "unacceptable", "fix", "lost",
    "blank", "timeout", "charged", "twice", "no response",
}

_THEME_PATTERNS: dict[str, list[str]] = {
    "crash_stability":    [r"crash", r"blank.screen", r"app.stop", r"force.close"],
    "performance":        [r"slow", r"latency", r"lag", r"fast", r"speed", r"response.time"],
    "payment":            [r"pay", r"payment", r"charged", r"refund", r"transaction"],
    "onboarding":         [r"onboard", r"signup", r"sign.up", r"setup", r"confusing"],
    "support":            [r"support", r"ticket", r"response", r"help"],
    "feature_quality":    [r"feature", r"dashboard", r"analytics", r"report"],
    "churn_risk":         [r"switch", r"competitor", r"cancel", r"leave", r"quit"],
}


# ── Public API ────────────────────────────────────────────────────────────────

def analyze_sentiment(feedback_entries: list[dict]) -> dict[str, Any]:
    """
    Analyse user feedback sentiment and extract themes.

    Parameters
    ----------
    feedback_entries : list[dict]
        Entries loaded from feedback.json.

    Returns
    -------
    dict with:
        overall_sentiment   – "positive" | "negative" | "neutral"
        sentiment_breakdown – counts per sentiment class
        sentiment_scores    – per-entry computed score
        themes              – theme → count mapping
        top_issues          – list of most-mentioned problem themes
        nps_proxy           – rough promoter / detractor split
        summary             – human-readable summary
    """
    scored: list[dict] = []
    sentiment_counts: Counter = Counter()
    theme_counts: Counter = Counter()

    for entry in feedback_entries:
        text  = entry.get("text", "")
        label = entry.get("sentiment", "")          # ground-truth if present

        computed_score = _score_text(text)
        computed_label = _score_to_label(computed_score)

        # Use provided label if present, else use computed
        effective_label = label if label in ("positive", "negative", "neutral") else computed_label

        sentiment_counts[effective_label] += 1

        matched_themes = _extract_themes(text)
        for t in matched_themes:
            theme_counts[t] += 1

        scored.append({
            "id":             entry.get("id"),
            "text":           text[:120],
            "label":          effective_label,
            "computed_score": round(computed_score, 3),
            "themes":         matched_themes,
        })

    total = len(scored)
    pos   = sentiment_counts["positive"]
    neg   = sentiment_counts["negative"]
    neu   = sentiment_counts["neutral"]

    overall = "negative" if neg > pos and neg > neu else (
              "positive" if pos >= neg and pos >= neu else "neutral")

    top_issues = [
        {"theme": t, "count": c}
        for t, c in theme_counts.most_common(5)
        if t in {k for k, patterns in _THEME_PATTERNS.items()
                 if any(kw in ["crash", "slow", "pay", "support"]
                        for kw in [p.replace(r".", "") for p in patterns])}
    ]

    nps_proxy = {
        "promoters":  pos,
        "detractors": neg,
        "passives":   neu,
        "nps_estimate": round((pos - neg) / total * 100, 1) if total else 0,
    }

    summary = _build_summary(total, pos, neg, neu, overall, theme_counts, nps_proxy)

    return {
        "overall_sentiment":   overall,
        "sentiment_breakdown": dict(sentiment_counts),
        "sentiment_scores":    scored,
        "themes":              dict(theme_counts.most_common()),
        "top_issues":          top_issues,
        "nps_proxy":           nps_proxy,
        "summary":             summary,
    }


def extract_repeated_issues(feedback_entries: list[dict], min_count: int = 3) -> list[str]:
    """Return themes mentioned at least `min_count` times across all entries."""
    theme_counts: Counter = Counter()
    for entry in feedback_entries:
        for theme in _extract_themes(entry.get("text", "")):
            theme_counts[theme] += 1
    return [t for t, c in theme_counts.items() if c >= min_count]


# ── Internal helpers ──────────────────────────────────────────────────────────

def _score_text(text: str) -> float:
    """Return sentiment score in [-1, 1] based on keyword matching."""
    words = set(re.findall(r"[a-z]+", text.lower()))
    pos_hits = len(words & _POSITIVE_KEYWORDS)
    neg_hits = len(words & _NEGATIVE_KEYWORDS)
    total    = pos_hits + neg_hits
    if total == 0:
        return 0.0
    return (pos_hits - neg_hits) / total


def _score_to_label(score: float) -> str:
    if score > 0.1:
        return "positive"
    if score < -0.1:
        return "negative"
    return "neutral"


def _extract_themes(text: str) -> list[str]:
    lower = text.lower()
    matched = []
    for theme, patterns in _THEME_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, lower):
                matched.append(theme)
                break
    return matched


def _build_summary(
    total: int, pos: int, neg: int, neu: int,
    overall: str, theme_counts: Counter, nps_proxy: dict
) -> str:
    lines = [
        f"Sentiment analysis of {total} feedback entries:",
        f"  Positive: {pos} ({pos/total*100:.0f}%)  |  "
        f"Negative: {neg} ({neg/total*100:.0f}%)  |  "
        f"Neutral: {neu} ({neu/total*100:.0f}%)",
        f"  Overall sentiment: {overall.upper()}",
        f"  NPS proxy score: {nps_proxy['nps_estimate']:+.0f}",
        "",
        "Top themes mentioned:",
    ]
    for theme, count in theme_counts.most_common(6):
        lines.append(f"  {theme:25s} {count} mention(s)")
    return "\n".join(lines)
