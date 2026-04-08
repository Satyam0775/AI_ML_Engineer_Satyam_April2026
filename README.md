# AI/ML Engineer Assessment – Multi-Agent War Room System

A backend multi-agent system that simulates a cross-functional product launch war room, analyzing live metrics and user feedback to produce a structured, traceable rollout decision.

---

## Overview

This system orchestrates four specialized AI agents to evaluate a feature rollout in real time. Each agent operates within its domain, and the orchestrator synthesizes their outputs into a single recommendation:

**Proceed** | **Pause** | **Roll Back**

The architecture mirrors how real product and engineering teams operate during high-stakes launches — with clearly scoped roles, shared context, and a coordinated decision process.

---

## System Architecture

### Agents

| Agent | Responsibility |
|---|---|
| **Product Manager Agent** | Evaluates feature adoption, conversion trends, and overall product health |
| **Data Analyst Agent** | Performs quantitative analysis on time-series metrics; detects anomalies and regressions |
| **Marketing / Comms Agent** | Assesses user sentiment and generates a communication plan based on the rollout outcome |
| **Risk / Critic Agent** | Stress-tests assumptions, identifies risks, and challenges optimistic signals |

### Orchestrator

Manages agent execution, passes shared context between agents, and aggregates individual outputs into the final structured decision.

### Flow

```
Input Data (Metrics + Feedback + Release Notes)
                    |
                    v
             [Orchestrator]
          /      |      \      \
        PM      DA     Mktg   Risk
          \      |      /      /
                    |
                    v
         Structured JSON Output
     (Decision + Rationale + Action Plan)
```

---

## Input Data (Mock Dashboard)

### Metrics — 14-Day Time Series

- Signup conversion rate
- Day-1 and Day-7 retention
- Crash rate
- API latency (p95)
- Payment success rate
- Churn rate
- Feature adoption rate

### User Feedback

Approximately 40 entries with mixed sentiment covering usability, performance, and feature-specific reactions.

### Release Notes

Includes feature description, rollout scope, and pre-documented known risks.

> All input data is synthetically generated via `data/generate_data.py`. No external data sources required.

---

## Tool Usage

Agents invoke the following tools programmatically during their reasoning process:

- **Anomaly Detection** — flags statistical outliers across metric time series
- **Sentiment Analysis** — scores and categorizes user feedback entries
- **Trend Analysis** — computes directional trends and rate-of-change across key metrics

Tool results are injected back into the agent's context before it produces its output.

---

## Output

Final output is saved to `outputs/final_output.json`.

### Fields

| Field | Description |
|---|---|
| `decision` | `"Proceed"`, `"Pause"`, or `"Roll Back"` |
| `rationale` | Synthesized reasoning across all agents |
| `risk_register` | Identified risks with severity ratings |
| `action_plan` | Recommended next steps |
| `communication_plan` | Draft messaging for internal and external stakeholders |
| `confidence_score` | Float between `0.0` and `1.0` |

---

## Example Output

```json
{
  "decision": "Pause",
  "confidence_score": 0.74,
  "rationale": "D7 retention has declined over the past 4 days and crash rate is trending upward post-deploy. Sentiment is mixed with recurring complaints around onboarding. Risk agent flagged payment flow as unresolved.",
  "risk_register": [
    { "risk": "D7 retention regression", "severity": "High" },
    { "risk": "Elevated crash rate post-deploy", "severity": "Medium" }
  ],
  "action_plan": [
    "Freeze rollout at current exposure percentage",
    "Investigate crash spike in deployment logs",
    "Reassess after 48-hour monitoring window"
  ]
}
```

---

## How to Run

**Requirements:** Python 3.10+

```bash
# 1. Create and activate a virtual environment
python3.10 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Generate mock input data
python data/generate_data.py

# 4. Run the system
python main.py
```

Output is saved to `outputs/final_output.json`. Execution logs are written to `logs/`.

---

## Project Structure

```
.
├── agents/
│   ├── product_manager.py
│   ├── data_analyst.py
│   ├── marketing_comms.py
│   └── risk_critic.py
├── tools/
│   ├── anomaly_detection.py
│   ├── sentiment_analysis.py
│   └── trend_analysis.py
├── orchestrator/
│   └── orchestrator.py
├── config/
│   └── settings.py
├── data/
│   ├── generate_data.py
│   ├── metrics.csv
│   ├── feedback.json
│   └── release_notes.txt
├── logs/
├── outputs/
│   └── final_output.json
├── main.py
└── requirements.txt
```

---

## Key Highlights

- **Multi-agent orchestration** — independent agents with scoped responsibilities collaborate toward a shared decision
- **Tool-based reasoning** — agents invoke analytical tools programmatically, grounding outputs in data
- **Real-world decision simulation** — architecture reflects actual cross-functional product launch dynamics
- **Traceability** — structured logs capture each agent's reasoning steps and tool call results for full auditability
- **Production-aligned design** — models the kind of decision frameworks used in real engineering and product organizations

---

## Notes

- No UI is included; the system is backend-focused by design.
- Engineering emphasis is on correctness, modularity, and decision quality.
- Fully self-contained — no external APIs or services required to run.
