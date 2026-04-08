"""
main.py
Entry point for the AI/ML Engineer Assessment — Multi-Agent War Room System.

Usage:
    python main.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# ── Ensure project root is in sys.path ───────────────────────────────────────
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from orchestrator.main_orchestrator import run_war_room
from utils.logger import log_separator, close as close_logger
from config.settings import FINAL_OUTPUT_FILE


def main() -> None:
    try:
        # 🚀 Run system
        final_output = run_war_room()

        # ── SAFE EXTRACTION (NO ERROR) ─────────────────────────
        decision = final_output.get("decision", "N/A")

        confidence_block = final_output.get("confidence_score", {})
        confidence = confidence_block.get("value", 0.0)

        rationale = final_output.get("rationale", {})
        failed_criteria = rationale.get("failed_criteria", [])
        critical_risks = rationale.get("critical_anomalies", 0)

        risk_register = final_output.get("risk_register", [])
        action_plan = final_output.get("action_plan", [])

        # ── DISPLAY OUTPUT ─────────────────────────────────────
        log_separator("DECISION SUMMARY")

        print("\n")
        print("  ╔══════════════════════════════════════════╗")
        print(f"  ║  FINAL DECISION : {decision:<24}║")
        print(f"  ║  CONFIDENCE     : {confidence:.3f}{' '*20}║")
        print("  ╚══════════════════════════════════════════╝")
        print("\n")

        print("  Failed criteria :", failed_criteria)
        print("  Critical risks  :", critical_risks)
        print("  Total risks     :", len(risk_register))
        print("  Action items    :", len(action_plan))
        print("\n")

        print(f"  Full output → {FINAL_OUTPUT_FILE}")
        print(f"  Logs        → logs/run_logs.txt")
        print("\n")

    except FileNotFoundError as exc:
        print(f"\n[ERROR] Required data file not found: {exc}")
        print("👉 Run this first: python data/generate_data.py\n")
        sys.exit(1)

    except Exception as exc:
        print(f"\n[ERROR] Unexpected error during execution: {exc}")
        raise

    finally:
        close_logger()


if __name__ == "__main__":
    main()