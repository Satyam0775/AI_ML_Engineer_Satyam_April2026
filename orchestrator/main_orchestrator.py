from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from agents import pm_agent, data_agent, marketing_agent, risk_agent
from config.settings import (
    METRICS_CSV, FEEDBACK_JSON, RELEASE_NOTES,
    FINAL_OUTPUT_FILE, OUTPUT_DIR
)
from utils.logger import log, log_separator


# ── DATA LOADERS ─────────────────────────

def _load_metrics():
    with open(METRICS_CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _load_feedback():
    with open(FEEDBACK_JSON, encoding="utf-8") as f:
        return json.load(f)


def _load_release_notes():
    with open(RELEASE_NOTES, encoding="utf-8") as f:
        return f.read()


# ── FINAL DECISION (FINAL FIXED) ─────────────────

def _synthesise_decision(pm_out, data_out, marketing_out, risk_out):

    # Decision
    risk_verdict = risk_out["rollback_recommendation"]["verdict"]

    if "Roll Back" in risk_verdict:
        decision = "Roll Back"
    elif "Pause" in risk_verdict:
        decision = "Pause"
    else:
        decision = "Proceed"

    # Confidence
    data_conf = float(data_out.get("confidence_score", 0.5))
    risk_conf = max(0, 1 - risk_out.get("overall_risk_score", 0))
    confidence = round((data_conf * 0.6 + risk_conf * 0.4), 3)

    # ✅ Failed criteria (correct extraction)
    failed_criteria = [
        c["label"]
        for c in pm_out.get("criteria_results", [])
        if c.get("status") == "FAIL"
    ]

    # ✅ FINAL FIX: correct critical risk count
    critical_risk_count = risk_out.get("rollback_recommendation", {}).get("critical_risk_count", 0)

    rationale = {
        "failed_criteria": failed_criteria,
        "critical_anomalies": critical_risk_count
    }

    # Action Plan
    action_plan = [
        {"action": "Fix crash issues", "owner": "Engineering"},
        {"action": "Improve latency", "owner": "Backend Team"},
        {"action": "Resolve payment failures", "owner": "Payments Team"}
    ]

    # Communication Plan
    communication_plan = {
        "internal": "Notify all stakeholders about rollout status",
        "external": "Inform users about ongoing fixes and issues"
    }

    return {
        "decision": decision,
        "rationale": rationale,
        "risk_register": risk_out.get("risk_register", []),
        "action_plan": action_plan,
        "communication_plan": communication_plan,
        "confidence_score": {
            "value": confidence,
            "note": "Confidence based on data quality and risk level"
        }
    }


# ── MAIN FUNCTION ─────────────────────────

def run_war_room():
    log_separator("WAR ROOM SIMULATION START")
    log("Orchestrator", "Loading input data...")

    metrics_data = _load_metrics()
    feedback_data = _load_feedback()
    release_notes = _load_release_notes()

    log("Orchestrator", f"Loaded {len(metrics_data)} metric rows")
    log("Orchestrator", f"Loaded {len(feedback_data)} feedback entries")

    # Agents
    pm_out = pm_agent.run(metrics_data, release_notes)
    data_out = data_agent.run(metrics_data)
    marketing_out = marketing_agent.run(feedback_data, pm_out, data_out)
    risk_out = risk_agent.run(
        metrics_data, pm_out, data_out, marketing_out, release_notes
    )

    # Final Decision
    final_output = _synthesise_decision(
        pm_out, data_out, marketing_out, risk_out
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(FINAL_OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(final_output, f, indent=2)

    log("Orchestrator", f"Final decision saved to {FINAL_OUTPUT_FILE}")
    log_separator("WAR ROOM SIMULATION END")

    return final_output


if __name__ == "__main__":
    run_war_room()